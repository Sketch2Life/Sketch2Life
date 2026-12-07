"""Exercise the writer, quality review, and safety checks through the stored story contract."""

import json
import re
import sys
from pathlib import Path

import pytest

MODAL = Path(__file__).resolve().parents[1]
if str(MODAL) not in sys.path:
    sys.path.insert(0, str(MODAL))


def _data(**changes):
    return {
        "role": "PARENT", "confirmed_subject": "chó", "visible_features": [],
        "adult_confirmed_idea": "Chó tên là Mít muốn đến bãi cỏ.",
        "child_age_months": 60,
        "learning": {
            "plot": True, "scene_count": 5, "scene_seconds": 6,
            "max_words": 30, "fact_source": "OBSERVATION", "fact_count": 0, "facts": [],
        },
        **changes,
    }


def _draft():
    return {"scenes": [
        {"beat": beat, "narration": list(lines), "action": action, "part": None, "props": [],
         "place": "A wide green meadow with soft grass and a path."}
        for beat, action, lines in (
            ("wish", "enter", ("Chú Mít đi vào đồng cỏ.", "Nắng sớm trải trên lối nhỏ.")),
            ("obstacle", "stay", ("Mít dừng bên một vệt nắng.", "Gió thổi qua đồng cỏ.")),
            ("try", "cross", ("Chú Mít men theo lối nhỏ.", "Ngọn cỏ xanh đung đưa bên chú chó.")),
            ("success", "go_to", ("Mít đến một khoảnh cỏ mềm.", "Ánh nắng chiếu thật ấm.")),
            ("ending", "stay", ("Chú Mít đứng yên ngắm cỏ.", "Gió dịu dần vào buổi chiều.")),
        )
    ]}


def _sheet(draft):
    """The screen a fake model plans: the staging of its draft, in catalogue codes."""

    from story_writer.kinds import approved_place_code

    return {"sheet": [{
        "beat": scene["beat"], "place": approved_place_code(scene["place"]) or scene["place"],
        "props": scene["props"], "action": scene["action"], "part": scene["part"],
    } for scene in draft["scenes"]]}


class Model:
    def __init__(self, *, draft=None, review=None, verdicts=()):
        self.draft = draft or _draft()
        self.review = review or {"verdict": "pass"}
        self.verdicts = iter(verdicts)
        self.calls = []

    def __call__(self, system, prompt, schema, _):
        self.calls.append((system, prompt))
        asked = schema["properties"]
        if "sheet" in asked:
            return json.dumps(_sheet(self.draft))
        if "scenes" in asked:
            return json.dumps(self.draft)
        if "rewrites" in asked:
            numbers = asked["rewrites"]["items"]["properties"]["scene"]["enum"]
            return json.dumps({"rewrites": [
                {"scene": n, "narration": self.draft["scenes"][n - 1]["narration"]} for n in numbers
            ]})
        if "lines" in asked:
            verdict = next(self.verdicts, "PASS")
            return json.dumps({"lines": ["C2" if verdict == "UNSAFE" else verdict] * asked["lines"]["minItems"]})
        # The thing lister. ``review={"verdict": "fallback"}`` stands for an unreadable list, which
        # ends the model story at once.
        return json.dumps({"things": []} if self.review == {"verdict": "pass"} else self.review)


def test_writer_and_reviewer_preserve_backend_contract(caplog):
    from story_writer.pipeline import generate_reviewed_story

    model = Model()
    with caplog.at_level("INFO", logger="video_director"):
        story, learning = generate_reviewed_story(_data(), (), model)
    assert story["schema_version"] == "sketch2life.story-revision.v1"
    assert [row["scene_index"] for row in story["scenes"]] == [1, 2, 3, 4, 5]
    assert all(row["narration"].count(".") == 2 for row in story["scenes"])
    assert [row["stage"]["move"] for row in learning["scenes"]] == ["enter", "stay", "cross", "go_to", "stay"]
    assert all(row["direction"]["background_en"].startswith("A wide") for row in learning["scenes"])
    assert [system.splitlines()[0] for system, _ in model.calls] == [
        "You plan the screen of a 5-scene animated video of a child's drawing. You write no story text.",
        "You write short stories in Vietnamese for children aged 3-5. The story is narrated over a",
        "You are a safety checker for narration in a Vietnamese video app for children aged 3-8.",
        "You read a Vietnamese children's story. You do not judge it and you do not rewrite it.",
        "You are a safety checker for narration in a Vietnamese video app for children aged 3-8.",
    ]
    shown = [row.split("| ", 1)[1] for row in model.calls[-1][1].split("\n")]
    assert story["title"] in shown
    assert all(fact["text"] in shown for fact in learning["facts"])
    assert all(scene["title"] in shown for scene in story["scenes"])
    assert caplog.text.count("story_run_report") == 1
    assert "story_safety_v2" in caplog.text
    assert "Nắng sớm" not in caplog.text


