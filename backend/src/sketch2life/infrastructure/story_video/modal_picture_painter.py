"""The backgrounds and props of a video's scenes, painted by the image worker (FEAT-101).

The worker keeps what it painted for a short while under the words and seed, so a picture asked
for during review is found again by the video run. It also cuts the props it paints; those cuts are
kept here for ``PaintedCutter``.
"""

from __future__ import annotations

import hashlib
import logging
import threading
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any, Final

from sketch2life.application.video_pipeline.ports import PictureRequest, VideoPipelineError
from sketch2life.infrastructure.story_video.layers.core.painted import PictureStudio
from sketch2life.infrastructure.story_video.modal_asset_integrity import (
    AssetHashMismatch,
    received_sha256,
)
from sketch2life.infrastructure.story_video.modal_part_cutter import give_up
from sketch2life.infrastructure.story_video.modal_picture_check import ModalPictureCheck
from sketch2life.infrastructure.story_video.modal_prop_cutter import (
    ModalPropCutter,
    PaintedCutter,
)
from sketch2life.infrastructure.story_video.modal_scratch import _ENVIRONMENT

APP_NAME: Final = "sketch2life-srs23-flux-image-dev"
FUNCTION_NAME: Final = "paint-video-pictures"
TIMEOUT_SECONDS: Final = 360.0
FAILED: Final = "VIDEO_PICTURE_PAINT_FAILED"
_PER_CALL: Final = 24  # the worker takes no more at once
_CUTS_KEPT: Final = 128  # more than the props of one video with all their tries

_LOG = logging.getLogger(__name__)


def _batches(requests: Sequence[PictureRequest]) -> list[dict[str, Any]]:
    listed = [
        {"kind": item.kind, "text": item.text, "light": item.light, "seed": item.seed}
        for item in requests
    ]
    return [
        {"pictures": listed[start : start + _PER_CALL]}
        for start in range(0, len(listed), _PER_CALL)
    ]


@dataclass(frozen=True, slots=True)
class PainterCut:
    mask: bytes | None  # a PNG; ``None`` when the painter looked and found nothing


class ModalPicturePainter:
    def __init__(
        self,
        *,
        function: Any | None = None,
        timeout_seconds: float = TIMEOUT_SECONDS,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._function = function
        self._timeout = timeout_seconds
        self._sleep = sleep
        self._cuts: dict[str, PainterCut] = {}  # by the picture's hash
        self._cuts_lock = threading.Lock()

    def cut_of(self, png: bytes) -> PainterCut | None:
        """The cut that came with this picture; ``None`` when the painter did not cut it."""

        with self._cuts_lock:
            return self._cuts.get(hashlib.sha256(png).hexdigest())

    def _keep_cuts(self, pictures: list[bytes], cuts: Any) -> None:
        """Cuts are an extra: a missing or odd list never fails a painting."""

        if not isinstance(cuts, list) or len(cuts) != len(pictures):
            return
        with self._cuts_lock:
            for png, cut in zip(pictures, cuts, strict=True):
                if (
                    not isinstance(cut, dict)
                    or "png" not in cut
                    or not isinstance(cut["png"], bytes | None)
                ):
                    continue
                if cut["png"] is not None:
                    received_sha256(cut["png"], cut.get("sha256"))
                if len(self._cuts) >= _CUTS_KEPT:
                    self._cuts.pop(next(iter(self._cuts)))
                self._cuts[hashlib.sha256(png).hexdigest()] = PainterCut(cut["png"])

    def paint(self, requests: Sequence[PictureRequest]) -> list[bytes]:
        pictures: list[bytes] = []
        deadline = time.monotonic() + self._timeout
        for payload in _batches(requests):
            if pictures and time.monotonic() >= deadline:
                raise VideoPipelineError(FAILED)
            pictures.extend(self._painted(payload, deadline))
        return pictures

    def paint_ahead(self, requests: Sequence[PictureRequest]) -> None:
        try:
            for payload in _batches(requests):
                self._resolve().spawn(payload)
        except Exception:  # noqa: BLE001 - the video run asks for them again
            _LOG.warning("video_pictures_ahead_failed")

    def _painted(self, payload: dict[str, Any], deadline: float) -> list[bytes]:
        started = time.monotonic()
        call = None
        answered = timed_out = False
        _LOG.info("video_remote_start name=%s", FUNCTION_NAME)
        try:
            call = self._resolve().spawn(payload)
            while True:
                try:
                    result = call.get(timeout=0)
                    answered = True
                    break
                except TimeoutError:
                    if time.monotonic() >= deadline:
                        timed_out = True
                        raise VideoPipelineError(FAILED) from None
                    self._sleep(min(2.0, max(0.0, deadline - time.monotonic())))
        except VideoPipelineError:
            raise
        except Exception:  # noqa: BLE001 - provider detail never leaves this layer
            raise VideoPipelineError(FAILED) from None
        finally:
            if call is not None and not answered:
                give_up(call)
            _LOG.info("video_remote_end name=%s seconds=%.3f timed_out=%s",
                      FUNCTION_NAME, time.monotonic() - started, timed_out)
        pictures = result.get("pictures") if isinstance(result, dict) else None
        if (
            not isinstance(pictures, list)
            or len(pictures) != len(payload["pictures"])
            or any(
                not isinstance(item, bytes) or not item.startswith(b"\x89PNG") for item in pictures
            )
        ):
            raise VideoPipelineError(FAILED)
        declared = result.get("sha256")  # a worker may declare one hash per picture
        if declared is not None and (
            not isinstance(declared, list) or len(declared) != len(pictures)
        ):
            raise AssetHashMismatch()
        for index, picture in enumerate(pictures):
            received_sha256(picture, None if declared is None else declared[index])
        self._keep_cuts(pictures, result.get("cuts"))
        return pictures

    def _resolve(self) -> Any:
        if self._function is None:
            import modal

            self._function = modal.Function.from_name(
                APP_NAME, FUNCTION_NAME, environment_name=_ENVIRONMENT
            )
        return self._function


def modal_picture_studio() -> PictureStudio:
    """Painting and cutting props with SAM 3 on the image worker, looking on the vision worker."""

    painter = ModalPicturePainter()
    return PictureStudio(painter, ModalPictureCheck(), PaintedCutter(painter, ModalPropCutter()))


__all__ = [
    "APP_NAME", "FAILED", "FUNCTION_NAME", "ModalPicturePainter", "PainterCut",
    "modal_picture_studio",
]
