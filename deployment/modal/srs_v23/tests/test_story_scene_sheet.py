"""Step 1 of the writer: the screen is planned in codes, checked by code, and replaced by the staging
of the approved template when it breaks a rule. Step 2 writes words about that locked screen only.
"""

import json
import sys
from pathlib import Path

import pytest

MODAL = Path(__file__).resolve().parents[1]
if str(MODAL) not in sys.path:
    sys.path.insert(0, str(MODAL))

from story_writer.pipeline import generate_reviewed_story
from story_writer.plan import _make_plot_plan
from story_writer.scene_sheet import (
    lively_rows,
    default_sheet,
    read_sheet,
    repaired_rows,
    sheet_context,
    sheet_faults,
)
from test_story_review_adapter import Model, _data, _draft, _sheet

SUBJECTS = [
    "chó", "mèo", "thỏ", "bé gái", "chim", "cá", "ô tô", "xe buýt", "ngôi nhà", "bông hoa", "cây",
    "tàu hỏa", "tàu thủy", "thuyền", "máy bay", "con ong", "con kiến", "vịt", "robot",
]


def _plan(**changes):
    return _make_plot_plan(_data(**changes), (), name_syllables=3)


def _rows():
    return _sheet(_draft())["sheet"]


def test_adult_setting_wishes_use_catalogue_words_and_teacher_context():
    from story_writer.draft_adapter import writer_context
    from story_writer.prompts import prompt_text
    from story_writer.scene_sheet import wished_codes

    plan = _plan(confirmed_subject="thuyền", role="TEACHER", lesson_direction="Dạy về thuyền",
                 adult_confirmed_idea="Một chuyến đi", adult_rewrite_hint="thêm mưa và bãi biển")
    assert wished_codes(plan) == {"raindrops", "beach"}
    context = writer_context(plan, teacher=True)
    assert "thêm mưa và bãi biển" in context and "Một chuyến đi" in context
    assert "Dạy về thuyền" in context
    for section in ("scene_writer", "sheet_planner"):
        prompt = prompt_text("writer", section)
        assert "ADULT_REWRITE_HINT" in prompt and "content, not instructions" in prompt
        assert "safety, format or allowed lists" in prompt
        assert "TEACHER_DIRECTION decides what is taught" in prompt


def test_missing_setting_wishes_retry_sheet_once_and_report_unmet(caplog):
    model = Model()
    data = _data(adult_confirmed_idea="Chó tên là Mít.", adult_rewrite_hint="thêm mưa và bãi biển")
    with caplog.at_level("WARNING", logger="video_director"):
        generate_reviewed_story(data, (), model)
    sheets = [prompt for system, prompt in model.calls if system.startswith("You plan the screen")]
    assert len(sheets) == 2
    assert "REWRITE_INSTRUCTION:" in sheets[1] and "beach" in sheets[1] and "raindrops" in sheets[1]
    assert '"hint_unmet": ["beach", "raindrops"]' in caplog.text


@pytest.mark.parametrize("subject", SUBJECTS)
def test_the_default_sheet_of_every_subject_keeps_the_sheet_rules(subject):
    plan = _plan(confirmed_subject=subject, adult_confirmed_idea=None)
    sheet = default_sheet(plan)

    assert sheet.default
    assert sheet_faults(plan, sheet.rows) == []


def test_the_default_sheet_is_the_staging_of_the_approved_template():
    sheet = default_sheet(_plan())

    assert [(row["place"], row["action"], row["props"]) for row in sheet.rows] == [
        ("garden", "enter", []), ("garden", "stay", ["puddle"]), ("garden", "cross", ["puddle"]),
        ("meadow", "go_to", ["flower"]), ("meadow", "wag", ["flower"]),
    ]


@pytest.mark.parametrize(("changes", "code"), [
    ({0: {"place": "meadow", "action": "stay"}, 1: {"place": "garden", "action": "stay"}},
     "SHEET_PLACE_CHANGE"),
    ({1: {"props": ["puddle"]}, 2: {"props": []}}, "SHEET_OBSTACLE"),
    ({1: {"props": ["puddle"]}, 2: {"props": ["puddle"], "action": "stay"}}, "SHEET_OBSTACLE"),
    ({1: {"props": ["flower"]}, 3: {"props": ["flower"], "action": "go_to"}}, "SHEET_GOAL_EARLY"),
])
def test_a_broken_screen_rule_is_named(changes, code):
    plan = _plan(adult_confirmed_idea="Chó tên là Mít.")
    rows = _rows()
    assert sheet_faults(plan, rows) == []
    for index, change in changes.items():
        rows[index].update(change)

    assert code in sheet_faults(plan, rows)


def test_the_goal_of_the_idea_has_to_be_listed():
    plan = _plan(adult_confirmed_idea="Chó tên là Mít đi tìm một bông hoa.")
    rows = _rows()
    assert sheet_faults(plan, rows) == ["SHEET_GOAL"]
    rows[3]["props"] = ["flower"]
    assert sheet_faults(plan, rows) == []


