"""Private Modal SDK adapter for the synthetic drawing-analysis pilot."""

from __future__ import annotations

import hashlib
import io
import json
import re
import time
import uuid
from dataclasses import dataclass
from typing import Any

from structlog import get_logger

from sketch2life.application.story_staging import secondary_subjects_are_valid
from sketch2life.domain.ai_jobs.completion import canonical_json
from sketch2life.infrastructure.ai.scratch_input import ScratchInput
from sketch2life.infrastructure.ai.story_model_identity import (
    STORY_MODEL_ID,
    STORY_MODEL_REVISION,
)
from sketch2life.infrastructure.config.settings import read_teacher_ai_engine_for_invoke

_SCRATCH_SOURCE = "modal_function_client"

# One Modal app and one warm Qwen3.8 container serve every interactive workload; the worker routes
# by the payload's ``workload``. (The former ``...-drawing-vlm-dev`` app is retired.)
APP_NAME = "sketch2life-srs23-language-audio-dev"
FUNCTION_NAME = "qwen-worker"
ENVIRONMENT_NAME = "dev"
SCRATCH_VOLUME_NAME = "sketch2life-dev-job-scratch-v2"
DRAWING_INPUT_SCHEMA = "sketch2life.modal.drawing-input.v1"
STORY_INPUT_SCHEMA = "sketch2life.modal.ai-request.v1"
WORKER_INPUT_SCHEMA = "sketch2life.modal.worker-input.v1"
WORKER_OUTPUT_SCHEMA = "sketch2life.modal.worker-output.v1"
QWEN_MODEL_ID = STORY_MODEL_ID  # one Qwen3.8 pin serves every workload
QWEN_MODEL_REVISION = STORY_MODEL_REVISION
MODEL_ID = QWEN_MODEL_ID
MODEL_REVISION = QWEN_MODEL_REVISION
QWEN_TEXT_MODEL_ID = QWEN_MODEL_ID
QWEN_TEXT_MODEL_REVISION = QWEN_MODEL_REVISION
MAX_INPUT_BYTES = 48 * 1024 * 1024
MAX_MANIFEST_BYTES = 64 * 1024
MAX_IMAGE_PIXELS = 2_000_000
MAX_OUTPUT_BYTES = 256 * 1024
_OPAQUE_ID = re.compile(r"\A[a-zA-Z0-9][a-zA-Z0-9_-]{0,79}\Z")
_SHA256 = re.compile(r"\A[0-9a-f]{64}\Z")
_SAFE_LOG_CODE = re.compile(r"\A[A-Z][A-Z0-9_]{2,95}\Z")
_SAFE_LOG_STAGE = re.compile(r"\A[a-z][a-z0-9_]{1,63}\Z")
_WORKER_LOG_SCHEMA = "sketch2life.modal.worker-event.v1"
_WORKER_LOG_EVENTS = {
    "worker_started",
    "worker_phase_started",
    "worker_phase_succeeded",
    "worker_phase_failed",
    "worker_succeeded",
    "worker_failed",
    "model_generation_progress",
    "worker_runtime_verified",
}
_WORKER_DIAGNOSTIC_EVENTS = {
    "story_output_invalid",
    "story_output_truncated",
    "story_output_rejected",
    "drawing_output_invalid",
    "drawing_output_truncated",
    "parent_activity_suggestions_output_invalid",
    "parent_activity_suggestions_output_truncated",
}
_DIAGNOSTIC_INTEGER_FIELDS = {
    "output_token_count",
    "generated_token_count",
    "max_output_units",
    "input_token_count",
    "max_new_tokens",
    "final_token_id",
    "tokenizer_eos_token_id",
    "model_eos_token_id",
    "decoded_character_count",
    "json_error_position",
    "json_root_key_count",
    "unterminated_string_character_count",
    "callback_calls",
    "string_limit_boundary_checks",
    "string_limit_boundary_violations",
    "max_observed_string_length",
    "max_active_string_limit",
    "unbounded_active_string_calls",
    "force_stop_parser_calls",
    "story_text_field_metric_count",
    "invalid_text_character_count",
}
_DIAGNOSTIC_BOOLEAN_FIELDS = {
    "token_limit_reached",
    "ended_with_model_eos",
    "json_complete",
    "last_parser_can_end",
    "last_model_eos_allowed",
    "story_field_diagnostics_available",
}
_DIAGNOSTIC_STRING_FIELDS = {
    "json_error_type",
    "json_root_type",
    "last_parser_state_class",
}
_DIAGNOSTIC_FIELD_KEY_COUNTS = {
    "title",
    "action",
    "visual_prompt",
    "narration",
    "instruction",
    "placement",
    "drawing_steps_text",
    "subject_learning_notes",
    "instructions_text",
    "safety_notes",
}
_SAFE_STORY_FIELD = re.compile(
    r"\A(?:title|story\.(?:opening|middle|ending)|"
    r"scenes\[\d{1,2}\](?:\.(?:title|action|visual_prompt|narration))?)\Z"
)
_SAFE_PARENT_ACTIVITY_FIELD = re.compile(
    r"\Afallback_activities\[[0-4]\]\.(?:objective|preparation_text|observation_notes|"
    r"safety_notes|steps\[[0-2]\]|"
    r"instructions_text\.(?:first_sentence|second_sentence))\Z"
)
_SAFE_ACTIVITY_TEXT_REASONS = {
    "empty_body",
    "terminator_invalid",
    "dangling_word",
    "clipped_syllable",
    "dangling_phrase",
}
_DRAWING_WORKER_ERROR_CODES = {
    "MODAL_MODEL_OUTPUT_INVALID": "DRAWING_OUTPUT_INVALID",
    "MODAL_MODEL_OUTPUT_TRUNCATED": "DRAWING_OUTPUT_TRUNCATED",
    "MODAL_MODEL_OUTPUT_EMPTY": "DRAWING_OUTPUT_EMPTY",
}
DRAWING_TERMINAL_LOG_INDEX_WAIT_SECONDS = 10.0

_LOGGER = get_logger(__name__)


def _is_remote_user_code_failure(exc: BaseException) -> bool:
    """A finished worker call can propagate a builtin exception from worker code."""
    return type(exc).__module__ == "builtins" and not isinstance(
        exc, OSError | TimeoutError | MemoryError | RecursionError
    )


