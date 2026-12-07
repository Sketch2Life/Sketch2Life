"""C2 adapter: synthesise one narration clause with the deployed ``synthesize-narration-clause`` function (FEAT-093).

Implements ``NarrationPort``. The clause is staged as ``input/request.json`` on the scratch volume, the call is awaited
and the WAV comes back in the worker response; its hash is verified. Failures are ``VideoPipelineError`` codes only.

FEAT-101: ``synthesize_many`` asks ``synthesize-narration-set`` for every clause in one call (a ZIP of WAVs);
``prepare_ahead`` sends the same call during script review and waits for nothing.
"""

from __future__ import annotations

import hashlib
import io
import json
import logging
import time
import uuid
import zipfile
from collections.abc import Callable, Sequence
from typing import Any, Final

from sketch2life.application.video_pipeline.ports import VideoPipelineError
from sketch2life.infrastructure.ai.modal_function_client import APP_NAME as LANGUAGE_AUDIO_APP_NAME
from sketch2life.infrastructure.ai.scratch_input import ScratchInput
from sketch2life.infrastructure.story_video.modal_scratch import (
    _ENVIRONMENT,
    _SCRATCH_VOLUME,
    _VOLUME_VERSION,
)

_SCRATCH_SOURCE = "modal_narration"

FUNCTION_NAME: Final = "synthesize-narration-clause"
SET_FUNCTION_NAME: Final = "synthesize-narration-set"
MANIFEST_SCHEMA: Final = "sketch2life.modal.ai-request.v1"
WORKER_INPUT_SCHEMA: Final = "sketch2life.modal.worker-input.v1"
WORKER_OUTPUT_SCHEMA: Final = "sketch2life.modal.worker-output.v1"
WORKLOAD: Final = "tts.narration.generate"
VOICE: Final = "Hải Đăng"
CLAUSE_MAX_CHARS: Final = 100
WAIT_TIMEOUT_SECONDS: Final = 280
SET_WAIT_TIMEOUT_SECONDS: Final = 580
MOST_SET_BYTES: Final = 16 * 1024 * 1024
APP_NAME: Final = LANGUAGE_AUDIO_APP_NAME
_LOG = logging.getLogger(__name__)