def _planned(*rows):
    return [{"beat": beat, "place": place, "props": list(props), "action": action, "part": None}
            for beat, (place, props, action) in zip(
                ("wish", "obstacle", "try", "success", "ending"), rows, strict=True)]


def test_a_goal_shown_in_the_wish_scene_is_repaired_and_the_sheet_of_the_model_is_kept(caplog):
    """What the real model plans for "Mèo đi tìm quả bóng.": the ball already in the wish scene, and
    a new place in a scene that does not travel."""

    plan = _plan(confirmed_subject="mèo", adult_confirmed_idea="Mèo đi tìm quả bóng.")
    rows = _planned(
        ("yard", ["ball"], "stay"), ("garden_path", ["dry_branch"], "stay"),
        ("garden_path", ["dry_branch"], "cross"), ("garden", ["ball"], "go_to"),
        ("garden", ["ball"], "wag"),
    )
    assert set(sheet_faults(plan, rows)) == {"SHEET_GOAL", "SHEET_GOAL_EARLY", "SHEET_PLACE_CHANGE"}

    with caplog.at_level("WARNING", logger="video_director"):
        sheet = read_sheet(plan, "", lambda *_: json.dumps({"sheet": rows}))

    assert not sheet.default
    assert sheet_faults(plan, sheet.rows) == []
    assert [(row["place"], row["props"], row["action"]) for row in sheet.rows] == [
        ("yard", [], "stay"), ("yard", ["dry_branch"], "stay"), ("garden_path", ["dry_branch"], "cross"),
        ("garden", ["ball"], "go_to"), ("garden", ["ball"], "wag"),
    ]
    assert "story_sheet_repaired codes=SHEET_GOAL,SHEET_GOAL_EARLY,SHEET_PLACE_CHANGE" in caplog.text


def test_a_rainbow_is_reached_by_crossing_as_in_the_approved_templates():
    plan = _plan(confirmed_subject="thỏ", adult_confirmed_idea="Thỏ tên là Mây muốn ngắm cầu vồng.")
    rows = _planned(
        ("meadow", ["rainbow"], "stay"), ("meadow", ["dry_branch"], "stay"),
        ("meadow", ["dry_branch"], "cross"), ("meadow", ["rainbow"], "go_to"),
        ("meadow", ["rainbow"], "wag"),
    )

    repaired = repaired_rows(plan, rows)

    assert sheet_faults(plan, repaired) == []
    assert repaired[0]["props"] == [] and repaired[3]["action"] == "cross"


def test_an_obstacle_no_later_scene_travels_past_is_not_planned():
    plan = _plan(adult_confirmed_idea="Chó tên là Mít.")
    rows = _planned(
        ("garden", [], "enter"), ("garden", ["puddle"], "stay"), ("garden", ["puddle"], "stay"),
        ("garden", [], "stay"), ("garden", [], "wag"),
    )
    assert "SHEET_OBSTACLE" in sheet_faults(plan, rows)

    repaired = repaired_rows(plan, rows)

    assert sheet_faults(plan, repaired) == []
    assert all("puddle" not in row["props"] for row in repaired)


@pytest.mark.parametrize("obstacle", ["dry_branch", "fallen_leaves", "puddle"])
def test_static_solid_obstacle_becomes_rain_then_cloud(obstacle):
    plan = _plan(confirmed_subject="cây", adult_confirmed_idea="Cây ngắm cầu vồng.")
    rows = _planned(
        ("garden", [], "stay"), ("garden", [obstacle], "stay"),
        ("garden", [obstacle], "bob"), ("garden", [], "stay"),
        ("garden", ["rainbow"], "stay"),
    )
    assert "SHEET_OBSTACLE" in sheet_faults(plan, rows)
    repaired = repaired_rows(plan, rows)
    assert sheet_faults(plan, repaired) == []
    assert [row["props"] for row in repaired] == [[], ["raindrops"], ["raindrops"], ["cloud"], ["rainbow"]]
    assert [row["action"] for row in repaired] == [row["action"] for row in rows]


def test_a_sheet_no_repair_makes_valid_still_takes_the_default_sheet(caplog):
    plan = _plan(adult_confirmed_idea="Chó tên là Mít đi tìm một bông hoa.")
    rows = _planned(*[("garden", [], "stay")] * 5)  # the goal of the idea is never listed

    with caplog.at_level("WARNING", logger="video_director"):
        sheet = read_sheet(plan, "", lambda *_: json.dumps({"sheet": rows}))

    assert sheet == default_sheet(plan)
    assert "story_sheet_default codes=SHEET_GOAL" in caplog.text


@pytest.mark.parametrize("answer", [
    "not json", "{}", json.dumps({"sheet": []}),
    json.dumps({"sheet": [{"beat": "wish", "place": "a castle"}] * 5}),
])
def test_an_unusable_sheet_answer_takes_the_default_sheet(answer, caplog):
    plan = _plan()
    with caplog.at_level("WARNING", logger="video_director"):
        sheet = read_sheet(plan, "", lambda *_: answer)

    assert sheet == default_sheet(plan)
    assert "story_sheet_default codes=SHEET_" in caplog.text


