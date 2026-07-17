from server.ai.agents.extractor import ENTAILMENT_SCHEMA, EXTRACTION_SCHEMA
from server.ai.gateway import strict_schema_errors
from server.api.routers.projects import QUERY_SCHEMA
from server.domain.hypotheses.service import HYPOTHESIS_SCHEMA
from server.domain.plans.service import PLAN_FILL_SCHEMA
from server.domain.results.service import INTERPRETATION_SCHEMA


def test_every_live_structured_output_schema_is_strict() -> None:
    schemas = [
        QUERY_SCHEMA,
        EXTRACTION_SCHEMA,
        ENTAILMENT_SCHEMA,
        HYPOTHESIS_SCHEMA,
        PLAN_FILL_SCHEMA,
        INTERPRETATION_SCHEMA,
    ]

    assert all(not strict_schema_errors(schema) for schema in schemas)


def test_strict_schema_guard_rejects_open_nested_object() -> None:
    schema = {
        "type": "object",
        "additionalProperties": False,
        "required": ["fields"],
        "properties": {"fields": {"type": "object", "properties": {}}},
    }

    assert strict_schema_errors(schema) == [
        "$.properties.fields: object must set additionalProperties to false",
    ]
