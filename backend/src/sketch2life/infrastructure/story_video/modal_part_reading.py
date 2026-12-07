"""Where the drawn parts of one subject are, as the vision model reads them (FEAT-099)."""

from __future__ import annotations

import base64
import hashlib
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Final

from sketch2life.application.video_pipeline.ports import VideoPipelineError
from sketch2life.domain.layer_rig import PART_CONCEPTS
from sketch2life.infrastructure.ai.modal_function_client import APP_NAME, FUNCTION_NAME
from sketch2life.infrastructure.story_video.modal_scratch import (
    _ENVIRONMENT,
    _SCRATCH_VOLUME,
    _VOLUME_VERSION,
)
from sketch2life.infrastructure.story_video.modal_staged_call import staged_call

WORKLOAD: Final = "video.parts.read"
TIMEOUT_SECONDS: Final = 360.0
FAILED: Final = "VIDEO_PARTS_READ_FAILED"
_FAMILIES: Final = ("legs", "wheels", "swim", "wings", "none")
_FACINGS: Final = ("left", "right", "front")


@dataclass(frozen=True, slots=True)
class PartReading:
    family: str  # how the subject would move; ``none`` when it has no moving parts
    facing: str
    parts: tuple[tuple[str, tuple[float, float, float, float]], ...]  # (concept, box shares)


def _reading(value: Any) -> PartReading:
    try:
        family, facing = value["family"], value["facing"]
        parts = []
        for item in value["parts"]:
            concept, box = item["concept"], tuple(float(edge) for edge in item["box"])
            if concept not in PART_CONCEPTS or len(box) != 4:
                raise ValueError
            left, top, right, bottom = box
            if not (0 <= left < right <= 1 and 0 <= top < bottom <= 1):
                raise ValueError
            parts.append((concept, (left, top, right, bottom)))
        if family not in _FAMILIES or facing not in _FACINGS:
            raise ValueError
    except (KeyError, TypeError, ValueError):
        raise VideoPipelineError(FAILED) from None
    return PartReading(family, facing, tuple(parts))


class ModalPartReading:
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

    def read(self, crop_png: bytes) -> PartReading:
        """``crop_png`` shows the subject alone; the boxes come back as shares of it."""

        result = staged_call(
            self._resolve_volume(),
            self._resolve_function(),
            WORKLOAD,
            {
                "drawing_png_b64": base64.b64encode(crop_png).decode("ascii"),
                "drawing_sha256": hashlib.sha256(crop_png).hexdigest(),
            },
            failed=FAILED,
            timeout_seconds=self._timeout,
            sleep=self._sleep,
        )
        return _reading(result.get("reading"))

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


__all__ = ["FAILED", "WORKLOAD", "ModalPartReading", "PartReading"]
