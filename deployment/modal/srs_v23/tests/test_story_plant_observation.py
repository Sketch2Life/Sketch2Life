"""A drawn plant is described as the real thing: no character, no journey, no invented weather."""

import sys
from pathlib import Path

import pytest

MODAL = Path(__file__).resolve().parents[1]
if str(MODAL) not in sys.path:
    sys.path.insert(0, str(MODAL))

import learning_story as ls
from story_lint import NAMES, lint_story
from story_writer.observation import observes
from story_writer.pipeline import generate, generate_reviewed_story, safety_fallback
from story_writer.plan import _make_plot_plan
from test_story_review_adapter import Model, _data

_INVENTED = ("mưa", "cầu vồng", "hướng dương", "mây", "gió", "nắng")
_CHARACTER = ("muốn", "mong", "chờ", "vui", "buồn", "nói", "bước", "đi tới", "chuyến đi")
_LEAF_FACT = {"id": "observed-1", "kind": "PART", "part": "lá", "text": "Cây có lá xanh.", "key_terms": ["lá"]}


def _plant(subject, features=(), idea="", **changes):
    return _data(confirmed_subject=subject, visible_features=list(features), adult_confirmed_idea=idea,
                 drawing_sha256="3" * 64, **changes)


def _lines(story):
    return [scene["narration"] for scene in story["scenes"]]


def _said(text, phrase):
    return f" {' '.join(ls._words(phrase))} " in f" {' '.join(ls._words(text))} "


@pytest.mark.parametrize(("subject", "features", "title"), [
    ("cái cây", ("thân cây màu nâu", "vỏ cây có nhiều đường cong", "tán lá xanh"), "Cái cây trong vườn"),
    ("cây", (), "Cái cây trong vườn"),
    ("cây táo", ("lá xanh",), "Cây táo trong vườn"),
    ("bông hoa", ("cánh hoa màu đỏ", "thân xanh", "hai lá"), "Bông hoa trong vườn"),
    ("hoa", ("nhụy vàng",), "Bông hoa trong vườn"),
    ("hoa hồng", (), "Bông hoa hồng trong vườn"),
])
def test_a_plant_is_observed_without_a_character_or_invented_weather(subject, features, title):
    story, block = safety_fallback(_plant(subject, features))

    lines = _lines(story)
    text = " ".join(lines)
    assert story["title"] == title
    assert "character_name" not in block
    shown = f"{story['title']} {text}".replace("Bông hoa", "hoa").replace("bông hoa", "hoa")  # "Bông" is also a name
    assert not any(_said(shown, name) for name in NAMES)
    assert not any(_said(text, word) for word in (*_INVENTED, *_CHARACTER))
    assert len(lines) == 5 and len(set(lines)) == 5
    assert all("?" not in line and line.endswith(".") for line in lines)
    assert all(ls.MIN_NARRATION_WORDS <= len(line.split()) <= 30 for line in lines)
    assert lines[0].startswith("Đây là một ")
    assert lines[-1].startswith("Con ơi, hãy ") and lines[-1].endswith(" nhé.")
    assert not any("Con ơi" in line for line in lines[:-1])
    assert all(row["stage"]["move"] == "stay" and row["direction"]["props"] == [] for row in block["scenes"])
    assert block["script_source"] == "TEMPLATE"


def test_the_tree_story_names_the_parts_the_drawing_shows():
    story, _ = safety_fallback(_plant(
        "cái cây", ("thân cây màu nâu", "vỏ cây có nhiều đường cong", "tán lá xanh"),
    ))

    assert _lines(story) == [
        "Đây là một cái cây. Cái cây mọc lên từ mặt đất.",
        "Phần nâu này là thân cây. Thân cây giúp cái cây đứng vững.",
        "Vỏ cây bọc bên ngoài thân cây. Sờ vào vỏ cây thấy sần sùi.",
        "Tán lá xanh nằm phía trên thân cây. Cái cây có rất nhiều lá.",
        "Con ơi, hãy tìm đường vân trên vỏ của cái cây nhé.",
    ]


