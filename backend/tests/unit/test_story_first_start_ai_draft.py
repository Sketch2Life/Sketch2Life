from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from typing import Any

import pytest

from sketch2life.application.ports.identity import VerifiedPrincipal
from sketch2life.infrastructure.ai.modal_function_client import (
    ModalStoryFunctionClient,
)
from sketch2life.infrastructure.persistence import story_first_start
from sketch2life.infrastructure.persistence.safety_receipt_repository import (
    InMemorySafetyReceiptRepository,
)
from sketch2life.infrastructure.persistence.story_first_start import (
    FIRST_STORY_INPUT_SCHEMA,
    FirstStoryStarter,
)
from sketch2life.infrastructure.story_run_lite import tables as story_tables

_NOW = datetime(2026, 11, 25, 8, 30, tzinfo=UTC)
_RUN_ID = "run-ai-draft"
_PRINCIPAL = VerifiedPrincipal("parent-draft", "issuer", frozenset())
_HASH = "a" * 64


@pytest.fixture(autouse=True)
def _receipt_store(monkeypatch: pytest.MonkeyPatch) -> None:
    store = InMemorySafetyReceiptRepository()
    monkeypatch.setattr(story_first_start, "SqlSafetyReceiptRepository", lambda _session: store)


class _Result:
    def __init__(self, row: Any) -> None:
        self.row = row

    def mappings(self) -> _Result:
        return self

    def one(self) -> Any:
        return self.row

    def one_or_none(self) -> Any:
        return self.row


class _Session:
    def __init__(self, run: dict[str, Any], selection: dict[str, Any]) -> None:
        self.run = run
        self.selection = selection
        self.reads = 0
        self.writes: list[Any] = []

    def execute(self, statement: Any) -> _Result:
        self.reads += 1
        if self.reads == 1:
            return _Result(self.run)
        if self.reads == 2:
            return _Result(self.selection)
        self.writes.append(statement)
        return _Result(None)

    def scalar(self, _statement: Any) -> None:
        return None

    def rollback(self) -> None:
        raise AssertionError("the start must not roll back")


def _sha256_json(value: Any) -> str:
    payload = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def test_ai_draft_selection_builds_first_story_input_and_adapts_to_current_worker() -> None:
    snapshot = {
        "schema": "sketch2life.parent-activity-suggestion.v2",
        "title": "Observe a rounded shape",
        "objective": "Notice one visible detail.",
        "materials_text": "Paper and pencils.",
        "preparation_text": "Prepare a clear space.",
        "instructions_text": "Observe the shape with an adult nearby.",
        "observation_notes": "Ask which detail stands out.",
        "safety_notes": "Stay with an adult.",
        "activity_kind": "outdoor",
        "source": "AI_GENERATED_DRAFT",
        "selected_at": _NOW.isoformat(),
    }
    selection = {
        "source_kind": "AI_DRAFT",
        "lesson_id": None,
        "version_id": None,
        "content_sha256": None,
        "activity_snapshot": snapshot,
    }
    run = {
        "run_state": "PREPARATION_REVIEW",
        "understanding_revision": 4,
        "occurrence_ref": None,
        "actor_scope_ref": "parent-scope",
        "subject_label": "rounded shapes",
        "version": 3,
        "revision": 5,
    }
    input_row = {
        "context_snapshot": {"age_months": 60},
        "lesson_pin_snapshot": None,
        "original_sha256": _HASH,
        "context_revision": 2,
    }
    session = _Session(run, selection)
    starter = FirstStoryStarter(
        session,  # type: ignore[arg-type]
        enabled=True,
        probe=lambda _principal, _run, _revision: (
            {},
            input_row,
            "adult idea",
            ["round outline"],
        ),
        live_run=lambda run_id: story_tables.story_runs.c.run_id == run_id,
        sha256_json=_sha256_json,
    )

    reservation = starter.start_if_ready(_RUN_ID, _PRINCIPAL, _NOW)
    assert reservation is not None
    worker_input = reservation.worker_input
    assert worker_input["schema_version"] == FIRST_STORY_INPUT_SCHEMA
    assert worker_input["primary_activity"] == {
        key: snapshot[key]
        for key in (
            "title",
            "objective",
            "materials_text",
            "preparation_text",
            "instructions_text",
            "observation_notes",
            "safety_notes",
            "activity_kind",
        )
    }
    assert worker_input["primary_activity_sha256"] == _sha256_json(worker_input["primary_activity"])
    # No lesson reference, selection source or raw context entry reaches the worker.
    assert not {"activity", "context_entries", "lesson_id", "version_id"} & set(worker_input)
    assert worker_input["lesson_direction"] is None
    assert reservation.request_sha256 == _sha256_json(worker_input)

    # The Modal story client accepts exactly this input and refuses it with anything added.
    client = ModalStoryFunctionClient(volume=object(), function=object())
    with pytest.raises(ValueError, match="does not match the approved input contract"):
        client.generate({"worker_input": {**worker_input, "context_entries": []}})
    activity = {**worker_input["primary_activity"], "title": "x"}
    tampered = {**worker_input, "primary_activity": activity}
    with pytest.raises(ValueError, match="violates Parent role or SRS limits"):
        client.generate({"worker_input": tampered})
