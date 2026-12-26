"""One screen contract and one lexicon: a story may name only what its scene shows."""

import ast
import json
import re
import sys
from pathlib import Path

import pytest

MODAL = Path(__file__).resolve().parents[1]
if str(MODAL) not in sys.path:
    sys.path.insert(0, str(MODAL))

from story_writer.draft_adapter import adapt_draft, writer_context
from story_writer.kinds import (
    APPROVED_PLACES,
    APPROVED_PROPS,
    PLACE_EXAMPLES,
    approved_place_code,
    approved_prop_code,
)
from story_writer.lexicon import (
    PLACE_DESCRIPTIONS,
    PROP_COLOURS,
    PROP_WORDS,
    STAGE_PLACES,
    named_props,
    repair_colours,
    without_medium_words,
)
from story_writer.pipeline import (
    REGENERATION_NOTE,
    generate_reviewed_story,
    safety_fallback,
)
from story_writer.plan import _make_plot_plan
from story_writer.scene_sheet import sheet_schema
from test_story_review_adapter import _sheet

ROOT = MODAL.parents[2]
_BEATS = ("wish", "obstacle", "try", "success", "ending")


def _literal(path: str, name: str):
    tree = ast.parse((ROOT / path).read_text(encoding="utf-8"))
    node = next(node for node in tree.body if isinstance(node, ast.AnnAssign) and node.target.id == name)
    return node.value


def _data(subject="chó", idea="Chú chó tên là Na đi tìm một bông hoa.", features=()):
    return {
        "role": "PARENT", "confirmed_subject": subject, "visible_features": list(features),
        "adult_confirmed_idea": idea, "child_age_months": 60,
        "learning": {"plot": True, "scene_count": 5, "scene_seconds": 6, "max_words": 30,
                     "fact_source": "OBSERVATION", "fact_count": 0, "facts": []},
    }


def _scene(beat, narration, place="garden", props=(), action="stay"):
    return {"beat": beat, "narration": list(narration), "place": place, "props": list(props),
            "action": action, "part": None}


def _puddle_story(name="Na"):
    """A written story with a puddle the idea did not ask for, passed on screen."""

    return [
        _scene("wish", (f"Chú chó {name} muốn tìm một bông hoa.", "Nắng sớm trải trên lối nhỏ."),
               action="enter"),
        _scene("obstacle", (f"{name} dừng trước vũng nước.", "Gió thổi qua lối nhỏ."), props=("puddle",)),
        _scene("try", (f"{name} đi vòng qua vũng nước.", "Lối bên kia khô ráo."), props=("puddle",),
               action="cross"),
        _scene("success", (f"{name} đi tới bãi cỏ.", "Bông hoa vàng nở thật tươi."), place="meadow",
               props=("flower",), action="go_to"),
        _scene("ending", (f"{name} đứng yên ngắm bông hoa.", "Chú chó thấy lòng nhẹ nhàng."),
               place="meadow", props=("flower",)),
    ]


def _faults(draft, **data):
    plan = _make_plot_plan(_data(**data), (), name_syllables=3)
    findings = {}
    rows, faults = adapt_draft(plan, draft, findings)
    return rows, {code: count for code, count in faults.items() if count}, findings


class Model:
    def __init__(self, draft):
        self.draft = draft
        self.schemas = []
        self.checked = []

    def __call__(self, system, prompt, schema, _length):
        asked = schema["properties"]
        if "sheet" in asked:
            return json.dumps(_sheet({"scenes": self.draft}))
        if "scenes" in asked:
            self.schemas.append(schema)
            return json.dumps({"scenes": self.draft})
        if "rewrites" in asked:
            numbers = asked["rewrites"]["items"]["properties"]["scene"]["enum"]
            return json.dumps({"rewrites": [
                {"scene": n, "narration": self.draft[n - 1]["narration"]} for n in numbers
            ]})
        if "lines" in asked:
            self.checked.append(prompt)
            return json.dumps({"lines": ["PASS"] * asked["lines"]["minItems"]})
        return json.dumps({"things": []})


