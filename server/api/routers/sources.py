import asyncio
import re
import xml.etree.ElementTree as element_tree
from pathlib import Path

import httpx
from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from server.domain.sources.service import STORAGE_ROOT, create_source, ingest_source
from server.infra.db import SessionLocal, get_session

router = APIRouter(prefix="/api/v1/projects/{project_id}/sources", tags=["sources"])


class ArxivRequest(BaseModel):
    arxiv_id: str = Field(pattern=r"^\d{4}\.\d{4,5}(v\d+)?$")


async def ingest_background(project_id: str, source_id: str, pdf: bytes) -> None:
    async with SessionLocal() as session:
        await ingest_source(session, project_id, source_id, pdf)


@router.get("")
async def list_sources(project_id: str, session: AsyncSession = Depends(get_session)) -> dict:
    rows = (await session.execute(text("""select s.id::text, s.title, s.authors, s.year, s.venue, s.external_ids,
        s.pdf_status, s.triage, s.created_at, count(c.id) as chunk_count
        from sources s left join chunks c on c.source_id = s.id where s.project_id = cast(:project_id as uuid)
        group by s.id order by s.created_at desc"""), {"project_id": project_id})).mappings().all()
    return {"sources": [dict(row) for row in rows]}


@router.get("/{source_id}")
async def get_source(project_id: str, source_id: str, session: AsyncSession = Depends(get_session)) -> dict:
    source = (await session.execute(text("""select id::text, title, authors, year, venue, abstract, external_ids, pdf_status
        from sources where id = cast(:source_id as uuid) and project_id = cast(:project_id as uuid)"""), {"project_id": project_id, "source_id": source_id})).mappings().first()
    if not source:
        raise HTTPException(404, "Source not found")
    chunks = (await session.execute(text("""select id::text, ordinal, section, text, char_start, char_end, is_table
        from chunks where source_id = cast(:source_id as uuid) order by ordinal"""), {"source_id": source_id})).mappings().all()
    return {"source": dict(source), "chunks": [dict(chunk) for chunk in chunks]}


@router.get("/{source_id}/file")
async def get_source_file(project_id: str, source_id: str, session: AsyncSession = Depends(get_session)) -> FileResponse:
    row = (await session.execute(text("""select sf.storage_key, s.title from source_files sf join sources s on s.id = sf.source_id
        where s.id = cast(:source_id as uuid) and s.project_id = cast(:project_id as uuid)"""), {"project_id": project_id, "source_id": source_id})).mappings().first()
    if not row or not (STORAGE_ROOT / row["storage_key"]).exists():
        raise HTTPException(404, "PDF not found")
    return FileResponse(STORAGE_ROOT / row["storage_key"], media_type="application/pdf", filename=f"{row['title']}.pdf")


@router.post("/upload", status_code=202)
async def upload_source(
    project_id: str,
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    title: str | None = Form(None),
    session: AsyncSession = Depends(get_session),
) -> dict:
    if file.content_type not in {"application/pdf", "application/x-pdf"}:
        raise HTTPException(415, "Only PDF uploads are supported")
    pdf = await file.read()
    if not pdf.startswith(b"%PDF"):
        raise HTTPException(422, "Upload is not a valid PDF")
    source_id = await create_source(session, project_id, title or Path(file.filename or "Untitled paper").stem, file.filename or "paper.pdf", pdf)
    background_tasks.add_task(ingest_background, project_id, source_id, pdf)
    return {"source_id": source_id, "status": "pending"}


@router.post("/arxiv", status_code=202)
async def import_arxiv(project_id: str, request: ArxivRequest, background_tasks: BackgroundTasks, session: AsyncSession = Depends(get_session)) -> dict:
    arxiv_id = request.arxiv_id
    async with httpx.AsyncClient(timeout=30, follow_redirects=True) as client:
        metadata = await client.get(f"https://export.arxiv.org/api/query?id_list={arxiv_id}")
        metadata.raise_for_status()
        root = element_tree.fromstring(metadata.text)
        namespace = {"atom": "http://www.w3.org/2005/Atom"}
        title_node = root.find("atom:entry/atom:title", namespace)
        if title_node is None:
            raise HTTPException(404, "arXiv record not found")
        title = re.sub(r"\s+", " ", title_node.text or arxiv_id).strip()
        pdf_response = await client.get(f"https://arxiv.org/pdf/{arxiv_id}.pdf")
        pdf_response.raise_for_status()
    source_id = await create_source(session, project_id, title, f"arxiv-{arxiv_id}.pdf", pdf_response.content, {"arxiv": arxiv_id})
    background_tasks.add_task(ingest_background, project_id, source_id, pdf_response.content)
    return {"source_id": source_id, "status": "pending"}
