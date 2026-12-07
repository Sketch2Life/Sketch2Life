"""One painted picture looked at by the vision model before it is used (FEAT-101)."""

from __future__ import annotations

import base64
import hashlib
import time
from collections.abc import Callable, Iterator, Sequence
from typing import Any, Final

from sketch2life.application.video_pipeline.ports import VideoPipelineError
from sketch2life.infrastructure.ai.modal_function_client import APP_NAME, FUNCTION_NAME
from sketch2life.infrastructure.story_video.modal_scratch import (
    _ENVIRONMENT,
    _SCRATCH_VOLUME,
    _VOLUME_VERSION,
)
from sketch2life.infrastructure.story_video.modal_staged_call import staged_call

WORKLOAD: Final = "video.picture.check"
TIMEOUT_SECONDS: Final = 600.0
FAILED: Final = "VIDEO_PICTURE_CHECK_FAILED"
_PROBLEMS: Final = frozenset(
    {"PERSON", "ANIMAL", "TEXT", "OFF_REQUEST", "UNFIT", "MIDDLE", "EXTRA"}
)
_ASKED_LENGTH: Final = 300
_MOST_PICTURES: Final = 24
# Base64 plus manifest and JSON must fit the worker's 48 MiB staged-input limit.
_MAX_BATCH_PNG_BYTES: Final = 32 * 1024 * 1024


def _picture_data(png: bytes, kind: str, asked: str) -> dict[str, str]:
    return {
        "picture_png_b64": base64.b64encode(png).decode("ascii"),
        "picture_sha256": hashlib.sha256(png).hexdigest(),
        "kind": kind,
        "asked": asked[:_ASKED_LENGTH],
    }


def _problems(answer: Any) -> tuple[str, ...]:
    problems = answer.get("problems") if isinstance(answer, dict) else None
    if not isinstance(problems, list) or any(not isinstance(item, str) or item not in _PROBLEMS for item in problems):
        raise VideoPipelineError(FAILED)
    return tuple(problems)


def _batches(pictures: Sequence[tuple[bytes, str, str]]) -> Iterator[list[tuple[bytes, str, str]]]:
    batch: list[tuple[bytes, str, str]] = []
    size = 0
    for picture in pictures:
        length = len(picture[0])
        if batch and (size + length > _MAX_BATCH_PNG_BYTES or len(batch) == _MOST_PICTURES):
            yield batch
            batch, size = [], 0
        batch.append(picture)
        size += length
    if batch:
        yield batch


class ModalPictureCheck:
    def __init__(
        self,
        *,
        volume: Any | None = None,
        function: Any | None = None,
        timeout_seconds: float = TIMEOUT_SECONDS,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._volume = volume
        self._function = function
        self._timeout = timeout_seconds
        self._sleep = sleep

    def check_picture(self, picture_png: bytes, kind: str, asked: str) -> tuple[str, ...]:
        result = self._send(_picture_data(picture_png, kind, asked))
        return _problems(result.get("check"))

    def check_safety_grid(self, grid_png: bytes) -> str:
        try:
            result = self._send(_picture_data(grid_png, "safety_grid", "video_assets_safety_v1"))
        except Exception:  # noqa: BLE001 - provider failures cannot establish safety.
            return "UNKNOWN"
        check = result.get("check")
        if isinstance(check, dict) and set(check) == {"verdict"}:
            verdict = check["verdict"]
            if verdict in ("PASS", "UNSAFE", "UNKNOWN"):
                return verdict
        return "UNKNOWN"

    def check_pictures(self, pictures: Sequence[tuple[bytes, str, str]]) -> list[tuple[str, ...]]:
        checked: list[tuple[str, ...]] = []
        for batch in _batches(pictures):
            result = self._send({"pictures": [_picture_data(*picture) for picture in batch]})
            answers = result.get("checks")
            if not isinstance(answers, list) or len(answers) != len(batch):
                raise VideoPipelineError(FAILED)
            checked.extend(_problems(answer) for answer in answers)
        return checked

    def _send(self, data: dict[str, Any]) -> dict[str, Any]:
        return staged_call(
            self._resolve_volume(), self._resolve_function(), WORKLOAD, data,
            failed=FAILED, timeout_seconds=self._timeout, sleep=self._sleep,
        )

    def _resolve_volume(self) -> Any:
        if self._volume is None:
            import modal

            self._volume = modal.Volume.from_name(
                _SCRATCH_VOLUME, environment_name=_ENVIRONMENT, version=_VOLUME_VERSION
            )
        return self._volume

    def _resolve_function(self) -> Any:
        if self._function is None:
            import modal

            self._function = modal.Function.from_name(
                APP_NAME, FUNCTION_NAME, environment_name=_ENVIRONMENT
            )
        return self._function


__all__ = ["FAILED", "WORKLOAD", "ModalPictureCheck"]
