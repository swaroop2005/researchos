import json
import uuid
from pathlib import Path
from typing import Any

import yaml
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from server.domain.sources.service import DEV_USER_ID, emit_event

TEMPLATE = yaml.safe_load(Path("packs/hydrogen-storage/templates/substitution_energy_screen.yaml").read_text())


def default_parameters(fidelity: str) -> list[dict[str, Any]]:
    output = []
    for parameter in TEMPLATE["parameters"]:
        value = fidelity if parameter["name"] == "fidelity" else parameter["default"]
        output.append({"name": parameter["name"], "value": value, "rationale": parameter["rationale"], "source": "template"})
    return output


def validate_parameters(parameters: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rules = {parameter["name"]: parameter for parameter in TEMPLATE["parameters"]}
    valid = []
    for parameter in parameters:
        rule = rules.get(parameter.get("name"))
        if not rule:
            continue
        value = parameter.get("value")
        if rule["type"] in {"enum", "enum_list", "int_list"} and value not in rule["allowed"] and not (rule["type"] == "enum_list" and isinstance(value, list) and all(item in rule["allowed"] for item in value)):
            continue
        if rule["type"] == "float" and not (rule["minimum"] <= float(value) <= rule["maximum"]):
            continue
        valid.append({"name": rule["name"], "value": value, "rationale": parameter.get("rationale") or rule["rationale"], "source": parameter.get("source", "human")})
    if {item["name"] for item in valid} != set(rules):
        raise ValueError("PLAN_PARAMETER_OUT_OF_RANGE")
    return valid


async def create_plan(session: AsyncSession, project_id: str, hypothesis_id: str, fidelity: str = "ml_potential") -> str:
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
