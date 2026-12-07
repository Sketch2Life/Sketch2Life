from hashlib import sha256

import pytest

from sketch2life.application.services.input_safety_receipts import append_text_receipts
from sketch2life.domain.safety_receipt import SafetyVerdict, strictest_verdict
from sketch2life.infrastructure.persistence.safety_receipt_repository import (
    InMemorySafetyReceiptRepository,
)


def test_text_decisions_are_idempotent_and_never_store_raw_text() -> None:
    repository = InMemorySafetyReceiptRepository()
    text = "A private example"
    args = dict(run_id="run-a", attempt="submit:one", texts=(text,),
                verdict=SafetyVerdict.PASS, reason_code="PASS")
    append_text_receipts(repository, **args)
    append_text_receipts(repository, **args)
    receipts = repository.find_by_subject(
        run_id="run-a", subject_kind="STORY_TEXT", subject_sha256=sha256(text.encode()).hexdigest()
    )
    assert len(receipts) == 1
    assert text not in repr(receipts)


def test_conflicting_decisions_use_strictest_verdict() -> None:
    repository = InMemorySafetyReceiptRepository()
    for attempt, verdict, reason in (("one", SafetyVerdict.PASS, "PASS"),
                                     ("two", SafetyVerdict.UNSAFE, "STORY_INPUT_UNSAFE")):
        append_text_receipts(repository, run_id="run-a", attempt=attempt, texts=("sample",),
                             verdict=verdict, reason_code=reason)
    receipts = repository.find_by_subject(
        run_id="run-a", subject_kind="STORY_TEXT",
        subject_sha256=sha256(b"sample").hexdigest(),
    )
    assert strictest_verdict([receipt.verdict for receipt in receipts]) == SafetyVerdict.UNSAFE


def test_receipt_store_failure_propagates() -> None:
    class FailingRepository(InMemorySafetyReceiptRepository):
        def append_once(self, receipt: object) -> None:
            raise RuntimeError("store unavailable")

    with pytest.raises(RuntimeError, match="store unavailable"):
        append_text_receipts(FailingRepository(), run_id="run-a", attempt="one", texts=("sample",),
                             verdict=SafetyVerdict.PASS, reason_code="PASS")


def test_prior_unsafe_receipt_blocks_later_admission() -> None:
    from sketch2life.application.ports.parent_story_runs import ParentStoryRunError

    repository = InMemorySafetyReceiptRepository()
    append_text_receipts(repository, run_id="run-a", attempt="first", texts=("sample",),
                         verdict=SafetyVerdict.UNSAFE, reason_code="STORY_INPUT_PRIVATE_DATA")
    with pytest.raises(ParentStoryRunError) as error:
        append_text_receipts(repository, run_id="run-a", attempt="second", texts=("sample",),
                             verdict=SafetyVerdict.PASS, reason_code="PASS")
    assert error.value.code == "STORY_INPUT_PRIVATE_DATA"


def test_private_data_takes_precedence_across_previously_refused_subjects() -> None:
    from sketch2life.application.ports.parent_story_runs import ParentStoryRunError

    repository = InMemorySafetyReceiptRepository()
    for text, reason in (("unsafe", "STORY_INPUT_UNSAFE"),
                         ("private", "STORY_INPUT_PRIVATE_DATA")):
        append_text_receipts(repository, run_id="run-a", attempt=text, texts=(text,),
                             verdict=SafetyVerdict.UNSAFE, reason_code=reason)
    with pytest.raises(ParentStoryRunError) as error:
        append_text_receipts(repository, run_id="run-a", attempt="retry",
                             texts=("unsafe", "private"), verdict=SafetyVerdict.PASS,
                             reason_code="PASS")
    assert error.value.code == "STORY_INPUT_PRIVATE_DATA"
    for text in ("unsafe", "private"):
        assert len(repository.find_by_subject(
            run_id="run-a", subject_kind="STORY_TEXT",
            subject_sha256=sha256(text.encode()).hexdigest(),
        )) == 1
