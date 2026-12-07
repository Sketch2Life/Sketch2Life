"""The writer prompt, its schema, the regeneration note and the checkers ask for the same thing,
and the approved templates pass both the worker and the backend for the drawings that failed in
real runs (a coloured bird, a flower labelled "hoa", a house).
"""

import json
import sys
from pathlib import Path

import pytest

MODAL = Path(__file__).resolve().parents[1]
BACKEND = MODAL.parents[2] / "backend" / "src"
for folder in (MODAL, BACKEND):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

from story_writer.checks import visual_findings  # noqa: E402
from story_writer.draft_adapter import BEATS, adapt_draft, read_narration
from story_writer.pipeline import REGENERATION_NOTE, safety_fallback  # noqa: E402
from story_writer.plan import _make_plot_plan, _observed_facts  # noqa: E402
from story_writer.prompts import prompt_text  # noqa: E402

CASES = [
    ("chim xanh", ["mỏ màu cam", "chân màu cam"], "Chú chim tên là Bi muốn ngắm cầu vồng."),
    ("hoa", ["sáu cánh hoa màu đỏ", "tâm hoa màu vàng"], "Bông hoa tên là Mi đứng trong vườn."),
    ("ngôi nhà", ["thân nhà hình chữ nhật màu vàng", "cửa màu nâu"], "Ngôi nhà tên là Su."),
    ("chó đốm", ["tai cụp", "đuôi cong"], "Chú chó tên là Na đi tìm một bông hoa."),
    ("mèo vàng", ["tai nhọn"], "Chú mèo tên là Na đi tìm một bông hoa."),
    ("cá vàng", ["vây", "đuôi"], "Con cá tên là Bi bơi đi tìm viên sỏi trắng."),
]


def _request(subject, features, idea):
    block = {
        "plot": True, "scene_count": 5, "scene_seconds": 7, "max_words": 23,
        "fact_source": "OBSERVATION", "fact_count": 3,
        "facts": _observed_facts(subject, features),
    }
    return {
        "confirmed_subject": subject, "visible_features": features, "child_age_months": 47,
        "adult_confirmed_idea": idea, "learning": block,
    }


def _drafted(plan, narration):
    rows = [
        {"beat": beat, "narration": list(narration), "props": [], "action": "stay", "part": None,
         "place": "A sunny garden with green grass and a path."}
        for beat in BEATS
    ]
    schemas = []

    def model(_system, _context, schema, _tokens):
        schemas.append(schema)
        return json.dumps({"scenes": rows}, ensure_ascii=False)

    narrations = read_narration(plan, "", model)
    return [{**row, "narration": lines} for row, lines in zip(rows, narrations, strict=True)], schemas[0]


def _plan(case=CASES[3]):
    data = _request(*case)
    return _make_plot_plan(data, data["learning"]["facts"], name_syllables=3)


def test_the_schema_does_not_allow_fewer_sentences_than_the_checker_asks_for() -> None:
    plan = _plan()
    _draft, schema = _drafted(plan, ["Na đứng yên."])
    narration = schema["properties"]["scenes"]["items"]["properties"]["narration"]

    assert (narration["minItems"], narration["maxItems"]) == (2, 3)


def test_sentences_joined_into_one_string_are_split_by_code() -> None:
    plan = _plan()
    draft, _schema = _drafted(plan, ["Na đứng yên. Nắng chiếu xuống vườn"])

    assert draft[0]["narration"] == ["Na đứng yên.", "Nắng chiếu xuống vườn."]
    _rows, faults = adapt_draft(plan, draft)
    assert faults["SENTENCE_FORM"] == 0 and faults["SENTENCE_COUNT"] == 0


def test_the_prompt_and_the_regeneration_note_say_how_a_sentence_is_written() -> None:
    prompt = prompt_text("writer", "scene_writer")

    assert "array of 2 or 3 strings" in prompt and "exactly one sentence" in prompt
    for words in ("SENTENCE_COUNT:", "2 or 3 strings", "SENTENCE_FORM:", "exactly one statement",
                  "at most 12 tiếng for age band 3-5", "(15 for 6-8)"):
        assert words in REGENERATION_NOTE


@pytest.mark.parametrize("case", CASES, ids=[case[0] for case in CASES])
def test_the_approved_template_passes_the_worker_and_the_backend(case) -> None:
    from sketch2life.domain.learning_script import check_learning_script

    data = _request(*case)

    story, learning = safety_fallback(data)

    check_learning_script(
        story, learning, request={**data["learning"], "facts": []}, subject=case[0]
    )


def test_only_the_drawn_subjects_own_word_is_not_a_missing_object() -> None:
    scene = {"background_en": "A sunny garden.", "props": []}

    house = visual_findings(_plan(CASES[2]), 2, "Mưa rơi quanh nhà.", scene, [])
    dog = visual_findings(_plan(CASES[3]), 2, "Mưa rơi quanh nhà.", scene, [])

    assert "OBJECT_NOT_IN_SCENE" not in [code for code, _ in house]
    assert ("OBJECT_NOT_IN_SCENE", "nhà") in dog


def _telling(*narrations):
    from test_story_review_adapter import _draft

    draft = _draft()
    for scene, lines in zip(draft["scenes"], narrations, strict=True):
        scene["narration"] = list(lines)
    return draft


