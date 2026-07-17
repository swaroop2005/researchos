import asyncio

import pytest

from server.domain.hypotheses.service import TEMPLATE, validate_draft_testability, validate_evidence


class ScalarResult:
    def __init__(self, ids: list[str]) -> None:
        self.ids = ids

    def scalars(self) -> "ScalarResult":
        return self

    def all(self) -> list[str]:
        return self.ids


class EvidenceSession:
    def __init__(self, verified_ids: list[str]) -> None:
        self.verified_ids = verified_ids

    async def execute(self, *_: object, **__: object) -> ScalarResult:
        return ScalarResult(self.verified_ids)


async def unverified_evidence() -> None:
    with pytest.raises(ValueError, match="GROUNDING_VIOLATION"):
        await validate_evidence(EvidenceSession([]), "project", {"evidence_for": ["proposed-claim"], "evidence_against": []})


async def over_stripped_evidence() -> None:
    with pytest.raises(ValueError, match="GROUNDING_VIOLATION"):
        await validate_evidence(EvidenceSession(["verified-claim"]), "project", {"evidence_for": ["verified-claim"], "evidence_against": ["invented-claim"]})


def test_hypothesis_evidence_accepts_only_verified_claims() -> None:
    asyncio.run(unverified_evidence())


def test_hypothesis_evidence_fails_when_more_than_thirty_percent_is_stripped() -> None:
    asyncio.run(over_stripped_evidence())


def test_drafts_require_at_least_one_template_measurable_observable() -> None:
    executable = {"observable": {"property": "substitution_energy", "unit": "eV", "testability": "template_measurable", "template_id": TEMPLATE["id"]}}
    deferred = {"observable": {"property": "formation_enthalpy", "unit": "kJ/mol_H2", "testability": "not_currently_testable", "template_id": None}}

    validate_draft_testability([executable, deferred])
    with pytest.raises(ValueError, match="NO_CURRENTLY_TESTABLE_HYPOTHESIS"):
        validate_draft_testability([deferred])
