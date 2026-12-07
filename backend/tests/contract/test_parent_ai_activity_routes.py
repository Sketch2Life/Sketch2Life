from __future__ import annotations

from collections.abc import Iterator
from dataclasses import replace
from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi.testclient import TestClient

import sketch2life.interfaces.http.app as app_module
import sketch2life.interfaces.http.be1_runtime as runtime_module
import sketch2life.interfaces.http.routers.parent_ai as parent_ai
from sketch2life.application.ports.identity import VerifiedPrincipal
from sketch2life.application.ports.parent_activity_catalog import ParentActivityLesson
from sketch2life.application.ports.parent_activity_suggestion_sets import ActivitySelectionOutcome
from sketch2life.application.ports.parent_story_runs import ParentActivitySuggestionReservation
from sketch2life.infrastructure.config.settings import Settings
from sketch2life.interfaces.http.be1_runtime import get_db, get_verified_adult

_ISSUER = "activity-contract-issuer"
_PRINCIPAL = VerifiedPrincipal("parent-subject", _ISSUER, frozenset())
_RUN_ID = "55555555-5555-4555-8555-555555555555"
_SET_ID = "66666666-6666-4666-8666-666666666666"
_SELECTION_ID = "77777777-7777-4777-8777-777777777777"


def _catalog_activity(title: str) -> dict[str, str]:
    return {
        "title": title,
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
    }