def test_the_lexicon_covers_the_approved_catalogue_and_the_drawn_props():
    catalogue = "backend/src/sketch2life/domain/story_video/approved_catalogue.py"
    places = ast.literal_eval(_literal(catalogue, "PLACES"))
    props = ast.literal_eval(_literal(catalogue, "PROPS"))
    drawn = _literal("backend/src/sketch2life/infrastructure/story_video/layers/core/things.py", "_PROPS")
    assert tuple(PROP_WORDS) == props == APPROVED_PROPS
    assert set(PROP_COLOURS) == set(props) == {ast.literal_eval(key) for key in drawn.keys}
    assert tuple(PLACE_DESCRIPTIONS) == tuple(STAGE_PLACES) == places == APPROVED_PLACES
    words = [word for group in PROP_WORDS.values() for word in group]
    assert len(words) == len(set(words))


@pytest.mark.parametrize("code", APPROVED_PLACES)
def test_a_place_description_is_its_code_and_names_no_separate_object(code):
    text = PLACE_EXAMPLES[code]
    assert approved_place_code(text) == code
    assert 8 <= len(text.split()) <= 20
    # The only catalogue thing a description may hold is the one the place code itself is named for.
    rest = text.lower().replace("tree branch", " ").replace("village market", " ")
    assert approved_prop_code(rest) is None
    assert not re.search(r"\b(?:small flowers|stones|fence|trees|stalls)\b", rest)


@pytest.mark.parametrize("subject", ["chó", "ô tô"])
def test_the_writer_schema_allows_only_place_and_prop_codes(subject):
    family = "vehicle" if subject == "ô tô" else "walker4"
    properties = sheet_schema(family)["properties"]["sheet"]["items"]["properties"]
    assert set(properties["place"]["enum"]) <= set(APPROVED_PLACES)
    assert ("village_road" in properties["place"]["enum"]) == (family == "vehicle")
    assert properties["props"]["items"]["enum"] == list(APPROVED_PROPS)
    context = writer_context(_make_plot_plan(_data(subject), (), name_syllables=3), teacher=False)
    assert "puddle = vũng nước" in context and "flower = bông hoa (vàng)" in context


def test_the_background_is_derived_from_the_place_code():
    rows, faults, _ = _faults(_puddle_story())
    assert faults == {}
    assert [row["background_en"] for row in rows.values()] == [
        PLACE_EXAMPLES[code] for code in ("garden", "garden", "garden", "meadow", "meadow")
    ]
    assert [row["stage"]["place"] for row in rows.values()] == ["garden"] * 3 + ["meadow"] * 2


@pytest.mark.parametrize("place", ["garden", "A garden path with a small puddle in the middle."])
def test_a_puddle_narrated_without_the_prop_is_a_fault(place):
    draft = _puddle_story()
    for scene in draft[:3]:
        scene["place"] = place
    draft[2]["props"] = []
    _, faults, findings = _faults(draft)
    assert faults["OBJECT_NOT_IN_SCENE"] == 1
    assert findings["OBJECT_NOT_IN_SCENE"] == {"vũng nước": 1}


def test_a_listed_prop_is_stored_even_when_a_place_text_names_it():
    draft = _puddle_story()
    draft[1]["place"] = "A sunny garden with a small puddle, green grass and a path."
    draft[3]["props"] = ["flower", "cloud", "raindrops"]
    model = Model(draft)
    _, block = generate_reviewed_story(_data(), (), model)
    stored = [[prop["name_en"] for prop in row["direction"]["props"]] for row in block["scenes"]]
    assert stored == [[], ["puddle"], ["puddle"], ["flower", "cloud", "raindrops"], ["flower"]]
    assert "puddle" not in block["scenes"][1]["direction"]["background_en"]


