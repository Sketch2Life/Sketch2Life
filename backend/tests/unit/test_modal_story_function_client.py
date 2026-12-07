from __future__ import annotations

import hashlib
import json
from contextlib import contextmanager
from io import BytesIO
from typing import Any

import pytest

from sketch2life.infrastructure.ai import modal_function_client as client_module
from sketch2life.infrastructure.ai.modal_function_client import (
    ModalFunctionExecutionFailed,
    ModalFunctionOutcomeUnknown,
    ModalJsonFunctionClient,
    ModalStoryFunctionClient,
    summarize_worker_call_logs,
)
from sketch2life.infrastructure.ai.story_generator import to_dev_story_worker_input


class _Batch:
    def __init__(self) -> None:
        self.files: dict[str, bytes] = {}

    def put_file(self, source: BytesIO, remote_path: str) -> None:
        self.files[remote_path] = source.getvalue()


class _Volume:
    def __init__(self) -> None:
        self.batch = _Batch()
        self.removed_paths: list[str] = []

    @contextmanager
    def batch_upload(self):
        yield self.batch

    def remove_file(self, path: str, *, recursive: bool) -> None:
        assert recursive
        self.removed_paths.append(path)


class _Call:
    object_id = "fc-story-test-0001"

    def __init__(
        self, output: dict[str, Any] | None = None, error: Exception | None = None
    ) -> None:
        self.output = output
        self.error = error

    def get(self, *, timeout: float) -> dict[str, Any]:
        assert timeout > 0
        if self.error is not None:
            raise self.error
        assert self.output is not None
        return self.output


class _Function:
    def __init__(
        self,
        *,
        terminal_error: Exception | None = None,
        extra_output: dict[str, Any] | None = None,
    ) -> None:
        self.terminal_error = terminal_error
        self.extra_output = extra_output or {}
        self.call: _Call | None = None

    def spawn(self, payload: dict[str, Any]) -> _Call:
        if self.terminal_error is not None:
            self.call = _Call(error=self.terminal_error)
        else:
            self.call = _Call(
                output={
                    "schema_version": client_module.WORKER_OUTPUT_SCHEMA,
                    "workload": "story.generate",
                    "job_id": payload["job_id"],
                    "generation_id": payload["generation_id"],
                    "attempt_id": payload["attempt_id"],
                    "model": {
                        "id": client_module.STORY_MODEL_ID,
                        "revision": client_module.STORY_MODEL_REVISION,
                    },
                    "result": {"fixture": "valid"},
                    **self.extra_output,
                }
            )
        return self.call


class _EventLogger:
    def __init__(self) -> None:
        self.events: list[tuple[str, dict[str, Any]]] = []

    def info(self, event: str, **fields: Any) -> None:
        self.events.append((event, fields))

    def warning(self, event: str, **fields: Any) -> None:
        self.events.append((event, fields))

    def error(self, event: str, **fields: Any) -> None:
        self.events.append((event, fields))


