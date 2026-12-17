"""FEAT-100 R0 and R1: any typed subject gets an answer that keeps the adult's words."""

from __future__ import annotations

import pytest

from sketch2life.application.services.parent_subject_resolution import (
    ParentSubjectResolutionService,
)
from sketch2life.application.services.parent_topic_suggestions import (
    ParentTopicSuggestionService,
)
from sketch2life.domain.subject_kind import SAFE_CHOICES


def resolve(subject: str, topic_id: str | None = "animals", reader=None) -> dict:
    titles = {"animals": "Động vật", "fairy-tale": "Thế giới cổ tích", "food": "Món ăn quen thuộc"}
    return ParentSubjectResolutionService(reader=reader).resolve(
        topic_id=topic_id, topic=titles.get(topic_id or ""), subject=subject
    )


class Reader:
    def __init__(self, answer: dict | Exception) -> None:
        self.answer = answer
        self.asked: list[tuple[str | None, str]] = []

    def read(self, *, topic: str | None, subject: str) -> dict:
        self.asked.append((topic, subject))
        if isinstance(self.answer, Exception):
            raise self.answer
        return self.answer


def reading(kind: str = "REAL", name: str = "", fit: str = "FITS", suggestions=()) -> dict:
    return {
        "kind": kind, "canonical_vi": name, "topic_fit": fit, "suggestions": list(suggestions),
    }


@pytest.mark.parametrize(
    "typed",
    ["cá sấu", "con cá voi", "con bọ ngựa", "con chó sói", "con mèo máy Doraemon",
     "con tê giác", "quả cà tím", "xyz abc"],
)
def test_the_typed_words_are_never_replaced(typed: str) -> None:
    found = resolve(typed)
    assert found["subject"] == typed
    assert found["can_continue"] is True


def test_a_catalog_subject_of_the_topic_is_known_at_once() -> None:
    reader = Reader(reading())
    found = resolve("con cá", reader=reader)
    assert (found["kind"], found["source"], found["topic_fit"]) == ("REAL", "CATALOG", "FITS")
    assert found["lookup_name"] == "cá"
    assert reader.asked == []


def test_a_subject_of_another_topic_may_still_be_drawn() -> None:
    found = resolve("ô tô")
    assert found["topic_fit"] == "OTHER_TOPIC"
    assert found["other_topic_vi"] == "Phương tiện"
    assert found["can_continue"] is True


def test_without_a_topic_nothing_is_said_about_fit() -> None:
    found = resolve("ô tô", topic_id=None)
    assert (found["kind"], found["topic_fit"]) == ("REAL", "NOT_CHECKED")


def test_without_a_model_an_unknown_subject_goes_on_and_is_not_looked_up() -> None:
    found = resolve("con tê giác")
    assert (found["kind"], found["source"]) == ("UNKNOWN", "NONE")
    assert found["lookup_name"] is None


def test_an_unsuitable_subject_stops_with_safe_choices() -> None:
    reader = Reader(reading())
    found = resolve("khẩu súng", reader=reader)
    assert found["can_continue"] is False
    assert found["suggestions"] == list(SAFE_CHOICES)
    assert reader.asked == []


def test_a_person_is_never_sent_to_the_model_or_looked_up() -> None:
    reader = Reader(reading(name="bà ngoại"))
    found = resolve("bà ngoại", reader=reader)
    assert (found["kind"], found["lookup_name"]) == ("PERSON", None)
    assert reader.asked == []


def test_words_that_name_nothing_get_choices_and_may_be_kept() -> None:
    found = resolve("cái đó")
    assert found["kind"] == "UNCLEAR"
    assert len(found["suggestions"]) == 3
    assert found["can_continue"] is True


def test_made_up_subjects_are_told_as_stories() -> None:
    # FEAT-113: only three topics are offered, so a dragon is judged against "animals".
    found = resolve("con rồng")
    assert found["kind"] == "IMAGINARY"


def test_the_model_reads_what_the_catalog_does_not_know() -> None:
    reader = Reader(reading(name="tê giác", fit="FITS"))
    found = resolve("con tê giác", reader=reader)
    assert (found["kind"], found["source"], found["topic_fit"]) == ("REAL", "AI", "FITS")
    assert (found["subject"], found["lookup_name"]) == ("con tê giác", "tê giác")
    assert reader.asked == [("Động vật", "con tê giác")]


def test_a_model_cannot_loosen_the_rules() -> None:
    found = resolve("con vật lạ", reader=Reader(reading(name="khẩu súng")))
    assert (found["kind"], found["can_continue"]) == ("UNSUITABLE", False)
    found = resolve("con vật lạ", reader=Reader(reading(name="bà ngoại")))
    assert (found["kind"], found["lookup_name"]) == ("PERSON", None)


@pytest.mark.parametrize("kind", ["PERSON", "UNSUITABLE", "UNCLEAR"])
def test_only_real_and_made_up_subjects_get_a_lookup_name(kind: str) -> None:
    found = resolve("điều gì lạ", reader=Reader(reading(kind=kind, name="điều lạ")))
    assert found["kind"] == kind
    assert found["lookup_name"] is None


def test_suggestions_of_the_model_pass_the_rules() -> None:
    reader = Reader(reading(kind="UNCLEAR", suggestions=[
        "con thỏ", "khẩu súng", "bà ngoại", "con thỏ", "con mèo", "con voi", "con hươu",
    ]))
    assert resolve("thỏ mèo", reader=reader)["suggestions"] == ["con thỏ", "con mèo", "con voi"]


@pytest.mark.parametrize(
    "answer", [RuntimeError("down"), {}, reading(kind="ANIMAL"), reading(fit="YES")]
)
def test_a_failed_or_odd_model_answer_still_lets_the_adult_go_on(answer) -> None:
    found = resolve("con tê giác", reader=Reader(answer))
    assert (found["kind"], found["can_continue"], found["lookup_name"]) == ("UNKNOWN", True, None)


@pytest.mark.parametrize(
    ("topic_id", "topic", "typed"),
    [("animals", "Động vật", "cá sấu"), ("animals", "Động vật", "con bọ ngựa"),
     ("animals", "Động vật", "con chó sói")],
)
def test_the_old_check_no_longer_matches_part_of_a_name(topic_id, topic, typed) -> None:
    found = ParentTopicSuggestionService().validate_custom_subject(
        topic_id=topic_id, topic=topic, subject=typed
    )
    assert (found["decision"], found["normalized_subject"]) == ("NEEDS_CLARIFICATION", None)


def test_the_old_check_returns_the_typed_words() -> None:
    service = ParentTopicSuggestionService()
    found = service.validate_custom_subject(
        topic_id="animals", topic="Động vật", subject="chú mèo màu đen"
    )
    assert (found["decision"], found["normalized_subject"]) == ("ON_TOPIC", "chú mèo màu đen")
    found = service.validate_custom_subject(
        topic_id="food", topic="Món ăn quen thuộc", subject="quả cà tím"
    )
    assert found["decision"] == "NEEDS_CLARIFICATION"