def summarize_worker_call_logs(
    call: Any,
    *,
    max_entries: int = 500,
    max_log_wait_seconds: float = 0.5,
    remote_call_result: str | None = None,
) -> dict[str, Any]:
    """Read only structured worker events; tolerate Modal log indexing delay."""

    summary: dict[str, Any] = {
        "worker_logs_available": False,
        "worker_log_event_count": 0,
        "worker_phase_history": [],
        "worker_started_observed": False,
        "worker_terminal_event": None,
        "worker_last_stage": None,
        "worker_error_code": None,
        "worker_diagnostic_code": None,
        "worker_diagnostic_details": None,
        "worker_error_type": None,
        "worker_duration_ms": None,
        "worker_model_id": None,
        "worker_model_revision": None,
        "worker_gpu_class": None,
        "worker_output_size_bytes": None,
        "worker_output_sha256": None,
        "worker_binary_output_sha256": None,
        "worker_progress_updates": [],
        "worker_runtime": None,
        "remote_call_result": remote_call_result,
        "worker_failure_boundary": "worker_logs_unavailable",
    }
    events: list[dict[str, Any]] = []
    logs_available = False
    deadline = time.monotonic() + max(0.0, max_log_wait_seconds)
    while True:
        try:
            entries = list(call.logs.tail(entries=max_entries))
            logs_available = True
        except Exception:
            entries = []
        events = []
        for entry in entries:
            message = getattr(entry, "message", None)
            if not isinstance(message, str):
                continue
            for line in message.splitlines():
                try:
                    event = json.loads(line)
                except (json.JSONDecodeError, TypeError):
                    continue
                if (
                    isinstance(event, dict)
                    and event.get("schema_version") == _WORKER_LOG_SCHEMA
                    and event.get("event") in _WORKER_LOG_EVENTS
                ):
                    events.append(event)
                elif (
                    isinstance(event, dict)
                    and event.get("event") in _WORKER_DIAGNOSTIC_EVENTS
                    and event.get("workload")
                    in {
                        None,
                        "story.generate",
                        "drawing.analyze",
                        "parent.activity.suggest",
                    }
                    and isinstance(event.get("reason_code"), str)
                    and _SAFE_LOG_CODE.fullmatch(event["reason_code"])
                ):
                    summary["worker_diagnostic_code"] = event["reason_code"]
                    summary["worker_diagnostic_details"] = _safe_diagnostic_details(event)
        terminal_observed = any(
            event.get("event") in {"worker_succeeded", "worker_failed"} for event in events
        )
        remaining = deadline - time.monotonic()
        if terminal_observed or remaining <= 0:
            break
        time.sleep(min(0.25, remaining))

    summary["worker_logs_available"] = logs_available
    summary["worker_log_event_count"] = len(events)
    phase_history: list[dict[str, Any]] = []
    progress_updates: list[dict[str, Any]] = []
    worker_runtime: dict[str, str] | None = None
    for event in events:
        event_name = event.get("event")
        stage = event.get("stage")
        if event_name == "model_generation_progress" and len(progress_updates) < 64:
            progress: dict[str, Any] = {}
            kind = event.get("progress_kind")
            if kind in {"started", "heartbeat", "completed", "failed"}:
                progress["progress_kind"] = kind
            for key in ("generated_token_count", "max_new_tokens", "elapsed_ms"):
                value = event.get(key)
                if (
                    isinstance(value, int)
                    and not isinstance(value, bool)
                    and 0 <= value <= 10_000_000
                ):
                    progress[key] = value
            rate = event.get("tokens_per_second")
            if (
                isinstance(rate, (int, float))
                and not isinstance(rate, bool)
                and 0 <= float(rate) <= 1_000_000
            ):
                progress["tokens_per_second"] = round(float(rate), 3)
            if progress:
                progress_updates.append(progress)
        if event_name == "worker_runtime_verified":
            runtime_fields = (
                "torch_version",
                "torch_cuda_version",
                "fla_version",
                "causal_conv1d_version",
                "triton_version",
                "gpu_capability",
            )
            safe_runtime = {
                key: event[key]
                for key in runtime_fields
                if isinstance(event.get(key), str)
                and re.fullmatch(r"[A-Za-z0-9._:+-]{1,80}", event[key])
            }
            if safe_runtime:
                worker_runtime = safe_runtime
        if (
            event_name
            in {
                "worker_phase_started",
                "worker_phase_succeeded",
                "worker_phase_failed",
            }
            and isinstance(stage, str)
            and _SAFE_LOG_STAGE.fullmatch(stage)
            and len(phase_history) < 256
        ):
            phase: dict[str, Any] = {"event": event_name, "stage": stage}
            duration = event.get("duration_ms")
            if (
                isinstance(duration, int)
                and not isinstance(duration, bool)
                and 0 <= duration <= 86_400_000
            ):
                phase["duration_ms"] = duration
            code = event.get("error_code")
            if isinstance(code, str) and _SAFE_LOG_CODE.fullmatch(code):
                phase["error_code"] = code
            error_type = event.get("error_type")
            if isinstance(error_type, str) and re.fullmatch(
                r"[A-Za-z][A-Za-z0-9_]{0,63}", error_type
            ):
                phase["error_type"] = error_type
            phase_history.append(phase)
        if event.get("event") == "worker_started":
            summary["worker_started_observed"] = True
        if isinstance(stage, str) and _SAFE_LOG_STAGE.fullmatch(stage):
            summary["worker_last_stage"] = stage
        for event_key, summary_key in (
            ("model_id", "worker_model_id"),
            ("model_revision", "worker_model_revision"),
            ("gpu_class", "worker_gpu_class"),
        ):
            value = event.get(event_key)
            if isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9._:/|-]{1,160}", value):
                summary[summary_key] = value
        if event.get("event") not in {"worker_succeeded", "worker_failed"}:
            continue
        summary["worker_terminal_event"] = event["event"]
        duration = event.get("duration_ms")
        if isinstance(duration, int) and not isinstance(duration, bool) and duration >= 0:
            summary["worker_duration_ms"] = duration
        code = event.get("error_code")
        if isinstance(code, str) and _SAFE_LOG_CODE.fullmatch(code):
            summary["worker_error_code"] = code
        error_type = event.get("error_type")
        if isinstance(error_type, str) and re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,63}", error_type):
            summary["worker_error_type"] = error_type
        output_size = event.get("output_size_bytes")
        if isinstance(output_size, int) and not isinstance(output_size, bool) and output_size >= 0:
            summary["worker_output_size_bytes"] = output_size
        for event_key, summary_key in (
            ("output_sha256", "worker_output_sha256"),
            ("binary_output_sha256", "worker_binary_output_sha256"),
        ):
            value = event.get(event_key)
            if isinstance(value, str) and _SHA256.fullmatch(value):
                summary[summary_key] = value

    summary["worker_phase_history"] = phase_history
    summary["worker_progress_updates"] = progress_updates
    summary["worker_runtime"] = worker_runtime
    if summary["worker_terminal_event"] == "worker_failed":
        summary["worker_failure_boundary"] = "worker_terminal_failure_observed"
    elif summary["worker_terminal_event"] == "worker_succeeded":
        summary["worker_failure_boundary"] = "worker_succeeded"
    elif remote_call_result == "succeeded":
        summary["worker_failure_boundary"] = "remote_call_succeeded_terminal_log_not_observed"
    elif remote_call_result == "failed":
        summary["worker_failure_boundary"] = "remote_call_failed_terminal_log_not_observed"
    elif summary["worker_started_observed"]:
        summary["worker_failure_boundary"] = "worker_started_without_terminal_event"
    elif summary["worker_log_event_count"]:
        summary["worker_failure_boundary"] = "worker_start_not_observed"
    elif logs_available:
        summary["worker_failure_boundary"] = "worker_events_not_observed"
    return summary


