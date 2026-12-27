"""A swimmer's whole body bending as it swims, also when no tail could be cut."""

from __future__ import annotations

import math
from typing import Final

from PIL import Image

from sketch2life.infrastructure.story_video.layers.core.bend import _STEP

_HEAD_SHARE: Final = 0.2  # the front of a swimmer that does not bend
_BODY_LAG: Final = 1.4  # radians the tail end is behind the middle of the body
BODY_WAVE: Final = 0.23  # the tail end swings by this share of the swimmer's height
_BEND_RISE: Final = 1.4  # how fast the bend grows from the head to the tail end


def undulating(picture: Image.Image, facing: str, reach: float, phase: float) -> Image.Image:
    """A swimmer's body bending as it swims: the head steady, the tail end swinging by ``reach``
    pixels, the bend running from the head to the tail. Taller by the margin on both sides."""

    if reach < 0.25:
        return picture
    width, height = picture.size
    margin = math.ceil(reach) + 1

    def drop(x: float) -> float:
        behind = (width - x if facing == "right" else x) / max(width, 1)
        share = min(max((behind - _HEAD_SHARE) / (1 - _HEAD_SHARE), 0.0), 1.0)
        # The middle of the body bends too, not the tail alone: a fish swims with its body.
        return reach * share ** _BEND_RISE * math.sin(phase - _BODY_LAG * share)

    columns = [*range(0, width, _STEP), width]
    mesh = []
    for left, right in zip(columns, columns[1:], strict=False):
        a, b = -margin - drop(left), -margin - drop(right)
        tall = height + 2 * margin
        mesh.append(((left, 0, right, tall), (left, a, left, a + tall, right, b + tall, right, b)))
    return picture.transform(
        (width, height + 2 * margin), Image.Transform.MESH, mesh, Image.Resampling.BICUBIC
    )