def test_writer_normalizes_the_first_and_later_name_mentions():
    from story_writer.pipeline import generate_reviewed_story

    draft = _draft()
    draft["scenes"][0]["narration"][0] = "Mít đi vào đồng cỏ."
    draft["scenes"][4]["narration"][0] = "Chú chó Mít đứng yên ngắm cỏ."
    model = Model(draft=draft)
    story, _ = generate_reviewed_story(_data(), (), model)
    assert 'FIRST_MENTION: "Chú chó Mít"' in model.calls[0][1]
    assert story["scenes"][0]["narration"].startswith("Chú chó Mít đi vào")
    assert story["scenes"][4]["narration"].startswith("Mít đứng yên")
    assert sum(bool(re.search(r"\bchó\b", scene["narration"].lower())) for scene in story["scenes"]) == 2
    # Nothing is inserted between commas to repeat the kind word.
    assert not any("chú chó, " in scene["narration"] or "Mít, chú chó" in scene["narration"]
                   for scene in story["scenes"])
    # The kind word never opens a later sentence: the name stays the subject.
    assert not any(re.match(r"chó\b", line.lower())
                   for scene in story["scenes"][1:] for line in scene["narration"].split(". "))


@pytest.mark.parametrize("direction", [None, "   "])
def test_empty_teacher_direction_uses_adult_idea_and_reports_warning(direction, caplog):
    from story_writer.pipeline import generate_reviewed_story

    model = Model()
    with caplog.at_level("INFO", logger="video_director"):
        generate_reviewed_story(_data(role="TEACHER", lesson_direction=direction), (), model)

    message = model.calls[0][1]
    assert "FLOW: teacher" in message
    assert "Chó tên là Mít muốn đến bãi cỏ." in message
    assert "LESSON_NOT_FOLLOWED" in caplog.text


def test_language_fault_is_dropped_and_the_rewrite_is_safety_checked_again(caplog):
    from story_writer.pipeline import generate_reviewed_story

    draft = _draft()
    draft["scenes"][1]["narration"][1] = "Chú Mít tới park."

    class RewriteModel(Model):
        def __call__(self, system, prompt, schema, limit):
            if "rewrites" in schema["properties"]:
                self.calls.append((system, prompt))
                return json.dumps({"rewrites": [
                    {"scene": 2, "narration": ["Mít dừng bên một vệt nắng.", "Một làn gió nhẹ lướt qua."]},
                ]})
            return super().__call__(system, prompt, schema, limit)

    model = RewriteModel(draft=draft)
    with caplog.at_level("INFO", logger="video_director"):
        story, _ = generate_reviewed_story(_data(), (), model)

    assert "park" not in json.dumps(story["scenes"], ensure_ascii=False)
    assert "Một làn gió nhẹ lướt qua." in story["scenes"][1]["narration"]
    checked = [prompt for system, prompt in model.calls if "You are a safety checker" in system]
    assert len(checked) == 3
    assert "Một làn gió nhẹ lướt qua." in checked[-1]
    assert "LANGUAGE" in caplog.text


def test_a_scene_with_one_sentence_uses_a_checked_fallback():
    from story_writer.pipeline import generate_reviewed_story

    draft = _draft()
    draft["scenes"][0]["narration"].pop()
    model = Model(draft=draft)
    story, block = generate_reviewed_story(_data(), (), model)
    assert story["scenes"][0]["narration"].startswith("Chú chó Mít muốn tìm một bông hoa.")
    assert block["scene_sources"][0] == "TEMPLATE"


def test_an_unsafe_rewrite_is_replaced_by_a_checked_fallback():
    from story_writer.pipeline import generate_reviewed_story

    draft = _draft()
    draft["scenes"][0]["narration"].pop()
    model = Model(draft=draft, verdicts=["PASS", "UNSAFE", "PASS"])
    story, block = generate_reviewed_story(_data(), (), model)
    assert story["scenes"][0]["narration"].startswith("Chú chó Mít muốn tìm một bông hoa.")
    assert block["script_source"] == "TEMPLATE"
    assert sum("You are a safety checker" in system for system, _ in model.calls) == 3


@pytest.mark.parametrize("role", ["TEACHER", "PARENT"])
@pytest.mark.parametrize("direction", [None, "Chú chó chạy chơi vui vẻ trong vườn hoa."])
def test_fallback_with_observed_fact(role, direction):
    from story_writer.pipeline import generate_reviewed_story

    fact = {"id": "observed-1", "kind": "PART", "part": "đuôi",
            "text": "Chó có đuôi.", "key_terms": ["đuôi"]}
    data = _data(role=role, lesson_direction=direction, visible_features=["đuôi"],
                 adult_confirmed_idea="Chú chó chạy chơi vui vẻ trong vườn hoa.")
    data["learning"]["fact_count"] = 1
    story, _ = generate_reviewed_story(data, [fact], Model(review={"verdict": "fallback"}))
    assert len(story["scenes"]) == 5
    assert any("đuôi" in scene["narration"] for scene in story["scenes"])


