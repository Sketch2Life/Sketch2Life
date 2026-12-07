from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[4]
MODAL_DIR = Path(__file__).resolve().parents[1]
BACKEND_SRC = REPO_ROOT / "backend" / "src"
for import_path in (str(MODAL_DIR), str(BACKEND_SRC)):
    if import_path not in sys.path:
        sys.path.insert(0, import_path)

MODULE_SPEC = importlib.util.spec_from_file_location(
    "sketch2life_modal_language_audio_app",
    MODAL_DIR / "language_audio_app.py",
)
assert MODULE_SPEC is not None and MODULE_SPEC.loader is not None
story_worker = importlib.util.module_from_spec(MODULE_SPEC)
MODULE_SPEC.loader.exec_module(story_worker)

from sketch2life.contracts.schemas import ai_story
from sketch2life.contracts.schemas.ai_story import StoryRevisionDraftV1


def _valid_story() -> dict[str, Any]:
    scene_actions = [
        "Một chấm trứng nằm trên gân chiếc lá.",
        "Sâu bướm gặm một mép lá xanh.",
        "Sâu bướm hóa thành nhộng dưới cành.",
        "Nhộng rung nhẹ khi lớp vỏ dần nứt.",
        "Bướm xòe cánh rồi bay tới bông hoa.",
    ]
    return {
        "schema_version": "sketch2life.story-revision.v1",
        "language": "vi",
        "title": "Hành trình của bướm",
        "story": {
            "opening": "Trên chiếc lá có một chấm trứng nhỏ.",
            "middle": "Sâu bướm ăn lá rồi hóa nhộng.",
            "ending": "Bướm trưởng thành chui ra khỏi nhộng và bay đến bông hoa.",
        },
        "duration_ms": 30_000,
        "scenes": [
            {
                "scene_index": index,
                "title": f"Cảnh {index}",
                "action": scene_actions[index - 1],
                "visual_prompt": "Giữ nét cánh bướm đơn giản, nhất quán với tranh.",
                "narration": "Cùng quan sát chiếc lá.",
                "start_ms": (index - 1) * 6_000,
                "duration_ms": 6_000,
                "character_anchors": ["viền cánh tròn", "thân bướm mảnh"],
            }
            for index in range(1, 6)
        ],
    }


def _parse(payload: dict[str, Any] | str) -> dict[str, Any]:
    text = (
        payload if isinstance(payload, str) else json.dumps(payload, ensure_ascii=False)
    )
    return story_worker._parse_story_output(text, {"confirmed_subject": "bướm"})


def _valid_content() -> dict[str, Any]:
    story = _valid_story()

    def sentence(value: str) -> dict[str, str]:
        normalized = value.strip()
        if normalized and normalized[-1] in ".?!":
            return {"body": normalized[:-1], "terminator": normalized[-1]}
        return {"body": normalized, "terminator": "."}

    return {
        "title": story["title"],
        "story": {
            key: sentence(value) for key, value in story["story"].items()
        },
        "scenes": [
            {
                "title": scene["title"],
                "action": sentence(scene["action"]),
                "visual_prompt": scene["visual_prompt"],
                "narration": sentence(scene["narration"]),
                "character_anchors": scene["character_anchors"],
            }
            for scene in story["scenes"]
        ],
    }


def _valid_activity() -> dict[str, str]:
    return {
        "title": "Quan sát lá",
        "objective": "Nhận biết hình dạng và gân lá.",
        "materials_text": "Một chiếc lá rụng.",
        "preparation_text": "Chọn chiếc lá sạch, không sắc cạnh.",
        "instructions_text": "Cùng quan sát hình dạng và đường gân trên lá.",
        "observation_notes": "Để trẻ tự mô tả điều nhìn thấy.",
        "safety_notes": "Người lớn chọn lá an toàn.",
        "activity_kind": "outdoor",
    }


def _parse_content(payload: dict[str, Any] | str) -> dict[str, Any]:
    text = (
        payload if isinstance(payload, str) else json.dumps(payload, ensure_ascii=False)
    )
    return story_worker._parse_story_content_output(text)


def _assert_rejected(payload: dict[str, Any] | str, reason_code: str) -> None:
    with pytest.raises(story_worker.StoryOutputValidationError) as error:
        _parse(payload)
    assert error.value.reason_code == reason_code
    assert str(error.value) == "MODAL_MODEL_OUTPUT_INVALID"


def test_valid_modal_story_matches_backend_contract() -> None:
    parsed = _parse(_valid_story())
    backend_contract = StoryRevisionDraftV1.model_validate(parsed)
    assert backend_contract.model_dump() == parsed
    assert len(parsed["scenes"]) == 5
    assert parsed["duration_ms"] == 30_000


def test_valid_model_content_is_assembled_and_matches_backend_contract() -> None:
    content = _parse_content(_valid_content())
    assembled = story_worker._assemble_parent_story_output(content)
    parsed = _parse(assembled)
    backend_contract = StoryRevisionDraftV1.model_validate(parsed)

    assert backend_contract.model_dump() == parsed
    assert [scene["scene_index"] for scene in parsed["scenes"]] == [1, 2, 3, 4, 5]
    assert [scene["start_ms"] for scene in parsed["scenes"]] == [
        0,
        6_000,
        12_000,
        18_000,
        24_000,
    ]
    assert [scene["duration_ms"] for scene in parsed["scenes"]] == [6_000] * 5
    assert parsed["duration_ms"] == 30_000


