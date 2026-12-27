"""Story writing rules exercised through the offline worker and preview."""

import ast
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

MODAL = Path(__file__).resolve().parents[1]
if str(MODAL) not in sys.path:
    sys.path.insert(0, str(MODAL))

import learning_story
from story_writer import pipeline
from story_writer.kinds import (
    FAMILY_ACTIONS,
    KIND_FAMILIES,
    RENDERER_FAMILIES,
    motion_family,
)
from test_video_director import Model, QualityModel, _plot_rows, fish_lesson, narrations

DOMAIN = MODAL.parents[2] / "backend/src/sketch2life/domain"

_DOG_LINES = (
    "Chó Héo ra bãi cỏ khi trời vừa sáng.",
    "Chó Héo dừng lại bên lối nhỏ khi cơn gió dịu.",
    "Chó Héo men theo mép cỏ để đi tiếp.",
    "Chó Héo tới nơi có một vệt nắng ấm.",
    "Cuối buổi, chó Héo thong thả nghỉ bên bãi cỏ.",
)


def _dog_request():
    request = fish_lesson("chó", ())
    request["adult_confirmed_idea"] = "Chó tên là Héo đi dạo trên bãi cỏ."
    return request


def _writer_prompts(model):
    return [prompt for _, prompt, schema in model.calls if "scenes" in schema["properties"]]


def _dog_rows():
    return _plot_rows(_DOG_LINES, ("enter", "stay", "cross", "go_to", "stay"), "meadow",
                      "A wide meadow with soft grass, a path and sunny hills.")


def _source_tree(filename):
    return ast.parse((DOMAIN / filename).read_text(encoding="utf-8"))


def _literal(tree, name):
    return ast.literal_eval(next(node.value for node in tree.body if isinstance(node, ast.AnnAssign)
                                 and node.target.id == name))


def test_motion_families_and_stage_actions_match_renderer_sources():
    stage = _source_tree("layer_stage.py")
    rig = _source_tree("layer_rig.py")
    profiles = _source_tree("layer_profiles.py")
    assert set(_literal(rig, "_FAMILY_CONCEPTS")) == set(_literal(profiles, "_FAMILIES"))
    assert {RENDERER_FAMILIES[family] for family in ("walker4", "vehicle", "swimmer", "flyer")} == set(
        _literal(profiles, "_FAMILIES")
    )
    assert set(KIND_FAMILIES.values()) == set(FAMILY_ACTIONS) == set(RENDERER_FAMILIES)
    assert {move for moves in FAMILY_ACTIONS.values() for move in moves} == set(_literal(stage, "ACTIONS"))

    moves = _source_tree("layer_moves.py")
    moving = {
        node.comparators[0].value for node in ast.walk(moves)
        if isinstance(node, ast.Compare) and isinstance(node.left, ast.Name) and node.left.id == "action"
        and isinstance(node.ops[0], ast.Eq)
    }
    assert moving == set(_literal(stage, "ACTIONS")) - {"stay", "bob", "wag", "wave"}
    movement = next(node for node in stage.body if isinstance(node, ast.FunctionDef) and node.name == "_movement")
    guarded = {}
    for statement in movement.body:
        if not isinstance(statement, ast.If) or not isinstance(statement.test, ast.BoolOp):
            continue
        names = {
            compare.left.id: ast.literal_eval(compare.comparators[0])
            for compare in statement.test.values
            if isinstance(compare, ast.Compare) and isinstance(compare.left, ast.Name)
            and compare.left.id in {"proposed", "family"}
        }
        if names.keys() == {"proposed", "family"}:
            actions = (names["proposed"],) if isinstance(names["proposed"], str) else names["proposed"]
            families = (names["family"],) if isinstance(names["family"], str) else names["family"]
            guarded.update((action, set(families)) for action in actions)
    assert guarded.keys() >= {"wave", "rise", "descend"}
    for action in ("wave", "rise", "descend"):
        assert {RENDERER_FAMILIES[family] for family, actions in FAMILY_ACTIONS.items() if action in actions} == guarded[action]

    assert {subject: motion_family(subject) for subject in ("chó", "bé gái", "chim", "cá", "ô tô", "cốc", "kiến")} == {
        "chó": "walker4", "bé gái": "walker2", "chim": "flyer", "cá": "swimmer", "ô tô": "vehicle",
        "cốc": "static", "kiến": "walker4",
    }