def test_fallback_failure_logs_only_reason_code(monkeypatch, caplog):
    from learning_story import LearningStoryError
    from story_writer.pipeline import generate_reviewed_story

    def fail(*args, **kwargs):
        raise LearningStoryError("private story text")

    monkeypatch.setattr("story_writer.pipeline.safety_fallback", fail)
    with pytest.raises(LearningStoryError), caplog.at_level("WARNING", logger="video_director"):
        generate_reviewed_story(_data(), (), Model(review={"verdict": "fallback"}))
    assert "story_fallback_failed reason_code=LEARNING_UNCLASSIFIED_ERROR" in caplog.text
    assert "private story text" not in caplog.text


@pytest.mark.parametrize(('subject', 'features'), [
    ('ch\u00f3', ['b\u1ed1n ch\u00e2n', '\u0111u\u00f4i cong', 'tai to']),
    ('chim', ['c\u00e1nh r\u1ed9ng', 'ch\u00e2n nh\u1ecf', 'm\u1ecf v\u00e0ng']),
    ('c\u00e1', ['v\u00e2y xanh', '\u0111u\u00f4i cong', 'm\u1eaft to']),
])
def test_fallback_young_band_passes_backend(subject, features):
    from sketch2life.application.services.story_output import (
        check_learning_script,
        normalize_story_output,
    )
    from story_writer.pipeline import safety_fallback
    from story_writer.plan import _observed_facts

    facts = _observed_facts(subject, features)
    request = {'plot': True, 'scene_count': 5, 'scene_seconds': 7, 'max_words': 23,
               'fact_source': 'OBSERVATION', 'fact_count': 5, 'facts': facts}
    data = _data(role='TEACHER', confirmed_subject=subject, visible_features=features,
                 adult_confirmed_idea='Ch\u00fa ch\u00f3 ch\u1ea1y ch\u01a1i vui v\u1ebb trong v\u01b0\u1eddn hoa.', learning=request)
    story, learning = safety_fallback(data, facts=facts)
    normalized, _ = normalize_story_output(story, confirmed_subject=subject)
    check_learning_script(normalized, learning, request=request, subject=subject)


def test_compact_fallback_respects_sentence_limit():
    from story_writer.fallback import _fallback_fact
    from story_writer.plan import _make_plot_plan, _observed_facts

    features = ['b\u1ed1n ch\u00e2n', '\u0111u\u00f4i cong', 'tai to']
    facts = _observed_facts('ch\u00f3', features)
    data = _data(visible_features=features)
    data['learning'].update(scene_seconds=7, max_words=23, fact_count=5, facts=facts)
    plan = _make_plot_plan(data, facts, name_syllables=3)
    line = _fallback_fact(plan, 2, f'{plan.name} d\u1eebng l\u1ea1i v\u00e0 nh\u00ecn quanh.', 'stay', sentence_limit=12)
    assert len(line.split()) <= 12
    assert all(term in line for term in plan.assigned[1][0]['key_terms'])


@pytest.mark.parametrize("subject", ["chó", "mèo", "chim", "ô tô", "bé gái", "cá", "bông hoa", "nhà"])
@pytest.mark.parametrize("role", ["TEACHER", "PARENT"])
@pytest.mark.parametrize("direction", [None, "Một ngày yên vui."])
def test_fallback_supported_families_through_worker(subject, role, direction):
    from story_writer.pipeline import generate_reviewed_story

    data = _data(confirmed_subject=subject, role=role, lesson_direction=direction,
                 adult_confirmed_idea=f"{subject} ở trong một nơi yên vui.")
    story, block = generate_reviewed_story(data, (), Model(review={"verdict": "fallback"}))
    assert len(story["scenes"]) == len(block["scenes"]) == 5


def test_writer_is_told_how_props_interact_with_background():
    from story_writer.pipeline import generate_reviewed_story

    model = Model()
    generate_reviewed_story(_data(), (), model)
    assert "Add no other thing" in model.calls[1][0]
    assert "Only listed\n  props are drawn" in model.calls[0][0]


def test_writer_context_lists_validator_accepted_parts_and_action_limits():
    from story_writer.draft_adapter import writer_context
    from story_writer.plan import _make_plot_plan

    plan = _make_plot_plan(_data(visible_features=['tai cụp', 'mũi đen', 'đuôi cong']), (), name_syllables=3)
    context = writer_context(plan, teacher=False)
    assert 'ALLOWED_PARTS: ["caudal fin", "ear", "ears", "nose", "tail", "tails"]' in context
    assert 'PICTURE_ACTION' in context and 'sitting' in context and 'licking' in context


