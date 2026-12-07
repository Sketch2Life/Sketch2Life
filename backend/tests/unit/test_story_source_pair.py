"""Stage S5 (story-source storage addendum): the stored source pair never reaches a client.

Offline: the real read model is driven over stubbed rows that hold the pair, then every builder of a
Teacher or Parent answer serializes it.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Any

import pytest
from sketch2life.application.ports.identity import VerifiedPrincipal
from sketch2life.application.story_staging import pack_story_content
from sketch2life.domain.learning_script import SOURCE_KEYS
from sketch2life.infrastructure.persistence import parent_story_repository as repository_module
from sketch2life.infrastructure.persistence.parent_story_repository import (
    SqlParentStoryRunRepository,
)
from sketch2life.infrastructure.story_run_lite.repository import _story_revision_body
from test_learning_script import _learning
from test_learning_story_wiring import _draft

RUN_ID = "22222222-2222-4222-8222-222222222222"
REVISION_ID = "44444444-4444-4444-8444-444444444444"
PROFILE_ID = "11111111-1111-4111-8111-111111111111"
PROFILE_REVISION_ID = "33333333-3333-4333-8333-333333333333"
NOW = datetime(2026, 12, 3, tzinfo=UTC)


def _stored() -> tuple[dict[str, Any], list[dict[str, Any]]]:
    draft = _draft()
    learning = {**_learning(), "script_source": "TEMPLATE", "scene_sources": ["TEMPLATE"] * 5}
    revision = {
        "story_revision_id": REVISION_ID,
        "run_id": RUN_ID,
        "revision_no": 1,
        "status": "DRAFT",
        "schema_version": draft["schema_version"],
        "language": "vi",
        "title": draft["title"],
        "duration_ms": draft["duration_ms"],
        "story_sha256": "a" * 64,
        "story_content": pack_story_content(draft["story"], None, "STAGING_NOT_USED", learning),
        "prompt_version": "p",
        "model_id": "m",
        "model_revision": "r",
        "source_asset_sha256": "b" * 64,
        "understanding_revision": 1,
        "context_revision": 1,
        "request_sha256": "c" * 64,
        "provider_call_id": "call",
        "created_at": NOW,
    }
    return revision, draft["scenes"]


class _Result:
    def __init__(self, rows: list[Any]) -> None:
        self.rows = rows

    def mappings(self) -> _Result:
        return self

    def all(self) -> list[Any]:
        return self.rows

    def one(self) -> Any:
        return self.rows[0]

    def one_or_none(self) -> Any:
        return self.rows[0] if self.rows else None


class _Rows:
    """Answers the revision and the scene reads of both read models."""

    def scalars(self, *_args: Any, **_kwargs: Any) -> list[str]:
        return []  # no drawing is attached in these rows

    def execute(self, statement: Any, *_args: Any, **_kwargs: Any) -> _Result:
        revision, scenes = _stored()
        sql = str(statement)
        return _Result(scenes if "FROM story.story_scenes" in sql else [revision])


def _context(*, teacher: bool) -> dict[str, Any]:
    if teacher:
        return {
            "schema_version": "sketch2life.teacher-context.v1",
            "selection_id": RUN_ID,
            "age_months": 48,
            "age_revision": 1,
            "objectives": [],
            "teacher_direction": "",
        }
    return {
        "schema_version": "sketch2life.parent-context.v1",
        "profile_revision_ref": PROFILE_REVISION_ID,
        "age_months": 48,
        "interests_summary": "",
        "topic": "birds",
        "adult_confirmed_idea": "",
    }


def _view(monkeypatch: pytest.MonkeyPatch, *, teacher: bool) -> Any:
    run = {
        "run_id": RUN_ID,
        "run_state": "SCRIPT_REVIEW",
        "revision": 3,
        "profile_ref": PROFILE_ID,
        "current_input_revision": 1,
        "understanding_revision": None,
        "subject_label": "con gà",
        "retryable": False,
        "error_code": None,
        "job_state": "SUCCEEDED",
        "created_at": NOW,
        "updated_at": NOW,
    }
    input_row = {
        "run_input_id": "input-1",
        "source_profile_revision_ref": PROFILE_REVISION_ID,
        "context_revision": 1,
        "context_confirmed_by": "owner",
        "context_confirmed_at": NOW,
        "context_snapshot": _context(teacher=teacher),
        "context_snapshot_sha256": "a" * 64,
        "lesson_pin_snapshot": None,
    }
    repository = SqlParentStoryRunRepository(_Rows())  # type: ignore[arg-type]
    monkeypatch.setattr(repository, "_owned_run", lambda *_a, **_k: dict(run))
    monkeypatch.setattr(repository, "_current_input", lambda _run: input_row)
    monkeypatch.setattr(repository, "_latest_understanding", lambda _run_id: None)
    monkeypatch.setattr(repository, "_story_confirmation_required", lambda *_a: True)
    monkeypatch.setattr(
        repository, "_typed_profile_refs", lambda *_a: (PROFILE_ID, PROFILE_REVISION_ID)
    )
    monkeypatch.setattr(
        repository,
        "_activity_view",
        lambda *_a: ({"state": "NOT_SELECTED", "selected": None, "selected_at": None}, None),
    )
    monkeypatch.setattr(SqlParentStoryRunRepository, "_is_teacher", property(lambda _self: teacher))
    monkeypatch.setattr(repository_module, "read_run_video", lambda *_a: [])
    monkeypatch.setattr(repository_module, "compose_video", lambda *_a, **_k: None)
    monkeypatch.setattr(repository_module, "compose_timeline", lambda **_k: [])
    monkeypatch.setattr(repository_module, "_public_run_error_code", lambda *_a: None)
    return repository.get_run(
        principal=VerifiedPrincipal("owner", "issuer", frozenset({"parent"})), run_id=RUN_ID
    )


def _clean(body: Any) -> None:
    text = json.dumps(body, ensure_ascii=False, default=str)
    assert "opening" in text  # the story is there; only the pair is gone
    assert not [key for key in SOURCE_KEYS if key in text]


def test_the_fixture_really_stores_the_pair() -> None:
    assert set(SOURCE_KEYS) <= set(_stored()[0]["story_content"]["learning"])


def test_no_parent_answer_carries_the_pair(monkeypatch: pytest.MonkeyPatch) -> None:
    from sketch2life.interfaces.http.routers import parent_ai, parent_story_runs

    record = _view(monkeypatch, teacher=False)

    _clean(record.story_content)  # parent_ai: the "story" of a new and of a replayed answer
    _clean(parent_story_runs.story_run_response(record).model_dump(mode="json"))
    _clean(parent_ai._story_response(record).model_dump(mode="json"))
    _clean(parent_story_runs._envelope(record).model_dump(mode="json"))
    assert record.story_content["learning"]["points"]  # the learning points are still shown


def test_no_teacher_answer_carries_the_pair(monkeypatch: pytest.MonkeyPatch) -> None:
    from sketch2life.interfaces.http.routers import story_run_create_dispatch as dispatch

    record = _view(monkeypatch, teacher=True)

    _clean(record.story_content)
    _clean(dispatch.teacher_envelope(record).model_dump(mode="json"))
    _clean(dispatch.teacher_active_envelope(record).model_dump(mode="json"))


def test_the_story_demo_revision_body_drops_the_pair() -> None:
    body = _story_revision_body(_Rows(), REVISION_ID)  # type: ignore[arg-type]

    _clean(body)
    assert body["story"]["learning"]["fact_source"] == "AI_DRAFT"  # type: ignore[index]


def test_old_content_without_the_pair_reads_as_before() -> None:
    revision, scenes = _stored()
    revision["story_content"] = pack_story_content(_draft()["story"], None, "STAGING_NOT_USED")

    class _Old(_Rows):
        def execute(self, statement: Any, *_args: Any, **_kwargs: Any) -> _Result:
            return _Result(scenes if "FROM story.story_scenes" in str(statement) else [revision])

    body = _story_revision_body(_Old(), REVISION_ID)  # type: ignore[arg-type]

    assert body["story"] == revision["story_content"]
    assert body["story_sha256"] == "a" * 64
