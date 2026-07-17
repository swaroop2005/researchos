import asyncio
import time
from pathlib import Path
from typing import Any

from sqlalchemy import text

from server.ai.gateway import structured_output
from server.domain.claims.service import create_agent_claim, create_trace
from server.domain.ontology import CONDITION_KEYS, PROPERTIES, UNMAPPABLE, extraction_property_context
from server.domain.sources.service import emit_event
from server.infra.db import SessionLocal

PROMPT = (Path(__file__).parents[1] / "prompts" / "extractor_claims_v3.md").read_text()
NULLABLE_STRING = {"anyOf": [{"type": "string"}, {"type": "null"}]}
NULLABLE_NUMBER = {"anyOf": [{"type": "number"}, {"type": "null"}]}
CONDITIONS_SCHEMA = {
    "anyOf": [
        {
            "type": "object",
            "additionalProperties": False,
            "required": list(CONDITION_KEYS),
            "properties": {key: NULLABLE_STRING for key in CONDITION_KEYS},
        },
        {"type": "null"},
    ]
}
EXTRACTION_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["claims"],
    "properties": {
        "claims": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["chunk_id", "claim_type", "text", "fields", "supporting_span", "confidence"],
                "properties": {
                    "chunk_id": {"type": "string"},
                    "claim_type": {"type": "string", "enum": ["measurement", "synthesis", "comparison", "limitation", "open_question", "finding"]},
                    "text": {"type": "string"},
                    "fields": {
                        "type": "object",
                        "additionalProperties": False,
                        "required": ["material", "property", "value", "unit", "uncertainty", "conditions", "method_class", "flags"],
                        "properties": {
                            "material": NULLABLE_STRING,
                            "property": {"anyOf": [{"type": "string", "enum": [*PROPERTIES, UNMAPPABLE]}, {"type": "null"}]},
                            "value": NULLABLE_NUMBER,
                            "unit": NULLABLE_STRING,
                            "uncertainty": NULLABLE_NUMBER,
                            "conditions": CONDITIONS_SCHEMA,
                            "method_class": NULLABLE_STRING,
                            "flags": {"type": "array", "items": {"type": "string"}},
                        },
                    },
                    "supporting_span": {
                        "type": "object",
                        "additionalProperties": False,
                        "required": ["quote"],
                        "properties": {"quote": {"type": "string"}},
                    },
                    "confidence": {"type": "number"},
                },
            },
        }
    },
}
ENTAILMENT_SCHEMA: dict[str, Any] = {"type": "object", "additionalProperties": False, "required": ["results"], "properties": {"results": {"type": "array", "items": {"type": "object", "additionalProperties": False, "required": ["claim_id", "entailed"], "properties": {"claim_id": {"type": "string"}, "entailed": {"type": "boolean"}}}}}}


def windows(chunks: list[dict[str, Any]]) -> list[list[dict[str, Any]]]:
    return [chunks[index : index + 4] for index in range(0, len(chunks), 4)]


def render_window(window: list[dict[str, Any]], all_chunks: list[dict[str, Any]]) -> str:
    by_ordinal = {item["ordinal"]: item for item in all_chunks}
    blocks = []
    for chunk in window:
        before, after = by_ordinal.get(chunk["ordinal"] - 1, {}), by_ordinal.get(chunk["ordinal"] + 1, {})
        blocks.append(f"FOCUS CHUNK {chunk['id']}\n{chunk['text']}\nNEIGHBORS (do not extract):\n{before.get('text', '')[-500:]}\n---\n{after.get('text', '')[:500]}")
    return "\n\n=====\n\n".join(blocks)


async def extract_window(project_id: str, source_id: str, window: list[dict[str, Any]], all_chunks: list[dict[str, Any]], semaphore: asyncio.Semaphore) -> int:
    """Extract one four-chunk window under the project-wide concurrency limit."""
    async with semaphore:
        async with SessionLocal() as session:
            result = await structured_output(system=f"{PROMPT}\n\n{extraction_property_context()}", user=render_window(window, all_chunks), schema_name="claim_extraction", schema=EXTRACTION_SCHEMA, tier="extraction", task_label="claim extraction")
            trace_id = await create_trace(session, project_id, "extractor", "claims", "extractor/claims@v3", result.model, "extraction", result.output, {"schema_valid": True}, result.latency_ms, result.tokens_in, result.tokens_out)
            allowed = {chunk["id"] for chunk in window}
            count = 0
            for candidate in result.output["claims"]:
                if candidate["chunk_id"] not in allowed:
                    continue
                await create_agent_claim(session, project_id, source_id, candidate["chunk_id"], candidate, trace_id)
                count += 1
            await session.commit()
            return count