def _story_context() -> dict[str, object]:
    primary_activity = {
        "title": "Quan sát lá",
        "objective": "Nhận biết hình dạng và gân lá.",
        "materials_text": "Một chiếc lá rụng.",
        "preparation_text": "Chọn chiếc lá sạch, không sắc cạnh.",
        "instructions_text": "Cùng quan sát hình dạng và đường gân trên lá.",
        "observation_notes": "Để trẻ tự mô tả điều nhìn thấy.",
        "safety_notes": "Người lớn chọn lá an toàn.",
        "activity_kind": "outdoor",
    }
    primary_activity_sha256 = hashlib.sha256(
        json.dumps(
            primary_activity,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
    ).hexdigest()
    return {
        "worker_input": {
            "schema_version": "sketch2life.story-generation-input.v3",
            "role": "PARENT",
            "language": "vi",
            "topic": "Động vật",
            "confirmed_subject": "Con bướm",
            "understanding_revision": 1,
            "drawing_sha256": "a" * 64,
            "visible_features": ["hai cặp cánh", "thân mảnh"],
            "child_age_months": 60,
            "context_revision": 1,
            "adult_confirmed_idea": "Kể đúng vòng đời của bướm.",
            "rewrite_instruction": None,
            "lesson_subject_learning_notes": "Bướm trưởng thành đẻ trứng; trứng nở thành sâu bướm.",
            "lesson_direction": None,
            "primary_activity": primary_activity,
            "primary_activity_sha256": primary_activity_sha256,
        }
    }


def test_teacher_lesson_and_director_survive_worker_contract() -> None:
    context = _story_context()
    original = context["worker_input"]
    original.update({
        "role": "TEACHER",
        "lesson_direction": "Follow the lesson.",
        "rewrite_instruction": "Keep the ending gentle.",
        "learning": {"direction": True},
    })
    mapped = to_dev_story_worker_input(original)
    volume = _Volume()
    client = ModalStoryFunctionClient(
        volume=volume, function=_Function(extra_output={"learning": {}})
    )
    client.generate({"worker_input": mapped})
    request = next(
        value for path, value in volume.batch.files.items() if path.endswith("request.json")
    )
    sent = json.loads(request)
    assert sent["role"] == "PARENT"
    for key in ("lesson_direction", "lesson_subject_learning_notes", "primary_activity",
                "rewrite_instruction", "learning"):
        assert sent[key] == original[key]


def test_story_manifest_uses_generic_modal_ai_request_schema() -> None:
    volume = _Volume()
    function = _Function()
    result, call_id = ModalStoryFunctionClient(volume=volume, function=function).generate(
        _story_context()
    )

    manifest_path, manifest_bytes = next(
        (path, data)
        for path, data in volume.batch.files.items()
        if path.endswith("input/manifest.json")
    )
    request_path, request_bytes = next(
        (path, data)
        for path, data in volume.batch.files.items()
        if path.endswith("input/request.json")
    )
    manifest = json.loads(manifest_bytes)
    request = json.loads(request_bytes)

    assert manifest["schema_version"] == "sketch2life.modal.ai-request.v1"
    assert manifest["asset"] == {
        "path": "input/request.json",
        "content_type": "application/json",
        "size_bytes": len(request_bytes),
        "sha256": hashlib.sha256(request_bytes).hexdigest(),
    }
    assert request["schema_version"] == "sketch2life.story-generation-input.v3"
    assert request["topic"] == "Động vật"
    assert request["lesson_subject_learning_notes"].startswith("Bướm trưởng thành")
    assert request["primary_activity"]["title"] == "Quan sát lá"
    assert request["primary_activity_sha256"] == hashlib.sha256(
        json.dumps(
            request["primary_activity"],
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
    ).hexdigest()
    assert call_id == "fc-story-test-0001"
    assert result == {
        "fixture": "valid",
        "_safety_checker": None,
        "_staging": None,
        "_staging_issue": "STAGING_ABSENT",
    }
    assert manifest_path.rsplit("/", 1)[0] == request_path.rsplit("/", 1)[0]
    assert volume.removed_paths == [
        manifest_path.lstrip("/").rsplit("input/manifest.json", 1)[0] + "input"
    ]


def test_teacher_adapter_mapping_passes_the_unchanged_modal_client_validator() -> None:
    teacher_input = _story_context()["worker_input"]
    assert isinstance(teacher_input, dict)
    teacher_input.update(
        role="TEACHER",
        topic="Vẽ bằng ngón tay",
        lesson_subject_learning_notes=None,
        lesson_direction="Mục tiêu: Nhận biết hình tròn",
    )

    mapped = to_dev_story_worker_input(teacher_input)
    expected_keys = {
        "schema_version",
        "role",
        "language",
        "topic",
        "confirmed_subject",
        "understanding_revision",
        "drawing_sha256",
        "visible_features",
        "child_age_months",
        "context_revision",
        "adult_confirmed_idea",
        "rewrite_instruction",
        "lesson_subject_learning_notes",
        "lesson_direction",
        "primary_activity",
        "primary_activity_sha256",
    }
    assert set(mapped) == expected_keys
    assert mapped["role"] == "PARENT"
    assert mapped["lesson_subject_learning_notes"] is None
    assert "learning" not in mapped

    volume = _Volume()
    function = _Function()
    ModalStoryFunctionClient(volume=volume, function=function).generate(
        {"worker_input": mapped}
    )
    request_bytes = next(
        data for path, data in volume.batch.files.items() if path.endswith("input/request.json")
    )
    assert json.loads(request_bytes) == mapped
    assert function.call is not None


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("topic", "x" * 121),
        ("lesson_subject_learning_notes", "x" * 5001),
        ("lesson_direction", "x" * 2001),
    ],
)
def test_story_client_rejects_unbounded_context_before_dispatch(
    field: str, value: str
) -> None:
    volume = _Volume()
    function = _Function()
    context = _story_context()
    worker_input = context["worker_input"]
    assert isinstance(worker_input, dict)
    worker_input[field] = value

    with pytest.raises(ValueError, match="Parent role or SRS limits"):
        ModalStoryFunctionClient(volume=volume, function=function).generate(context)

    assert function.call is None
    assert volume.batch.files == {}


