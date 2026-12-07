"""The repair ladder: only the failing scene is written again; a scene that keeps failing takes the
approved template row of its beat, and the assembled story is checked whole (owner decision OD-3);
the whole template is the last step.
"""

import json
import sys
from collections import Counter
from pathlib import Path

import pytest

MODAL = Path(__file__).resolve().parents[1]
BACKEND = MODAL.parents[2] / "backend" / "src"
for folder in (MODAL, BACKEND):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

from story_writer.draft_adapter import repair_sentences
from story_writer.fallback import approved_scene_rows
from story_writer.pipeline import generate, generate_reviewed_story
from story_writer.plan import STORY_KEYS, _make_plot_plan
from story_writer.scene_sheet import default_sheet, mixed_findings
from test_story_review_adapter import _data

UNLISTED = "Mít lội theo lối nhỏ."


def _plan():
    return _make_plot_plan(_data(), (), name_syllables=3)


def _lines():
    """Sentences that fit the default sheet of a dog, standing for what the model writes."""

    rows = approved_scene_rows(_plan())
    lines = [[rows[n][key] for key in STORY_KEYS if rows[n][key]] for n in range(1, 6)]
    lines[4][0] = "Mít đã tới bên bông hoa."  # a sentence the template does not hold
    return lines


class Writer:
    """A model that plans no usable sheet (so the default one is used) and writes ``lines``."""

    def __init__(self, lines, *, rewrites=None, defaults=None, sheet=None, things=(), verdicts=()):
        self.lines = lines
        self.rewrites = rewrites or {}
        self.defaults = defaults
        self.sheet = sheet
        self.things = list(things)
        self.verdicts = iter(verdicts)
        self.asked = []
        self.prompts = []

    def __call__(self, system, prompt, schema, _length):
        asked = schema["properties"]
        self.prompts.append(prompt)
        if "sheet" in asked:
            self.asked.append("sheet")
            return json.dumps({"sheet": self.sheet})
        if "scenes" in asked:
            again = "write" in self.asked
            self.asked.append("write")
            lines = self.defaults if again and self.defaults else self.lines
            return json.dumps({"scenes": [
                {"beat": beat, "narration": narration} for beat, narration in zip(
                    ("wish", "obstacle", "try", "success", "ending"), lines, strict=True)
            ]})
        if "rewrites" in asked:
            numbers = asked["rewrites"]["items"]["properties"]["scene"]["enum"]
            self.asked.append(f"rewrite {numbers}")
            return json.dumps({"rewrites": [
                {"scene": n, "narration": self.rewrites.get(n, self.lines[n - 1])} for n in numbers
            ]})
        if "lines" in asked:
            self.asked.append("safety")
            verdict = next(self.verdicts, "PASS")
            return json.dumps({"lines": ["C2" if verdict == "UNSAFE" else verdict] * asked["lines"]["minItems"]})
        self.asked.append("list")
        found = self.things.pop(0) if self.things else []
        return json.dumps(found if isinstance(found, dict) else {"things": found})


def _report(caplog):
    return next(json.loads(r.getMessage().split(" ", 1)[1]) for r in caplog.records
                if r.getMessage().startswith("story_run_report "))


def _passes_the_backend(story, block):
    from sketch2life.application.services.story_output import normalize_story_output
    from sketch2life.application.video_pipeline.story_timeline import check_line_text
    from sketch2life.domain.learning_script import check_learning_script

    normalized, _ = normalize_story_output(story, confirmed_subject="chó")
    stored = check_learning_script(normalized, block, request=_data()["learning"], subject="chó")
    for scene in normalized["scenes"]:
        check_line_text(scene["narration"])
    return stored


def _run(model, caplog):
    with caplog.at_level("WARNING", logger="video_director"):
        return generate_reviewed_story(_data(), (), model)


def test_a_clean_story_needs_one_call_of_each_kind(caplog):
    model = Writer(_lines())
    story, block = _run(model, caplog)

    assert model.asked == ["sheet", "write", "safety", "list", "safety"]  # the shown story last
    assert block["script_source"] == "MODEL"
    assert _report(caplog)["script_source"] == "MODEL"
    _passes_the_backend(story, block)


