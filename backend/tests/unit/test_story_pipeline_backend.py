"""FEAT-101: the backend half of the story pipeline: facts, direction, review and sources."""

from __future__ import annotations

import copy
from typing import Any

import pytest
from test_learning_script import FACTS, _learning, _request, _story

from sketch2life.contracts.schemas.parent_story_runs import ParentStoryLearningV1
from sketch2life.domain.learning_script import check_learning_script, learning_view
from sketch2life.domain.video_direction import checked_direction
from sketch2life.infrastructure.config.settings import Settings
from sketch2life.infrastructure.knowledge.learning_request import build_learning_request

DIRECTION = {
    "background_en": "A sunny farm yard with a wooden fence.",
    "props": [{"name_en": "red barn", "side": "right", "size": "large"}],
}


def directed(**changes: Any) -> dict[str, Any]:
    learning = _learning()
    learning["scenes"][0]["direction"] = copy.deepcopy(DIRECTION)
    return {**learning, **changes}


def checked(learning: dict[str, Any]) -> dict[str, Any]:
    return check_learning_script(_story(), learning, request=_request(), subject="con gà")


def test_the_direction_of_a_scene_is_kept() -> None:
    kept = checked(directed())

    assert kept["scenes"][0]["direction"] == DIRECTION
    assert "direction" not in kept["scenes"][1]


@pytest.mark.parametrize(
    "direction",
    [
        "text",
        {"background_en": "Sân vườn đầy nắng đẹp.", "props": []},
        {"background_en": "A child in a sunny yard.", "props": []},
        {"background_en": "short", "props": []},
        {"props": []},
    ],
)
def test_a_direction_that_may_not_be_painted_is_left_out_and_the_story_stays(direction) -> None:
    learning = _learning()
    learning["scenes"][0]["direction"] = direction

    assert "direction" not in checked(learning)["scenes"][0]


@pytest.mark.parametrize(
    "prop",
    [
        {"name_en": "a boy", "side": "left", "size": "small"},
        {"name_en": "tree", "side": "top", "size": "small"},
        {"name_en": "tree", "side": "left", "size": "huge"},
        {"name_en": "cái cây", "side": "left", "size": "small"},
        {"name_en": "x" * 41, "side": "left", "size": "small"},
        "tree",
    ],
)
def test_a_prop_that_may_not_be_painted_is_left_out(prop) -> None:
    direction = {**DIRECTION, "props": [prop, *DIRECTION["props"]]}

    assert checked_direction(direction) == DIRECTION


def test_no_more_than_three_props() -> None:
    direction = {**DIRECTION, "props": DIRECTION["props"] * 5}

    assert len(checked_direction(direction)["props"]) == 3


def test_the_doubts_of_the_review_are_kept_and_shown() -> None:
    learning = directed(
        review={"scenes": [
            {"scene_index": 3, "flags": ["PICTURE", "AGE", "OTHER"]},
            {"scene_index": 9, "flags": ["AGE"]},
            {"scene_index": 1, "flags": []},
        ]}
    )

    kept = checked(learning)

    assert kept["review"] == {"scenes": [{"scene_index": 3, "flags": ["AGE", "PICTURE"]}]}
    assert learning_view(kept)["review"] == kept["review"]["scenes"]


@pytest.mark.parametrize("source", ["CHECKED", "OBSERVATION"])
def test_the_pipeline_fact_sources_are_accepted_and_not_called_person_checked(source) -> None:
    view = learning_view(checked(directed(fact_source=source)))

    assert (view["fact_source"], view["verified"]) == (source, False)
    ParentStoryLearningV1.model_validate(view)


def test_each_looked_up_point_names_its_page() -> None:
    learning = checked(directed(fact_source="CHECKED"))
    learning["sources"] = {
        "beak": {"title": "Gà", "url": "https://vi.wikipedia.org/wiki/G", "quote": "mỏ"},
    }

    view = learning_view(learning)

    assert view["sources"] == [
        {"point": "Gà dùng mỏ để mổ thóc.", "title": "Gà",
         "url": "https://vi.wikipedia.org/wiki/G"},
    ]
    ParentStoryLearningV1.model_validate(view)


def test_a_script_without_the_new_parts_is_shown_as_before() -> None:
    view = learning_view(checked(_learning()))

    assert set(view) == {"fact_source", "verified", "points"}


def block(**changes: Any) -> dict[str, Any] | None:
    class Cards:
        def approved_for_subject(self, _subject):
            raise AssertionError("the pipeline does not use hand-written cards")

    return build_learning_request(
        context={"age_months": 60}, subject="con gà", visible_features=[], lesson_notes=None,
        enabled=True, cards=Cards(), **changes,
    )


def test_a_pipeline_story_asks_for_direction_and_no_hand_written_card() -> None:
    request = block(pipeline=True)

    assert request["direction"] is True and request["facts"] == []


def test_a_lesson_story_keeps_its_notes_in_the_pipeline() -> None:
    request = build_learning_request(
        context={"age_months": 60}, subject="con gà", visible_features=[], lesson_notes="Gà.",
        enabled=True, pipeline=True,
    )

    assert (request["fact_source"], request["direction"]) == ("LESSON", True)


def test_the_pipeline_is_off_unless_switched_on() -> None:
    assert Settings.model_fields["story_pipeline"].default is False
    assert "direction" not in build_learning_request(
        context={"age_months": 60}, subject="con gà", visible_features=[], lesson_notes=None,
        enabled=True,
    )


def test_the_facts_of_a_checked_script_are_still_the_given_ones() -> None:
    from sketch2life.domain.learning_script import LearningScriptError

    changed = directed(fact_source="CHECKED")
    changed["facts"][0]["text"] = "Gà là một loài cá."

    with pytest.raises(LearningScriptError, match="LEARNING_FACT_CHANGED"):
        check_learning_script(_story(), changed, request=_request(facts=FACTS), subject="con gà")
