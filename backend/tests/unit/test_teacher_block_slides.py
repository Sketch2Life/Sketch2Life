"""FEAT-118: slides made of blocks, built from a drawing guide, and the view-only lesson slides."""

from __future__ import annotations

import json

import pytest

from sketch2life.contracts.schemas.lesson_library import ParentLessonSlidesV1
from sketch2life.contracts.schemas.lesson_presentations import (
    AddSlideOperationV1,
    PresentationSlideV1,
    SetSlideContentOperationV1,
)
from sketch2life.domain.lesson_occurrences.presentation import (
    PresentationRuleError,
    apply_operations,
    content_hash,
    make_slide,
)
from sketch2life.infrastructure.svg.guide_pack_library import subject_ids_with_pack
from sketch2life.infrastructure.svg.guide_slides import lesson_slide_set, slide_set, subjects


def test_a_plain_slide_keeps_its_original_shape_and_hash() -> None:
    plain = make_slide("A", "text", 1, slide_id="s1")
    assert set(plain) == {"slide_id", "position", "title", "body_text", "media"}
    same = make_slide("A", "text", 1, slide_id="s1", layout="TEXT", blocks=[], notes="")
    assert content_hash([plain]) == content_hash([same])


def test_set_slide_content_replaces_layout_blocks_and_notes() -> None:
    base = [make_slide("A", "t", 1, slide_id="s1")]
    blocks = [{"type": "TEXT", "text": "hello"}]
    changed = apply_operations(
        base, [{"op": "SET_SLIDE_CONTENT", "slide_id": "s1", "layout": "SAFETY", "blocks": blocks, "notes": "n"}]
    )
    assert changed[0]["layout"] == "SAFETY" and changed[0]["blocks"] == blocks and changed[0]["notes"] == "n"
    assert "layout" not in base[0]
    back = apply_operations(
        changed, [{"op": "SET_SLIDE_CONTENT", "slide_id": "s1", "layout": "TEXT", "blocks": [], "notes": ""}]
    )
    assert set(back[0]) == set(base[0])


@pytest.mark.parametrize(
    ("operation", "field"),
    [
        ({"layout": "NOPE", "blocks": [], "notes": ""}, "operations[0].layout"),
        ({"layout": "TEXT", "blocks": [{"type": "NOPE"}], "notes": ""}, "operations[0].blocks[0].type"),
        ({"layout": "TEXT", "blocks": [{"type": "TEXT", "text": "x"}] * 9, "notes": ""}, "operations[0].blocks"),
        ({"layout": "TEXT", "blocks": [], "notes": "x" * 1001}, "operations[0].notes"),
    ],
)
def test_content_rules_name_the_field(operation: dict, field: str) -> None:
    with pytest.raises(PresentationRuleError) as raised:
        apply_operations(
            [make_slide("A", "t", 1, slide_id="s1")],
            [{"op": "SET_SLIDE_CONTENT", "slide_id": "s1", **operation}],
        )
    assert raised.value.field == field


def test_add_slide_can_carry_content() -> None:
    result = apply_operations(
        [make_slide("A", "t", 1, slide_id="s1")],
        [{"op": "ADD_SLIDE", "after_slide_id": "s1", "title": "B", "body_text": "", "layout": "VOCAB",
          "blocks": [{"type": "VOCAB", "items": []}], "notes": "n"}],
    )
    assert result[1]["layout"] == "VOCAB" and result[1]["notes"] == "n"


def test_the_contract_refuses_an_unknown_block_or_extra_field() -> None:
    with pytest.raises(ValueError):
        SetSlideContentOperationV1.model_validate(
            {"op": "SET_SLIDE_CONTENT", "slide_id": "a", "layout": "TEXT", "blocks": [{"type": "TEXT", "text": "x", "extra": 1}]}
        )
    with pytest.raises(ValueError):
        AddSlideOperationV1.model_validate(
            {"op": "ADD_SLIDE", "after_slide_id": None, "title": "", "body_text": "", "layout": "BAD"}
        )


def test_an_old_slide_reads_with_defaults() -> None:
    slide = PresentationSlideV1.model_validate(
        {"slide_id": "a", "position": 1, "title": "", "body_text": "", "media": None, "media_state": None}
    )
    assert slide.layout == "TEXT" and slide.blocks == [] and slide.notes == ""


def test_every_pack_builds_valid_slides_with_credits() -> None:
    names = {item["subject_id"] for item in subjects()}
    assert names == set(subject_ids_with_pack())
    for subject_id in names:
        for group in ("3_4", "5_6"):
            built = slide_set(subject_id, group)
            assert built is not None and 8 <= len(built["slides"]) <= 20
            layouts = [slide["layout"] for slide in built["slides"]]
            assert layouts[0] == "TITLE" and "DRAW_STEPS" in layouts and "SAFETY" in layouts
            for slide in built["slides"]:
                SetSlideContentOperationV1.model_validate(
                    {"op": "SET_SLIDE_CONTENT", "slide_id": "a", "layout": slide["layout"], "blocks": slide["blocks"], "notes": slide["notes"]}
                )
                for block in slide["blocks"]:
                    if block["type"] in {"PHOTO", "CLIP"}:
                        assert block["credit"], (subject_id, block)
        apply_operations(
            [make_slide("", "", 1, slide_id="s0")],
            [{"op": "ADD_SLIDE", "after_slide_id": None, **slide} for slide in built["slides"]],
        )