def test_one_bad_scene_is_written_again_alone(caplog):
    lines = _lines()
    good = list(lines[2])
    lines[2] = [UNLISTED, *good[1:]]
    model = Writer(lines, rewrites={3: good})
    story, block = _run(model, caplog)

    assert model.asked == ["sheet", "write", "safety", "list", "rewrite [3]", "safety", "list", "safety"]
    rewrite = model.prompts[4]
    assert '"UNLISTED_MOTION_VERB": 1' in rewrite.split("REWRITE_SCENES: ")[1].split("\n")[0]
    locked = json.loads(rewrite.split("LOCKED_SCENES: ")[1].split("\n")[0])
    assert [entry["scene"] for entry in locked] == [1, 2, 4, 5]
    assert story["scenes"][2]["narration"] == " ".join(good)
    assert block["script_source"] == "MODEL"
    assert _report(caplog)["fallback_used"] == 0


def _list_requests(model):
    return [json.loads(prompt.rsplit("\nSTORY: ", 1)[1])
            for kind, prompt in zip(model.asked, model.prompts, strict=True) if kind == "list"]


def test_a_rewrite_lists_only_the_changed_sentence(caplog):
    lines = _lines()
    good = list(lines[2])
    lines[2][0] = UNLISTED
    model = Writer(lines, rewrites={3: good})

    story, block = _run(model, caplog)

    assert _list_requests(model)[-1] == [{"scene": 3, "sentences": [good[0]]}]
    assert block["script_source"] == "MODEL"
    _passes_the_backend(story, block)


def test_terminal_default_sheet_lists_only_rows_that_can_be_used(caplog):
    lines = _lines()
    lines[2][0] = UNLISTED
    model = Writer(lines, sheet=default_sheet(_plan()).rows, defaults=lines)

    story, block = _run(model, caplog)

    assert [entry["scene"] for entry in _list_requests(model)[-1]] == [1, 2, 4, 5]
    assert block["scene_sources"][2] == "TEMPLATE"
    assert model.asked[-1] == "safety"
    _passes_the_backend(story, block)


def test_a_static_solid_obstacle_is_repaired_before_writing():
    data = _data(confirmed_subject="ngôi nhà", visible_features=[],
                 adult_confirmed_idea="Ngôi nhà tên là Mít.")
    plan = _make_plot_plan(data, (), name_syllables=3)
    rows = approved_scene_rows(plan)
    lines = [[rows[n][key] for key in STORY_KEYS if rows[n][key]] for n in plan.numbers]
    sheet = default_sheet(plan).rows
    sheet[1] = {**sheet[1], "props": [*sheet[1]["props"], "dry_branch"]}
    model = Writer(lines, sheet=sheet, defaults=lines)

    _, block = generate_reviewed_story(data, (), model)

    assert model.asked.count("write") == 1
    assert len([kind for kind in model.asked if kind.startswith("rewrite")]) == 0
    assert block["script_source"] == "MODEL"
    assert model.asked[-1] == "safety"


def test_a_scene_that_keeps_failing_takes_its_template_row_alone(caplog):
    lines = _lines()
    lines[2] = [UNLISTED, *lines[2][1:]]
    model = Writer(lines)
    story, block = _run(model, caplog)

    # The rewrite gives the same sentences: their things are known, so nothing is listed again.
    assert model.asked == [
        "sheet", "write", "safety", "list", "rewrite [3]", "safety",
        "rewrite [3]", "safety", "safety",  # the assembled text is classified again
    ]
    assert block["script_source"] == "MIXED"
    assert block["scene_sources"] == ["MODEL", "MODEL", "TEMPLATE", "MODEL", "MODEL"]
    assert "Mít bước qua vũng nước." in story["scenes"][2]["narration"]
    assert story["scenes"][4]["narration"].startswith("Mít đã tới bên bông hoa.")
    assert "lội" not in json.dumps(story["scenes"], ensure_ascii=False)
    report = _report(caplog)
    assert report["fallback_used"] == 0 and report["scene_sources"] == block["scene_sources"]
    stored = _passes_the_backend(story, block)
    assert stored["script_source"] == "MIXED" and "character_name" not in stored


