from __future__ import annotations

import asyncio
import logging
from typing import Any

import pytest
from fastapi import HTTPException
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.requests import Request

import sketch2life.interfaces.http.app as app_module
import sketch2life.interfaces.http.be1_runtime as runtime_module
import sketch2life.interfaces.http.routers.parent_ai as parent_ai
from sketch2life.application.ports.parent_story_runs import ParentStoryRunError
from sketch2life.infrastructure.config.settings import (
    CoreDatabaseSettings,
    Settings,
    get_core_database_settings,
    get_settings,
)


@pytest.mark.parametrize("operation", ("drawing", "story"))
def test_delete_pending_failure_guard_is_forwarded_as_http_409(operation: str) -> None:
    class _Repository:
        def fail_drawing_analysis(self, **_kwargs: Any) -> None:
            raise ParentStoryRunError(409, "INVALID_STATE_TRANSITION")

        def fail_story_revision(self, **_kwargs: Any) -> None:
            raise ParentStoryRunError(409, "INVALID_STATE_TRANSITION")

    with pytest.raises(HTTPException) as blocked:
        parent_ai._fail_story_run(
            _Repository(), operation=operation, principal=object(), run_id="run"
        )
    assert blocked.value.status_code == 409
    assert blocked.value.detail == {"code": "INVALID_STATE_TRANSITION"}


