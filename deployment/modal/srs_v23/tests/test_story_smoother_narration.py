"""Offline regression cases for narration order, filler, repeated facts and movement."""

import json
import re
import sys
from pathlib import Path

import pytest

MODAL = Path(__file__).resolve().parents[1]
BACKEND = MODAL.parents[2] / "backend" / "src"
for folder in (MODAL, BACKEND):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

from story_writer import draft_adapter
from story_writer.checks import _narration
from story_writer.draft_adapter import adapt_draft
from story_writer.fallback import approved_rows
from story_writer.kinds import motion_family
from story_writer.pipeline import generate_reviewed_story
from story_writer.plan import _make_plot_plan, _observed_facts
from story_writer.planned_length import (
    planned_total_seconds,
    silence_report,
    story_voice_tempo,
)
from test_story_observed_weave import _plan
from test_story_repair_ladder import Writer


def _legacy():
    plan = _plan()
    plan.observation = False
    plan.plot = False
    return plan, _narration(plan, 2, ["Na dừng lại trước vũng nước."], [])


SHAPE = "Thân cá thường có hình bầu dục."
SHAPE_VARIANT = "Thân cá hình bầu dục giúp di chuyển dễ."


def _fish_plan(facts):
    data = {
        "role": "TEACHER", "confirmed_subject": "cá",
        "visible_features": ["thân hình bầu dục", "đuôi", "mang"],
        "lesson_direction": "Chú cá tên là Bi tìm viên sỏi trắng.", "child_age_months": 60,
        "learning": {
            "plot": True, "scene_count": 5, "scene_seconds": 7, "max_words": 23,
            "fact_source": "LESSON", "fact_count": 3, "facts": facts,
        },
    }
    plan = _make_plot_plan(data, facts)
    plan.name = "Bi"
    return plan


def _row(*lines, place="lake_bottom", action="descend"):
    return {"narration": list(lines), "place": place, "action": action, "props": [], "part": None}


@pytest.fixture
def shape_plan():
    return _fish_plan([{
        "id": "shape", "kind": "PART", "part": "thân", "text": SHAPE, "key_terms": ["thân"],
    }])


def test_fact_follows_the_actions_in_the_scene(shape_plan):
    draft = [_row("Chú cá Bi bơi chậm.", "Nước hồ lấp lánh."),
             _row(SHAPE, "Bi lặn xuống thấp.", "Bóng Bi lướt dưới nước.")]
    draft_adapter.smooth_draft(shape_plan, draft)
    assert draft[1]["narration"][0] == "Bi lặn xuống thấp."
    assert "hình bầu dục" in draft[1]["narration"][-1]


def test_preparation_without_a_visible_event_is_removed(shape_plan):
    draft = [_row("Chú cá Bi bơi chậm.", "Bi lặn xuống thấp.", "Chú cần chuẩn bị thật kỹ.")]
    draft_adapter.smooth_draft(shape_plan, draft)
    assert draft[0]["narration"] == ["Chú cá Bi bơi chậm.", "Bi lặn xuống thấp."]


def test_shape_fact_is_told_once_even_when_rephrased(shape_plan):
    draft = [
        _row("Chú cá Bi bơi chậm.", "Nước hồ lấp lánh."),
        _row("Bi lặn xuống thấp.", SHAPE),
        _row("Bi bơi qua đám rong.", SHAPE_VARIANT, "Bi lặn xuống thấp."),
    ]
    draft_adapter.smooth_draft(shape_plan, draft)
    assert SHAPE in draft[1]["narration"]
    assert draft[2]["narration"] == ["Bi bơi qua đám rong.", "Bi lặn xuống thấp."]
    assert shape_plan.assigned[1][0]["id"] == "shape"


def test_template_shows_the_drawn_shape_through_a_visible_event(shape_plan):
    spoken = _spoken(approved_rows(shape_plan))[1]
    assert "Nắng soi rõ thân cá hình bầu dục của Bi." in spoken
    assert SHAPE not in spoken


def test_the_lake_ending_names_the_destination_of_the_swim(shape_plan):
    draft = [
        _row("Bi lặn xuống thấp.", "Nước hồ lấp lánh."),
        _row("Bi đã tìm được viên sỏi trắng.", "Mặt hồ lấp lánh khi Bi bơi về.",
             place="lake_surface", action="rise"),
    ]
    draft[1]["props"] = ["white_pebble"]
    draft_adapter.smooth_draft(shape_plan, draft)
    assert draft[1]["narration"][-1] == "Bi bơi lên mặt hồ lấp lánh."


