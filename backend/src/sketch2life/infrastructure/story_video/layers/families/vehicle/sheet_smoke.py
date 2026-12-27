"""A train's smoke, as its character sheet drew it.

The sheet shows the same side view twice, once with a small puff over the chimney and once with a
big cloud. The smoke is lifted off each figure (grey crayon above the coloured body) and kept as
two pictures, sized by the body they came with; the renderer lets them leave the chimney, drift
back and up, swell from the small puff to the big cloud and fade, in place of puffs drawn by code.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

import numpy as np
from PIL import Image

_COLOURED: Final = 55  # a pixel with this much spread between its channels is crayon colour
_GREY: Final = 40  # less than this spread, and not dark: smoke (a wheel's black is not)
_DARK: Final = 90
_PAPER: Final = 225  # lighter than this in every channel is paper
_LEAST: Final = 40  # fewest smoke pixels worth keeping


@dataclass(frozen=True)
class Smoke:
    """The small puff and the big cloud, each with its size as a share of its body's width."""

    small: Image.Image
    big: Image.Image
    small_share: float
    big_share: float


def _lifted(figure: Image.Image) -> tuple[Image.Image, float] | None:
    rgba = np.asarray(figure.convert("RGBA"))
    rgb = rgba[..., :3].astype(int)
    solid = (rgba[..., 3] > 128) & (rgb.min(axis=2) < _PAPER)  # not the sheet's white paper
    spread = rgb.max(axis=2) - rgb.min(axis=2)
    coloured = solid & (spread > _COLOURED)
    rows = np.flatnonzero(coloured.sum(axis=1) >= 3)
    if not len(rows):
        return None
    top = int(rows[0])
    body = np.flatnonzero(solid[top:].any(axis=0))
    if not len(body):
        return None
    width = float(body[-1] - body[0] + 1)
    grey = solid & (spread < _GREY) & (rgb.min(axis=2) > _DARK)
    grey[top + 1:] = False  # smoke is what rises above the body's highest crayon
    if int(grey.sum()) < _LEAST:
        return None
    puff = rgba.copy()
    puff[..., 3] = np.where(grey, rgba[..., 3], 0)
    cut = Image.fromarray(puff, "RGBA")
    box = cut.getchannel("A").getbbox()
    return (cut.crop(box), width) if box else None


def smoke_of(figures: list[Image.Image]) -> Smoke | None:
    """The smoke of the two figures of a smoke sheet (small puff first), or ``None`` when
    either shows none."""

    if len(figures) != 2:
        return None
    small, big = _lifted(figures[0]), _lifted(figures[1])
    if small is None or big is None:
        return None
    return Smoke(small[0], big[0], small[0].width / small[1], big[0].width / big[1])


def _fade(age: float) -> float:
    return min(1.0, age * 6) * (1.0 - age) ** 1.2


def sheet_plume(
    picture: Image.Image, point: tuple[float, float], seconds: float, left: bool,
    smoke: Smoke, body_width: float,
) -> None:
    """The drawn smoke leaving the chimney at ``point`` over a body ``body_width`` wide: puffs
    drift back and up, a small puff swelling into a big cloud as it ages, and are gone before
    the next leaves."""

    layer = Image.new("RGBA", picture.size)
    back = 1 if left else -1
    count = 3
    for index in range(count):
        age = (seconds * 0.45 + index / count) % 1
        source, share = (smoke.small, smoke.small_share) if age < 0.45 else (
            smoke.big, smoke.big_share)
        wide = max(2, round(share * body_width * (0.7 + 0.5 * age)))
        high = max(2, round(source.height * wide / source.width))
        puff = source.resize((wide, high), Image.Resampling.LANCZOS)
        if not left:
            puff = puff.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        faded = np.asarray(puff.getchannel("A"), dtype=np.float32) * _fade(age)
        puff.putalpha(Image.fromarray(faded.astype(np.uint8), "L"))
        x = point[0] + back * 0.55 * body_width * age - wide / 2
        y = point[1] - high - 0.18 * body_width * age
        layer.paste(puff, (round(x), round(y)), puff)
    picture.paste(layer, (0, 0), layer)