def test_story_fact_validation_uses_canonical_order_after_json_key_reordering() -> None:
    payload = _valid_story()
    payload["story"] = {
        "ending": payload["story"]["ending"],
        "middle": payload["story"]["middle"],
        "opening": payload["story"]["opening"],
    }

    parsed = _parse(payload)

    assert list(parsed["story"]) == ["opening", "middle", "ending"]


def test_story_parser_rejects_story_prose_without_terminal_punctuation() -> None:
    content = _valid_content()
    content["story"]["middle"]["terminator"] = ""

    with pytest.raises(story_worker.StoryOutputValidationError) as error:
        _parse_content(content)

    assert error.value.reason_code == "STORY_SENTENCE_FIELDS_INVALID"
    assert error.value.field_path == "story.middle"


def test_story_parser_rejects_dangling_vietnamese_clause_even_with_period() -> None:
    content = _valid_content()
    content["story"]["middle"] = {
        "body": "Bé đặt thẻ xuống đất để không bị",
        "terminator": ".",
    }

    with pytest.raises(story_worker.StoryOutputValidationError) as error:
        _parse_content(content)

    assert error.value.reason_code == "STORY_TEXT_INCOMPLETE"
    assert error.value.field_path == "story.middle"


@pytest.mark.parametrize("terminator", ["?", "!"])
def test_story_parser_preserves_each_allowed_sentence_terminator(terminator: str) -> None:
    content = _valid_content()
    content["story"]["opening"] = {
        "body": "Bé nhìn thấy điều gì trên chiếc lá",
        "terminator": terminator,
    }

    parsed = _parse_content(content)

    assert parsed["story"]["opening"].endswith(terminator)


@pytest.mark.parametrize(
    ("value", "reason"),
    [
        ({"body": "Bé nhìn chiếc lá", "terminator": "…"}, "STORY_SENTENCE_FIELDS_INVALID"),
        ({"body": "Bé nhìn chiếc lá", "terminator": ".", "extra": "x"}, "STORY_SENTENCE_SCHEMA_INVALID"),
        ({"body": "x" * 181, "terminator": "."}, "STORY_SENTENCE_FIELDS_INVALID"),
    ],
)
def test_story_parser_rejects_invalid_sentence_object(
    value: dict[str, str], reason: str
) -> None:
    content = _valid_content()
    content["story"]["opening"] = value

    with pytest.raises(story_worker.StoryOutputValidationError) as error:
        _parse_content(content)

    assert error.value.reason_code == reason
    assert error.value.field_path == "story.opening"


def test_story_parser_rejects_mixed_script_in_child_facing_prose() -> None:
    content = _valid_content()
    content["story"]["opening"] = {
        "body": "Bé quan sát con rùa 完",
        "terminator": ".",
    }

    with pytest.raises(story_worker.StoryOutputValidationError) as error:
        _parse_content(content)

    assert error.value.reason_code == "STORY_TEXT_NON_LATIN_SCRIPT"
    assert error.value.field_path == "story.opening"


def test_story_parser_allows_unpunctuated_english_visual_prompt() -> None:
    content = _valid_content()
    content["scenes"][0]["visual_prompt"] = "A turtle card beside a child's drawing"

    parsed = _parse_content(content)

    assert parsed["scenes"][0]["visual_prompt"] == content["scenes"][0]["visual_prompt"]


def test_story_failure_diagnostics_do_not_require_visual_prompt_punctuation() -> None:
    content = _valid_content()
    content["scenes"][1]["visual_prompt"] = "A child studies a butterfly"

    diagnostics = story_worker._story_output_field_diagnostics(
        json.dumps(content, ensure_ascii=False)
    )

    assert diagnostics["story_field_diagnostics_available"] is True
    assert diagnostics["story_incomplete_sentence_fields"] == []
    visual_metric = next(
        metric
        for metric in diagnostics["story_text_field_metrics"]
        if metric["field"] == "scenes[2].visual_prompt"
    )
    assert visual_metric == {
        "field": "scenes[2].visual_prompt",
        "character_count": 27,
        "max_length": 320,
    }
    assert "A child studies a butterfly" not in json.dumps(diagnostics)


def test_story_failure_diagnostics_mark_dangling_body_without_echoing_text() -> None:
    content = _valid_content()
    content["story"]["opening"] = {"body": "Bé nhìn chiếc lá để", "terminator": "."}

    diagnostics = story_worker._story_output_field_diagnostics(
        json.dumps(content, ensure_ascii=False)
    )

    assert diagnostics["story_incomplete_sentence_fields"] == ["story.opening"]
    assert "Bé nhìn chiếc lá" not in json.dumps(diagnostics, ensure_ascii=False)


def test_story_parser_rejects_unfinished_trailing_fragment_without_rewriting() -> None:
    content = _valid_content()
    original_opening = content["story"]["opening"]["body"]
    original_action = content["scenes"][0]["action"]["body"]
    original_visual_prompt = content["scenes"][0]["visual_prompt"]
    original_narration = content["scenes"][0]["narration"]["body"]
    content["story"]["opening"]["body"] += ". Then the sentence continues"
    content["scenes"][0]["action"]["body"] += ". The child continues"
    content["scenes"][0]["visual_prompt"] += " with a green leaf in the foreground"
    content["scenes"][0]["narration"]["body"] += ". The butterfly rests nearby"

    with pytest.raises(story_worker.StoryOutputValidationError) as error:
        _parse_content(content)

    assert error.value.reason_code == "STORY_SENTENCE_BODY_CONTAINS_TERMINATOR"
    assert error.value.field_path == "story.opening"
    assert original_opening in content["story"]["opening"]["body"]
    assert original_action in content["scenes"][0]["action"]["body"]
    assert original_visual_prompt in content["scenes"][0]["visual_prompt"]
    assert original_narration in content["scenes"][0]["narration"]["body"]


