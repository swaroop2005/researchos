import hashlib
import json
import re
import uuid
from dataclasses import dataclass
from pathlib import Path

import fitz
from openai import AsyncOpenAI
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from server.infra.config import settings

STORAGE_ROOT = Path("data/objects")
CHUNK_WORDS = 800
DEV_USER_ID = "00000000-0000-0000-0000-000000000001"


@dataclass(frozen=True)
class IngestResult:
    source_id: str
    chunks: int
    embeddings: int


def object_key(data: bytes, suffix: str = ".pdf") -> tuple[str, str]:
    digest = hashlib.sha256(data).hexdigest()
    return digest, f"sha256/{digest[:2]}/{digest[2:4]}/{digest}{suffix}"


def save_pdf(data: bytes) -> tuple[str, str]:
    digest, key = object_key(data)
    destination = STORAGE_ROOT / key
    destination.parent.mkdir(parents=True, exist_ok=True)
    if not destination.exists():
        destination.write_bytes(data)
    return digest, key


def read_pdf(data: bytes) -> str:
    document = fitz.open(stream=data, filetype="pdf")
    pages = [page.get_text("text") for page in document]
    return "\n\n".join(f"[Page {index + 1}]\n{page.strip()}" for index, page in enumerate(pages))


def chunk_text(text_value: str, words_per_chunk: int = CHUNK_WORDS) -> list[tuple[str, int, int]]:
    words = list(re.finditer(r"\S+", text_value))
    if not words:
        return []
    chunks: list[tuple[str, int, int]] = []
    for offset in range(0, len(words), words_per_chunk):
        batch = words[offset : offset + words_per_chunk]
        start, end = batch[0].start(), batch[-1].end()
        chunks.append((text_value[start:end], start, end))
    return chunks


async def emit_event(
    session: AsyncSession, project_id: str, event_type: str, actor: str, object_type: str, object_id: str, payload: dict
) -> None:
    await session.execute(
        text("""insert into events (project_id, type, actor, object_type, object_id, payload)
                 values (:project_id, :type, :actor, :object_type, cast(:object_id as uuid), cast(:payload as jsonb))"""),
        {"project_id": project_id, "type": event_type, "actor": actor, "object_type": object_type, "object_id": object_id, "payload": json.dumps(payload)},
    )


async def create_source(session: AsyncSession, project_id: str, title: str, filename: str, pdf: bytes, external_ids: dict | None = None) -> str:
    digest, key = save_pdf(pdf)
    source_id = str(uuid.uuid4())
    await session.execute(
        text("""insert into sources (id, project_id, kind, title, external_ids, pdf_status, created_by)
                 values (cast(:id as uuid), cast(:project_id as uuid), 'paper', :title, cast(:external_ids as jsonb), 'pending', :created_by)"""),
        {"id": source_id, "project_id": project_id, "title": title, "external_ids": json.dumps(external_ids or {}), "created_by": f"user:{DEV_USER_ID}"},
    )
    await session.execute(
        text("""insert into source_files (source_id, sha256, mime, bytes, storage_key)
                 values (cast(:source_id as uuid), :sha256, 'application/pdf', :bytes, :storage_key)"""),
        {"source_id": source_id, "sha256": digest, "bytes": len(pdf), "storage_key": key},
    )
    await emit_event(session, project_id, "source.created", f"user:{DEV_USER_ID}", "source", source_id, {"title": title, "filename": filename})
    await session.commit()
    return source_id


async def embed_chunks(chunks: list[str]) -> list[list[float] | None]:
    if not settings.openai_api_key:
        return [None] * len(chunks)
    client = AsyncOpenAI(api_key=settings.openai_api_key)
    response = await client.embeddings.create(model=settings.embed_model, input=chunks, dimensions=1024)
    return [item.embedding for item in response.data]


async def ingest_source(session: AsyncSession, project_id: str, source_id: str, pdf: bytes) -> IngestResult:
    try:
        extracted = read_pdf(pdf)
        chunks = chunk_text(extracted)
        vectors = await embed_chunks([chunk[0] for chunk in chunks])
        for ordinal, ((chunk_value, start, end), vector) in enumerate(zip(chunks, vectors)):
            params = {"project_id": project_id, "source_id": source_id, "ordinal": ordinal, "text": chunk_value, "start": start, "end": end, "embedding": json.dumps(vector) if vector else None}
            await session.execute(
                text("""insert into chunks (project_id, source_id, ordinal, text, char_start, char_end, embedding)
                         values (cast(:project_id as uuid), cast(:source_id as uuid), :ordinal, :text, :start, :end, cast(:embedding as vector))"""),
                params,
            )
        await session.execute(text("update sources set pdf_status = 'ready' where id = cast(:source_id as uuid)"), {"source_id": source_id})
        await emit_event(session, project_id, "source.ingested", "system", "source", source_id, {"chunks": len(chunks), "embeddings": sum(vector is not None for vector in vectors)})
        await session.commit()
        return IngestResult(source_id=source_id, chunks=len(chunks), embeddings=sum(vector is not None for vector in vectors))
    except Exception as error:
        await session.rollback()
        await session.execute(text("update sources set pdf_status = 'failed' where id = cast(:source_id as uuid)"), {"source_id": source_id})
        await emit_event(session, project_id, "source.ingestion_failed", "system", "source", source_id, {"detail": str(error)[:500]})
        await session.commit()
        raise


async def ensure_demo_project(session: AsyncSession) -> str:
    project_id = "00000000-0000-0000-0000-000000000010"
    await session.execute(text("insert into users (id, email, name) values (cast(:id as uuid), :email, :name) on conflict (id) do nothing"), {"id": DEV_USER_ID, "email": "dev@researchos.local", "name": "ResearchOS Dev"})
    inserted = await session.execute(text("""insert into projects (id, name, research_question, domain_pack) values
       (cast(:id as uuid), 'MgH2 Destabilization', 'How can MgH2 be destabilized for practical hydrogen storage?', 'hydrogen-storage@1.0')
       on conflict (id) do nothing returning id::text"""), {"id": project_id})
    if inserted.scalar_one_or_none():
        await emit_event(
            session,
            project_id,
            "project.created",
            f"user:{DEV_USER_ID}",
            "project",
            project_id,
            {
                "name": "MgH2 Destabilization",
                "research_question": "How can MgH2 be destabilized for practical hydrogen storage?",
            },
        )
    await session.execute(text("insert into memberships (project_id, user_id, role) values (cast(:project_id as uuid), cast(:user_id as uuid), 'owner') on conflict do nothing"), {"project_id": project_id, "user_id": DEV_USER_ID})
    await session.commit()
    return project_id
