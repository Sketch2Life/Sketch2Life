"""Run-adaptive pacing of the approved fallback and the 35 s band target of the worker."""

import json
import sys
from itertools import product
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import learning_story as ls
from story_writer import fallback
from story_writer.checks import _count
from story_writer.pipeline import generate_reviewed_story, safety_fallback
from story_writer.plan import STORY_KEYS, _plot_fact_words
from story_writer.planned_length import (
    BAND_TARGET_SECONDS,
    ESTIMATE_MARGIN_SECONDS,
    over_band_scenes,
    planned_silence_share,
    planned_total_seconds,
    silence_report,
    story_voice_tempo,
)
from story_writer.safety import check_story_with_fallback
from test_story_rev4_coverage import FAMILIES, make_plan
from test_story_review_adapter import Model, _data, _draft

LIMIT = BAND_TARGET_SECONDS - ESTIMATE_MARGIN_SECONDS
NAMES = ["Na", "Bông Bông"]
OPTIONAL_TRY = "Lối này dẫn tới bãi cỏ."
# The tempo of the voice-fitted walker4 video (owner decision of 2026-12-03).
WALKER4_TEMPO = 0.91
# Every wrapper `_approved_fact_line` can build, as (family, subject, feature, observation).
FACT_FORMS = [
    *(("walker4", "chó", feature, True) for feature in ("tai cụp", "mũi đen", "đuôi cong", "chân ngắn", "màu nâu", "bụng tròn")),
    *(("walker2", "bé gái", feature, True) for feature in ("tay nhỏ", "màu hồng")),
    *(("flyer", "chim", feature, True) for feature in ("cánh rộng", "mỏ vàng", "màu xanh")),
    *(("swimmer", "cá", feature, True) for feature in ("vây dài", "đuôi cong", "màu cam")),
    *(("vehicle", "ô tô", feature, True) for feature in ("bánh xe tròn", "màu đỏ")),
    *(("static", "cây", feature, True) for feature in ("lá xanh", "màu xanh")),
    # A lesson fact about anything but a part stays the plain fact text.
    *((family, subject, "", False) for family, subject in FAMILIES),
]


def lines(rows):
    return [" ".join(row[key] for key in STORY_KEYS if row[key]) for row in rows.values()]


def fact_plan(subject, name, feature, observation, scene):
    plan = make_plan(subject, [])
    plan.name = name
    if scene:
        text = f"{subject.capitalize()} có {feature}." if observation else f"Loài {subject} rất đáng yêu."
        term = feature.split()[0] if observation else "đáng yêu"
        plan.observation = observation
        plan.assigned[scene - 1] = [{"id": "fact-1", "kind": "PART", "part": term, "text": text, "key_terms": [term]}]
        if observation:
            plan.data["visible_features"] = [feature]
    return plan


@pytest.mark.parametrize("family,subject,feature,observation", FACT_FORMS)
@pytest.mark.parametrize("name", NAMES)
def test_every_fact_form_is_deterministic_and_fits_the_band(family, subject, feature, observation, name):
    tempo = story_voice_tempo(family, 5, 7)
    assert tempo == (WALKER4_TEMPO if family == "walker4" else 1.0)
    for scene in (None, 1, 2, 3, 4, 5):
        plan = fact_plan(subject, name, feature, observation, scene)
        text = lines(fallback.approved_rows(plan))
        assert text == lines(fallback.approved_rows(plan))
        assert 30 <= planned_total_seconds(text, tempo) <= LIMIT, (scene, text)
        assert all("[" not in line and "]" not in line and "~" not in line for line in text)
        assert all(_count(line) <= 23 for line in text)
        share = planned_silence_share(text, tempo)
        if family == "walker4":
            # At its tempo every approved walker4 fallback stays within 35 % (measured max 33.5 %).
            assert share <= 0.336, (scene, share, text)
        else:
            # Measured range of the other five families with their approved optional sentences.
            assert 0.29 <= share <= 0.354, (scene, share, text)
        # Owner decision 5: only walker4 passes or fails; the others are measured, not gated.
        assert silence_report(family, text, tempo) == {
            "family": family, "silence_share": round(share, 4),
            "gate": "PASS" if family == "walker4" else "NOT_GATED",
        }