def _drafts() -> list[dict[str, str]]:
    return [
        _catalog_activity("Quan sat canh buom"),
        {
            "title": "Ve duong bay cua buom",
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


def _worker_output() -> dict[str, Any]:
    return {
        "schema_version": "sketch2life.parent-activity-suggestions.v2",
        "decision": "NO_MATCH",
        "selected_candidates": [],
        "no_match_reason": "No suitable catalog activity was found.",
        "age_band_months": "72-107",
        "fallback_activities": _drafts(),
    }


class _Repository:
    def __init__(self) -> None:
        self.reservation = ParentActivitySuggestionReservation(
            run_id=_RUN_ID,
            suggestion_set_id=_SET_ID,
            set_revision=4,
            understanding_revision=2,
            input_revision=1,
            context_revision=1,
            context_snapshot={"age_months": 84, "topic": "buom parent@example.test"},
            subject_label="con buom",
            visible_features=("canh buom nhieu mau",),
            lesson_pin_snapshot=None,
            excluded_candidate_keys=(),
            excluded_activities=(),
            receipt_id="receipt-1",
        )
        self.completed: list[dict[str, Any]] = []
        self.failed: list[dict[str, Any]] = []

    def reserve_activity_suggestion_set(self, **_kwargs: Any) -> Any:
        return self.reservation

    def complete_activity_suggestion_set(self, *, response: Any, **_kwargs: Any) -> dict[str, Any]:
        body = dict(response)
        self.completed.append(body)
        return body

    def fail_activity_suggestion_set(self, **kwargs: Any) -> None:
        self.failed.append(kwargs)


class _Catalog:
    def __init__(self) -> None:
        self.lessons: list[ParentActivityLesson] = []

    def list_accessible_lessons(self, **_kwargs: Any) -> list[ParentActivityLesson]:
        return self.lessons


class _SelectionService:
    def __init__(self) -> None:
        self.selection_outcome = ActivitySelectionOutcome(
            receipt_body={
                "contract": "ParentActivitySelectionReceiptV1",
                "request_id": "88888888-8888-4888-8888-888888888888",
                "story_run_id": _RUN_ID,
                "suggestion_set_id": _SET_ID,
                "activity_selection_id": _SELECTION_ID,
                "selection_revision": 1,
                "understanding_revision": 2,
                "activity_index": 1,
                "activity_snapshot_sha256": "a" * 64,
                "persisted_at": datetime(2026, 11, 25, tzinfo=UTC),
            }
        )
        self.selection_call: dict[str, Any] | None = None

    def select_suggestion_set_activity(self, **kwargs: Any) -> ActivitySelectionOutcome:
        self.selection_call = kwargs
        return self.selection_outcome


class _Model:
    """Stands in for the Modal client: each call takes the next answer or raises it."""

    def __init__(self, *answers: Any) -> None:
        self.answers = list(answers)
        self.calls: list[tuple[str, dict[str, Any]]] = []

    def __call__(self) -> _Model:
        return self

    def invoke(self, workload: str, request_data: dict[str, Any]) -> Any:
        self.calls.append((workload, request_data))
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return SimpleNamespace(
            output={"result": answer}, call_id="fc-activity-contract", elapsed_seconds=0.1
        )


class _Harness:
    def __init__(self) -> None:
        self.settings: Any = None
        self.repository = _Repository()
        self.selection = _SelectionService()
        self.catalog = _Catalog()


@pytest.fixture
def harness(monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[TestClient, _Harness]]:
    monkeypatch.setitem(Settings.model_config, "env_file", None)
    settings = Settings(
        env="test",
        auth_provider="firebase",
        firebase_project_id="activity-contract-project",
        ai_provider="modal_dev",
        _env_file=None,  # type: ignore[call-arg]
    )
    state = _Harness()
    state.settings = settings
    # The app is composed without the Modal workers (they need a database and storage); the
    # router reads ``state.settings``, so the route itself runs in modal_dev.
    composed = settings.model_copy(update={"ai_provider": "disabled"})
    monkeypatch.setattr(app_module, "get_settings", lambda: composed)
    monkeypatch.setattr(parent_ai, "get_settings", lambda: state.settings)
    monkeypatch.setattr(
        runtime_module,
        "get_core_database_settings",
        lambda: SimpleNamespace(database_url=None),
    )
    monkeypatch.setattr(parent_ai, "_require_parent", lambda _db, _principal: None)
    monkeypatch.setattr(parent_ai, "SqlParentStoryRunRepository", lambda _db: state.repository)
    monkeypatch.setattr(parent_ai, "get_lesson_library_service", lambda _request, _db: None)
    monkeypatch.setattr(
        parent_ai, "LessonLibraryParentActivityCatalogAdapter", lambda _library: state.catalog
    )
    monkeypatch.setattr(parent_ai, "SqlParentActivitySuggestionSetRepository", lambda _db: None)
    monkeypatch.setattr(
        parent_ai, "_activity_selection_service", lambda *_args: state.selection
    )
    monkeypatch.setattr(parent_ai, "schedule_first_story", lambda *_args: None)
    application = app_module.create_app()
    application.dependency_overrides[get_verified_adult] = lambda: _PRINCIPAL
    application.dependency_overrides[get_db] = lambda: SimpleNamespace(commit=lambda: None)
    try:
        with TestClient(application, raise_server_exceptions=False) as client:
            yield client, state
    finally:
        application.dependency_overrides.clear()


def _post_suggestions(client: TestClient, *, key: str = "suggestions-key"):
    return client.post(
        f"/api/parent/v1/ai/story-runs/{_RUN_ID}/activity-suggestions",
        headers={"Idempotency-Key": key},
        json={"expected_understanding_revision": 2},
    )


def _model(monkeypatch: pytest.MonkeyPatch, *answers: Any) -> _Model:
    model = _Model(*answers)
    monkeypatch.setattr(parent_ai, "ModalJsonFunctionClient", model)
    return model


def _unsafe_output() -> dict[str, Any]:
    output = _worker_output()
    output["fallback_activities"][0]["title"] = "Tre leo len hang rao"
    return output


def _pin() -> dict[str, Any]:
    return {
        "schema_version": "sketch2life.parent-lesson-pin.v1",
        "lesson_id": "99999999-9999-4999-8999-999999999999",
        "title": "Bai hoc ve buom",
        "topic": "buom",
        "drawing_subject": "con buom",
        "version_id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
        "version_no": 1,
        "content_sha256": "b" * 64,
        "target_age_band_ref": "age-72-107-months-v1",
        "target_age_band_version": 1,
        "activities": [_catalog_activity("Quan sat canh buom")],
    }


def test_a_catalog_without_a_match_returns_three_gated_drafts_from_a_sanitized_request(
    harness: tuple[TestClient, _Harness], monkeypatch: pytest.MonkeyPatch
) -> None:
    client, state = harness
    model = _model(monkeypatch, _worker_output())

    response = _post_suggestions(client)

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["selection_mode"] == "AI_GENERATED_FALLBACK"
    assert body["catalog_candidate_count"] == 0
    assert body["modal_call_id"] == "fc-activity-contract"
    assert [item["source"] for item in body["activities"]] == ["AI_GENERATED_DRAFT"] * 3
    assert all(item["source_lesson_id"] is None for item in body["activities"])
    assert all(item["source_lesson_version_id"] is None for item in body["activities"])
    assert len(model.calls) == 1 and model.calls[0][0] == "parent.activity.suggest"
    worker_input = model.calls[0][1]
    assert worker_input["age_band_months"] == "72-107"
    assert worker_input["candidate_activities"] == []
    assert "age_months" not in worker_input
    assert "parent@example.test" not in str(worker_input)
    assert state.repository.failed == []


def test_a_pinned_lesson_is_returned_without_a_model_call(
    harness: tuple[TestClient, _Harness], monkeypatch: pytest.MonkeyPatch
) -> None:
    client, state = harness
    state.repository.reservation = replace(state.repository.reservation, lesson_pin_snapshot=_pin())
    model = _model(monkeypatch)

    response = _post_suggestions(client)

    assert response.status_code == 200, response.text
    assert response.json()["selection_mode"] == "CATALOG_SELECTION"
    assert [item["source"] for item in response.json()["activities"]] == ["PINNED_LESSON"]
    assert model.calls == []


def test_a_draft_refused_by_the_gate_is_asked_once_more(
    harness: tuple[TestClient, _Harness], monkeypatch: pytest.MonkeyPatch
) -> None:
    client, state = harness
    model = _model(monkeypatch, _unsafe_output(), _worker_output())

    response = _post_suggestions(client)

    assert response.status_code == 200, response.text
    assert len(model.calls) == 2 and state.repository.failed == []


def test_two_refused_answers_end_in_a_recorded_quality_rejection(
    harness: tuple[TestClient, _Harness], monkeypatch: pytest.MonkeyPatch
) -> None:
    client, state = harness
    model = _model(monkeypatch, _unsafe_output(), _unsafe_output())

    response = _post_suggestions(client)

    assert response.status_code == 502
    assert response.json()["detail"]["code"] == "PARENT_ACTIVITY_QUALITY_GATE_REJECTED"
    assert len(model.calls) == 2 and state.repository.completed == []
    assert [item["response_status"] for item in state.repository.failed] == [502]


def test_fewer_than_three_drafts_are_refused_and_asked_once_more(
    harness: tuple[TestClient, _Harness], monkeypatch: pytest.MonkeyPatch
) -> None:
    client, state = harness
    short = _worker_output()
    short["fallback_activities"] = short["fallback_activities"][:2]
    model = _model(monkeypatch, short, short)

    response = _post_suggestions(client)

    assert response.status_code == 502
    assert response.json()["detail"]["code"] == "PARENT_ACTIVITY_QUALITY_GATE_REJECTED"
    assert len(model.calls) == 2 and state.repository.completed == []


@pytest.mark.parametrize(
    ("failure", "status", "code"),
    [
        (
            parent_ai.ModalFunctionOutcomeUnknown("fc-timeout"),
            504,
            "PARENT_ACTIVITY_OUTCOME_UNKNOWN",
        ),
        (
            parent_ai.ModalFunctionExecutionFailed("MODAL_REMOTE_FAILED"),
            502,
            "MODAL_REMOTE_FAILED",
        ),
        (
            parent_ai.ModalFunctionExecutionFailed("MODAL_MODEL_OUTPUT_INCOMPLETE_TEXT"),
            502,
            "PARENT_ACTIVITY_QUALITY_GATE_REJECTED",
        ),
        (RuntimeError("boom"), 504, "PARENT_ACTIVITY_OUTCOME_UNKNOWN"),
    ],
)
def test_a_failing_model_gives_no_activities_and_records_the_failure(
    harness: tuple[TestClient, _Harness],
    monkeypatch: pytest.MonkeyPatch,
    failure: Exception,
    status: int,
    code: str,
) -> None:
    client, state = harness
    model = _model(monkeypatch, failure)

    response = _post_suggestions(client)

    assert response.status_code == status
    assert response.json()["detail"]["code"] == code
    assert len(model.calls) == 1 and state.repository.completed == []
    assert [(item["error_code"], item["response_status"]) for item in state.repository.failed] == [
        (code, status)
    ]


def test_disabled_ai_makes_no_call_and_records_the_failure(
    harness: tuple[TestClient, _Harness], monkeypatch: pytest.MonkeyPatch
) -> None:
    client, state = harness
    state.settings = state.settings.model_copy(update={"ai_provider": "disabled"})
    model = _model(monkeypatch)

    response = _post_suggestions(client)

    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "MODAL_AI_NOT_ENABLED"
    assert model.calls == []
    assert [item["response_status"] for item in state.repository.failed] == [503]


def test_activity_selection_returns_the_persisted_receipt_and_uses_idempotency_key(
    harness: tuple[TestClient, _Harness]
) -> None:
    client, state = harness
    response = client.post(
        f"/api/parent/v1/ai/story-runs/{_RUN_ID}/activity-selection",
        headers={"Idempotency-Key": "selection-key"},
        json={
            "suggestion_set_id": _SET_ID,
            "expected_understanding_revision": 2,
            "activity_index": 1,
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body == {
        "contract": "ParentActivitySelectionReceiptV1",
        "request_id": "88888888-8888-4888-8888-888888888888",
        "story_run_id": _RUN_ID,
        "suggestion_set_id": _SET_ID,
        "activity_selection_id": _SELECTION_ID,
        "selection_revision": 1,
        "understanding_revision": 2,
        "activity_index": 1,
        "activity_snapshot_sha256": "a" * 64,
        "persisted_at": "2026-11-25T00:00:00Z",
    }
    assert state.selection.selection_call is not None
    assert state.selection.selection_call["idempotency_key"] == "selection-key"
    assert state.selection.selection_call["suggestion_set_id"] == _SET_ID


def test_openapi_publishes_the_versioned_activity_request_and_response_shapes(
    harness: tuple[TestClient, _Harness],
) -> None:
    client, _state = harness
    spec = client.app.openapi()  # type: ignore[attr-defined]
    schemas = spec["components"]["schemas"]
    suggestions = spec["paths"][
        "/api/parent/v1/ai/story-runs/{run_id}/activity-suggestions"
    ]["post"]
    selection = spec["paths"][
        "/api/parent/v1/ai/story-runs/{run_id}/activity-selection"
    ]["post"]

    assert set(schemas["ParentActivitySuggestionsRequestV1"]["properties"]) == {
        "expected_understanding_revision",
        "reuse_latest",
    }
    assert schemas["ParentActivitySuggestionSetV1"]["properties"]["activities"]["maxItems"] == 24
    selection_request_ref = selection["requestBody"]["content"]["application/json"]["schema"][
        "$ref"
    ]
    selection_request_name = selection_request_ref.rsplit("/", maxsplit=1)[-1]
    assert set(schemas[selection_request_name]["properties"]) == {
        "suggestion_set_id",
        "expected_understanding_revision",
        "activity_index",
    }
    assert set(schemas["ParentActivitySelectionReceiptV1"]["properties"]) >= {
        "suggestion_set_id",
        "activity_selection_id",
        "selection_revision",
    }
    for operation in (suggestions, selection):
        key = next(
            parameter
            for parameter in operation["parameters"]
            if parameter["name"] == "Idempotency-Key"
        )
        assert key["required"] is True and key["schema"]["maxLength"] == 200