@pytest.mark.parametrize(
    ("field_path", "leaked_text"),
    [
        (("story", "opening", "body"), "Trên lá có trứng nhỏ (149 ký tự)"),
        (("story", "middle", "body"), "Sâu bướm ăn lá rồi hóa nhộng. 68"),
        (("scenes", 0, "action", "body"), "Gió nhẹ lay chiếc lá 68 ký tự"),
        (("scenes", 1, "narration", "body"), "Cùng quan sát nhé\n69"),
    ],
)
def test_story_parser_rejects_character_count_leak_without_rewriting(
    field_path: tuple[str | int, ...], leaked_text: str
) -> None:
    content = _valid_content()
    target: Any = content
    for key in field_path[:-1]:
        target = target[key]
    target[field_path[-1]] = leaked_text

    with pytest.raises(story_worker.StoryOutputValidationError) as error:
        _parse_content(content)

    assert error.value.reason_code == "STORY_COUNT_METADATA_LEAKED"
    assert str(error.value) == "MODAL_MODEL_OUTPUT_INVALID"


def test_story_parser_keeps_meaningful_numbers_inside_prose() -> None:
    content = _valid_content()
    content["story"]["opening"] = {"body": "Có 3 chiếc lá xanh quanh con bướm", "terminator": "."}

    parsed = _parse_content(content)

    assert parsed["story"]["opening"] == "Có 3 chiếc lá xanh quanh con bướm."


def test_parent_story_prompt_marks_length_targets_as_internal_metadata() -> None:
    prompt = story_worker._parent_story_prompt(
        {
            "topic": "Động vật",
            "confirmed_subject": "Con bướm",
            "lesson_subject_learning_notes": "Bướm phát triển qua các giai đoạn trứng, sâu, nhộng và trưởng thành.",
            "visible_features": ["hai cặp cánh"],
            "child_age_months": 60,
            "primary_activity": _valid_activity(),
            "adult_confirmed_idea": "",
            "rewrite_instruction": None,
        }
    )

    assert "These are technical limits; do not include character counts, word counts or length labels" in prompt
    assert "Give the action an object, direction or result where applicable" in prompt
    assert "Do not repeat the same action across scenes" in prompt
    assert '"topic":"Động vật"' in prompt
    assert '"lesson_subject_learning_notes":"Bướm phát triển' in prompt


def _apply_sentence_fixture(content: dict[str, Any], case: dict[str, Any]) -> None:
    value = case.get("text")
    if value is None:
        value = case.get("repeat_char", "") * case.get("repeat_count", 0)
        value += case.get("suffix", "")
    field = case["field"]
    if field.startswith("story."):
        content["story"][field.removeprefix("story.")] = value
        return
    if field.startswith("scenes["):
        index = int(field.split("[", 1)[1].split("]", 1)[0]) - 1
        name = field.rsplit(".", 1)[1]
        content["scenes"][index][name] = value
        return
    if field == "title":
        content["title"] = value


def test_story_q38_versioned_validator_matches_sentence_fixtures() -> None:
    fixture_path = MODAL_DIR / "tests" / "fixtures" / "story_sentence_completeness_v1.json"
    fixtures = json.loads(fixture_path.read_text(encoding="utf-8"))
    sentence_cases = [case for case in fixtures["cases"] if case["validation"] == "sentence"]
    false_positives = 0

    for case in sentence_cases:
        if case["field"].endswith(".action") and case["valid"]:
            content = _parse_content(_valid_content())
            _apply_sentence_fixture(content, case)
            assert story_worker._story_sentence_completeness_issue_v1(content) is None
            continue
        text = (
            case.get("text")
            or case.get("repeat_char", "") * case.get("repeat_count", 0)
            + case.get("suffix", "")
        )
        actual = story_worker._story_sentence_completeness_reason_v1(text)
        assert actual == ai_story._story_sentence_completeness_reason_v1(text), case["name"]
        if case["valid"]:
            false_positives += actual is not None
            assert actual is None, case["name"]
        else:
            assert actual == case["reason"], case["name"]

    false_positive_rate = false_positives / sum(case["valid"] for case in sentence_cases)
    assert (
        false_positive_rate
        <= story_worker.STORY_SENTENCE_COMPLETENESS_FALSE_POSITIVE_THRESHOLD_V1
    )


def test_story_q38_sentence_validator_rejects_incomplete_fixture_fields_only() -> None:
    fixture_path = MODAL_DIR / "tests" / "fixtures" / "story_sentence_completeness_v1.json"
    fixtures = json.loads(fixture_path.read_text(encoding="utf-8"))
    for case in fixtures["cases"]:
        if case["valid"] or case["validation"] != "sentence":
            continue
        content = _parse_content(_valid_content())
        _apply_sentence_fixture(content, case)
        issue = story_worker._story_sentence_completeness_issue_v1(content)
        assert issue == (case["field"], case["reason"]), case["name"]

    excluded = _parse_content(_valid_content())
    excluded["title"] = "A title without punctuation"
    excluded["scenes"][0]["visual_prompt"] = "a visual phrase without punctuation"
    assert story_worker._story_sentence_completeness_issue_v1(excluded) is None


def test_story_q38_sentence_validator_ignores_bare_action_stage_directions() -> None:
    content = _parse_content(_valid_content())
    content["scenes"][0]["action"] = "Bạn nhỏ bước tới cánh cửa"

    assert story_worker._story_sentence_completeness_issue_v1(content) is None


