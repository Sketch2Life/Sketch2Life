"""F8: a refused drawing is deleted until the store confirms it, never silently kept."""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from sketch2life.application.ports.identity import VerifiedPrincipal
from sketch2life.application.services.drawing_deletion import (
    MAX_DELAY,
    retry_delay,
    run_drawing_deletions,
)
from sketch2life.infrastructure.persistence import parent_story_repository
from sketch2life.infrastructure.persistence.drawing_deletion_repository import (
    InMemoryDrawingDeletionQueue,
)
from sketch2life.infrastructure.persistence.parent_story_repository import (
    SqlParentStoryRunRepository,
)
from sketch2life.infrastructure.persistence.safety_receipt_repository import (
    InMemorySafetyReceiptRepository,
)
from sketch2life.infrastructure.story_video.sweep_worker import build_sweep_steps

RUN = "22222222-2222-4222-8222-222222222222"
NOW = datetime(2026, 12, 3, 10, 0, tzinfo=UTC)
ORIGINAL = f"parent/{RUN}/aaaa/original"
DERIVED = f"parent/{RUN}/bbbb/normalized.png"
PRINCIPAL = VerifiedPrincipal("parent-1", "issuer-1", frozenset({"parent"}))


class _Storage:
    def __init__(self, failing: set[str] | None = None) -> None:
        self.failing = failing or set()
        self.deleted: list[str] = []

    def delete_object(self, key: str) -> None:
        if key in self.failing:
            raise RuntimeError(f"storage down for {key}")
        self.deleted.append(key)


def _queue() -> InMemoryDrawingDeletionQueue:
    queue = InMemoryDrawingDeletionQueue()
    queue.enqueue(run_id=RUN, asset_refs=(ORIGINAL, DERIVED), now=NOW)
    return queue


def test_a_pass_deletes_every_queued_object_and_drops_the_rows() -> None:
    queue, storage = _queue(), _Storage()
    report = run_drawing_deletions(queue, storage, now=NOW, batch_size=10)  # type: ignore[arg-type]
    assert report == {"deleted": 2, "failed": 0}
    assert sorted(storage.deleted) == sorted([ORIGINAL, DERIVED])
    assert queue.rows == {}


def test_enqueue_is_idempotent_per_object() -> None:
    queue = _queue()
    queue.enqueue(run_id=RUN, asset_refs=(ORIGINAL, DERIVED), now=NOW + timedelta(minutes=5))
    assert len(queue.rows) == 2


def test_a_partial_failure_keeps_only_the_failed_object_and_retries_it_later() -> None:
    queue, storage = _queue(), _Storage(failing={DERIVED})
    report = run_drawing_deletions(queue, storage, now=NOW, batch_size=10)  # type: ignore[arg-type]
    assert report == {"deleted": 1, "failed": 1}
    (row,) = queue.rows.values()
    assert row["asset_ref"] == DERIVED and row["attempts"] == 1
    # not due again before its delay, so a failing store is not hammered
    assert run_drawing_deletions(  # type: ignore[arg-type]
        queue, storage, now=NOW + timedelta(seconds=30), batch_size=10
    ) == {"deleted": 0, "failed": 0}
    # the store recovers: the next due pass deletes it
    storage.failing.clear()
    later = NOW + retry_delay(0) + timedelta(seconds=1)
    assert run_drawing_deletions(queue, storage, now=later, batch_size=10) == {  # type: ignore[arg-type]
        "deleted": 1, "failed": 0,
    }
    assert queue.rows == {}


def test_the_delay_doubles_and_is_capped() -> None:
    delays = [retry_delay(n) for n in range(0, 12)]
    assert delays[1] == 2 * delays[0] and delays[2] == 2 * delays[1]
    assert max(delays) == MAX_DELAY and retry_delay(10_000) == MAX_DELAY


def test_a_crash_after_the_delete_only_repeats_a_harmless_delete() -> None:
    queue, storage = _queue(), _Storage()

    class Crashing(InMemoryDrawingDeletionQueue):
        def complete(self, deletion_id: str) -> None:
            raise RuntimeError("worker died")

    crashing = Crashing()
    crashing.rows = queue.rows
    with pytest.raises(RuntimeError):
        run_drawing_deletions(crashing, storage, now=NOW, batch_size=1)  # type: ignore[arg-type]
    # restart: the row is still there, the second delete of the same key is idempotent
    assert len(queue.rows) == 2
    report = run_drawing_deletions(queue, storage, now=NOW, batch_size=10)  # type: ignore[arg-type]
    assert report["deleted"] == 2 and queue.rows == {}


