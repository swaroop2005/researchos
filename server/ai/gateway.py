import json
import time
from dataclasses import dataclass
from typing import Any

from openai import AsyncOpenAI

from server.infra.config import settings


@dataclass(frozen=True)
class GatewayResult:
    output: dict[str, Any]
    model: str
    latency_ms: int
    tokens_in: int | None
    tokens_out: int | None


def strict_schema_errors(schema: dict[str, Any], path: str = "$") -> list[str]:
    """Return OpenAI strict-json-schema violations before making a model call."""
    errors: list[str] = []
    schema_type = schema.get("type")
    is_object = schema_type == "object" or isinstance(schema_type, list) and "object" in schema_type
    if is_object:
        if schema.get("additionalProperties") is not False:
            errors.append(f"{path}: object must set additionalProperties to false")
        properties = schema.get("properties", {})
        required = set(schema.get("required", []))
        missing_required = set(properties) - required
        if missing_required:
            errors.append(f"{path}: strict objects must require every property ({', '.join(sorted(missing_required))})")
        for name, child in properties.items():
            if isinstance(child, dict):
                errors.extend(strict_schema_errors(child, f"{path}.properties.{name}"))
    items = schema.get("items")
    if isinstance(items, dict):
        errors.extend(strict_schema_errors(items, f"{path}.items"))
    for keyword in ("anyOf", "allOf", "oneOf"):
        for index, child in enumerate(schema.get(keyword, [])):
            if isinstance(child, dict):
                errors.extend(strict_schema_errors(child, f"{path}.{keyword}[{index}]"))
    return errors


async def structured_output(*, system: str, user: str, schema_name: str, schema: dict[str, Any], tier: str, task_label: str = "AI generation", temperature: float | None = None) -> GatewayResult:
    if not settings.openai_api_key:
        raise RuntimeError(f"OPENAI_API_KEY is required for {task_label}")
    errors = strict_schema_errors(schema)
    if errors:
        raise ValueError(f"Invalid strict JSON schema for {schema_name}: {'; '.join(errors)}")
    models = {
        "extraction": settings.tier_extraction,
        "reasoning": settings.tier_reasoning,
        "fast": settings.tier_fast,
    }
    if tier not in models:
        raise ValueError(f"Unknown model tier: {tier}")
    model = models[tier]
    client = AsyncOpenAI(api_key=settings.openai_api_key)
    started = time.perf_counter()
    request = {
        "model": model,
        "input": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        "text": {"format": {"type": "json_schema", "name": schema_name, "strict": True, "schema": schema}},
    }
    if temperature is not None:
        request["temperature"] = temperature
    response = await client.responses.create(**request)
    try:
        payload = json.loads(response.output_text)
    except json.JSONDecodeError:
        repair_request: dict[str, Any] = {
            "model": model,
            "input": [{"role": "system", "content": "Repair this into valid JSON matching the requested schema. Return JSON only."}, {"role": "user", "content": response.output_text}],
            "text": {"format": {"type": "json_schema", "name": schema_name, "strict": True, "schema": schema}},
        }
        if temperature is not None:
            repair_request["temperature"] = temperature
        repair = await client.responses.create(**repair_request)
        try:
            payload = json.loads(repair.output_text)
        except json.JSONDecodeError as repair_error:
            raise RuntimeError("Structured-output parse failed after one repair") from repair_error
    usage = getattr(response, "usage", None)
    return GatewayResult(payload, model, int((time.perf_counter() - started) * 1000), getattr(usage, "input_tokens", None), getattr(usage, "output_tokens", None))
