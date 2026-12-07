"""The same receipt contract runs against the fake and an owner-supplied PostgreSQL."""

from __future__ import annotations

import os
from collections.abc import Iterator
from dataclasses import replace
from datetime import UTC, datetime

import pytest
from sketch2life.application.ports.safety_receipt import SafetyReceiptRepository
from sketch2life.domain.safety_receipt import SafetyReceipt, SafetyVerdict, strictest_verdict
from sketch2life.infrastructure.persistence.safety_receipt_repository import (
    InMemorySafetyReceiptRepository,
    SqlSafetyReceiptRepository,
)
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session


@pytest.fixture(params=["fake", pytest.param("postgres", marks=pytest.mark.integration)])
def repository(request: pytest.FixtureRequest) -> Iterator[SafetyReceiptRepository]:
    if request.param == "fake":
        yield InMemorySafetyReceiptRepository()
        return
    url = os.environ.get("BE1_TEST_DATABASE_URL")
    if not url:
        pytest.skip("set BE1_TEST_DATABASE_URL to a disposable PostgreSQL database")
    parsed = make_url(url)
    if parsed.get_backend_name() != "postgresql" or "be1_acceptance" not in (parsed.database or ""):
        pytest.fail("BE1_TEST_DATABASE_URL must name a disposable *be1_acceptance database")
    engine = create_engine(url)
    with engine.connect() as connection:
        transaction = connection.begin()
        with Session(bind=connection) as session:
            for run in ("run-a", "run-b"):
                session.execute(text(
                    "INSERT INTO story.runs (run_id, actor_scope_kind, actor_scope_ref, "
                    "profile_ref, run_state, revision, version) VALUES "
                    "(:run, 'PARENT_ACCOUNT', :run, :run, 'INPUT_PROCESSING', 1, 1)"
                ), {"run": run})
            yield SqlSafetyReceiptRepository(session)
        transaction.rollback()
    engine.dispose()


def receipt(**changes: object) -> SafetyReceipt:
    original = SafetyReceipt(
        receipt_id="receipt-a", run_id="run-a", decision_id="decision-a", gate="G1",
        subject_kind="ARTWORK", subject_sha256="a" * 64, hash_format="raw-v1",
        checker_version="checker-v1", rule_id="drawing", rule_version="v1",
        verdict=SafetyVerdict.PASS, reason_code="TEXT_UNREADABLE", created_at=datetime.now(UTC),
    )
    return replace(original, **changes)


def lookup(repository: SafetyReceiptRepository, run: str = "run-a") -> tuple[SafetyReceipt, ...]:
    return repository.find_by_subject(run_id=run, subject_kind="ARTWORK", subject_sha256="a" * 64)


def test_append_is_idempotent_per_decision_id(repository: SafetyReceiptRepository) -> None:
    first = receipt()
    repository.append_once(first)
    repository.append_once(first)
    assert lookup(repository) == (first,)
    with pytest.raises(ValueError):
        repository.append_once(replace(first, verdict=SafetyVerdict.UNSAFE))


def test_second_decision_for_same_subject_adds_row(repository: SafetyReceiptRepository) -> None:
    first = receipt()
    second = replace(first, receipt_id="receipt-b", decision_id="decision-b",
                     verdict=SafetyVerdict.UNSAFE)
    repository.append_once(first)
    repository.append_once(second)
    assert lookup(repository) == (first, second)


def test_lookup_by_run_returns_only_that_run(repository: SafetyReceiptRepository) -> None:
    first = receipt()
    other = replace(first, run_id="run-b", receipt_id="receipt-b", decision_id="decision-b")
    repository.append_once(first)
    repository.append_once(other)
    assert lookup(repository) == (first,)
    assert lookup(repository, "run-b") == (other,)


def test_purge_by_run_removes_only_that_runs_receipts(repository: SafetyReceiptRepository) -> None:
    first = receipt()
    other = replace(first, run_id="run-b", receipt_id="receipt-b", decision_id="decision-b")
    repository.append_once(first)
    repository.append_once(other)
    repository.purge_run(run_id="run-a")
    assert lookup(repository) == ()
    assert lookup(repository, "run-b") == (other,)


@pytest.mark.integration
def test_physical_run_deletion_cascades_only_its_receipts(
    repository: SafetyReceiptRepository,
) -> None:
    if not isinstance(repository, SqlSafetyReceiptRepository):
        pytest.skip("PostgreSQL foreign key behavior")
    first = receipt()
    other = replace(first, run_id="run-b", receipt_id="receipt-b", decision_id="decision-b")
    repository.append_once(first)
    repository.append_once(other)
    repository._session.execute(
        text("DELETE FROM story.runs WHERE run_id = :run"), {"run": "run-a"}
    )
    assert lookup(repository) == ()
    assert lookup(repository, "run-b") == (other,)


def test_strictest_verdict_wins() -> None:
    assert strictest_verdict([SafetyVerdict.PASS, SafetyVerdict.UNKNOWN]) == SafetyVerdict.UNKNOWN
    assert strictest_verdict(list(SafetyVerdict)) == SafetyVerdict.UNSAFE
    with pytest.raises(ValueError):
        strictest_verdict([])


@pytest.mark.parametrize("bad_hash", ["A" * 64, "g" * 64, "a" * 63, "a" * 65, ""])
def test_hash_validation_rejects_bad_values(bad_hash: str) -> None:
    with pytest.raises(ValueError):
        receipt(subject_sha256=bad_hash)


@pytest.mark.parametrize("bad_code", ["", "a code", "FREE TEXT", "bad_code", "A" * 65, "A-B"])
def test_reason_validation_rejects_bad_values_and_free_text(bad_code: str) -> None:
    with pytest.raises(ValueError):
        receipt(reason_code=bad_code)
