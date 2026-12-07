"""FEAT-093 M1: the stored drawing candidate keeps the worker's main and secondary subjects."""

from __future__ import annotations

import pytest

from sketch2life.application.parent_subject_roles import present_candidate
from sketch2life.application.ports.parent_story_inputs import DrawingAnalysisResult
from sketch2life.infrastructure.story_inputs.runner import candidate_from_result

RAW = {
    "understanding_schema": "sketch2life.drawing-understanding.v2",
    "candidate_subject": "con gà con",
    "visible_features": ["lông vàng", "mào đỏ"],
    "confidence": 0.9,
    "main_subject": {
        "label": "con gà con",
        "visible_features": ["lông vàng", "mào đỏ"],
        "facing": "right",
        "box": [4, 3, 17, 18],
    },
    "secondary_subjects": [
        {"label": "mặt trời", "visible_features": ["tia cam"], "box": [0, 0, 5, 5]},
        {"label": "cỏ", "visible_features": [], "box": [0, 16, 20, 20]},
    ],
}


def _result(raw):
    return DrawingAnalysisResult(
        subject="con gà con",
        visible_features=("lông vàng", "mào đỏ"),
        confidence=0.9,
        raw_candidate=raw,
    )


def test_main_and_secondary_subjects_are_stored_with_stable_entity_ids() -> None:
    candidate, subject, confidence = candidate_from_result(_result(RAW))

    assert subject == "con gà con" and confidence == 0.9
    assert candidate["main_subject"]["entity_id"] == "main"
    assert candidate["main_subject"]["box"] == [4, 3, 17, 18]
    assert [item["entity_id"] for item in candidate["secondary_subjects"]] == ["sec-1", "sec-2"]
    assert candidate["decision"] == "REVIEW_REQUIRED"


def test_the_client_view_lists_entities_without_boxes() -> None:
    candidate, _subject, _confidence = candidate_from_result(_result(RAW))

    shown = present_candidate(candidate)

    assert [(item["entity_id"], item["suggested_role"]) for item in shown["entities"]] == [
        ("main", "main"),
        ("sec-1", "secondary"),
        ("sec-2", "secondary"),
    ]
    assert "main_subject" not in shown and "secondary_subjects" not in shown
    assert "box" not in repr(shown)


def test_an_analysis_without_subjects_keeps_the_legacy_single_subject_shape() -> None:
    candidate, _subject, _confidence = candidate_from_result(_result(None))

    assert "main_subject" not in candidate and "secondary_subjects" not in candidate
    assert present_candidate(candidate)["entities"] == []


def test_an_invalid_box_falls_back_to_the_single_subject_shape() -> None:
    raw = {**RAW, "main_subject": {**RAW["main_subject"], "box": [4, 3, 17]}}

    candidate, _subject, _confidence = candidate_from_result(_result(raw))

    assert "main_subject" not in candidate


def test_the_client_view_marks_scenery_unused_and_exposes_needs_choice() -> None:
    candidate, _subject, _confidence = candidate_from_result(_result(RAW))

    shown = present_candidate(candidate, intent_terms=["gà con ở nông trại"])

    by_id = {item["entity_id"]: item for item in shown["entities"]}
    assert by_id["main"]["suggested_role"] == "main" and by_id["main"]["suggested_included"] is True
    assert by_id["sec-1"]["suggested_included"] is False  # the sun
    assert by_id["sec-2"]["suggested_included"] is False  # the grass
    assert shown["needs_choice"] is False


def test_two_close_animals_set_needs_choice_in_the_client_view() -> None:
    raw = {
        **RAW,
        "main_subject": {**RAW["main_subject"], "label": "con mèo", "box": [1, 6, 10, 17]},
        "secondary_subjects": [
            {"label": "con chó", "visible_features": ["tai dài"], "box": [10, 6, 19, 17]}
        ],
    }
    candidate, _subject, _confidence = candidate_from_result(_result(raw))

    shown = present_candidate(candidate)

    assert shown["needs_choice"] is True