@pytest.mark.parametrize(("line", "expected"), [
    ("Chó Héo dừng lại bên lối nhỏ khi cơn gió nhẹ.", "REPEAT"),
    ("Chó Héo đến cạnh chiếc ô.", "OBJECT_NOT_IN_SCENE"),
    ("Đôi cánh của Héo màu hồng.", "UNKNOWN_PART"),
    ("Chó Héo bơi chậm qua bãi cỏ.", "OUT_OF_FAMILY_ACTION"),
])
def test_rule_repair_targets_only_the_faulty_sentence(line, expected, caplog):
    rows = _dog_rows()
    rows[2]["story_2"] = line
    model = Model(writes=[rows, {2: {"story_2": line}}])

    story, _ = learning_story.generate_learning_story(_dog_request(), model)

    assert narrations(story) == list(_DOG_LINES)
    _, retry = _writer_prompts(model)
    fixes = json.loads(retry.rsplit("\n", 1)[-1])["fixes"]
    assert set(fixes) == {"2"}
    assert [(fix["field"], fix["rule"]) for fix in fixes["2"]] == [("story_2", expected)]
    assert "story_fallback_used" not in caplog.text


def test_repair_cannot_crowd_out_a_valid_later_sentence():
    rows = _dog_rows()
    rows[2]["story_1"] = "Quanh đó, Héo nhìn sang chiếc ô."
    rows[2]["story_2"] = _DOG_LINES[1]
    long_candidate = "Chó Héo đi từ bãi cỏ tới sát bên lối nhỏ khi ánh nắng dịu vừa hiện ra."
    model = Model(writes=[rows, {2: {"story_1": long_candidate}}])

    story, _ = learning_story.generate_learning_story(_dog_request(), model)

    assert narrations(story) == list(_DOG_LINES)


def test_mentioned_object_is_allowed_when_that_scene_shows_it():
    rows = _dog_rows()
    rows[2]["story_2"] = "Chó Héo đứng sát bên chiếc ô."
    rows[2]["props"] = [{"name_en": "blue umbrella", "side": "left", "size": "medium"}]
    rows[3]["story_2"] = "Chó Héo lại đi về phía chiếc ô."
    model = Model(writes=[rows, {3: {"story_2": ""}}])

    story, _ = learning_story.generate_learning_story(_dog_request(), model)

    assert "chiếc ô" in narrations(story)[1]
    assert "chiếc ô" not in narrations(story)[2]


def test_fallback_is_checked_and_logged_once_without_story_text(monkeypatch, caplog):
    original = pipeline._plot_fallback

    def bad_fallback(plan):
        rows = original(plan)
        rows[1]["story_1"] = "Chó Héo bơi chậm tới cạnh chiếc ô."
        return rows

    monkeypatch.setattr(pipeline, "_plot_fallback", bad_fallback)
    story, _ = learning_story.generate_learning_story(_dog_request(), lambda *_: "{broken")

    assert len(narrations(story)) == 5
    assert "Héo" in story["title"]
    assert all("bơi" not in line and "chiếc ô" not in line for line in narrations(story))
    events = [record.getMessage() for record in caplog.records if record.getMessage().startswith("story_fallback_used")]
    assert events == ["story_fallback_used scenes=1,2,3,4,5 codes=MISSING"]


def test_editorial_review_has_no_safety_question_or_extra_classifier_call():
    model = QualityModel(_dog_rows())

    story, _ = learning_story.generate_learning_story(_dog_request(), model)

    assert narrations(story) == list(_DOG_LINES)
    assert [next(iter(schema["properties"])) for _, _, schema in model.calls] == ["scenes", "reviews", "quality"]
    validation, = model.prompts("reviews")
    quality, = model.prompts("quality")
    assert "unsafe" in validation
    assert all(word not in quality for word in ("unsafe", "bạo lực", "nguy hiểm", "riêng tư"))


