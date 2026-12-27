"""The model-written story stays inside the owner-approved place and prop codes."""

import copy
import re
import sys
from pathlib import Path

import pytest

MODAL = Path(__file__).resolve().parents[1]
if str(MODAL) not in sys.path:
    sys.path.insert(0, str(MODAL))

from story_writer.draft_adapter import adapt_draft
from story_writer.kinds import (
    APPROVED_PLACES,
    APPROVED_PROPS,
    PLACE_EXAMPLES,
    approved_place_code,
    approved_prop_code,
    never_prop,
)
from story_writer.pipeline import safety_fallback
from story_writer.plan import _make_plot_plan
from story_writer.prompts import prompt_text

SUBJECTS = {
    "walker4": "chó", "walker2": "bé gái", "flyer": "chim", "swimmer": "cá",
    "vehicle": "ô tô", "static": "nhà",
}
_BEATS = ("wish", "obstacle", "try", "success", "ending")


def _request(subject):
    return {
        "role": "PARENT", "confirmed_subject": subject, "visible_features": [],
        "adult_confirmed_idea": "Nhân vật tên là Na.", "child_age_months": 60,
        "learning": {"plot": True, "scene_count": 5, "scene_seconds": 6, "max_words": 30,
                     "fact_source": "OBSERVATION", "fact_count": 0, "facts": []},
    }


def _plan(subject):
    return _make_plot_plan(_request(subject), (), name_syllables=1)


def _approved_draft(subject):
    """The approved fallback story of a kind, read back as a model draft."""

    story, block = safety_fallback(_request(subject))
    draft = []
    for beat, scene, row in zip(_BEATS, story["scenes"], block["scenes"], strict=True):
        direction = row["direction"]
        draft.append({
            "beat": beat,
            "narration": [line for line in re.split(r"(?<=[.!])\s+", scene["narration"]) if line],
            "place": direction["background_en"],
            "props": [prop["name_en"] for prop in direction["props"]],
            "action": row["stage"]["move"], "part": row.get("part"),
        })
    return draft


@pytest.mark.parametrize("kind", SUBJECTS)
def test_an_approved_story_read_back_as_a_draft_has_no_fault(kind):
    _, faults = adapt_draft(_plan(SUBJECTS[kind]), _approved_draft(SUBJECTS[kind]))
    assert {code: count for code, count in faults.items() if count} == {}


@pytest.mark.parametrize("kind", ["walker4", "swimmer"])
def test_an_invented_prop_is_refused_by_name_with_its_own_fault(kind):
    draft = _approved_draft(SUBJECTS[kind])
    draft[1]["props"] = [*draft[1]["props"], "treasure chest"][:3]
    findings = {}
    rows, faults = adapt_draft(_plan(SUBJECTS[kind]), draft, findings)
    assert faults["PROP_NOT_APPROVED"] == 1
    assert faults["OBJECT_NOT_IN_SCENE"] == 0
    assert findings["PROP_NOT_APPROVED"] == {"treasure chest": 1}
    assert all(prop["name_en"] in APPROVED_PROPS for prop in rows[2]["props"])


@pytest.mark.parametrize(("name", "code"), [
    ("red rose", "flower"), ("sunflower", "flower"), ("tulip", "flower"), ("rose bush", "flower_bush"),
    ("stick", "dry_branch"), ("twig", "dry_branch"), ("stone", "white_pebble"),
    ("water puddle", "puddle"), ("fallen leaves", "fallen_leaves"), ("shop stall", "market_stall"),
    ("football", "ball"), ("seaweed", "seaweed"), ("rainbow", "rainbow"),
])
def test_a_name_outside_the_list_maps_to_the_nearest_approved_code(name, code):
    assert approved_prop_code(name) == code


@pytest.mark.parametrize("name", ["treasure chest", "swing", "bench", "traffic light", "coral"])
def test_a_name_with_no_near_code_is_not_approved(name):
    assert approved_prop_code(name) is None
    assert never_prop(name) is False