@pytest.mark.parametrize(
    ("fields", "error_code"),
    [
        ({"is_drawing": False}, "DRAWING_NOT_A_DRAWING"),
        ({"has_text": True, "text": "0901 234 567"}, "DRAWING_PERSONAL_DATA"),
        ({"has_text": True, "text": "invented title"}, None),
    ],
)
def test_the_photo_bridge_checks_the_input_and_never_persists_the_text(
    monkeypatch: pytest.MonkeyPatch, fields: dict[str, object], error_code: str | None
) -> None:
    from types import SimpleNamespace

    from sketch2life.infrastructure.ai.modal_function_client import (
        MODEL_ID,
        MODEL_REVISION,
        WORKER_OUTPUT_SCHEMA,
    )
    from sketch2life.infrastructure.story_run_lite import photo_bridge

    run_id = "22222222-2222-4222-8222-222222222222"
    persisted: list[object] = []
    output = {
        "schema_version": WORKER_OUTPUT_SCHEMA,
        "workload": "drawing.analyze",
        "job_id": "job",
        "generation_id": "generation-1",
        "attempt_id": "attempt",
        "input_sha256": "b" * 64,
        "model": {"id": MODEL_ID, "revision": MODEL_REVISION},
        "result": {
            "candidate_subject": "con rùa",
            "visible_features": ["mai tròn"],
            "decision": "NEEDS_ADULT_CONFIRMATION",
            "adult_confirmation_required": True,
            "is_drawing": True,
            "has_text": False,
            "text": "",
            **fields,
        },
    }
    prepared = SimpleNamespace(
        payload={"job_id": "job", "generation_id": "generation-1", "attempt_id": "attempt"},
        drawing_sha256="b" * 64,
    )
    guard = SimpleNamespace(
        claim=lambda: None,
        mark_sent=lambda: None,
        mark_bridge_outcome_validated=lambda: None,
        finalize=lambda *_args: True,
    )
    repository = SimpleNamespace(
        get_dispatch_context=lambda **_kwargs: {
            "run_id": run_id,
            "actor_scope_kind": photo_bridge.OwnerScopeKind.PARENT_ACCOUNT.value,
            "actor_scope_ref": "synthetic-parent-local-v1",
            "derived_asset_ref": "ref",
            "derived_sha256": "a" * 64,
            "derived_media_type": "image/png",
            "provider_job_id": "job",
            "provider_attempt_id": "attempt",
        },
        read_asset=lambda _ref: b"png",
    )
    monkeypatch.setattr(photo_bridge, "prepare_drawing_input", lambda **_kwargs: prepared)
    monkeypatch.setattr(photo_bridge, "InvocationLedger", lambda _engine: None)
    monkeypatch.setattr(photo_bridge, "InvocationLedgerGuard", lambda **_kwargs: guard)
    monkeypatch.setattr(photo_bridge, "_guard_response_ready_for_modal", lambda *_args: True)
    client = SimpleNamespace(
        invoke=lambda _prepared: SimpleNamespace(
            output=output, output_sha256="c" * 64, call_id="fc", elapsed_seconds=0.1
        )
    )
    bridge = photo_bridge.ModalFunctionPhotoVisionBridge(
        engine=object(), repository=repository, pinned_run_id=run_id, client=client
    )

    attempt = bridge.analyze(
        run_id=run_id,
        binding=SimpleNamespace(
            asset_ref="ref", sha256="a" * 64, media_type="image/png", byte_size=3
        ),
        persist_success=lambda validated: persisted.append(validated) or True,
    )

    if error_code is None:
        assert attempt.state == "SUCCEEDED"
        stored = persisted[0]
        assert "invented title" not in repr(stored)
        assert not {"is_drawing", "has_text", "text"} & set(stored.result_snapshot["result"])
        assert stored.canonical_result_sha256 == photo_bridge.document_sha256(
            photo_bridge.canonical_json(stored.result_snapshot)
        )
    else:
        assert (attempt.state, attempt.error_code) == ("FAILED", error_code)
        assert persisted == []


def test_the_stored_candidate_never_keeps_the_input_check_fields() -> None:
    from sketch2life.application.parent_subject_roles import normalize_worker_candidate

    candidate = normalize_worker_candidate(
        {
            "candidate_subject": "con rùa",
            "visible_features": ["mai tròn"],
            "confidence": 0.8,
            "is_drawing": True,
            "has_text": True,
            "text": "invented title",
        }
    )

    assert not {"is_drawing", "has_text", "text"} & set(candidate)
