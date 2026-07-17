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
from server.domain.sources.service import DEV_USER_ID, emit_event
from server.infra.db import SessionLocal

TEMPLATE = yaml.safe_load(Path("packs/hydrogen-storage/templates/substitution_energy_screen.yaml").read_text())
PROMPT = Path("server/ai/prompts/planner_fill_v1.md").read_text()


def parameter_value_schema(parameter: dict[str, Any]) -> dict[str, Any]:
    if parameter["type"] == "enum_list":
        return {"type": "array", "minItems": 1, "items": {"type": "string", "enum": parameter["allowed"]}}
    if parameter["type"] == "int_list":
        return {"type": "array", "items": {"type": "integer"}}
    if parameter["type"] == "float":
        return {"type": "number"}
    return {"type": "string", "enum": parameter["allowed"]}


PARAMETER_ITEM_SCHEMAS = [
    {
        "type": "object",
        "additionalProperties": False,
        "required": ["name", "value", "rationale"],
        "properties": {
            "name": {"type": "string", "enum": [parameter["name"]]},
            "value": parameter_value_schema(parameter),
            "rationale": {"type": "string", "maxLength": 240},
        },
    }
    for parameter in TEMPLATE["parameters"]
]

PLAN_FILL_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["parameters"],
    "properties": {
        "parameters": {
            "type": "array",
            "minItems": len(TEMPLATE["parameters"]),
            "maxItems": len(TEMPLATE["parameters"]),
            "items": {"anyOf": PARAMETER_ITEM_SCHEMAS},
        }
    },
}


def default_parameters(fidelity: str) -> list[dict[str, Any]]:
    output = []
    for parameter in TEMPLATE["parameters"]:
        value = fidelity if parameter["name"] == "fidelity" else parameter["default"]
        output.append({"name": parameter["name"], "value": value, "rationale": parameter["rationale"], "source": "template"})
    return output