def test_plot_keeps_two_or_three_sentences_within_the_request_word_limit():
    rows = _dog_rows()
    rows[1]["story_2"] = "Nắng tỏa trên cỏ."
    rows[2]["story_2"] = "Cỏ thôi lay."
    rows[2]["story_3"] = "Lối đi lại sáng."
    request = _dog_request()
    model = Model(writes=[rows])

    story, _ = learning_story.generate_learning_story(request, model)

    told = narrations(story)
    assert told[0].count(".") == 2
    assert told[1].count(".") == 3
    assert max(len(line.split()) for line in told) <= request["learning"]["max_words"]
    first, = _writer_prompts(model)
    assert "write 2–3 sentences per scene" in first
    prompt_plan = json.loads(first.rsplit("\n", 1)[-1])["plan"]
    assert len(prompt_plan) == 5
    assert [row["scene"] for row in prompt_plan if "thử" in row["beat"] or "kết quả" in row["beat"]] == [3, 4]


def test_mismatched_lesson_keeps_teacher_direction_about_the_drawing():
    request = fish_lesson("chó", ())
    request["lesson_direction"] = "Cá bơi quanh rong. Chó tìm quả bóng đỏ trong vườn."
    model = Model(writes=[{}, {}])

    story, learning = learning_story.generate_learning_story(request, model)

    assert learning["fact_source"] == "OBSERVATION"
    prompt, *_ = _writer_prompts(model)
    context = json.loads(prompt.rsplit("\n", 1)[-1])
    assert context["lesson_direction"] == "Chó tìm quả bóng đỏ trong vườn."
    assert "Cá bơi quanh rong" not in prompt
    assert any("quả bóng đỏ" in line for line in narrations(story))


def test_preview_can_check_a_pasted_story_without_a_worker():
    rows = _dog_rows()
    rows[2].update(
        story_2="Chó Héo dừng lại bên lối nhỏ khi cơn gió nhẹ.",
        story_3="Chó Héo bơi qua bãi cỏ với đôi cánh gần chiếc ô.",
    )
    raw = json.dumps({"scenes": {f"scene_{i}": row for i, row in rows.items()}}, ensure_ascii=False)
    result = subprocess.run(
        [sys.executable, "-B", "story_writer/preview.py", "chó", "Chó tên là Héo.", "--story-stdin"],
        cwd=MODAL, input=raw, capture_output=True, text=True, encoding="utf-8",
        env={**os.environ, "PYTHONIOENCODING": "utf-8"}, check=True,
    )

    assert "Writer\n" in result.stdout and "Quality reviewer\n" in result.stdout
    report, rewrite = result.stdout.split("Rule findings\n")[1].split("\n\nSentence rewrite\n")
    findings = json.loads(report)
    assert not findings["fallback_used"]
    assert {entry["rule"] for entry in findings["scenes"]["2"]} == {
        "REPEAT", "OBJECT_NOT_IN_SCENE", "UNKNOWN_PART", "OUT_OF_FAMILY_ACTION",
    }
    assert "fixes" in rewrite


def test_credits_name_the_references_and_their_licenses():
    credits = (MODAL / "story_writer/CREDITS.md").read_text(encoding="utf-8")
    for name, license_name in (("MM_StoryAgent", "Apache-2.0"), ("Re3", "MIT"), ("DOC", "MIT")):
        assert f"**{name}** ({license_name})" in credits
    assert "read after the five-beat plan was written" in credits
    assert "No source code was copied." in credits



def test_short_scene_keeps_its_usable_sentence_when_a_fallback_line_is_needed(caplog):
    rows = _dog_rows()
    rows[2]["story_1"] = "Héo dừng."
    rows[2]["story_2"] = "Chó Héo đứng về phía chiếc ô."
    model = Model(writes=[rows, {2: {"story_2": ""}}])

    story, _ = learning_story.generate_learning_story(_dog_request(), model)

    assert narrations(story)[1].startswith("Héo dừng. ")
    assert "chiếc ô" not in narrations(story)[1]
    assert "story_fallback_used scenes=2 codes=MISSING,OBJECT_NOT_IN_SCENE" in caplog.text


@pytest.mark.parametrize("teacher", [False, True])
def test_writer_context_preserves_idea_and_separate_hint(teacher):
    from story_writer.draft_adapter import writer_context
    from story_writer.plan import _Plan

    request = _dog_request()
    request.update(rewrite_instruction="server instruction", adult_rewrite_hint="gentle hint")
    context = writer_context(_Plan(request, []), teacher=teacher)
    assert 'ADULT_IDEA: "' + request["adult_confirmed_idea"] + '"' in context
    assert 'ADULT_REWRITE_HINT: "gentle hint"' in context
    assert 'REWRITE_INSTRUCTION: "server instruction"' in context