def test_a_model_sheet_that_keeps_failing_is_written_once_on_the_default_sheet(caplog):
    lines = _lines()
    bad = [*lines[:2], [UNLISTED, *lines[2][1:]], *lines[3:]]
    sheet = [
        {"beat": beat, "place": place, "props": props, "action": action, "part": None}
        for beat, place, props, action in (
            ("wish", "garden", [], "enter"), ("obstacle", "garden", ["puddle"], "stay"),
            ("try", "garden", ["puddle"], "cross"), ("success", "meadow", ["flower"], "go_to"),
            ("ending", "meadow", ["flower"], "stay"),
        )
    ]
    model = Writer(bad, sheet=sheet, defaults=lines)
    story, block = _run(model, caplog)

    assert model.asked.count("write") == 2
    assert [call for call in model.asked if call.startswith("rewrite")] == ["rewrite [3]"] * 2
    assert block["script_source"] == "MODEL"
    assert _report(caplog)["sheet"] == "DEFAULT"
    _passes_the_backend(story, block)


def test_an_unresolved_obstacle_fails_the_scene_that_shows_it_and_the_scene_that_passes_it(caplog):
    lines = _lines()
    good = list(lines[2])
    lines[2] = [good[0], "Mít lội qua vũng nước.", good[2]]
    model = Writer(lines, rewrites={3: good})
    _, block = _run(model, caplog)

    assert "rewrite [2, 3]" in model.asked
    assert block["script_source"] == "MODEL"


@pytest.mark.parametrize("verdict", ["UNSAFE", "UNKNOWN"])
def test_a_mixed_story_that_the_classifier_refuses_becomes_the_whole_template(verdict, caplog):
    lines = _lines()
    lines[2] = [UNLISTED, *lines[2][1:]]
    model = Writer(lines, verdicts=["PASS", "PASS", "PASS", verdict, "PASS"])
    story, block = _run(model, caplog)

    assert block["script_source"] == "TEMPLATE"
    assert _report(caplog)["fallback_used"] == 1
    assert "Mít đã đến bên bông hoa." in story["scenes"][4]["narration"]


def test_a_mixed_story_that_fails_a_whole_story_check_becomes_the_whole_template(caplog):
    lines = _lines()
    lines[2] = [UNLISTED, *lines[2][1:]]
    lines[0] = [lines[0][0], "Gió thổi quanh cô chó."]  # another call word than the template says
    model = Writer(lines)
    _, block = _run(model, caplog)

    assert block["script_source"] == "TEMPLATE"
    report = _report(caplog)
    assert report["fallback_used"] == 1 and report["faults"]["MIXED_CALL_WORD"] == 1


@pytest.mark.parametrize(("change", "code"), [
    ({"story_1": "Mít đi theo lối nhỏ.", "story_2": "Gió thổi nhẹ.", "story_3": ""},
     "OBSTACLE_NOT_RESOLVED"),
    ({"story_1": "Cô chó Mít bước qua vũng nước."}, "CALL_WORD"),
    ({"story_1": "Mít bước qua vũng nước.", "story_2": "Lối đi của Mít ngập nước."}, "REPEAT"),
])
def test_model_and_template_scenes_are_checked_as_one_story(change, code):
    plan = _plan()
    rows = approved_scene_rows(plan)
    assert mixed_findings(plan, rows) == []
    rows[3] = {**rows[3], **change}

    assert code in mixed_findings(plan, rows)


def test_the_subject_rule_holds_over_the_assembled_story():
    plan = _plan()
    rows = approved_scene_rows(plan)
    for n, row in rows.items():
        rows[n] = {**row, **{key: row[key].replace("chú chó", "bạn").replace("Chú chó", "Bạn") for key in STORY_KEYS}}

    assert "SUBJECT_NOT_REPEATED" in mixed_findings(plan, rows)


