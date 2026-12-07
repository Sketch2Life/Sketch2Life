"""Start the painter and the voice while the story is being written (FEAT-101 P5).

Both take a while to load. The calls carry no data; an unused container stops by itself, and a
failure only means that the first painting or sentence is slower.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import Any, Final

from sketch2life.infrastructure.ai.modal_qwen_warm_up import QwenWarmUp
from sketch2life.infrastructure.story_video.modal_narration import (
    APP_NAME as VOICE_APP,
)
from sketch2life.infrastructure.story_video.modal_narration import SET_FUNCTION_NAME
from sketch2life.infrastructure.story_video.modal_picture_painter import (
    APP_NAME as PAINT_APP,
)
from sketch2life.infrastructure.story_video.modal_picture_painter import FUNCTION_NAME

IDLE_WINDOW_SECONDS: Final = 240.0  # shorter than the containers' idle time


class _PainterWarmUp(QwenWarmUp):
    APP = PAINT_APP
    FUNCTION = FUNCTION_NAME
    EVENT = "painter_warm_up_not_dispatched"
    WINDOW = IDLE_WINDOW_SECONDS


class _VoiceWarmUp(QwenWarmUp):
    APP = VOICE_APP
    FUNCTION = SET_FUNCTION_NAME
    EVENT = "voice_warm_up_not_dispatched"
    WINDOW = IDLE_WINDOW_SECONDS


class StoryMediaWarmUp:
    def __init__(
        self,
        *,
        painter: Any | None = None,
        voice: Any | None = None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._warm_ups = (
            _PainterWarmUp(function=painter, clock=clock),
            _VoiceWarmUp(function=voice, clock=clock),
        )

    def request(self) -> None:
        for warm_up in self._warm_ups:
            warm_up.request()


def compose_story_media_warm_up(settings: Any) -> StoryMediaWarmUp | None:
    """Warming costs GPU time, so it needs its switch; only the painting pipeline has these two."""

    wanted = (
        settings.story_pipeline
        and settings.story_video_warm_up
        and settings.story_video_engine == "layers"
        and settings.story_video_adapters != "unconfigured"
    )
    return StoryMediaWarmUp() if wanted else None


__all__ = ["StoryMediaWarmUp", "compose_story_media_warm_up"]