def test_known_modal_schema_rejection_is_terminal_not_unknown() -> None:
    volume = _Volume()
    terminal_error = RuntimeError("WorkerContractError: MODAL_SCHEMA_UNSUPPORTED")
    terminal_error.__line_cache__ = {}  # Modal's remote traceback metadata
    function = _Function(terminal_error=terminal_error)
    client = ModalStoryFunctionClient(volume=volume, function=function)

    with pytest.raises(ModalFunctionExecutionFailed) as error:
        client.generate(_story_context())

    assert error.value.code == "STORY_INPUT_CONTRACT_INVALID"
    assert volume.removed_paths


def test_story_spawn_exception_is_logged_without_provider_text_and_stays_unknown(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class _SpawnFailure:
        def spawn(self, _payload: dict[str, Any]) -> None:
            raise RuntimeError("private prompt and credential must not be logged")

    volume = _Volume()
    logger = _EventLogger()
    monkeypatch.setattr(client_module, "_LOGGER", logger)

    with pytest.raises(ModalFunctionOutcomeUnknown) as error:
        ModalStoryFunctionClient(volume=volume, function=_SpawnFailure()).generate(
            _story_context()
        )

    assert error.value.call_id is None
    event, fields = next(
        (event, fields)
        for event, fields in logger.events
        if event == "modal_worker_spawn_failed_ambiguous"
    )
    assert fields["stage"] == "spawn"
    assert fields["exception_type"] == "RuntimeError"
    assert fields["exception_module"] == "builtins"
    assert isinstance(fields["elapsed_ms"], int)
    assert fields["provider_call_id_present"] is False
    assert "private prompt" not in repr(logger.events)
    assert "credential" not in repr(logger.events)
    assert volume.removed_paths == []


def test_story_input_upload_failure_is_classified_before_dispatch(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class _UploadFailure(_Volume):
        @contextmanager
        def batch_upload(self):
            raise OSError("private storage URL must not be logged")
            yield self.batch

    volume = _UploadFailure()
    function = _Function()
    logger = _EventLogger()
    monkeypatch.setattr(client_module, "_LOGGER", logger)

    with pytest.raises(ModalFunctionExecutionFailed) as error:
        ModalStoryFunctionClient(volume=volume, function=function).generate(
            _story_context()
        )

    assert error.value.code == "STORY_INPUT_UPLOAD_FAILED"
    event, fields = next(
        (event, fields)
        for event, fields in logger.events
        if event == "modal_story_input_upload_failed"
    )
    assert fields["stage"] == "scratch_upload"
    assert fields["exception_type"] == "OSError"
    assert fields["provider_call_id_present"] is False
    assert "private storage URL" not in repr(logger.events)
    assert function.call is None


def test_story_client_rejects_activity_snapshot_hash_mismatch_before_dispatch() -> None:
    volume = _Volume()
    function = _Function()
    context = _story_context()
    worker_input = context["worker_input"]
    assert isinstance(worker_input, dict)
    worker_input["primary_activity"]["title"] = "Different title"

    with pytest.raises(ValueError, match="approved input contract|Parent role or SRS limits"):
        ModalStoryFunctionClient(volume=volume, function=function).generate(context)

    assert function.call is None
    assert volume.batch.files == {}


def test_modal_remote_error_is_terminal_not_unknown() -> None:
    volume = _Volume()
    remote_error = type("RemoteError", (Exception,), {"__module__": "modal.exception"})
    function = _Function(terminal_error=remote_error("remote worker failed"))
    client = ModalStoryFunctionClient(volume=volume, function=function)

    with pytest.raises(ModalFunctionExecutionFailed) as error:
        client.generate(_story_context())

    assert error.value.code == "STORY_WORKER_FAILED_TERMINAL"
    assert volume.removed_paths


@pytest.mark.parametrize(("worker_code", "reason"), [
    ("LEARNING_UNSAFE", "STORY_SAFETY_UNSAFE"),
    ("LEARNING_SAFETY_UNKNOWN", "STORY_SAFETY_UNKNOWN"),
])
def test_story_client_preserves_terminal_safety_reason(worker_code: str, reason: str) -> None:
    volume = _Volume()
    remote_error = type("RemoteError", (Exception,), {"__module__": "modal.exception"})
    function = _Function(terminal_error=remote_error(worker_code))
    client = ModalStoryFunctionClient(volume=volume, function=function)

    with pytest.raises(ModalFunctionExecutionFailed) as error:
        client.generate(_story_context())

    assert error.value.code == reason
    assert volume.removed_paths


def test_worker_log_summary_keeps_allowlisted_diagnosis_only() -> None:
    class _Logs:
        def tail(self, *, entries: int):
            assert entries == 500
            return [
                type(
                    "Entry",
                    (),
                    {
                        "message": json.dumps(
                            {
                                "schema_version": "sketch2life.modal.worker-event.v1",
                                "event": "worker_started",
                                "workload": "story.generate",
                                "job_id": "job-safe-01",
                                "stage": "worker_entrypoint",
                                "prompt": "private prompt must be discarded",
                            }
                        )
                        + "\n"
                        + json.dumps(
                            {
                                "schema_version": "sketch2life.modal.worker-event.v1",
                                "event": "worker_phase_started",
                                "workload": "story.generate",
                                "stage": "model_inference",
                                "prompt": "phase private prompt",
                            }
                        )
                        + "\n"
                        + json.dumps(
                            {
                                "schema_version": "sketch2life.modal.worker-event.v1",
                                "event": "worker_phase_failed",
                                "workload": "story.generate",
                                "stage": "model_inference",
                                "duration_ms": 6500,
                                "error_code": "MODEL_INFERENCE_TIMEOUT",
                                "error_type": "InputCancellation",
                                "generated_text": "discard this content",
                            }
                        )
                        + "\n"
                        + json.dumps(
                            {
                                "schema_version": "sketch2life.modal.worker-event.v1",
                                "event": "worker_failed",
                                "workload": "story.generate",
                                "stage": "business_rule_validation",
                                "duration_ms": 1234,
                                "gpu_class": "L40S|L4|A10",
                                "error_code": "MODAL_MODEL_OUTPUT_INVALID",
                                "error_type": "RuntimeError",
                                "generated_text": "private generated story",
                            }
                        )
                        + "\n"
                        + json.dumps(
                            {
                                "event": "story_output_rejected",
                                "reason_code": "EDUCATIONAL_FACT_STAGE_MISSING",
                                "generation_seconds": 6.5,
                                "output_token_count": 812,
                                "max_new_tokens": 4096,
                                "token_limit_reached": False,
                                "ended_with_model_eos": True,
                                "decoded_character_count": 3812,
                                "json_complete": True,
                                "json_root_type": "dict",
                                "json_root_key_count": 3,
                                "field_key_counts": {
                                    "narration": 5,
                                    "generated_text": "private data omitted",
                                },
                                "story_field_diagnostics_available": True,
                                "story_text_field_metric_count": 1,
                                "story_incomplete_sentence_fields": [
                                    "scenes[2].action",
                                    "private generated text",
                                ],
                                "story_text_field_metrics": [
                                    {
                                        "field": "scenes[2].action",
                                        "character_count": 27,
                                        "max_length": 100,
                                        "sentence_complete": False,
                                    },
                                    {
                                        "field": "scenes[2].private_generated_text",
                                        "character_count": 999,
                                        "max_length": 999,
                                    },
                                ],
                                "generated_text": "private story content",
                            }
                        )
                    },
                )()
            ]

    summary = summarize_worker_call_logs(type("Call", (), {"logs": _Logs()})())

    assert summary == {
        "worker_logs_available": True,
        "worker_log_event_count": 4,
        "worker_phase_history": [
            {"event": "worker_phase_started", "stage": "model_inference"},
            {
                "event": "worker_phase_failed",
                "stage": "model_inference",
                "duration_ms": 6500,
                "error_code": "MODEL_INFERENCE_TIMEOUT",
                "error_type": "InputCancellation",
            },
        ],
        "worker_started_observed": True,
        "worker_terminal_event": "worker_failed",
        "worker_last_stage": "business_rule_validation",
        "worker_error_code": "MODAL_MODEL_OUTPUT_INVALID",
        "worker_diagnostic_code": "EDUCATIONAL_FACT_STAGE_MISSING",
        "worker_diagnostic_details": {
            "event": "story_output_rejected",
            "generation_seconds": 6.5,
            "output_token_count": 812,
            "max_new_tokens": 4096,
            "token_limit_reached": False,
            "ended_with_model_eos": True,
            "decoded_character_count": 3812,
            "json_complete": True,
            "json_root_type": "dict",
            "json_root_key_count": 3,
            "field_key_counts": {"narration": 5},
            "story_field_diagnostics_available": True,
            "story_text_field_metric_count": 1,
            "story_incomplete_sentence_fields": ["scenes[2].action"],
            "story_text_field_metrics": [
                {
                    "field": "scenes[2].action",
                    "character_count": 27,
                    "max_length": 100,
                    "sentence_complete": False,
                }
            ],
        },
        "worker_error_type": "RuntimeError",
        "worker_duration_ms": 1234,
        "worker_model_id": None,
        "worker_model_revision": None,
        "worker_gpu_class": "L40S|L4|A10",
        "worker_output_size_bytes": None,
        "worker_output_sha256": None,
        "worker_binary_output_sha256": None,
        "worker_progress_updates": [],
        "worker_runtime": None,
        "remote_call_result": None,
        "worker_failure_boundary": "worker_terminal_failure_observed",
    }
    assert "private prompt" not in repr(summary)
    assert "private generated story" not in repr(summary)
    assert "phase private prompt" not in repr(summary)
    assert "discard this content" not in repr(summary)
    assert "private story content" not in repr(summary)


def test_worker_log_summary_retries_until_terminal_event_is_indexed(monkeypatch) -> None:
    class _Logs:
        calls = 0

        def tail(self, *, entries: int):
            self.calls += 1
            if self.calls == 1:
                return []
            return [
                type(
                    "Entry",
                    (),
                    {
                        "message": json.dumps(
                            {
                                "schema_version": "sketch2life.modal.worker-event.v1",
                                "event": "worker_succeeded",
                                "workload": "asr.transcribe",
                                "stage": "terminal",
                                "duration_ms": 99,
                                "model_id": "Systran/faster-whisper-large-v3",
                                "model_revision": "abc123",
                                "gpu_class": "cpu",
                                "output_size_bytes": 42,
                                "output_sha256": "a" * 64,
                                "binary_output_sha256": "b" * 64,
                                "private_text": "must not be surfaced",
                            }
                        )
                    },
                )()
            ]

    logs = _Logs()
    monkeypatch.setattr(client_module.time, "sleep", lambda _delay: None)
    summary = summarize_worker_call_logs(type("Call", (), {"logs": logs})())

    assert logs.calls == 2
    assert summary["worker_terminal_event"] == "worker_succeeded"
    assert summary["worker_diagnostic_code"] is None
    assert summary["worker_model_id"] == "Systran/faster-whisper-large-v3"
    assert summary["worker_gpu_class"] == "cpu"
    assert summary["worker_output_size_bytes"] == 42
    assert summary["worker_output_sha256"] == "a" * 64
    assert summary["worker_binary_output_sha256"] == "b" * 64
    assert "must not be surfaced" not in repr(summary)


def test_successful_remote_call_is_not_reported_as_running_when_terminal_log_lags() -> None:
    class _Logs:
        def tail(self, *, entries: int):
            assert entries == 500
            return [
                type(
                    "Entry",
                    (),
                    {
                        "message": json.dumps(
                            {
                                "schema_version": "sketch2life.modal.worker-event.v1",
                                "event": "worker_started",
                                "workload": "story.generate",
                                "stage": "worker_entrypoint",
                            }
                        )
                    },
                )()
            ]

    summary = summarize_worker_call_logs(
        type("Call", (), {"logs": _Logs()})(),
        remote_call_result="succeeded",
        max_log_wait_seconds=0,
    )

    assert summary["remote_call_result"] == "succeeded"
    assert summary["worker_terminal_event"] is None
    assert summary["worker_failure_boundary"] == "remote_call_succeeded_terminal_log_not_observed"


def test_worker_log_summary_fails_closed_when_modal_logs_unavailable() -> None:
    class _Logs:
        def tail(self, *, entries: int):
            raise RuntimeError("provider diagnostic that must not be surfaced")

    summary = summarize_worker_call_logs(type("Call", (), {"logs": _Logs()})())

    assert summary["worker_logs_available"] is False
    assert summary["worker_started_observed"] is False
    assert summary["worker_diagnostic_code"] is None
    assert "provider diagnostic" not in repr(summary)


def test_parent_activity_failure_log_keeps_only_safe_tail_diagnostics() -> None:
    class _Logs:
        def tail(self, *, entries: int):
            assert entries == 500
            return [
                type(
                    "Entry",
                    (),
                    {
                        "message": json.dumps(
                            {
                                "event": "parent_activity_suggestions_output_invalid",
                                "workload": "parent.activity.suggest",
                                "reason_code": "MODAL_MODEL_OUTPUT_INCOMPLETE_TEXT",
                                "invalid_text_field_path": (
                                    "fallback_activities[1].observation_notes"
                                ),
                                "invalid_text_character_count": 31,
                                "incomplete_text_reason": "dangling_word",
                                "generated_text": "private text sentinel",
                            }
                        )
                    },
                )()
            ]

    summary = summarize_worker_call_logs(
        type("Call", (), {"logs": _Logs()})(), max_log_wait_seconds=0
    )

    assert summary["worker_diagnostic_code"] == "MODAL_MODEL_OUTPUT_INCOMPLETE_TEXT"
    assert summary["worker_diagnostic_details"] == {
        "event": "parent_activity_suggestions_output_invalid",
        "invalid_text_field_path": (
            "fallback_activities[1].observation_notes"
        ),
        "incomplete_text_reason": "dangling_word",
        "invalid_text_character_count": 31,
    }
    assert "private text sentinel" not in repr(summary)


def test_activity_worker_progress_and_runtime_are_summarized_without_payload_text() -> None:
    class _Logs:
        def tail(self, *, entries: int):
            assert entries == 500
            events = [
                {
                    "schema_version": "sketch2life.modal.worker-event.v1",
                    "event": "worker_started",
                    "workload": "parent.activity.suggest",
                    "stage": "worker_entrypoint",
                },
                {
                    "schema_version": "sketch2life.modal.worker-event.v1",
                    "event": "worker_runtime_verified",
                    "workload": "parent.activity.suggest",
                    "stage": "model_load",
                    "fla_version": "0.6.0",
                    "causal_conv1d_version": "1.7.0",
                    "prompt": "do not surface",
                },
                {
                    "schema_version": "sketch2life.modal.worker-event.v1",
                    "event": "model_generation_progress",
                    "workload": "parent.activity.suggest",
                    "stage": "model_inference",
                    "progress_kind": "heartbeat",
                    "generated_token_count": 42,
                    "max_new_tokens": 1000,
                    "elapsed_ms": 12345,
                    "tokens_per_second": 3.402,
                    "generated_text": "must not surface",
                },
            ]
            return [
                type(
                    "Entry",
                    (),
                    {
                        "message": "\n".join(
                            json.dumps(event, ensure_ascii=False) for event in events
                        )
                    },
                )()
            ]

    summary = summarize_worker_call_logs(type("Call", (), {"logs": _Logs()})())

    assert summary["worker_progress_updates"] == [
        {
            "progress_kind": "heartbeat",
            "generated_token_count": 42,
            "max_new_tokens": 1000,
            "elapsed_ms": 12345,
            "tokens_per_second": 3.402,
        }
    ]
    assert summary["worker_runtime"] == {
        "fla_version": "0.6.0",
        "causal_conv1d_version": "1.7.0",
    }
    assert "do not surface" not in repr(summary)
    assert "must not surface" not in repr(summary)


def test_activity_terminal_kernel_error_is_mapped_and_wait_is_bounded() -> None:
    class _JsonCall(_Call):
        object_id = "fc-json-activity-test"

        def __init__(self) -> None:
            super().__init__(error=RuntimeError("remote worker failed"))
            events = [
                {
                    "schema_version": "sketch2life.modal.worker-event.v1",
                    "event": "worker_started",
                    "workload": "parent.activity.suggest",
                    "stage": "worker_entrypoint",
                },
                {
                    "schema_version": "sketch2life.modal.worker-event.v1",
                    "event": "worker_phase_started",
                    "workload": "parent.activity.suggest",
                    "stage": "model_load",
                },
                {
                    "schema_version": "sketch2life.modal.worker-event.v1",
                    "event": "worker_phase_failed",
                    "workload": "parent.activity.suggest",
                    "stage": "model_load",
                    "error_code": "MODAL_QWEN_FAST_KERNELS_UNAVAILABLE",
                    "error_type": "RuntimeError",
                },
                {
                    "schema_version": "sketch2life.modal.worker-event.v1",
                    "event": "worker_failed",
                    "workload": "parent.activity.suggest",
                    "stage": "model_load",
                    "error_code": "MODAL_QWEN_FAST_KERNELS_UNAVAILABLE",
                    "error_type": "RuntimeError",
                },
            ]
            self.logs = type(
                "Logs",
                (),
                {
                    "tail": lambda _self, *, entries: [
                        type(
                            "Entry",
                            (),
                            {"message": "\n".join(json.dumps(event) for event in events)},
                        )()
                    ]
                },
            )()

    class _JsonFunction:
        spawn_calls = 0

        def spawn(self, _payload):
            self.spawn_calls += 1
            return _JsonCall()

    function = _JsonFunction()
    client = ModalJsonFunctionClient(
        volume=_Volume(),
        function_resolver=lambda _app, _name: function,
    )

    with pytest.raises(ModalFunctionExecutionFailed) as error:
        client.invoke("parent.activity.suggest", {"synthetic_probe": True})

    assert error.value.code == "MODAL_QWEN_FAST_KERNELS_UNAVAILABLE"
    assert client_module._JSON_WORKERS["parent.activity.suggest"][2] == 1_200


def test_activity_terminal_output_quality_error_survives_modal_log_index_delay(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class _JsonCall(_Call):
        object_id = "fc-json-activity-quality-test"

        def __init__(self) -> None:
            super().__init__(error=RuntimeError("remote worker failed"))
            self.log_calls = 0

            class _Logs:
                def tail(inner_self, *, entries: int):
                    assert entries == 500
                    self.log_calls += 1
                    events = [
                        {
                            "schema_version": "sketch2life.modal.worker-event.v1",
                            "event": "worker_started",
                            "workload": "parent.activity.suggest",
                            "stage": "worker_entrypoint",
                        }
                    ]
                    if self.log_calls > 1:
                        events.append(
                            {
                                "schema_version": "sketch2life.modal.worker-event.v1",
                                "event": "worker_failed",
                                "workload": "parent.activity.suggest",
                                "stage": "output_parse_and_contract_validation",
                                "error_code": "MODAL_MODEL_OUTPUT_INCOMPLETE_TEXT",
                            }
                        )
                    return [
                        type(
                            "Entry",
                            (),
                            {
                                "message": "\n".join(
                                    json.dumps(event) for event in events
                                )
                            },
                        )()
                    ]

            self.logs = _Logs()

    class _JsonFunction:
        spawn_calls = 0

        def spawn(self, _payload):
            self.spawn_calls += 1
            return _JsonCall()

    function = _JsonFunction()
    client = ModalJsonFunctionClient(
        volume=_Volume(),
        function_resolver=lambda _app, _name: function,
    )
    observed_log_windows: list[float] = []
    original_summarize = client_module.summarize_worker_call_logs

    def _summarize(call: Any, **kwargs: Any) -> dict[str, Any]:
        observed_log_windows.append(kwargs["max_log_wait_seconds"])
        return original_summarize(call, **kwargs)

    monkeypatch.setattr(client_module.time, "sleep", lambda _delay: None)
    monkeypatch.setattr(client_module, "summarize_worker_call_logs", _summarize)

    with pytest.raises(ModalFunctionExecutionFailed) as error:
        client.invoke("parent.activity.suggest", {"synthetic_probe": True})

    assert error.value.code == "MODAL_MODEL_OUTPUT_INCOMPLETE_TEXT"
    assert observed_log_windows == [10.0]
    assert function.spawn_calls == 1  # log polling never retries/redispatches


def test_activity_incomplete_text_diagnostic_survives_unclassified_wrapper_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class _JsonCall(_Call):
        object_id = "fc-json-activity-diagnostic-test"

        def __init__(self) -> None:
            super().__init__(error=RuntimeError("remote worker failed"))
            events = [
                {
                    "schema_version": "sketch2life.modal.worker-event.v1",
                    "event": "worker_started",
                    "workload": "parent.activity.suggest",
                    "stage": "worker_entrypoint",
                },
                {
                    "event": "parent_activity_suggestions_output_invalid",
                    "workload": "parent.activity.suggest",
                    "reason_code": "MODAL_MODEL_OUTPUT_INCOMPLETE_TEXT",
                    "invalid_text_field_path": (
                        "fallback_activities[1].instructions_text.first_sentence"
                    ),
                    "invalid_text_character_count": 34,
                    "incomplete_text_reason": "dangling_word",
                },
                {
                    "schema_version": "sketch2life.modal.worker-event.v1",
                    "event": "worker_failed",
                    "workload": "parent.activity.suggest",
                    "stage": "output_parse_and_contract_validation",
                    "error_code": "UNCLASSIFIED_FAILURE",
                    "error_type": "Exception",
                },
            ]
            self.logs = type(
                "Logs",
                (),
                {
                    "tail": lambda _self, *, entries: [
                        type(
                            "Entry",
                            (),
                            {"message": "\n".join(json.dumps(event) for event in events)},
                        )()
                    ]
                },
            )()

    class _JsonFunction:
        spawn_calls = 0

        def spawn(self, _payload):
            self.spawn_calls += 1
            return _JsonCall()

    function = _JsonFunction()
    client = ModalJsonFunctionClient(
        volume=_Volume(),
        function_resolver=lambda _app, _name: function,
    )
    monkeypatch.setattr(client_module.time, "sleep", lambda _delay: None)

    with pytest.raises(ModalFunctionExecutionFailed) as error:
        client.invoke("parent.activity.suggest", {"synthetic_probe": True})

    assert error.value.code == "MODAL_MODEL_OUTPUT_INCOMPLETE_TEXT"
    assert function.spawn_calls == 1


def test_story_client_forwards_approved_secondary_subjects() -> None:
    volume = _Volume()
    function = _Function()
    context = _story_context()
    secondaries = [{"entity_id": "sec-1", "label": "chiếc lá", "visible_features": ["màu xanh"]}]
    context["worker_input"]["secondary_subjects"] = secondaries  # type: ignore[index]

    ModalStoryFunctionClient(volume=volume, function=function).generate(context)

    request = json.loads(
        next(d for p, d in volume.batch.files.items() if p.endswith("input/request.json"))
    )
    assert request["secondary_subjects"] == secondaries


@pytest.mark.parametrize(
    "bad",
    [
        "chiếc lá",
        [{"entity_id": "main", "label": "x", "visible_features": []}],
        [{"entity_id": "sec-1", "label": "", "visible_features": []}],
        [{"entity_id": "sec-1", "label": "x", "visible_features": [], "box": [1, 2, 3, 4]}],
        [{"entity_id": f"sec-{i}", "label": f"v{i}", "visible_features": []} for i in range(1, 5)],
        [
            {"entity_id": "sec-1", "label": "a", "visible_features": []},
            {"entity_id": "sec-1", "label": "b", "visible_features": []},
        ],
    ],
)
def test_story_client_rejects_malformed_secondary_subjects_before_dispatch(bad: object) -> None:
    volume = _Volume()
    function = _Function()
    context = _story_context()
    context["worker_input"]["secondary_subjects"] = bad  # type: ignore[index]

    with pytest.raises(ValueError):
        ModalStoryFunctionClient(volume=volume, function=function).generate(context)

    assert function.call is None
    assert volume.batch.files == {}


def test_story_client_hands_back_staging_as_a_reserved_sibling_of_the_result() -> None:
    staging = {"schema_version": "sketch2life.story-staging.v1", "scenes": []}
    function = _Function(extra_output={"staging": staging, "staging_issue": None})
    result, _ = ModalStoryFunctionClient(volume=_Volume(), function=function).generate(
        _story_context()
    )
    assert result["fixture"] == "valid"
    assert result["_staging"] == staging and result["_staging_issue"] is None


def test_story_client_marks_a_worker_without_staging_as_absent() -> None:
    result, _ = ModalStoryFunctionClient(volume=_Volume(), function=_Function()).generate(
        _story_context()
    )
    assert result["_staging"] is None and result["_staging_issue"] == "STAGING_ABSENT"


def test_story_client_rejects_a_non_object_staging_envelope() -> None:
    function = _Function(extra_output={"staging": "oops", "staging_issue": None})
    with pytest.raises(ModalFunctionExecutionFailed):
        ModalStoryFunctionClient(volume=_Volume(), function=function).generate(_story_context())


@pytest.mark.parametrize("role", ["PARENT", "TEACHER"])
def test_rewrite_hint_reaches_manifest_without_logging(
    role: str, caplog: pytest.LogCaptureFixture
) -> None:
    context = _story_context()
    worker = context["worker_input"]
    assert isinstance(worker, dict)
    worker.update(role=role, adult_rewrite_hint="private-hint-sentinel")
    volume = _Volume()
    ModalStoryFunctionClient(volume=volume, function=_Function()).generate(context)
    request = next(
        value for path, value in volume.batch.files.items() if path.endswith("request.json")
    )
    assert json.loads(request)["adult_rewrite_hint"] == "private-hint-sentinel"
    assert "private-hint-sentinel" not in caplog.text


@pytest.mark.parametrize("hint", ["", "x" * 401, 42])
def test_invalid_rewrite_hint_is_rejected_before_dispatch(hint: object) -> None:
    context = _story_context()
    worker = context["worker_input"]
    assert isinstance(worker, dict)
    worker["adult_rewrite_hint"] = hint
    with pytest.raises(ValueError):
        ModalStoryFunctionClient(volume=_Volume(), function=_Function()).generate(context)
