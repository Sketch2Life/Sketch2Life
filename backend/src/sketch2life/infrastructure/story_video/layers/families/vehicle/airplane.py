"""Runway and flight poses for a plane, including its paper landing gear."""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import Final

from sketch2life.infrastructure.story_video.layers.core.render_shared import _ease

_LANDING = re.compile(r"\b(hạ cánh|tiếp đất|đáp (?:xuống|ở)|chạm đường băng|lands?|landing|touches down)\b")
_TAKEOFF = re.compile(r"\b(cất cánh|vút lên|bay lên rồi|bay lên cao|lên cao|takes? off|taking off)\b")
_FLYING = re.compile(
    r"\b(bay giữa|bay tới|bay qua|bay tiếp|đang bay|trên mây|giữa mây|phía dưới|"
    r"flies|flying|in the clouds|aloft|below)\b"
)
_CLOUD = re.compile(r"\b(đám mây|mây (to|trắng|xám|đen)|cloud)")
_RUNWAY = re.compile(
    r"\b(đang đậu|đỗ|lăn bánh|chạy(?: thật)? nhanh|ở sân bay|trên đường băng|"
    r"taxi(?:es|ing)?|parked|at the airport|on the runway|runs? fast)\b"
)


_ROLLS = re.compile(
    r"\b(lăn bánh|chạy(?: thật)? nhanh|đường băng|taxi(?:es|ing)?|runway|runs? fast)\b"
)
_PARKS = re.compile(r"\b(đang đậu|đậu|đỗ|dừng (?:lại|hẳn)|parked|parks?|stops?)\b")
APRON: Final = "apron"  # the library's picture of where planes park: never the runway
T_MARK: Final = 0.5  # of that picture's width: its yellow stop mark, where the nose wheel stands
LAND_LEAST_MS: Final = 2_200  # a landing is not shown shorter than this before the apron
PARK_LEAST_MS: Final = 3_000  # ... and the apron no shorter than this after it
_ROLL_IN_MS: Final = 1_300  # it rolls up to its stop mark in this time
STEPS_MS: Final = 500  # the steps are wheeled up to its door in this time


def rolls_in_ms(left_ms: float) -> float:
    """How long a plane takes to roll up to its stop mark when ``left_ms`` of the scene is left:
    most of that is kept for it to stand and be boarded."""

    return min(_ROLL_IN_MS, 0.4 * max(left_ms, 0.0))


def stands_parked(words: str, action: str | None) -> bool:
    """Is a plane on the ground told to stand: it neither takes off, lands nor rolls down the
    runway? Then it is shown on the apron, where planes park and people get on."""

    if action in ("rise", "descend"):
        return False
    return not (_ROLLS.search(words) or _TAKEOFF.search(words) or _LANDING.search(words))


def parks_at(clauses: Sequence[tuple[int, str]], duration_ms: int, *, people: bool) -> int | None:
    """When (ms on its clock) a scene in which the plane lands goes on to the apron: where the
    words after the landing have it parked. Words that tell people get on and off, with no clause
    of their own, take the scene's second half. ``None``: the scene ends on the runway."""

    at: int | None = None
    landed = False
    for start, text in clauses:
        words = text.casefold()
        if landed and _PARKS.search(words) and not _LANDING.search(words):
            at = start
            break
        landed = landed or bool(_LANDING.search(words))
    if at is None:
        if not people:
            return None
        at = duration_ms // 2
    if duration_ms < LAND_LEAST_MS + PARK_LEAST_MS:
        return round(0.45 * duration_ms)
    return min(max(at, LAND_LEAST_MS), duration_ms - PARK_LEAST_MS)


def plane_stage(previous: str, words: str) -> tuple[str, str | None]:
    """Carry the physical state from one spoken line to the next."""
    # A line that shows the airport to a plane in the air brings it down there.
    if _LANDING.search(words) or previous == "sky" and re.search(r"\b(sân bay|airport)\b", words):
        return "airport", "descend" if previous == "sky" else "stay"
    # A cloud in the way is met up in the air, never on the runway.
    if _TAKEOFF.search(words) or (_FLYING.search(words) or _CLOUD.search(words)) and (
        previous == "airport"
    ):
        return "sky", "rise" if previous == "airport" else "cross"
    if _RUNWAY.search(words):
        return "airport", "descend" if previous == "sky" else "cross"
    return previous, None


def altitude(place: str, action: str, ms: float, duration: float) -> float:
    """Flight height as a share of the rise from runway to cruising level."""
    share = ms / max(duration, 1)
    if action == "rise":
        return _ease((share - .3) / .55)
    if action == "descend":
        return 1 - _ease((share - .08) / .69)
    return float(place == "sky")