def test_parent_story_generation_schema_uses_compact_fields_with_srs_scene_count() -> (
    None
):
    schema = story_worker._parent_story_content_json_schema()
    scene_schema = schema["properties"]["scenes"]
    scene_fields = scene_schema["items"]["properties"]

    assert scene_schema["minItems"] == scene_schema["maxItems"] == 5
    assert scene_fields["visual_prompt"]["maxLength"] == 320
    assert scene_fields["action"]["properties"]["body"]["maxLength"] == 140
    assert scene_fields["narration"]["properties"]["body"]["maxLength"] == 120
    opening_schema = schema["properties"]["story"]["properties"]["opening"]
    assert opening_schema["properties"]["body"]["maxLength"] == 180
    assert opening_schema["properties"]["terminator"]["enum"] == [".", "?", "!"]
    assert scene_fields["action"]["properties"]["body"]["maxLength"] == 140
    prompt = story_worker._parent_story_prompt(
        {
            "topic": "Động vật",
            "confirmed_subject": "Con bướm",
            "lesson_subject_learning_notes": "Bướm có các giai đoạn phát triển riêng biệt.",
            "visible_features": ["hai cặp cánh"],
            "child_age_months": 60,
            "primary_activity": _valid_activity(),
            "adult_confirmed_idea": "",
            "rewrite_instruction": None,
        }
    )
    assert "Give the action an object, direction or result where applicable" in prompt
    assert "Each narration adds a useful detail and must not copy the action" in prompt
    assert "Do not repeat the same action across scenes" in prompt
    assert "one or two short complete sentences" in prompt
    assert "up to 320 characters" in prompt
    assert "900" not in prompt
    assert "pattern" not in scene_fields["narration"]
    assert scene_fields["character_anchors"]["maxItems"] == 3
    assert story_worker.STORY_GENERATION_BUDGET == 4_096


def test_visual_prompt_accepts_structured_motion_detail_within_new_bound() -> None:
    content = _valid_content()
    content["scenes"][0]["visual_prompt"] = "A" * 320

    parsed = _parse_content(content)

    assert len(parsed["scenes"][0]["visual_prompt"]) == 320


def test_visual_prompt_rejects_content_over_new_bound() -> None:
    content = _valid_content()
    content["scenes"][0]["visual_prompt"] = "A" * 321

    with pytest.raises(story_worker.StoryOutputValidationError) as error:
        _parse_content(content)

    assert error.value.reason_code == "CONTENT_SCENE_TEXT_INVALID"


def test_generation_diagnostics_report_json_shape_without_generated_text() -> None:
    complete = story_worker._json_output_diagnostics(
        '{"steps":[{"instruction":"short"}]}'
    )
    partial = story_worker._json_output_diagnostics(
        '{"steps":[{"instruction":"unfinished'
    )

    assert complete["json_complete"] is True
    assert complete["json_root_key_count"] == 1
    assert partial["json_complete"] is False
    assert partial["unterminated_string_character_count"] == len("unfinished")
    assert "unfinished" not in str(partial)


def test_generation_pad_uses_model_eos_token_not_tokenizer_alias() -> None:
    model = type(
        "Model",
        (),
        {"generation_config": type("Config", (), {"eos_token_id": 248044})()},
    )()
    tokenizer = type("Tokenizer", (), {"eos_token_id": 248046})()

    assert story_worker._generation_pad_token_id(model, tokenizer) == 248044


def test_lmfe_token_data_excludes_model_eos_from_regular_tokens() -> None:
    lmfe_tokenenforcer = pytest.importorskip("lmformatenforcer.tokenenforcer")
    TokenEnforcerTokenizerData = lmfe_tokenenforcer.TokenEnforcerTokenizerData

    class FakeTokenizer:
        eos_token_id = 7

        def __init__(self) -> None:
            self.all_special_ids = [9]

        def __len__(self) -> int:
            return 10

        def encode(self, text: str) -> list[int]:
            return [0] if text == "0" else [1]

        def decode(self, token_ids: list[int]) -> str:
            token_text = {0: "0", 1: "x", 7: "<eos>", 9: "<special>"}
            return "".join(token_text.get(item, "�") for item in token_ids)

    tokenizer = FakeTokenizer()
    data = story_worker._build_lmfe_tokenizer_data(
        tokenizer,
        TokenEnforcerTokenizerData,
        eos_token_id=7,
    )

    assert 7 not in {token_id for token_id, _, _ in data.regular_tokens}
    assert 9 not in {token_id for token_id, _, _ in data.regular_tokens}
    assert data.eos_token_id == 7


