"""The bell of a bicycle: when the words ring it, and how it looks as it rings."""

from __future__ import annotations

import math
import re
from collections.abc import Sequence
from typing import TYPE_CHECKING, Final

from PIL import Image, ImageDraw

if TYPE_CHECKING:
    from sketch2life.domain.layer_scene import Beat

_RUNG: Final = re.compile(r"\b(?:kính coong|reng reng|bấm chuông|rung chuông)\b", re.IGNORECASE)
_ENDS_MS: Final = 250.0  # it rings on this long after the words
_PRESSES: Final = 2.0  # a second
_FINE: Final = 4  # drawn this many times larger, then made smaller
_METAL: Final = (247, 200, 74)
_SHINE: Final = (255, 240, 190)
_INK: Final = (92, 62, 30)
_SOUND: Final = (232, 126, 24)


def rung_in(beats: Sequence[Beat]) -> tuple[tuple[int, int], ...]:
    """When the clauses that ring the bell are said, on the scene's clock."""

    return tuple((beat.start_ms, beat.end_ms) for beat in beats if _RUNG.search(beat.text))


def ringing(spans: Sequence[tuple[int, int]], ms: float) -> float | None:
    """How long the bell has been ringing (seconds) at ``ms``, or ``None`` when it is still."""

    for start, end in spans:
        if start <= ms <= end + _ENDS_MS:
            return (ms - start) / 1000
    return None


def pressed(rung: float | None) -> float:
    """How far the hand is over the bell (0 on the grip, 1 on the bell)."""

    return 0.0 if rung is None else math.sin(math.pi * _PRESSES * rung) ** 2


def drawn(radius: float, rung: float | None) -> tuple[Image.Image, float, float]:
    """The bell with the waves of its sound, and where the middle of its foot is in it."""

    room = 4.2 * radius
    side = max(8, math.ceil(2 * room))
    large = side * _FINE
    image = Image.new("RGBA", (large, large))
    draw = ImageDraw.Draw(image)
    x, foot, r = large / 2, large / 2, radius * _FINE
    line = max(2, round(0.2 * r))
    if rung is not None:
        x += 0.12 * r * math.sin(math.tau * 9 * rung)  # it trembles
        for wave in range(2):
            gone = (_PRESSES * rung + wave / 2) % 1.0
            reach = (1.5 + 1.9 * gone) * r
            ink = (*_SOUND, round(235 * (1 - gone) ** 0.7))
            box = (x - reach, foot - 0.6 * r - reach, x + reach, foot - 0.6 * r + reach)
            for start in (-62, 180 + 22):
                draw.arc(box, start, start + 40, fill=ink, width=line)
    draw.line((x, foot - r, x, foot - 1.35 * r), fill=_INK, width=line)
    draw.ellipse((x - 0.24 * r, foot - 1.6 * r, x + 0.24 * r, foot - 1.12 * r), fill=_INK)
    dome = (x - r, foot - r, x + r, foot + r)
    draw.pieslice(dome, 180, 360, fill=_METAL, outline=_INK, width=line)
    draw.arc((x - 0.62 * r, foot - 0.68 * r, x + 0.62 * r, foot + 0.6 * r), 195, 250,
             fill=_SHINE, width=line)
    draw.rounded_rectangle((x - 1.12 * r, foot - 0.14 * r, x + 1.12 * r, foot + 0.16 * r),
                           0.14 * r, fill=_INK)
    return image.resize((side, side), Image.Resampling.LANCZOS), side / 2, side / 2


__all__ = ["drawn", "pressed", "ringing", "rung_in"]
