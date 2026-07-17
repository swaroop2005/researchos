import json
import uuid
from pathlib import Path
from typing import Any

import yaml
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from server.ai.gateway import structured_output
from server.domain.claims.service import create_trace
from server.domain.ontology import canonical_unit
from server.domain.sources.service import emit_event
from server.infra.db import SessionLocal

PROMPT = (Path("server/ai/prompts/hypothesist_draft_v2.md")).read_text()
NONE_FOUND = "NONE_FOUND_IN_PROJECT"
TEMPLATE = yaml.safe_load(Path("packs/hydrogen-storage/templates/substitution_energy_screen.yaml").read_text())
HYPOTHESIS_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["hypotheses"],
    "properties": {
        "hypotheses": {
            "type": "array",
            "maxItems": 3,
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["statement", "mechanism", "evidence_for", "evidence_against", "observable", "test_sketch"],
                "properties": {
                    "statement": {"type": "string"},
                    "mechanism": {"type": "string"},
                    "evidence_for": {"type": "array", "items": {"type": "string"}},
                    "evidence_against": {"type": "array", "minItems": 1, "items": {"type": "string"}},
                    "observable": {
                        "type": "object",
                        "additionalProperties": False,
                        "required": ["property", "direction", "threshold", "unit", "conditions", "testability", "template_id"],
                        "properties": {
                            "property": {"type": "string"},
                            "direction": {"type": "string", "enum": ["<", "<=", ">", ">=", "="]},
                            "threshold": {"type": "number"},
                            "unit": {"type": "string"},
                            "conditions": {"anyOf": [{"type": "string"}, {"type": "null"}]},
                            "testability": {"type": "string", "enum": ["template_measurable", "not_currently_testable"]},
                            "template_id": {"anyOf": [{"type": "string", "enum": [TEMPLATE["id"]]}, {"type": "null"}]},
                        },
                    },
                    "test_sketch": {"type": "string"},
                },
            },
        }
    },
}


def template_capabilities() -> list[dict[str, Any]]:
    return [{
        "id": TEMPLATE["id"],
        "measurable_property": TEMPLATE["measurable_property"],
        "measurable_unit": TEMPLATE["measurable_unit"],
        "description": TEMPLATE["measurable_description"],
        "parameters": [{key: value for key, value in parameter.items() if key in {"name", "type", "allowed", "minimum", "maximum"}} for parameter in TEMPLATE["parameters"]],
    }]


def observable_is_template_measurable(observable: dict[str, Any]) -> bool:
    return (
        observable.get("testability") == "template_measurable"
        and observable.get("template_id") == TEMPLATE["id"]
        and observable.get("property") == TEMPLATE["measurable_property"]
        and canonical_unit(observable.get("unit")) == canonical_unit(TEMPLATE["measurable_unit"])
    )


def validate_draft_testability(candidates: list[dict[str, Any]]) -> None:
    executable = 0
    for candidate in candidates:
        observable = dict(candidate["observable"])
        marked = observable.get("testability")
        actual = observable_is_template_measurable(observable)
        if marked == "template_measurable" and not actual:
            raise ValueError("HYPOTHESIS_TEMPLATE_MISMATCH")
        if marked == "not_currently_testable" and observable.get("template_id") is not None:
            raise ValueError("HYPOTHESIS_TEMPLATE_MISMATCH")
        executable += int(actual)
    if not executable:
        raise ValueError("NO_CURRENTLY_TESTABLE_HYPOTHESIS")


async def verified_claims(session: AsyncSession, project_id: str) -> list[dict[str, Any]]:
    rows = (await session.execute(text("""select c.id::text, c.text, c.fields, c.supporting_span, c.source_id::text,
      exists(select 1 from conflicts f where f.claim_a=c.id or f.claim_b=c.id) as conflicted from claims c
      where c.project_id=cast(:project_id as uuid) and c.status='verified' order by conflicted desc, c.created_at desc limit 60"""), {"project_id": project_id})).mappings().all()
    return [dict(row) for row in rows]