def test_fact_based_writer_receives_separate_rewrite_hint():
    from story_writer.plan import _Plan
    from story_writer.write import _write

    request = _dog_request()
    request.update(rewrite_instruction="server instruction", adult_rewrite_hint="gentle hint")
    prompts = []
    def capture(_system, prompt, _schema, _limit):
        prompts.append(prompt)
        raise ValueError("stop after capturing prompt")
    with pytest.raises(ValueError, match="stop after capturing prompt"):
        _write(_Plan(request, []), [1], capture, {}, titled=False)
    assert '"adult_rewrite_hint":"gentle hint"' in prompts[0]


def test_travel_verbs_conflict_only_with_actions_the_engine_cannot_turn_into_travel():
    from story_writer.kinds import (
        IN_PLACE_ACTIONS,
        TRAVEL_ACTIONS,
        TRAVEL_VERBS,
        unsupported_motion,
    )

    for verb in TRAVEL_VERBS:
        for action in TRAVEL_ACTIONS:
            assert unsupported_motion(f"Na {verb} tren co.", action, "walker4") is None
        # The engine turns a heard travel verb under stay, wag or bob into a way across the picture.
        for action in ("stay", "wag", "bob"):
            assert action in IN_PLACE_ACTIONS
            assert unsupported_motion(f"Na {verb} tren co.", action, "walker4") is None
        # A wave is not replaced, and a plant or object never travels.
        assert unsupported_motion(f"Na {verb} tren co.", "wave", "walker2") == verb
        assert unsupported_motion(f"Na {verb} tren co.", "stay", "static") == verb
    assert unsupported_motion("Na dừng lại.", "wave", "walker2") is None


@pytest.mark.parametrize("line", [
    "Na muốn đi ra đường.", "Na đã đi dạo xong.", "Na dừng lại, không đi tiếp.",
])
def test_travel_word_with_a_not_travelling_word_is_no_travel(line):
    from story_writer.kinds import unsupported_motion

    assert unsupported_motion(line, "wave", "walker2") is None


def test_goal_phrase_needs_a_travel_action_in_the_scene_direction():
    from story_writer.kinds import goal_travel

    assert goal_travel("Na đi ra đường bên vườn.") == "đi ra đường"
    assert goal_travel("Na đi tới bãi cỏ xanh.") == "đi tới bãi cỏ"
    assert goal_travel("Na muốn đi ra đường.") is None
    assert goal_travel("Na dừng bên vũng nước.") is None

    from story_writer.draft_adapter import adapt_draft
    from story_writer.plan import _make_plot_plan

    plan = _make_plot_plan(_DOG_DATA, (), name_syllables=1)
    draft = _goal_draft()
    _, faults = adapt_draft(plan, draft)
    assert faults["GOAL_WITHOUT_TRAVEL_ACTION"] == 1
    draft[0]["action"] = "cross"
    _, faults = adapt_draft(plan, draft)
    assert faults["GOAL_WITHOUT_TRAVEL_ACTION"] == 0


def test_a_motion_word_outside_the_engine_list_is_a_precise_fault():
    from story_writer.kinds import unlisted_motion

    assert unlisted_motion("Na đi lùi.", ("Na",)) == "đi"
    assert unlisted_motion("Na lội qua vũng nước.", ("Na",)) == "lội"
    assert unlisted_motion("Na đi bộ thật cẩn thận.", ("Na",)) is None
    assert unlisted_motion("Chó bay đi rồi.", ("Na",)) is None
    assert unlisted_motion("Na đi tới bãi cỏ.", ("Na",)) is None
    assert unlisted_motion("Na dừng lại bên lối nhỏ.", ("Na",)) is None
    assert unlisted_motion("Na muốn đi chơi.", ("Na",)) is None


def test_writer_context_names_the_part_words_the_checks_accept():
    from story_writer.draft_adapter import writer_context
    from story_writer.plan import _make_plot_plan

    data = {**_DOG_DATA, "visible_features": ["tai cụp", "đuôi cong"]}
    context = writer_context(_make_plot_plan(data, (), name_syllables=1), teacher=False)
    assert 'ALLOWED_PART_WORDS: ["tai", "đuôi"]' in context


