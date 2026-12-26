"""A pipeline story is taught by the approved card, and a teacher's lesson stays first."""

from __future__ import annotations

from typing import Any

from sketch2life.application.services.story_knowledge import CHECKED, StoryKnowledge
from sketch2life.domain.learning_script import FACT_SOURCES
from sketch2life.infrastructure.knowledge.card_repository import KnowledgeCardRepository

_KNOWLEDGE = StoryKnowledge(None, KnowledgeCardRepository())
_SHORT = "Đây là con vịt. Vịt sống gần ao hồ."


def _input(*, notes: str | None = None, **block: Any) -> dict[str, Any]:
    return {
        "confirmed_subject": "con vịt",
        "child_age_months": 60,
        "visible_features": ["mỏ dẹt màu vàng"],
        "lesson_subject_learning_notes": notes,
        "learning": {
            "direction": True, "plot": True, "max_words": 30, "fact_count": 4, "facts": [],
            "fact_source": "LESSON" if notes else "AI_DRAFT", **block,
        },
    }


def test_a_story_without_a_lesson_takes_its_facts_from_the_approved_card() -> None:
    learning = _KNOWLEDGE.enrich(_input()).worker_input["learning"]

    assert CHECKED in FACT_SOURCES and learning["fact_source"] == CHECKED
    assert learning["fact_count"] == len(learning["facts"]) == 4
    assert [fact["kind"] for fact in learning["facts"]] == ["WHAT_IT_IS", "PART", "PART", "USE"]
    assert [fact["id"] for fact in learning["facts"]] == ["f1", "f2", "f3", "f4"]
    assert "mỏ" in learning["facts"][1]["text"].casefold()


def test_a_short_lesson_keeps_its_sentences_first_and_the_card_fills_the_rest() -> None:
    asked = _input(notes=_SHORT)

    enriched = _KNOWLEDGE.enrich(asked).worker_input

    notes = enriched["lesson_subject_learning_notes"]
    assert notes.startswith(_SHORT) and len(notes) > len(_SHORT)
    assert notes.count(".") == 4
    assert enriched["learning"] == asked["learning"]


def test_a_full_lesson_a_ready_script_and_another_subject_are_left_alone() -> None:
    full = "Đây là con vịt. Vịt có mỏ dẹt. Vịt có chân màng. Vịt bơi giỏi."

    for asked in (
        _input(notes=full),
        _input(notes=_SHORT, script="READY"),
        _input(notes="Đây là con mèo. Mèo có râu dài."),
    ):
        assert _KNOWLEDGE.enrich(asked).worker_input == asked


def test_a_subject_without_a_card_still_gets_the_drawing_sentences() -> None:
    asked = {**_input(), "confirmed_subject": "khủng long"}

    learning = _KNOWLEDGE.enrich(asked).worker_input["learning"]

    assert learning["fact_source"] == "OBSERVATION"