def _canonical(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _clause(spoken_text: str) -> str:
    text = spoken_text.strip()
    if not text or len(text) > CLAUSE_MAX_CHARS:
        raise VideoPipelineError("VIDEO_NARRATION_CLAUSE_INVALID")
    return text


def _unzipped(archive: bytes, count: int) -> list[bytes]:
    """The WAVs of a worker's ZIP: exactly the asked number, named in order."""

    try:
        with zipfile.ZipFile(io.BytesIO(archive)) as packed:
            entries = packed.infolist()
            if (
                [entry.filename for entry in entries] != [f"{number:03}.wav" for number in range(count)]
                or sum(entry.file_size for entry in entries) > MOST_SET_BYTES
            ):
                raise ValueError
            sounds = [packed.read(entry) for entry in entries]
    except (ValueError, OSError, zipfile.BadZipFile):
        raise VideoPipelineError("VIDEO_NARRATION_OUTPUT_INVALID") from None
    if not all(sound.startswith(b"RIFF") for sound in sounds):
        raise VideoPipelineError("VIDEO_NARRATION_OUTPUT_INVALID")
    return sounds


class ModalNarrationSynthesizer:
    """``NarrationPort`` on the CPU narration container."""

    def __init__(
        self,
        *,
        volume: Any | None = None,
        function: Any | None = None,
        set_function: Any | None = None,
        timeout_seconds: float = WAIT_TIMEOUT_SECONDS,
        set_timeout_seconds: float = SET_WAIT_TIMEOUT_SECONDS,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._volume = volume
        self._function = function
        self._set_function = set_function
        self._timeout = timeout_seconds
        self._set_timeout = set_timeout_seconds
        self._sleep = sleep

    def synthesize(self, spoken_text: str) -> bytes:
        text = _clause(spoken_text)
        sent = self._dispatch({"text": text, "voice": VOICE}, self._resolve_function)
        return self._collect(*sent, content_type="audio/wav", timeout=self._timeout)

    def synthesize_many(self, spoken_texts: Sequence[str]) -> list[bytes]:
        """One 16-bit PCM WAV per clause, in order, from one call."""

        texts = [_clause(text) for text in spoken_texts]
        if not texts:
            return []
        sent = self._dispatch({"texts": texts, "voice": VOICE}, self._resolve_set_function)
        archive = self._collect(*sent, content_type="application/zip", timeout=self._set_timeout)
        return _unzipped(archive, len(texts))

    def prepare_ahead(self, spoken_texts: Sequence[str]) -> None:
        """Send the clauses and wait for nothing: the worker keeps them for the video run."""

        texts = [_clause(text) for text in spoken_texts]
        if texts:
            scratch, _, _ = self._dispatch(
                {"texts": texts, "voice": VOICE}, self._resolve_set_function
            )
            scratch.collect_in_background(timeout=self._set_timeout)

    def _dispatch(
        self, request: dict[str, Any], resolve: Callable[[], Any]
    ) -> tuple[ScratchInput, str, str]:
        request_bytes = _canonical(request)
        manifest = {
            "schema_version": MANIFEST_SCHEMA,
            "asset": {
                "path": "input/request.json",
                "content_type": "application/json",
                "size_bytes": len(request_bytes),
                "sha256": hashlib.sha256(request_bytes).hexdigest(),
            },
        }
        manifest_bytes = _canonical(manifest)
        job_id, generation_id, attempt_id = (str(uuid.uuid4()) for _ in range(3))
        prefix = f"sketch2life/{_ENVIRONMENT}/{job_id}/{generation_id}/{attempt_id}/"
        worker_input = {
            "schema_version": WORKER_INPUT_SCHEMA,
            "environment": _ENVIRONMENT,
            "workload": WORKLOAD,
            "job_id": job_id,
            "generation_id": generation_id,
            "attempt_id": attempt_id,
            "attempt_prefix": prefix,
            "input_manifest_ref": "input/manifest.json",
            "input_manifest_sha256": hashlib.sha256(manifest_bytes).hexdigest(),
            "input_bytes": len(request_bytes) + len(manifest_bytes),
        }
        with ScratchInput(self._resolve_volume, prefix) as scratch:
            try:
                scratch.upload(_SCRATCH_SOURCE, "request.json", request_bytes, manifest_bytes)
            except Exception:  # noqa: BLE001 - provider detail never leaves this layer
                raise VideoPipelineError("VIDEO_NARRATION_STAGING_FAILED") from None
            try:
                scratch.spawn(resolve(), worker_input)
            except Exception:  # noqa: BLE001
                raise VideoPipelineError("VIDEO_NARRATION_DISPATCH_UNKNOWN") from None
        return scratch, job_id, attempt_id

    def _collect(
        self,
        scratch: ScratchInput,
        job_id: str,
        attempt_id: str,
        *,
        content_type: str,
        timeout: float,
    ) -> bytes:
        started = time.monotonic()
        deadline = started + timeout
        timed_out = False
        name = SET_FUNCTION_NAME if content_type == "application/zip" else FUNCTION_NAME
        _LOG.info("video_remote_start name=%s", name)
        with scratch:
            try:
                while True:
                    try:
                        result = scratch.get(timeout=0)
                        break
                    except TimeoutError:
                        if time.monotonic() >= deadline:
                            timed_out = True
                            scratch.cancel_pending()
                            raise VideoPipelineError("VIDEO_NARRATION_TIMEOUT") from None
                        self._sleep(min(1.0, max(0.0, deadline - time.monotonic())))
                    except Exception:  # noqa: BLE001
                        raise VideoPipelineError("VIDEO_NARRATION_FAILED") from None
            finally:
                _LOG.info("video_remote_end name=%s seconds=%.3f timed_out=%s",
                          name, time.monotonic() - started, timed_out)
        asset = result.get("asset") if isinstance(result, dict) else None
        if (
            not isinstance(result, dict)
            or result.get("schema_version") != WORKER_OUTPUT_SCHEMA
            or result.get("job_id") != job_id
            or result.get("attempt_id") != attempt_id
            or not isinstance(asset, dict)
            or asset.get("content_type") != content_type
            or not isinstance(asset.get("bytes"), bytes)
        ):
            raise VideoPipelineError("VIDEO_NARRATION_OUTPUT_INVALID")
        data: bytes = asset["bytes"]
        if hashlib.sha256(data).hexdigest() != asset.get("sha256") or len(data) != asset.get("size_bytes"):
            raise VideoPipelineError("VIDEO_NARRATION_HASH_MISMATCH")
        return data

    def _resolve_volume(self) -> Any:
        if self._volume is None:
            import modal

            self._volume = modal.Volume.from_name(_SCRATCH_VOLUME, environment_name=_ENVIRONMENT, version=_VOLUME_VERSION)
        return self._volume

    def _resolve_set_function(self) -> Any:
        if self._set_function is None:
            import modal

            self._set_function = modal.Function.from_name(APP_NAME, SET_FUNCTION_NAME, environment_name=_ENVIRONMENT)
        return self._set_function

    def _resolve_function(self) -> Any:
        if self._function is None:
            import modal

            self._function = modal.Function.from_name(APP_NAME, FUNCTION_NAME, environment_name=_ENVIRONMENT)
        return self._function


__all__ = ["ModalNarrationSynthesizer"]
