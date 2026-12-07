import pytest

from sketch2life.contracts.schemas.parent_story_runs import ParentStoryRunResponseV1
from sketch2life.contracts.schemas.teacher_story_runs import TeacherStoryRunResponseV1


@pytest.mark.parametrize("model", [ParentStoryRunResponseV1, TeacherStoryRunResponseV1])
def test_retake_field_is_nullable_optional_in_openapi(model):
    schema = model.model_json_schema()
    field = schema["properties"]["artwork_retake_available"]
    assert field["default"] is None
    assert {item["type"] for item in field["anyOf"]} == {"boolean", "null"}
    assert "artwork_retake_available" not in schema.get("required", [])