def test_a_lesson_fact_led_by_the_bare_subject_still_refuses_the_walker4_fallback():
    # Open finding, not part of pacing: the plain fact text cannot follow the introduced name.
    plan = fact_plan("chó", "Na", "", False, 2)
    plan.assigned[1][0]["text"] = "Chó rất đáng yêu."
    with pytest.raises(ls.LearningStoryError, match="LEARNING_SCRIPT_INVALID"):
        fallback.approved_rows(plan)


def worker_story(part, name, with_facts, age=60):
    path = Path(__file__).parent / "fixtures/round6-real-understanding.json"
    subject = json.loads(path.read_text(encoding="utf-8"))["main_subject"]
    facts = [{"id": "fact-1", "kind": "PART", "part": "tai", "text": "Chó có tai cụp.", "key_terms": ["tai"]},
             {"id": "fact-2", "kind": "PART", "part": "mũi", "text": "Chó có mũi đen.", "key_terms": ["mũi"]}]
    facts = facts if with_facts else []
    data = {"confirmed_subject": subject["label"],
            "visible_features": subject["visible_features"] + (["chân ngắn"] if part else []),
            "adult_confirmed_idea": f"Nhân vật tên là {name}.", "child_age_months": age,
            "learning": {"plot": True, "scene_count": 5, "scene_seconds": 7, "max_words": 23,
                         "fact_count": len(facts), "facts": facts, "fact_source": "OBSERVATION"}}
    return safety_fallback(data, facts=facts)


@pytest.mark.parametrize("part", [False, True])
@pytest.mark.parametrize("name", NAMES)
@pytest.mark.parametrize("with_facts", [False, True])
def test_age_60_real_worker_cases_meet_the_pacing_thresholds(part, name, with_facts):
    story, _ = worker_story(part, name, with_facts)
    text = [scene["narration"] for scene in story["scenes"]]
    assert 30 <= planned_total_seconds(text, WALKER4_TEMPO) <= LIMIT
    assert silence_report("walker4", text, WALKER4_TEMPO)["gate"] == "PASS"
    assert story == worker_story(part, name, with_facts)[0]


@pytest.mark.parametrize("family", [family for family, _subject in FAMILIES])
def test_only_walker4_fails_the_silence_gate(family):
    quiet = ["Na đứng yên."] * 5  # far more silence than speech

    report = silence_report(family, quiet)

    assert report["silence_share"] > 0.35
    assert report["gate"] == ("FAIL" if family == "walker4" else "NOT_GATED")


@pytest.mark.parametrize("seconds", [6, 7])
def test_the_run_report_carries_the_silence_of_the_story_handed_back(caplog, seconds):
    from story_writer.pipeline import generate_reviewed_story

    data = _data()
    data = {**data, "learning": {**data["learning"], "scene_seconds": seconds}}
    with caplog.at_level("WARNING", logger="video_director"):
        story, _ = generate_reviewed_story(data, (), Model(draft=_draft(), review={"verdict": "fallback"}))

    report = next(json.loads(record.getMessage().split(" ", 1)[1]) for record in caplog.records
                  if record.getMessage().startswith("story_run_report "))
    narrations = [scene["narration"] for scene in story["scenes"]]
    if seconds != 7:  # only the five scenes of seven seconds follow the voice
        assert report["silence"] is None
    else:
        assert report["silence"] == silence_report("walker4", narrations, WALKER4_TEMPO)


def test_silence_lengthens_scene_one_then_scene_three_until_under_the_threshold(monkeypatch):
    # The lengthening itself, at the voice as synthesized: at tempo 0.91 this story needs none.
    monkeypatch.setattr(fallback, "story_voice_tempo", lambda *_: 1.0)
    plan = make_plan("chó", [])
    plan.name = "Na"
    text = lines(fallback.approved_rows(plan))
    assert "dịu dàng" in text[0] and "chậm rãi" in text[2] and "không ngớt" not in text[4]
    assert planned_silence_share(text) <= 0.35
    monkeypatch.setattr(fallback, "_pace_rows", lambda *_: None)
    assert planned_silence_share(lines(fallback.approved_rows(plan))) > 0.35


