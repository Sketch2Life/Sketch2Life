"""A boat from its fixed joints (RIG_SPEC class ``vessel``): the mast and its sail lean with the
wind and back, the flag flutters. The hull's own rock and bob on the water stay the renderer's.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from typing import Any, Final

import numpy as np
from PIL import Image, ImageFilter

from sketch2life.infrastructure.story_video.layers.core.rig_drive import Pace, Placed, has, laid
from sketch2life.infrastructure.story_video.layers.core.rig_skin import Bone, Skin

KIND: Final = "vessel"
REQUIRED: Final = ("bow", "stern", "keel")
_SAIL: Final = math.radians(4)
_FLAG: Final = math.radians(9)
_SEAM: Final = 9  # px: a thin gap in the sail narrower than this is a seam, and is closed


def usable(kept: Mapping[str, Any] | None) -> bool:
    return has(kept, REQUIRED, KIND)


class VesselRig:
    def __init__(self, at: Placed, skin: Skin) -> None:
        self.at = at
        self.skin = skin
        self.sign = -1.0 if at.mirrored else 1.0
        self.pace = Pace(full_speed=0.3 * at.size[0])

    def frame(self, seconds: float, distance: float, calm: float = 1.0) -> Image.Image:
        going = self.pace.step(seconds, distance)
        wind = (0.5 + 0.5 * going) * max(calm, 0.3)
        turns = {
            "sail": self.sign * _SAIL * wind * math.sin(2 * math.pi * seconds / 2.4),
            "flag": self.sign * _FLAG * (0.5 + 0.5 * going) * math.sin(2 * math.pi * seconds * 1.6),
        }
        return _closed(self.skin.posed(self.skin.worlds(turns)))


def _closed(frame: Image.Image) -> Image.Image:
    """Close the hairline gaps that the lean of the sail opens in it (the drawing's own pale
    creases too): a gap too thin to be a part of the drawing is filled with the colour beside it."""

    if frame.mode != "RGBA":
        return frame
    alpha = frame.getchannel("A")
    shut = alpha.filter(ImageFilter.MaxFilter(_SEAM)).filter(ImageFilter.MinFilter(_SEAM))
    gap = (np.asarray(shut) > 200) & (np.asarray(alpha) < 128)
    if not gap.any():
        return frame
    pixels = np.asarray(frame).astype(np.float32)
    have = np.asarray(alpha) >= 128
    todo = gap.copy()
    for _ in range(_SEAM):
        near = np.zeros_like(pixels[..., :3])
        count = np.zeros(have.shape, np.float32)
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                shifted = np.roll(np.roll(have, dy, 0), dx, 1)
                near += np.roll(np.roll(pixels[..., :3], dy, 0), dx, 1) * shifted[..., None]
                count += shifted
        now = todo & (count > 0)
        if not now.any():
            break
        pixels[..., :3][now] = near[now] / count[now][:, None]
        have |= now
        todo &= ~now
    pixels[..., 3][gap & have] = 255
    return Image.fromarray(pixels.astype(np.uint8), "RGBA")


def build(kept: Mapping[str, Any] | None, picture: Image.Image) -> VesselRig | None:
    if not usable(kept):
        return None
    assert kept is not None
    at = laid(kept, picture)
    if at is None or at.get("mast_base") is None or at.get("mast_top") is None:
        return None  # a boat without a mast has nothing of its own to move
    height = picture.size[1]
    bones = [
        Bone("hull", None, at["stern"], at["bow"], 50, weight=0.55),
        Bone("sail", "hull", at["mast_base"], at["mast_top"], 55, weight=0.8),
    ]
    if at.get("flag"):
        bones.append(Bone("flag", "sail", at["mast_top"], at["flag"], 56,
                          reach=0.12 * height))
    skin = Skin(picture, bones, feather=0.03 * height, margin=0.06 * height)
    if skin.claimed.get("sail", 0) == 0:
        return None
    return VesselRig(at, skin)
