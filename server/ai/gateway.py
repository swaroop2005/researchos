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


async def structured_output(*, system: str, user: str, schema_name: str, schema: dict[str, Any], tier: str, task_label: str = "AI generation") -> GatewayResult:
    if not settings.openai_api_key:
        raise RuntimeError(f"OPENAI_API_KEY is required for {task_label}")
    model = settings.tier_reasoning if tier == "reasoning" else settings.tier_fast
    client = AsyncOpenAI(api_key=settings.openai_api_key)
    started = time.perf_counter()
    request = {
        "model": model,
        "input": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        "text": {"format": {"type": "json_schema", "name": schema_name, "strict": True, "schema": schema}},
    }
    response = await client.responses.create(**request)
    try:
        payload = json.loads(response.output_text)
    except json.JSONDecodeError as error:
        repair = await client.responses.create(
            model=model,
            input=[{"role": "system", "content": "Repair this into valid JSON matching the requested schema. Return JSON only."}, {"role": "user", "content": response.output_text}],
            text={"format": {"type": "json_schema", "name": schema_name, "strict": True, "schema": schema}},
        )
        try:
            payload = json.loads(repair.output_text)
        except json.JSONDecodeError as repair_error:
            raise RuntimeError("Structured-output parse failed after one repair") from repair_error
    usage = getattr(response, "usage", None)
    return GatewayResult(payload, model, int((time.perf_counter() - started) * 1000), getattr(usage, "input_tokens", None), getattr(usage, "output_tokens", None))