def _safe_diagnostic_details(event: dict[str, Any]) -> dict[str, Any]:
    """Retain bounded parser/model counters without generated or input text."""

    details: dict[str, Any] = {"event": event["event"]}
    activity_field = event.get("invalid_text_field_path")
    if isinstance(activity_field, str) and _SAFE_PARENT_ACTIVITY_FIELD.fullmatch(activity_field):
        details["invalid_text_field_path"] = activity_field
    activity_reason = event.get("incomplete_text_reason")
    if isinstance(activity_reason, str) and activity_reason in _SAFE_ACTIVITY_TEXT_REASONS:
        details["incomplete_text_reason"] = activity_reason
    for key in _DIAGNOSTIC_INTEGER_FIELDS:
        value = event.get(key)
        if isinstance(value, int) and not isinstance(value, bool) and value >= 0:
            details[key] = value
    for key in _DIAGNOSTIC_BOOLEAN_FIELDS:
        value = event.get(key)
        if isinstance(value, bool):
            details[key] = value
    seconds = event.get("generation_seconds")
    if (
        isinstance(seconds, (int, float))
        and not isinstance(seconds, bool)
        and 0 <= seconds < 86_400
    ):
        details["generation_seconds"] = round(float(seconds), 3)
    for key in _DIAGNOSTIC_STRING_FIELDS:
        value = event.get(key)
        if isinstance(value, str) and re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,63}", value):
            details[key] = value
    root_type = event.get("json_root_type")
    if isinstance(root_type, str) and root_type in {
        "dict",
        "list",
        "str",
        "int",
        "float",
        "bool",
        "NoneType",
    }:
        details["json_root_type"] = root_type
    field_counts = event.get("field_key_counts")
    if isinstance(field_counts, dict):
        safe_counts = {
            key: value
            for key, value in field_counts.items()
            if key in _DIAGNOSTIC_FIELD_KEY_COUNTS
            and isinstance(value, int)
            and not isinstance(value, bool)
            and 0 <= value <= 100
        }
        if safe_counts:
            details["field_key_counts"] = safe_counts
    incomplete_fields = event.get("story_incomplete_sentence_fields")
    if isinstance(incomplete_fields, list) and len(incomplete_fields) <= 32:
        safe_fields = [
            field
            for field in incomplete_fields
            if isinstance(field, str) and _SAFE_STORY_FIELD.fullmatch(field)
        ]
        if safe_fields:
            details["story_incomplete_sentence_fields"] = safe_fields
    field_metrics = event.get("story_text_field_metrics")
    if isinstance(field_metrics, list) and len(field_metrics) <= 128:
        safe_metrics: list[dict[str, Any]] = []
        for metric in field_metrics:
            if not isinstance(metric, dict):
                continue
            field = metric.get("field")
            if not isinstance(field, str) or _SAFE_STORY_FIELD.fullmatch(field) is None:
                continue
            safe_metric: dict[str, Any] = {"field": field}
            character_count = metric.get("character_count")
            if (
                isinstance(character_count, int)
                and not isinstance(character_count, bool)
                and 0 <= character_count <= 100_000
            ):
                safe_metric["character_count"] = character_count
            max_length = metric.get("max_length")
            if (
                isinstance(max_length, int)
                and not isinstance(max_length, bool)
                and 0 <= max_length <= 10_000
            ):
                safe_metric["max_length"] = max_length
            sentence_complete = metric.get("sentence_complete")
            if isinstance(sentence_complete, bool):
                safe_metric["sentence_complete"] = sentence_complete
            value_type = metric.get("value_type")
            if isinstance(value_type, str) and value_type in {
                "NoneType",
                "bool",
                "int",
                "float",
                "str",
                "list",
                "dict",
            }:
                safe_metric["value_type"] = value_type
            safe_metrics.append(safe_metric)
        if safe_metrics:
            details["story_text_field_metrics"] = safe_metrics
    eos_ids = event.get("model_eos_token_ids")
    if (
        isinstance(eos_ids, list)
        and len(eos_ids) <= 8
        and all(
            isinstance(value, int) and not isinstance(value, bool) and value >= 0
            for value in eos_ids
        )
    ):
        details["model_eos_token_ids"] = eos_ids
    elif isinstance(event.get("model_eos_token_ids"), int) and not isinstance(
        event.get("model_eos_token_ids"), bool
    ):
        details["model_eos_token_ids"] = [event["model_eos_token_ids"]]
    return details


def _call_identity(payload: dict[str, Any]) -> dict[str, str]:
    return {
        ref_key: hashlib.sha256(value.encode("utf-8")).hexdigest()[:16]
        for key, ref_key in (
            ("job_id", "job_ref"),
            ("generation_id", "generation_ref"),
            ("attempt_id", "attempt_ref"),
        )
        if isinstance((value := payload.get(key)), str) and _OPAQUE_ID.fullmatch(value)
    }


class ModalFunctionOutcomeUnknown(RuntimeError):
    """The SDK call may have reached Modal; this run must not be dispatched again."""

    def __init__(self, call_id: str | None = None) -> None:
        self.call_id = call_id
        self.outcome_unknown = True
        super().__init__("MODAL_FUNCTION_OUTCOME_UNKNOWN")


class ModalFunctionExecutionFailed(RuntimeError):
    """The Modal function returned a terminal, classifiable failure."""

    def __init__(self, code: str) -> None:
        self.code = code
        self.outcome_unknown = False
        super().__init__(code)


class ModalFunctionDispatchRejected(RuntimeError):
    """Modal explicitly rejected input creation before returning a FunctionCall handle."""

    def __init__(self, code: str = "MODAL_RESOURCE_EXHAUSTED") -> None:
        self.code = code
        self.outcome_unknown = False
        super().__init__(code)


def _is_modal_resource_exhausted(exc: Exception) -> bool:
    return type(exc).__name__ == "ResourceExhaustedError" and type(exc).__module__.startswith(
        "modal."
    )


def _safe_modal_resource_exhaustion_diagnostics(exc: Exception) -> dict[str, object]:
    """Return bounded, non-verbatim diagnostics for a Modal pre-call rejection.

    Modal's gRPC details can contain server text that must not be copied into
    application logs. Keep only an allowlisted status/category, detail type
    names, length, and a one-way fingerprint. The original values stay local
    to this function and are never returned or logged.
    """

    status = getattr(exc, "_grpc_status", None)
    status_name = getattr(status, "name", None)
    if not isinstance(status_name, str) or re.fullmatch(r"[A-Z_]{2,40}", status_name) is None:
        status_name = "UNKNOWN"

    raw_parts: list[str] = []
    message = getattr(exc, "_grpc_message", None)
    if isinstance(message, bytes):
        raw_parts.append(message.decode("utf-8", errors="replace"))
    elif isinstance(message, str):
        raw_parts.append(message)

    details = getattr(exc, "_grpc_details", None)
    if not isinstance(details, (list, tuple)):
        details = (details,) if details is not None else ()
    detail_types: list[str] = []
    for detail in details[:8]:
        if isinstance(detail, bytes):
            raw_parts.append(detail.decode("utf-8", errors="replace"))
        elif isinstance(detail, str):
            raw_parts.append(detail)
        else:
            detail_type = type(detail).__name__
            if re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,63}", detail_type):
                detail_types.append(detail_type)
            try:
                raw_parts.append(str(detail))
            except Exception:
                continue

    raw_detail = "\n".join(raw_parts)[:8192]
    normalized = raw_detail.casefold()
    if re.search(
        r"(payload|request|input|argument|message).{0,48}(too large|size limit|exceed|limit)",
        normalized,
    ) or re.search(
        r"(too large|size limit|exceed|limit).{0,48}(payload|request|input|argument|message)",
        normalized,
    ):
        reason = "INPUT_LIMIT"
    elif re.search(r"(quota|credit|billing|account limit)", normalized):
        reason = "ACCOUNT_QUOTA_OR_LIMIT"
    elif re.search(
        r"(rate limit|too many requests|concurren|in.flight|simultaneous)"
        r".{0,48}(limit|exceed|capacity|maximum|too many)?",
        normalized,
    ):
        reason = "INVOCATION_RATE_OR_CONCURRENCY"
    elif re.search(
        r"(gpu|compute|container|worker|resource|insufficient)"
        r".{0,48}(capacity|available|exhaust|limit|slot)?",
        normalized,
    ) or re.search(
        r"(capacity|available|exhaust|limit|slot).{0,48}(gpu|compute|container|worker|resource)",
        normalized,
    ):
        reason = "PROVIDER_CAPACITY"
    elif re.search(
        r"(app|function).{0,48}(not deployed|not running|unavailable|stopped)", normalized
    ):
        reason = "DEPLOYMENT_STATE"
    else:
        reason = "UNKNOWN_RESOURCE_EXHAUSTED"

    return {
        "provider_status": status_name,
        "provider_reason_category": reason,
        "provider_detail_types": sorted(set(detail_types))[:4],
        "provider_detail_length": len(raw_detail),
        "provider_detail_fingerprint": hashlib.sha256(raw_detail.encode("utf-8")).hexdigest()[:16]
        if raw_detail
        else None,
    }


def _wait_before_spawn_retry() -> None:
    time.sleep(1.0)


@dataclass(frozen=True, slots=True)
class PreparedDrawingInput:
    attempt_prefix: str
    drawing_png: bytes
    manifest: bytes
    manifest_sha256: str
    payload: dict[str, object]
    drawing_sha256: str


@dataclass(frozen=True, slots=True)
class ModalFunctionResult:
    output: dict[str, Any]
    call_id: str
    output_sha256: str
    elapsed_seconds: float


def _require_opaque_id(value: str) -> str:
    if not isinstance(value, str) or _OPAQUE_ID.fullmatch(value) is None:
        raise ValueError("Modal worker identity is invalid")
    return value