@pytest.mark.parametrize(("kind", "code"), [("OTHER", "UNLISTED_THING"), ("ball", "OBJECT_NOT_IN_SCENE")])
def test_a_listed_thing_that_is_not_on_screen_fails_its_scene_only(kind, code, caplog):
    lines = _lines()
    model = Writer(lines, things=[[{"scene": 2, "sentence": 2, "as": kind}]], rewrites={2: lines[1][::2]})
    _, block = _run(model, caplog)

    assert "rewrite [2]" in model.asked
    assert _report(caplog)["faults"] == {code: 1}
    assert block["script_source"] == "MODEL"
    assert model.asked.count("list") == 1


def test_removing_a_different_sentence_does_not_clear_a_cached_finding(caplog):
    lines = _lines()
    model = Writer(lines, things=[[{"scene": 2, "sentence": 2, "as": "OTHER"}]], rewrites={2: lines[1][1:]})

    _, block = _run(model, caplog)

    assert model.asked.count("list") == 1
    assert block["scene_sources"][1] == "TEMPLATE"


def test_the_same_sentences_keep_the_things_listed_for_them(caplog):
    """A rewrite that changes nothing is not read as a new, clean scene."""

    model = Writer(_lines(), things=[[{"scene": 2, "sentence": 2, "as": "OTHER"}]])
    _, block = _run(model, caplog)

    assert model.asked.count("list") == 1
    assert _report(caplog)["faults"] == {"UNLISTED_THING": 3}
    assert block["scene_sources"] == ["MODEL", "TEMPLATE", "MODEL", "MODEL", "MODEL"]


def test_a_list_that_repeats_itself_counts_each_thing_once():
    from story_writer.draft_adapter import list_things

    draft = [{"narration": ["Mít đi bộ.", "Nắng ấm."]}] * 5
    answer = json.dumps({"things": [{"scene": 1, "sentence": 2, "as": "OTHER"}] * 30})
    seen = {}

    def model(_system, prompt, schema, length):
        seen.update(schema=schema, length=length, prompt=prompt)
        return answer

    assert list_things(draft, "", model, [1, 3]) == [(1, 2, "OTHER")]
    things = seen["schema"]["properties"]["things"]
    assert things["items"]["properties"]["scene"]["enum"] == [1, 3] and things["maxItems"] == 24
    assert '"scene": 2' not in seen["prompt"]


def test_a_rewrite_is_told_what_to_change_in_words(caplog):
    lines = _lines()
    good = list(lines[2])
    lines[2] = [UNLISTED, *good[1:]]
    model = Writer(lines, rewrites={3: good})
    _run(model, caplog)

    failed = json.loads(model.prompts[4].split("REWRITE_SCENES: ")[1].split("\n")[0])
    assert failed[0]["fix"] == ['Replace "lội" by a verb of FAMILY_VERBS.']


def test_a_template_scene_about_another_goal_is_not_mixed_with_the_asked_goal(caplog):
    """The adult asks for a ball; the template tells of a flower. When a goal scene keeps failing,
    the whole template is told and no scene about the ball stands beside a scene about the flower."""

    data = _data(confirmed_subject="mèo", adult_confirmed_idea="Mèo tên là Mít đi tìm quả bóng.",
                 visible_features=["đuôi dài"])
    plan = _make_plot_plan(data, (), name_syllables=3)
    rows = approved_scene_rows(plan)
    lines = [[rows[n][key] for key in STORY_KEYS if rows[n][key]] for n in range(1, 6)]
    lines[0] = ["Chú mèo Mít đi tìm quả bóng.", "Nắng sớm trải khắp khu vườn nhỏ."]
    lines[3] = ["Mít đi tới bãi cỏ xanh mát.", "Quả bóng đỏ nằm trên bãi cỏ rộng."]
    lines[4] = ["Mít đã đến bên quả bóng.", "Mít lội quanh quả bóng."]  # keeps failing
    model = Writer(lines)
    with caplog.at_level("WARNING", logger="video_director"):
        story, block = generate_reviewed_story(data, (), model)

    assert block["script_source"] == "TEMPLATE"
    assert "quả bóng" not in json.dumps(story["scenes"], ensure_ascii=False)