@pytest.mark.parametrize(("written", "said"), [
    ("Na thấy bông hoa đỏ.", "Na thấy bông hoa."),
    ("Na thấy bông hoa màu đỏ thắm.", "Na thấy bông hoa."),
    ("Bông hoa nhỏ đỏ rực nở.", "Bông hoa nhỏ nở."),
    ("Bông hoa thật đỏ.", "Bông hoa thật đẹp."),
    ("Bông hoa có màu tím.", "Bông hoa có màu đẹp."),
    ("Hoa vàng nở bên lối.", "Hoa vàng nở bên lối."),
    ("Mây xám che kín trời.", "Mây xám che kín trời."),
    ("Sạp hàng có mái che sọc đỏ trắng.", "Sạp hàng có mái che sọc đỏ trắng."),
    ("Viên sỏi đen nằm yên.", "Viên sỏi nằm yên."),
    ("Chú chó Na nâu đi dạo.", "Chú chó Na đi dạo."),
])
def test_a_wrong_colour_word_is_removed(written, said):
    assert repair_colours(written, name="Na", subject="chó") == said


def test_a_colour_of_the_drawing_is_kept():
    assert repair_colours("Na nâu đi dạo.", name="Na", subject="chó", features=("lông nâu",)) == "Na nâu đi dạo."
    assert repair_colours("Cá vàng bơi chậm.", subject="cá vàng") == "Cá vàng bơi chậm."


def test_the_red_flower_is_repaired_in_the_story_and_before_the_safety_check():
    draft = _puddle_story()
    draft[3]["narration"][1] = "Bông hoa đỏ nở thật tươi."
    model = Model(draft)
    story, block = generate_reviewed_story(_data(), (), model)
    assert "Bông hoa nở thật tươi." in story["scenes"][3]["narration"]
    assert "đỏ" not in json.dumps([story["scenes"], block["scenes"]], ensure_ascii=False)
    assert "Bông hoa đỏ" not in model.checked[0]
    assert [prop["name_en"] for prop in block["scenes"][3]["direction"]["props"]] == ["flower"]


@pytest.mark.parametrize(("feature", "said"), [
    ("cánh hoa vẽ bằng nét chì xoắn", "cánh hoa xoắn"),
    ("đuôi được tô màu vàng", "đuôi màu vàng"),
    ("mắt tròn vẽ bằng bút sáp màu", "mắt tròn"),
    ("tai cụp trên tờ giấy", "tai cụp"),
    ("mũi đen", "mũi đen"),
])
def test_drawing_medium_words_are_removed(feature, said):
    assert without_medium_words(feature) == said


def test_drawing_medium_words_do_not_reach_the_facts_or_the_writer():
    features = ["đuôi vẽ bằng nét chì xoắn"]
    data = _data(features=features)
    data["learning"]["fact_count"] = 1
    fact = {"id": "observed-1", "kind": "PART", "part": "đuôi",
            "text": "Chó có đuôi vẽ bằng nét chì xoắn.", "key_terms": ["đuôi"]}
    plan = _make_plot_plan(data, [fact], name_syllables=3)
    assert plan.facts_of(2) == ["Chó có đuôi xoắn."]
    assert "nét chì" not in writer_context(plan, teacher=False)
    # The stored fact and the request keep the words the backend sent.
    assert plan.assigned[1][0]["text"] == fact["text"]
    assert plan.data["visible_features"] == features


def test_a_model_obstacle_that_is_passed_on_screen_is_accepted():
    assert _faults(_puddle_story())[1] == {}


