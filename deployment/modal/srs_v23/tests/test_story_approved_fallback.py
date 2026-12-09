"""Check approved template text, motion, visible parts, and filled length."""

import sys
from pathlib import Path

import pytest

MODAL = Path(__file__).resolve().parents[1]
if str(MODAL) not in sys.path:
    sys.path.insert(0, str(MODAL))


def _request(subject, features=(), idea="Nhân vật tên là Mít."):
    return {
        "confirmed_subject": subject, "visible_features": list(features),
        "adult_confirmed_idea": idea, "child_age_months": 60,
    }


_CALLS = {"walker4": "chú", "walker2": "bé", "flyer": "chú", "swimmer": "chú", "vehicle": "chiếc", "static": "cây"}


@pytest.mark.parametrize(
    ("family", "subject", "intro", "word"),
    [
        ("walker4", "chó", "Chú chó Mít", "chó"),
        ("walker2", "bé gái", "Bé gái Mít", "bé"),
        ("flyer", "chim", "Chú chim Mít", "chim"),
        ("swimmer", "cá", "Chú cá Mít", "cá"),
        ("vehicle", "ô tô", "Chiếc ô tô Mít", "xe"),
        ("static", "nhà", "Ngôi nhà Mít", "nhà"),
    ],
)
def test_fallback_uses_five_approved_beats_and_keeps_the_family(family, subject, intro, word):
    from story_writer.fallback import _ALT, _approved_sections, _marked_sentences
    from story_writer.kinds import FAMILY_ACTIONS
    from story_writer.pipeline import safety_fallback

    story, block = safety_fallback(_request(subject, ["tay", "chân", "cánh", "bánh xe"]))
    section = _approved_sections()[family]
    templates = [line.split(" | ")[1:3] for line in section.splitlines() if line.startswith(
        ("| wish", "| obstacle", "| try", "| retry", "| success")
    )]
    assert len(templates) == len(story["scenes"]) == 5
    for (template, move), scene, direction in zip(templates, story["scenes"], block["scenes"], strict=True):
        values = {"name": "Mít", "intro": intro, "call": _CALLS[family], "subject": word, "Subject": word.capitalize()}
        marked = [(kind, text.format(**values)) for kind, text in _marked_sentences(template)]
        marked.extend(("optional", match[2].format(**values)) for match in _ALT.finditer(template))
        spoken = [sentence + "." for sentence in scene["narration"].split(". ")]
        spoken[-1] = spoken[-1].rstrip(".") + "."
        assert all(sentence in [text for _, text in marked] for sentence in spoken)
        assert all(text in spoken for kind, text in marked if kind in {"keep", "resolve"})
        assert 2 <= scene["narration"].count(".") <= 3
        assert direction["stage"]["move"] in FAMILY_ACTIONS[family]
        assert direction["stage"]["move"] in move.split(" / ")


@pytest.mark.parametrize(
    ("subject", "scene", "replacement"),
    [
        ("chó", 3, "đi bộ thật cẩn thận."),
        ("bé gái", 3, "Cỏ xanh mềm dưới lối đi."),
        ("bé gái", 5, "Mít đứng yên ngắm hoa."),
        ("chim", 3, "Gió trên cao vẫn lạnh."),
        ("ô tô", 3, "Lối đi vẫn còn hẹp."),
    ],
)
def test_fallback_uses_the_approved_no_part_sentence(subject, scene, replacement):
    from story_writer.pipeline import safety_fallback

    story, block = safety_fallback(_request(subject))
    assert replacement in story["scenes"][scene - 1]["narration"].replace(f"{subject} ", "")
    if scene == 5:
        assert block["scenes"][scene - 1]["stage"]["move"] == "stay"


def test_filled_length_counts_the_actual_three_syllable_name(monkeypatch):
    from learning_story import LearningStoryError
    from story_writer.pipeline import safety_fallback

    story, _ = safety_fallback(_request("chó", idea="Nhân vật tên là Mít Vàng Nhỏ."))
    assert "Mít Vàng Nhỏ" in story["scenes"][0]["narration"]

    monkeypatch.setattr("story_writer.plan._adult_name", lambda _, **kwargs: "Mít Vàng Nhỏ Xíu Bé Tí")
    with pytest.raises(LearningStoryError, match="LEARNING_FALLBACK_TOO_LONG"):
        safety_fallback(_request("chó"))


@pytest.mark.parametrize("subject", [
    "kiến", "con kiến", "sâu", "tàu hỏa", "thuyền", "tàu thủy", "máy bay", "con ong", "con bướm",
    "chuồn chuồn", "thỏ", "con bò", "rùa", "vẹt", "thiên nga", "tôm", "sứa",
])
@pytest.mark.parametrize("features", [[], ["đôi cánh", "đôi chân", "bánh xe"]])
def test_every_approved_subject_has_a_fallback(subject, features):
    from story_writer.pipeline import safety_fallback

    story, block = safety_fallback(_request(subject, features))
    assert len(story["scenes"]) == 5
    assert len(block["scenes"]) == 5


