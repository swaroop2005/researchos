import json
import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from server.domain.hypotheses.service import run_hypothesis_draft
from server.domain.sources.service import DEV_USER_ID, emit_event
from server.infra.db import get_session

router = APIRouter(prefix="/api/v1/projects/{project_id}/hypotheses", tags=["hypotheses"])


class DraftRequest(BaseModel):
    entity_ids: list[str] = Field(default_factory=list)


class HypothesisEdit(BaseModel):
    statement: str | None = None
    mechanism: str | None = None
    observable: dict | None = None


@router.post("/draft", status_code=202)
async def draft(project_id: str, payload: DraftRequest, background_tasks: BackgroundTasks, session: AsyncSession = Depends(get_session)) -> dict:
    job_id = str(uuid.uuid4())
    await session.execute(text("""insert into agent_jobs (id, project_id, agent, focus) values
      (cast(:id as uuid), cast(:project_id as uuid), 'hypothesist', cast(:focus as jsonb))"""), {"id": job_id, "project_id": project_id, "focus": json.dumps({"entity_ids": payload.entity_ids})})
    await emit_event(session, project_id, "job.status", f"user:{DEV_USER_ID}", "agent_job", job_id, {"status": "queued"})
    await session.commit()
    background_tasks.add_task(run_hypothesis_draft, project_id, job_id, payload.entity_ids)
    return {"job_id": job_id, "status": "queued"}


@router.get("")
async def list_hypotheses(project_id: str, session: AsyncSession = Depends(get_session)) -> dict:
    hypotheses = (await session.execute(text("select id::text, statement, mechanism, observable, status, created_by, trace_id::text from hypotheses where project_id=cast(:project_id as uuid) order by created_at desc"), {"project_id": project_id})).mappings().all()
    output = []
    for hypothesis in hypotheses:
        evidence = (await session.execute(text("""select he.stance, c.id::text, c.text, c.status from hypothesis_evidence he join claims c on c.id=he.claim_id
          where he.hypothesis_id=cast(:id as uuid)"""), {"id": hypothesis["id"]})).mappings().all()
        output.append({**dict(hypothesis), "evidence": [dict(item) for item in evidence]})
    return {"hypotheses": output}


@router.post("/{hypothesis_id}/edit")
async def edit(project_id: str, hypothesis_id: str, payload: HypothesisEdit, session: AsyncSession = Depends(get_session)) -> dict:
    result = await session.execute(text("""update hypotheses set statement=coalesce(:statement, statement), mechanism=coalesce(:mechanism, mechanism),
      observable=coalesce(cast(:observable as jsonb), observable), version=version+1 where id=cast(:id as uuid) and project_id=cast(:project_id as uuid) returning id::text"""), {"statement": payload.statement, "mechanism": payload.mechanism, "observable": json.dumps(payload.observable) if payload.observable else None, "id": hypothesis_id, "project_id": project_id})
    if not result.scalar():
        raise HTTPException(404, "Hypothesis not found")
    await emit_event(session, project_id, "hypothesis.updated", f"user:{DEV_USER_ID}", "hypothesis", hypothesis_id, {})
    await session.commit()
    return {"id": hypothesis_id}


@router.post("/{hypothesis_id}/activate")
async def activate(project_id: str, hypothesis_id: str, session: AsyncSession = Depends(get_session)) -> dict:
    result = await session.execute(text("update hypotheses set status='active' where id=cast(:id as uuid) and project_id=cast(:project_id as uuid) and status='draft' returning id::text"), {"id": hypothesis_id, "project_id": project_id})
    if not result.scalar():
        raise HTTPException(409, "Hypothesis is not a draft")
    await emit_event(session, project_id, "hypothesis.activated", f"user:{DEV_USER_ID}", "hypothesis", hypothesis_id, {})
    await session.commit()
    return {"id": hypothesis_id, "status": "active"}