def test_vietnamese_characters_keep_json_parser_inside_bounded_string(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    lmformatenforcer = pytest.importorskip("lmformatenforcer")
    JsonSchemaParser = lmformatenforcer.JsonSchemaParser

    monkeypatch.setenv(
        "LMFE_DEFAULT_ALPHABET", story_worker.LMFE_VIETNAMESE_JSON_ALPHABET
    )
    parser = JsonSchemaParser(
        {
            "type": "object",
            "properties": {"value": {"type": "string", "minLength": 1, "maxLength": 4}},
            "required": ["value"],
            "additionalProperties": False,
        }
    )
    vietnamese_prefix = '{"value":"b' + chr(0x01B0) + chr(0x1EDB)
    for character in vietnamese_prefix:
        parser = parser.add_character(character)

    assert parser.object_stack
    assert parser.can_end() is False
    assert parser.shortcut_key() == ("json_freetext", 3, 1, 4)
    assert '"' in parser.get_allowed_characters()


@pytest.mark.parametrize(
    ("mutate", "reason"),
    [
        (lambda value: value.update(extra="not allowed"), "CONTENT_SCHEMA_INVALID"),
        (lambda value: value.pop("title"), "CONTENT_SCHEMA_INVALID"),
        (lambda value: value.update(title="t" * 121), "CONTENT_FIELDS_INVALID"),
        (
            lambda value: value.update(scenes=value["scenes"][:4]),
            "CONTENT_FIELDS_INVALID",
        ),
        (
            lambda value: value["scenes"][0].update(extra="not allowed"),
            "CONTENT_SCENE_SCHEMA_INVALID",
        ),
        (
            lambda value: value["scenes"][0].update(
                action={"body": "a" * 141, "terminator": "."}
            ),
            "STORY_SENTENCE_FIELDS_INVALID",
        ),
        (
            lambda value: value["scenes"][0].update(character_anchors=[]),
            "CONTENT_SCENE_ANCHORS_INVALID",
        ),
        (
            lambda value: value["scenes"][0].update(character_anchors=["a" * 121]),
            "CONTENT_SCENE_ANCHORS_INVALID",
        ),
    ],
)
def test_content_parser_rejects_invalid_model_content(mutate: Any, reason: str) -> None:
    payload = _valid_content()
    mutate(payload)
    with pytest.raises(story_worker.StoryOutputValidationError) as error:
        _parse_content(payload)
    assert error.value.reason_code == reason
    assert str(error.value) == "MODAL_MODEL_OUTPUT_INVALID"


@pytest.mark.parametrize(
    ("text", "reason"),
    [
        ("not json", "CONTENT_JSON_INVALID"),
        ('{"title":"one","title":"two"}', "DUPLICATE_JSON_KEY"),
    ],
)
def test_content_parser_rejects_invalid_json(text: str, reason: str) -> None:
    with pytest.raises(story_worker.StoryOutputValidationError) as error:
        _parse_content(text)
    assert error.value.reason_code == reason


@pytest.mark.parametrize(
    ("text", "reason"),
    [
        ("preface {} ", "JSON_INVALID"),
        ('{"schema_version":"x","schema_version":"y"}', "DUPLICATE_JSON_KEY"),
        ("{} trailing", "JSON_INVALID"),
    ],
)
def test_parser_rejects_non_json_and_duplicate_keys(text: str, reason: str) -> None:
    _assert_rejected(text, reason)


@pytest.mark.parametrize(
    ("mutate", "reason"),
    [
        (lambda value: value.update(extra="not allowed"), "TOP_LEVEL_SCHEMA_INVALID"),
        (lambda value: value.pop("language"), "TOP_LEVEL_SCHEMA_INVALID"),
        (lambda value: value.update(schema_version="wrong"), "STORY_FIELDS_INVALID"),
        (lambda value: value.update(language="en"), "STORY_FIELDS_INVALID"),
        (lambda value: value.update(title=" " * 121), "STORY_FIELDS_INVALID"),
        (lambda value: value.update(title="t" * 121), "STORY_FIELDS_INVALID"),
        (lambda value: value["story"].update(opening=""), "STORY_FIELDS_INVALID"),
        (lambda value: value["story"].update(middle="m" * 901), "STORY_FIELDS_INVALID"),
        (
            lambda value: value.update(scenes=value["scenes"][:4]),
            "STORY_FIELDS_INVALID",
        ),
        (
            lambda value: value.update(scenes=value["scenes"] * 4),
            "STORY_FIELDS_INVALID",
        ),
        (lambda value: value.update(duration_ms=True), "STORY_FIELDS_INVALID"),
        (lambda value: value.update(duration_ms=29_999), "STORY_FIELDS_INVALID"),
        (
            lambda value: value.update(story={**value["story"], "unexpected": "key"}),
            "STORY_FIELDS_INVALID",
        ),
        (
            lambda value: value["scenes"][0].update(title="t" * 101),
            "SCENE_FIELDS_INVALID",
        ),
        (
            lambda value: value["scenes"][0].update(action="a" * 501),
            "SCENE_FIELDS_INVALID",
        ),
        (
            lambda value: value["scenes"][0].update(visual_prompt="v" * 901),
            "SCENE_FIELDS_INVALID",
        ),
        (
            lambda value: value["scenes"][0].update(narration="n" * 501),
            "SCENE_FIELDS_INVALID",
        ),
        (
            lambda value: value["scenes"][0].update(character_anchors=["a" * 121]),
            "SCENE_FIELDS_INVALID",
        ),
        (
            lambda value: value["scenes"][0].update(character_anchors=[]),
            "SCENE_FIELDS_INVALID",
        ),
        (
            lambda value: value["scenes"][0].update(character_anchors=[" "]),
            "SCENE_FIELDS_INVALID",
        ),
        (
            lambda value: value["scenes"][0].update(scene_index=True),
            "SCENE_FIELDS_INVALID",
        ),
        (
            lambda value: value["scenes"][0].update(start_ms=False),
            "SCENE_FIELDS_INVALID",
        ),
        (
            lambda value: value["scenes"][0].update(duration_ms=20_001),
            "SCENE_FIELDS_INVALID",
        ),
        (
            lambda value: value["scenes"][0].update(extra="not allowed"),
            "SCENE_FIELDS_INVALID",
        ),
        (lambda value: value["scenes"][1].update(start_ms=5_000), "TIMELINE_INVALID"),
        (
            lambda value: value["scenes"][0].update(duration_ms=5_000),
            "TIMELINE_INVALID",
        ),
    ],
)
def test_parser_rejects_contract_violations(mutate: Any, reason: str) -> None:
    payload = _valid_story()
    mutate(payload)
    _assert_rejected(payload, reason)


@pytest.mark.parametrize(
    "middle",
    ["Một con vật quan sát chiếc lá xanh.", "Nhộng nằm yên, rồi sâu bướm bò ra."],
)
def test_parser_has_no_subject_specific_story_rule(middle: str) -> None:
    payload = _valid_story()
    payload["story"]["middle"] = middle

    assert _parse(payload)["story"]["middle"] == middle


def test_fact_validation_uses_canonical_story_section_order() -> None:
    payload = _valid_story()
    payload["story"] = {
        "ending": payload["story"]["ending"],
        "opening": payload["story"]["opening"],
        "middle": payload["story"]["middle"],
    }
    parsed = _parse(payload)
    assert list(parsed["story"]) == ["opening", "middle", "ending"]


def test_constrained_decoder_receives_worker_story_schema(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, Any] = {}
    lmfe = ModuleType("lmformatenforcer")
    tokenenforcer = ModuleType("lmformatenforcer.tokenenforcer")

    class FakeJsonSchemaParser:
        def __init__(self, schema: dict[str, Any]) -> None:
            captured["schema"] = schema

    class FakeTokenEnforcerTokenizerData:
        pass

    class FakeTokenEnforcer:
        def __init__(
            self, tokenizer_data: object, parser: FakeJsonSchemaParser
        ) -> None:
            captured["tokenizer_data"] = tokenizer_data
            captured["parser"] = parser

        def get_allowed_tokens(self, token_ids: list[int]) -> object:
            captured["token_ids"] = token_ids
            return type("Allowed", (), {"allowed_tokens": [1, 2]})()

    lmfe.JsonSchemaParser = FakeJsonSchemaParser  # type: ignore[attr-defined]
    tokenenforcer.TokenEnforcer = FakeTokenEnforcer  # type: ignore[attr-defined]
    tokenenforcer.TokenEnforcerTokenizerData = FakeTokenEnforcerTokenizerData  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "lmformatenforcer", lmfe)
    monkeypatch.setitem(sys.modules, "lmformatenforcer.tokenenforcer", tokenenforcer)

    def build_tokenizer_data(
        tokenizer: object,
        _data_type: object,
        *,
        eos_token_id: int | list[int] | None = None,
    ) -> str:
        captured["tokenizer"] = tokenizer
        captured["eos_token_id"] = eos_token_id
        return "tokenizer-data"

    monkeypatch.setattr(
        story_worker,
        "_build_lmfe_tokenizer_data",
        build_tokenizer_data,
    )
    monkeypatch.setattr(story_worker, "_CACHED_STORY_VOCAB_DATA", None)
    monkeypatch.setattr(story_worker, "_CACHED_STORY_EOS_IDS", None)

    tokenizer = object()
    prefix_fn = story_worker._build_story_prefix_allowed_tokens_fn(
        tokenizer, eos_token_id=248044
    )
    schema = captured["schema"]
    assert captured["tokenizer"] is tokenizer
    assert captured["eos_token_id"] == 248044
    assert schema["additionalProperties"] is False
    assert schema["required"] == ["title", "story", "scenes"]
    assert set(schema["properties"]) == {"title", "story", "scenes"}
    assert schema["properties"]["scenes"]["minItems"] == 5
    assert schema["properties"]["scenes"]["maxItems"] == 5
    assert schema["properties"]["story"]["required"] == ["opening", "middle", "ending"]
    assert (
        schema["properties"]["scenes"]["items"]["properties"]["visual_prompt"][
            "maxLength"
        ]
        == 320
    )
    assert "scene_index" not in schema["properties"]["scenes"]["items"]["properties"]
    assert "start_ms" not in schema["properties"]["scenes"]["items"]["properties"]
    assert "duration_ms" not in schema["properties"]["scenes"]["items"]["properties"]
    assert prefix_fn(0, type("Input", (), {"tolist": lambda _self: [7, 8]})()) == [1, 2]
    assert captured["token_ids"] == [7, 8]


