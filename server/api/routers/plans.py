import json
import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from server.domain.plans.service import create_plan, run_plan_fill, update_plan
from server.domain.results.service import comparison_data, run_interpretation
from server.domain.runs.service import create_run
from server.domain.sources.service import DEV_USER_ID, emit_event
from server.infra.db import get_session

router = APIRouter(prefix="/api/v1/projects/{project_id}", tags=["plans"])


class PlanCreate(BaseModel):
    hypothesis_id: str
    fidelity: str = "ml_potential"


class PlanUpdate(BaseModel):
    parameters: list[dict]
    fidelity: str


class ExecuteRequest(BaseModel):
    adapter: str = "local-ase"


@router.post("/plans", status_code=201)
async def create(project_id: str, payload: PlanCreate, background_tasks: BackgroundTasks, session: AsyncSession = Depends(get_session)) -> dict:
    try:
        plan_id = await create_plan(session, project_id, payload.hypothesis_id, payload.fidelity)
    except LookupError as error:
        raise HTTPException(404, str(error)) from error
    except ValueError as error:
        raise HTTPException(409, detail={"code": str(error)}) from error
    job_id = str(uuid.uuid4())
    await session.execute(text("""insert into agent_jobs (id, project_id, agent, focus) values
      (cast(:id as uuid), cast(:project_id as uuid), 'planner', cast(:focus as jsonb))"""), {"id": job_id, "project_id": project_id, "focus": json.dumps({"plan_id": plan_id, "template": "substitution_energy_screen"})})
    await emit_event(session, project_id, "job.status", f"user:{DEV_USER_ID}", "agent_job", job_id, {"status": "queued"})
    await session.commit()
    background_tasks.add_task(run_plan_fill, project_id, plan_id, job_id)
    return {"plan_id": plan_id, "job_id": job_id, "status": "queued"}


@router.get("/plans")
async def list_plans(project_id: str, session: AsyncSession = Depends(get_session)) -> dict:
    rows = (await session.execute(text("""select p.id::text, p.hypothesis_id::text, p.template_id, p.fidelity, p.parameters, p.status,
      h.statement as hypothesis_statement from experiment_plans p join hypotheses h on h.id=p.hypothesis_id where p.project_id=cast(:project_id as uuid) order by p.created_at desc"""), {"project_id": project_id})).mappings().all()
    return {"plans": [dict(row) for row in rows]}


@router.post("/plans/{plan_id}/edit")
async def edit(project_id: str, plan_id: str, payload: PlanUpdate, session: AsyncSession = Depends(get_session)) -> dict:
    try:
        await update_plan(session, project_id, plan_id, payload.parameters, payload.fidelity)
        return {"id": plan_id}
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    except LookupError as error:
        raise HTTPException(409, str(error)) from error


@router.post("/plans/{plan_id}/execute", status_code=202)
async def execute(project_id: str, plan_id: str, payload: ExecuteRequest) -> dict:
    try:
        return {"run_ids": [await create_run(project_id, plan_id, payload.adapter)]}
    except LookupError as error:
        raise HTTPException(404, str(error)) from error


@router.get("/plans/{plan_id}/runs")
async def runs(project_id: str, plan_id: str, session: AsyncSession = Depends(get_session)) -> dict:
    rows = (await session.execute(text("select id::text, status, adapter, fidelity, params, failure, started_at, finished_at from runs where project_id=cast(:project_id as uuid) and plan_id=cast(:plan_id as uuid) order by created_at desc"), {"project_id": project_id, "plan_id": plan_id})).mappings().all()
    return {"runs": [dict(row) for row in rows]}


@router.get("/runs/{run_id}/results")
async def results(project_id: str, run_id: str, session: AsyncSession = Depends(get_session)) -> dict:
    rows = (await session.execute(text("select id::text, value, unit, uncertainty, conditions, fidelity, ext from results where project_id=cast(:project_id as uuid) and run_id=cast(:run_id as uuid)"), {"project_id": project_id, "run_id": run_id})).mappings().all()
    return {"results": [dict(row) for row in rows]}


@router.get("/plans/{plan_id}/comparison")
async def comparison(project_id: str, plan_id: str, run_id: str | None = None, session: AsyncSession = Depends(get_session)) -> dict:
    try:
        return await comparison_data(session, project_id, plan_id, run_id)
    except LookupError as error:
        raise HTTPException(404, str(error)) from error


@router.post("/plans/{plan_id}/interpret", status_code=202)
async def interpret(project_id: str, plan_id: str, background_tasks: BackgroundTasks, session: AsyncSession = Depends(get_session)) -> dict:
    exists = await session.scalar(text("select count(*) from experiment_plans where id=cast(:id as uuid) and project_id=cast(:project_id as uuid)"), {"id": plan_id, "project_id": project_id})
    if not exists:
        raise HTTPException(404, "Plan not found")
    job_id = str(uuid.uuid4())
    await session.execute(text("""insert into agent_jobs (id, project_id, agent, focus) values
      (cast(:id as uuid), cast(:project_id as uuid), 'analyst', cast(:focus as jsonb))"""), {"id": job_id, "project_id": project_id, "focus": json.dumps({"plan_id": plan_id})})
    await emit_event(session, project_id, "job.status", f"user:{DEV_USER_ID}", "agent_job", job_id, {"status": "queued"})
    await session.commit()
    background_tasks.add_task(run_interpretation, project_id, plan_id, job_id)
    return {"job_id": job_id, "status": "queued"}
