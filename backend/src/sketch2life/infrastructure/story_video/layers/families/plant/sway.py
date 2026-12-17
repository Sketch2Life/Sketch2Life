"""A plant swaying in the wind: bent from its planted foot, and only a little while it stays."""

from __future__ import annotations

import math
from typing import Final

from PIL import Image

from sketch2life.infrastructure.story_video.layers.core.bend import _STEP

STAY_SWAY: Final = 0.5  # share of the full sway a standing plant keeps


def bowing(picture: Image.Image, reach: float) -> Image.Image:
    """A plant bent by the wind: its foot planted, its top ``reach`` pixels aside (positive: to
    the right), curving more the higher up. Wider by the margin on both sides."""

    if abs(reach) < 0.25:
        return picture
    width, height = picture.size
    box = picture.getbbox() or (0, 0, width, height)
    top, foot = box[1], box[3]
    margin = math.ceil(abs(reach)) + 1

    def aside(y: float) -> float:
        share = min(max((foot - y) / max(foot - top, 1), 0.0), 1.0)
        return reach * share * share

    rows = [*range(0, height, _STEP), height]
    mesh = []
    for upper, lower in zip(rows, rows[1:], strict=False):
        a, b = -margin - aside(upper), -margin - aside(lower)
        wide = width + 2 * margin
        mesh.append((
            (0, upper, wide, lower), (a, upper, b, lower, b + wide, lower, a + wide, upper),
        ))
    return picture.transform(
        (width + 2 * margin, height), Image.Transform.MESH, mesh, Image.Resampling.BICUBIC
    )
