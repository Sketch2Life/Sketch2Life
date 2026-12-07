"""FEAT-101 P1: the facts of a pipeline story come from a checked card, else from the drawing."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import pytest

from sketch2life.application.services.story_knowledge import (
    StoryKnowledge,
    observation_facts,
)
from sketch2life.domain.open_knowledge import CheckedCard, CheckedFact


def learning(**changes: Any) -> dict[str, Any]:
    return {
        "schema_version": "sketch2life.learning-request.v1", "scene_count": 5, "scene_seconds": 10,
        "max_words": 25, "fact_count": 5, "facts": [], "fact_source": "AI_DRAFT",
        "motion_hints": [], "setting": "", "interest_tags": [], "direction": True, **changes,
    }


def worker_input(**changes: Any) -> dict[str, Any]:
    return {
        "confirmed_subject": "con cá sấu",
        "visible_features": ["cái đuôi dài", "hàm răng"],
        "child_age_months": 60,
        "learning": learning(),
        **changes,
    }


def checked(count: int) -> CheckedCard:
    kinds = ["WHAT_IT_IS", *["PART"] * (count - 2), "USE"]
    facts = tuple(
        CheckedFact(
            id=f"f{n}", band="36-71", kind=kind, part=f"bộ phận {n}" if kind == "PART" else None,
            text=f"Cá sấu có điều số {n}.", key_terms=("cá sấu",), quote=f"trích dẫn số {n}",
            source_title="Cá sấu", source_url="https://vi.wikipedia.org/wiki/x",
            source_revision="9",
        )
        for n, kind in enumerate(kinds, start=1)
    )
    return CheckedCard("cá sấu", "SUBJECT", None, facts, "m@1", "r1", "2026-11-28T00:00:00")


class Cards:
    def __init__(self, card: CheckedCard | None) -> None:
        self.card, self.asked = card, []

    def card_for(self, name: str, *, age_months: int):
        self.asked.append((name, age_months))
        return self.card


def test_the_facts_of_a_checked_card_become_the_facts_of_the_story() -> None:
    cards = Cards(checked(6))

    enriched = StoryKnowledge(cards).enrich(worker_input())

    block = enriched.worker_input["learning"]
    assert block["fact_source"] == "CHECKED" and block["fact_count"] == len(block["facts"]) == 5
    assert block["facts"][0] == {
        "id": "f1", "kind": "WHAT_IT_IS", "part": None, "text": "Cá sấu có điều số 1.",
        "key_terms": ["cá sấu"],
    }
    assert block["facts"][-1]["kind"] == "USE"
    assert enriched.sources["f1"] == {
        "title": "Cá sấu", "url": "https://vi.wikipedia.org/wiki/x", "quote": "trích dẫn số 1",
    }
    assert sorted(enriched.sources) == [fact["id"] for fact in block["facts"]]
    assert cards.asked == [("cá sấu", 60)]


@pytest.mark.parametrize("cards", [None, Cards(None), Cards(checked(2))])
def test_without_a_card_the_story_teaches_what_is_in_the_drawing(cards) -> None:
    enriched = StoryKnowledge(cards).enrich(worker_input())

    block = enriched.worker_input["learning"]
    assert block["fact_source"] == "OBSERVATION" and enriched.sources == {}
    assert block["fact_count"] == len(block["facts"]) == 3
    assert [fact["text"] for fact in block["facts"]] == [
        "Bức vẽ có hình con cá sấu.",
        "Bức vẽ cho thấy cái đuôi dài.",
        "Bức vẽ cho thấy hàm răng.",
    ]


def test_every_observation_sentence_says_its_key_words_and_parts_are_named() -> None:
    facts = observation_facts("chiếc ô tô", ["bánh xe", "cửa sổ"], count=5)

    for fact in facts:
        assert all(term.casefold() in fact["text"].casefold() for term in fact["key_terms"])
        assert (fact["part"] is not None) == (fact["kind"] == "PART")
    assert [fact["id"] for fact in facts] == ["f1", "f2", "f3"]
    assert [fact["kind"] for fact in facts] == ["WHAT_IT_IS", "PART", "PART"]


@pytest.mark.parametrize(
    "features",
    [[], ["súng máy"], ["một cái gì đó rất là dài dòng không nói hết được trong một câu ngắn"],
     ["", "  "]],
)
def test_a_drawing_with_nothing_usable_still_gives_three_sentences(features) -> None:
    facts = observation_facts("con ong", features, count=5)

    assert len(facts) == 3
    assert all("súng" not in fact["text"] for fact in facts)
    assert len({fact["text"] for fact in facts}) == 3


def test_a_sentence_about_the_picture_is_added_only_to_reach_three() -> None:
    one = observation_facts("con ong", ["đôi cánh"], count=5)
    none = observation_facts("con ong", [], count=5)

    assert [fact["text"] for fact in one][2:] == ["Bức tranh này vẽ con ong."]
    assert [fact["text"] for fact in none][1:] == [
        "Bức tranh này vẽ con ong.", "Con ong đang ở trong bức tranh.",
    ]


def test_no_more_sentences_than_the_age_asks_for() -> None:
    facts = observation_facts("con ong", [f"đốm {n}" for n in range(9)], count=5)

    assert len(facts) == 5


def test_observation_parts_use_varied_picture_based_sentences() -> None:
    features = ["thân dài", "bốn chân", "tai cụp", "đuôi cong"]
    facts = observation_facts("chó", features, count=5)

    assert [fact["part"] for fact in facts[1:]] == features
    assert [fact["text"] for fact in facts[1:]] == [
        f"Bức vẽ cho thấy {part}." for part in features
    ]


@pytest.mark.parametrize(
    "changes",
    [
        {"learning": None},
        {"learning": learning(direction=False)},
        {"learning": {k: v for k, v in learning().items() if k != "direction"}},
        {"learning": learning(fact_source="LESSON")},
        {"learning": learning(facts=[{"id": "f1"}], fact_source="CARD")},
    ],
)
def test_a_story_outside_the_pipeline_or_with_facts_is_left_as_it_is(changes) -> None:
    cards = Cards(checked(6))
    asked: Mapping[str, Any] = worker_input(**changes)

    enriched = StoryKnowledge(cards).enrich(asked)

    assert enriched.worker_input == asked and enriched.sources == {} and cards.asked == []


def test_a_knowledge_failure_still_gives_the_drawing_sentences() -> None:
    class Broken:
        def card_for(self, name, *, age_months):
            raise RuntimeError("down")

    enriched = StoryKnowledge(Broken()).enrich(worker_input())

    assert enriched.worker_input["learning"]["fact_source"] == "OBSERVATION"


def test_a_fact_too_long_to_leave_room_for_the_story_is_not_chosen() -> None:
    from dataclasses import replace

    card = checked(7)
    long_text = "Cá sấu " + "rất " * 12 + "to."  # more than half of the 25 words of a scene
    facts = tuple(
        replace(fact, text=long_text) if fact.id == "f3" else fact for fact in card.facts
    )

    enriched = StoryKnowledge(Cards(replace(card, facts=facts))).enrich(worker_input())

    block = enriched.worker_input["learning"]
    assert block["fact_source"] == "CHECKED" and len(block["facts"]) == 5
    assert all(len(fact["text"].split()) <= 12 for fact in block["facts"])


def test_a_subject_can_be_looked_up_before_its_story_is_asked_for() -> None:
    cards = Cards(checked(6))

    StoryKnowledge(cards).warm("con cá sấu")
    StoryKnowledge(None).warm("con cá sấu")

    assert cards.asked == [("cá sấu", 60)]


def test_looking_up_ahead_never_fails() -> None:
    class Down:
        def card_for(self, name: str, *, age_months: int):
            raise RuntimeError("down")

    StoryKnowledge(Down()).warm("con cá sấu")


def test_every_observation_sentence_obeys_the_narration_statement_rule() -> None:
    facts = observation_facts("con ong", [f"part {n}" for n in range(8)], count=9)
    facts += observation_facts("con ong", [], count=5)

    assert all(fact["text"].endswith((".", "!")) and "?" not in fact["text"] for fact in facts)


def test_observations_handle_descriptions_and_do_not_repeat_questions() -> None:
    features = ["đầu có hai tai cụp và mũi đen", "bốn chân đứng thẳng", "đây là gì?"]
    facts = observation_facts("chó", features, count=5)
    assert facts[0]["text"] == "Bức vẽ có hình chó."
    assert facts[1]["text"] == "Bức vẽ cho thấy đầu có hai tai cụp và mũi đen."
    assert facts[2]["text"] == "Bức vẽ cho thấy bốn chân đứng thẳng."
    assert all("?" not in fact["text"] for fact in facts)