def test_artwork_route_rechecks_the_state_before_the_first_put_object(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """FR-C-08 (port design §7): a run purged after the input read gets no object."""
    from types import SimpleNamespace

    from sketch2life.contracts.schemas.modal_ai import ParentDrawingAnalysisRequestV1

    puts: list[str] = []

    class _Repository:
        def read_current_input(self, **_kwargs: Any) -> Any:
            return SimpleNamespace(original_asset_ref=None, input_revision=1)

        def ensure_accepting_artwork(self, **_kwargs: Any) -> None:
            raise ParentStoryRunError(409, "INVALID_STATE_TRANSITION")

    class _Storage:
        def put_object(self, key: str, *_args: Any, **_kwargs: Any) -> None:
            puts.append(key)

    scanner = SimpleNamespace(
        scan=lambda _body: SimpleNamespace(
            verdict="CLEAN", scanner_name="fixture", scanner_version="1"
        )
    )
    monkeypatch.setattr(parent_ai, "_require_parent", lambda *_args: None)
    monkeypatch.setattr(parent_ai, "_require_modal_dev", lambda: None)
    monkeypatch.setattr(parent_ai, "SqlParentStoryRunRepository", lambda _db: _Repository())
    monkeypatch.setattr(
        parent_ai,
        "prepare_drawing_input",
        lambda **_kwargs: SimpleNamespace(drawing_png=b"png", drawing_sha256="a" * 64),
    )
    state = SimpleNamespace(lesson_document_scanner=scanner, lesson_library_storage=_Storage())
    request = SimpleNamespace(
        state=SimpleNamespace(story_request_id="drawing-preflight-test"),
        app=SimpleNamespace(state=state),
    )
    payload = ParentDrawingAnalysisRequestV1.model_validate(
        {
            "story_run_id": "22222222-2222-4222-8222-222222222222",
            "media_type": "image/png",
            "image_base64": "iVBORw0KGgoAAAANSUhEUgAAAAEAAAAB",
        }
    )
    with pytest.raises(HTTPException) as refused:
        parent_ai.analyze_drawing(
            payload=payload,
            request=request,  # type: ignore[arg-type]
            principal=object(),  # type: ignore[arg-type]
            db=object(),  # type: ignore[arg-type]
        )
    assert refused.value.status_code == 409
    assert refused.value.detail == {
        "code": "INVALID_STATE_TRANSITION",
        "request_id": "drawing-preflight-test",
    }
    assert puts == []


def test_drawing_scanner_failure_is_logged_without_sensitive_exception_text(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    from types import SimpleNamespace

    from sketch2life.contracts.schemas.modal_ai import ParentDrawingAnalysisRequestV1

    class _Repository:
        def read_current_input(self, **_kwargs: Any) -> Any:
            return SimpleNamespace(original_asset_ref=None, input_revision=1)

    def fail_scan(_body: Any) -> Any:
        raise RuntimeError("private-image-and-token-sentinel")

    monkeypatch.setattr(parent_ai, "_require_parent", lambda *_args: None)
    monkeypatch.setattr(parent_ai, "_require_modal_dev", lambda: None)
    monkeypatch.setattr(parent_ai, "SqlParentStoryRunRepository", lambda _db: _Repository())
    state = SimpleNamespace(
        lesson_document_scanner=SimpleNamespace(scan=fail_scan),
        lesson_library_storage=object(),
    )
    request = SimpleNamespace(
        state=SimpleNamespace(story_request_id="drawing-scan-test"),
        app=SimpleNamespace(state=state),
    )
    payload = ParentDrawingAnalysisRequestV1.model_validate(
        {
            "story_run_id": "22222222-2222-4222-8222-222222222222",
            "media_type": "image/png",
            "image_base64": "iVBORw0KGgoAAAANSUhEUgAAAAEAAAAB",
        }
    )

    with caplog.at_level(logging.WARNING, logger=parent_ai.__name__), pytest.raises(
        HTTPException
    ) as failed:
        parent_ai.analyze_drawing(
            payload=payload,
            request=request,  # type: ignore[arg-type]
            principal=object(),  # type: ignore[arg-type]
            db=object(),  # type: ignore[arg-type]
        )

    assert failed.value.status_code == 503
    assert failed.value.detail == {
        "code": "PARENT_ARTWORK_SCAN_UNAVAILABLE",
        "request_id": "drawing-scan-test",
    }
    assert "stage=malware_scan" in caplog.text
    assert "exception_type=RuntimeError" in caplog.text
    assert "private-image-and-token-sentinel" not in caplog.text
    assert "image_base64" not in caplog.text


def test_artwork_guard_uses_parent_error_envelope_only_on_its_route(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setitem(Settings.model_config, "env_file", None)
    monkeypatch.setitem(CoreDatabaseSettings.model_config, "env_file", None)
    monkeypatch.setattr(
        app_module,
        "get_settings",
        lambda: Settings(env="test", _env_file=None),
    )
    monkeypatch.setattr(
        runtime_module,
        "get_core_database_settings",
        lambda: type("DatabaseSettings", (), {"database_url": None})(),
    )
    get_settings.cache_clear()
    get_core_database_settings.cache_clear()
    try:
        application = app_module.create_app()
        handler = application.exception_handlers[StarletteHTTPException]

        def response_for(path: str):
            request = Request(
                {
                    "type": "http",
                    "method": "POST",
                    "path": path,
                    "headers": [],
                    "query_string": b"",
                    "server": ("testserver", 80),
                    "client": ("testclient", 50000),
                    "scheme": "http",
                    "http_version": "1.1",
                }
            )
            request.state.story_request_id = "guard-request"
            return asyncio.run(
                handler(
                    request,
                    HTTPException(status_code=409, detail={"code": "INVALID_STATE_TRANSITION"}),
                )
            )

        artwork = response_for("/api/parent/v1/ai/drawing-understandings")
        body = artwork.body
        assert artwork.status_code == 409
        assert b'"code":"INVALID_STATE_TRANSITION"' in body
        assert b'"correlation_id":"guard-request"' in body
        assert b'"detail"' not in body

        unrelated = response_for("/api/parent/v1/ai/sketch-guides")
        assert unrelated.status_code == 409
        assert b'"detail"' in unrelated.body
    finally:
        get_settings.cache_clear()
        get_core_database_settings.cache_clear()


def _run_legacy_route(
    monkeypatch: pytest.MonkeyPatch, fields: dict[str, Any], prior_refusal: str | None = None
) -> tuple[Any, list[tuple[str, Any]], dict[str, bytes]]:
    from types import SimpleNamespace

    from sketch2life.contracts.schemas.modal_ai import ParentDrawingAnalysisRequestV1

    calls: list[tuple[str, Any]] = []
    objects: dict[str, bytes] = {}

    class _Repository:
        def read_current_input(self, **_kwargs: Any) -> Any:
            return SimpleNamespace(original_asset_ref=None, input_revision=1)

        def ensure_accepting_artwork(self, **_kwargs: Any) -> None:
            return None

        def drawing_prior_refusal(self, **_kwargs: Any) -> str | None:
            return prior_refusal

        def attach_artwork(self, **_kwargs: Any) -> None:
            return None

        def record_understanding(self, **kwargs: Any) -> int:
            calls.append(("understanding", kwargs))
            return 1

        def fail_drawing_analysis_recoverable(self, **kwargs: Any) -> bool:
            calls.append(("recoverable", kwargs))
            return True

        def fail_drawing_analysis(self, **kwargs: Any) -> None:
            calls.append(("terminal", kwargs))

    class _Storage:
        def put_object(self, key: str, *_args: Any, **_kwargs: Any) -> None:
            objects[key] = b"x"

        def delete_object(self, key: str) -> None:
            objects.pop(key, None)

    result = {
        "adult_confirmation_required": True,
        "candidate_subject": "paper kite",
        "visible_features": ["long tail"],
        "is_drawing": True,
        "has_text": False,
        "text": "",
        **fields,
    }
    client = SimpleNamespace(
        invoke=lambda _prepared: SimpleNamespace(
            output={"result": result, "model": None}, call_id="fc-test", elapsed_seconds=0.1
        )
    )
    scanner = SimpleNamespace(
        scan=lambda _body: SimpleNamespace(
            verdict="CLEAN", scanner_name="fixture", scanner_version="1"
        )
    )
    monkeypatch.setattr(parent_ai, "_require_parent", lambda *_args: None)
    monkeypatch.setattr(parent_ai, "_require_modal_dev", lambda: None)
    monkeypatch.setattr(parent_ai, "SqlParentStoryRunRepository", lambda _db: _Repository())
    monkeypatch.setattr(parent_ai, "ModalDrawingFunctionClient", lambda: client)
    monkeypatch.setattr(
        parent_ai,
        "prepare_drawing_input",
        lambda **_kwargs: SimpleNamespace(drawing_png=b"png", drawing_sha256="a" * 64),
    )
    state = SimpleNamespace(lesson_document_scanner=scanner, lesson_library_storage=_Storage())
    request = SimpleNamespace(
        state=SimpleNamespace(story_request_id="drawing-input-check"),
        app=SimpleNamespace(state=state),
    )
    payload = ParentDrawingAnalysisRequestV1.model_validate(
        {
            "story_run_id": "22222222-2222-4222-8222-222222222222",
            "media_type": "image/png",
            "image_base64": "iVBORw0KGgoAAAANSUhEUgAAAAEAAAAB",
        }
    )
    try:
        outcome: Any = parent_ai.analyze_drawing(
            payload=payload,
            request=request,  # type: ignore[arg-type]
            principal=object(),  # type: ignore[arg-type]
            db=object(),  # type: ignore[arg-type]
        )
    except HTTPException as exc:
        outcome = exc
    return outcome, calls, objects


@pytest.mark.parametrize(
    ("fields", "code"),
    [
        ({"is_drawing": False, "visible_features": []}, "DRAWING_NOT_A_DRAWING"),
        ({"has_text": True, "text": "0901 234 567"}, "DRAWING_PERSONAL_DATA"),
    ],
)
def test_the_legacy_route_refuses_and_deletes_before_storing_anything(
    monkeypatch: pytest.MonkeyPatch, fields: dict[str, Any], code: str
) -> None:
    refused, calls, objects = _run_legacy_route(monkeypatch, fields)

    assert refused.status_code == 422
    assert refused.detail["code"] == code
    assert [name for name, _ in calls] == ["recoverable"]
    assert calls[0][1]["error_code"] == code
    assert calls[0][1]["expected_input_revision"] == 2
    assert objects == {}
    assert "0901" not in repr((refused.detail, calls))


def test_the_legacy_route_treats_missing_check_fields_as_a_technical_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    refused, calls, objects = _run_legacy_route(monkeypatch, {"is_drawing": None})

    assert refused.status_code == 502
    assert refused.detail["code"] == "MODAL_OUTPUT_CONTRACT_INVALID"
    assert [name for name, _ in calls] == ["terminal"]
    assert len(objects) == 2


def test_the_legacy_route_never_stores_or_returns_the_picture_text(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    body, calls, objects = _run_legacy_route(
        monkeypatch, {"has_text": True, "text": "invented title"}
    )

    assert [name for name, _ in calls] == ["understanding"]
    for surface in (body, calls):
        assert "invented title" not in repr(surface)
        assert "is_drawing" not in repr(surface) and "has_text" not in repr(surface)
    assert len(objects) == 2


def test_the_legacy_route_refuses_a_prior_drawing_refusal(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    refused, calls, objects = _run_legacy_route(monkeypatch, {}, "DRAWING_PERSONAL_DATA")

    assert refused.status_code == 422
    assert refused.detail["code"] == "DRAWING_PERSONAL_DATA"
    assert [name for name, _ in calls] == ["recoverable"]
    assert calls[0][1]["error_code"] == "DRAWING_PERSONAL_DATA"
    evidence = calls[0][1]["g1_evidence"]
    assert evidence.verdict == "UNSAFE"
    assert evidence.reason_code == "DRAWING_PERSONAL_DATA"
    assert objects == {}
