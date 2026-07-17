from server.domain.replay.service import chapter_positions, claim_states


def test_replay_chapters_choose_lifecycle_boundaries() -> None:
    events = [
        {"seq": 1, "type": "source.created", "object_type": "source", "object_id": "s", "payload": {}},
        {"seq": 2, "type": "graph.updated", "object_type": "relation", "object_id": "r", "payload": {}},
        {"seq": 3, "type": "hypothesis.created", "object_type": "hypothesis", "object_id": "h", "payload": {}},
        {"seq": 4, "type": "result.created", "object_type": "result", "object_id": "z", "payload": {}},
    ]
    assert chapter_positions(events) == {"papers": 1, "graph": 2, "hypothesis": 3, "results": 4}


def test_replay_claim_state_is_historical() -> None:
    events = [
        {"seq": 1, "type": "claim.created", "object_type": "claim", "object_id": "c", "payload": {"status": "proposed"}},
        {"seq": 2, "type": "claim.verified", "object_type": "claim", "object_id": "c", "payload": {}},
        {"seq": 3, "type": "claim.rejected", "object_type": "claim", "object_id": "other", "payload": {}},
    ]
    assert claim_states(events) == {"c": "verified", "other": "rejected"}