@pytest.mark.parametrize("subject", ["vịt", "gà"])
def test_unsupported_subjects_use_last_resort(subject):
    from story_writer.pipeline import safety_fallback

    story, _ = safety_fallback(_request(subject))
    assert story["scenes"][0]["narration"].startswith(subject.capitalize())


@pytest.mark.parametrize(('subject', 'feature', 'part', 'fact'), [
    ('ch\u00f3', '\u0111u\u00f4i cong', '\u0111u\u00f4i', 'Ch\u00f3 c\u00f3 \u0111u\u00f4i cong.'),
    ('c\u00e1', 'v\u00e2y xanh', 'v\u00e2y', 'C\u00e1 c\u00f3 v\u00e2y xanh.'),
    ('\u00f4 t\u00f4', 'b\u00e1nh xe tr\u00f2n', 'b\u00e1nh xe', '\u00d4 t\u00f4 c\u00f3 b\u00e1nh xe tr\u00f2n.'),
])
def test_verified_fact_is_woven_into_fallback_scene(subject, feature, part, fact):
    from story_writer.pipeline import safety_fallback

    data = _request(subject, [feature])
    facts = [{'id': 'fact-1', 'kind': 'PART', 'part': part,
              'text': fact, 'key_terms': [part]}]
    data['learning'] = {'plot': True, 'scene_count': 5, 'scene_seconds': 6, 'max_words': 30,
                        'fact_source': 'OBSERVATION', 'fact_count': 1, 'facts': facts}
    story, _ = safety_fallback(data, facts=facts)
    line = next(scene['narration'] for scene in story['scenes'] if feature in scene['narration'])
    assert fact not in line
    assert feature in line


@pytest.mark.parametrize("subject", ["ch\u00f3", "chim", "\u00f4 t\u00f4", "b\u00e9 g\u00e1i", "c\u00e1", "b\u00f4ng hoa", "nh\u00e0"])
@pytest.mark.parametrize("fact", ["Ch\u00f3 c\u00f3 \u0111u\u00f4i cong.", "Ch\u00f3 c\u00f3 \u0111u\u00f4i cong m\u00e0u v\u00e0ng.",
                                  "Ch\u00f3 c\u00f3 \u0111u\u00f4i cong r\u1ea5t t\u01b0\u01a1i s\u00e1ng v\u00e0 \u0111\u1eb9p."])
def test_fallback_fact_fits_whole_scene(subject, fact):
    from story_writer.pipeline import safety_fallback

    feature = "\u0111u\u00f4i cong"
    facts = [{"id": "fact-1", "kind": "PART", "part": "\u0111u\u00f4i",
              "text": fact.replace("Ch\u00f3", subject.capitalize()), "key_terms": ["\u0111u\u00f4i"]}]
    data = _request(subject, [feature], idea="Nh\u00e2n v\u1eadt t\u00ean l\u00e0 M\u00edt V\u00e0ng Nh\u1ecf.")
    data["learning"] = {"plot": True, "scene_count": 5, "scene_seconds": 6, "max_words": 30,
                        "fact_source": "OBSERVATION", "fact_count": 1, "facts": facts}
    story, _ = safety_fallback(data, facts=facts)
    assert len(story["scenes"]) == 5
    assert all(5 <= len(scene["narration"].split()) <= 30 for scene in story["scenes"])
    assert any(feature in scene["narration"] for scene in story["scenes"])


def test_fallback_uses_shortest_checked_beat_when_fact_and_beats_exceed_cap():
    from story_writer.pipeline import safety_fallback

    feature = "\u0111u\u00f4i cong"
    facts = [{"id": "fact-1", "kind": "PART", "part": "\u0111u\u00f4i",
              "text": "Ch\u00f3 c\u00f3 \u0111u\u00f4i cong m\u00e0u v\u00e0ng.", "key_terms": ["\u0111u\u00f4i"]}]
    data = _request("ch\u00f3", [feature], idea="Nh\u00e2n v\u1eadt t\u00ean l\u00e0 M\u00edt V\u00e0ng Nh\u1ecf.")
    data["learning"] = {"plot": True, "scene_count": 5, "scene_seconds": 6, "max_words": 25,
                        "fact_source": "OBSERVATION", "fact_count": 1, "facts": facts}
    story, _ = safety_fallback(data, facts=facts)
    assert all(5 <= len(scene["narration"].split()) <= 25 for scene in story["scenes"])
    assert feature in story["scenes"][1]["narration"]