def test_a_part_or_colour_without_evidence_is_not_claimed():
    story, _ = safety_fallback(_plant("cây"))

    text = " ".join(_lines(story))
    assert not any(_said(text, word) for word in ("vỏ", "lá", "nâu", "xanh", "sần sùi"))


def test_the_lesson_text_counts_as_evidence_for_a_part():
    story, _ = safety_fallback(_plant("cây", topic="Vỏ cây sần sùi"))

    assert "Sờ vào vỏ cây thấy sần sùi." in _lines(story)[2]


def test_a_name_given_by_the_adult_is_not_used_for_a_plant():
    story, block = safety_fallback(_plant("cây", idea="Cây tên là Bi đứng trong vườn."))

    assert story["title"] == "Cái cây trong vườn"
    assert "character_name" not in block
    assert not _said(" ".join(_lines(story)), "Bi")


def test_a_verified_scene_fact_is_kept_in_its_scene():
    request = _plant("cây", ("lá xanh",))
    request["learning"] = {**request["learning"], "fact_count": 1, "facts": [_LEAF_FACT]}

    story, block = safety_fallback(request, facts=[_LEAF_FACT])

    told = [n for n, line in enumerate(_lines(story), 1) if "Cây có lá xanh." in line]
    assert len(told) == 1
    assert block["scenes"][told[0] - 1]["fact_id"] == "observed-1"


def test_the_reviewed_story_of_a_plant_asks_the_model_only_for_the_safety_check():
    model = Model()

    story, block = generate_reviewed_story(_plant("bông hoa", ("cánh hoa màu đỏ",)), (), model)

    assert story["title"] == "Bông hoa trong vườn"
    assert model.calls and all(system.startswith("You are a safety checker") for system, _ in model.calls)
    assert "character_name" not in block


def test_an_unsafe_verdict_on_the_observation_is_not_replaced_by_a_character_story():
    model = Model(verdicts=["UNSAFE", "UNSAFE"])

    with pytest.raises(ls.LearningStoryError):
        generate_reviewed_story(_plant("cây"), (), model)


def test_the_plot_director_observes_a_plant_without_calling_the_model():
    def model(*_):
        raise AssertionError("no model call for an observed plant")

    story, _ = generate(_plant("cây"), (), model)

    assert story["title"] == "Cái cây trong vườn"


@pytest.mark.parametrize(("subject", "word"), [
    ("chó", "chó"), ("chim", "chim"), ("ô tô", "ô tô"), ("nhà", "nhà"), ("bé gái", "bé"),
])
def test_other_subjects_keep_their_named_character_story(subject, word):
    request = _plant(subject, ("tay", "chân", "cánh", "bánh xe"), idea="Nhân vật tên là Na.")

    assert not observes(_make_plot_plan(request, (), name_syllables=3))
    story, block = safety_fallback(request)

    assert story["title"] == "Chuyến đi của Na"
    assert block["character_name"] == "Na"
    assert sum("Na" in line.split() or "Na," in line.split() for line in _lines(story)) >= 3
    assert not any("Con ơi" in line for line in _lines(story))


@pytest.mark.parametrize("subject", ["cây cầu", "cây bút", "chiếc lá", "tree", "flower"])
def test_subjects_outside_the_vietnamese_plant_words_are_not_observed(subject):
    assert not observes(_make_plot_plan(_plant(subject), (), name_syllables=3))


def test_lint_accepts_a_plant_story_without_a_name_and_still_asks_other_subjects_for_one():
    story, block = safety_fallback(_plant("cây"))
    plant = {"title": story["title"], "subject": "cây", "scenes": story["scenes"]}
    dog = {**plant, "subject": "chó"}

    assert "NAME" not in lint_story(plant, block).get(0, set())
    assert "NAME" in lint_story(dog, block)[0]