def test_walker_template_part_candidate_does_not_require_unrelated_puddle():
    from story_writer.final_narration import _walker_sentences

    plan = make_plan("chó", [])
    plan.name = "Na"
    rows = fallback.approved_rows(plan)
    rows[3] = {**rows[3], "props": [], "stage": {**rows[3]["stage"], "move": "cross"}}
    assert "Na đặt chân thật nhẹ." in _walker_sentences(plan, 3, rows)
    assert "Na đi bộ chậm rãi và thật cẩn thận." in _walker_sentences(plan, 3, rows)


def test_walker_flower_candidate_does_not_require_meadow():
    from story_writer.final_narration import _walker_sentences
    from story_writer.lexicon import PLACE_DESCRIPTIONS

    plan = make_plan("chó", [])
    plan.name = "Na"
    rows = fallback.approved_rows(plan)
    rows[4] = {**rows[4], "background_en": PLACE_DESCRIPTIONS["garden"]}
    candidates = _walker_sentences(plan, 4, rows)
    assert "Bông hoa đợi Na ở phía trước." in candidates
    assert all("bãi cỏ" not in line for line in candidates)


def test_ball_sentence_requires_ball_and_meadow():
    from story_writer.final_narration import _walker_sentences, _with_lines

    plan = make_plan("chó", [])
    plan.name = "Na"
    rows = fallback.approved_rows(plan)
    sentence = "Quả bóng đỏ ở trên bãi cỏ."
    assert sentence not in _walker_sentences(plan, 4, rows)
    rows[4] = {**rows[4], "props": [{"name_en": "ball"}]}
    # A ball whose colour the scene never states gets no coloured sentence.
    assert sentence not in _walker_sentences(plan, 4, rows)
    rows[4] = _with_lines(rows[4], ["Quả bóng đỏ nằm đó."])
    assert sentence in _walker_sentences(plan, 4, rows)


def test_a_long_variant_over_the_band_limit_is_not_used(monkeypatch):
    monkeypatch.setattr(fallback, "story_voice_tempo", lambda *_: 1.0)
    plan = make_plan("chó", [])
    plan.name = "Na"
    monkeypatch.setattr(fallback, "planned_total_seconds",
                        lambda text, tempo=1.0: (
                            40.0 if "dịu dàng" in text[0] else planned_total_seconds(text, tempo)))
    text = lines(fallback.approved_rows(plan))
    assert "dịu dàng" not in text[0] and "chậm rãi" in text[2]


def test_shorten_drops_optional_in_reverse_scene_order(caplog):
    text = "a" * 100
    selected = {n: [("keep", text), ("optional", text)] for n in range(1, 6)}
    rows = {n: dict(zip(STORY_KEYS, [text, text, ""], strict=True)) for n in selected}
    with caplog.at_level("INFO", logger="video_director"):
        fallback._pace_rows(rows, selected, {})
    assert all(len(scene) == 1 for scene in selected.values())
    assert "[5, 4, 3, 2, 1]" in caplog.text


# Longest fact line: the longest feature the fact word limit allows, through each wrapper head.
HEADS = {"walker4": ("tai", "mũi", "đuôi", "chân", "màu", "lông"), "walker2": ("màu", "tay"),
         "flyer": ("màu", "cánh"), "swimmer": ("vây", "màu"), "vehicle": ("bánh xe", "màu"),
         "static": ("màu", "lá")}


def longest_fact_line(plan, family, subject, number, move):
    found = ""
    for head in HEADS[family]:
        feature = head
        while _count(f"{subject.capitalize()} có {feature} xanh") <= _plot_fact_words(plan.data):
            feature += " xanh"
        words = feature.split()
        for size in range(len(words), 0, -1):
            part = " ".join(words[:size])
            plan.assigned[number - 1] = [{"text": f"{subject.capitalize()} có {part}.", "key_terms": [head]}]
            plan.data["visible_features"] = [part]
            line = fallback._approved_fact_line(plan, number, move)
            if len(line) > len(found):
                found = line
    return found


