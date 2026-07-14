"""M0 seed entrypoint. M1 adds PDF ingestion and optional arXiv fetching."""

import asyncio
from pathlib import Path

from sqlalchemy import text

from server.domain.sources.service import create_source, ensure_demo_project, ingest_source
from server.infra.db import SessionLocal


async def seed() -> None:
    papers = sorted(Path("seed/papers").glob("*.pdf"))
    async with SessionLocal() as session:
        project_id = await ensure_demo_project(session)
        for paper in papers:
            existing = await session.scalar(text("select count(*) from sources where project_id = cast(:project_id as uuid) and title = :title"), {"project_id": project_id, "title": paper.stem})
            if existing:
                print(f"Skipping {paper.name}; already seeded.")
                continue
            source_id = await create_source(session, project_id, paper.stem, paper.name, paper.read_bytes(), {"arxiv": paper.stem.removeprefix("arxiv-")})
            result = await ingest_source(session, project_id, source_id, paper.read_bytes())
            print(f"Ingested {paper.name}: {result.chunks} chunks, {result.embeddings} embeddings")


def main() -> None:
    asyncio.run(seed())


if __name__ == "__main__":
    main()
