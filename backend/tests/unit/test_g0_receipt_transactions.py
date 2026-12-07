"""G0 receipts at the repository boundary: one decision, one transaction, no raw text."""

from __future__ import annotations

from hashlib import sha256
from typing import Any

import pytest

from sketch2life.application.ports.parent_story_runs import ParentStoryRunError
from sketch2life.domain.safety_receipt import SafetyVerdict
from sketch2life.infrastructure.persistence import parent_story_repository as repo
from sketch2life.infrastructure.persistence.safety_receipt_repository import (
    InMemorySafetyReceiptRepository,
)

RUN = "22222222-2222-4222-8222-222222222222"


class _Session:
    def __init__(self) -> None:
        self.events: list[str] = []

    def commit(self) -> None:
        self.events.append("commit")

    def rollback(self) -> None:
        self.events.append("rollback")


@pytest.fixture
def store(monkeypatch: pytest.MonkeyPatch) -> InMemorySafetyReceiptRepository:
    receipts = InMemorySafetyReceiptRepository()
    monkeypatch.setattr(repo, "SqlSafetyReceiptRepository", lambda _session: receipts)
    return receipts


def _rows(store: InMemorySafetyReceiptRepository, text: str) -> tuple[Any, ...]:
    return store.find_by_subject(
        run_id=RUN, subject_kind="STORY_TEXT", subject_sha256=sha256(text.encode()).hexdigest()
    )


def _context(topic: str) -> dict[str, Any]:
    return {"topic": topic, "selected_entries": [{"text": "a red kite"}], "objectives": ["share"]}


def test_a_passing_context_writes_one_receipt_per_field_and_no_raw_text(
    store: InMemorySafetyReceiptRepository,
) -> None:
    session = _Session()
    repo._check_context_with_receipts(session, RUN, "ctx:1", _context("rain day"))  # type: ignore[arg-type]
    for text in ("rain day", "a red kite", "share"):
        (receipt,) = _rows(store, text)
        assert receipt.verdict == SafetyVerdict.PASS and receipt.gate == "G0"
        assert text not in repr(receipt)
    assert "rollback" not in session.events


def test_a_retry_of_the_same_decision_does_not_duplicate_receipts(
    store: InMemorySafetyReceiptRepository,
) -> None:
    session = _Session()
    for _ in range(2):
        repo._check_context_with_receipts(session, RUN, "ctx:1", _context("rain day"))  # type: ignore[arg-type]
    assert len(_rows(store, "rain day")) == 1


def test_a_refusal_commits_its_receipt_before_the_error_leaves(
    store: InMemorySafetyReceiptRepository, monkeypatch: pytest.MonkeyPatch
) -> None:
    def refuse(_context: Any) -> None:
        raise ParentStoryRunError(422, "STORY_INPUT_PRIVATE_DATA")

    monkeypatch.setattr(repo, "require_story_context_safe", refuse)
    session = _Session()
    with pytest.raises(ParentStoryRunError) as error:
        repo._check_context_with_receipts(session, RUN, "ctx:2", _context("rain day"))  # type: ignore[arg-type]
    assert error.value.code == "STORY_INPUT_PRIVATE_DATA"
    # the transaction was rolled back, then the refusal receipt was written and committed
    assert session.events == ["rollback", "commit"]
    (receipt,) = _rows(store, "rain day")
    assert (receipt.verdict, receipt.reason_code) == (
        SafetyVerdict.UNSAFE, "STORY_INPUT_PRIVATE_DATA",
    )


def test_a_failed_receipt_write_blocks_the_decision(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class Failing(InMemorySafetyReceiptRepository):
        def append_once(self, receipt: object) -> None:
            raise RuntimeError("store unavailable")

    monkeypatch.setattr(repo, "SqlSafetyReceiptRepository", lambda _session: Failing())
    session = _Session()
    with pytest.raises(RuntimeError):
        repo._check_worker_with_receipts(session, RUN, "w:1", {"topic": "rain day"})  # type: ignore[arg-type]
    assert session.events == ["rollback"]  # nothing committed


def test_a_later_pass_cannot_override_an_earlier_refusal_of_the_same_text(
    store: InMemorySafetyReceiptRepository, monkeypatch: pytest.MonkeyPatch
) -> None:
    from sketch2life.application.services.input_safety_receipts import append_text_receipts

    append_text_receipts(store, run_id=RUN, attempt="early", texts=("rain day",),
                         verdict=SafetyVerdict.UNSAFE, reason_code="STORY_INPUT_UNSAFE")
    session = _Session()
    with pytest.raises(ParentStoryRunError) as error:
        repo._check_worker_with_receipts(session, RUN, "w:2", {"topic": "rain day"})  # type: ignore[arg-type]
    assert error.value.code == "STORY_INPUT_UNSAFE"
    # the earlier refusal stays; the blocked retry is recorded as a refusal too, never a PASS
    assert {r.verdict for r in _rows(store, "rain day")} == {SafetyVerdict.UNSAFE}
