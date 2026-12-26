"""A stored rig laid on a NEW redrawn picture of the same subject, and written back as the rig
kept for that picture (``picture_library/<subject>/rig.json``). One function for every class, so
a later sheet swap is one command (tools/build_rigs.py), not a hand edit.

The joints of the rig kept so far are stretched from its still's ink box onto the new picture's
and moved onto the ink; a class with parts of its own to find (an elephant's ear) fits them on
the new drawing. The new rig then carries the new picture's silhouette as its still, so the
posing code lays it by that silhouette exactly.
"""

from __future__ import annotations

import hashlib
import io
from collections.abc import Mapping
from typing import Any, Final

from PIL import Image

from sketch2life.infrastructure.story_video.layers.core.rig_drive import (
    Placed,
    boxed_points,
    ink_of,
    is_point,
    signature,
    silhouette,
)
from sketch2life.infrastructure.story_video.layers.families.quadruped import rig_quadruped

_SCALE: Final = 1000.0


def fitted(template: Mapping[str, Any], picture: Image.Image) -> dict[str, Any] | None:
    """The rig of ``template`` (the stored ``rig.json``) laid on ``picture`` (a clean figure,
    facing left, on a transparent or white ground), or ``None`` when it does not fit."""

    still, joints = template.get("still"), template.get("joints")
    if not isinstance(still, Mapping) or not isinstance(joints, Mapping):
        return None
    picture = picture.convert("RGBA")
    flat = {name: value for name, value in joints.items() if is_point(value)}
    placed = boxed_points(flat, picture, still, ink_of(picture))
    if placed is None:
        return None
    if template.get("class") == rig_quadruped.KIND:
        placed, _ear = rig_quadruped._ear_fitted(rig_quadruped.trunk_fitted(placed, picture), picture)
    width, height = picture.size
    normal = _normal(placed, width, height)
    buffer = io.BytesIO()
    picture.save(buffer, "PNG")
    thumb = signature(picture)
    kept = {key: value for key, value in template.items() if key not in ("joints", "still")}
    kept["image_sha"] = hashlib.sha256(
        f"{picture.size}".encode() + picture.tobytes()).hexdigest()
    kept["joints"] = normal
    kept["still"] = {
        "size": [width, height], "box": [0, 0, 1000, 1000],
        "thumb": [] if thumb is None else [round(float(v), 2) for v in thumb.ravel()],
        "mask": silhouette(picture),
    }
    return kept


def _normal(placed: Placed, width: int, height: int) -> dict[str, list[int]]:
    return {
        name: [round(x / width * _SCALE), round(y / height * _SCALE)]
        for name, (x, y) in placed.points.items()
    }