def test_failures_are_logged_by_class_name_only(caplog: pytest.LogCaptureFixture) -> None:
    queue, storage = _queue(), _Storage(failing={ORIGINAL, DERIVED})
    with caplog.at_level(logging.WARNING):
        run_drawing_deletions(queue, storage, now=NOW, batch_size=10)  # type: ignore[arg-type]
    assert "RuntimeError" in caplog.text
    assert RUN not in caplog.text and "original" not in caplog.text
    assert "storage down" not in caplog.text


class _Session:
    def __init__(self) -> None:
        self.events: list[str] = []

    def execute(self, *_a: Any, **_k: Any) -> Any:
        self.events.append("execute")

    def commit(self) -> None:
        self.events.append("commit")

    def rollback(self) -> None:
        self.events.append("rollback")


def _repository(
    monkeypatch: pytest.MonkeyPatch, queue: InMemoryDrawingDeletionQueue
) -> tuple[Any, _Session]:
    session = _Session()
    repository = SqlParentStoryRunRepository(session)  # type: ignore[arg-type]
    run = {"run_state": "INPUT_PROCESSING", "job_state": "RUNNING", "run_id": RUN}
    monkeypatch.setattr(repository, "_owned_run", lambda *a, **k: run)
    monkeypatch.setattr(repository, "_drawing_unchanged", lambda *_a: True)
    monkeypatch.setattr(
        repository, "_current_input",
        lambda _r: {"original_asset_ref": ORIGINAL, "derived_asset_ref": DERIVED},
    )
    monkeypatch.setattr(repository, "_apply_settle", lambda _r: None)
    monkeypatch.setattr(parent_story_repository, "_VLM_IN_FLIGHT", {"RUNNING"})
    monkeypatch.setattr(parent_story_repository, "SqlDrawingDeletionQueue", lambda _s: queue)
    monkeypatch.setattr(
        parent_story_repository, "SqlSafetyReceiptRepository",
        lambda _s: InMemorySafetyReceiptRepository(),
    )
    return repository, session


def _fail(repository: Any, code: str) -> bool:
    return repository.fail_drawing_analysis_recoverable(
        principal=PRINCIPAL, run_id=RUN, error_code=code, expected_input_revision=1
    )


@pytest.mark.parametrize("code", ["DRAWING_NOT_A_DRAWING", "DRAWING_PERSONAL_DATA"])
def test_a_refusal_queues_both_objects_in_the_same_transaction(
    monkeypatch: pytest.MonkeyPatch, code: str
) -> None:
    queue = InMemoryDrawingDeletionQueue()
    repository, session = _repository(monkeypatch, queue)
    assert _fail(repository, code)
    assert sorted(row["asset_ref"] for row in queue.rows.values()) == sorted([ORIGINAL, DERIVED])
    assert session.events[-1] == "commit" and "rollback" not in session.events


def test_a_technical_failure_or_a_stale_write_queues_nothing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    queue = InMemoryDrawingDeletionQueue()
    repository, _ = _repository(monkeypatch, queue)
    assert _fail(repository, "DRAWING_ANALYSIS_FAILED")
    monkeypatch.setattr(repository, "_drawing_unchanged", lambda *_a: False)
    assert not _fail(repository, "DRAWING_NOT_A_DRAWING")
    assert queue.rows == {}


def test_a_queue_write_failure_blocks_the_refusal(monkeypatch: pytest.MonkeyPatch) -> None:
    class Failing(InMemoryDrawingDeletionQueue):
        def enqueue(self, **_kwargs: Any) -> None:
            raise ValueError("store unavailable")

    repository, session = _repository(monkeypatch, Failing())
    with pytest.raises(Exception) as blocked:
        _fail(repository, "DRAWING_NOT_A_DRAWING")
    assert getattr(blocked.value, "status_code", None) == 503
    assert "commit" not in session.events and "rollback" in session.events


def test_the_sweep_gains_the_deletion_step_only_with_an_object_store() -> None:
    without = build_sweep_steps(object(), None, lease=timedelta(hours=6))  # type: ignore[arg-type]
    assert [s.name for s in without] == ["reaper", "reconciler", "closeout"]
    with_storage = build_sweep_steps(
        object(), None, lease=timedelta(hours=6), storage=_Storage()  # type: ignore[arg-type]
    )
    assert [s.name for s in with_storage][-1] == "drawing_deletion"
