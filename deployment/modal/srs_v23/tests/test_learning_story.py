"""FEAT-094 phase 4: the Qwen worker writes one learning script and checks it before answering."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pytest

MODAL_DIR = Path(__file__).resolve().parents[1]
if str(MODAL_DIR) not in sys.path:
    sys.path.insert(0, str(MODAL_DIR))

import learning_story as learning

FACTS = [
    {"id": "what", "kind": "WHAT_IT_IS", "part": None, "text": "Gà là một loài chim.", "key_terms": ["loài chim"]},
    {"id": "beak", "kind": "PART", "part": "mỏ", "text": "Gà dùng mỏ để mổ thóc.", "key_terms": ["mỏ"]},
    {"id": "use", "kind": "USE", "part": None, "text": "Gà mái đẻ trứng.", "key_terms": ["trứng"]},
]
NARRATIONS = [
    "Gà Vàng là một loài chim đáng yêu. Bạn ấy sống ở sân vườn.",
    "Gà Vàng dùng chiếc mỏ nhỏ xinh. Bạn ấy mổ từng hạt thóc vàng.",
    "Buổi trưa trời nắng to quá. Gà Vàng đi tìm bóng mát dưới cây.",
    "Khi đã lớn, gà mái đẻ trứng. Những quả trứng tròn nằm trong ổ.",
    "Gà Vàng vui vẻ vẫy chiếc đuôi. Bạn ấy chào buổi chiều trong vườn.",
]


def _block(**changes: Any) -> dict[str, Any]:
    return {
        "schema_version": "sketch2life.learning-request.v1",
        "scene_count": 5,
        "scene_seconds": 10,
        "max_words": 16,
        "fact_count": 3,
        "facts": FACTS,
        "fact_source": "CARD",
        "motion_hints": ["con gà mổ thóc"],
        "setting": "sân vườn",
        "interest_tags": ["vehicles"],
        **changes,
    }


def _data(**changes: Any) -> dict[str, Any]:
    return {
        "confirmed_subject": "con gà",
        "visible_features": ["mỏ cam", "đuôi hồng"],
        "child_age_months": 48,
        "topic": "Các loài chim",
        "adult_confirmed_idea": "",
        "rewrite_instruction": None,
        "lesson_subject_learning_notes": None,
        "learning": _block(),
        **changes,
    }


def _sentences(narration: str) -> dict[str, str]:
    """The three sentence fields of a narration; missing ones stay empty."""

    parts = [part.strip() + "." for part in narration.rstrip(".").split(".")]
    if len(parts) > 3:
        parts = [parts[0], parts[1], " ".join(parts[2:])]
    parts += [""] * (3 - len(parts))
    return {f"sentence_{number}": part for number, part in enumerate(parts, start=1)}


def _script(narrations: list[str] = NARRATIONS) -> str:
    return json.dumps(
        {
            "title": "Gà Vàng trong vườn",
            "scenes": [
                {
                    "title": f"Cảnh vườn {index}",
                    **_sentences(text),
                    "key_term": "gà",
                    "action_en": "The chick pecks the ground gently.",
                    "setting_en": "A sunny farm yard with green grass.",
                }
                for index, text in enumerate(narrations, start=1)
            ],
        },
        ensure_ascii=False,
    )


class _Model:
    def __init__(self, *answers: str) -> None:
        self.answers = list(answers)
        self.prompts: list[str] = []
        self.schemas: list[dict[str, Any]] = []

    def __call__(self, system: str, prompt: str, schema: dict[str, Any], max_tokens: int) -> str:
        self.prompts.append(prompt)
        self.schemas.append(schema)
        return self.answers.pop(0)


NO_CLAIMS = json.dumps({"scenes_with_other_facts": []})


def test_the_request_block_is_checked_before_any_model_call() -> None:
    assert learning.request_valid(_block()) and learning.request_valid(_block(facts=[], fact_source="AI_DRAFT"))
    for broken in (
        _block(scene_count=4),
        _block(max_words=60),
        _block(fact_count=1),
        _block(max_words=33),
        _block(fact_count=8, facts=[], fact_source="AI_DRAFT"),
        _block(fact_source="WEB"),
        _block(facts=FACTS[:2]),
        _block(schema_version="other"),
        _block(interest_tags=["x" * 80]),
        {"scene_count": 5},
        None,
    ):
        assert not learning.request_valid(broken)


@pytest.mark.parametrize(
    "scenes, facts, expected",
    [
        # Fewer facts than telling scenes (the earlier numbers): as before.
        (5, 3, [["what"], ["p1"], [], ["use"], []]),
        (6, 4, [["what"], ["p1"], ["p2"], [], ["use"], []]),
        (7, 5, [["what"], ["p1"], ["p2"], ["p3"], [], ["use"], []]),
        # FEAT-098: more facts; one telling scene carries two of them, the last scene only repeats.
        (5, 5, [["what"], ["p1", "p2"], ["p3"], ["use"], []]),
        (6, 6, [["what"], ["p1", "p2"], ["p3"], ["p4"], ["use"], []]),
        (7, 7, [["what"], ["p1", "p2"], ["p3"], ["p4"], ["p5"], ["use"], []]),
        (7, 6, [["what"], ["p1"], ["p2"], ["p3"], ["p4"], ["use"], []]),
    ],
)
def test_the_code_decides_which_scene_tells_which_fact(scenes: int, facts: int, expected: list[Any]) -> None:
    chosen = [{"id": "what"}, *({"id": f"p{i}"} for i in range(1, facts - 1)), {"id": "use"}]

    assigned = learning.assign_facts(scenes, chosen)

    assert [[fact["id"] for fact in told] for told in assigned] == expected


def test_a_script_from_approved_facts_needs_one_writing_call_and_one_claim_check() -> None:
    model = _Model(_script(), NO_CLAIMS)

    story, block = learning.generate_learning_story(_data(), model)

    assert story["schema_version"] == "sketch2life.story-revision.v1" and story["duration_ms"] == 50_000
    assert [scene["narration"] for scene in story["scenes"]] == NARRATIONS
    assert [scene["start_ms"] for scene in story["scenes"]] == [0, 10_000, 20_000, 30_000, 40_000]
    assert story["scenes"][0]["visual_prompt"] == "The chick pecks the ground gently."
    assert story["scenes"][0]["character_anchors"] == ["mỏ cam", "đuôi hồng"]
    assert story["story"]["opening"] == NARRATIONS[0] and story["story"]["ending"] == NARRATIONS[-1]
    assert story["story"]["middle"] == " ".join(NARRATIONS[1:-1])
    assert block["fact_source"] == "CARD" and block["facts"] == FACTS
    assert [entry["fact_id"] for entry in block["scenes"]] == ["what", "beak", None, "use", None]
    assert block["scenes"][1]["part"] == "mỏ"
    assert "Gà dùng mỏ để mổ thóc." in model.prompts[0] and "16" in model.prompts[0]
    assert "sentence_3" in model.prompts[0]


def test_a_broken_rule_is_named_to_the_model_and_the_script_written_again() -> None:
    long = list(NARRATIONS)
    long[2] = " ".join(["gà"] * 25) + "."
    model = _Model(_script(long), _script(), NO_CLAIMS)

    story, _block_out = learning.generate_learning_story(_data(), model)

    assert story["scenes"][2]["narration"] == NARRATIONS[2]
    assert "LEARNING_NARRATION_TOO_LONG" in model.prompts[1] and "LEARNING" not in model.prompts[0]


def test_narration_that_leaves_the_scene_silent_is_written_again_but_never_blocks_the_last_attempt() -> None:
    thin = list(NARRATIONS)
    thin[4] = "Gà Vàng đi ngủ ngoan."
    model = _Model(_script(thin), _script(thin), _script(thin))

    story, _block_out = learning.generate_learning_story(_data(), model)

    assert story["scenes"][4]["narration"] == thin[4] and len(model.prompts) == 3
    assert "LEARNING_NARRATION_TOO_THIN" in model.prompts[1]


def test_lines_well_under_the_word_cap_are_asked_for_again() -> None:
    short = list(NARRATIONS)
    short[2] = "Buổi trưa, Gà Vàng đi tìm bóng mát dưới gốc cây."  # 11 words, about three seconds of voice
    model = _Model(_script(short), _script(), NO_CLAIMS)

    story, _block_out = learning.generate_learning_story(_data(), model)

    assert story["scenes"][2]["narration"] == NARRATIONS[2]
    assert "LEARNING_NARRATION_TOO_THIN" in model.prompts[1] and "13 to 16 syllables per scene" in model.prompts[0]


@pytest.mark.parametrize("action", ["The chick flaps its wings.", "The chick jumps up high.", "The chick spins around."])
def test_a_fast_motion_that_smears_the_drawing_is_written_again(action: str) -> None:
    fast = json.loads(_script())
    fast["scenes"][2]["action_en"] = action
    model = _Model(json.dumps(fast, ensure_ascii=False), _script(), NO_CLAIMS)

    story, _block_out = learning.generate_learning_story(_data(), model)

    assert story["scenes"][2]["visual_prompt"] == "The chick pecks the ground gently."
    assert "LEARNING_ACTION_TOO_FAST" in model.prompts[1]


def test_a_fast_motion_never_blocks_the_last_attempt() -> None:
    fast = json.loads(_script())
    fast["scenes"][2]["action_en"] = "The chick flaps its wings."
    text = json.dumps(fast, ensure_ascii=False)
    model = _Model(text, text, text, NO_CLAIMS)

    story, _block_out = learning.generate_learning_story(_data(), model)

    assert story["scenes"][2]["visual_prompt"] == "The chick flaps its wings." and len(model.prompts) == 3


def test_three_broken_scripts_end_the_job_with_the_last_rule() -> None:
    short = list(NARRATIONS)
    short[1] = "Gà đi chơi."
    model = _Model(_script(short), _script(short), _script(short))

    with pytest.raises(learning.LearningStoryError, match="LEARNING_FACT_TERM_MISSING|LEARNING_NARRATION_TOO_SHORT"):
        learning.generate_learning_story(_data(), model)

    assert len(model.prompts) == 3


def test_a_claim_outside_the_facts_is_rewritten_but_never_blocks_the_last_attempt() -> None:
    claims = json.dumps({"scenes_with_other_facts": [3]})
    model = _Model(_script(), claims, _script(), claims, _script())

    story, _block_out = learning.generate_learning_story(_data(), model)

    assert len(story["scenes"]) == 5 and len(model.prompts) == 5
    assert "LEARNING_UNLISTED_CLAIM" in model.prompts[2]


def test_without_facts_the_model_drafts_them_and_a_second_pass_drops_the_doubtful_ones() -> None:
    candidates = [
        FACTS[0],
        {"id": "wing", "kind": "PART", "part": "cánh", "text": "Cánh giúp gà bay đến mặt trăng.", "key_terms": ["cánh"]},
        FACTS[1],
        FACTS[2],
    ]
    draft = json.dumps(
        {"facts": [{k: v for k, v in fact.items() if k != "id"} for fact in candidates]}, ensure_ascii=False
    )
    review = json.dumps({"doubtful": [2]})
    model = _Model(draft, review, _script(), NO_CLAIMS)

    _story, block = learning.generate_learning_story(
        _data(learning=_block(facts=[], fact_source="AI_DRAFT")), model
    )

    assert block["fact_source"] == "AI_DRAFT"
    assert [fact["part"] for fact in block["facts"]] == [None, "mỏ", None]
    assert "con gà" in model.prompts[0]


def test_lesson_notes_are_the_only_ground_for_lesson_facts() -> None:
    draft = json.dumps({"facts": [{k: v for k, v in f.items() if k != "id"} for f in FACTS]}, ensure_ascii=False)
    model = _Model(draft, json.dumps({"doubtful": []}), _script(), NO_CLAIMS)
    data = _data(
        learning=_block(facts=[], fact_source="LESSON"), lesson_subject_learning_notes="Gà có mỏ và đẻ trứng."
    )

    _story, block = learning.generate_learning_story(data, model)

    assert block["fact_source"] == "LESSON"
    assert "Gà có mỏ và đẻ trứng." in model.prompts[0] and "Gà có mỏ và đẻ trứng." in model.prompts[1]


def test_too_few_usable_draft_facts_end_the_job() -> None:
    draft = json.dumps({"facts": [{k: v for k, v in FACTS[0].items() if k != "id"}]}, ensure_ascii=False)
    model = _Model(draft, json.dumps({"doubtful": []}), draft, json.dumps({"doubtful": []}))

    with pytest.raises(learning.LearningStoryError, match="LEARNING_FACTS_UNAVAILABLE"):
        learning.generate_learning_story(_data(learning=_block(facts=[], fact_source="AI_DRAFT")), model)


def test_interests_and_motion_hints_reach_the_writing_prompt_as_data() -> None:
    model = _Model(_script(), NO_CLAIMS)

    learning.generate_learning_story(_data(), model)

    assert "vehicles" in model.prompts[0] and "con gà mổ thóc" in model.prompts[0]


def test_every_schema_is_closed_so_the_model_cannot_add_fields() -> None:
    draft = json.dumps({"facts": [{k: v for k, v in f.items() if k != "id"} for f in FACTS]}, ensure_ascii=False)
    model = _Model(draft, json.dumps({"doubtful": []}), _script(), NO_CLAIMS)

    learning.generate_learning_story(_data(learning=_block(facts=[], fact_source="AI_DRAFT")), model)

    for schema in model.schemas:
        assert schema["additionalProperties"] is False and set(schema["required"]) == set(schema["properties"])


def test_the_length_is_asked_for_sentence_by_sentence() -> None:
    model = _Model(_script(), NO_CLAIMS)

    learning.generate_learning_story(_data(), model)

    # The writer ignored a total word range in the live run; counts per sentence are easier to follow.
    assert "4 to 5 syllables per sentence" in model.prompts[0]


@pytest.mark.parametrize("setting", ["Close-up of the chicken near grains.", "A yard with two dogs and grass."])
def test_a_background_that_names_an_animal_is_written_again(setting: str) -> None:
    named = json.loads(_script())
    named["scenes"][1]["setting_en"] = setting
    model = _Model(json.dumps(named, ensure_ascii=False), _script(), NO_CLAIMS)

    _story, block = learning.generate_learning_story(_data(), model)

    assert block["scenes"][1]["setting_en"] == "A sunny farm yard with green grass."
    assert "LEARNING_SETTING_HAS_ANIMAL" in model.prompts[1]


# ------------------------------------------------------------------ FEAT-098: more words and more facts
FIVE = [
    FACTS[0],
    FACTS[1],
    {"id": "tail", "kind": "PART", "part": "đuôi", "text": "Đuôi gà giúp giữ thăng bằng.", "key_terms": ["đuôi"]},
    {"id": "feet", "kind": "PART", "part": "chân", "text": "Chân gà dùng để bới đất.", "key_terms": ["bới đất"]},
    FACTS[2],
]
LONG = [  # 22 to 25 words each
    "Gà Vàng là một loài chim đáng yêu. Bạn sống ở sân vườn rộng rãi. Sáng nào bạn cũng dậy thật sớm.",
    "Gà Vàng dùng chiếc mỏ để mổ thóc. Đuôi gà giúp giữ thăng bằng thật tốt. Bạn đi chậm rãi giữa sân rộng.",
    "Chân gà khỏe dùng để bới đất. Gà Vàng bới đất tìm con mồi nhỏ. Bạn thấy một hạt thóc vàng tươi.",
    "Gà mái đẻ trứng vào ổ rơm. Gà Vàng ngắm quả trứng tròn xinh. Bạn nằm xuống ấp trứng thật êm ái.",
    "Gà Vàng có mỏ, có đuôi, có chân. Cả ngày bạn chơi trong vườn thật vui. Tối đến bạn đi ngủ ngon lành.",
]


def _long_data() -> dict[str, Any]:
    return _data(learning=_block(max_words=25, fact_count=5, facts=FIVE))


def test_five_facts_are_told_with_two_of_them_in_one_scene() -> None:
    model = _Model(_script(LONG), NO_CLAIMS)

    story, block = learning.generate_learning_story(_long_data(), model)

    assert [scene["narration"] for scene in story["scenes"]] == LONG
    told = [(entry["fact_id"], entry.get("also_fact_id"), entry["part"]) for entry in block["scenes"]]
    assert told == [
        ("what", None, None), ("beak", "tail", "mỏ"), ("feet", None, "chân"), ("use", None, None), (None, None, None),
    ]
    assert "also_fact_id" not in block["scenes"][0]
    assert sum(len(scene["narration"].split()) for scene in story["scenes"]) >= 110


def test_the_writer_is_asked_for_three_sentence_fields_with_a_minimum_length() -> None:
    model = _Model(_script(LONG), NO_CLAIMS)

    learning.generate_learning_story(_long_data(), model)

    scene = model.schemas[0]["properties"]["scenes"]["items"]["properties"]
    assert "narration" not in scene
    assert all(scene[f"sentence_{number}"]["minLength"] >= 20 for number in (1, 2, 3))
    assert "22 to 25 syllables per scene" in model.prompts[0] and "7 to 8 syllables per sentence" in model.prompts[0]


def test_a_second_fact_of_a_scene_must_be_told_too() -> None:
    missing = list(LONG)
    missing[1] = "Gà Vàng dùng mỏ để mổ thóc. Bạn đi chậm rãi giữa sân vườn. Bạn ngắm trời xanh trong vắt."
    model = _Model(_script(missing), _script(LONG), NO_CLAIMS)

    learning.generate_learning_story(_long_data(), model)

    assert "LEARNING_FACT_TERM_MISSING" in model.prompts[1]


def test_a_story_sentence_is_dropped_rather_than_losing_a_script_that_stays_too_long() -> None:
    long = list(LONG)
    long[0] = "Gà Vàng là một loài chim đáng yêu. Bạn sống ở sân vườn rộng rãi. Sáng nào bạn cũng dậy thật là sớm để đi chơi."
    model = _Model(_script(long), _script(long), _script(long))

    story, _block_out = learning.generate_learning_story(_long_data(), model)

    assert story["scenes"][0]["narration"] == "Gà Vàng là một loài chim đáng yêu. Bạn sống ở sân vườn rộng rãi."


def test_fewer_drafted_facts_are_accepted_on_the_last_draft() -> None:
    few = [{k: v for k, v in fact.items() if k != "id"} for fact in (FIVE[0], FIVE[1], FIVE[2], FIVE[4])]
    draft = json.dumps({"facts": few}, ensure_ascii=False)
    # With four facts the second scene tells the beak and the third the tail.
    tail = "Đuôi gà giúp giữ thăng bằng thật tốt. Gà Vàng đi tìm bóng mát dưới gốc cây. Bạn nghỉ chân một lát."
    four = [LONG[0], LONG[1], tail, LONG[3], LONG[4]]
    model = _Model(draft, json.dumps({"doubtful": []}), draft, json.dumps({"doubtful": []}), _script(four), NO_CLAIMS)

    _story, block = learning.generate_learning_story(
        _data(learning=_block(max_words=25, fact_count=5, facts=[], fact_source="AI_DRAFT")), model
    )

    assert len(block["facts"]) == 4


# ------------------------------------------------------------------ FEAT-099 S3: writing rules per age
AGE_MARKS = {"36-71": "[Ages 3–5]", "72-107": "[Ages 6–8]", "108-120": "[Ages 9–10]"}


@pytest.mark.parametrize(
    "months, limit", [(36, 5), (59, 5), (60, 10), (71, 10), (72, 20), (107, 20), (108, None), (120, None)]
)
def test_how_far_a_story_counts_follows_the_age(months: int, limit: int | None) -> None:
    assert learning.count_limit(months) == limit


@pytest.mark.parametrize("months, band", [(48, "36-71"), (90, "72-107"), (114, "108-120")])
def test_both_writing_prompts_carry_the_rules_of_the_age_band_only(months: int, band: str) -> None:
    data = _data(child_age_months=months)
    assigned = learning.assign_facts(5, FACTS)

    for prompt in (
        learning._script_prompt(data, data["learning"], assigned, None),
        learning._facts_prompt(data, data["learning"]),
    ):
        assert AGE_MARKS[band] in prompt
        assert all(mark not in prompt for other, mark in AGE_MARKS.items() if other != band)


def test_a_young_child_is_given_the_counting_limit_in_the_prompt() -> None:
    data = _data(child_age_months=48)

    assert "When counting, do not exceed 5" in learning._script_prompt(data, data["learning"], [[]] * 5, None)


@pytest.mark.parametrize(
    "text, largest",
    [
        ("Gà Vàng có hai chân.", 2),
        ("Gà Vàng đếm sáu hạt thóc.", 6),
        ("Có 12 hạt thóc.", 12),
        ("Mười một chú gà chạy ra.", 11),
        ("Hai mươi bông hoa nở.", 20),
        ("Cả trăm hạt thóc.", 100),
        # "chín" is also "ripe", and "sau" is "after": neither counts.
        ("Quả chín rơi sau nhà.", 0),
        ("Gà Vàng đi dạo.", 0),
    ],
)
def test_the_largest_number_a_sentence_says(text: str, largest: int) -> None:
    assert learning.largest_count(text) == largest


def _counting(text: str) -> list[str]:
    narrations = list(NARRATIONS)
    narrations[2] = text
    return narrations


def test_a_number_too_big_for_the_age_is_written_again_but_never_blocks_the_last_attempt() -> None:
    big = _counting("Buổi trưa trời nắng to quá. Gà Vàng đếm được tám hạt thóc.")
    model = _Model(_script(big), _script(big), _script(big), NO_CLAIMS)

    story, _block_out = learning.generate_learning_story(_data(learning=_block(max_words=16)), model)

    assert story["scenes"][2]["narration"] == big[2]
    assert "LEARNING_COUNT_TOO_HIGH" in model.prompts[1]


def test_the_same_number_is_fine_for_an_older_child() -> None:
    big = _counting("Buổi trưa trời nắng to quá. Gà Vàng đếm được tám hạt thóc.")
    model = _Model(_script(big), NO_CLAIMS)

    learning.generate_learning_story(_data(child_age_months=90, learning=_block(max_words=16)), model)

    assert not model.answers


def test_an_older_child_gets_the_facts_that_explain_why_first() -> None:
    def part(name: str, text: str) -> dict[str, Any]:
        return {"kind": "PART", "part": name, "text": text, "key_terms": [name]}

    candidates = [
        {"kind": "WHAT_IT_IS", "part": None, "text": "Gà là chim.", "key_terms": ["chim"]},
        part("mào", "Mào của gà màu đỏ."),
        part("cựa", "Cựa của gà rất nhọn."),
        part("mỏ", "Mỏ gà cứng nên mổ được hạt."),
        {"kind": "USE", "part": None, "text": "Gà đẻ trứng.", "key_terms": ["trứng"]},
    ]

    older = learning._choose_facts(candidates, 4, [], fewest=4, causes_first=True)
    younger = learning._choose_facts(candidates, 4, [], fewest=4)

    assert [fact["part"] for fact in older][1] == "mỏ"
    assert [fact["part"] for fact in younger][1] == "mào"


# ------------------------------------------------------------------ FEAT-099 Rev 9: the stage
STAGE = {"place": "farm", "light": "day", "view": "wide", "things": ["tree"], "move": "enter"}


def test_the_writers_lists_are_the_video_engines_lists() -> None:
    sys.path.insert(0, str(MODAL_DIR.parents[2] / "backend" / "src"))
    from sketch2life.domain.layer_places import PLACES
    from sketch2life.domain.layer_stage import ACTIONS, LIGHTS, THINGS, VIEWS

    assert learning.STAGE_LISTS == {
        "place": PLACES, "light": LIGHTS, "view": VIEWS, "things": THINGS, "move": ACTIONS
    }


def test_the_writer_is_asked_for_each_scenes_stage_from_closed_lists() -> None:
    staged = json.loads(_script())
    for scene in staged["scenes"]:
        scene["stage"] = STAGE
    model = _Model(json.dumps(staged, ensure_ascii=False), NO_CLAIMS)

    _story, block = learning.generate_learning_story(_data(), model)

    stage = model.schemas[0]["properties"]["scenes"]["items"]["properties"]["stage"]
    assert stage["additionalProperties"] is False and set(stage["required"]) == set(STAGE)
    assert stage["properties"]["place"]["enum"] == list(learning.STAGE_LISTS["place"])
    assert stage["properties"]["things"]["maxItems"] == 2
    assert "Choose stage values that match the narration" in model.prompts[0] and "go_to" in model.prompts[0]
    assert all(entry["stage"] == STAGE for entry in block["scenes"])


def test_a_stage_that_is_missing_or_wrong_never_loses_the_story() -> None:
    odd = json.loads(_script())
    odd["scenes"][0]["stage"] = {**STAGE, "place": "mars", "things": ["tree", "car", "tree"]}
    odd["scenes"][1]["stage"] = "farm"
    model = _Model(json.dumps(odd, ensure_ascii=False), NO_CLAIMS)

    _story, block = learning.generate_learning_story(_data(), model)

    kept = {key: value for key, value in STAGE.items() if key != "place"}
    assert block["scenes"][0]["stage"] == kept
    assert all("stage" not in entry for entry in block["scenes"][1:])
    assert len(model.prompts) == 2


@pytest.mark.parametrize("narration", ["Con gà có đôi cánh rất 鲜.", "Con gà имеет đôi cánh."])
def test_narration_in_other_letters_is_a_broken_rule(narration: str) -> None:
    scene = {
        "title": "Cảnh", "narration": narration, "key_term": "gà",
        "action_en": "The chicken moves gently.", "setting_en": "A green yard.",
    }

    found = learning.check_script(
        {"title": "Con gà", "scenes": [scene]}, [[]], subject="con gà", max_words=25
    )

    assert found == "LEARNING_TEXT_NOT_VIETNAMESE"


def test_learning_script_prompt_receives_separate_rewrite_hint():
    data = _data()
    data.update(adult_rewrite_hint="gentle hint", rewrite_instruction="server instruction")
    prompt = learning._script_prompt(data, data["learning"], [[]] * 5, None)
    assert '"adult_rewrite_hint":"gentle hint"' in prompt


def test_young_band_request_and_video_gate_fit_seven_seconds():
    from dataclasses import replace

    from sketch2life.application.video_pipeline.age_profile import worst_case_voice_ms
    from sketch2life.application.video_pipeline.learning_timeline import (
        learning_profile,
    )
    from sketch2life.domain.learning_script import band_for_age_months

    assert learning.request_valid(_block(scene_seconds=7))
    assert not learning.request_valid(_block(scene_seconds=7, max_words=24))
    assert band_for_age_months(48).scene_seconds == 7
    assert band_for_age_months(48).max_words == 23
    assert learning_profile(48).scene_seconds == 7
    assert worst_case_voice_ms(learning_profile(48)) == 6300
    assert worst_case_voice_ms(replace(learning_profile(48), narration_max_words=24)) == 6600
    assert learning_profile(90).scene_seconds == 10


def test_worker_and_backend_derive_the_same_scene_lengths():
    from sketch2life.domain.learning_script import scene_seconds_for as backend_seconds

    cases = [
        ["x"] * 5,
        ["Chó Mít đi vào vườn.", "Chó Mít đi qua khu vườn nhỏ và ngắm những bông hoa vàng rực rỡ."] * 2 + ["Mít về."],
        ["Chó Mít đi qua khu vườn nhỏ và ngắm những bông hoa vàng rực rỡ. " * 3] * 5,
    ]
    for narrations in cases:
        worker = learning.scene_seconds_for(narrations, 7, fit_voice=True)
        assert worker == backend_seconds(narrations, 7)
        assert 30 <= sum(worker) <= 35
    assert learning.scene_seconds_for(["x"] * 6, 10, fit_voice=False) == [10] * 6


def test_assemble_gives_each_scene_the_length_of_its_narration():
    script = {
        "title": "Chuyến đi",
        "scenes": [
            {"title": f"Cảnh {n}", "narration": text, "action_en": "A dog walks.", "setting_en": "A garden.",
             "key_term": "chó", "fact_ids": []}
            for n, text in enumerate(
                ["Chó đi vào vườn."] * 2 + ["Đến con đường nhỏ, chó Mít dừng lại bên hàng rào. Chó có bốn chân thật khỏe. Mít bỗng quên mất lối về quen thuộc."] * 3, 1
            )
        ],
    }
    assigned = [[] for _ in script["scenes"]]
    story, _block = learning.assemble(script, assigned, [], source="OBSERVATION", seconds=7, features=["tai"])
    lengths = [scene["duration_ms"] for scene in story["scenes"]]
    assert story["duration_ms"] == sum(lengths) and 30_000 <= sum(lengths) <= 35_000
    assert [scene["start_ms"] for scene in story["scenes"]] == [sum(lengths[:i]) for i in range(5)]
    assert lengths[0] < lengths[-1]
