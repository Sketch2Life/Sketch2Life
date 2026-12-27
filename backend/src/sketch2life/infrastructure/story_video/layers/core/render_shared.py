"""Values and helpers shared by the layer renderer and its trait-family modules."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from sketch2life.domain.layer_rig import (
    Walk,
    concept_of_part,
)

_COUNT_HOLD_MS: Final = 1_000

_WING_STEP_MS: Final = 320  # between one wing's number and the next

_FULL_COUNT_MS: Final = 2_000  # a finished count of wings or feelers stays this long
_LEG_STEP_MS: Final = 300

_SETTLE_MS: Final = 750

# Now and then the head of a four-legged drawing that stands still twitches, moving the ears.
_TWITCH_DEGREES: Final = 3.0
_TWITCH_SECONDS: Final = 0.36
_TWITCH_EVERY: Final = 2.9

_SAFE: Final = 0.05  # the subject keeps this share of the frame clear at every edge

_LABEL_FLOOR: Final = 0.78  # leave room for a two-line burned-in caption

_TAUGHT: Final = ("part", "count")

_INK: Final = (35, 35, 55)
_ORANGE: Final = (214, 100, 0)

Rect = tuple[float, float, float, float]


@dataclass(frozen=True)
class _Crossing:
    start: float
    end: float
    x: float
    target: float
    feet: float
    walk: Walk | None
    # A walker that walks on while the picture goes by to the next one (``SceneEdge.ground``):
    # the way it walks (-1 left, 1 right; 0: it crosses the edge of a picture that stands still)
    # and how long it has walked already when this side of the cut begins, in seconds.
    way: int = 0
    offset: float = 0.0


def _landmark(label: str) -> str:
    return "body" if label == "thân hình" else concept_of_part(label) or label


def _ease(value: float) -> float:
    value = min(max(value, 0.0), 1.0)
    return value * value * (3 - 2 * value)