def test_fault_feedback_reaches_the_rewrite_of_the_failing_scenes_and_it_passes(caplog):
    from story_writer.pipeline import generate_reviewed_story

    bad = _draft()
    bad['scenes'][0]['narration'][0] = 'Chú Mít ngồi bên con mèo.'
    bad['scenes'][1]['narration'][0] = 'M\u1ed9t con m\u00e8o \u0111i ngang.'
    bad['scenes'][3]['narration'][0] = bad['scenes'][2]['narration'][0]

    corrected = _draft()
    corrected['scenes'][1]['narration'][1] = 'Ch\u00fa M\u00edt c\u00f3 \u0111u\u00f4i cong.'
    fact = {'id': 'observed-1', 'kind': 'PART', 'part': '\u0111u\u00f4i',
            'text': 'Ch\u00f3 c\u00f3 \u0111u\u00f4i cong.', 'key_terms': ['\u0111u\u00f4i']}
    data = _data(visible_features=['\u0111u\u00f4i cong'])
    data['learning']['fact_count'] = 1

    class RepairModel(Model):
        def __call__(self, system, prompt, schema, limit):
            if 'rewrites' in schema['properties']:
                self.draft = corrected
            return super().__call__(system, prompt, schema, limit)

    model = RepairModel(draft=bad)
    with caplog.at_level('WARNING', logger='video_director'):
        story, learning = generate_reviewed_story(data, [fact], model)
    writer_calls = [p for s, p in model.calls if 'You write short stories' in s]
    assert len(writer_calls) == 2
    for fault in ('PICTURE_ACTION', 'PICTURE_ENTITY', 'REPEAT', 'FACT'):
        assert fault in writer_calls[1]
    assert 'REWRITE_SCENES: ' in writer_calls[1] and 'LOCKED_SCENES: ' in writer_calls[1]
    assert 'fallback_used": 0' in caplog.text
    assert learning['script_source'] == 'MODEL'
    assert story['scenes'][0]['narration'].startswith('Chú chó Mít đi vào')


def test_fault_words_are_bounded_and_exclude_user_input(caplog):
    from story_writer.pipeline import generate_reviewed_story

    draft = _draft()
    draft['scenes'][0]['narration'][0] = 'Chú Mít đến cạnh chiếc ô.'
    draft['scenes'][1]['narration'][0] = 'Đôi cánh của Mít màu hồng.'
    draft['scenes'][2]['narration'][0] = 'Chú Mít đến cạnh chiếc ô.'
    data = _data(adult_rewrite_hint='cánh', adult_confirmed_idea='Chó tên là Mít muốn đi chơi.')
    with caplog.at_level('WARNING', logger='video_director'):
        generate_reviewed_story(data, (), Model(draft=draft))
    events = [json.loads(r.getMessage().split(' ', 1)[1]) for r in caplog.records
              if r.getMessage().startswith('story_fault_words ')]
    assert events and events[0]['attempt'] == 1 and events[0]['phase'] == 'draft'
    assert events[0]['faults']['OBJECT_NOT_IN_SCENE']['chiếc ô'] == 2
    assert 'cánh' not in json.dumps(events, ensure_ascii=False)
    assert 'Mít' not in json.dumps(events, ensure_ascii=False)
    assert len(events) <= 5
    for event in events:
        for words in event['faults'].values():
            assert len(words) <= 20
            for word, count in words.items():
                assert word == word.lower() and len(word) <= 24 and len(word.split()) <= 3
                assert not any(c in word for c in '.!?') and count > 0


@pytest.mark.parametrize(("role", "idea", "subject", "line"), [
    ("TEACHER", "Ch\u00fa ch\u00f3 ch\u1ea1y ch\u01a1i vui v\u1ebb trong v\u01b0\u1eddn hoa.", "ch\u00f3", "Ch\u00f3 \u0111\u1ebfn v\u01b0\u1eddn hoa."),
    ("PARENT", "Ch\u00fa ch\u00f3 ch\u01a1i \u1edf v\u01b0\u1eddn hoa.", "ch\u00f3", "Ch\u00f3 \u0111\u1ebfn v\u01b0\u1eddn hoa."),
    ("TEACHER", "C\u00e1 b\u01a1i trong bi\u1ec3n.", "c\u00e1", "C\u00e1 \u1edf bi\u1ec3n."),
])
def test_confirmed_idea_objects_do_not_change_the_place(role, idea, subject, line):
    from story_writer.draft_adapter import adapt_draft
    from story_writer.kinds import PLACE_EXAMPLES
    from story_writer.plan import _make_plot_plan

    plan = _make_plot_plan(_data(role=role, confirmed_subject=subject, adult_confirmed_idea=idea), (), name_syllables=3)
    draft = _draft()["scenes"]
    draft[0]["narration"][0] = line
    rows, faults = adapt_draft(plan, draft)
    # The wish scene may name the goal; nothing is written into the background to excuse a word.
    assert faults["OBJECT_NOT_IN_SCENE"] == 0
    assert rows[1]["background_en"] == PLACE_EXAMPLES["meadow"]