def test_a_bare_species_subject_after_the_first_mention_is_a_precise_fault():
    from story_writer.draft_adapter import adapt_draft
    from story_writer.plan import _make_plot_plan

    plan = _make_plot_plan(_DOG_DATA, (), name_syllables=1)
    draft = _goal_draft()
    draft[1]["narration"] = ["Chó dừng bên vũng nước.", "Hoa vàng nở bên đường."]
    _, faults = adapt_draft(plan, draft)
    assert faults["BARE_SUBJECT_AFTER_INTRO"] == 1
    draft[1]["narration"] = ["Na dừng bên vũng nước.", "Hoa vàng nở bên đường."]
    _, faults = adapt_draft(plan, draft)
    assert faults["BARE_SUBJECT_AFTER_INTRO"] == 0


def test_name_normalisation_never_turns_the_name_into_a_bare_subject():
    from story_writer.checks import normalize_character_mentions
    from story_writer.plan import _make_plot_plan

    plan = _make_plot_plan(_DOG_DATA, (), name_syllables=1)
    draft = _goal_draft()
    draft[1]["narration"] = ["Na dừng bên vũng nước.", "Hoa vàng nở bên đường."]
    draft[2]["narration"] = ["Na đi ra đường bên vườn.", "Hoa vàng nở gần Na."]
    normalize_character_mentions(plan, draft, "chú")
    later = [line for scene in draft[1:] for line in scene["narration"]]
    assert all(not line.lower().startswith("chó") for line in later)


def test_goal_prop_shown_before_the_scene_that_reaches_it_is_a_precise_fault():
    from story_writer.draft_adapter import adapt_draft
    from story_writer.plan import _make_plot_plan

    plan = _make_plot_plan(_DOG_DATA, (), name_syllables=1)
    quiet = "A sunny garden with a puddle, a dry path and green grass."
    draft = _goal_draft()
    for scene in draft:
        scene["place"] = quiet
        scene["narration"] = ["Na dừng lại bên lối nhỏ.", "Hoa vàng nở bên lối."]
    draft[3]["action"], draft[3]["props"] = "go_to", ["yellow flower"]
    _, faults = adapt_draft(plan, draft)
    assert faults["GOAL_PROP_BEFORE_REACHED"] == 0
    draft[0]["place"] = "A sunny garden with a yellow flower, a puddle and a dry path."
    draft[1]["props"] = ["flower"]
    _, faults = adapt_draft(plan, draft)
    assert faults["GOAL_PROP_BEFORE_REACHED"] == 2


def test_approved_fallback_never_paints_the_goal_prop_and_names_it_only_in_the_wish_beat():
    from story_writer.pipeline import safety_fallback

    request = {"confirmed_subject": "chó", "visible_features": [], "adult_confirmed_idea": "Nhân vật tên là Na.",
               "child_age_months": 60}
    story, block = safety_fallback(request)
    reached = next(i for i, scene in enumerate(block["scenes"]) if scene["stage"]["move"] == "go_to")
    for number, (scene, row) in enumerate(list(zip(story["scenes"], block["scenes"], strict=True))[:reached]):
        direction = str(row.get("direction") or row)
        assert "flower" not in direction.lower()
        if number:  # the wish beat may name the goal without painting it
            assert "hoa" not in scene["narration"].lower()


_DOG_DATA = {
    "role": "PARENT", "confirmed_subject": "chó", "visible_features": [],
    "adult_confirmed_idea": "Chó tên là Na muốn tìm hoa.", "child_age_months": 60,
    "learning": {"plot": True, "scene_count": 5, "scene_seconds": 6, "max_words": 30,
                 "fact_source": "OBSERVATION", "fact_count": 0, "facts": []},
}


def _goal_draft():
    scene = {"beat": "wish", "narration": ["Chú chó Na muốn tìm hoa.", "Na đi ra đường bên vườn."],
             "place": "A sunny garden with a path, green grass and a small road.",
             "props": [], "action": "stay", "part": None}
    quiet = {**scene, "narration": ["Na dừng lại bên lối nhỏ.", "Hoa vàng nở bên đường."]}
    return [dict(scene), *(dict(quiet) for _ in range(4))]


