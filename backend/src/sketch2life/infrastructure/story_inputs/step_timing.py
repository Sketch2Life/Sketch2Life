"""Privacy-safe timing for the story-input provider calls."""

from __future__ import annotations

import hashlib
import logging
import time
from contextlib import suppress
from types import TracebackType
from typing import Literal

from sketch2life.application.ports.parent_story_inputs import (
    DrawingAnalysisOutcomeUnknown,
    StoryGenerationOutcomeUnknown,
)

_LOGGER = logging.getLogger("sketch2life.api")


class StepTiming:
    def __init__(self, step: Literal["drawing_analysis", "story_generation"], run_id: str):
        self._step = step
        self._run_id = run_id
        self._started: int | None = None

    def __enter__(self) -> StepTiming:
        with suppress(BaseException):
            self._started = time.monotonic_ns()
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> Literal[False]:
        try:
            if self._started is not None:
                duration_ms = max(0, (time.monotonic_ns() - self._started) // 1_000_000)
                reference = hashlib.sha256(self._run_id.encode("utf-8")).hexdigest()[:12]
                outcome = (
                    "OK" if exc_type is None else
                    "UNKNOWN" if isinstance(
                        exc, (DrawingAnalysisOutcomeUnknown, StoryGenerationOutcomeUnknown)
                    ) else "FAILED"
                )
                _LOGGER.info(
                    "story_step step=%s request_ref=%s outcome=%s duration_ms=%d",
                    self._step, reference, outcome, duration_ms,
                )
        except BaseException:  # noqa: BLE001 - logging must never change the result
            pass
        return False