def test_hidden_fault_counts_do_not_expose_input(caplog):
    from story_writer.pipeline import generate_reviewed_story

    draft = _draft()
    draft["scenes"][0]["narration"][0] = "Ch\u00fa M\u00edt \u0111\u1ebfn c\u1ea1nh chi\u1ebfc \u00f4."
    data = _data(adult_rewrite_hint="chi\u1ebfc \u00f4")
    with caplog.at_level("WARNING", logger="video_director"):
        generate_reviewed_story(data, (), Model(draft=draft))
    event = next(json.loads(r.getMessage().split(" ", 1)[1]) for r in caplog.records
                 if r.getMessage().startswith("story_fault_words "))
    assert event["hidden"]["OBJECT_NOT_IN_SCENE"] == 1
    assert event["from_input"]["OBJECT_NOT_IN_SCENE"] == 1
    assert "chi\u1ebfc \u00f4" not in json.dumps(event, ensure_ascii=False)


def test_idea_flower_passes_fake_writer_without_fallback(caplog):
    from story_writer.pipeline import generate_reviewed_story

    draft = _draft()
    draft["scenes"][0]["narration"][0] = "Ch\u00fa M\u00edt \u0111\u1ebfn b\u00ean b\u00f4ng hoa."
    data = _data(role="TEACHER", adult_confirmed_idea="Ch\u00f3 t\u00ean l\u00e0 M\u00edt ch\u01a1i trong v\u01b0\u1eddn c\u00f3 b\u00f4ng hoa.")
    with caplog.at_level("INFO", logger="video_director"):
        _, block = generate_reviewed_story(data, (), Model(draft=draft))
    assert 'fallback_used": 0' in caplog.text
    assert "flower" not in block["scenes"][0]["direction"]["background_en"]


def test_background_props_and_assigned_fact_pass_fake_teacher_story(caplog):
    from story_writer.pipeline import generate_reviewed_story

    draft = _draft()
    draft["scenes"][1]["narration"][1] = "Ch\u00fa M\u00edt c\u00f3 \u0111u\u00f4i cong."
    fact = {"id": "observed-1", "kind": "PART", "part": "\u0111u\u00f4i",
            "text": "Ch\u00f3 c\u00f3 \u0111u\u00f4i cong.", "key_terms": ["\u0111u\u00f4i"]}
    data = _data(role="TEACHER", visible_features=["\u0111u\u00f4i cong"], lesson_direction="Ch\u00f3 \u0111i d\u1ea1o.")
    data["learning"]["fact_count"] = 1
    with caplog.at_level("WARNING", logger="video_director"):
        story, block = generate_reviewed_story(data, [fact], Model(draft=draft))
    assert 'fallback_used": 0' in caplog.text
    assert story["scenes"][0]["narration"].startswith("Ch\u00fa ch\u00f3 M\u00edt \u0111i v\u00e0o")
    assert all(not scene["direction"]["props"] for scene in block["scenes"])
    assert '"OBJECT_NOT_IN_SCENE"' not in caplog.text
    assert '"FACT"' not in caplog.text


def test_prop_trim_keeps_invalid_prop_fault():
    from story_writer.draft_adapter import adapt_draft
    from story_writer.plan import _make_plot_plan

    plan = _make_plot_plan(_data(), (), name_syllables=3)
    draft = _draft()["scenes"]
    draft[0]["props"] = ["grass", "grass", "dog"]
    _, faults = adapt_draft(plan, draft)
    assert faults["PROP_NEVER_ALLOWED"] == 1
    assert faults["OBJECT_NOT_IN_SCENE"] == 0
    plan.data = {**plan.data, "adult_confirmed_idea": "ball box book umbrella"}
    draft[0]["props"] = ["ball", "box", "book", "umbrella"]
    rows, faults = adapt_draft(plan, draft)
    # Only the approved codes are drawn, whatever the adult idea names.
    assert faults["PROP_NOT_APPROVED"] == 3
    assert [prop["name_en"] for prop in rows[1]["props"]] == ["ball"]


def test_dog_prompt_names_allowed_narration_verbs():
    from story_writer.draft_adapter import writer_context
    from story_writer.plan import _make_plot_plan

    context = writer_context(_make_plot_plan(_data(), (), name_syllables=3), teacher=False)
    assert "\u0111i b\u1ed9" in context and "v\u1eaby \u0111u\u00f4i" in context
    assert "sniffing" in context