def test_worker_verb_lists_match_renderer_source():
    from story_writer.kinds import ENGINE_VERBS

    path = DOMAIN.parent / "infrastructure/story_video/layers/scene/verbs.py"
    tree = ast.parse(path.read_text(encoding="utf-8"))
    travel = _literal(tree, "TRAVEL_VERBS")
    in_place = _literal(tree, "IN_PLACE_VERBS")
    paces = _literal(tree, "PACES")
    assert ENGINE_VERBS == {
        "travel": tuple(verb for verb, pace in travel.items() if pace in paces),
        "in_place": tuple(verb for verbs in in_place.values() for verb in verbs),
        "not_shown": _literal(tree, "NOT_SHOWN"),
    }
    from story_writer.kinds import NOT_TRAVELLING, STANDING_ACTIONS

    assert NOT_TRAVELLING == tuple(_literal(tree, "_NOT_TRAVELLING"))
    assert STANDING_ACTIONS == tuple(_literal(tree, "_STANDING_ACTIONS"))
    from story_writer.kinds import ENGINE_TRAVEL_VERBS

    assert ENGINE_TRAVEL_VERBS == travel


@pytest.mark.parametrize("fixture", ["round6-real-understanding.json", "round7c-alternate-understanding.json"])
def test_fallback_places_follow_narration_for_real_drawings(fixture):
    from story_writer.pipeline import safety_fallback

    data = json.loads((MODAL / "tests/fixtures" / fixture).read_text(encoding="utf-8"))
    subject = data["main_subject"]
    request = {"confirmed_subject": subject["label"], "visible_features": subject["visible_features"],
               "adult_confirmed_idea": "Nhân vật tên là Mít.", "child_age_months": 60}
    story, block = safety_fallback(request)
    scenes = story["scenes"]
    assert [scene["stage"]["place"] for scene in block["scenes"]] == ["garden", "garden", "garden", "meadow", "meadow"]
    assert "bước qua vũng nước" in scenes[2]["narration"].lower()
    assert "đi tới bãi cỏ" in scenes[3]["narration"].lower()


@pytest.mark.parametrize("subject", [
    "chó", "mèo", "con kiến", "bé gái", "chim", "vịt", "con ong", "cá", "ô tô", "xe buýt", "tàu hỏa",
    "thuyền", "máy bay", "bông hoa", "cây", "ngôi nhà", "robot",
])
def test_the_verbs_given_to_the_writer_pass_the_checks_of_their_family(subject):
    """Every verb of FAMILY_VERBS is an engine verb, and a sentence with it is no motion fault."""

    from story_writer.checks import visual_findings
    from story_writer.kinds import ENGINE_TRAVEL_VERBS, ENGINE_VERBS, PACES, family_verbs
    from story_writer.plan import _make_plot_plan

    verbs = family_verbs(subject, tail=True)
    assert all(ENGINE_TRAVEL_VERBS[verb] in PACES for verb in verbs["travel"])
    assert set(verbs["in_place"]) <= set(ENGINE_VERBS["in_place"])
    assert set(verbs["never"]) <= set(ENGINE_VERBS["not_shown"]) and all(
        not verb.isascii() or verb in ("leo",) for verb in verbs["never"]
    )
    data = {
        "role": "PARENT", "confirmed_subject": subject, "visible_features": ["đuôi dài"],
        "adult_confirmed_idea": "Tên là Na.", "child_age_months": 60,
        "learning": {"plot": True, "scene_count": 5, "scene_seconds": 7, "max_words": 23,
                     "fact_source": "AI_DRAFT", "fact_count": 0, "facts": []},
    }
    plan = _make_plot_plan(data, (), name_syllables=3)
    scene = {"props": [], "background_en": "", "stage": {"move": "cross"}}
    for verb in (*verbs["travel"], *verbs["in_place"]):
        for line in (f"Na {verb} thật chậm.", f"Na {verb} qua lối nhỏ."):
            found = visual_findings(plan, 2, line, scene, [])
            assert not {code for code, _ in found} & {"OUT_OF_FAMILY_ACTION", "UNLISTED_MOTION_VERB"}, line


