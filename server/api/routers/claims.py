import json
import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from server.ai.agents.extractor import run_extraction
from server.domain.claims.service import transition_claim
from server.domain.sources.service import emit_event
from server.infra.db import get_session

router = APIRouter(prefix="/api/v1/projects/{project_id}", tags=["claims"])


class ExtractionRequest(BaseModel):
    source_ids: list[str]


class VerifyRequest(BaseModel):
    edits: dict | None = None
    note: str | None = None


@router.post("/jobs", status_code=202)
async def create_job(project_id: str, payload: ExtractionRequest, background_tasks: BackgroundTasks, session: AsyncSession = Depends(get_session)) -> dict:
    job_id = str(uuid.uuid4())
    await session.execute(text("""insert into agent_jobs (id, project_id, agent, focus, status) values
      (cast(:id as uuid), cast(:project_id as uuid), 'extractor', cast(:focus as jsonb), 'queued')"""), {"id": job_id, "project_id": project_id, "focus": json.dumps({"source_ids": payload.source_ids})})
    await emit_event(session, project_id, "job.status", "user:00000000-0000-0000-0000-000000000001", "agent_job", job_id, {"status": "queued"})
    await session.commit()
    background_tasks.add_task(run_extraction, project_id, payload.source_ids, job_id)
    return {"job_id": job_id, "status": "queued"}


@router.get("/jobs/{job_id}")
async def get_job(project_id: str, job_id: str, session: AsyncSession = Depends(get_session)) -> dict:
    row = (await session.execute(text("""select id::text, agent, focus, status, attempts, trace_id::text, error, created_at
        from agent_jobs where id=cast(:id as uuid) and project_id=cast(:project_id as uuid)"""), {"id": job_id, "project_id": project_id})).mappings().first()
    if not row:
        raise HTTPException(404, "Job not found")
    return dict(row)


@router.get("/claims")
async def list_claims(project_id: str, source_id: str | None = None, session: AsyncSession = Depends(get_session)) -> dict:
    rows = (await session.execute(text("""select c.id::text, c.source_id::text, c.chunk_id::text, c.claim_type, c.text, c.fields, c.supporting_span, c.confidence, c.status, c.trace_id::text
      from claims c where c.project_id=cast(:project_id as uuid) and (cast(:source_id as uuid) is null or c.source_id=cast(:source_id as uuid)) order by c.created_at"""), {"project_id": project_id, "source_id": source_id})).mappings().all()
    claims = []
    for row in rows:
        claim = dict(row)
        fields = dict(claim["fields"])
        fields["entailment_status"] = {"checked": "check: passed", "failed": "check: not confirmed"}.get(fields.get("entailment_status"), fields.get("entailment_status", "unchecked"))  # type: ignore[arg-type]
        claim["fields"] = fields
        claims.append(claim)
    return {"claims": claims}


@router.post("/claims/{claim_id}/verify")
async def verify_claim(project_id: str, claim_id: str, payload: VerifyRequest, session: AsyncSession = Depends(get_session)) -> dict:
    try:
        return {"claim": await transition_claim(session, project_id, claim_id, "verify", payload.edits)}
    except LookupError as error:
        raise HTTPException(404, str(error)) from error
    except ValueError as error:
        raise HTTPException(409, detail={"code": str(error)}) from error


@router.post("/claims/{claim_id}/reject")
async def reject_claim(project_id: str, claim_id: str, session: AsyncSession = Depends(get_session)) -> dict:
    try:
        return {"claim": await transition_claim(session, project_id, claim_id, "reject")}
    except LookupError as error:
        raise HTTPException(404, str(error)) from error


@router.post("/claims/{claim_id}/edit")
async def edit_claim(project_id: str, claim_id: str, payload: VerifyRequest, session: AsyncSession = Depends(get_session)) -> dict:
    try:
        return {"claim": await transition_claim(session, project_id, claim_id, "edit", payload.edits)}
    except LookupError as error:
        raise HTTPException(404, str(error)) from error