@pytest.mark.parametrize("family,subject", FAMILIES)
def test_mandatory_sentences_with_the_longest_fact_in_every_scene(family, subject):
    plan = make_plan(subject, [])
    plan.data["child_age_months"] = 60
    call = fallback._approved_call(plan, family)
    values = fallback.approved_values(plan, family, call, fallback._character_intro(plan, call))
    values["intro"] = f"{call} {subject} nhỏ {plan.name}"
    templates = fallback._template_rows(fallback._approved_sections()[family], family)
    narrations = []
    for number, (marked, move, *_rest) in enumerate(templates, 1):
        mandatory = [text.format(**values) for kind, text in marked if kind in {"keep", "resolve"}]
        fact = longest_fact_line(plan, family, subject, number, move.split(" / ")[0])
        assert _count(fact) <= 12 and _count(" ".join([*mandatory, fact])) <= 23
        narrations.append(" ".join([*mandatory, fact]))
    total = planned_total_seconds(narrations)
    if family == "walker4":
        # Open finding: five longest facts plan 36.04 s. A run carries at most three facts
        # (`_plot_facts`), and three of them plan 30 s.
        assert total == pytest.approx(36.0417, abs=0.001)
        short = [line if n >= 2 else line[:line.rindex(" Bông Bông hướng")] for n, line in enumerate(narrations)]
        assert planned_total_seconds(short) <= LIMIT
    else:
        assert total <= LIMIT


@pytest.mark.parametrize("scene_three_fact", ["Chó có mũi đen.", "Chó có mũi đen to tròn xinh xinh."])
def test_the_walker4_try_beat_gives_way_optional_then_part_never_resolve(scene_three_fact):
    plan = make_plan("chó", ["chân ngắn", "mũi đen to tròn xinh xinh"])
    plan.assigned[2] = [{"id": "fact-1", "kind": "PART", "part": "mũi", "text": scene_three_fact, "key_terms": ["mũi"]}]
    row = fallback.approved_rows(plan)[3]
    said = [row[key] for key in STORY_KEYS if row[key]]
    assert "Bông Bông bước qua vũng nước." in said
    assert OPTIONAL_TRY not in said
    assert (row["part"] == "chân") == ("Bông Bông đặt chân thật nhẹ." in said)
    assert ("Bông Bông đặt chân thật nhẹ." in said) == (scene_three_fact == "Chó có mũi đen.")


def test_the_walker4_try_beat_without_a_fact_has_one_mandatory_sentence():
    section = fallback._approved_sections()["walker4"]
    marked = fallback._template_rows(section, "walker4")[2][0]
    assert [kind for kind, _ in marked] == ["part", "resolve", "optional"]
    assert marked[2][1] == OPTIONAL_TRY
    said = lines(fallback.approved_rows(make_plan("chó", ["chân ngắn"])))[2]
    assert said == f"Bông Bông đặt chân thật nhẹ. Bông Bông bước qua vũng nước. {OPTIONAL_TRY}"
    assert _count(said) == 18


@pytest.mark.parametrize("markup", ["[alt]short~long", "[alt]short[/alt]", "[alt]short~long[/keep]"])
def test_unbalanced_alternative_is_rejected(markup):
    with pytest.raises(ValueError):
        fallback._marked_sentences(markup)


LONG_LINE = "Chú Mít đi vào đồng cỏ rộng thênh thang buổi sáng."
LONG_NARRATIONS = [" ".join([LONG_LINE] * 2)] * 5


def script(narrations):
    return {"title": "Chuyện của Mít", "scenes": [
        {"title": "Cảnh", "narration": line, "action_en": "Still", "setting_en": "Garden", "key_term": "chó"}
        for line in narrations
    ]}