def test_the_age_group_changes_the_questions() -> None:
    young = json.dumps(slide_set("cat", "3_4"), ensure_ascii=False)
    older = json.dumps(slide_set("cat", "5_6"), ensure_ascii=False)
    assert "Mèo kêu thế nào?" in young and "Mèo kêu thế nào?" not in older


def test_an_unknown_subject_builds_nothing() -> None:
    assert slide_set("unicorn") is None


def _lesson(subject: str) -> dict:
    return {
        "lesson_id": "les-1", "title": "Bài vẽ", "topic": "Động vật", "drawing_subject": subject,
        "objectives": ["Biết tên các bộ phận"], "drawing_steps_text": "Bước 1: vẽ thân\nBước 2: vẽ đầu",
        "subject_learning_notes": "Hỏi bé thích con gì.", "script_following_allowed": False, "script_direction": None,
        "activities": [{"title": "Tô màu", "objective": "Tô đẹp", "materials_text": "bút màu", "preparation_text": "",
                        "instructions_text": "Tô từng phần", "observation_notes": "", "safety_notes": "Không cho vào miệng",
                        "activity_kind": "indoor"}],
    }


def test_parent_slides_use_the_guide_of_the_lesson_subject_and_hide_notes() -> None:
    result = lesson_slide_set(_lesson("con mèo"))
    ParentLessonSlidesV1.model_validate({"contract": "ParentLessonSlidesV1", **result})
    assert result["subject_id"] == "cat"
    assert result["slides"][0]["layout"] == "TITLE" and result["slides"][0]["title"] == "Bài vẽ"
    assert all("notes" not in slide for slide in result["slides"])
    assert result["slides"][-1]["title"] == "Tô màu"


def test_parent_slides_fall_back_to_the_lesson_steps_without_a_guide() -> None:
    result = lesson_slide_set(_lesson("khủng long xanh"))
    ParentLessonSlidesV1.model_validate({"contract": "ParentLessonSlidesV1", **result})
    assert result["subject_id"] is None
    assert [slide["title"] for slide in result["slides"]][:2] == ["Bài vẽ", "Các bước vẽ"]


def test_a_safety_slide_does_not_repeat_the_overview_sentence() -> None:
    from sketch2life.infrastructure.svg.guide_slides import slide_set

    for subject in subjects():
        for slide in slide_set(subject["subject_id"])["slides"]:
            if slide["layout"] != "SAFETY":
                continue
            items = slide["blocks"][0]["items"]
            assert len(set(items)) == len(items)
            assert not any(a != b and a in b for a in items for b in items), subject["subject_id"]


def test_slides_use_the_guide_a_teacher_published(monkeypatch: pytest.MonkeyPatch) -> None:
    from sketch2life.infrastructure.svg import guide_slides

    plain = slide_set("cat")
    assert plain is not None
    monkeypatch.setattr(
        guide_slides,
        "published_customization",
        lambda subject_id: {"steps": [{"step_index": 1, "texts": {"core_vi": "Lời của cô giáo về bước một."}}], "uploads": {}},
    )
    custom = slide_set("cat")
    assert custom is not None
    first_part = next(slide for slide in custom["slides"] if slide["layout"] == "PHOTO_TEXT")
    assert "Lời của cô giáo về bước một." in json.dumps(first_part["blocks"], ensure_ascii=False)
    assert "Lời của cô giáo về bước một." not in json.dumps(plain["slides"], ensure_ascii=False)


def _draw_steps(built: dict) -> list[dict]:
    slide = next(item for item in built["slides"] if item["layout"] == "DRAW_STEPS")
    return slide["blocks"][0]["steps"]


def test_the_drawing_is_the_picture_split_into_steps_not_the_old_recipe() -> None:
    built = slide_set("cat")
    assert built is not None
    steps = _draw_steps(built)
    assert len(steps) == 10  # the automatic split of the crayon picture; the old recipe has 8
    assert all(step["strokes"] for step in steps)


def test_a_published_drawing_layer_wins_over_the_automatic_split(monkeypatch: pytest.MonkeyPatch) -> None:
    from sketch2life.infrastructure.svg import guide_slides

    layer = {"steps": [{"part": "đầu", "text": "Vẽ cái đầu.", "strokes": [[[10, 10], [20, 20], [30, 10]]]}, {"part": "", "text": "", "strokes": []}], "uploads": {}}
    monkeypatch.setattr(guide_slides, "published_customization", lambda subject_id: {"drawing": layer})
    built = slide_set("cat")
    assert built is not None
    steps = _draw_steps(built)
    assert [step["text"] for step in steps] == ["Vẽ cái đầu."]  # the empty step is dropped
    assert steps[0]["strokes"] == [[[10.0, 10.0], [20.0, 20.0], [30.0, 10.0]]]


def test_every_question_slide_item_has_an_answer_for_every_subject():
    from sketch2life.infrastructure.svg.guide_slides import slide_set, subjects

    for subject in subjects():
        for group in ("3_4", "5_6"):
            slide = next(item for item in slide_set(subject["subject_id"], group)["slides"] if item["layout"] == "QUESTIONS")
            items = slide["blocks"][0]["items"]
            assert len(items) >= 3 and all(item["answer"] for item in items), (subject, group)