def prepare_drawing_input(
    *,
    source_bytes: bytes,
    source_media_type: str,
    expected_source_sha256: str,
    job_id: str,
    generation_id: str,
    attempt_id: str,
) -> PreparedDrawingInput:
    """Verify the admitted asset and create the exact PNG contract consumed by the worker."""

    job_id = _require_opaque_id(job_id)
    generation_id = _require_opaque_id(generation_id)
    attempt_id = _require_opaque_id(attempt_id)
    if (
        not isinstance(source_bytes, bytes)
        or not source_bytes
        or len(source_bytes) > 5_000_000
        or source_media_type not in {"image/jpeg", "image/png"}
        or not isinstance(expected_source_sha256, str)
        or _SHA256.fullmatch(expected_source_sha256) is None
        or hashlib.sha256(source_bytes).hexdigest() != expected_source_sha256
    ):
        raise ValueError("Modal drawing input is not admitted")

    try:
        from PIL import Image, UnidentifiedImageError

        with Image.open(io.BytesIO(source_bytes)) as opened:
            if (
                opened.format not in {"JPEG", "PNG"}
                or opened.width < 1
                or opened.height < 1
                or opened.width * opened.height > MAX_IMAGE_PIXELS
            ):
                raise ValueError("Modal drawing image is invalid")
            opened.verify()
        with Image.open(io.BytesIO(source_bytes)) as opened:
            drawing = opened.convert("RGB")
        output = io.BytesIO()
        drawing.save(output, format="PNG", optimize=True)
        drawing_png = output.getvalue()
    except (OSError, UnidentifiedImageError, Image.DecompressionBombError) as exc:
        raise ValueError("Modal drawing image is invalid") from exc

    drawing_sha256 = hashlib.sha256(drawing_png).hexdigest()
    manifest = {
        "schema_version": DRAWING_INPUT_SCHEMA,
        "asset": {
            "path": "input/drawing.png",
            "content_type": "image/png",
            "size_bytes": len(drawing_png),
            "sha256": drawing_sha256,
        },
    }
    manifest_bytes = canonical_json(manifest).encode("utf-8")
    total_bytes = len(drawing_png) + len(manifest_bytes)
    if len(manifest_bytes) > MAX_MANIFEST_BYTES or total_bytes > MAX_INPUT_BYTES:
        raise ValueError("Modal drawing input exceeds the worker limit")

    attempt_prefix = f"sketch2life/{ENVIRONMENT_NAME}/{job_id}/{generation_id}/{attempt_id}/"
    payload: dict[str, object] = {
        "schema_version": WORKER_INPUT_SCHEMA,
        "environment": ENVIRONMENT_NAME,
        "workload": "drawing.analyze",
        "job_id": job_id,
        "generation_id": generation_id,
        "attempt_id": attempt_id,
        "attempt_prefix": attempt_prefix,
        "input_manifest_ref": "input/manifest.json",
        "input_manifest_sha256": hashlib.sha256(manifest_bytes).hexdigest(),
        "input_bytes": total_bytes,
    }
    return PreparedDrawingInput(
        attempt_prefix=attempt_prefix,
        drawing_png=drawing_png,
        manifest=manifest_bytes,
        manifest_sha256=hashlib.sha256(manifest_bytes).hexdigest(),
        payload=payload,
        drawing_sha256=drawing_sha256,
    )


class ModalDrawingFunctionClient:
    """Stage one hash-bound PNG and invoke the private deployed drawing function once."""

    def __init__(
        self,
        *,
        volume: Any | None = None,
        function: Any | None = None,
        timeout_seconds: float = 1_800.0,
    ) -> None:
        if (volume is None) != (function is None):
            raise ValueError("Modal test doubles must supply both Volume and Function")
        if not 0 < timeout_seconds <= 1_800:
            raise ValueError("Modal function wait timeout is outside the approved bound")
        self._volume = volume
        self._function = function
        self._timeout = timeout_seconds

    def invoke(self, prepared: PreparedDrawingInput) -> ModalFunctionResult:
        volume = self._volume
        function = self._function
        if volume is None or function is None:
            import modal

            volume = modal.Volume.from_name(
                SCRATCH_VOLUME_NAME,
                environment_name=ENVIRONMENT_NAME,
                version=2,
            )
            function = modal.Function.from_name(
                APP_NAME,
                FUNCTION_NAME,
                environment_name=ENVIRONMENT_NAME,
            )

        call_id: str | None = None
        scratch = ScratchInput(lambda: volume, prepared.attempt_prefix)
        stage = "resolve_worker"
        started = time.perf_counter()
        try:
            stage = "scratch_upload"
            upload_started = time.perf_counter()
            _LOGGER.info(
                "modal_worker_scratch_upload_started",
                workload="drawing.analyze",
                input_size_bytes=len(prepared.drawing_png) + len(prepared.manifest),
                **_call_identity(prepared.payload),
            )
            scratch.upload(_SCRATCH_SOURCE, "drawing.png", prepared.drawing_png, prepared.manifest)
            _LOGGER.info(
                "modal_worker_scratch_upload_completed",
                workload="drawing.analyze",
                duration_ms=round((time.perf_counter() - upload_started) * 1000),
                **_call_identity(prepared.payload),
            )

            stage = "function_spawn"
            _LOGGER.info(
                "modal_worker_spawn_started",
                workload="drawing.analyze",
                **_call_identity(prepared.payload),
            )
            call = None
            for spawn_attempt in (1, 2):
                try:
                    call = scratch.spawn(function, prepared.payload)
                    break
                except Exception as exc:
                    if not _is_modal_resource_exhausted(exc):
                        raise
                    retry_scheduled = spawn_attempt == 1
                    _LOGGER.warning(
                        "modal_worker_dispatch_rejected",
                        workload="drawing.analyze",
                        stage=stage,
                        error_code="MODAL_RESOURCE_EXHAUSTED",
                        exception_type="ResourceExhaustedError",
                        modal_call_id=None,
                        spawn_attempt=spawn_attempt,
                        retry_scheduled=retry_scheduled,
                        elapsed_ms=round((time.perf_counter() - started) * 1000),
                        **_safe_modal_resource_exhaustion_diagnostics(exc),
                        **_call_identity(prepared.payload),
                    )
                    if retry_scheduled:
                        _wait_before_spawn_retry()
                        continue
                    scratch.mark_dispatch_rejected()
                    raise ModalFunctionDispatchRejected() from None
            if call is None:
                raise ModalFunctionOutcomeUnknown()
            call_id = getattr(call, "object_id", None)
            if not isinstance(call_id, str) or not call_id.startswith("fc-"):
                _LOGGER.warning(
                    "modal_worker_call_identity_missing",
                    workload="drawing.analyze",
                    stage=stage,
                    exception_type="CallIdentityMissing",
                    call_id_present=call_id is not None,
                    elapsed_ms=round((time.perf_counter() - started) * 1000),
                    **_call_identity(prepared.payload),
                )
                raise ModalFunctionOutcomeUnknown()
            _LOGGER.info(
                "modal_worker_spawn_completed",
                modal_call_id=call_id,
                workload="drawing.analyze",
                **_call_identity(prepared.payload),
            )
            stage = "function_wait"
            _LOGGER.info(
                "modal_worker_wait_started",
                modal_call_id=call_id,
                workload="drawing.analyze",
                wait_timeout_seconds=self._timeout,
                **_call_identity(prepared.payload),
            )
            try:
                result = scratch.get(timeout=self._timeout, cancel_on_timeout=True)
            except TimeoutError as exc:
                _LOGGER.warning(
                    "modal_worker_wait_timed_out",
                    modal_call_id=call_id,
                    workload="drawing.analyze",
                    elapsed_ms=round((time.perf_counter() - started) * 1000),
                    **summarize_worker_call_logs(call),
                    **_call_identity(prepared.payload),
                )
                raise ModalFunctionOutcomeUnknown(call_id) from exc
            except Exception as exc:
                summary = summarize_worker_call_logs(
                    call,
                    max_log_wait_seconds=DRAWING_TERMINAL_LOG_INDEX_WAIT_SECONDS,
                    remote_call_result="failed",
                )
                exception_text = str(exc)
                worker_error_code = summary.get("worker_error_code")
                if not isinstance(worker_error_code, str):
                    worker_error_code = next(
                        (code for code in _DRAWING_WORKER_ERROR_CODES if code in exception_text),
                        None,
                    )
                _LOGGER.warning(
                    "modal_worker_wait_failed",
                    modal_call_id=call_id,
                    workload="drawing.analyze",
                    exception_type=type(exc).__name__,
                    **summary,
                    **_call_identity(prepared.payload),
                )
                if (
                    summary.get("worker_terminal_event") == "worker_failed"
                    or worker_error_code in _DRAWING_WORKER_ERROR_CODES
                ):
                    code = _DRAWING_WORKER_ERROR_CODES.get(
                        worker_error_code, "DRAWING_WORKER_FAILED_TERMINAL"
                    )
                    _LOGGER.warning(
                        "modal_drawing_worker_terminal_failure",
                        modal_call_id=call_id,
                        error_code=code,
                        worker_error_code=worker_error_code,
                        worker_last_stage=summary.get("worker_last_stage"),
                        **_call_identity(prepared.payload),
                    )
                    raise ModalFunctionExecutionFailed(code) from None
                if type(exc).__name__ == "RemoteError" and type(exc).__module__.startswith(
                    "modal."
                ):
                    _LOGGER.warning(
                        "modal_drawing_worker_terminal_failure",
                        modal_call_id=call_id,
                        error_code="DRAWING_WORKER_FAILED_TERMINAL",
                        worker_error_code=summary.get("worker_error_code"),
                        worker_last_stage=summary.get("worker_last_stage"),
                        **_call_identity(prepared.payload),
                    )
                    raise ModalFunctionExecutionFailed("DRAWING_WORKER_FAILED_TERMINAL") from None
                if _is_remote_user_code_failure(exc):
                    # FEAT-092: Modal re-raises a worker defect (for example AttributeError) as the
                    # original builtin type. A call that finished with an error is terminal.
                    _LOGGER.warning(
                        "modal_drawing_worker_terminal_failure",
                        modal_call_id=call_id,
                        error_code="DRAWING_WORKER_FAILED_TERMINAL",
                        worker_error_code=None,
                        worker_last_stage=summary.get("worker_last_stage"),
                        exception_type=type(exc).__name__,
                        **_call_identity(prepared.payload),
                    )
                    raise ModalFunctionExecutionFailed("DRAWING_WORKER_FAILED_TERMINAL") from None
                raise ModalFunctionOutcomeUnknown(call_id) from exc
            stage = "output_validation"
            _LOGGER.info(
                "modal_worker_wait_completed",
                modal_call_id=call_id,
                workload="drawing.analyze",
                elapsed_ms=round((time.perf_counter() - started) * 1000),
                **summarize_worker_call_logs(call, remote_call_result="succeeded"),
                **_call_identity(prepared.payload),
            )
            if not isinstance(result, dict):
                raise ModalFunctionOutcomeUnknown(call_id)
            try:
                output_bytes = canonical_json(result).encode("utf-8")
            except (TypeError, ValueError) as exc:
                raise ModalFunctionOutcomeUnknown(call_id) from exc
            if len(output_bytes) > MAX_OUTPUT_BYTES:
                raise ModalFunctionOutcomeUnknown(call_id)
            return ModalFunctionResult(
                output=result,
                call_id=call_id,
                output_sha256=hashlib.sha256(output_bytes).hexdigest(),
                elapsed_seconds=round(time.perf_counter() - started, 3),
            )
        except ModalFunctionOutcomeUnknown as exc:
            if exc.call_id is None:
                _LOGGER.warning(
                    "modal_worker_call_outcome_unknown",
                    workload="drawing.analyze",
                    stage=stage,
                    exception_type=type(exc).__name__,
                    elapsed_ms=round((time.perf_counter() - started) * 1000),
                    **_call_identity(prepared.payload),
                )
            raise
        except ModalFunctionExecutionFailed:
            raise
        except ModalFunctionDispatchRejected:
            raise
        except Exception as exc:
            if (
                stage == "function_spawn"
                and type(exc).__name__ == "NotFoundError"
                and type(exc).__module__.startswith("modal.")
            ):
                scratch.mark_dispatch_rejected()
                _LOGGER.warning(
                    "modal_worker_dispatch_rejected",
                    workload="drawing.analyze",
                    stage=stage,
                    error_code="MODAL_FUNCTION_UNAVAILABLE",
                    exception_type=type(exc).__name__,
                    modal_call_id=None,
                    elapsed_ms=round((time.perf_counter() - started) * 1000),
                    **_call_identity(prepared.payload),
                )
                raise ModalFunctionExecutionFailed("MODAL_FUNCTION_UNAVAILABLE") from None
            # Do not surface SDK diagnostics; a failure after dispatch is treated as ambiguous.
            _LOGGER.warning(
                "modal_worker_call_failed",
                workload="drawing.analyze",
                stage=stage,
                exception_type=type(exc).__name__,
                modal_call_id=call_id,
                elapsed_ms=round((time.perf_counter() - started) * 1000),
                **_call_identity(prepared.payload),
            )
            raise ModalFunctionOutcomeUnknown(call_id) from exc
        finally:
            scratch.close()