def test_lm_format_enforcer_accepts_only_structural_contract_shapes() -> None:
    lmfe = pytest.importorskip("lmformatenforcer")
    parser_config = pytest.importorskip("lmformatenforcer.characterlevelparser")
    valid = _valid_content()
    alphabet_text = (
        json.dumps(valid, ensure_ascii=False) + "unapproved_field" + ("x" * 121)
    )
    alphabet = "".join(sorted(set(alphabet_text)))

    def schema_allows(payload: dict[str, Any]) -> bool:
        parser = lmfe.JsonSchemaParser(
            story_worker._parent_story_content_json_schema(),
            config=parser_config.CharacterLevelParserConfig(alphabet=alphabet),
        )
        encoded = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
        for character in encoded:
            if character not in parser.get_allowed_characters():
                return False
            parser = parser.add_character(character)
        return parser.can_end()

    assert schema_allows(valid)
    assert not schema_allows({**valid, "extra": "not allowed"})
    assert not schema_allows({**valid, "scenes": valid["scenes"][:4]})
    assert not schema_allows({**valid, "title": "t" * 121})


def test_transformers5_compatible_prefix_adapter_enforces_json_tokens(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    pytest.importorskip("lmformatenforcer")

    class CharacterTokenizer:
        def __init__(self) -> None:
            self.tokens = ["<eos>", "0", *list(dict.fromkeys('{"ok":true}'))]
            self.ids = {token: index for index, token in enumerate(self.tokens)}
            self.all_special_ids = [0]
            self.eos_token_id = 0

        def __len__(self) -> int:
            return len(self.tokens)

        def encode(self, text: str) -> list[int]:
            return [self.ids[character] for character in text]

        def decode(
            self,
            token_ids: list[int],
            *,
            skip_special_tokens: bool = False,
            clean_up_tokenization_spaces: bool = True,
        ) -> str:
            del clean_up_tokenization_spaces
            return "".join(
                "" if skip_special_tokens and token_id == 0 else self.tokens[token_id]
                for token_id in token_ids
            )

    monkeypatch.setattr(story_worker, "_CACHED_STORY_VOCAB_DATA", None)
    tokenizer = CharacterTokenizer()
    prefix_fn = story_worker._build_json_prefix_allowed_tokens_fn(
        tokenizer,
        {
            "type": "object",
            "properties": {"ok": {"type": "boolean"}},
            "required": ["ok"],
            "additionalProperties": False,
        },
    )
    prefix = [tokenizer.eos_token_id]

    for character in '{"ok":true}':
        allowed = prefix_fn(0, type("Input", (), {"tolist": lambda _self: prefix})())
        assert tokenizer.ids[character] in allowed
        prefix.append(tokenizer.ids[character])

    terminal_allowed = prefix_fn(
        0, type("Input", (), {"tolist": lambda _self: prefix})()
    )
    assert tokenizer.eos_token_id in terminal_allowed
    assert tokenizer.ids["t"] not in terminal_allowed


def test_parent_story_prompt_spells_out_timeline_without_subject_specific_rules() -> None:
    activity = {
        "title": "Quan sát lá",
        "objective": "Nhận biết hình dạng và gân lá.",
        "materials_text": "Một chiếc lá rụng.",
        "preparation_text": "Chọn chiếc lá sạch, không sắc cạnh.",
        "instructions_text": "Cùng quan sát hình dạng và đường gân trên lá.",
        "observation_notes": "Để trẻ tự mô tả điều nhìn thấy.",
        "safety_notes": "Người lớn chọn lá an toàn.",
        "activity_kind": "outdoor",
    }
    prompt = story_worker._parent_story_prompt(
        {
            "topic": "Thiên nhiên",
            "confirmed_subject": "bướm",
            "lesson_subject_learning_notes": "Bướm có các giai đoạn phát triển riêng biệt.",
            "visible_features": ["cánh tròn"],
            "child_age_months": 60,
            "adult_confirmed_idea": "",
            "rewrite_instruction": None,
            "primary_activity": activity,
        }
    )
    assert "exactly five connected scenes" in prompt
    assert "Give each action field one main action" in prompt
    assert "Give each action field one main action" in prompt
    assert "Do not truncate sentences to meet limits" in prompt
    assert "Do not add schema version, duration, timings, sequence numbers or other keys; the system fills these in" in prompt
    assert "start_ms lần lượt" not in prompt
    assert "Kiến thức đã xác minh" not in prompt
    assert "nhộng" not in prompt
    assert "Use only supplied facts" in prompt
    assert "Do not say the child has already done it" in prompt
    assert "The main character is the adult-confirmed subject in the drawing" in prompt
    assert "avoid Chinese, Japanese or Korean script" in prompt
    assert '"title":"Quan sát lá"' in prompt

    generic_prompt = story_worker._parent_story_prompt(
        {
            "topic": "Thiên nhiên",
            "confirmed_subject": "chiếc lá",
            "lesson_subject_learning_notes": "Lá có phiến lá và gân lá.",
            "visible_features": ["gân lá"],
            "child_age_months": 60,
            "adult_confirmed_idea": "",
            "rewrite_instruction": None,
            "primary_activity": activity,
        }
    )
    assert "Kiến thức đã xác minh" not in generic_prompt


_SECONDARY = [{"entity_id": "sec-1", "label": "chiếc lá", "visible_features": ["màu xanh"]}]


def _prompt_request(**extra: Any) -> dict[str, Any]:
    return {
        "topic": "Động vật",
        "confirmed_subject": "con rùa",
        "lesson_subject_learning_notes": None,
        "visible_features": ["mai tròn"],
        "child_age_months": 60,
        "primary_activity": _valid_activity(),
        "adult_confirmed_idea": "",
        "rewrite_instruction": None,
        **extra,
    }


def test_story_prompt_names_approved_secondary_objects_and_forbids_others() -> None:
    prompt = story_worker._parent_story_prompt(_prompt_request(secondary_subjects=_SECONDARY))
    assert '"secondary_subjects":[{"entity_id":"sec-1","label":"chiếc lá"' in prompt
    assert "only mention adult-approved secondary_subjects alongside the main character" in prompt


def test_story_prompt_without_secondary_objects_is_unchanged() -> None:
    prompt = story_worker._parent_story_prompt(_prompt_request())
    assert "secondary_subjects" not in prompt


@pytest.mark.parametrize(
    "value, ok",
    [
        (_SECONDARY, True),
        ([], False),
        ("chiếc lá", False),
        ([{"entity_id": "main", "label": "x", "visible_features": []}], False),
        ([{**_SECONDARY[0], "box": [1, 2, 3, 4]}], False),
        ([{**_SECONDARY[0], "label": " "}], False),
    ],
)
def test_worker_checks_secondary_subjects_shape(value: Any, ok: bool) -> None:
    assert story_worker._secondary_subjects_valid(value) is ok


def test_staging_envelope_for_a_good_pass_carries_staging_and_no_issue() -> None:
    import json as _json

    scenes = [
        {
            "main_end": {"position": "center-middle", "facing": "right", "scale": "same"},
            "secondary_end": [{"entity_id": "sec-1", "state": "unchanged"}],
        }
        for _ in range(5)
    ]
    envelope = story_worker._staging_envelope(_json.dumps({"scenes": scenes}), _prompt_request(secondary_subjects=_SECONDARY))
    assert envelope["staging_issue"] is None
    assert envelope["staging"]["scenes"][4]["scene_index"] == 5


def test_staging_envelope_for_garbage_keeps_the_story_and_gives_a_reason() -> None:
    assert story_worker._staging_envelope("???", _prompt_request()) == {
        "staging": None,
        "staging_issue": "STAGING_SHAPE_INVALID",
    }
    assert story_worker._staging_envelope(None, _prompt_request()) == {
        "staging": None,
        "staging_issue": "STAGING_ABSENT",
    }


def _story_for_staging() -> dict[str, Any]:
    return {
        "scenes": [{"title": f"c{i}", "action": f"hành động {i}"} for i in range(1, 6)]
    }


def test_staging_for_story_passes_prompt_schema_and_budget_to_the_generator() -> None:
    import json as _json

    seen: dict[str, Any] = {}

    def generate(prompt: str, schema: dict[str, Any], max_new_tokens: int) -> str:
        seen.update(prompt=prompt, schema=schema, budget=max_new_tokens)
        scenes = [
            {
                "main_end": {"position": "left-middle", "facing": "left", "scale": "same"},
                "secondary_end": [{"entity_id": "sec-1", "state": "unchanged"}],
            }
            for _ in range(5)
        ]
        return _json.dumps({"scenes": scenes})

    envelope = story_worker._staging_for_story(
        _story_for_staging(), _prompt_request(secondary_subjects=_SECONDARY), generate
    )
    assert envelope["staging_issue"] is None and envelope["staging"] is not None
    assert "hành động 3" in seen["prompt"] and "con rùa" in seen["prompt"]
    assert seen["schema"]["properties"]["scenes"]["minItems"] == 5
    assert seen["budget"] == story_worker.STORY_STAGING_BUDGET


def test_staging_for_story_never_raises_when_the_generator_fails() -> None:
    def boom(prompt: str, schema: dict[str, Any], max_new_tokens: int) -> str:
        raise RuntimeError("cuda out of memory")

    envelope = story_worker._staging_for_story(_story_for_staging(), _prompt_request(), boom)
    assert envelope == {"staging": None, "staging_issue": "STAGING_PASS_FAILED"}


_COMPLETE_DIRECTIONAL_ENDINGS = [
    "Chú rùa ngước nhìn chiếc lá ở phía trên",
    "Rùa chậm rãi bò lên trên",
    "Chiếc lá rơi xuống dưới",
    "Rùa rụt đầu vào bên trong",
    "Rùa kiên nhẫn leo qua được",
]


@pytest.mark.parametrize("body", _COMPLETE_DIRECTIONAL_ENDINGS)
def test_story_parser_accepts_complete_directional_endings(body: str) -> None:
    content = _valid_content()
    content["story"]["middle"] = {"body": body, "terminator": "."}

    assert _parse_content(content)["story"]["middle"] == f"{body}."


@pytest.mark.parametrize(
    "body", ["Rùa đặt viên sỏi lên mặt trên", "Rùa bò chậm trên", "Viên sỏi đã được"]
)
def test_story_parser_still_rejects_bare_dangling_endings(body: str) -> None:
    content = _valid_content()
    content["story"]["middle"] = {"body": body, "terminator": "."}

    with pytest.raises(story_worker.StoryOutputValidationError) as error:
        _parse_content(content)

    assert error.value.reason_code == "STORY_TEXT_INCOMPLETE"


def test_story_prompt_lists_words_a_sentence_must_not_end_with() -> None:
    prompt = story_worker._parent_story_prompt(_prompt_request())

    assert "A body must not end with these words:" in prompt
    assert all(word in prompt for word in story_worker._STORY_DANGLING_VI_ENDINGS)


def test_story_diagnostics_name_the_dangling_word_without_the_sentence() -> None:
    content = _valid_content()
    content["scenes"][2]["action"] = {"body": "Rùa bí mật bò chậm trên", "terminator": "."}

    diagnostics = story_worker._story_output_field_diagnostics(
        json.dumps(content, ensure_ascii=False)
    )

    metric = next(
        item
        for item in diagnostics["story_text_field_metrics"]
        if item["field"] == "scenes[3].action"
    )
    assert metric["dangling_ending_word"] == "trên"
    assert "bí mật" not in json.dumps(diagnostics, ensure_ascii=False)


def test_story_prompt_asks_for_a_character_driven_story_not_a_picture_description() -> None:
    prompt = story_worker._parent_story_prompt(_prompt_request())

    assert "a consistent name matching its kind" in prompt
    assert "tell a story rather than describing the drawing" in prompt
    assert "Work each visible feature into the action only once" in prompt
    assert "explaining what a body part does" in prompt


def test_story_prompt_keeps_the_drawn_thing_as_the_protagonist() -> None:
    prompt = story_worker._parent_story_prompt(_prompt_request())

    assert "Even a vehicle or object is the main character" in prompt
    assert "The child and adult are never the main character" in prompt
