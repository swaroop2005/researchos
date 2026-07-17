import json

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from server.ai.gateway import structured_output
from server.domain.claims.service import create_trace
from server.domain.sources.service import DEV_USER_ID, emit_event
from server.infra.config import settings
from server.infra.db import get_session

DEMO_PROJECT_ID = "00000000-0000-0000-0000-000000000010"
QUERY_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["queries"], "properties": {"queries": {"type": "array", "minItems": 2, "maxItems": 3, "items": {"type": "string", "maxLength": 180}}}}

router = APIRouter(prefix="/api/v1/projects", tags=["projects"])


class ProjectCreate(BaseModel):
    research_question: str = Field(min_length=8, max_length=500)


def generated_name(question: str) -> str:
    words = question.strip().rstrip("?.!").split()
    title_words = [
        word
        if any(character.isdigit() for character in word) or (any(character.islower() for character in word) and any(character.isupper() for character in word))
        else word.capitalize()
        for word in words[:5]
    ]
    suffix = "…" if len(words) > 5 else ""
    return " ".join(title_words) + suffix or "Untitled Research"


@router.get("/{project_id}")
async def get_project(project_id: str, session: AsyncSession = Depends(get_session)) -> dict:
    row = (await session.execute(text("select id::text, name, research_question, domain_pack from projects where id=cast(:id as uuid)"), {"id": project_id})).mappings().first()
    if not row:
        raise HTTPException(404, "Project not found")
    return dict(row)


@router.post("", status_code=201)
async def create_project(payload: ProjectCreate, session: AsyncSession = Depends(get_session)) -> dict:
    existing = await session.scalar(text("select count(*) from projects where id=cast(:id as uuid)"), {"id": DEMO_PROJECT_ID})
    if existing:
        raise HTTPException(409, "The single MVP project already exists")
    name = generated_name(payload.research_question)
    await session.execute(text("insert into users (id, email, name) values (cast(:id as uuid), :email, :name) on conflict (id) do nothing"), {"id": DEV_USER_ID, "email": "dev@researchos.local", "name": "ResearchOS Dev"})
    await session.execute(text("""insert into projects (id, name, research_question, domain_pack) values
      (cast(:id as uuid), :name, :question, 'hydrogen-storage@1.0')"""), {"id": DEMO_PROJECT_ID, "name": name, "question": payload.research_question})
    await session.execute(text("insert into memberships (project_id, user_id, role) values (cast(:project_id as uuid), cast(:user_id as uuid), 'owner')"), {"project_id": DEMO_PROJECT_ID, "user_id": DEV_USER_ID})
    await emit_event(session, DEMO_PROJECT_ID, "project.created", f"user:{DEV_USER_ID}", "project", DEMO_PROJECT_ID, {"name": name, "research_question": payload.research_question})
    await session.commit()
    return {"id": DEMO_PROJECT_ID, "name": name, "research_question": payload.research_question}


@router.post("/{project_id}/literature-query-suggestions")
async def suggest_literature_queries(project_id: str, session: AsyncSession = Depends(get_session)) -> dict:
    project = (await session.execute(text("select research_question from projects where id=cast(:id as uuid)"), {"id": project_id})).mappings().first()
    if not project:
        raise HTTPException(404, "Project not found")
    # Suggestions are an optional assist. A fresh clone without credentials must
    # keep the empty literature state usable rather than surfacing a gateway error.
    if not settings.openai_api_key:
        return {"queries": []}
    result = await structured_output(system="Derive 2-3 concise arXiv search queries from the research question. Return only queries; do not invent papers, results, or citations.", user=str(project["research_question"]), schema_name="arxiv_queries", schema=QUERY_SCHEMA, tier="fast", task_label="literature query suggestions")
    trace_id = await create_trace(session, project_id, "librarian", "query_suggestions", "librarian/query_suggestions@v1", result.model, "fast", result.output, {"schema_valid": True}, result.latency_ms, result.tokens_in, result.tokens_out)
    await session.commit()
    return {"queries": result.output["queries"], "trace_id": trace_id}
