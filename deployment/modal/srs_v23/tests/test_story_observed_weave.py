"""Observed parts are told inside a sentence about something shown (plan section 4.5), and a
sentence that repeats the previous action of its scene with modifiers added is a repeat.

``V7`` is the draft of the real run of 2026-12-03 that told three bare part facts.
"""

import sys
from itertools import pairwise
from pathlib import Path

import pytest

MODAL = Path(__file__).resolve().parents[1]
BACKEND = MODAL.parents[2] / "backend" / "src"
for folder in (MODAL, BACKEND):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

from story_writer.draft_adapter import (
    BEATS,
    _drop_scene_repeats,
    _modified_repeat,
    adapt_draft,
    weave_observed_parts,
)
from story_writer.fallback import _approved_sections, _template_rows
from story_writer.pipeline import generate_reviewed_story
from story_writer.plan import _make_plot_plan, _observed_facts
from story_writer.planned_length import silence_report
from test_story_repair_ladder import Writer

V7 = (
    ("Chú chó Na đi vào khu vườn.", "Na đi tìm một bông hoa.", "Chú đi thật chậm rãi."),
    ("Na dừng lại trước vũng nước.", "Chó có tai cụp.", "Na đứng yên nhìn vũng nước."),
    ("Na đi qua vũng nước.", "Chó có mắt tròn.", "Na đi cẩn thận qua vũng nước."),
    ("Na đi tới bãi cỏ.", "Chó có đuôi cong lên.", "Na thấy một bông hoa vàng."),
    ("Na vẫy đuôi trước bông hoa.", "Chú rất vui mừng.", "Na tìm thấy bông hoa rồi."),
)
SCREEN = (
    ("garden", [], "enter"), ("garden", ["puddle"], "stay"), ("garden", ["puddle"], "cross"),
    ("meadow", ["flower"], "go_to"), ("meadow", ["flower"], "wag"),
)
AFTER = (
    "Chú chó Na đi vào khu vườn. Na đi tìm một bông hoa. Chú đi thật chậm rãi.",
    "Na dừng lại trước vũng nước. Na khẽ động đôi tai cụp. Na đứng yên nhìn vũng nước.",
    "Na đi qua vũng nước. Chó có mắt tròn.",
    "Na đi tới bãi cỏ. Na vẫy chiếc đuôi cong lên. Na thấy một bông hoa vàng.",
    "Na vẫy đuôi trước bông hoa. Chú rất vui mừng. Na tìm thấy bông hoa rồi.",
)


def _data(source="OBSERVATION"):
    features = ["tai cụp", "mắt tròn", "đuôi cong lên"]
    return {
        "role": "PARENT", "confirmed_subject": "chó", "visible_features": features,
        "adult_confirmed_idea": "Chó tên là Na muốn tìm một bông hoa.", "child_age_months": 47,
        "learning": {
            "plot": True, "scene_count": 5, "scene_seconds": 7, "max_words": 23,
            "fact_source": source, "fact_count": 3, "facts": _observed_facts("chó", features),
        },
    }


def _plan(data=None):
    data = data or _data()
    return _make_plot_plan(data, data["learning"]["facts"], name_syllables=3)


def _draft(lines=V7):
    return [
        {"beat": beat, "narration": list(told), "place": place, "props": list(props),
         "action": action, "part": None}
        for beat, told, (place, props, action) in zip(BEATS, lines, SCREEN, strict=True)
    ]


def _v7_story():
    data = _data()
    sheet = [
        {"beat": beat, "place": place, "props": props, "action": action, "part": None}
        for beat, (place, props, action) in zip(BEATS, SCREEN, strict=True)
    ]
    model = Writer([list(lines) for lines in V7], sheet=sheet)
    return data, generate_reviewed_story(data, data["learning"]["facts"], model), model


def test_the_v7_story_tells_the_parts_woven_and_passes_the_backend() -> None:
    from sketch2life.domain.learning_script import check_learning_script

    data, (story, learning), model = _v7_story()

    narrated = tuple(scene["narration"] for scene in story["scenes"])
    assert narrated == (*AFTER[:2], AFTER[2] + " Lối này dẫn tới bãi cỏ.", *AFTER[3:])
    assert silence_report("walker4", narrated, learning["voice_tempo"])["gate"] == "PASS"
    assert learning["script_source"] == "MODEL"
    assert not any(asked.startswith("rewrite") for asked in model.asked)
    check_learning_script(
        story, learning, request={**data["learning"], "facts": []}, subject="chó",
    )


