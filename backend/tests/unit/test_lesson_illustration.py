"""Lesson pictures: stored content shape and the lesson upload target (FEAT-114 revision 6)."""

from __future__ import annotations

from typing import Any

import pytest
from pydantic import ValidationError

from sketch2life.application.ports.identity import VerifiedPrincipal
from sketch2life.application.ports.upload_sessions import UploadScope, UploadTargetNotAccepting
from sketch2life.contracts.schemas.lesson_library import LessonContentInputV1
from sketch2life.domain.lesson_library.model import canonical_content_hash
from sketch2life.infrastructure.lesson_library.service import _illustration_image_ref
from sketch2life.infrastructure.lesson_library.upload_target import (
    LessonIllustrationUploadTargetResolver,
    PresentationImageUploadTargetResolver,
    lesson_illustration_target_ref,
)

PRINCIPAL = VerifiedPrincipal(subject="teacher-1", issuer="issuer", roles=frozenset())
LESSON_ID = "11111111-1111-4111-8111-111111111111"


def _content(**extra: Any) -> dict[str, Any]:
    return {
        "title": "Con cá",
        "topic": "Động vật dưới nước",
        "target_age_band_ref": "age-60-71",
        "target_age_band_version": 1,
        "objectives": ["Biết con cá"],
        "drawing_subject": "Con cá",
        "drawing_steps_text": "Vẽ thân cá",
        "subject_learning_notes": "Cá sống dưới nước",
        "activities": [{"title": "Vẽ", "objective": "Vẽ cá", "instructions_text": "Vẽ thân"}],
        **extra,
    }


def test_content_without_pictures_keeps_the_stored_shape_and_hash() -> None:
    plain = LessonContentInputV1.model_validate(_content())
    stored = plain.stored_dict()
    assert "illustration" not in stored
    empty = LessonContentInputV1.model_validate(_content(illustration={})).stored_dict()
    assert empty == stored
    assert canonical_content_hash(empty) == canonical_content_hash(stored)
    assert _illustration_image_ref(stored) is None


def test_content_with_pictures_stores_them() -> None:
    content = LessonContentInputV1.model_validate(
        _content(illustration={"svg_catalog_entry_id": "entry-1", "image_asset_ref": "upl_abc"})
    ).stored_dict()
    assert content["illustration"] == {
        "svg_catalog_entry_id": "entry-1",
        "svg_hidden": False,
        "image_asset_ref": "upl_abc",
    }
    assert _illustration_image_ref(content) == "upl_abc"


@pytest.mark.parametrize(
    "illustration",
    [{"image_asset_ref": "not-a-handle"}, {"unknown": 1}, {"svg_catalog_entry_id": "a b"}],
)
def test_invalid_pictures_are_refused(illustration: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        LessonContentInputV1.model_validate(_content(illustration=illustration))


class _Result:
    def __init__(self, row: Any) -> None:
        self._row = row

    def mappings(self) -> _Result:
        return self

    def one_or_none(self) -> Any:
        return self._row


class _Db:
    def __init__(self, lesson: dict[str, Any] | None, assigned: str | None) -> None:
        self._lesson = lesson
        self._assigned = assigned

    def execute(self, _statement: Any) -> _Result:
        return _Result(self._lesson)

    def scalar(self, _statement: Any) -> str | None:
        return self._assigned


def _lesson(state: str = "ACTIVE") -> dict[str, Any]:
    return {"lesson_id": LESSON_ID, "organization_id": "org-1", "state": state}


def test_the_lesson_author_gets_the_organization_scope() -> None:
    resolver = LessonIllustrationUploadTargetResolver(_Db(_lesson(), "teacher-1"))  # type: ignore[arg-type]
    scope = resolver.resolve(PRINCIPAL, lesson_illustration_target_ref(LESSON_ID))
    assert scope == UploadScope(
        owner_scope_kind="ORGANIZATION",
        owner_scope_ref=None,
        organization_id="org-1",
        object_prefix=f"lessons/org-1/{LESSON_ID}/",
    )
    resolver.ensure_accepting(PRINCIPAL, lesson_illustration_target_ref(LESSON_ID))


@pytest.mark.parametrize(
    ("db", "target_ref"),
    [
        (_Db(None, "teacher-1"), f"lesson:{LESSON_ID}"),
        (_Db(_lesson(), None), f"lesson:{LESSON_ID}"),
        (_Db(_lesson(), "teacher-1"), LESSON_ID),
        (_Db(_lesson(), "teacher-1"), "lesson:"),
        (_Db(_lesson(), "teacher-1"), "lesson:" + "x" * 37),
    ],
)
def test_other_callers_and_malformed_targets_get_no_scope(db: _Db, target_ref: str) -> None:
    resolver = LessonIllustrationUploadTargetResolver(db)  # type: ignore[arg-type]
    assert resolver.resolve(PRINCIPAL, target_ref) is None
    with pytest.raises(UploadTargetNotAccepting):
        resolver.ensure_accepting(PRINCIPAL, target_ref)


def test_an_archived_lesson_accepts_no_new_picture() -> None:
    resolver = LessonIllustrationUploadTargetResolver(_Db(_lesson("ARCHIVED"), "teacher-1"))  # type: ignore[arg-type]
    with pytest.raises(UploadTargetNotAccepting):
        resolver.ensure_accepting(PRINCIPAL, f"lesson:{LESSON_ID}")


class _Occurrence:
    def __init__(self) -> None:
        self.seen: list[str] = []

    def resolve(self, _principal: VerifiedPrincipal, target_ref: str) -> UploadScope | None:
        self.seen.append(target_ref)
        return None

    def ensure_accepting(self, _principal: VerifiedPrincipal, target_ref: str) -> None:
        self.seen.append(target_ref)


def test_presentation_image_keeps_the_occurrence_target_and_adds_the_lesson_target() -> None:
    occurrence = _Occurrence()
    resolver = PresentationImageUploadTargetResolver(
        _Db(_lesson(), "teacher-1"),  # type: ignore[arg-type]
        occurrence,
    )
    assert resolver.resolve(PRINCIPAL, "occ-1") is None
    resolver.ensure_accepting(PRINCIPAL, "occ-1")
    assert occurrence.seen == ["occ-1", "occ-1"]
    assert resolver.resolve(PRINCIPAL, f"lesson:{LESSON_ID}") is not None
    assert occurrence.seen == ["occ-1", "occ-1"]
