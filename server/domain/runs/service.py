import asyncio
import json
import uuid
from typing import Any

from sqlalchemy import text
from arq import create_pool
from arq.connections import RedisSettings

from server.adapters.mock import run_mock
from server.domain.sources.service import emit_event
from server.infra.db import SessionLocal
from server.infra.config import settings


def parameter_map(parameters: list[dict[str, Any]]) -> dict[str, Any]:
    return {parameter["name"]: parameter["value"] for parameter in parameters}


def result_ext(item: dict[str, Any], *, is_mock: bool) -> dict[str, Any]:
    """Keep demonstration-only provenance out of physical MACE results."""
    ext = {
        "dopant": item["dopant"],
        "material": f"MgH2+{item['dopant']}",
        "property": "substitution_energy",
    }
    if is_mock:
        ext["watermark"] = "MOCK — NOT PHYSICAL"
    return ext


def completion_payload(result_count: int, *, is_mock: bool) -> dict[str, Any]:
    payload: dict[str, Any] = {"status": "completed", "results": result_count}
    if is_mock:
        payload["watermark"] = "MOCK"
    return payload


async def emit_run_log(project_id: str, run_id: str, line: str) -> None:
    """Persist each optimizer line immediately so the SSE log tail is live."""
    async with SessionLocal() as session:
        await emit_event(session, project_id, "run.log", "system", "run", run_id, {"lines": [line]})
        await session.commit()


async def create_run(project_id: str, plan_id: str, adapter: str) -> str:
    async with SessionLocal() as session:
        plan = (await session.execute(text("select fidelity, parameters from experiment_plans where id=cast(:id as uuid) and project_id=cast(:project_id as uuid)"), {"id": plan_id, "project_id": project_id})).mappings().first()
        if not plan:
            raise LookupError("Plan not found")
        run_id = str(uuid.uuid4())
        params = parameter_map(plan["parameters"])
        await session.execute(text("""insert into runs (id, project_id, plan_id, adapter, fidelity, params, created_by)
          values (cast(:id as uuid), cast(:project_id as uuid), cast(:plan_id as uuid), :adapter, :fidelity, cast(:params as jsonb), 'user:00000000-0000-0000-0000-000000000001')"""), {"id": run_id, "project_id": project_id, "plan_id": plan_id, "adapter": adapter, "fidelity": plan["fidelity"], "params": json.dumps(params)})
        await emit_event(session, project_id, "run.created", "user:00000000-0000-0000-0000-000000000001", "run", run_id, {"adapter": adapter, "fidelity": plan["fidelity"]})
        await session.commit()
    pool = await create_pool(RedisSettings.from_dsn(settings.redis_url))
    await pool.enqueue_job("execute_compute", project_id, run_id, _queue_name="compute")
    await pool.aclose()
    return run_id


async def execute_run(project_id: str, run_id: str) -> None:
    async with SessionLocal() as session:
        run = (await session.execute(text("select adapter, fidelity, params, plan_id::text from runs where id=cast(:id as uuid)"), {"id": run_id})).mappings().first()
        if not run:
            raise LookupError("Run not found")
        run = dict(run)
        await session.execute(text("update runs set status='running', started_at=now() where id=cast(:id as uuid)"), {"id": run_id})
        await emit_event(session, project_id, "run.status", "system", "run", run_id, {"status": "running"})
        await session.commit()
    try:
        is_mock = run["adapter"] == "mock"
        if is_mock:
            logs, parsed = run_mock(run["params"])
        elif run["adapter"] == "local-ase":
            from server.adapters.local_ase import run_local_ase
            logs = []
            loop = asyncio.get_running_loop()
            log_queue: asyncio.Queue[str] = asyncio.Queue()

            def publish_from_compute(line: str) -> None:
                loop.call_soon_threadsafe(log_queue.put_nowait, line)

            compute_task = asyncio.create_task(asyncio.to_thread(run_local_ase, run["params"], publish_from_compute))
            while not compute_task.done() or not log_queue.empty():
                try:
                    line = await asyncio.wait_for(log_queue.get(), timeout=0.25)
                except TimeoutError:
                    continue
                await emit_run_log(project_id, run_id, line)
            parsed = await compute_task
        else:
            raise RuntimeError(f"Unknown simulation adapter: {run['adapter']}")
        async with SessionLocal() as session:
            for line in logs:
                await emit_event(session, project_id, "run.log", "system", "run", run_id, {"lines": [line]})
            for item in parsed:
                from server.domain.graph.service import entity

                ext = result_ext(item, is_mock=is_mock)
                material_id, _ = await entity(session, project_id, "Material", ext["material"])
                property_id, _ = await entity(session, project_id, "Property", ext["property"])
                result_id = str(uuid.uuid4())
                await session.execute(text("""insert into results (id, project_id, run_id, entity_id, property_id, value, unit, conditions, fidelity, ext)
                  values (cast(:id as uuid), cast(:project_id as uuid), cast(:run_id as uuid), cast(:entity_id as uuid), cast(:property_id as uuid), :value, :unit, '{}'::jsonb, :fidelity, cast(:ext as jsonb))"""), {"id": result_id, "project_id": project_id, "run_id": run_id, "entity_id": material_id, "property_id": property_id, "value": item["value"], "unit": item["unit"], "fidelity": item["fidelity"], "ext": json.dumps(ext)})
                await emit_event(session, project_id, "result.created", "system", "result", result_id, {"run_id": run_id, "property": ext["property"], "fidelity": item["fidelity"]})
            await session.execute(text("update runs set status='completed', finished_at=now() where id=cast(:id as uuid)"), {"id": run_id})
            await emit_event(session, project_id, "run.completed", "system", "run", run_id, completion_payload(len(parsed), is_mock=is_mock))
            await session.commit()
    except Exception as error:
        async with SessionLocal() as session:
            await session.execute(text("update runs set status='failed', failure=cast(:failure as jsonb), finished_at=now() where id=cast(:id as uuid)"), {"id": run_id, "failure": json.dumps({"detail": str(error)} )})
            await emit_event(session, project_id, "run.status", "system", "run", run_id, {"status": "failed", "detail": str(error)})
            await session.commit()
