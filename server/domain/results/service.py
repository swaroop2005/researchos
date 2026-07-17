"""Comparison and grounded interpretation for plan-local simulation results."""

import json
import uuid
from pathlib import Path
from typing import Any

from sqlalchemy import text

from server.ai.gateway import structured_output
from server.domain.claims.service import convert_energy, create_trace
from server.domain.ontology import canonical_unit
from server.domain.sources.service import emit_event
from server.infra.db import SessionLocal

PROMPT = Path("server/ai/prompts/analyst_interpret_v1.md").read_text()

INTERPRETATION_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["assertions"],
    "properties": {
        "assertions": {
            "type": "array",
            "maxItems": 6,
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["text", "evidence_refs"],
                "properties": {
                    "text": {"type": "string", "maxLength": 500},
                    "evidence_refs": {"type": "array", "items": {"type": "string"}},
                },
            },
        }
    },
}


def property_name(result: dict[str, Any]) -> str:
    return str((result.get("ext") or {}).get("property") or "substitution_energy")


def normalized_value(value: float, unit: str, target_unit: str) -> float | None:
    unit, target_unit = canonical_unit(unit), canonical_unit(target_unit)
    if unit == target_unit:
        return value
    if {unit, target_unit} == {"kJ/mol_H2", "eV"}:
        return convert_energy(value, unit, target_unit)
    return None


async def comparison_data(session: Any, project_id: str, plan_id: str, run_id: str | None = None) -> dict[str, Any]:
    if run_id:
        run = (await session.execute(text("""select id::text, fidelity from runs where id=cast(:run_id as uuid)
          and project_id=cast(:project_id as uuid) and plan_id=cast(:plan_id as uuid) and status='completed'"""), {"run_id": run_id, "project_id": project_id, "plan_id": plan_id})).mappings().first()
    else:
        run = (await session.execute(text("""select id::text, fidelity from runs where project_id=cast(:project_id as uuid)
          and plan_id=cast(:plan_id as uuid) and status='completed' order by finished_at desc nulls last limit 1"""), {"project_id": project_id, "plan_id": plan_id})).mappings().first()
    plan = (await session.execute(text("""select p.hypothesis_id::text, p.outcome_map, h.statement, h.observable
      from experiment_plans p join hypotheses h on h.id=p.hypothesis_id
      where p.id=cast(:plan_id as uuid) and p.project_id=cast(:project_id as uuid)"""), {"plan_id": plan_id, "project_id": project_id})).mappings().first()
    if not plan:
        raise LookupError("Plan not found")
    if not run:
        return {"run": None, "results": [], "literature_claims": [], "threshold": None, "hypothesis": {"id": plan["hypothesis_id"], "statement": plan["statement"], "observable": plan["observable"]}, "interpretation": (plan["outcome_map"] or {}).get("interpretation")}

    raw_results = (await session.execute(text("""select r.id::text, r.value, r.unit, r.uncertainty, r.conditions, r.fidelity, r.ext,
      e.canonical_name as entity from results r left join entities e on e.id=r.entity_id
      where r.project_id=cast(:project_id as uuid) and r.run_id=cast(:run_id as uuid) order by r.created_at"""), {"project_id": project_id, "run_id": run["id"]})).mappings().all()
    results = [dict(row) for row in raw_results]
    if not results:
        return {"run": dict(run), "results": [], "literature_claims": [], "threshold": None, "hypothesis": {"id": plan["hypothesis_id"], "statement": plan["statement"], "observable": plan["observable"]}, "interpretation": (plan["outcome_map"] or {}).get("interpretation")}

    target_unit = str(results[0]["unit"])
    result_property = property_name(results[0])
    claims = (await session.execute(text("""select c.id::text, c.source_id::text, c.text, c.fields, c.supporting_span,
      s.title as source_title from claims c join sources s on s.id=c.source_id
      where c.project_id=cast(:project_id as uuid) and c.status='verified' and c.claim_type='measurement'
      and coalesce(c.fields->>'property', c.fields->'property'->>'name', c.fields->'property'->>'canonical_name')=:property"""), {"project_id": project_id, "property": result_property})).mappings().all()
    literature_claims = []
    for claim in claims:
        fields = dict(claim["fields"] or {})
        try:
            value, unit = float(fields["value"]), str(fields["unit"])
        except (KeyError, TypeError, ValueError):
            continue
        value_normalized = normalized_value(value, unit, target_unit)
        if value_normalized is None:
            continue
        uncertainty = fields.get("uncertainty")
        uncertainty_normalized = normalized_value(float(uncertainty), unit, target_unit) if uncertainty is not None else None
        literature_claims.append({"id": claim["id"], "source_id": claim["source_id"], "source_title": claim["source_title"], "text": claim["text"], "supporting_span": claim["supporting_span"], "value": value_normalized, "unit": target_unit, "uncertainty": uncertainty_normalized})

    observable = dict(plan["observable"] or {})
    threshold = None
    observable_property = observable.get("property") or observable.get("property_id")
    if observable_property == result_property and observable.get("threshold") is not None and observable.get("unit"):
        try:
            threshold_value = normalized_value(float(observable["threshold"]), str(observable["unit"]), target_unit)
            if threshold_value is not None:
                threshold = {"value": threshold_value, "unit": target_unit, "direction": observable.get("direction"), "property": result_property}
        except (TypeError, ValueError):
            pass
    return {"run": dict(run), "results": results, "literature_claims": literature_claims, "threshold": threshold, "hypothesis": {"id": plan["hypothesis_id"], "statement": plan["statement"], "observable": observable}, "interpretation": (plan["outcome_map"] or {}).get("interpretation")}