def _named_story(label, *, species_scenes):
    later = f"Gió thổi bên chú {label}." if species_scenes == 2 else "Gió thổi qua đồng cỏ."
    return [
        f"Chú {label} Mít đi vào đồng cỏ. Nắng sớm trải trên lối nhỏ.",
        "Mít dừng bên một vệt nắng. Gió thổi qua đồng cỏ.",
        f"Mít men theo lối nhỏ. {later}",
        "Mít đến một khoảnh cỏ mềm. Ánh nắng chiếu thật ấm.",
        "Đồng cỏ yên ắng. Gió dịu dần vào buổi chiều.",
    ]


@pytest.mark.parametrize("label", ["chim", "chó", "cá", "mèo"])
def test_the_name_counts_once_it_was_introduced_with_the_subject_word(label):
    import learning_story as ls

    two = _named_story(label, species_scenes=2)
    one = _named_story(label, species_scenes=1)
    assert ls.subject_repeated(two, subject=label, character_name="Mít")
    assert not ls.subject_repeated(one, subject=label, character_name="Mít")
    # Without the pairing, or without a name, only the subject word counts.
    unpaired = ["Mít đi vào đồng cỏ.", *two[1:]]
    assert not ls.subject_repeated(unpaired, subject=label, character_name="Mít")
    assert not ls.subject_repeated(two, subject=label)
    assert not ls.subject_repeated(
        ["Mít đi vào đồng cỏ.", f"Chú {label} Mít dừng.", f"Gió thổi bên chú {label}.", "Mít đi.", "Mít đứng."],
        subject=label, character_name="Mít",
    )


@pytest.mark.parametrize("label", ["chim", "chó", "cá", "mèo"])
def test_naming_inserts_no_appositive(label):
    from story_writer.checks import normalize_character_mentions
    from story_writer.plan import _make_plot_plan
    from test_story_review_adapter import _data

    plan = _make_plot_plan(
        _data(confirmed_subject=label, adult_confirmed_idea="Bạn tên là Mít đi chơi."), (), name_syllables=3,
    )
    draft = [{"narration": text.split(". ", 1)} for text in _named_story(label, species_scenes=1)]
    draft = [{"narration": [line if line.endswith(".") else line + "." for line in scene["narration"]]}
             for scene in draft]
    before = [list(scene["narration"]) for scene in draft]
    normalize_character_mentions(plan, draft, "chú")
    assert [scene["narration"] for scene in draft] == before


def test_a_later_subject_word_is_kept_when_it_is_the_second_scene():
    from story_writer.checks import normalize_character_mentions
    from story_writer.plan import _make_plot_plan
    from test_story_review_adapter import _data

    plan = _make_plot_plan(_data(), (), name_syllables=3)
    draft = [{"narration": [line]} for line in (
        "Chú chó Mít đi vào đồng cỏ.", "Mít dừng lại.", "Gió thổi quanh chú chó Mít.",
        "Nắng ấm quanh chú chó Mít.", "Mít đứng yên.",
    )]
    normalize_character_mentions(plan, draft, "chú")
    assert [scene["narration"][0] for scene in draft] == [
        "Chú chó Mít đi vào đồng cỏ.", "Mít dừng lại.", "Gió thổi quanh chú chó Mít.",
        "Nắng ấm quanh Mít.", "Mít đứng yên.",
    ]


@pytest.mark.parametrize("species_scenes,accepted", [(2, True), (1, False)])
def test_a_written_story_follows_the_naming_rule_in_the_worker_and_the_backend(species_scenes, accepted, caplog):
    from sketch2life.application.services.story_output import normalize_story_output
    from sketch2life.domain.learning_script import check_learning_script
    from story_writer.pipeline import generate_reviewed_story
    from test_story_review_adapter import Model, _data

    draft = _telling(*([part if part.endswith(".") else part + "." for part in text.split(". ", 1)]
                       for text in _named_story("chó", species_scenes=species_scenes)))
    draft["scenes"][4]["narration"][0] = "Mít đứng yên ngắm cỏ."
    data = _data()
    with caplog.at_level("WARNING", logger="video_director"):
        story, learning = generate_reviewed_story(data, (), Model(draft=draft))
    assert (learning["script_source"] == "MODEL") is accepted
    assert ('"SUBJECT_NOT_REPEATED"' in caplog.text) is not accepted
    assert not any(", chú chó," in scene["narration"] for scene in story["scenes"])
    normalized, _ = normalize_story_output(story, confirmed_subject="chó")
    request = {**data["learning"], "facts": []}
    stored = check_learning_script(normalized, learning, request=request, subject="chó")
    assert "character_name" not in stored


def test_a_label_that_starts_with_a_call_word_may_open_a_sentence():
    from story_writer.checks import _plot_line_issues
    from story_writer.plan import _make_plot_plan
    from test_story_review_adapter import _data

    plan = _make_plot_plan(_data(confirmed_subject="chú chó"), (), name_syllables=3)
    assert _plot_line_issues(plan, 2, "Chú chó dừng lại bên lối nhỏ.") is None
    plain = _make_plot_plan(_data(), (), name_syllables=3)
    assert _plot_line_issues(plain, 2, "Chó dừng lại bên lối nhỏ.")[0] == "BARE_SUBJECT_AFTER_INTRO"
    assert _plot_line_issues(plain, 2, "Chú chó nhỏ dừng lại bên lối nhỏ.") is None
    assert _plot_line_issues(plain, 2, "Chú chó nhỏ ngồi xuống cỏ.")[0] == "PICTURE_ACTION"
    assert _plot_line_issues(plain, 2, "Chú ngồi xuống cỏ.")[0] == "PICTURE_ACTION"