@pytest.mark.parametrize("name", [
    "knife", "little boy", "girl", "dog", "red car", "school bus", "fire", "campfire", "scissors",
    "medicine", "road sign", "brand logo", "butterfly",
])
def test_a_never_prop_gets_a_specific_fault(name):
    assert never_prop(name) is True
    draft = _approved_draft("chó")
    draft[2]["props"] = [name]
    findings = {}
    _, faults = adapt_draft(_plan("chó"), draft, findings)
    assert faults["PROP_NEVER_ALLOWED"] == 1
    assert faults["PROP_NOT_APPROVED"] == 0
    assert findings["PROP_NEVER_ALLOWED"] == {name: 1}


def test_a_synonym_prop_is_kept_as_its_approved_code():
    draft = _approved_draft("chó")
    draft[1]["props"] = ["water puddle"]
    rows, faults = adapt_draft(_plan("chó"), draft)
    assert faults["PROP_NOT_APPROVED"] == 0
    assert [prop["name_en"] for prop in rows[2]["props"]] == ["puddle"]


def test_scenery_listed_as_a_prop_is_dropped_without_a_fault():
    draft = _approved_draft("chó")
    draft[2]["props"] = ["grass", "sky"]
    rows, faults = adapt_draft(_plan("chó"), draft)
    assert faults["PROP_NOT_APPROVED"] == 0
    assert rows[3]["props"] == []


@pytest.mark.parametrize("code", APPROVED_PLACES)
def test_every_approved_place_is_recognised_from_its_description(code):
    from story_writer.kinds import PLACE_EXAMPLES

    assert approved_place_code(PLACE_EXAMPLES[code]) == code


@pytest.mark.parametrize("text", [
    "A desert with palm trees and golden sand.",
    "A tall castle with a wide moat.",
    "A dark cave with glittering crystals.",
])
def test_a_place_outside_the_catalogue_is_a_specific_fault(text):
    assert approved_place_code(text) is None
    draft = _approved_draft("chó")
    draft[2]["place"] = text
    findings = {}
    _, faults = adapt_draft(_plan("chó"), draft, findings)
    assert faults["PLACE_NOT_APPROVED"] == 1
    assert "PLACE_NOT_APPROVED" in findings


def test_the_village_road_is_for_vehicles_only():
    from story_writer.kinds import PLACE_EXAMPLES

    road = PLACE_EXAMPLES["village_road"]
    draft = _approved_draft("chó")
    draft[2]["place"] = road
    _, faults = adapt_draft(_plan("chó"), draft)
    assert faults["PLACE_NOT_FOR_KIND"] == 1
    draft = _approved_draft("ô tô")
    draft[2]["place"] = road
    _, faults = adapt_draft(_plan("ô tô"), draft)
    assert faults["PLACE_NOT_FOR_KIND"] == 0


def test_an_invented_flower_in_the_place_is_read_as_the_approved_flower():
    draft = _approved_draft("chó")
    draft[3]["place"] = "A wide green meadow with a red rose, a sunflower and soft hills far away."
    rows, faults = adapt_draft(_plan("chó"), draft)
    # The words of a description are never stored: the background is the one of the place code.
    assert rows[4]["background_en"] == PLACE_EXAMPLES["meadow"]
    assert faults["BACKGROUND_OBJECT_NOT_APPROVED"] == 0


def test_the_goal_flower_painted_early_as_a_rose_is_a_goal_prop_fault():
    draft = _approved_draft("chó")
    draft[3]["props"] = ["flower"]
    draft[0]["place"] = "A small sunny garden with a red rose, green grass and a dry path."
    _, faults = adapt_draft(_plan("chó"), draft)
    assert faults["GOAL_PROP_BEFORE_REACHED"] >= 1


@pytest.mark.parametrize("thing", ["bench", "swing", "fountain", "bridge", "tent"])
def test_an_invented_object_in_the_place_is_a_specific_fault(thing):
    draft = _approved_draft("chó")
    draft[1]["place"] = f"A small sunny garden with green grass, a dry path and a wooden {thing}."
    findings = {}
    _, faults = adapt_draft(_plan("chó"), draft, findings)
    assert faults["BACKGROUND_OBJECT_NOT_APPROVED"] == 1
    assert findings["BACKGROUND_OBJECT_NOT_APPROVED"] == {thing: 1}


