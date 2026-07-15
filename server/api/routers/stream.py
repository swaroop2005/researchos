import asyncio
import json
from collections.abc import AsyncIterator

from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from sqlalchemy import text

from server.infra.db import SessionLocal

router = APIRouter(prefix="/api/v1/projects/{project_id}", tags=["stream"])


async def event_stream(project_id: str) -> AsyncIterator[str]:
    sequence = 0
    while True:
        async with SessionLocal() as session:
            rows = (await session.execute(text("""select seq, type, object_type, object_id::text, payload
                from events where project_id=cast(:project_id as uuid) and seq > :sequence order by seq"""), {"project_id": project_id, "sequence": sequence})).mappings().all()
        for row in rows:
            sequence = row["seq"]
            event = "run.log" if row["type"] == "run.log" else "job.status" if row["type"] == "job.status" else "object.created" if row["type"].endswith(".created") else "object.updated"
            data = {"seq": row["seq"], "type": row["object_type"], "id": row["object_id"], "event_type": row["type"], "payload": row["payload"]}
            yield f"event: {event}\ndata: {json.dumps(data)}\n\n"
        yield ": keepalive\n\n"
        await asyncio.sleep(1)


@router.get("/stream")
async def stream(project_id: str) -> StreamingResponse:
    return StreamingResponse(event_stream(project_id), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
