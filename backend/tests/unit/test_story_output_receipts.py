from sketch2life.application.services.story_output_receipts import (
    decide_displayed,
    displayed_digest,
    displayed_fields,
)
from sketch2life.domain.safety_receipt import SafetyVerdict


def _story(narration: str, title: str = "Tiêu đề") -> dict:
    return {"title": title, "scenes": [{"narration": narration, "title": "Cảnh"}],
            "story": {"opening": "Mở đầu"}}


def test_framing_keeps_field_boundaries_apart() -> None:
    first = displayed_digest([("a", "xy"), ("b", "z")])
    second = displayed_digest([("a", "x"), ("b", "yz")])
    assert first != second
    assert displayed_digest([("a", "xy")]) == displayed_digest([("a", "xy")])


def test_every_displayed_string_is_covered_including_learning_text() -> None:
    learning = {"scenes": [{"key_term": "mưa"}], "facts": [{"text": "Mưa rơi."}]}
    names = [name for name, _ in displayed_fields(_story("Trời mưa."), learning)]
    assert names == [
        "scene.0.narration", "title", "scene.0.title", "story.opening",
        "learning.scene.0.key_term", "learning.fact.0.text",
    ]


def test_hard_rule_hit_in_any_displayed_field_is_unsafe_and_pass_otherwise() -> None:
    _, verdict, reason = decide_displayed(_story("Trời mưa."), None)
    assert (verdict, reason) == (SafetyVerdict.PASS, "PASS")
    unsafe = _story("Trời mưa.", title="Nhà ở 12 Lê Lợi, Quận 1")
    _, verdict, reason = decide_displayed(unsafe, None)
    assert (verdict, reason) == (SafetyVerdict.UNSAFE, "LEARNING_UNSAFE")


def test_a_story_with_no_displayed_text_is_unknown() -> None:
    _, verdict, reason = decide_displayed({"scenes": []}, None)
    assert (verdict, reason) == (SafetyVerdict.UNKNOWN, "STORY_TEXT_EMPTY")