class ModalStoryFunctionClient:
    """Stage an allowlisted Parent story manifest and invoke the private Qwen worker once."""

    def __init__(
        self,
        *,
        volume: Any | None = None,
        function: Any | None = None,
        timeout_seconds: float = 1_800.0,
    ) -> None:
        if (volume is None) != (function is None):
            raise ValueError("Modal test doubles must supply both Volume and Function")
        if not 0 < timeout_seconds <= 1_800:
            raise ValueError("Modal story wait timeout is outside the approved bound")
        self._volume = volume
        self._function = function
        self._timeout = timeout_seconds

    def generate(self, context: dict[str, object]) -> tuple[dict[str, object], str]:
        worker_input = context.get("worker_input")
        expected = {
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
        if (
            not isinstance(worker_input, dict)
            or set(worker_input)
            - {"secondary_subjects", "learning", "adult_rewrite_hint"} != expected
            or ("learning" in worker_input and not isinstance(worker_input["learning"], dict))
        ):
            raise ValueError("Modal story request does not match the approved input contract")
        if "secondary_subjects" in worker_input and not secondary_subjects_are_valid(
            worker_input["secondary_subjects"]
        ):
            raise ValueError("Modal story request violates Parent role or SRS limits")
        if (
            (worker_input.get("adult_rewrite_hint") is not None and (
                not isinstance(worker_input["adult_rewrite_hint"], str)
                or not 1 <= len(worker_input["adult_rewrite_hint"]) <= 400
            ))
            or worker_input.get("schema_version") != "sketch2life.story-generation-input.v3"
            or worker_input.get("role") not in ("PARENT", "TEACHER")
            or worker_input.get("language") != "vi"
            or not isinstance(worker_input.get("topic"), str)
            or len(worker_input["topic"]) > 120
            or not isinstance(worker_input.get("confirmed_subject"), str)
            or not isinstance(worker_input.get("visible_features"), list)
            or not 36 <= int(worker_input.get("child_age_months", 0)) <= 120
            or (
                worker_input.get("lesson_subject_learning_notes") is not None
                and (
                    not isinstance(worker_input["lesson_subject_learning_notes"], str)
                    or not 1 <= len(worker_input["lesson_subject_learning_notes"]) <= 5000
                )
            )
            or (
                worker_input.get("lesson_direction") is not None
                and (
                    not isinstance(worker_input["lesson_direction"], str)
                    or not 1 <= len(worker_input["lesson_direction"]) <= 2000
                )
            )
            or not isinstance(worker_input.get("primary_activity"), dict)
            or set(worker_input["primary_activity"])
            != {
                "title",
                "objective",
                "materials_text",
                "preparation_text",
                "instructions_text",
                "observation_notes",
                "safety_notes",
                "activity_kind",
            }
            or not isinstance(worker_input.get("primary_activity_sha256"), str)
            or not re.fullmatch(r"[0-9a-f]{64}", worker_input["primary_activity_sha256"])
            or hashlib.sha256(
                canonical_json(worker_input["primary_activity"]).encode("utf-8")
            ).hexdigest()
            != worker_input["primary_activity_sha256"]
        ):
            raise ValueError("Modal story request violates Parent role or SRS limits")
        request_bytes = canonical_json(worker_input).encode("utf-8")
        if len(request_bytes) > MAX_MANIFEST_BYTES:
            raise ValueError("Modal story request exceeds the manifest limit")
        job_id, generation_id, attempt_id = (str(uuid.uuid4()) for _ in range(3))
        attempt_prefix = f"sketch2life/{ENVIRONMENT_NAME}/{job_id}/{generation_id}/{attempt_id}/"
        manifest = {
            "schema_version": STORY_INPUT_SCHEMA,
            "asset": {
                "path": "input/request.json",
                "content_type": "application/json",
                "size_bytes": len(request_bytes),
                "sha256": hashlib.sha256(request_bytes).hexdigest(),
            },
        }
        manifest_bytes = canonical_json(manifest).encode("utf-8")
        payload = {
            "schema_version": WORKER_INPUT_SCHEMA,
            "environment": ENVIRONMENT_NAME,
            "workload": "story.generate",
            "job_id": job_id,
            "generation_id": generation_id,
            "attempt_id": attempt_id,
            "attempt_prefix": attempt_prefix,
            "input_manifest_ref": "input/manifest.json",
            "input_manifest_sha256": hashlib.sha256(manifest_bytes).hexdigest(),
            "input_bytes": len(manifest_bytes) + len(request_bytes),
        }
        volume = self._volume
        function = self._function
        call_id: str | None = None
        call: Any | None = None
        started = time.perf_counter()
        stage = "dependency_resolution"
        try:
            if volume is None or function is None:
                import modal

                if volume is None:
                    stage = "volume_resolution"
                    volume = modal.Volume.from_name(
                        SCRATCH_VOLUME_NAME,
                        environment_name=ENVIRONMENT_NAME,
                        version=2,
                    )
                    _LOGGER.info(
                        "modal_story_dependency_resolved",
                        dependency="scratch_volume",
                        workload="story.generate",
                        elapsed_ms=round((time.perf_counter() - started) * 1000),
                        **_call_identity(payload),
                    )
                if function is None:
                    stage = "function_resolution"
                    function = modal.Function.from_name(
                        APP_NAME,
                        FUNCTION_NAME,
                        environment_name=ENVIRONMENT_NAME,
                    )
                    _LOGGER.info(
                        "modal_story_dependency_resolved",
                        dependency="story_function",
                        workload="story.generate",
                        elapsed_ms=round((time.perf_counter() - started) * 1000),
                        **_call_identity(payload),
                    )
            if volume is None or function is None:
                raise RuntimeError("Modal story dependencies did not resolve")
        except Exception as exc:
            _LOGGER.error(
                "modal_story_dependency_resolution_failed",
                stage=stage,
                workload="story.generate",
                exception_type=type(exc).__name__,
                exception_module=type(exc).__module__,
                elapsed_ms=round((time.perf_counter() - started) * 1000),
                provider_call_id_present=False,
                **_call_identity(payload),
            )
            raise ModalFunctionExecutionFailed("MODAL_FUNCTION_UNAVAILABLE") from None
        scratch = ScratchInput(lambda: volume, attempt_prefix)
        try:
            stage = "scratch_upload"
            upload_started = time.perf_counter()
            _LOGGER.info(
                "modal_worker_scratch_upload_started",
                workload="story.generate",
                input_size_bytes=len(request_bytes) + len(manifest_bytes),
                **_call_identity(payload),
            )
            scratch.upload(_SCRATCH_SOURCE, "request.json", request_bytes, manifest_bytes)
        except Exception as exc:
            _LOGGER.error(
                "modal_story_input_upload_failed",
                stage=stage,
                workload="story.generate",
                exception_type=type(exc).__name__,
                exception_module=type(exc).__module__,
                elapsed_ms=round((time.perf_counter() - started) * 1000),
                provider_call_id_present=False,
                **_call_identity(payload),
            )
            scratch.close()
            raise ModalFunctionExecutionFailed("STORY_INPUT_UPLOAD_FAILED") from None
        try:
            _LOGGER.info(
                "modal_worker_scratch_upload_completed",
                workload="story.generate",
                duration_ms=round((time.perf_counter() - upload_started) * 1000),
                **_call_identity(payload),
            )
            stage = "spawn"
            _LOGGER.info(
                "modal_worker_spawn_started",
                workload="story.generate",
                **_call_identity(payload),
            )
            try:
                call = scratch.spawn(function, payload)
            except Exception as exc:
                _LOGGER.error(
                    "modal_worker_spawn_failed_ambiguous",
                    stage=stage,
                    workload="story.generate",
                    exception_type=type(exc).__name__,
                    exception_module=type(exc).__module__,
                    elapsed_ms=round((time.perf_counter() - started) * 1000),
                    provider_call_id_present=False,
                    **_call_identity(payload),
                )
                raise ModalFunctionOutcomeUnknown() from None
            stage = "call_reference_validation"
            call_id = getattr(call, "object_id", None)
            if not isinstance(call_id, str) or not call_id.startswith("fc-"):
                _LOGGER.error(
                    "modal_worker_call_reference_missing_ambiguous",
                    stage=stage,
                    workload="story.generate",
                    returned_type=type(call).__name__,
                    elapsed_ms=round((time.perf_counter() - started) * 1000),
                    provider_call_id_present=False,
                    **_call_identity(payload),
                )
                raise ModalFunctionOutcomeUnknown()
            _LOGGER.info(
                "modal_worker_spawn_completed",
                modal_call_id=call_id,
                workload="story.generate",
                **_call_identity(payload),
            )
            _LOGGER.info(
                "modal_worker_wait_started",
                modal_call_id=call_id,
                workload="story.generate",
                wait_timeout_seconds=self._timeout,
                **_call_identity(payload),
            )
            stage = "poll"
            try:
                output = scratch.get(timeout=self._timeout, cancel_on_timeout=True)
            except TimeoutError as exc:
                _LOGGER.warning(
                    "modal_worker_wait_timed_out",
                    modal_call_id=call_id,
                    workload="story.generate",
                    elapsed_ms=round((time.perf_counter() - started) * 1000),
                    **summarize_worker_call_logs(call),
                    **_call_identity(payload),
                )
                raise ModalFunctionOutcomeUnknown(call_id) from exc
            except Exception as exc:
                safe_text = str(exc)
                summary = summarize_worker_call_logs(call)
                _LOGGER.warning(
                    "modal_worker_wait_failed",
                    modal_call_id=call_id,
                    workload="story.generate",
                    exception_type=type(exc).__name__,
                    exception_module=type(exc).__module__,
                    **summary,
                    **_call_identity(payload),
                )
                terminal_worker_errors = {
                    "MODAL_EDUCATIONAL_FACT_CHECK_FAILED": "EDUCATIONAL_FACT_CHECK_FAILED",
                    "LEARNING_UNSAFE": "STORY_SAFETY_UNSAFE",
                    "LEARNING_SAFETY_UNKNOWN": "STORY_SAFETY_UNKNOWN",
                    "MODAL_MODEL_OUTPUT_INVALID": "STORY_OUTPUT_INVALID",
                    "MODAL_MODEL_OUTPUT_TRUNCATED": "STORY_OUTPUT_TRUNCATED",
                    "MODAL_MODEL_OUTPUT_EMPTY": "STORY_OUTPUT_EMPTY",
                    "MODAL_SCHEMA_UNSUPPORTED": "STORY_INPUT_CONTRACT_INVALID",
                    "MODAL_INPUT_INVALID": "STORY_INPUT_CONTRACT_INVALID",
                    "MODAL_INPUT_MANIFEST_INVALID": "STORY_INPUT_CONTRACT_INVALID",
                    "MODAL_INPUT_TYPE_NOT_ALLOWED": "STORY_INPUT_CONTRACT_INVALID",
                    "MODAL_INPUT_HASH_MISMATCH": "STORY_INPUT_INTEGRITY_INVALID",
                    "MODAL_INPUT_LIMIT_EXCEEDED": "STORY_INPUT_LIMIT_EXCEEDED",
                    "MODAL_INPUT_MANIFEST_MISSING": "STORY_INPUT_MISSING",
                    "MODAL_INPUT_ASSET_MISSING": "STORY_INPUT_MISSING",
                    "MODAL_PATH_SCOPE_INVALID": "STORY_INPUT_CONTRACT_INVALID",
                    "MODAL_WORKLOAD_NOT_ALLOWED": "STORY_INPUT_CONTRACT_INVALID",
                    "MODAL_ENVIRONMENT_NOT_ALLOWED": "STORY_INPUT_CONTRACT_INVALID",
                }
                for marker, code in terminal_worker_errors.items():
                    if marker in safe_text or summary.get("worker_error_code") == marker:
                        _LOGGER.warning(
                            "modal_worker_terminal_error_classified",
                            modal_call_id=call_id,
                            workload="story.generate",
                            error_code=code,
                            **summary,
                            **_call_identity(payload),
                        )
                        raise ModalFunctionExecutionFailed(code) from None
                if (
                    summary.get("worker_terminal_event") == "worker_failed"
                    or type(exc).__name__ == "RemoteError"
                    and type(exc).__module__.startswith("modal.")
                ):
                    _LOGGER.warning(
                        "modal_worker_remote_failure_classified",
                        modal_call_id=call_id,
                        workload="story.generate",
                        error_code="STORY_WORKER_FAILED_TERMINAL",
                        **summary,
                        **_call_identity(payload),
                    )
                    raise ModalFunctionExecutionFailed("STORY_WORKER_FAILED_TERMINAL") from None
                raise ModalFunctionOutcomeUnknown(call_id) from exc
            stage = "output_validation"
            _LOGGER.info(
                "modal_worker_wait_completed",
                modal_call_id=call_id,
                workload="story.generate",
                elapsed_ms=round((time.perf_counter() - started) * 1000),
                **summarize_worker_call_logs(call, remote_call_result="succeeded"),
                **_call_identity(payload),
            )
            if not isinstance(output, dict):
                raise ModalFunctionExecutionFailed("STORY_OUTPUT_INVALID")
            output_bytes = canonical_json(output).encode("utf-8")
            if len(output_bytes) > MAX_OUTPUT_BYTES:
                raise ModalFunctionExecutionFailed("STORY_OUTPUT_INVALID")
            if (
                output.get("schema_version") != WORKER_OUTPUT_SCHEMA
                or output.get("workload") != "story.generate"
                or output.get("job_id") != job_id
                or output.get("generation_id") != generation_id
                or output.get("attempt_id") != attempt_id
            ):
                raise ModalFunctionExecutionFailed("STORY_OUTPUT_INVALID")
            model = output.get("model")
            if not isinstance(model, dict) or set(model) != {"id", "revision"}:
                raise ModalFunctionExecutionFailed("STORY_OUTPUT_INVALID")
            if model.get("id") != STORY_MODEL_ID or model.get("revision") != STORY_MODEL_REVISION:
                raise ModalFunctionExecutionFailed("STORY_OUTPUT_INVALID")
            result = output.get("result")
            if not isinstance(result, dict):
                raise ModalFunctionExecutionFailed("STORY_OUTPUT_INVALID")
            # FEAT-087: hidden per-scene staging rides beside the story; the caller pops it.
            staging = output.get("staging")
            staging_issue = output.get("staging_issue")
            if (staging is not None and not isinstance(staging, dict)) or (
                staging_issue is not None and not isinstance(staging_issue, str)
            ):
                raise ModalFunctionExecutionFailed("STORY_OUTPUT_INVALID")
            checker = output.get("safety_checker_version")
            result = {
                **result,
                # G2: the worker's claim of which safety question judged this story.
                "_safety_checker": checker if isinstance(checker, str) else None,
                "_staging": staging,
                "_staging_issue": staging_issue
                if staging is not None or staging_issue is not None
                else "STAGING_ABSENT",
            }
            if "learning" in worker_input:
                # FEAT-094: a requested learning script is required for a usable story.
                if not isinstance(output.get("learning"), dict):
                    raise ModalFunctionExecutionFailed("STORY_OUTPUT_INVALID")
                result["_learning"] = output["learning"]
            _LOGGER.info(
                "modal_story_generation_completed",
                modal_call_id=call_id,
                elapsed_seconds=round(time.perf_counter() - started, 3),
                **_call_identity(payload),
            )
            return result, call_id
        except ModalFunctionOutcomeUnknown:
            _LOGGER.warning(
                "modal_story_generation_outcome_unknown",
                modal_call_id=call_id,
                workload="story.generate",
                stage=stage,
                elapsed_ms=round((time.perf_counter() - started) * 1000),
                provider_call_id_present=call_id is not None,
                **_call_identity(payload),
            )
            raise
        except ModalFunctionExecutionFailed as exc:
            _LOGGER.warning(
                "modal_story_generation_terminal_failure",
                modal_call_id=call_id,
                workload="story.generate",
                error_code=exc.code,
                **(summarize_worker_call_logs(call) if call_id else {}),
                **_call_identity(payload),
            )
            raise
        except Exception as exc:
            _LOGGER.error(
                "modal_story_generation_adapter_failed_ambiguous",
                stage=stage,
                workload="story.generate",
                exception_type=type(exc).__name__,
                exception_module=type(exc).__module__,
                elapsed_ms=round((time.perf_counter() - started) * 1000),
                provider_call_id_present=call_id is not None,
                **_call_identity(payload),
            )
            raise ModalFunctionOutcomeUnknown(call_id) from None
        finally:
            scratch.close()


__all__ = [
    "APP_NAME",
    "ENVIRONMENT_NAME",
    "FUNCTION_NAME",
    "MODEL_ID",
    "MODEL_REVISION",
    "ModalDrawingFunctionClient",
    "ModalStoryFunctionClient",
    "ModalFunctionOutcomeUnknown",
    "ModalFunctionExecutionFailed",
    "ModalFunctionDispatchRejected",
    "ModalFunctionResult",
    "PreparedDrawingInput",
    "prepare_drawing_input",
]


@dataclass(frozen=True, slots=True)
class ModalJsonFunctionResult:
    output: dict[str, Any]
    call_id: str
    elapsed_seconds: float


_JSON_WORKERS: dict[str, tuple[str, str, int]] = {
    "parent.subject.resolve": (APP_NAME, FUNCTION_NAME, 1_800),  # FEAT-100
    "parent.knowledge.build": (APP_NAME, FUNCTION_NAME, 1_800),  # FEAT-101
    "parent.topic-subjects.suggest": (APP_NAME, FUNCTION_NAME, 1_800),
    "parent.topic-subjects.validate": (
        APP_NAME,
        FUNCTION_NAME,
        1_800,
    ),
    "lesson.plan.suggest": (
        APP_NAME,
        FUNCTION_NAME,
        1_800,
    ),
    "parent.activity.suggest": (
        APP_NAME,
        FUNCTION_NAME,
        1_200,
    ),
    "video.timeline.generate": (
        APP_NAME,
        FUNCTION_NAME,
        1_800,
    ),
    "teacher.sketch-deck.generate": (
        APP_NAME,
        FUNCTION_NAME,
        1_800,
    ),
    "presentation.svg-draft.generate": (
        APP_NAME,
        FUNCTION_NAME,
        1_800,
    ),
}

_TRANSFORMERS_JSON_WORKERS: dict[str, tuple[str, str, int]] = {
    "lesson.plan.suggest": (APP_NAME, "suggest-lesson-plan", 1_800),
    "teacher.sketch-deck.generate": (
        APP_NAME,
        "generate-teacher-sketch-deck",
        1_800,
    ),
    "presentation.svg-draft.generate": (
        APP_NAME,
        "generate-presentation-svg-draft",
        1_800,
    ),
}


def _json_worker_for_invoke(workload: str) -> tuple[str, str, int] | None:
    worker = _JSON_WORKERS.get(workload)
    if worker is None or workload not in _TRANSFORMERS_JSON_WORKERS:
        return worker
    if read_teacher_ai_engine_for_invoke() == "transformers":
        return _TRANSFORMERS_JSON_WORKERS[workload]
    return worker


class ModalJsonFunctionClient:
    """Stage one versioned JSON input and invoke an allowlisted non-video worker."""

    def __init__(
        self,
        *,
        volume: Any | None = None,
        function_resolver: Any | None = None,
        timeout_seconds: int | None = None,
    ) -> None:
        self._volume = volume
        self._function_resolver = function_resolver
        self._timeout = timeout_seconds

    def invoke(self, workload: str, request_data: dict[str, Any]) -> ModalJsonFunctionResult:
        worker = _json_worker_for_invoke(workload)
        if worker is None:
            raise ValueError("Modal workload is not enabled for this API")
        app_name, function_name, worker_timeout = worker
        timeout = self._timeout or worker_timeout
        if timeout <= 0 or timeout > worker_timeout:
            raise ValueError("Modal wait timeout exceeds the approved workload limit")

        request_bytes = canonical_json(request_data).encode("utf-8")
        if not request_bytes or len(request_bytes) > MAX_MANIFEST_BYTES:
            raise ValueError("Modal JSON input exceeds the manifest limit")
        job_id, generation_id, attempt_id = (str(uuid.uuid4()) for _ in range(3))
        attempt_prefix = f"sketch2life/{ENVIRONMENT_NAME}/{job_id}/{generation_id}/{attempt_id}/"
        manifest_bytes = canonical_json(
            {
                "schema_version": STORY_INPUT_SCHEMA,
                "asset": {
                    "path": "input/request.json",
                    "content_type": "application/json",
                    "size_bytes": len(request_bytes),
                    "sha256": hashlib.sha256(request_bytes).hexdigest(),
                },
            }
        ).encode("utf-8")
        payload = {
            "schema_version": WORKER_INPUT_SCHEMA,
            "environment": ENVIRONMENT_NAME,
            "workload": workload,
            "job_id": job_id,
            "generation_id": generation_id,
            "attempt_id": attempt_id,
            "attempt_prefix": attempt_prefix,
            "input_manifest_ref": "input/manifest.json",
            "input_manifest_sha256": hashlib.sha256(manifest_bytes).hexdigest(),
            "input_bytes": len(request_bytes) + len(manifest_bytes),
        }
        volume = self._volume
        function = None
        if volume is None:
            import modal

            volume = modal.Volume.from_name(
                SCRATCH_VOLUME_NAME, environment_name=ENVIRONMENT_NAME, version=2
            )
        if self._function_resolver is None:
            import modal

            function = modal.Function.from_name(
                app_name, function_name, environment_name=ENVIRONMENT_NAME
            )
        else:
            function = self._function_resolver(app_name, function_name)

        started = time.perf_counter()
        call: Any | None = None
        scratch = ScratchInput(lambda: volume, attempt_prefix)
        try:
            _LOGGER.info(
                "modal_worker_scratch_upload_started",
                workload=workload,
                input_size_bytes=len(request_bytes) + len(manifest_bytes),
                **_call_identity(payload),
            )
            scratch.upload(_SCRATCH_SOURCE, "request.json", request_bytes, manifest_bytes)
            _LOGGER.info(
                "modal_worker_scratch_upload_completed",
                workload=workload,
                duration_ms=round((time.perf_counter() - started) * 1000),
                **_call_identity(payload),
            )
            call = scratch.spawn(function, payload)
            call_id = getattr(call, "object_id", None)
            if not isinstance(call_id, str) or not call_id.startswith("fc-"):
                raise ModalFunctionOutcomeUnknown()
            _LOGGER.info(
                "modal_worker_spawn_completed",
                modal_call_id=call_id,
                workload=workload,
                **_call_identity(payload),
            )
            try:
                output = scratch.get(timeout=timeout, cancel_on_timeout=True)
            except TimeoutError as exc:
                _LOGGER.warning(
                    "modal_worker_wait_timed_out",
                    modal_call_id=call_id,
                    workload=workload,
                    wait_timeout_seconds=timeout,
                    elapsed_ms=round((time.perf_counter() - started) * 1000),
                    **summarize_worker_call_logs(call),
                    **_call_identity(payload),
                )
                raise ModalFunctionOutcomeUnknown(call_id) from exc
            except Exception as exc:
                worker_summary = summarize_worker_call_logs(
                    call,
                    max_log_wait_seconds=(10.0 if workload == "parent.activity.suggest" else 0.5),
                    remote_call_result="failed",
                )
                _LOGGER.warning(
                    "modal_worker_wait_failed",
                    modal_call_id=call_id,
                    workload=workload,
                    exception_type=type(exc).__name__,
                    **worker_summary,
                    **_call_identity(payload),
                )
                terminal_code = worker_summary.get("worker_error_code")
                if (
                    workload == "parent.activity.suggest"
                    and worker_summary.get("worker_terminal_event") == "worker_failed"
                    and terminal_code
                    in {None, "UNCLASSIFIED_FAILURE", "MODAL_WORKER_FAILED_TERMINAL"}
                    and worker_summary.get("worker_diagnostic_code")
                    == "MODAL_MODEL_OUTPUT_INCOMPLETE_TEXT"
                ):
                    terminal_code = "MODAL_MODEL_OUTPUT_INCOMPLETE_TEXT"
                if terminal_code in {
                    "MODEL_INFERENCE_TIMEOUT",
                    "MODAL_QWEN_FAST_KERNELS_UNAVAILABLE",
                    "MODAL_GPU_UNAVAILABLE",
                    "WORKER_DEPENDENCY_IMPORT_ERROR",
                    "MODAL_MODEL_OUTPUT_INCOMPLETE_TEXT",
                }:
                    raise ModalFunctionExecutionFailed(terminal_code) from None
                raise ModalFunctionExecutionFailed("MODAL_WORKER_FAILED_TERMINAL") from None

            if (
                not isinstance(output, dict)
                or output.get("schema_version") != WORKER_OUTPUT_SCHEMA
                or output.get("workload") != workload
                or output.get("job_id") != job_id
                or output.get("generation_id") != generation_id
                or output.get("attempt_id") != attempt_id
            ):
                raise ModalFunctionExecutionFailed("MODAL_OUTPUT_CONTRACT_INVALID")
            asset = output.get("asset")
            if isinstance(asset, dict):
                image_bytes = asset.get("bytes")
                if (
                    not isinstance(image_bytes, bytes)
                    or not image_bytes
                    or len(image_bytes) > 16 * 1024 * 1024
                ):
                    raise ModalFunctionExecutionFailed("MODAL_OUTPUT_CONTRACT_INVALID")
            _LOGGER.info(
                "modal_worker_wait_completed",
                modal_call_id=call_id,
                workload=workload,
                elapsed_ms=round((time.perf_counter() - started) * 1000),
                **summarize_worker_call_logs(call, remote_call_result="succeeded"),
                **_call_identity(payload),
            )
            return ModalJsonFunctionResult(
                output=output,
                call_id=call_id,
                elapsed_seconds=round(time.perf_counter() - started, 3),
            )
        except (ModalFunctionExecutionFailed, ModalFunctionOutcomeUnknown):
            raise
        except Exception as exc:
            call_id = getattr(call, "object_id", None)
            _LOGGER.warning(
                "modal_worker_invocation_failed",
                modal_call_id=call_id if isinstance(call_id, str) else None,
                workload=workload,
                exception_type=type(exc).__name__,
                **_call_identity(payload),
            )
            raise ModalFunctionOutcomeUnknown(
                call_id if isinstance(call_id, str) else None
            ) from exc
        finally:
            scratch.close()


__all__ = [
    "APP_NAME",
    "ENVIRONMENT_NAME",
    "FUNCTION_NAME",
    "MODEL_ID",
    "MODEL_REVISION",
    "ModalDrawingFunctionClient",
    "ModalStoryFunctionClient",
    "ModalJsonFunctionClient",
    "ModalJsonFunctionResult",
    "ModalFunctionOutcomeUnknown",
    "ModalFunctionExecutionFailed",
    "ModalFunctionResult",
    "PreparedDrawingInput",
    "prepare_drawing_input",
]