async def extract_source(project_id: str, source_id: str, semaphore: asyncio.Semaphore) -> int:
    async with SessionLocal() as session:
        rows = (await session.execute(text("select id::text, ordinal, text from chunks where project_id=cast(:project_id as uuid) and source_id=cast(:source_id as uuid) order by ordinal"), {"project_id": project_id, "source_id": source_id})).mappings().all()
    chunks = [dict(row) for row in rows]
    counts = await asyncio.gather(*(extract_window(project_id, source_id, window, chunks, semaphore) for window in windows(chunks)))
    return sum(counts)


async def run_extraction(project_id: str, source_ids: list[str], job_id: str) -> None:
    started = time.perf_counter()
    try:
        async with SessionLocal() as session:
            await session.execute(text("update agent_jobs set status='running', attempts=attempts+1 where id=cast(:id as uuid)"), {"id": job_id})
            await emit_event(session, project_id, "job.status", "agent:extractor", "agent_job", job_id, {"status": "running"})
            await session.commit()
        semaphore = asyncio.Semaphore(8)
        counts = await asyncio.gather(*(extract_source(project_id, source_id, semaphore) for source_id in source_ids))
        async with SessionLocal() as session:
            await session.execute(text("update agent_jobs set status='completed' where id=cast(:id as uuid)"), {"id": job_id})
            await emit_event(session, project_id, "job.status", "agent:extractor", "agent_job", job_id, {"status": "completed", "claims": sum(counts), "wall_seconds": round(time.perf_counter() - started, 3)})
            await session.commit()
        asyncio.create_task(run_entailment(project_id, job_id))
    except Exception as error:
        async with SessionLocal() as session:
            await session.execute(text("update agent_jobs set status='failed', error=:error where id=cast(:id as uuid)"), {"id": job_id, "error": str(error)[:2000]})
            await emit_event(session, project_id, "job.status", "agent:extractor", "agent_job", job_id, {"status": "failed", "detail": str(error)[:500]})
            await session.commit()
        raise


async def run_entailment(project_id: str, job_id: str) -> None:
    """Independent fast-tier check runs after proposed claims are visible."""
    async with SessionLocal() as session:
        rows = (await session.execute(text("""select claims.id::text, claims.text, claims.supporting_span, chunks.text as chunk_text
            from claims join chunks on chunks.id=claims.chunk_id
            where claims.project_id=cast(:project_id as uuid) and claims.status='proposed'
            and coalesce(claims.fields->>'entailment_status','unchecked')='unchecked'"""), {"project_id": project_id})).mappings().all()
        for index in range(0, len(rows), 20):
            batch = [dict(row) for row in rows[index : index + 20]]
            prompt = "For each claim decide only whether its full source chunk entails it. The quote is the exact human-facing anchor, but qualifying context may appear elsewhere in the source chunk. Do not use outside knowledge.\n" + "\n".join(f"ID {item['id']}\nCLAIM: {item['text']}\nQUOTE ANCHOR: {item['supporting_span']['quote']}\nSOURCE CHUNK: {item['chunk_text']}" for item in batch)
            try:
                result = await structured_output(system="You are an independent scientific entailment checker. Do not use outside knowledge.", user=prompt, schema_name="claim_entailment", schema=ENTAILMENT_SCHEMA, tier="fast", task_label="claim entailment checking")
            except Exception:
                return
            trace_id = await create_trace(session, project_id, "extractor", "entailment", "extractor/entailment@v2", result.model, "fast", result.output, {"schema_valid": True, "evidence": "full_chunk"}, result.latency_ms, result.tokens_in, result.tokens_out)
            valid_ids = {item["id"] for item in batch}
            for check in result.output["results"]:
                if check["claim_id"] not in valid_ids:
                    continue
                status = "checked" if check["entailed"] else "failed"
                await session.execute(text("""update claims set fields=jsonb_set(fields, '{entailment_status}', to_jsonb(cast(:status as text))),
                    confidence=case when :status='failed' then confidence * .5 else confidence end where id=cast(:id as uuid)"""), {"status": status, "id": check["claim_id"]})
                await emit_event(session, project_id, "claim.entailment_checked", "agent:extractor", "claim", check["claim_id"], {"status": status, "trace_id": trace_id})
            await session.commit()
