"""Event-log projections used by the Research Replay surface."""

from typing import Any

from sqlalchemy import text


def chapter_positions(events: list[dict[str, Any]]) -> dict[str, int]:
    """Choose the end of each demo chapter, falling back to the prior chapter."""
    def last_sequence(types: set[str], fallback: int) -> int:
        return next((event["seq"] for event in reversed(events) if event["type"] in types), fallback)

    papers = last_sequence({"source.created"}, 0)
    graph = last_sequence({"graph.updated", "conflict.created", "relation.updated"}, papers)
    hypothesis = last_sequence({"hypothesis.created", "hypothesis.activated"}, graph)
    results = last_sequence({"result.created", "run.completed"}, hypothesis)
    return {"papers": papers, "graph": graph, "hypothesis": hypothesis, "results": results}


def claim_states(events: list[dict[str, Any]]) -> dict[str, str]:
    states: dict[str, str] = {}
    for event in events:
        if event["object_type"] != "claim" or not event["object_id"]:
            continue
        if event["type"] == "claim.created":
            states[event["object_id"]] = str((event["payload"] or {}).get("status", "proposed"))
        elif event["type"] == "claim.verified":
            states[event["object_id"]] = "verified"
        elif event["type"] == "claim.rejected":
            states[event["object_id"]] = "rejected"
    return states


async def replay_data(session: Any, project_id: str, requested_seq: int | None = None) -> dict[str, Any]:
    rows = (await session.execute(text("""select seq, type, actor, object_type, object_id::text, payload, created_at
      from events where project_id=cast(:project_id as uuid) order by seq"""), {"project_id": project_id})).mappings().all()
    all_events = [dict(row) for row in rows]
    max_seq = all_events[-1]["seq"] if all_events else 0
    seq = max(0, min(requested_seq if requested_seq is not None else max_seq, max_seq))
    events = [event for event in all_events if event["seq"] <= seq]
    states = claim_states(events)
    active_claims = {claim_id for claim_id, state in states.items() if state in {"proposed", "verified"}}
    entity_ids = [event["object_id"] for event in events if event["type"] == "entity.created" and event["object_id"]]
    relation_ids = [event["object_id"] for event in events if event["type"] == "relation.updated" and event["object_id"]]
    conflict_ids = [event["object_id"] for event in events if event["type"] == "conflict.created" and event["object_id"]]

    nodes = []
    if entity_ids:
        nodes = [dict(row) for row in (await session.execute(text("""select id::text, entity_type, canonical_name, ext from entities
          where project_id=cast(:project_id as uuid) and id = any(cast(:ids as uuid[])) and merged_into is null order by canonical_name"""), {"project_id": project_id, "ids": entity_ids})).mappings().all()]
    edges = []
    if relation_ids:
        relations = (await session.execute(text("""select r.id::text, r.src::text, r.dst::text, r.predicate, r.qualifiers,
          array_agg(c.id::text) as claim_ids from relations r join relation_evidence re on re.relation_id=r.id join claims c on c.id=re.claim_id
          where r.project_id=cast(:project_id as uuid) and r.id = any(cast(:ids as uuid[])) group by r.id"""), {"project_id": project_id, "ids": relation_ids})).mappings().all()
        for relation in relations:
            ids = [claim_id for claim_id in relation["claim_ids"] if claim_id in active_claims]
            if not ids:
                continue
            state = "verified" if any(states[claim_id] == "verified" for claim_id in ids) else "proposed"
            edges.append({**dict(relation), "claim_ids": ids, "state": state, "dashed": False})
    if conflict_ids:
        conflicts = (await session.execute(text("""select f.id::text, f.claim_a::text, f.claim_b::text, f.delta,
          a.fields->>'material_entity_id' as src, a.fields->>'property_entity_id' as dst from conflicts f join claims a on a.id=f.claim_a
          where f.project_id=cast(:project_id as uuid) and f.id = any(cast(:ids as uuid[])) and f.status='open'"""), {"project_id": project_id, "ids": conflict_ids})).mappings().all()
        for conflict in conflicts:
            if conflict["src"] and conflict["dst"] and conflict["claim_a"] in active_claims and conflict["claim_b"] in active_claims:
                edges.append({"id": f"conflict:{conflict['id']}", "src": conflict["src"], "dst": conflict["dst"], "predicate": "contradicts", "qualifiers": conflict["delta"], "claim_ids": [conflict["claim_a"], conflict["claim_b"]], "state": "conflict", "dashed": True})
    return {"seq": seq, "max_seq": max_seq, "chapters": chapter_positions(all_events), "events": events, "graph": {"nodes": nodes, "edges": edges}}
