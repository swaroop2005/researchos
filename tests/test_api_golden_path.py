import asyncio
import os
import uuid
from pathlib import Path

import httpx
import pytest
from sqlalchemy import text

pytestmark = pytest.mark.integration


async def cleanup_project(project_id: str) -> None:
    """Remove every row created by the integration project, even on assertion failure."""
    from server.infra.db import SessionLocal

    async with SessionLocal() as session:
        params = {"project_id": project_id}
        await session.execute(text("delete from relation_evidence where relation_id in (select id from relations where project_id=cast(:project_id as uuid))"), params)
        await session.execute(text("delete from conflicts where project_id=cast(:project_id as uuid)"), params)
        await session.execute(text("delete from entity_aliases where entity_id in (select id from entities where project_id=cast(:project_id as uuid))"), params)
        await session.execute(text("delete from relations where project_id=cast(:project_id as uuid)"), params)
        await session.execute(text("delete from claims where project_id=cast(:project_id as uuid)"), params)
        await session.execute(text("delete from chunks where project_id=cast(:project_id as uuid)"), params)
        await session.execute(text("delete from source_files where source_id in (select id from sources where project_id=cast(:project_id as uuid))"), params)
        await session.execute(text("delete from sources where project_id=cast(:project_id as uuid)"), params)
        await session.execute(text("delete from agent_jobs where project_id=cast(:project_id as uuid)"), params)
        await session.execute(text("delete from traces where project_id=cast(:project_id as uuid)"), params)
        await session.execute(text("delete from events where project_id=cast(:project_id as uuid)"), params)
        await session.execute(text("delete from memberships where project_id=cast(:project_id as uuid)"), params)
        await session.execute(text("delete from entities where project_id=cast(:project_id as uuid)"), params)
        await session.execute(text("delete from projects where id=cast(:project_id as uuid)"), params)
        await session.commit()


async def golden_path(monkeypatch: pytest.MonkeyPatch) -> None:
    from server.api.main import app
    from server.domain.claims.service import create_agent_claim, create_trace
    from server.infra.db import SessionLocal

    project_id = str(uuid.uuid4())
    try:
        async with SessionLocal() as session:
            await session.execute(text("insert into users (id, email, name) values (cast(:id as uuid), :email, :name) on conflict (id) do nothing"), {"id": "00000000-0000-0000-0000-000000000001", "email": "dev@researchos.local", "name": "ResearchOS Dev"})
            await session.execute(text("insert into projects (id, name, domain_pack) values (cast(:id as uuid), 'Golden path', 'hydrogen-storage@1.0')"), {"id": project_id})
            await session.commit()

        async def fake_extraction(project: str, source_ids: list[str], job_id: str) -> None:
            async with SessionLocal() as session:
                chunk = (await session.execute(text("select id::text, source_id::text, text from chunks where source_id=cast(:source_id as uuid) limit 1"), {"source_id": source_ids[0]})).mappings().one()
                quote = chunk["text"][: min(120, len(chunk["text"]))]
                trace_id = await create_trace(session, project, "extractor", "claims", "test/golden@v1", "test", "reasoning", {}, {"schema_valid": True})
                claim_id = await create_agent_claim(session, project, chunk["source_id"], chunk["id"], {"claim_type": "measurement", "text": "Pack measurement candidate", "fields": {"material": "MgH2", "property": "substitution_energy"}, "supporting_span": {"quote": quote}, "confidence": 0.9}, trace_id)
                await session.execute(text("update agent_jobs set status='completed' where id=cast(:id as uuid)"), {"id": job_id})
                await session.commit()
            _ = claim_id

        monkeypatch.setattr("server.api.routers.claims.run_extraction", fake_extraction)
        pdf = Path("seed/papers/arxiv-1902.05277.pdf").read_bytes()
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            upload = await client.post(f"/api/v1/projects/{project_id}/sources/upload", data={"title": "Golden paper"}, files={"file": ("golden.pdf", pdf, "application/pdf")})
            assert upload.status_code == 202
            source_id = upload.json()["source_id"]
            extraction = await client.post(f"/api/v1/projects/{project_id}/jobs", json={"source_ids": [source_id]})
            assert extraction.status_code == 202
            claims = (await client.get(f"/api/v1/projects/{project_id}/claims?source_id={source_id}")).json()["claims"]
            assert len(claims) == 1
            claim = claims[0]
            assert claim["status"] == "proposed" and claim["trace_id"] and claim["supporting_span"]["quote"]
            verified = await client.post(f"/api/v1/projects/{project_id}/claims/{claim['id']}/verify", json={})
            assert verified.status_code == 200
            graph = (await client.get(f"/api/v1/projects/{project_id}/graph/neighborhood")).json()
            assert any(edge["state"] == "verified" for edge in graph["edges"])
            material = next(node for node in graph["nodes"] if node["canonical_name"] == "MgH2")
            inspector = await client.get(f"/api/v1/projects/{project_id}/graph/inspect/{material['id']}")
            assert inspector.status_code == 200
            assert inspector.json()["relations"] == [{"id": graph["edges"][0]["id"], "predicate": "has_property", "related_entity": "substitution_energy", "evidence_count": 1, "state": "verified"}]

        async with SessionLocal() as session:
            event_types = set((await session.execute(text("select type from events where project_id=cast(:project_id as uuid)"), {"project_id": project_id})).scalars())
            assert {"source.created", "claim.created", "claim.verified", "relation.updated"}.issubset(event_types)
    finally:
        await cleanup_project(project_id)


@pytest.mark.skipif(os.getenv("RUN_INTEGRATION") != "1", reason="requires migrated PostgreSQL")
def test_upload_extract_verify_graph_golden_path(monkeypatch: pytest.MonkeyPatch) -> None:
    asyncio.run(golden_path(monkeypatch))
