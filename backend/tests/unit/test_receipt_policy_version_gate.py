from dataclasses import replace

import pytest
from test_video_manifest_verification import INPUTS, _manifest, _receipt, _verify

from sketch2life.application.services.safety_receipt_policy import MANIFEST_INPUT_POLICIES
from sketch2life.infrastructure.persistence.safety_receipt_repository import (
    InMemorySafetyReceiptRepository,
)


@pytest.fixture
def store() -> InMemorySafetyReceiptRepository:
    receipts = InMemorySafetyReceiptRepository()
    for entry in INPUTS:
        _receipt(receipts, *entry)
    return receipts


@pytest.mark.parametrize("key", [
    ("G0", "STORY_TEXT"), ("G1", "DRAWING_UPLOAD"), ("G2", "STORY_DISPLAYED_TEXT"),
])
def test_old_pass_cannot_satisfy_bumped_manifest_policy(monkeypatch, store, key) -> None:
    policy = MANIFEST_INPUT_POLICIES[key]
    monkeypatch.setitem(MANIFEST_INPUT_POLICIES, key, replace(policy, rule_version="3"))
    result = _verify(_manifest(), store)
    assert not result.ok
    assert "MANIFEST_RECEIPT_POLICY_MISMATCH" in result.reasons