def test_a_thing_is_given_no_feeling_words_and_parts_come_as_terms():
    from story_writer.checks import _FEELINGS, _OBJECT_INTENT
    from story_writer.draft_adapter import writer_context
    from story_writer.kinds import NO_FEELING_WORDS
    from story_writer.plan import _make_plot_plan

    assert all(_FEELINGS.search(word) or _OBJECT_INTENT.search(word) for word in NO_FEELING_WORDS)

    def context(subject, source, features):
        facts = [{"id": "f1", "kind": "PART", "part": "bánh xe", "text": "Bánh xe tròn màu đen.",
                  "key_terms": ["bánh xe"]}]
        data = {
            "role": "PARENT", "confirmed_subject": subject, "visible_features": features,
            "adult_confirmed_idea": "Tên là Bin.", "child_age_months": 60,
            "learning": {"plot": True, "scene_count": 5, "scene_seconds": 7, "max_words": 23,
                         "fact_source": source, "fact_count": 3, "facts": []},
        }
        return writer_context(_make_plot_plan(data, facts, name_syllables=3), teacher=False)

    car = context("ô tô", "AI_DRAFT", ["bánh xe tròn màu đen"])
    assert "NO_FEELING_WORDS" in car and '"lăn bánh"' in car and "đi dạo" not in car
    assert 'PART_TERMS: [{"scene": 2, "terms": ["bánh xe"]}]' in car
    assert "Bánh xe tròn màu đen." not in car and "LESSON_FACTS" not in car and "ENGINE_VERBS" not in car
    assert "NO_FEELING_WORDS" not in context("chó", "AI_DRAFT", ["đuôi dài"])
    lesson = context("ô tô", "CHECKED", ["bánh xe tròn màu đen"])
    assert "LESSON_FACTS" in lesson and "Bánh xe tròn màu đen." in lesson


def test_the_fix_notes_name_the_words_of_the_sheet():
    from collections import Counter

    from story_writer.draft_adapter import fix_notes
    from story_writer.plan import _make_plot_plan

    data = {
        "role": "PARENT", "confirmed_subject": "chim", "visible_features": [],
        "adult_confirmed_idea": "Tên là Na.", "child_age_months": 60,
        "learning": {"plot": True, "scene_count": 5, "scene_seconds": 7, "max_words": 23,
                     "fact_source": "AI_DRAFT", "fact_count": 0, "facts": []},
    }
    plan = _make_plot_plan(data, (), name_syllables=3)
    rows = [{"place": "garden", "props": [], "action": "enter"},
            {"place": "sky_clouds", "props": ["cloud"], "action": "cross"}]
    notes = fix_notes(plan, rows, 2, Counter(
        PLACE_CHANGES_WITHOUT_TEXT=1, OBSTACLE_NOT_RESOLVED=1, PICTURE_ACTION=1, OBJECT_NOT_IN_SCENE=1,
    ), {"PICTURE_ACTION": ["ngủ"], "OBJECT_NOT_IN_SCENE": ["quả bóng"]})

    assert notes == [
        'Take out "ngủ": say only what the character does on the screen.',
        '"quả bóng" is not on the screen of this scene: take it out of the sentence.',
        'One sentence says that the character goes to the new place, with "bay" then "tới" or "vào" '
        'then "bầu trời".',
        'One sentence says "bay qua đám mây".',
    ]


def test_the_fallback_of_a_bus_may_name_the_windows_the_drawing_shows():
    """Seen on the real model: the drafted fact "Xe buýt có nhiều cửa sổ." ended the fallback."""

    from story_writer.pipeline import safety_fallback

    facts = [{"id": "f1", "kind": "PART", "part": "thân xe", "text": "Thân xe buýt màu vàng.",
              "key_terms": ["thân xe", "màu vàng"]},
             {"id": "f2", "kind": "PART", "part": "cửa sổ", "text": "Xe buýt có nhiều cửa sổ.",
              "key_terms": ["cửa sổ"]}]
    data = {
        "role": "PARENT", "confirmed_subject": "xe buýt", "child_age_months": 48,
        "visible_features": ["thân xe màu vàng", "nhiều cửa sổ", "bánh xe to"],
        "adult_confirmed_idea": "Xe buýt chạy dưới cầu vồng.",
        "learning": {"direction": True, "plot": True, "scene_count": 5, "scene_seconds": 7,
                     "max_words": 23, "fact_count": 5, "facts": [], "fact_source": "AI_DRAFT"},
    }
    story, _ = safety_fallback(data, facts=facts)

    assert "Xe buýt có nhiều cửa sổ." in story["scenes"][2]["narration"]
