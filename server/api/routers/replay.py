from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from server.domain.replay.service import replay_data
from server.infra.db import get_session

router = APIRouter(prefix="/api/v1/projects/{project_id}/replay", tags=["replay"])


@router.get("")
async def replay(project_id: str, seq: int | None = None, session: AsyncSession = Depends(get_session)) -> dict:
    return await replay_data(session, project_id, seq)


@router.get("/inspect/{object_type}/{object_id}")
async def inspect(project_id: str, object_type: str, object_id: str, session: AsyncSession = Depends(get_session)) -> dict:
    queries = {
        "project": "select name, research_question, domain_pack from projects where id=cast(:id as uuid)",
        "source": "select title, authors, year, venue, external_ids from sources where id=cast(:id as uuid) and project_id=cast(:project_id as uuid)",
        "claim": "select c.text, c.status, c.supporting_span, c.fields, s.title as source_title from claims c join sources s on s.id=c.source_id where c.id=cast(:id as uuid) and c.project_id=cast(:project_id as uuid)",
        "hypothesis": "select statement, mechanism, observable, status from hypotheses where id=cast(:id as uuid) and project_id=cast(:project_id as uuid)",
        "experiment_plan": "select template_id, fidelity, parameters, outcome_map, status from experiment_plans where id=cast(:id as uuid) and project_id=cast(:project_id as uuid)",
        "run": "select status, adapter, fidelity, params, failure, started_at, finished_at from runs where id=cast(:id as uuid) and project_id=cast(:project_id as uuid)",
        "result": "select value, unit, uncertainty, fidelity, ext from results where id=cast(:id as uuid) and project_id=cast(:project_id as uuid)",
        "agent_job": "select agent, focus, status, attempts, trace_id::text, error from agent_jobs where id=cast(:id as uuid) and project_id=cast(:project_id as uuid)",
    }
    query = queries.get(object_type)
    if not query:
        raise HTTPException(404, "Replay object is not inspectable")
    row = (await session.execute(text(query), {"id": object_id, "project_id": project_id})).mappings().first()
    if not row:
        raise HTTPException(404, "Replay object not found")
    return {"kind": object_type, "object": dict(row)}