def validate_parameters(parameters: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rules = {parameter["name"]: parameter for parameter in TEMPLATE["parameters"]}
    names = [parameter.get("name") for parameter in parameters]
    if len(names) != len(rules) or set(names) != set(rules):
        raise ValueError("PLAN_PARAMETER_OUT_OF_RANGE")
    valid = []
    for parameter in parameters:
        rule = rules.get(parameter.get("name"))
        assert rule is not None
        value = parameter.get("value")
        if rule["type"] == "enum_list":
            if not isinstance(value, list):
                if value not in rule["allowed"]:
                    raise ValueError("PLAN_PARAMETER_OUT_OF_RANGE")
                value = [value]
            if not value or not all(item in rule["allowed"] for item in value):
                raise ValueError("PLAN_PARAMETER_OUT_OF_RANGE")
        elif rule["type"] == "int_list":
            if not isinstance(value, list):
                value = [value]
            if value not in rule["allowed"]:
                raise ValueError("PLAN_PARAMETER_OUT_OF_RANGE")
        elif rule["type"] == "enum" and value not in rule["allowed"]:
            raise ValueError("PLAN_PARAMETER_OUT_OF_RANGE")
        if rule["type"] == "float":
            if value is None:
                raise ValueError("PLAN_PARAMETER_OUT_OF_RANGE")
            try:
                numeric_value = float(value)
            except (TypeError, ValueError) as error:
                raise ValueError("PLAN_PARAMETER_OUT_OF_RANGE") from error
            if not rule["minimum"] <= numeric_value <= rule["maximum"]:
                raise ValueError("PLAN_PARAMETER_OUT_OF_RANGE")
        valid.append({"name": rule["name"], "value": value, "rationale": parameter.get("rationale") or rule["rationale"], "source": parameter.get("source", "human")})
    return valid


async def create_plan(session: AsyncSession, project_id: str, hypothesis_id: str, fidelity: str = "ml_potential") -> str:
    hypothesis = (await session.execute(text("select observable from hypotheses where id=cast(:id as uuid) and project_id=cast(:project_id as uuid)"), {"id": hypothesis_id, "project_id": project_id})).mappings().first()
    if not hypothesis:
        raise LookupError("Hypothesis not found")
    observable = dict(hypothesis["observable"] or {})
    if not (
        observable.get("testability") == "template_measurable"
        and observable.get("template_id") == TEMPLATE["id"]
        and observable.get("property") == TEMPLATE["measurable_property"]
        and canonical_unit(observable.get("unit")) == canonical_unit(TEMPLATE["measurable_unit"])
    ):
        raise ValueError("HYPOTHESIS_NOT_CURRENTLY_TESTABLE")
    plan_id = str(uuid.uuid4())
    parameters = default_parameters(fidelity)
    await session.execute(text("""insert into experiment_plans (id, project_id, hypothesis_id, template_id, fidelity, parameters, status, created_by)
      values (cast(:id as uuid), cast(:project_id as uuid), cast(:hypothesis_id as uuid), :template_id, :fidelity, cast(:parameters as jsonb), 'draft', :created_by)"""), {"id": plan_id, "project_id": project_id, "hypothesis_id": hypothesis_id, "template_id": TEMPLATE["id"], "fidelity": fidelity, "parameters": json.dumps(parameters), "created_by": f"user:{DEV_USER_ID}"})
    await emit_event(session, project_id, "plan.created", f"user:{DEV_USER_ID}", "experiment_plan", plan_id, {"template": TEMPLATE["id"], "fidelity": fidelity})
    await session.commit()
    return plan_id


async def update_plan(session: AsyncSession, project_id: str, plan_id: str, parameters: list[dict[str, Any]], fidelity: str) -> None:
    validated = validate_parameters(parameters)
    result = await session.execute(text("""update experiment_plans set parameters=cast(:parameters as jsonb), fidelity=:fidelity, version=version+1
      where id=cast(:id as uuid) and project_id=cast(:project_id as uuid) and status in ('draft','review') returning id::text"""), {"parameters": json.dumps(validated), "fidelity": fidelity, "id": plan_id, "project_id": project_id})
    if not result.scalar():
        raise LookupError("Plan not editable")
    await emit_event(session, project_id, "plan.updated", f"user:{DEV_USER_ID}", "experiment_plan", plan_id, {})
    await session.commit()


def plan_fill_context(hypothesis: dict[str, Any], fidelity: str, correction: str | None = None) -> str:
    context: dict[str, Any] = {
        "hypothesis": {"statement": hypothesis["statement"], "mechanism": hypothesis["mechanism"], "observable": hypothesis["observable"]},
        "requested_fidelity": fidelity,
        "workflow_template": TEMPLATE,
        "instructions": "Return every template parameter exactly once. Preserve requested_fidelity for the fidelity parameter.",
    }
    if correction:
        context["server_validation_feedback"] = correction
    return json.dumps(context)


async def run_plan_fill(project_id: str, plan_id: str, job_id: str) -> None:
    """Fill one constrained plan, with one server-directed retry before defaults remain."""
    trace_id: str | None = None
    try:
        async with SessionLocal() as session:
            plan = (await session.execute(text("""select p.fidelity, h.statement, h.mechanism, h.observable
              from experiment_plans p join hypotheses h on h.id=p.hypothesis_id
              where p.id=cast(:plan_id as uuid) and p.project_id=cast(:project_id as uuid)"""), {"plan_id": plan_id, "project_id": project_id})).mappings().first()
            if not plan:
                raise LookupError("Plan not found")
            plan = dict(plan)
            await session.execute(text("update agent_jobs set status='running', attempts=attempts+1 where id=cast(:id as uuid)"), {"id": job_id})
            await emit_event(session, project_id, "job.status", "agent:planner", "agent_job", job_id, {"status": "running"})
            await session.commit()

        correction: str | None = None
        for attempt in range(2):
            result = await structured_output(
                system=PROMPT,
                user=plan_fill_context(plan, plan["fidelity"], correction),
                schema_name="substitution_energy_plan",
                schema=PLAN_FILL_SCHEMA,
                tier="reasoning",
                task_label="experiment plan filling",
            )
            async with SessionLocal() as session:
                trace_id = await create_trace(
                    session, project_id, "planner", "fill", "planner/fill@v1", result.model,
                    "reasoning", result.output, {"schema_valid": True, "attempt": attempt + 1},
                    result.latency_ms, result.tokens_in, result.tokens_out,
                )
                # A trace survives even when deterministic range validation rejects it.
                await session.commit()
                candidate = [dict(item, source="ai") for item in result.output["parameters"]]
                for item in candidate:
                    if item["name"] == "fidelity":
                        item["value"] = plan["fidelity"]
                try:
                    parameters = validate_parameters(candidate)
                except (TypeError, ValueError) as error:
                    await session.execute(text("update traces set validation=cast(:validation as jsonb) where id=cast(:id as uuid)"), {"id": trace_id, "validation": json.dumps({"schema_valid": True, "server_valid": False, "attempt": attempt + 1, "detail": str(error)})})
                    await session.commit()
                    correction = "The previous parameters were rejected as out of range, incomplete, duplicated, or unsupported. Use only the supplied template values and return all parameters exactly once."
                    if attempt == 0:
                        continue
                    raise ValueError("PLAN_PARAMETER_OUT_OF_RANGE after one regeneration; template defaults retained") from error
                await session.execute(text("""update experiment_plans set parameters=cast(:parameters as jsonb), version=version+1
                  where id=cast(:id as uuid) and project_id=cast(:project_id as uuid)"""), {"parameters": json.dumps(parameters), "id": plan_id, "project_id": project_id})
                await emit_event(session, project_id, "plan.updated", "agent:planner", "experiment_plan", plan_id, {"filled_by": "ai"})
                await session.execute(text("update agent_jobs set status='completed', trace_id=cast(:trace_id as uuid) where id=cast(:id as uuid)"), {"trace_id": trace_id, "id": job_id})
                await emit_event(session, project_id, "job.status", "agent:planner", "agent_job", job_id, {"status": "completed", "plan_id": plan_id})
                await session.commit()
                return
    except Exception as error:
        async with SessionLocal() as session:
            await session.execute(text("update agent_jobs set status='failed', trace_id=cast(:trace_id as uuid), error=:error where id=cast(:id as uuid)"), {"trace_id": trace_id, "error": str(error)[:2000], "id": job_id})
            await emit_event(session, project_id, "job.status", "agent:planner", "agent_job", job_id, {"status": "failed", "detail": str(error)[:500], "defaults_retained": True})
            await session.commit()
