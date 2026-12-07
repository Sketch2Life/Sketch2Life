"""Send one JSON request to a Modal worker through the scratch volume and wait for its answer."""

from __future__ import annotations

import hashlib
import json
import logging
import time
import uuid
from collections.abc import Callable, Mapping
from typing import Any

from sketch2life.application.video_pipeline.ports import VideoPipelineError
from sketch2life.infrastructure.ai.scratch_input import ScratchInput
from sketch2life.infrastructure.story_video.modal_scratch import _ENVIRONMENT

_SCRATCH_SOURCE = "modal_staged_call"

_LOG = logging.getLogger(__name__)


def _canonical(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":")).encode()


def staged_call(
    volume: Any,
    function: Any,
    workload: str,
    request: Mapping[str, Any],
    *,
    failed: str,
    timeout_seconds: float,
    sleep: Callable[[float], None] = time.sleep,
) -> dict[str, Any]:
    """The worker's answer for this attempt; anything else raises ``VideoPipelineError(failed)``.

    No detail of the provider leaves this function.
    """

    started = time.monotonic()
    timed_out = False
    _LOG.info("video_remote_start name=%s", workload)
    try:
        body = _canonical(request)
        manifest = _canonical(
            {
                "schema_version": "sketch2life.modal.ai-request.v1",
                "asset": {
                    "path": "input/request.json",
                    "content_type": "application/json",
                    "size_bytes": len(body),
                    "sha256": hashlib.sha256(body).hexdigest(),
                },
            }
        )
        job_id, generation_id, attempt_id = (str(uuid.uuid4()) for _ in range(3))
        prefix = f"sketch2life/{_ENVIRONMENT}/{job_id}/{generation_id}/{attempt_id}/"
        with ScratchInput(lambda: volume, prefix) as scratch:
            try:
                scratch.upload(_SCRATCH_SOURCE, "request.json", body, manifest)
                scratch.spawn(
                    function,
                    {
                        "schema_version": "sketch2life.modal.worker-input.v1",
                        "environment": _ENVIRONMENT,
                        "workload": workload,
                        "job_id": job_id,
                        "generation_id": generation_id,
                        "attempt_id": attempt_id,
                        "attempt_prefix": prefix,
                        "input_manifest_ref": "input/manifest.json",
                        "input_manifest_sha256": hashlib.sha256(manifest).hexdigest(),
                        "input_bytes": len(body) + len(manifest),
                    }
                )
                deadline = time.monotonic() + timeout_seconds
                while True:
                    try:
                        result = scratch.get(timeout=0)
                        break
                    except TimeoutError:
                        if time.monotonic() >= deadline:
                            timed_out = True
                            raise VideoPipelineError(failed) from None
                        sleep(min(3.0, max(0.0, deadline - time.monotonic())))
            finally:
                scratch.cancel_pending()
    except VideoPipelineError:
        raise
    except Exception:  # noqa: BLE001 - provider detail never leaves this layer
        raise VideoPipelineError(failed) from None
    finally:
        _LOG.info("video_remote_end name=%s seconds=%.3f timed_out=%s",
                  workload, time.monotonic() - started, timed_out)
    if (
        not isinstance(result, dict)
        or result.get("job_id") != job_id
        or result.get("attempt_id") != attempt_id
    ):
        raise VideoPipelineError(failed)
    return result


__all__ = ["staged_call"]
