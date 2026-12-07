"""Painted props cut by SAM 3, asked for by name (FEAT-101).

The painting worker cuts what it paints. The segmentation worker is asked only for what it could
not cut, and is not waited for long: a prop can be cut by its paper instead.
"""

from __future__ import annotations

import io
import logging
import time
from collections.abc import Callable, Sequence
from typing import Any, Final

from PIL import Image

from sketch2life.application.video_pipeline.ports import PropCutterPort, VideoPipelineError
from sketch2life.infrastructure.story_video.modal_asset_integrity import received_sha256
from sketch2life.infrastructure.story_video.modal_part_cutter import (
    APP_NAME,
    FUNCTION_NAME,
    give_up,
)
from sketch2life.infrastructure.story_video.modal_scratch import _ENVIRONMENT

TIMEOUT_SECONDS: Final = 45.0  # a cold cut with a GPU at hand took about 20 s
FAILED: Final = "VIDEO_PICTURE_CUT_FAILED"
_PER_CALL: Final = 24  # the worker takes no more at once

_LOG = logging.getLogger(__name__)


def _mask(answer: bytes, picture: bytes) -> Image.Image:
    """The mask as grey levels; one that is not the size of its picture is no answer."""

    with Image.open(io.BytesIO(picture)) as asked:
        size = asked.size
    with Image.open(io.BytesIO(answer)) as opened:
        if opened.size != size:
            raise VideoPipelineError(FAILED)
        return opened.convert("L")


class ModalPropCutter:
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

    def cut_things(self, items: Sequence[tuple[bytes, str]]) -> list[Image.Image | None]:
        masks: list[Image.Image | None] = []
        for start in range(0, len(items), _PER_CALL):
            masks.extend(self._cut(items[start : start + _PER_CALL]))
        return masks

    def _cut(self, items: Sequence[tuple[bytes, str]]) -> list[Image.Image | None]:
        try:
            call = self._resolve().spawn(
                {"things": [{"png": png, "name": name} for png, name in items]}
            )
            answers = self._wait(call)["things"]
            if len(answers) != len(items):
                raise VideoPipelineError(FAILED)
            for answer in answers:
                if answer["png"] is not None:
                    received_sha256(answer["png"], answer.get("sha256"))
            return [
                None if answer["png"] is None else _mask(answer["png"], picture)
                for (picture, _name), answer in zip(items, answers, strict=True)
            ]
        except VideoPipelineError:
            raise
        except Exception:  # noqa: BLE001 - provider detail never leaves this layer
            raise VideoPipelineError(FAILED) from None

    def _wait(self, call: Any) -> Any:
        started = time.monotonic()
        deadline = started + self._timeout
        answered = timed_out = False
        _LOG.info("video_remote_start name=%s", FUNCTION_NAME)
        try:
            while True:
                try:
                    result = call.get(timeout=0)
                    answered = True
                    return result
                except TimeoutError:
                    if time.monotonic() >= deadline:
                        timed_out = True
                        raise VideoPipelineError(FAILED) from None
                    self._sleep(2.0)
        finally:
            if not answered:
                give_up(call)
            _LOG.info("video_remote_end name=%s seconds=%.3f timed_out=%s",
                      FUNCTION_NAME, time.monotonic() - started, timed_out)

    def _resolve(self) -> Any:
        if self._function is None:
            import modal

            self._function = modal.Function.from_name(
                APP_NAME, FUNCTION_NAME, environment_name=_ENVIRONMENT
            )
        return self._function


class PaintedCutter:
    """The painter's own cuts; the separate cutter only for what the painter did not cut."""

    def __init__(self, painter: Any, fallback: PropCutterPort) -> None:
        self._painter = painter  # has ``cut_of(png)``
        self._fallback = fallback

    def cut_things(self, items: Sequence[tuple[bytes, str]]) -> list[Image.Image | None]:
        masks: list[Image.Image | None] = [None] * len(items)
        uncut: list[int] = []
        for index, (picture, _name) in enumerate(items):
            cut = self._painter.cut_of(picture)
            if cut is None:
                uncut.append(index)
            elif cut.mask is not None:
                try:
                    masks[index] = _mask(cut.mask, picture)
                except Exception:  # noqa: BLE001 - an unreadable mask counts as not cut
                    uncut.append(index)
        if uncut:
            try:
                found = self._fallback.cut_things([items[index] for index in uncut])
            except VideoPipelineError as error:
                _LOG.warning("video_prop_cutter_unavailable code=%s", error.code)
            else:
                for index, mask in zip(uncut, found, strict=True):
                    masks[index] = mask
        return masks


__all__ = ["FAILED", "ModalPropCutter", "PaintedCutter"]