@pytest.mark.parametrize(("change", "fault"), [
    # Not declared up to the scene that passes it.
    (lambda d: d[2].update(props=[]), "OBSTACLE_NOT_DECLARED"),
    # No sentence names the obstacle while passing it.
    (lambda d: d[2].update(narration=["Na đi qua lối bên.", "Lối bên kia khô ráo."]), "OBSTACLE_NOT_RESOLVED"),
    # The passing verb is not one the engine draws.
    (lambda d: d[2].update(narration=["Na nhảy qua vũng nước.", "Lối bên kia khô ráo."]), "OBSTACLE_NOT_RESOLVED"),
    # The scene does not travel.
    (lambda d: d[2].update(action="stay"), "OBSTACLE_NOT_RESOLVED"),
    # Only an approach, not a way past it.
    (lambda d: d[2].update(narration=["Na đi tới vũng nước.", "Lối bên kia khô ráo."]), "OBSTACLE_NOT_RESOLVED"),
])
def test_a_model_obstacle_that_breaks_the_template_rule_is_rejected(change, fault):
    draft = _puddle_story()
    change(draft)
    assert fault in _faults(draft)[1]
    assert fault in REGENERATION_NOTE


def test_an_obstacle_listed_in_the_obstacle_beat_and_never_passed_is_rejected():
    draft = _puddle_story()
    draft[1]["narration"][0] = "Na đứng yên bên lối."
    draft[2]["narration"][0] = "Na đi qua lối bên."
    assert _faults(draft)[1]["OBSTACLE_NOT_RESOLVED"] == 1


@pytest.mark.parametrize("name", ["Mây", "Bông Bông", "Bông", "Hoa"])
def test_a_name_that_equals_an_object_word_is_not_a_fault(name):
    draft = _puddle_story(name)
    for scene in draft:
        scene["narration"].append(f"Rồi {name} đứng yên.")
    _, faults, findings = _faults(draft, idea=f"Chú chó tên là {name} đi tìm một bông hoa.")
    assert "OBJECT_NOT_IN_SCENE" not in faults, findings
    assert not [code for code in faults if code.startswith("OBSTACLE")]
    assert named_props(f"{name} thấy đám mây.", name) == [("đám mây", "cloud")]


def test_another_place_is_a_fault_unless_the_sentence_goes_there():
    draft = _puddle_story()
    draft[1]["narration"][1] = "Lớp học thật yên."
    assert _faults(draft)[1] == {"PLACE_NOT_IN_SCENE": 1}
    draft[1]["narration"][1] = "Bãi cỏ ở bên kia."
    assert _faults(draft)[1] == {}


@pytest.mark.parametrize(("subject", "codes"), [
    ("chó", {"puddle", "flower"}), ("bé gái", {"fallen_leaves", "flower"}),
    ("chim", {"perch_branch", "cloud", "rainbow"}), ("cá", {"seaweed", "white_pebble"}),
    ("ô tô", {"dry_branch", "market_stall"}), ("nhà", {"cloud", "raindrops", "rainbow"}),
])
def test_every_approved_template_passes_the_checks_and_keeps_its_props(subject, codes):
    request = _data(subject, idea="Nhân vật tên là Na.")
    story, block = safety_fallback(request)
    draft = [
        _scene(beat, [line for line in re.split(r"(?<=[.!])\s+", scene["narration"]) if line],
               place=approved_place_code(row["direction"]["background_en"]),
               props=[prop["name_en"] for prop in row["direction"]["props"]], action=row["stage"]["move"])
        for beat, scene, row in zip(_BEATS, story["scenes"], block["scenes"], strict=True)
    ]
    assert {code for scene in draft for code in scene["props"]} == codes
    _, faults = adapt_draft(_make_plot_plan(request, (), name_syllables=3), draft)
    assert {code: count for code, count in faults.items() if count} == {}


@pytest.mark.parametrize("code", ["police_station", "fire_station"])
def test_a_station_stands_on_the_road_and_has_a_vietnamese_place_word(code):
    from story_writer.lexicon import PLACE_WORDS
    from story_writer.scene_sheet import _PLACE_NAMES

    assert STAGE_PLACES[code] == "road"
    assert _PLACE_NAMES[code] in ("đồn công an", "trạm cứu hỏa")
    assert any(code in codes for codes in PLACE_WORDS.values())
