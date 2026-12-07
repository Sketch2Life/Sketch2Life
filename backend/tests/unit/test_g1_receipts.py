"""G1 receipts: two rows per decision, written in the decision's own transaction."""

from __future__ import annotations

from typing import Any

import pytest

from sketch2life.application.ports.identity import VerifiedPrincipal
from sketch2life.application.ports.parent_story_inputs import DrawingCheckEvidence
from sketch2life.application.ports.parent_story_runs import ParentStoryRunError
from sketch2life.application.services.input_safety_receipts import (
    append_drawing_receipts,
    drawing_prior_refusal,
)
from sketch2life.domain.safety_receipt import SafetyVerdict
from sketch2life.infrastructure.persistence import parent_story_repository
from sketch2life.infrastructure.persistence.parent_story_repository import (
    SqlParentStoryRunRepository,
)
from sketch2life.infrastructure.persistence.safety_receipt_repository import (
    InMemorySafetyReceiptRepository,
)

RUN = "22222222-2222-4222-8222-222222222222"
UPLOAD = "a" * 64
MODEL = "b" * 64
PRINCIPAL = VerifiedPrincipal("parent-1", "issuer-1", frozenset({"parent"}))


def _evidence(
    verdict: str = "PASS", reason: str = "PASS", attempt: str = "attempt-1", model: str = MODEL
) -> DrawingCheckEvidence:
    return DrawingCheckEvidence(
        attempt_id=attempt, upload_sha256=UPLOAD, model_input_sha256=model, verdict=verdict,
        reason_code=reason, checker_version="drawing_input_v1",
    )


def _rows(store: InMemorySafetyReceiptRepository, digest: str, kind: str) -> tuple[Any, ...]:
    return store.find_by_subject(run_id=RUN, subject_kind=kind, subject_sha256=digest)


def test_a_decision_writes_the_model_input_row_and_the_upload_row() -> None:
    store = InMemorySafetyReceiptRepository()
    append_drawing_receipts(store, run_id=RUN, evidence=_evidence())
    (model,) = _rows(store, MODEL, "DRAWING_MODEL_INPUT")
    (upload,) = _rows(store, UPLOAD, "DRAWING_UPLOAD")
    assert model.gate == upload.gate == "G1"
    assert (model.verdict, upload.verdict) == (SafetyVerdict.PASS, SafetyVerdict.PASS)
    assert model.created_at == upload.created_at  # one decision group
    assert model.decision_id != upload.decision_id


def test_a_retried_write_is_idempotent_and_a_fresh_check_adds_rows() -> None:
    store = InMemorySafetyReceiptRepository()
    append_drawing_receipts(store, run_id=RUN, evidence=_evidence())
    append_drawing_receipts(store, run_id=RUN, evidence=_evidence())
    assert len(_rows(store, MODEL, "DRAWING_MODEL_INPUT")) == 1
    append_drawing_receipts(store, run_id=RUN, evidence=_evidence(attempt="attempt-2"))
    assert len(_rows(store, MODEL, "DRAWING_MODEL_INPUT")) == 2


def test_refusal_and_unknown_rows_carry_only_codes_and_hashes() -> None:
    store = InMemorySafetyReceiptRepository()
    append_drawing_receipts(
        store, run_id=RUN, evidence=_evidence("UNSAFE", "DRAWING_PERSONAL_DATA")
    )
    append_drawing_receipts(
        store, run_id=RUN, evidence=_evidence("UNKNOWN", "DRAWING_CHECK_MALFORMED", "attempt-2")
    )
    receipts = _rows(store, MODEL, "DRAWING_MODEL_INPUT")
    assert sorted((r.verdict.value, r.reason_code) for r in receipts) == [
        ("UNKNOWN", "DRAWING_CHECK_MALFORMED"),
        ("UNSAFE", "DRAWING_PERSONAL_DATA"),
    ]


def test_strictest_wins_over_an_earlier_refusal_of_the_same_bytes() -> None:
    store = InMemorySafetyReceiptRepository()
    append_drawing_receipts(
        store, run_id=RUN, evidence=_evidence("UNSAFE", "DRAWING_NOT_A_DRAWING")
    )
    # the same upload, a different conversion: the upload row still carries the refusal
    prior = drawing_prior_refusal(
        store, run_id=RUN, evidence=_evidence(attempt="attempt-2", model="c" * 64)
    )
    assert prior == "DRAWING_NOT_A_DRAWING"
    assert (
        drawing_prior_refusal(store, run_id="other-run", evidence=_evidence(attempt="attempt-2"))
        is None
    )
    # a non-PASS decision is never "upgraded"
    assert drawing_prior_refusal(store, run_id=RUN, evidence=_evidence("UNSAFE", "X")) is None