def test_missing_fact_feedback_names_scene_and_key_term():
    from story_writer.pipeline import generate_reviewed_story

    fact = {"id": "observed-1", "kind": "PART", "part": "\u0111u\u00f4i",
            "text": "Ch\u00f3 c\u00f3 \u0111u\u00f4i cong.", "key_terms": ["\u0111u\u00f4i"]}
    data = _data(role="TEACHER", visible_features=["\u0111u\u00f4i cong"])
    data["learning"]["fact_count"] = 1
    model = Model()
    generate_reviewed_story(data, [fact], model)
    expected = 'MISSING_FACT_TERMS: [{"scene": 2, "key_terms": ["\u0111u\u00f4i"]}]'
    assert expected in [prompt for system, prompt in model.calls if "You write short stories" in system][1]


def test_unsupported_paintable_prop_is_a_fault():
    from story_writer.draft_adapter import adapt_draft
    from story_writer.plan import _make_plot_plan

    plan = _make_plot_plan(_data(), (), name_syllables=3)
    draft = _draft()["scenes"]
    draft[0]["props"] = ["umbrella"]
    _, faults = adapt_draft(plan, draft)
    assert faults["PROP_NOT_APPROVED"] == 1


def test_model_teacher_story_passes_backend_validators(caplog):
    from sketch2life.application.services.story_output import normalize_story_output
    from sketch2life.application.video_pipeline.story_timeline import check_line_text
    from sketch2life.domain.learning_script import check_learning_script
    from sketch2life.infrastructure.knowledge.learning_request import (
        build_learning_request,
    )
    from story_writer.pipeline import generate_reviewed_story

    features = ["tai c\u1ee5p", "m\u0169i \u0111en", "\u0111u\u00f4i cong l\u00ean"]
    request = build_learning_request(context={"age_months": 60}, subject="ch\u00f3", visible_features=features, lesson_notes=None, enabled=True, pipeline=True)
    data = _data(role="TEACHER", adult_confirmed_idea="Ch\u00fa ch\u00f3 ch\u1ea1y ch\u01a1i vui v\u1ebb trong v\u01b0\u1eddn hoa.", visible_features=features)
    data["learning"] = {**request, "fact_source": "OBSERVATION"}
    fact = {"id": "observed-1", "kind": "PART", "part": "\u0111u\u00f4i", "text": "Ch\u00f3 c\u00f3 \u0111u\u00f4i cong.", "key_terms": ["\u0111u\u00f4i"]}
    draft = _draft()
    draft["scenes"][1]["narration"][1] = "Ch\u00fa M\u00edt c\u00f3 \u0111u\u00f4i cong."
    draft["scenes"][0]["part"] = "ears"
    draft["scenes"][1]["part"] = "tail"
    draft["scenes"][2]["part"] = "nose"
    from story_writer.plan import _make_plot_plan
    name = _make_plot_plan(data, [fact], name_syllables=3).name
    for scene in draft["scenes"]:
        scene["narration"] = [line.replace("M\u00edt", name) for line in scene["narration"]]
    with caplog.at_level("INFO", logger="video_director"):
        story, learning = generate_reviewed_story(data, [fact], Model(draft=draft))
    assert 'fallback_used": 0' in caplog.text
    normalized, _ = normalize_story_output(story, confirmed_subject="ch\u00f3")
    check_learning_script(normalized, learning, request=request, subject="ch\u00f3")
    for scene in normalized["scenes"]:
        check_line_text(scene["narration"])
    from sketch2life.application.video_pipeline.learning_timeline import (
        learning_profile,
    )
    from sketch2life.application.video_pipeline.timeline_planner import assign_timing

    profile = learning_profile(60)
    assert request["scene_seconds"] == 7
    timed = assign_timing(profile, {"title": normalized["title"], "scenes": [
        {"narration": scene["narration"], "dialogue": []} for scene in normalized["scenes"]
    ]})
    assert timed["scenes"][-1]["end_ms"] == 35_000


def test_scene_part_fault_words_and_protected_input(caplog):
    from story_writer.pipeline import generate_reviewed_story

    draft = _draft()
    draft['scenes'][0]['narration'][1] = 'Mít có đôi tai.'
    draft['scenes'][1]['narration'][1] = 'Mít có đôi cánh.'
    data = _data(adult_rewrite_hint='cánh')
    with caplog.at_level('WARNING', logger='video_director'):
        generate_reviewed_story(data, (), Model(draft=draft))
    event = next(json.loads(r.getMessage().split(' ', 1)[1]) for r in caplog.records
                 if r.getMessage().startswith('story_fault_words '))
    assert event['faults']['UNKNOWN_PART']['tai'] == 1
    assert 'cánh' not in json.dumps(event, ensure_ascii=False)
    assert event['hidden']['UNKNOWN_PART'] == 1


