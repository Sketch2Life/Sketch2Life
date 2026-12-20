"""Runway and flight poses for a plane, including its paper landing gear."""

from __future__ import annotations

import re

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