def test_a_receipt_write_failure_propagates() -> None:
    class Failing(InMemorySafetyReceiptRepository):
        def append_once(self, receipt: object) -> None:
            raise RuntimeError("store unavailable")

    with pytest.raises(RuntimeError):
        append_drawing_receipts(Failing(), run_id=RUN, evidence=_evidence())


class _Session:
    def __init__(self) -> None:
        self.events: list[str] = []

    def execute(self, *_a: Any, **_k: Any) -> None:
        self.events.append("execute")

    def scalar(self, *_a: Any, **_k: Any) -> int:
        return 0

    def commit(self) -> None:
        self.events.append("commit")

    def rollback(self) -> None:
        self.events.append("rollback")


def _repository(monkeypatch: pytest.MonkeyPatch, store: Any) -> tuple[Any, _Session]:
    session = _Session()
    repository = SqlParentStoryRunRepository(session)  # type: ignore[arg-type]
    run = {"run_state": "INPUT_PROCESSING", "job_state": "RUNNING", "run_id": RUN}
    monkeypatch.setattr(repository, "_owned_run", lambda *a, **k: run)
    monkeypatch.setattr(repository, "_refuse_purged", lambda _r: None)
    monkeypatch.setattr(repository, "_drawing_unchanged", lambda *_a: True)
    monkeypatch.setattr(
        repository, "_current_input", lambda _r: {
            "original_asset_ref": "o", "derived_asset_ref": "d", "run_input_id": "i",
        }
    )
    monkeypatch.setattr(repository, "_check_json_bound", lambda _s: None)
    monkeypatch.setattr(repository, "_apply_settle", lambda _r: None)
    monkeypatch.setattr(parent_story_repository, "_VLM_IN_FLIGHT", {"RUNNING"})
    monkeypatch.setattr(parent_story_repository, "SqlSafetyReceiptRepository", lambda _s: store)
    return repository, session


def test_understanding_and_its_g1_receipts_commit_together(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    store = InMemorySafetyReceiptRepository()
    repository, session = _repository(monkeypatch, store)
    repository.record_understanding(
        principal=PRINCIPAL, run_id=RUN, result_snapshot={}, candidate_subject="cat",
        confidence=0.9, g1_evidence=_evidence(),
    )
    assert session.events[-1] == "commit" and "rollback" not in session.events
    assert len(_rows(store, MODEL, "DRAWING_MODEL_INPUT")) == 1
    assert len(_rows(store, UPLOAD, "DRAWING_UPLOAD")) == 1


def test_a_receipt_write_failure_blocks_the_understanding(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class Failing(InMemorySafetyReceiptRepository):
        def append_once(self, receipt: object) -> None:
            raise ValueError("write failed")

    repository, session = _repository(monkeypatch, Failing())
    with pytest.raises(ParentStoryRunError) as error:
        repository.record_understanding(
            principal=PRINCIPAL, run_id=RUN, result_snapshot={}, candidate_subject="cat",
            confidence=0.9, g1_evidence=_evidence(),
        )
    assert error.value.status_code == 503
    assert "commit" not in session.events and "rollback" in session.events


def test_a_refusal_writes_one_decision_with_the_state_transition(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    store = InMemorySafetyReceiptRepository()
    repository, session = _repository(monkeypatch, store)
    assert repository.fail_drawing_analysis_recoverable(
        principal=PRINCIPAL, run_id=RUN, error_code="DRAWING_NOT_A_DRAWING",
        expected_input_revision=1, g1_evidence=_evidence("UNSAFE", "DRAWING_NOT_A_DRAWING"),
    )
    assert session.events[-1] == "commit"
    (row,) = _rows(store, MODEL, "DRAWING_MODEL_INPUT")
    assert (row.verdict, row.reason_code) == (SafetyVerdict.UNSAFE, "DRAWING_NOT_A_DRAWING")


def test_a_stale_failure_writes_no_receipt(monkeypatch: pytest.MonkeyPatch) -> None:
    store = InMemorySafetyReceiptRepository()
    repository, _ = _repository(monkeypatch, store)
    monkeypatch.setattr(repository, "_drawing_unchanged", lambda *_a: False)
    assert not repository.fail_drawing_analysis_recoverable(
        principal=PRINCIPAL, run_id=RUN, error_code="DRAWING_NOT_A_DRAWING",
        expected_input_revision=1, g1_evidence=_evidence("UNSAFE", "DRAWING_NOT_A_DRAWING"),
    )
    assert _rows(store, MODEL, "DRAWING_MODEL_INPUT") == ()