def test_reviewed_writer_reuses_its_calls_for_narration_cleanup(shape_plan):
    facts = shape_plan.block["facts"]
    rows = approved_rows(_make_plot_plan(shape_plan.data, facts, name_syllables=3))
    lines = [text.split(". ") for text in _spoken(rows)]
    lines = [[line.rstrip(".") + "." for line in scene] for scene in lines]
    # Replace an optional scenery sentence so the draft stays at three sentences.
    lines[0][-1] = "Chú cần chuẩn bị thật kỹ."
    model = Writer(lines)

    story, learning = generate_reviewed_story(shape_plan.data, facts, model)

    assert "chuẩn bị" not in story["scenes"][0]["narration"]
    assert learning["script_source"] == "MODEL"
    assert model.asked == ["sheet", "write", "safety", "list", "safety"]


@pytest.mark.parametrize(("arrival", "expected"), [
    ("Bi bơi về.", 1),
    ("Bi ngoi lên mặt hồ.", 0),
])
def test_lake_level_change_needs_an_explicit_arrival(shape_plan, arrival, expected):
    draft = [
        _row("Chú cá Bi bơi chậm.", SHAPE),
        _row(arrival, "Nước hồ lấp lánh.", place="lake_surface", action="rise"),
    ]
    _, faults = adapt_draft(shape_plan, draft)
    assert faults["PLACE_CHANGES_WITHOUT_TEXT"] == expected


def _fish_replay():
    root = Path(__file__).resolve().parents[4]
    saved = json.loads((root / "tmp/day43/real/r4/fish-ca.json").read_text(encoding="utf-8"))
    plan = _fish_plan(saved["learning"]["facts"])
    sections = [saved["opening"], *[
        ". ".join(saved["middle"].split(". ")[start:start + 3]).rstrip(".") + "."
        for start in (0, 3, 6)
    ], saved["ending"]]
    draft = [
        {"narration": re.split(r"(?<=\.)\s+", text), "place": "lake_bottom", "action": row["stage"]["move"],
         "props": [prop["name_en"] for prop in row["direction"]["props"]], "part": None}
        for text, row in zip(sections, saved["learning"]["scenes"], strict=True)
    ]
    draft[1]["narration"].insert(0, draft[1]["narration"].pop())
    draft[0]["narration"].append("Chú cần chuẩn bị thật kỹ.")
    draft[3]["narration"][1] = SHAPE_VARIANT
    draft[-1]["place"] = "lake_surface"
    draft[-1]["action"] = "rise"
    if smooth := getattr(draft_adapter, "smooth_draft", None):
        smooth(plan, draft)
    rows, faults = adapt_draft(plan, draft)
    draft[-1]["narration"][-1] = "Bi ngoi lên mặt hồ."
    repaired, repaired_faults = adapt_draft(plan, draft)
    template = approved_rows(plan)
    return plan, _spoken(rows), faults, _spoken(repaired)[-1], repaired_faults, _spoken(template)


def _spoken(rows):
    return [" ".join(row[key] for key in ("story_1", "story_2", "story_3") if row[key])
            for row in rows.values()]


def _catalogue_fixture():
    path = MODAL / "tests" / "fixtures" / "script_eval" / "cases.json"
    case = json.loads(path.read_text(encoding="utf-8"))[0]
    subject, features = case["subject"], case["visible_features"]
    facts = _observed_facts(subject, features)
    data = {
        "role": "PARENT", "confirmed_subject": subject, "visible_features": features,
        "adult_confirmed_idea": case["idea"], "child_age_months": case["age_months"],
        "learning": {
            "plot": True, "scene_count": 5, "scene_seconds": 7, "max_words": 23,
            "fact_source": "OBSERVATION", "fact_count": 3, "facts": facts,
        },
    }
    plan = _make_plot_plan(data, facts)
    lines = _spoken(approved_rows(plan))
    family = motion_family(subject)
    tempo = story_voice_tempo(family, 5, 7)
    return {"id": case["id"], "facts": sum(map(len, plan.assigned)), "scene": lines[1],
            "seconds": planned_total_seconds(lines, tempo), "silence": silence_report(family, lines, tempo)}


@pytest.mark.parametrize(("before", "text"), [
    ("pond", "Bi bơi xuống đáy hồ."),
    ("garden", "Bi đi tới mặt hồ."),
])
def test_lake_wording_counts_as_arriving_at_the_water(before, text):
    after = "lake_surface" if "mặt hồ" in text else "lake_bottom"

    assert draft_adapter.place_transition_issue(before, after, [text]) is None


if __name__ == "__main__":
    _, legacy = _legacy()
    plan, lines, faults, arrival, repaired_faults, template = _fish_replay()
    family = motion_family(plan.subject)
    tempo = story_voice_tempo(family, 5, 7)
    print(json.dumps({
        "legacy": legacy, "fish": lines, "facts": sum(map(len, plan.assigned)), "faults": faults,
        "words": [len(line.split()) for line in lines], "seconds": planned_total_seconds(lines, tempo),
        "silence": silence_report(family, lines, tempo), "arrival": arrival,
        "repaired_faults": repaired_faults, "template": template, "catalogue": _catalogue_fixture(),
    }))
