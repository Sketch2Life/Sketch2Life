"""The time of day a scene's words tell, shown on its scenery (no new picture is painted).

A scene told at dawn ("trời sắp sáng", "bình minh") is the same place in early light: the sky
pale lilac high up and pink-peach low down, the land warm and a little dim. The scenery (the
place and the things set in it, not the child's drawing) takes that light shortly after the
scene begins and gives it back before it ends, so the scenes before and after, told by day,
meet it in daylight at the cut. Where the next or the last scene is told at the same time of
day, the light stays on through that cut.

A scene that already has another light (evening, night: ``light_of``) keeps it; a scene
without such words is untouched, the very same picture.
"""

from __future__ import annotations

import math
import re
from collections.abc import Sequence
from dataclasses import dataclass
from functools import lru_cache
from typing import Final

from PIL import Image, ImageChops

from sketch2life.domain.layer_stage import SceneWords, light_of

_DAWN_WORDS: Final = (
    "trời sắp sáng", "sắp sáng", "tờ mờ sáng", "rạng sáng", "rạng đông", "bình minh",
    "sáng sớm", "sớm tinh mơ", "tinh mơ", "mặt trời mọc", "mặt trời lên",
    "dawn", "daybreak", "sunrise", "early morning",
)
_DAWN: Final = re.compile(
    r"(?<!\w)(?:" + "|".join(re.escape(w) for w in sorted(_DAWN_WORDS, key=len, reverse=True))
    + r")(?!\w)"
)
_FADE_MS: Final = 800.0  # the light comes on (and goes) over this long
# Dawn: the land is multiplied by this warm colour and dimmed; the sky goes from lilac at the
# top to a pink-peach glow at the horizon (a share of the picture's height).
_DAWN_LAND: Final = (255, 218, 204)
_DAWN_TOP: Final = ((176, 160, 214), 0.16)
_DAWN_GLOW: Final = ((255, 172, 146), 0.28)
_HORIZON: Final = 0.62
_DAWN_BRIGHTNESS: Final = 0.9


@dataclass(frozen=True, slots=True)
class Daylight:
    """The time of day a scene is shown at and whether it comes on at its start (``fade_in``)
    and goes at its end (``fade_out``): not where the scene next to it is at the same time.
    """

    time: str
    fade_in: bool = True
    fade_out: bool = True


def time_told(narration: str) -> str | None:
    """The time of day these words tell, if one the scenery can show: "dawn", else nothing."""

    return "dawn" if _DAWN.search(narration.casefold()) else None


def _time_of(words: Sequence[SceneWords], index: int) -> str | None:
    told = next((w for w in words if w.index == index), None)
    if told is None or light_of(told) != "day":
        return None
    return time_told(told.narration)


def daylight_of(words: Sequence[SceneWords], index: int) -> Daylight | None:
    """The time of day scene ``index`` is shown at, from its own words; nothing by plain day."""

    time = _time_of(words, index)
    if time is None:
        return None
    return Daylight(
        time,
        fade_in=_time_of(words, index - 1) != time,
        fade_out=_time_of(words, index + 1) != time,
    )


def _eased(share: float) -> float:
    share = min(max(share, 0.0), 1.0)
    return 0.5 - 0.5 * math.cos(math.pi * share)


def strength(daylight: Daylight, ms: float, last_ms: float) -> float:
    """How far the scenery is in that light at ``ms`` (0 by day, 1 wholly)."""

    fade = min(_FADE_MS, max(last_ms, 1.0) / 4)
    share = 1.0
    if daylight.fade_in:
        share = min(share, _eased(ms / fade))
    if daylight.fade_out:
        share = min(share, _eased((last_ms - ms) / fade))
    return share


@lru_cache(maxsize=4)
def _dawn_layers(size: tuple[int, int]) -> tuple[Image.Image, Image.Image, Image.Image]:
    """The sky's colour from top to horizon, how much of it shows on each row, and the warm
    colour the land is multiplied by (all of the picture's size).
    """

    width, height = size
    horizon = max(2, round(height * _HORIZON))
    (top, top_share), (glow, glow_share) = _DAWN_TOP, _DAWN_GLOW
    colour = Image.new("RGB", (1, height))
    amount = Image.new("L", (1, height))
    for row in range(height):
        share = min(row / horizon, 1.0)
        tone = tuple(round(a + (b - a) * share) for a, b in zip(top, glow, strict=True))
        colour.putpixel((0, row), tone)
        if row <= horizon:
            weight = top_share + (glow_share - top_share) * share ** 1.5
        else:  # below the horizon the glow lies thinly on the land
            weight = glow_share * max(0.2, 1.0 - 2.0 * (row - horizon) / max(height - horizon, 1))
        amount.putpixel((0, row), round(255 * weight))
    land = Image.new("RGB", size, _DAWN_LAND)
    return colour.resize(size), amount.resize(size), land


def _dawn(picture: Image.Image) -> Image.Image:
    colour, amount, land = _dawn_layers(picture.size)
    warm = ImageChops.multiply(picture, land)
    lit = Image.composite(colour, warm, amount)
    return lit.point(lambda value: round(value * _DAWN_BRIGHTNESS))


def daylit(
    picture: Image.Image, daylight: Daylight | None, ms: float, last_ms: float,
) -> Image.Image:
    """The scenery in the light of its time of day at ``ms``; by plain day the same picture."""

    if daylight is None:
        return picture
    share = strength(daylight, ms, last_ms)
    if share <= 0.0:
        return picture
    shown = picture.convert("RGB")
    lit = _dawn(shown)
    if share < 1.0:
        lit = Image.blend(shown, lit, share)
    return lit if lit.mode == picture.mode else lit.convert(picture.mode)


def daylit_strip(
    strip: Image.Image, at: tuple[int, int], size: tuple[int, int],
    daylight: Daylight | None, ms: float, last_ms: float,
) -> Image.Image:
    """A strip of the ground laid over the scenery at ``at``, in the same light as the rows it
    covers: left in the light of day, its upper edge shows as a line across a dawn.
    """

    if daylight is None or strength(daylight, ms, last_ms) <= 0.0:
        return strip
    placed = Image.new("RGB", size)
    placed.paste(strip.convert("RGB"), at)
    lit = daylit(placed, daylight, ms, last_ms).crop(
        (at[0], at[1], at[0] + strip.width, at[1] + strip.height)
    ).convert("RGBA")
    lit.putalpha(strip.getchannel("A"))
    return lit


__all__ = [
    "Daylight", "daylight_of", "daylit", "daylit_strip", "strength", "time_told",
]