def test_the_v7_silence_share_is_measured() -> None:
    before = silence_report("walker4", [" ".join(lines) for lines in V7], 0.91)
    after = silence_report("walker4", list(AFTER), 0.91)

    assert before["silence_share"] == 0.3519
    assert after["silence_share"] > before["silence_share"]  # a sentence left; walker4 measures only


def test_weaving_twice_changes_nothing_and_adds_no_fault() -> None:
    plan, draft = _plan(), _draft()
    _drop_scene_repeats(plan, draft)
    _rows, before = adapt_draft(plan, draft)
    weave_observed_parts(plan, draft)
    once = [list(scene["narration"]) for scene in draft]
    weave_observed_parts(plan, draft)

    assert [scene["narration"] for scene in draft] == once
    _rows, after = adapt_draft(plan, draft)
    assert not after - before


def test_a_bare_fact_leaves_when_the_scene_already_tells_the_part() -> None:
    lines = list(V7)
    lines[1] = ("Na dừng lại trước vũng nước.", "Chó có tai cụp.", "Na nghiêng tai nhìn vũng nước.")
    plan, draft = _plan(), _draft(lines)

    weave_observed_parts(plan, draft)

    assert draft[1]["narration"] == ["Na dừng lại trước vũng nước.", "Na nghiêng tai nhìn vũng nước."]


@pytest.mark.parametrize("source", ["LESSON", "CHECKED"])
def test_lesson_facts_are_never_woven(source) -> None:
    plan, draft = _plan(), _draft()
    plan.block = {**plan.block, "fact_source": source}
    plan.observation = False

    weave_observed_parts(plan, draft)

    assert [scene["narration"] for scene in draft] == [list(lines) for lines in V7]


@pytest.mark.parametrize(("earlier", "line"), [
    ("Na đi qua vũng nước.", "Na đi cẩn thận qua vũng nước."),
    ("Na đi tới bãi cỏ.", "Na lại đi thật chậm rãi tới bãi cỏ."),
])
def test_the_same_action_with_modifiers_is_a_repeat(earlier, line) -> None:
    assert _modified_repeat(line, [earlier])


@pytest.mark.parametrize(("earlier", "line"), [
    ("Na dừng lại trước vũng nước.", "Na đứng yên nhìn vũng nước."),
    ("Na đi qua vũng nước.", "Na đi vòng qua vũng nước."),
    ("Na đi tới bãi cỏ.", "Na đi tới bãi cỏ xanh."),
    ("Na đi cẩn thận qua vũng nước.", "Na đi qua vũng nước."),
])
def test_a_new_action_or_thing_is_no_repeat(earlier, line) -> None:
    assert not _modified_repeat(line, [earlier])


def test_a_repeat_that_cannot_leave_is_counted() -> None:
    lines = list(V7)
    lines[2] = ("Na đi qua vũng nước.", "Na đi cẩn thận qua vũng nước.")
    plan, draft = _plan(), _draft(lines)
    plan.assigned = [[] for _ in plan.numbers]

    _drop_scene_repeats(plan, draft)

    assert len(draft[2]["narration"]) == 2
    _rows, faults = adapt_draft(plan, draft)
    assert faults["REPEAT"] >= 1


def test_no_approved_template_scene_holds_a_repeat() -> None:
    families = {"air": "vehicle", "rail": "vehicle", "water": "vehicle",
                "insect": "flyer", "crawler": "walker4"}
    seen = 0
    for name, section in _approved_sections().items():
        if not any(line.startswith("| wish | ") for line in section.splitlines()):
            continue
        for lines, *_rest, _part, replacement in _template_rows(section, families.get(name, name)):
            told = [text for _, text in lines]
            for index, line in enumerate(told):
                assert not _modified_repeat(line, told[:index]), (name, line)
            for first, second in pairwise(told):
                assert not _modified_repeat(second, [first]), (name, second)
            seen += 1
    assert seen >= 55
