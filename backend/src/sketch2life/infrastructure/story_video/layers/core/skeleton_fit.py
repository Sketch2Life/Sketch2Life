"""Do these joints belong to this picture? A rig made for another drawing must never be used."""

from __future__ import annotations

import hashlib
import io
from typing import Any, Final

import numpy as np
from PIL import Image, ImageDraw

_SCALE: Final = 1000.0
_NEAR: Final = 0.03  # how far from a joint some ink may be, as a share of the picture
_OUTLINE_INK: Final = 0.6  # share of a part's outline that must lie on the drawing


def image_sha(png: bytes) -> str:
    """The identity of a picture by its pixels, not by how its file happened to be encoded."""

    with Image.open(io.BytesIO(png)) as opened:
        pixels = opened.convert("RGBA")
    return hashlib.sha256(f"{pixels.size}".encode() + pixels.tobytes()).hexdigest()


def _on_ink(solid: np.ndarray, point: Any) -> bool:
    height, width = solid.shape
    x, y = float(point[0]) * width / _SCALE, float(point[1]) * height / _SCALE
    reach = max(2, round(_NEAR * max(width, height)))
    window = solid[
        max(0, int(y) - reach):min(height, int(y) + reach + 1),
        max(0, int(x) - reach):min(width, int(x) + reach + 1),
    ]
    return bool(window.any())


def _outline_on_ink(solid: np.ndarray, outline: Any) -> bool:
    height, width = solid.shape
    polygon = [(float(x) * width / _SCALE, float(y) * height / _SCALE) for x, y in outline]
    if len(polygon) < 3:
        return False
    drawn = Image.new("L", (width, height))
    ImageDraw.Draw(drawn).polygon(polygon, fill=255)
    inside = np.asarray(drawn) > 127
    area = int(inside.sum())
    return area > 0 and (inside & solid).sum() >= _OUTLINE_INK * area


def joints_fit(joints: dict[str, Any], still: Image.Image) -> bool:
    """Every foot and hip on or near the drawing, every eye inside it, and the outline of a tail,
    ear or trunk lying on it by at least 60 %."""

    solid = np.asarray(still.convert("RGBA"))[..., 3] > 40
    if not solid.any():
        return False
    try:
        legs = joints.get("legs") or ()
        if not legs:
            return False
        for leg in legs:
            if not (_on_ink(solid, leg["hip"]) and _on_ink(solid, leg["foot"])):
                return False
        for eye in joints.get("eyes") or ():
            if not _on_ink(solid, eye["centre"]):
                return False
        tail = joints.get("tail")
        if tail and not _outline_on_ink(solid, tail["outline"]):
            return False
        for ear in joints.get("ears") or ():
            if not _outline_on_ink(solid, ear["outline"]):
                return False
        trunk = joints.get("trunk")
        if trunk and not _outline_on_ink(solid, trunk["outline"]):
            return False
    except (KeyError, IndexError, TypeError, ValueError):
        return False
    return True


def load_rig(
    subject: str | None, still: Image.Image, library: Any = None,
) -> dict[str, Any] | None:
    """The fixed-joint rig kept for a subject (``picture_library/<subject>/rig.json``) when it
    belongs to this picture: the hash of the still matches, or every joint lies on its drawing.
    A rig that does not fit is never used (``None``: the old behaviour)."""

    import json
    import logging

    from sketch2life.infrastructure.story_video.layers.core.picture_library import LIBRARY

    log = logging.getLogger(__name__)
    if not subject:
        return None
    path = (library or LIBRARY) / subject / "rig.json"
    if not path.is_file():
        return None
    try:
        kept = json.loads(path.read_text(encoding="utf8"))
        joints = {name: value for name, value in kept["joints"].items() if value is not None}
    except (ValueError, KeyError, AttributeError, OSError):
        return None
    solid = np.asarray(still.convert("RGBA"))[..., 3] > 40
    points = [
        value for value in joints.values()
        if isinstance(value, list) and len(value) == 2
        and all(isinstance(n, int | float) for n in value)
    ]
    fits = bool(solid.any()) and bool(points) and all(_on_ink(solid, at) for at in points)
    log.info("rig_source subject=%s class=%s fit=%s joints=%s", subject, kept.get("class"),
             fits, ",".join(sorted(joints)))
    if not fits:
        return None
    return {"class": kept.get("class"), **joints}