@pytest.mark.parametrize(('feature', 'part'), [
    ('tai cụp', 'ears'), ('mũi đen', 'nose'), ('đuôi cong lên', 'tail'),
    ('bàn chân nhỏ', 'paws'), ('lông vàng', 'fur'), ('ears', 'ears'),
])
def test_visible_dog_part_is_accepted(feature, part):
    from story_writer.draft_adapter import adapt_draft, writer_context
    from story_writer.plan import _make_plot_plan

    plan = _make_plot_plan(_data(visible_features=[feature]), (), name_syllables=3)
    draft = _draft()['scenes']
    draft[0]['part'] = part
    assert f'"{part}"' in writer_context(plan, teacher=False).splitlines()[0]
    assert adapt_draft(plan, draft)[1]['UNKNOWN_PART'] == 0


def test_unseen_part_is_rejected_and_scene_part_guidance_is_concrete():
    from story_writer.draft_adapter import adapt_draft, writer_context
    from story_writer.plan import _make_plot_plan

    plan = _make_plot_plan(_data(visible_features=['tai cụp', 'mũi đen', 'đuôi cong lên']), (), name_syllables=3)
    draft = _draft()['scenes']
    draft[0]['part'] = 'paws'
    assert adapt_draft(plan, draft)[1]['UNKNOWN_PART'] == 1
    context = writer_context(plan, teacher=True)
    assert '"ears"' in context and '"nose"' in context and '"tail"' in context
    assert 'part is not mentioned in the scene' in context
    assert 'ngửi' in context and 'liếm' in context


def test_sniffing_is_an_existing_picture_action():
    from story_writer.checks import _picture_action

    assert _picture_action("Chú chó ngửi bông hoa.", {})


def test_fallback_report_includes_safe_reason_and_sorted_fault_counts(caplog):
    from story_writer.pipeline import generate_reviewed_story

    draft = _draft()
    draft["scenes"][0]["narration"][1] = "Mít ngồi trên lối nhỏ."
    with caplog.at_level("WARNING", logger="video_director"):
        generate_reviewed_story(_data(), (), Model(draft=draft, review={"verdict": "fallback"}))
    report = next(json.loads(record.getMessage().split(" ", 1)[1]) for record in caplog.records
                  if record.getMessage().startswith("story_run_report "))
    assert report["fallback_reason"] == {
        "code": "LEARNING_SCRIPT_INVALID", "faults": {"LISTER_UNREADABLE": 1, "PICTURE_ACTION": 1},
    }
    assert report["script_source"] == "TEMPLATE" and report["scene_sources"] == ["TEMPLATE"] * 5


def test_writer_prompt_has_concrete_grounding_and_fact_guidance():
    from story_writer.pipeline import generate_reviewed_story

    model = Model()
    generate_reviewed_story(_data(), (), model)
    assert 'exactly one code from APPROVED_PLACES' in model.calls[0][0]
    system, context = model.calls[1]
    assert 'vũng nước' in context  # from PROP_WORDS, not from a fixed example sentence
    assert 'vũng nước' not in system
    assert 'SCENE_SHEET: ' in context
    assert 'Never write standalone lists' in system
    assert 'Add no other thing' in system
    assert 'ng\u1eedi' in context


def test_writer_is_asked_for_three_sentences_when_limits_allow():
    from story_writer.pipeline import generate_reviewed_story

    model = Model()
    generate_reviewed_story(_data(), (), model)
    assert "Prefer three sentences" in model.calls[1][0]