def test_youngest_fallback_keeps_name_and_facts_within_scene_budget():
    from story_writer.pipeline import safety_fallback

    features = ["tai cụp", "đuôi cong", "chân ngắn", "mũi đen", "lông vàng"]
    parts = ["tai", "đuôi", "chân", "mũi", "lông"]
    facts = [
        {"id": f"fact-{i}", "kind": "PART", "part": part,
         "text": f"Chó có {feature}.", "key_terms": [part]}
        for i, (part, feature) in enumerate(zip(parts, features), 1)
    ]
    data = _request("chó", features)
    data["learning"] = {"plot": True, "scene_count": 5, "scene_seconds": 7, "max_words": 23,
                        "fact_source": "OBSERVATION", "fact_count": 5, "facts": facts}
    story, _ = safety_fallback(data, facts=facts)
    for scene in story["scenes"]:
        assert len(scene["narration"].split()) <= 23
    for scene, part in zip(story["scenes"][1:4], parts[:3], strict=True):
        assert part in scene["narration"]


def test_dog_fallback_uses_name_as_later_sentence_subject():
    import re

    from story_writer.pipeline import safety_fallback

    story, _ = safety_fallback(_request("chó", idea="Nhân vật tên là Na."))
    sentences = re.split(r"(?<=[.!?])\s+", " ".join(s["narration"] for s in story["scenes"]))
    assert sentences[0].startswith("Chú chó Na ")
    assert all(not re.match(r"Chó\b", sentence, re.IGNORECASE) for sentence in sentences[1:])


def test_approved_values_refuse_a_call_word_or_intro_outside_the_fixed_set():
    from learning_story import LearningStoryError
    from story_writer.fallback import approved_values
    from story_writer.plan import _make_plot_plan

    data = {**_request("chó"), "role": "PARENT", "learning": {
        "plot": True, "scene_count": 5, "scene_seconds": 6, "max_words": 23,
        "fact_source": "OBSERVATION", "fact_count": 0, "facts": []}}
    plan = _make_plot_plan(data, (), name_syllables=1)
    intro = "Chú chó Mít"
    assert approved_values(plan, "walker4", "chú", intro)["subject"] == "chó"
    for family, call, bad_intro in (
        ("walker4", "bạn", "Bạn chó Mít"), ("walker4", "cô", "Chú chó Mít"), ("walker4", "chú", "Cô chó Mít"),
        ("walker4", "chú", "Chú mèo Mít"), ("walker2", "chú", intro), ("vehicle", "chú", intro),
    ):
        with pytest.raises(LearningStoryError):
            approved_values(plan, family, call, bad_intro)


def _plan(subject):
    from story_writer.plan import _make_plot_plan

    data = {**_request(subject), "role": "PARENT", "learning": {
        "plot": True, "scene_count": 5, "scene_seconds": 7, "max_words": 23,
        "fact_source": "OBSERVATION", "fact_count": 0, "facts": []}}
    return _make_plot_plan(data, (), name_syllables=1)


@pytest.mark.parametrize(
    ("family", "label", "call", "intro", "word"),
    [
        ("walker4", "chó", "chú", "Chú chó Mít", "chó"), ("walker4", "mèo", "cô", "Cô mèo Mít", "mèo"),
        ("walker2", "bé gái", "bé", "Bé gái Mít", "bé"), ("walker2", "người", "bé", "Bé Mít", "bé"),
        ("flyer", "chim", "chú", "Chú chim Mít", "chim"), ("swimmer", "cá", "chú", "Chú cá Mít", "cá"),
        ("vehicle", "ô tô", "chiếc", "Chiếc ô tô Mít", "xe"), ("vehicle", "xe buýt", "chiếc", "Chiếc xe buýt Mít", "xe"),
        ("static", "bông hoa", "bông hoa", "Bông hoa Mít", "hoa"), ("static", "cây", "cây", "Cây Mít", "cây"),
        ("static", "ngôi nhà", "ngôi nhà", "Ngôi nhà Mít", "nhà"),
    ],
)
def test_approved_values_use_only_the_listed_subject_words(family, label, call, intro, word):
    values = approved_values_for(_plan(label), family, call, intro)
    assert values["subject"] == word and values["Subject"] == word.capitalize()
    assert values["call"] == call


def approved_values_for(plan, family, call, intro):
    from story_writer.fallback import approved_values

    return approved_values(plan, family, call, intro)


def test_a_person_is_always_be_never_nguoi():
    for label in ("bé gái", "bé trai"):
        values = approved_values_for(_plan(label), "walker2", "bé", f"Bé {label.split()[1]} Mít")
        assert (values["subject"], values["Subject"]) == ("bé", "Bé")


@pytest.mark.parametrize(("family", "label", "call", "intro"), [
    ("walker4", "khỉ", "chú", "Chú khỉ Mít"), ("walker4", "sóc", "chú", "Chú sóc Mít"),
    ("flyer", "gà", "chú", "Chú gà Mít"), ("swimmer", "mực", "chú", "Chú mực Mít"),
    ("static", "tảng đá", "cây", "Cây Mít"),
])
def test_a_label_outside_the_listed_words_has_no_approved_template(family, label, call, intro):
    from learning_story import LearningStoryError

    with pytest.raises(LearningStoryError):
        approved_values_for(_plan(label), family, call, intro)