async def validate_assertion_refs(session: Any, project_id: str, assertions: list[dict[str, Any]]) -> list[dict[str, Any]]:
    supplied = [reference for assertion in assertions for reference in assertion["evidence_refs"]]
    if not supplied:
        return [{"text": assertion["text"], "evidence_refs": []} for assertion in assertions]
    grouped: dict[str, list[str]] = {"claim": [], "result": [], "run": []}
    for reference in supplied:
        prefix, separator, identifier = reference.partition(":")
        if not separator or prefix not in grouped or not identifier:
            continue
        try:
            uuid.UUID(identifier)
        except ValueError:
            continue
        else:
            grouped[prefix].append(identifier)
    valid: set[str] = set()
    for prefix, table in (("claim", "claims"), ("result", "results"), ("run", "runs")):
        if not grouped[prefix]:
            continue
        rows = (await session.execute(text(f"select id::text from {table} where project_id=cast(:project_id as uuid) and id = any(cast(:ids as uuid[]))"), {"project_id": project_id, "ids": grouped[prefix]})).scalars().all()
        valid.update(f"{prefix}:{identifier}" for identifier in rows)
    stripped = sum(1 for reference in supplied if reference not in valid)
    if stripped / len(supplied) > 0.30:
        raise ValueError("GROUNDING_VIOLATION: more than 30% of interpretation evidence references were invalid")
    return [{"text": assertion["text"], "evidence_refs": [reference for reference in assertion["evidence_refs"] if reference in valid]} for assertion in assertions]


async def run_interpretation(project_id: str, plan_id: str, job_id: str) -> None:
    trace_id: str | None = None
    try:
        async with SessionLocal() as session:
            await session.execute(text("update agent_jobs set status='running', attempts=attempts+1 where id=cast(:id as uuid)"), {"id": job_id})
            await emit_event(session, project_id, "job.status", "agent:analyst", "agent_job", job_id, {"status": "running"})
            comparison = await comparison_data(session, project_id, plan_id)
            if not comparison["results"]:
                raise ValueError("No completed results are available to interpret")
            result = await structured_output(system=PROMPT, user=json.dumps(comparison), schema_name="results_interpretation", schema=INTERPRETATION_SCHEMA, tier="reasoning", task_label="result interpretation")
            trace_id = await create_trace(session, project_id, "analyst", "interpret", "analyst/interpret@v1", result.model, "reasoning", result.output, {"schema_valid": True}, result.latency_ms, result.tokens_in, result.tokens_out)
            await session.commit()
            assertions = await validate_assertion_refs(session, project_id, result.output["assertions"])
            interpretation = {"assertions": assertions, "run_id": comparison["run"]["id"], "trace_id": trace_id}
            await session.execute(text("""update experiment_plans set outcome_map=jsonb_set(coalesce(outcome_map, '{}'::jsonb), '{interpretation}', cast(:interpretation as jsonb)), version=version+1
              where id=cast(:plan_id as uuid) and project_id=cast(:project_id as uuid)"""), {"interpretation": json.dumps(interpretation), "plan_id": plan_id, "project_id": project_id})
            await emit_event(session, project_id, "plan.interpreted", "agent:analyst", "experiment_plan", plan_id, {"assertions": len(assertions), "trace_id": trace_id})
            await session.execute(text("update agent_jobs set status='completed', trace_id=cast(:trace_id as uuid) where id=cast(:id as uuid)"), {"trace_id": trace_id, "id": job_id})
            await emit_event(session, project_id, "job.status", "agent:analyst", "agent_job", job_id, {"status": "completed", "plan_id": plan_id})
            await session.commit()
    except Exception as error:
        async with SessionLocal() as session:
            await session.execute(text("update agent_jobs set status='failed', trace_id=cast(:trace_id as uuid), error=:error where id=cast(:id as uuid)"), {"trace_id": trace_id, "error": str(error)[:2000], "id": job_id})
            await emit_event(session, project_id, "job.status", "agent:analyst", "agent_job", job_id, {"status": "failed", "detail": str(error)[:500]})
            await session.commit()
