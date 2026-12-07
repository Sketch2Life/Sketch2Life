from __future__ import annotations

import pytest

from sketch2life.application.services.parent_activity_suggestions import (
    ParentActivitySuggestionError,
    ParentActivitySuggestionService,
    _contains_unsafe_action,
)
from sketch2life.contracts.schemas.modal_ai import ParentActivitySuggestionItemV1
from sketch2life.infrastructure.ai.modal_function_client import ModalStoryFunctionClient


def _drafts() -> list[dict[str, str]]:
    return [
        {
            "title": "Quan sat canh buom",
            "objective": "Tre quan sat mau canh buom va so sanh voi hoa.",
            "materials_text": "Giay ve va but mau.",
            "preparation_text": "Nguoi lon chon san vuon va dat giay tren ban.",
            "instructions_text": (
                "Ngoai troi trong vuon, tre tu chon goc an toan de quan sat buom; "
                "nguoi lon ho tro va moi tre mo ta mau sac."
            ),
            "observation_notes": "Ghi nhan cach tre so sanh mau canh buom va hoa.",
            "safety_notes": "Khong bat buom; nguoi lon giam sat tre.",
            "activity_kind": "outdoor",
        },
        {
            "title": "Tim duong bay cua buom",
            "objective": "Tre thu nghiem ve va so sanh cac huong bay.",
            "materials_text": "Bang giay nho va but mau.",
            "preparation_text": "Nguoi huong dan chuan bi bang giay tai san truong.",
            "instructions_text": (
                "Tai san truong ngoai troi, tre tu quyet dinh cach ve duong bay sau khi "
                "quan sat; nguoi huong dan ho tro khi can."
            ),
            "observation_notes": "Quan sat cach tre chon huong va net ve.",
            "safety_notes": "Tranh chay nhanh; nguoi lon nhac tre giu khoang cach.",
            "activity_kind": "outdoor",
        },
        {
            "title": "Phan loai mau hoa va buom",
            "objective": "Tre phan loai mau giay theo sac tren canh buom va hoa.",
            "materials_text": "Mau giay cat san va tam bia.",
            "preparation_text": "Nguoi cham soc dat giay tren hien nha sach se.",
            "instructions_text": (
                "Ngoai troi ben hien nha, tre tu chon mau giay de phan loai sac tren canh "
                "buom; nguoi cham soc khuyen khich tre thu nghiem cach xep."
            ),
            "observation_notes": "Ghi nhan cach tre doi nhom va giai thich lua chon.",
            "safety_notes": "Khong nem giay; nguoi lon giup thu gon sau hoat dong.",
            "activity_kind": "outdoor",
        },
    ]


def _gate(activities: list[dict[str, str]], *, context_terms: frozenset[str]) -> list[object]:
    return ParentActivitySuggestionService._quality_gate(
        activities=[ParentActivitySuggestionItemV1.model_validate(item) for item in activities],
        age_band="72-107",
        context_terms=context_terms,
        candidates=[],
    )


@pytest.mark.parametrize(
    "field",
    (
        "title",
        "objective",
        "materials_text",
        "preparation_text",
        "instructions_text",
        "observation_notes",
        "safety_notes",
    ),
)
def test_the_draft_gate_checks_unsafe_actions_in_every_draft_text_field(field: str) -> None:
    drafts = _drafts()
    drafts[0][field] = (
        "Ngoai troi, tre tu chon goc de quan sat buom, tre leo len hang rao; "
        "nguoi lon ho tro tre."
        if field == "instructions_text"
        else "Tre leo len hang rao. Nguoi lon giam sat tre."
    )

    with pytest.raises(ParentActivitySuggestionError) as caught:
        _gate(drafts, context_terms=frozenset({"buom"}))

    assert caught.value.code == "PARENT_ACTIVITY_QUALITY_GATE_REJECTED"
    assert caught.value.diagnostic_code == "UNSAFE_ACTION_TEXT"


def test_the_draft_gate_rejects_an_empty_context_as_mismatched() -> None:
    with pytest.raises(ParentActivitySuggestionError) as caught:
        _gate(_drafts(), context_terms=frozenset())

    assert caught.value.diagnostic_code == "ACTIVITY_CONTEXT_MISMATCH"


def test_unsafe_action_negation_is_limited_to_the_same_sentence() -> None:
    assert _contains_unsafe_action("Khong leo len hang rao. Tre leo len hang rao.")
    assert not _contains_unsafe_action("Khong leo len hang rao. Tre quan sat ngoai vuon.")


def test_story_client_refuses_the_retired_first_story_activity_shape() -> None:
    # FEAT-092: the first story carries ``primary_activity`` with its hash; an input that still
    # has the earlier ``activity`` object or raw context entries is refused before any dispatch.
    worker_input = {
        "schema_version": "sketch2life.story-generation-input.v3",
        "role": "PARENT",
        "language": "vi",
        "confirmed_subject": "rounded shapes",
        "understanding_revision": 1,
        "drawing_sha256": "a" * 64,
        "visible_features": ["round outline"],
        "child_age_months": 60,
        "context_revision": 1,
        "adult_confirmed_idea": "",
        "activity": {"title": "Observe a round shape", "source": "AI_DRAFT"},
        "lesson_direction": None,
        "context_entries": [],
    }

    with pytest.raises(ValueError, match="does not match the approved input contract"):
        ModalStoryFunctionClient(volume=object(), function=object()).generate(
            {"worker_input": worker_input}
        )