def test_a_failing_scene_beside_the_asked_goal_takes_its_template_row_alone(caplog):
    data = _data(confirmed_subject="mèo", adult_confirmed_idea="Mèo tên là Mít đi tìm quả bóng.",
                 visible_features=["đuôi dài"])
    plan = _make_plot_plan(data, (), name_syllables=3)
    rows = approved_scene_rows(plan)
    lines = [[rows[n][key] for key in STORY_KEYS if rows[n][key]] for n in range(1, 6)]
    lines[0] = ["Chú mèo Mít đi tìm quả bóng.", "Nắng sớm trải khắp khu vườn nhỏ."]
    lines[2] = [UNLISTED, *lines[2][1:]]
    lines[3] = ["Mít đi tới bãi cỏ xanh mát.", "Quả bóng đỏ nằm trên bãi cỏ rộng."]
    lines[4] = ["Mít đã đến bên quả bóng.", "Mít vẫy đuôi mừng rỡ."]
    model = Writer(lines)
    with caplog.at_level("WARNING", logger="video_director"):
        story, block = generate_reviewed_story(data, (), model)

    assert block["scene_sources"] == ["MODEL", "MODEL", "TEMPLATE", "MODEL", "MODEL"]
    assert "quả bóng" in story["scenes"][4]["narration"]


def test_things_on_the_screen_are_no_fault():
    listed = [
        {"scene": 1, "sentence": 1, "as": "flower"},  # the wish names its goal
        {"scene": 2, "sentence": 1, "as": "puddle"},
        {"scene": 4, "sentence": 2, "as": "flower"},
        {"scene": 5, "sentence": 1, "as": "character"},
    ]
    model = Writer(_lines(), things=[listed])
    generate_reviewed_story(_data(), (), model)

    assert not any(call.startswith("rewrite") for call in model.asked)


def test_an_unreadable_list_is_asked_twice_and_then_ends_the_model_story(caplog):
    model = Writer(_lines(), things=[{"verdict": "pass"}] * 2)
    _, block = _run(model, caplog)

    assert model.asked == ["sheet", "write", "safety", "list", "list", "safety"]
    assert block["script_source"] == "TEMPLATE"


def test_an_unsafe_draft_is_refused_before_anything_else_reads_it(caplog):
    model = Writer(_lines(), verdicts=["UNSAFE", "PASS"])
    _, block = _run(model, caplog)

    assert model.asked == ["sheet", "write", "safety", "safety"]
    assert block["script_source"] == "TEMPLATE"


def test_a_vehicle_without_a_name_never_takes_single_template_scenes(caplog):
    data = _data(confirmed_subject="ô tô", adult_confirmed_idea=None)
    model = Writer([["Chiếc ô tô lội qua đường."] * 2] * 5)
    with caplog.at_level("WARNING", logger="video_director"):
        _, block = generate_reviewed_story(data, (), model)

    assert block["scene_sources"] == ["TEMPLATE"] * 5
    assert Counter(_report(caplog)["scene_sources"]) == {"TEMPLATE": 5}


def test_code_splits_and_closes_sentences_before_anything_is_counted():
    assert repair_sentences(["Mít đi bộ. Gió thổi", "  ", "Nắng ấm!"]) == [
        "Mít đi bộ.", "Gió thổi.", "Nắng ấm!",
    ]


def test_a_beat_built_by_code_is_not_marked_as_model_text():
    def silent(_system, _prompt, schema, _length):
        if "reviews" in schema["properties"]:
            return json.dumps({"reviews": []})
        return "{}"

    _, block = generate(_data(), (), silent)

    assert block["script_source"] == "TEMPLATE"
    assert block["scene_sources"] == ["TEMPLATE"] * 5


def test_a_scene_written_whole_into_every_string_is_read_once():
    """Seen on the real model: each string of a scene holds all three sentences."""

    scene = "Mít đi vào khu vườn. Chú đi tìm quả bóng. Mít đi thật nhẹ nhàng."

    assert repair_sentences([scene, scene]) == [
        "Mít đi vào khu vườn.", "Chú đi tìm quả bóng.", "Mít đi thật nhẹ nhàng.",
    ]