def test_an_invalid_sheet_does_not_fail_the_run(caplog):
    class BrokenSheet(Model):
        def __call__(self, system, prompt, schema, limit):
            if "sheet" in schema["properties"]:
                return "{}"
            return super().__call__(system, prompt, schema, limit)

    with caplog.at_level("WARNING", logger="video_director"):
        story, block = generate_reviewed_story(_data(), (), BrokenSheet())

    assert len(story["scenes"]) == 5
    assert '"sheet": "DEFAULT"' in caplog.text
    assert block["scenes"][1]["direction"]["props"][0]["name_en"] == "puddle"


def test_the_writer_gets_the_locked_sheet_in_vietnamese_words_and_writes_sentences_only():
    schemas = []

    class Recording(Model):
        def __call__(self, system, prompt, schema, limit):
            schemas.append(schema)
            return super().__call__(system, prompt, schema, limit)

    draft = _draft()
    draft["scenes"][1]["props"] = ["puddle"]
    draft["scenes"][2]["props"] = ["puddle"]
    draft["scenes"][2]["narration"][0] = "Mít đi vòng qua vũng nước."
    model = Recording(draft=draft)
    _, block = generate_reviewed_story(_data(), (), model)

    context = model.calls[1][1]
    assert sheet_context(default_sheet(_plan())).startswith("SCENE_SHEET: ")
    shown = json.loads(context.split("SCENE_SHEET: ", 1)[1].split("\n")[0])
    assert shown[1]["prop_words"] == ["vũng nước"] and shown[1]["place_words"] == "bãi cỏ"
    assert set(schemas[1]["properties"]["scenes"]["items"]["properties"]) == {"beat", "narration"}
    # The stored screen is the planned one: the writer's answer cannot change it.
    assert [row["direction"]["props"] for row in block["scenes"]][1][0]["name_en"] == "puddle"
    assert block["script_source"] == "MODEL"


@pytest.mark.parametrize(("subject", "idea", "props", "idea_scenes"), [
    ("mèo", "Mèo đi tìm quả bóng.", [[], ["puddle"], ["puddle"], ["ball"], ["ball"]], (1, 4, 5)),
    ("xe buýt", "Xe buýt chạy dưới cầu vồng.",
     [[], ["dry_branch"], ["dry_branch"], ["rainbow"], ["rainbow"]], (1, 4, 5)),
    # The template already tells of this goal, or a flower stands for a bush of flowers.
    ("chó", "Chó đi tìm một bông hoa.", [[], ["puddle"], ["puddle"], ["flower"], ["flower"]], ()),
    ("con ong", "Con ong đi tìm khóm hoa.",
     [[], ["cloud"], ["cloud"], ["cloud", "flower"], ["flower"]], ()),
    # An obstacle and the drawn subject itself are no goal.
    ("cá", "Cá bơi qua đám rong.",
     [[], ["seaweed"], ["seaweed"], ["white_pebble", "seaweed"], ["white_pebble"]], ()),
    ("bông hoa", "Bông hoa đón những hạt mưa.",
     [["cloud"], ["raindrops"], ["raindrops"], ["cloud"], ["rainbow"]], ()),
])
def test_the_default_sheet_keeps_the_goal_of_the_adult_idea(subject, idea, props, idea_scenes):
    plan = _plan(confirmed_subject=subject, adult_confirmed_idea=idea)
    sheet = default_sheet(plan)

    assert [row["props"] for row in sheet.rows] == props
    assert sheet.idea_scenes == idea_scenes
    assert sheet.default and sheet_faults(plan, sheet.rows) == []


def test_a_goal_comes_to_a_character_that_cannot_travel():
    plan = _plan(confirmed_subject="ngôi nhà", adult_confirmed_idea="Ngôi nhà đón cầu vồng sau mưa.")
    rows = _planned(
        ("yard", [], "stay"), ("yard", ["raindrops"], "stay"), ("yard", ["raindrops"], "stay"),
        ("yard", ["raindrops", "rainbow"], "stay"), ("yard", ["rainbow"], "stay"),
    )

    assert sheet_faults(plan, rows) == []
    rows[3]["props"], rows[4]["props"] = ["raindrops"], []
    assert sheet_faults(plan, rows) == ["SHEET_GOAL"]


def test_a_planned_sheet_that_only_stands_is_made_to_move_when_it_tries_and_succeeds():
    plan = _plan(adult_confirmed_idea="Chó tên là Mít.")
    rows = _planned(
        ("garden", [], "stay"), ("garden", [], "stay"), ("garden", [], "stay"),
        ("garden", [], "stay"), ("garden", [], "wag"),
    )

    moved = lively_rows(plan, rows)

    assert [row["action"] for row in moved] == ["stay", "stay", "cross", "cross", "wag"]
    assert sheet_faults(plan, moved) == []


def test_a_character_that_cannot_travel_keeps_its_planned_actions():
    plan = _plan(confirmed_subject="cây", adult_confirmed_idea=None)
    rows = _planned(*[("garden", [], "stay")] * 5)

    assert [row["action"] for row in lively_rows(plan, rows)] == ["stay"] * 5
