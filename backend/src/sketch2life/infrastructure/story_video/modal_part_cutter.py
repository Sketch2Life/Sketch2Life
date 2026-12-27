"""The parts of one subject as masks, cut by the segmentation worker (FEAT-099 P5)."""

from __future__ import annotations

import io
import logging
import time
from collections.abc import Callable, Sequence
from typing import Any, Final

from PIL import Image

from sketch2life.application.video_pipeline.ports import VideoPipelineError
from sketch2life.domain.layer_rig import PART_CONCEPTS
from sketch2life.infrastructure.story_video.layers.core.parts import (
    PartMask,
    agreed,
    without_repeats,
)
from sketch2life.infrastructure.story_video.modal_asset_integrity import received_sha256
from sketch2life.infrastructure.story_video.modal_scratch import _ENVIRONMENT

APP_NAME: Final = "sketch2life-srs23-part-segment-dev"
FUNCTION_NAME: Final = "cut-drawing-parts"
CHAIN: Final = ("sam3_box", "sam2_box", "sam3_text")  # tried in this order
ROUTES: Final = ("sam3_text", "sam3_box", "sam2_box", "agree", "chain")
# The worker's GPU can be many minutes away; without an answer the subject moves whole.
# FEAT-118: a cold container boots and loads its part models before it cuts; the first cut of
# 2026-12-12 was given up after 90 s. A warm cut answers in seconds, so this only bounds the cold
# one.
TIMEOUT_SECONDS: Final = 240.0
FAILED: Final = "VIDEO_PARTS_CUT_FAILED"
_SCORED: Final = "sam3_text"  # the route whose masks are kept by their score

_LOG = logging.getLogger(__name__)


def give_up(call: Any) -> None:
    """Ask to cancel a call nobody waits for; a failure stays quiet.

    No promise: of two calls cancelled while queued in a trial, one ran anyway, and the other
    still started a container, minutes later.
    """

    try:
        call.cancel()
    except Exception:  # noqa: BLE001 - the worker then runs it for nothing
        _LOG.warning("video_cut_call_not_cancelled")


class ModalPartCutter:
    def __init__(
        self,
        route: str,
        *,
        threshold: float = 0.3,
        function: Any | None = None,
        timeout_seconds: float = TIMEOUT_SECONDS,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        if route not in ROUTES:
            raise ValueError("VIDEO_PART_ROUTE_INVALID")
        self._route = route
        self._threshold = threshold
        self._function = function
        self._timeout = timeout_seconds
        self._sleep = sleep

    def cut(
        self,
        crop_png: bytes,
        boxes: Sequence[tuple[str, tuple[float, float, float, float]]],
        window: tuple[int, int, int, int],
    ) -> list[PartMask]:
        """Masks the size of the crop. ``boxes`` are shares of it, ``window`` its place."""

        if self._route == "chain":
            return self.candidates(crop_png, boxes, window)[0]
        routes = ["sam3_text", "sam3_box"] if self._route == "agree" else [self._route]
        answers = self._asked(crop_png, boxes, routes)
        size = (window[2] - window[0], window[3] - window[1])
        found = {route: self._masks(answers.get(route), route, size) for route in routes}
        if self._route == "agree":
            return agreed(found["sam3_text"], found["sam3_box"])
        return found[self._route]

    def candidates(
        self,
        crop_png: bytes,
        boxes: Sequence[tuple[str, tuple[float, float, float, float]]],
        window: tuple[int, int, int, int],
    ) -> list[list[PartMask]]:
        """The cuts to try, the preferred one first. A chain asks all its routes in one call and
        leaves out those that failed; any other route offers its one cut.
        """

        if self._route != "chain":
            return [self.cut(crop_png, boxes, window)]
        answers = self._asked(crop_png, boxes, list(CHAIN))
        size = (window[2] - window[0], window[3] - window[1])
        offered = [
            self._masks(answers[route], route, size)
            for route in CHAIN if route in answers and not answers[route]["error"]
        ]
        if not offered:
            raise VideoPipelineError(FAILED)
        return offered

    def _asked(
        self,
        crop_png: bytes,
        boxes: Sequence[tuple[str, tuple[float, float, float, float]]],
        routes: list[str],
    ) -> dict[str, Any]:
        try:
            call = self._resolve_function().spawn(
                {
                    "drawings": [
                        {
                            "id": "subject",
                            "png": crop_png,
                            "boxes": [{"concept": c, "box": list(box)} for c, box in boxes],
                        }
                    ],
                    "routes": routes,
                }
            )
            return {item["route"]: item for item in self._wait(call)["answers"]}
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
                    self._sleep(min(3.0, max(0.0, deadline - time.monotonic())))
        finally:
            if not answered:
                give_up(call)
            _LOG.info("video_remote_end name=%s seconds=%.3f timed_out=%s",
                      FUNCTION_NAME, time.monotonic() - started, timed_out)

    def _masks(self, answer: Any, route: str, size: tuple[int, int]) -> list[PartMask]:
        try:
            if answer is None or answer["error"]:
                raise VideoPipelineError(FAILED)
            parts, least = answer["parts"], 0.0
            if route == _SCORED:  # the surest first, so that its repeats are the ones left out
                parts = sorted(parts, key=lambda part: -part["score"])
                least = self._threshold
            masks = []
            for part in parts:
                if part["concept"] not in PART_CONCEPTS:
                    raise VideoPipelineError(FAILED)
                if part["score"] < least:
                    continue
                received_sha256(part["png"], part.get("sha256"))
                with Image.open(io.BytesIO(part["png"])) as opened:
                    if opened.size != size:
                        raise VideoPipelineError(FAILED)
                    masks.append(PartMask(part["concept"], opened.convert("L")))
        except VideoPipelineError:
            raise
        except Exception:  # noqa: BLE001 - provider detail never leaves this layer
            raise VideoPipelineError(FAILED) from None
        return without_repeats(masks) if route == _SCORED else masks

    def _resolve_function(self) -> Any:
        if self._function is None:
            import modal

            self._function = modal.Function.from_name(
                APP_NAME, FUNCTION_NAME, environment_name=_ENVIRONMENT
            )
        return self._function


__all__ = ["CHAIN", "FAILED", "ROUTES", "ModalPartCutter", "give_up"]
