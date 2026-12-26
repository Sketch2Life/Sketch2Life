"""FEAT-116 follow-up 2: the return reason is published as an optional, bounded field."""

from __future__ import annotations

from typing import Any

from sketch2life.interfaces.http.app import create_app


def _nullable_text(schema: dict[str, Any]) -> dict[str, Any]:
    variants = schema["anyOf"]
    assert {"type": "null"} in variants
    (text,) = [variant for variant in variants if variant != {"type": "null"}]
    return text


def test_return_reason_fields_are_published_in_openapi() -> None:
    app = create_app()
    app.openapi()
    document = app.state.runtime_openapi_schema
    schemas = document["components"]["schemas"]

    for schema_name, field in (
        ("LessonVersionV1", "review_decision_reason"),
        ("LessonAccessGrantV1", "decision_reason"),
    ):
        schema = schemas[schema_name]
        text = _nullable_text(schema["properties"][field])
        assert text["type"] == "string"
        assert text["maxLength"] == 1000
        # Additive: a client or a stored answer without the field stays valid.
        assert field not in schema.get("required", [])

    # The version list rows and the decision answer stay as they were.
    assert "review_decision_reason" not in schemas["LessonVersionSummaryV1"]["properties"]
    assert "reason" not in schemas["LessonAccessGrantDecisionResponseV1"]["properties"]

    paths = document["paths"]
    base = "/api/lesson-library/v1/organizations/{organization_id}"

    def response_ref(path: str) -> str:
        return paths[path]["get"]["responses"]["200"]["content"]["application/json"][
            "schema"
        ]["$ref"]

    assert response_ref(f"{base}/lessons/{{lesson_id}}") == "#/components/schemas/LessonDetailV1"
    assert schemas["LessonDetailV1"]["properties"]["current_version"]["$ref"] == (
        "#/components/schemas/LessonVersionV1"
    )
    assert response_ref(f"{base}/lessons/{{lesson_id}}/versions/{{version_id}}") == (
        "#/components/schemas/LessonVersionV1"
    )
    assert response_ref(f"{base}/access-grants") == (
        "#/components/schemas/LessonAccessGrantPageV1"
    )
