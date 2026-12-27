"""Offline checks for the boundary between preschool writes and legacy reads."""

from unittest.mock import Mock, patch

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from sketch2life.application.ports.parent_story_runs import ParentStoryRunError
from sketch2life.contracts.schemas.be1_runtime import CreateProfileRequest, EditProfileRequest
from sketch2life.contracts.schemas.lesson_library import LessonContentInputV1
from sketch2life.contracts.schemas.parent_profiles import (
    CreateParentProfileRequest,
    ParentProfileView,
    PatchParentProfileRequest,
)
from sketch2life.domain.lesson_library.model import lesson_age_issue
from sketch2life.domain.lesson_occurrences.child_selection import candidate_age_ok
from sketch2life.infrastructure.lesson_library.platform_publication import PlatformLessonService
from sketch2life.infrastructure.lesson_library.service import (
    LessonLibraryError,
    LessonLibraryService,
)
from sketch2life.infrastructure.story_teacher.repository import TeacherStoryRunCreator
from sketch2life.interfaces.http.routers.platform_admin import run

PRESCHOOL = "age-36-71-months-v1"
OLDER = "age-72-107-months-v1"


@pytest.mark.parametrize("months", [35, 36, 71, 72, 100])
def test_new_profile_and_teacher_selection_boundaries(months: int) -> None:
    valid = 36 <= months <= 71
    assert candidate_age_ok(months) is valid
    for model in (
        CreateProfileRequest, EditProfileRequest,
        CreateParentProfileRequest, PatchParentProfileRequest,
    ):
        payload = {"display_name": "Synthetic Learner", "age_months": months}
        if "expected_revision" in model.model_fields:
            payload["expected_revision"] = 1
        if valid:
            assert model.model_validate(payload).age_months == months
        else:
            with pytest.raises(ValidationError) as invalid:
                model.model_validate(payload)
            assert invalid.value.errors()[0]["loc"] == ("age_months",)


def test_old_profile_still_reads() -> None:
    view = ParentProfileView(
        profile_id="p", revision_no=1, revision_hash="x", display_name="Synthetic Learner",
        age_months=100, age_band_ref=OLDER, age_band_version="1", interests_summary=None,
        state="ACTIVE", data_origin="SYNTHETIC_DEV",
    )
    assert view.age_months == 100


def test_new_lessons_and_versions_refuse_old_bands_before_writing() -> None:
    content = LessonContentInputV1.model_validate({
        "title": "Title", "topic": "Topic", "target_age_band_ref": OLDER,
        "target_age_band_version": 1, "objectives": ["Observe"], "drawing_subject": "Cat",
        "drawing_steps_text": "Draw", "subject_learning_notes": "Notes",
        "activities": [{"title": "Look", "objective": "Observe", "instructions_text": "Look"}],
    })
    service = LessonLibraryService(Mock(), storage=Mock(), parser=Mock(), scanner=Mock())
    with pytest.raises(LessonLibraryError) as create:
        service.create_lesson(
            organization_id="org", actor="teacher", content=content,
            visibility="PRIVATE", idempotency_key="create",
        )
    with pytest.raises(LessonLibraryError) as version:
        service.create_lesson_version(
            organization_id="org", actor="teacher", content=content, lesson_id="lesson",
            expected_revision=1, source_revision_id="source", idempotency_key="new",
        )
    for failure in (create.value, version.value):
        assert failure.status_code == 422
        assert failure.field_errors == [{"field": "target_age_band_ref", "code": "OUT_OF_RANGE"}]

    admin = Mock()
    admin.command.side_effect = lambda scope, key, payload, execute: execute()
    with pytest.raises(HTTPException) as rejected:
        run(lambda: PlatformLessonService(admin).write(content.stored_dict(), "key"))
    assert rejected.value.status_code == 422
    detail: object = rejected.value.detail
    assert isinstance(detail, dict) and detail["field_errors"] == create.value.field_errors
    admin.db.execute.assert_not_called()

    stored = content.stored_dict()
    item = {"created_by": "teacher", "revision": 1, "state": "ACTIVE", "current_version_id": "v1"}
    with (
        patch.object(service, "_load_lesson", return_value=item),
        patch.object(service, "_load_version", return_value={"content_json": stored}),
        patch.object(service, "_replay", return_value=None),
        patch.object(service, "_idempotent", return_value={"revision": 2}),
    ):
        result = service.update_lesson(
            organization_id="org", lesson_id="lesson", actor="teacher", expected_revision=1,
            content=content.model_copy(update={"title": "New title"}), idempotency_key="edit",
        )
        assert result["revision"] == 2

    revised = {**stored, "title": "New title"}
    current = {**stored, "target_age_band_ref": PRESCHOOL}
    assert lesson_age_issue(revised, stored) is None
    assert lesson_age_issue(revised, current) == "target_age_band_ref"
    assert lesson_age_issue(current, stored) is None
    assert lesson_age_issue(current) is None
    assert lesson_age_issue({**current, "target_age_band_version": 2}) == "target_age_band_version"


def test_teacher_start_rechecks_age_after_selection() -> None:
    creator = Mock()
    creator._authorize.return_value = ({
        "organization_ref": "org", "occurrence_id": "occ", "state": "ACTIVE",
        "sample_slot_state": "AVAILABLE",
    }, "teacher")
    creator._find_receipt.return_value = None
    creator._approved_plan.return_value = {
        "revision_no": 1, "content_hash": "hash", "plan_revision_id": "rev",
    }
    creator._holds_ready_sample.return_value = False
    creator._selection.return_value = {"selected_child_ref": "child"}
    creator._child.return_value = {"age_months": 100}
    body = Mock()
    body.model_dump.return_value = {}
    body.plan.revision_no = 1
    body.plan.plan_hash = "hash"
    with pytest.raises(ParentStoryRunError) as rejected:
        TeacherStoryRunCreator._create_once(creator, Mock(), body, "key")
    assert (rejected.value.status_code, rejected.value.code) == (422, "PROFILE_AGE_OUT_OF_SCOPE")
    creator._session.execute.assert_not_called()
