import asyncio
from unittest.mock import AsyncMock

import pytest


class _ProjectResult:
    def mappings(self) -> "_ProjectResult":
        return self

    def first(self) -> dict[str, str]:
        return {"research_question": "How can MgH2 be destabilized?"}


class _ProjectSession:
    async def execute(self, *_args: object, **_kwargs: object) -> _ProjectResult:
        return _ProjectResult()


def test_literature_suggestions_are_optional_without_openai_key(monkeypatch: pytest.MonkeyPatch) -> None:
    from server.api.routers import projects

    structured = AsyncMock()
    monkeypatch.setattr(projects.settings, "openai_api_key", "")
    monkeypatch.setattr(projects, "structured_output", structured)

    response = asyncio.run(projects.suggest_literature_queries("project-id", _ProjectSession()))

    assert response == {"queries": []}
    structured.assert_not_awaited()


def test_generated_name_preserves_scientific_token_casing_and_marks_truncation() -> None:
    from server.api.routers.projects import generated_name

    assert generated_name("How can MgH2 be destabilized for practical hydrogen storage?") == "How Can MgH2 Be Destabilized…"
    assert generated_name("Study Ti substitution") == "Study Ti Substitution"