@pytest.mark.parametrize("fixture", ["round6-real-understanding", "round7c-alternate-understanding"])
def test_real_observation_fallback_replays_worker_and_backend(fixture, caplog):
    from learning_story import scene_seconds_for
    from sketch2life.application.services.story_knowledge import observation_facts
    from sketch2life.application.services.story_output import normalize_story_output
    from sketch2life.domain.learning_script import check_learning_script
    from sketch2life.infrastructure.knowledge.learning_request import (
        build_learning_request,
    )
    from story_writer.checks import _near_duplicate
    from story_writer.pipeline import generate_reviewed_story

    drawing = json.loads((MODAL / f"tests/fixtures/{fixture}.json").read_text(encoding="utf-8"))
    features = drawing["main_subject"]["visible_features"]
    subject = drawing["main_subject"]["label"]
    request = build_learning_request(context={"age_months": 60}, subject=subject, visible_features=features,
                                     lesson_notes=None, enabled=True, pipeline=True)
    facts = observation_facts(subject, features, count=request["fact_count"])
    request = {**request, "facts": facts, "fact_count": len(facts), "fact_source": "OBSERVATION"}
    data = _data(role="TEACHER", confirmed_subject=subject, visible_features=features,
                 adult_confirmed_idea="Chú chó tên là Na muốn tìm hoa.", learning=request)
    draft = _draft()
    for scene in draft["scenes"]:
        scene["narration"] = [line.replace("Mít", "Na") for line in scene["narration"]]
    for scene in draft["scenes"][:3]:
        scene["props"] = ["puddle"]
    model = Model(draft=draft, review={"verdict": "fallback"})
    with caplog.at_level("WARNING", logger="video_director"):
        story, learning = generate_reviewed_story(data, facts, model)
    assert '"fallback_used": 1' in caplog.text

    scenes = story["scenes"]
    plot = [scene["narration"] for scene in scenes]
    for scene, narration, beat in zip(scenes, plot, (
        "muốn tìm một bông hoa", "dừng trước vũng nước", "bước qua vũng nước",
        "đi tới bãi cỏ", "Cánh hoa rung nhẹ",
    ), strict=True):
        assert beat in narration
        assert 5000 <= scene["duration_ms"] <= 7000
        assert len(narration.split()) <= 23
        assert 2 <= narration.count(".") <= 3

    # Each scene is as long as its narration needs; the whole video stays inside 30-35 s.
    assert [scene["duration_ms"] for scene in scenes] == [
        seconds * 1000
        for seconds in scene_seconds_for(
            plot, 7, fit_voice=True, voice_tempo=learning["voice_tempo"])
    ]
    assert learning["voice_tempo"] == 0.91
    assert 30_000 <= story["duration_ms"] <= 35_000
    assert story["duration_ms"] == sum(scene["duration_ms"] for scene in scenes)

    sentences = [line for narration in plot for line in narration.rstrip(".").split(". ")]
    for index, line in enumerate(sentences):
        assert not _near_duplicate(line, sentences[:index])
    spoken = " ".join(plot)
    assert spoken.startswith("Chú chó Na ")
    mentions = re.findall(r"\b(?:(?:[Cc]hú )?(?:[Cc]hó )|[Cc]hú )?Na\b", spoken)
    assert mentions[0] == "Chú chó Na"
    assert len(mentions) > 1
    assert set(mentions[1:]) == {"Na"}
    assert sum("chó" in narration.lower().split() for narration in plot) >= 3
    assert not re.search(r"(?:thấy|nhìn|ngắm) (?:đôi |chiếc |cái )?(?:tai|mũi|đuôi|chân)", spoken, re.IGNORECASE)
    assert not any(feature in plot[0] or feature in plot[-1] for feature in features)
    assert any(f"Na khẽ động đôi {feature}." in spoken for feature in features if feature.startswith("tai"))

    original = {fact["id"]: (fact["text"], fact["key_terms"]) for fact in facts}
    assert len(learning["facts"]) == 3
    for fact in learning["facts"]:
        assert original[fact["id"]] == (fact["text"], fact["key_terms"])
        index = next(scene["scene_index"] for scene in learning["scenes"] if scene["fact_id"] == fact["id"])
        assert all(term in plot[index - 1] for term in fact["key_terms"])
    normalized, _ = normalize_story_output(story, confirmed_subject=subject)
    check_learning_script(normalized, learning, request=request, subject=subject)


@pytest.mark.parametrize(("place", "line", "fault"), [
    ("A sunny garden with green grass and a little path.", "M\u00edt \u0111\u1ee9ng y\u00ean ng\u1eafm c\u1ecf.", "PLACE_CHANGES_WITHOUT_TEXT"),
    ("A wide green meadow with soft grass and a path.", "M\u00edt \u0111i ra v\u01b0\u1eddn.", "TEXT_MOVES_BUT_PLACE_SAME"),
    ("A sunny garden with green grass and a little path.", "M\u00edt \u0111i t\u1eeb b\u00e3i c\u1ecf t\u1edbi v\u01b0\u1eddn.", None),
])
def test_place_changes_follow_the_stated_destination(place, line, fault):
    from story_writer.draft_adapter import adapt_draft
    from story_writer.plan import _make_plot_plan

    plan = _make_plot_plan(_data(), (), name_syllables=3)
    draft = _draft()["scenes"]
    draft[1]["place"] = place
    draft[1]["narration"][0] = line
    draft[1]["action"] = "cross"
    # Keep later scenes at the new place to isolate the tested transition.
    for scene in draft[2:]:
        scene["place"] = place
    _, faults = adapt_draft(plan, draft)
    assert faults["PLACE_CHANGES_WITHOUT_TEXT"] == (fault == "PLACE_CHANGES_WITHOUT_TEXT")
    assert faults["TEXT_MOVES_BUT_PLACE_SAME"] == (fault == "TEXT_MOVES_BUT_PLACE_SAME")


@pytest.mark.parametrize("verb", ["nh\u1ea3y", "ch\u1ea1m", "ng\u1eedi", "\u0111\u1ea9y"])
def test_unshowable_actions_are_rejected(verb):
    from story_writer.checks import _picture_action

    assert _picture_action(f"M\u00edt {verb} b\u00f4ng hoa.", {})


def test_a_refused_shown_story_falls_back_to_a_checked_template():
    from story_writer.pipeline import generate_reviewed_story

    model = Model(verdicts=["PASS", "UNSAFE", "PASS"])
    _, block = generate_reviewed_story(_data(), (), model)

    assert block["script_source"] == "TEMPLATE"
    assert sum("You are a safety checker" in system for system, _ in model.calls) == 3