def test_the_wish_beat_may_name_the_goal_without_declaring_it():
    draft = _approved_draft("chó")
    assert "hoa" in draft[0]["narration"][0].lower()
    assert draft[0]["props"] == []
    _, faults = adapt_draft(_plan("chó"), draft)
    assert faults["OBJECT_NOT_IN_SCENE"] == 0


def test_a_later_beat_naming_an_approved_prop_must_declare_it():
    draft = _approved_draft("cá")
    draft[2]["props"] = []
    findings = {}
    _, faults = adapt_draft(_plan("cá"), draft, findings)
    assert faults["OBJECT_NOT_IN_SCENE"] >= 1


def test_a_travel_phrase_in_one_sentence_does_not_borrow_a_place_from_the_next():
    draft = _approved_draft("chó")
    draft[2]["narration"] = ["Na đi bộ theo lối mòn bên vườn.", "Lối này dẫn tới bãi cỏ."]
    _, faults = adapt_draft(_plan("chó"), draft)
    assert faults["TEXT_MOVES_BUT_PLACE_SAME"] == 0


def test_a_sentence_that_goes_to_a_new_place_still_needs_the_place_to_change():
    draft = _approved_draft("chó")
    draft[1]["narration"] = ["Na đi tới bãi cỏ xanh.", "Na dừng lại bên lối nhỏ."]
    _, faults = adapt_draft(_plan("chó"), draft)
    assert faults["TEXT_MOVES_BUT_PLACE_SAME"] == 1


def test_the_writer_prompt_lists_every_approved_place_and_prop_and_the_never_props():
    text = prompt_text("writer", "sheet_planner")
    for code in (*APPROVED_PLACES, *APPROVED_PROPS):
        assert code in text, code
    for word in ("people", "animals", "vehicles", "text", "brands", "fire", "knives", "scissors", "medicine"):
        assert word in text, word
    assert "village_road" in text and "vehicles only" in text
    assert "Only listed" in text
    assert "may also name the goal" in prompt_text("writer", "scene_writer")


def test_a_screen_outside_the_approved_lists_never_reaches_the_writer():
    from story_writer.scene_sheet import default_sheet, sheet_faults

    assert "APPROVED_PROPS" in prompt_text("reviewer", "thing_lister")
    plan = _plan("chó")
    for key, value in (("props", ["umbrella"]), ("props", ["dog"]), ("place", "a garden"),
                       ("place", "village_road"), ("action", "jump")):
        rows = [dict(row) for row in default_sheet(plan).rows]
        rows[0][key] = value
        assert sheet_faults(plan, rows) == ["SHEET_SHAPE"], value


def test_the_writer_context_carries_the_approved_lists_as_data():
    from story_writer.draft_adapter import writer_context

    context = writer_context(_plan("chó"), teacher=False)
    assert "APPROVED_PLACES:" in context and "APPROVED_PROPS:" in context
    assert "village_road" not in context.split("APPROVED_PLACES:")[1].split("\n")[0]
    vehicle = writer_context(_plan("ô tô"), teacher=False)
    assert "village_road" in vehicle.split("APPROVED_PLACES:")[1].split("\n")[0]


def test_replaying_a_draft_does_not_change_the_draft():
    draft = _approved_draft("chó")
    draft[1]["props"] = ["red rose", "water puddle"]
    before = copy.deepcopy(draft)
    adapt_draft(_plan("chó"), draft)
    assert draft == before


@pytest.mark.parametrize(
    ("words", "code"),
    [
        ("a police station", "police_station"), ("the police post", "police_station"),
        ("police", "police_station"), ("a fire station", "fire_station"),
        ("the firehouse", "fire_station"), ("an old fire house", "fire_station"),
        ("the police station on the road", "police_station"),
    ],
)
def test_station_words_resolve_to_the_station_codes(words, code):
    assert code in APPROVED_PLACES
    assert approved_place_code(words) == code


def test_a_bare_station_names_no_approved_place():
    assert approved_place_code("a station") is None
