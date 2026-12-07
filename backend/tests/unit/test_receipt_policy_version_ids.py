from dataclasses import replace
from hashlib import sha256

import pytest

from sketch2life.application.ports.parent_story_inputs import DrawingCheckEvidence
from sketch2life.application.services import input_safety_receipts, story_output_receipts
from sketch2life.application.services.safety_receipt_policy import SafetyReceiptPolicy
from sketch2life.domain.safety_receipt import SafetyVerdict
from sketch2life.infrastructure.persistence.safety_receipt_repository import (
    InMemorySafetyReceiptRepository,
)


@pytest.mark.parametrize(
    ("gate", "kind", "literal"),
    [
        ("G0", "STORY_TEXT", "30b4e384-7e13-54de-8c52-8f54dd6c5033"),
        ("G1", "DRAWING_UPLOAD", "d5986bcb-35b5-53e4-ab49-58ce95dbba12"),
        ("G1", "DRAWING_MODEL_INPUT", "e71e0f70-30e4-5868-bf68-d8bf80ba22a0"),
        ("G2", "STORY_DISPLAYED_TEXT", "94075400-f514-5c27-a030-feb8c1f7c7ae"),
    ],
)
def test_versioned_receipts(monkeypatch, gate: str, kind: str, literal: str) -> None:
    store = InMemorySafetyReceiptRepository()
    digest = sha256(b"sample").hexdigest()
    evidence = DrawingCheckEvidence(
        attempt_id="attempt", upload_sha256=digest, model_input_sha256=digest,
        verdict="PASS", reason_code="PASS", checker_version="checker",
    )
    if gate == "G0":
        module, name = input_safety_receipts, "STORY_INPUT_POLICY"
        def append() -> None:
            input_safety_receipts.append_text_receipts(
                store, run_id="run-a", attempt="attempt", texts=("sample",),
                verdict=SafetyVerdict.PASS, reason_code="PASS",
            )
    elif gate == "G1":
        module, name = input_safety_receipts, "DRAWING_INPUT_POLICY"
        def append() -> None:
            input_safety_receipts.append_drawing_receipts(store, run_id="run-a", evidence=evidence)
    else:
        module, name = story_output_receipts, "STORY_OUTPUT_POLICY"
        # Start from version 1, so the stored legacy identity stays pinned.
        monkeypatch.setattr(module, name, replace(module.STORY_OUTPUT_POLICY, rule_version="1"))
        def append() -> None:
            story_output_receipts.append_story_receipt(
                store, run_id="run-a", attempt="attempt", kind=kind, digest=digest,
                verdict=SafetyVerdict.PASS, reason_code="PASS",
            )
    policy: SafetyReceiptPolicy = getattr(module, name)
    append()
    old, = store.find_by_subject(run_id="run-a", subject_kind=kind, subject_sha256=digest)
    assert old.decision_id == old.receipt_id == literal
    bumped = replace(policy, rule_version="2")
    monkeypatch.setattr(module, name, bumped)
    assert bumped.filter_history([old]) == []
    append()
    append()
    rows = store.find_by_subject(run_id="run-a", subject_kind=kind, subject_sha256=digest)
    assert len(rows) == 2
    assert old in rows
    new, = (row for row in rows if row.rule_version == "2")
    assert new.decision_id == new.receipt_id != literal
    assert bumped.filter_history(rows) == [new]


def test_worker_claim_keeps_its_own_version_one_identity(monkeypatch) -> None:
    store = InMemorySafetyReceiptRepository()
    monkeypatch.setattr(
        story_output_receipts, "STORY_OUTPUT_POLICY",
        replace(story_output_receipts.STORY_OUTPUT_POLICY, rule_version="2"),
    )
    story_output_receipts.append_story_receipt(
        store, run_id="run-a", attempt="attempt", kind="STORY_REQUEST", digest="a" * 64,
        verdict=SafetyVerdict.UNKNOWN, reason_code="UNKNOWN",
    )
    row, = store.find_by_subject(
        run_id="run-a", subject_kind="STORY_REQUEST", subject_sha256="a" * 64,
    )
    assert row.decision_id == "a953d809-8aeb-5aef-92c1-008c18a1c840"
    assert row.rule_version == "1"
