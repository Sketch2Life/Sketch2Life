"""G2: a displayed story passes only with the current worker question (version 2 receipts)."""

import pytest

from sketch2life.application.services.safety_receipt_policy import (
    STORY_OUTPUT_POLICY,
    STORY_SAFETY_CHECKER_VERSION,
)
from sketch2life.application.services.story_output_receipts import require_current_checker
from sketch2life.domain.safety_receipt import SafetyVerdict


def test_displayed_text_receipts_are_version_two():
    assert STORY_OUTPUT_POLICY.rule_version == "2"
    assert STORY_SAFETY_CHECKER_VERSION == "story_safety_v2"


def test_a_story_judged_by_the_current_question_keeps_its_pass():
    assert require_current_checker(SafetyVerdict.PASS, "PASS", "story_safety_v2") == (
        SafetyVerdict.PASS, "PASS",
    )


@pytest.mark.parametrize("claimed", [None, "", "story_safety_v1", "story_safety_v3"])
def test_a_pass_without_the_current_question_is_unknown(claimed):
    assert require_current_checker(SafetyVerdict.PASS, "PASS", claimed) == (
        SafetyVerdict.UNKNOWN, "LEARNING_SAFETY_UNKNOWN",
    )


def test_a_refusal_is_never_softened():
    assert require_current_checker(SafetyVerdict.UNSAFE, "LEARNING_UNSAFE", None) == (
        SafetyVerdict.UNSAFE, "LEARNING_UNSAFE",
    )
