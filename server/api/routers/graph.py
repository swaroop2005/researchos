from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from server.infra.db import get_session

router = APIRouter(prefix="/api/v1/projects/{project_id}/graph", tags=["graph"])


@router.get("/neighborhood")
async def neighborhood(project_id: str, entity: str | None = None, hops: int = 2, verified_only: bool = False, session: AsyncSession = Depends(get_session)) -> dict:
    nodes = (await session.execute(text("""select id::text, entity_type, canonical_name, ext from entities
      where project_id=cast(:project_id as uuid) and merged_into is null order by canonical_name"""), {"project_id": project_id})).mappings().all()
    relation_rows = (await session.execute(text("""select r.id::text, r.src::text, r.dst::text, r.predicate, r.qualifiers, r.evidence_count, r.conflict,
        array_agg(c.id::text) as claim_ids, bool_or(c.status='verified') as has_verified, bool_or(c.status='proposed') as has_proposed
        from relations r join relation_evidence re on re.relation_id=r.id join claims c on c.id=re.claim_id
        where r.project_id=cast(:project_id as uuid) group by r.id"""), {"project_id": project_id})).mappings().all()
    edges = []
    for row in relation_rows:
        if verified_only and not row["has_verified"]:
            continue
        edges.append({**dict(row), "state": "verified" if row["has_verified"] else "proposed", "dashed": bool(row["conflict"])})
    conflicts = (await session.execute(text("""select f.id::text, f.claim_a::text, f.claim_b::text, f.delta,
       a.fields->>'material_entity_id' as src, a.fields->>'property_entity_id' as dst from conflicts f join claims a on a.id=f.claim_a
       where f.project_id=cast(:project_id as uuid) and f.status='open'"""), {"project_id": project_id})).mappings().all()
    for conflict in conflicts:
        if conflict["src"] and conflict["dst"]:
            edges.append({"id": f"conflict:{conflict['id']}", "src": conflict["src"], "dst": conflict["dst"], "predicate": "contradicts", "qualifiers": conflict["delta"], "evidence_count": 2, "claim_ids": [conflict["claim_a"], conflict["claim_b"]], "state": "conflict", "conflict": True, "dashed": True})
    return {"nodes": [dict(node) for node in nodes], "edges": edges, "truncated": False, "hops": hops, "entity": entity}


@router.get("/inspect/{object_id}")
async def inspect_graph_object(project_id: str, object_id: str, session: AsyncSession = Depends(get_session)) -> dict:
    if object_id.startswith("conflict:"):
        conflict = (await session.execute(text("""select id::text, delta, claim_a::text, claim_b::text from conflicts
          where id=cast(:id as uuid) and project_id=cast(:project_id as uuid)"""), {"id": object_id.removeprefix("conflict:"), "project_id": project_id})).mappings().first()
        if not conflict:
            raise HTTPException(404, "Conflict not found")
        claims = (await session.execute(text("""select c.id::text, c.text, c.status, c.supporting_span, s.title as source_title
          from claims c join sources s on s.id=c.source_id where c.id in (cast(:a as uuid), cast(:b as uuid))"""), {"a": conflict["claim_a"], "b": conflict["claim_b"]})).mappings().all()
        return {"kind": "conflict", "object": {"predicate": "contradicts", "delta": conflict["delta"]}, "claims": [dict(claim) for claim in claims]}
    relation = (await session.execute(text("""select r.id::text, r.predicate, r.qualifiers, r.evidence_count, r.conflict,
      src.canonical_name as source, dst.canonical_name as target from relations r join entities src on src.id=r.src join entities dst on dst.id=r.dst
      where r.id=cast(:id as uuid) and r.project_id=cast(:project_id as uuid)"""), {"id": object_id.removeprefix("conflict:"), "project_id": project_id})).mappings().first()
    if relation:
        claims = (await session.execute(text("""select c.id::text, c.text, c.status, c.supporting_span, s.title as source_title
          from relation_evidence re join claims c on c.id=re.claim_id join sources s on s.id=c.source_id where re.relation_id=cast(:id as uuid)"""), {"id": object_id})).mappings().all()
        return {"kind": "edge", "object": dict(relation), "claims": [dict(claim) for claim in claims]}
    node = (await session.execute(text("select id::text, entity_type, canonical_name, ext from entities where id=cast(:id as uuid) and project_id=cast(:project_id as uuid)"), {"id": object_id, "project_id": project_id})).mappings().first()
    if not node:
        raise HTTPException(404, "Graph object not found")
    relation_rows = (await session.execute(text("""select r.id::text, r.src::text, r.dst::text, r.predicate, r.evidence_count,
      src.canonical_name as source, dst.canonical_name as target,
      bool_or(c.status='verified') as has_verified, bool_or(c.status='proposed') as has_proposed
      from relations r join relation_evidence re on re.relation_id=r.id join claims c on c.id=re.claim_id
      join entities src on src.id=r.src join entities dst on dst.id=r.dst
      where r.project_id=cast(:project_id as uuid) and (r.src=cast(:id as uuid) or r.dst=cast(:id as uuid))
      group by r.id, src.canonical_name, dst.canonical_name order by r.evidence_count desc, r.id"""), {"project_id": project_id, "id": object_id})).mappings().all()
    relations = [{
        "id": row["id"],
        "predicate": row["predicate"],
        "related_entity": row["target"] if row["src"] == object_id else row["source"],
        "evidence_count": row["evidence_count"],
        "state": "verified" if row["has_verified"] else "proposed" if row["has_proposed"] else "unverified",
    } for row in relation_rows]
    return {"kind": "node", "object": dict(node), "claims": [], "relations": relations}