async def validate_evidence(session: AsyncSession, project_id: str, candidate: dict[str, Any]) -> tuple[list[str], list[str], bool]:
    supplied_for = list(candidate.get("evidence_for") or [])
    supplied_against = list(candidate.get("evidence_against") or [])
    none_found = supplied_against == [NONE_FOUND]
    supplied = supplied_for + ([] if none_found else supplied_against)
    if not supplied:
        return [], [], none_found
    rows = (await session.execute(text("select id::text from claims where project_id=cast(:project_id as uuid) and status='verified' and id = any(cast(:ids as uuid[]))"), {"project_id": project_id, "ids": supplied})).scalars().all()
    valid = set(rows)
    stripped = len(supplied) - len(valid)
    if stripped / len(supplied) > 0.30:
        raise ValueError("GROUNDING_VIOLATION: more than 30% of evidence IDs were invalid or unverified")
    return [claim_id for claim_id in supplied_for if claim_id in valid], [claim_id for claim_id in supplied_against if claim_id in valid], none_found


async def save_hypothesis(session: AsyncSession, project_id: str, candidate: dict[str, Any], trace_id: str) -> str:
    evidence_for, evidence_against, none_found = await validate_evidence(session, project_id, candidate)
    hypothesis_id = str(uuid.uuid4())
    observable = dict(candidate["observable"])
    observable["evidence_against_none"] = none_found
    await session.execute(text("""insert into hypotheses (id, project_id, statement, mechanism, observable, status, trace_id, created_by)
      values (cast(:id as uuid), cast(:project_id as uuid), :statement, :mechanism, cast(:observable as jsonb), 'draft', cast(:trace_id as uuid), 'agent:hypothesist')"""), {"id": hypothesis_id, "project_id": project_id, "statement": candidate["statement"], "mechanism": candidate["mechanism"], "observable": json.dumps(observable), "trace_id": trace_id})
    for claim_id in evidence_for:
        await session.execute(text("insert into hypothesis_evidence (hypothesis_id, claim_id, stance) values (cast(:hypothesis_id as uuid), cast(:claim_id as uuid), 'supports')"), {"hypothesis_id": hypothesis_id, "claim_id": claim_id})
    for claim_id in evidence_against:
        await session.execute(text("insert into hypothesis_evidence (hypothesis_id, claim_id, stance) values (cast(:hypothesis_id as uuid), cast(:claim_id as uuid), 'contradicts')"), {"hypothesis_id": hypothesis_id, "claim_id": claim_id})
    await emit_event(session, project_id, "hypothesis.created", "agent:hypothesist", "hypothesis", hypothesis_id, {"status": "draft", "evidence_against_none": none_found})
    return hypothesis_id


async def run_hypothesis_draft(project_id: str, job_id: str, entity_ids: list[str]) -> None:
    try:
        async with SessionLocal() as session:
            await session.execute(text("update agent_jobs set status='running', attempts=attempts+1 where id=cast(:id as uuid)"), {"id": job_id})
            await emit_event(session, project_id, "job.status", "agent:hypothesist", "agent_job", job_id, {"status": "running"})
            claims = await verified_claims(session, project_id)
            context = "GRAPH REGION: " + json.dumps({"entity_ids": entity_ids}) + "\nAVAILABLE EXPERIMENT TEMPLATES:\n" + json.dumps(template_capabilities()) + "\nVERIFIED CLAIMS (contradictions first):\n" + json.dumps(claims)
            result = await structured_output(system=PROMPT, user=context, schema_name="hypothesis_draft", schema=HYPOTHESIS_SCHEMA, tier="reasoning", task_label="hypothesis drafting")
            trace_id = await create_trace(session, project_id, "hypothesist", "draft", "hypothesist/draft@v2", result.model, "reasoning", result.output, {"schema_valid": True}, result.latency_ms, result.tokens_in, result.tokens_out)
            # Preserve the LLM call even if a subsequent grounding check rejects the draft.
            await session.commit()
            validate_draft_testability(result.output["hypotheses"])
            ids = [await save_hypothesis(session, project_id, candidate, trace_id) for candidate in result.output["hypotheses"]]
            await session.execute(text("update agent_jobs set status='completed', trace_id=cast(:trace_id as uuid) where id=cast(:id as uuid)"), {"id": job_id, "trace_id": trace_id})
            await emit_event(session, project_id, "job.status", "agent:hypothesist", "agent_job", job_id, {"status": "completed", "hypothesis_ids": ids})
            await session.commit()
    except Exception as error:
        async with SessionLocal() as session:
            await session.execute(text("update agent_jobs set status='failed', error=:error where id=cast(:id as uuid)"), {"id": job_id, "error": str(error)[:2000]})
            await emit_event(session, project_id, "job.status", "agent:hypothesist", "agent_job", job_id, {"status": "failed", "detail": str(error)[:500]})
            await session.commit()