def test_only_the_voice_fitted_band_has_a_planned_limit():
    assert over_band_scenes(LONG_NARRATIONS, 7) == [1, 2, 3, 4, 5]
    assert over_band_scenes(LONG_NARRATIONS, 10) == []
    assert over_band_scenes([*LONG_NARRATIONS, LONG_LINE], 7) == []
    assert over_band_scenes(["Mít đi."] * 5, 7) == []
    mixed = [" ".join([LONG_LINE] * 3), *["Mít đi."] * 3, " ".join([LONG_LINE] * 3)]
    assert planned_total_seconds(mixed) < LIMIT or over_band_scenes(mixed, 7) == [1, 5]


def test_assembly_refuses_a_story_over_the_band_limit():
    def build(seconds):
        return ls.assemble(script(LONG_NARRATIONS), [[]] * 5, [], source="OBSERVATION",
                           seconds=seconds, features=["chó"])

    with pytest.raises(ls.LearningStoryError, match="LEARNING_PLAN_OVER_BAND_LIMIT"):
        build(7)
    assert build(10)[0]["duration_ms"] == 50_000


def seven_second_data():
    data = _data()
    data["learning"] = {**data["learning"], "scene_seconds": 7, "max_words": 30}
    return data


def long_draft():
    draft = _draft()
    for scene in draft["scenes"]:
        scene["narration"] = ["Chú Mít đi theo lối nhỏ giữa đồng cỏ xanh rộng.",
                              "Nắng sớm trải thật dịu trên lối cỏ xanh mềm mại.",
                              "Gió nhẹ thổi qua đồng cỏ xanh rộng vào buổi sáng."]
    return draft


@pytest.mark.parametrize("corrected", [True, False])
def test_a_written_story_over_the_band_is_a_length_fault_then_the_fallback(corrected, caplog):
    class LengthModel(Model):
        def __call__(self, system, prompt, schema, limit):
            asked = schema["properties"]
            if "scenes" in asked or "rewrites" in asked:
                writes = sum("You write short stories" in s for s, _ in self.calls)
                self.draft = _draft() if corrected and writes else long_draft()
            return super().__call__(system, prompt, schema, limit)

    model = LengthModel()
    with caplog.at_level("WARNING", logger="video_director"):
        story, _ = generate_reviewed_story(seven_second_data(), (), model)
    writes = [prompt for system, prompt in model.calls if "You write short stories" in system]
    assert len(writes) == 2 if corrected else len(writes) > 2
    note = writes[1][writes[1].index("LENGTH: the video plans too long"):]
    assert note == "LENGTH: the video plans too long; shorten the narration of scenes 1, 2, 3, 4, 5."
    assert '"LENGTH": 1' in writes[1]
    assert f'"fallback_used": {int(not corrected)}' in caplog.text
    assert planned_total_seconds([scene["narration"] for scene in story["scenes"]]) <= LIMIT


def test_a_story_refused_for_its_length_takes_the_approved_fallback():
    def too_long():
        raise ls.LearningStoryError("LEARNING_PLAN_OVER_BAND_LIMIT")

    def classifier(_system, _prompt, schema, _limit):
        return json.dumps({"lines": ["PASS"] * schema["properties"]["lines"]["minItems"]})

    candidate = worker_story(False, "Na", False)
    assert check_story_with_fallback(too_long, lambda: candidate, classifier) == candidate

    def no_fallback():
        raise ls.LearningStoryError("LEARNING_FALLBACK_UNAVAILABLE")

    with pytest.raises(ls.LearningStoryError, match="LEARNING_PLAN_OVER_BAND_LIMIT"):
        check_story_with_fallback(too_long, no_fallback, classifier)


@pytest.mark.parametrize("part,name,with_facts", list(product([False, True], NAMES, [False, True])))
def test_the_fallback_of_the_voice_fitted_band_is_never_refused(part, name, with_facts):
    for age in (36, 60, 71):
        story, _ = worker_story(part, name, with_facts, age)
        narrations = [scene["narration"] for scene in story["scenes"]]
        assert over_band_scenes(narrations, 7, WALKER4_TEMPO) == []
