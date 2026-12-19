"""Runway and flight poses for a plane, including its paper landing gear."""

from __future__ import annotations

import re
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw

from sketch2life.infrastructure.story_video.layers.core.crayon import stroke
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
        return _ease((share - .12) / .52)
    if action == "descend":
        return 1 - _ease((share - .08) / .69)
    return float(place == "sky")


def bare_belly(picture: Image.Image) -> bool:
    """A narrow, lower extension under the main fuselage is the child's own gear."""
    ink = np.asarray(picture.getchannel("A")) > 110
    height, width = ink.shape
    body = ink[:, round(.22 * width):round(.78 * width)]
    if not body.size or not body.any():
        return False
    coverage = body.mean(axis=1)
    rows = np.flatnonzero(coverage >= .38)
    low = np.flatnonzero(coverage >= .025)
    return bool(rows.size and low[-1] - rows[-1] < max(3, height * .09))


@lru_cache(maxsize=8)
def _gear(size: tuple[int, int]) -> Image.Image:
    width, height = size
    reach = max(6, round(height * .15))
    picture = Image.new("RGBA", (width, reach * 2))
    for share in (.32, .67):
        x = round(width * share)
        stroke(picture, [(x, 1), (x, reach + 2)], (106, 106, 111), max(2, reach / 4))
        r = max(2, round(reach * .32))
        draw = ImageDraw.Draw(picture)
        draw.ellipse((x - r, reach - r, x + r, reach + r), fill=(66, 63, 70))
        draw.ellipse((x - r / 2, reach - r / 2, x + r / 2, reach + r / 2),
                     fill=(172, 170, 164))
    return picture


def add_gear(layer: Image.Image) -> Image.Image:
    """Attach crayon struts at the bottom of the two fuselage columns."""
    gear = _gear(layer.size)
    reach = gear.height // 2
    result = Image.new("RGBA", (layer.width, layer.height + gear.height))
    ink = layer.getchannel("A").point(lambda alpha: 255 if alpha > 110 else 0)
    for share in (.32, .67):
        x = round(layer.width * share)
        half = max(3, round(reach * .4))
        lo, hi = max(0, x - half), min(layer.width, x + half + 1)
        bounds = ink.crop((lo, 0, hi, layer.height)).getbbox()
        if bounds:
            sprite = gear.crop((lo, 0, hi, gear.height))
            result.alpha_composite(sprite, (lo, max(0, bounds[3] - 3)))
    result.alpha_composite(layer)
    return result.crop((0, 0, layer.width, max(layer.height, result.getbbox()[3])))
