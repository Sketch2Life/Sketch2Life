"""One real-world size for everything in a scene, and one ground scale for every plate.

The library's ``world_scale.json`` holds a table of real heights in metres (an elephant is 3, a
duck 0.3, a person 1.7, a house 6, ...) and, for every plate of a subject, how many pixels one
metre is at the plate's ground line in a 720 px tall frame. A subject, a companion or a prop is
drawn ``height in metres x pixels per metre`` tall, feet on the ground line, so a duck beside an
elephant is a tenth of it on every plate and one subject keeps its size from scene to scene.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any, Final

from sketch2life.infrastructure.story_video.layers.core.picture_library import LIBRARY

TABLE: Final = LIBRARY / "world_scale.json"
FRAME_HEIGHT: Final = 720  # the frame the scale is stated for; other frames scale with it
_TOP: Final = 0.9  # nothing stands taller than this share of the frame: it is cropped, not drawn


@lru_cache(maxsize=1)
def _table(path: Path = TABLE) -> dict[str, Any]:
    with path.open(encoding="utf-8") as stream:
        loaded: dict[str, Any] = json.load(stream)
    return loaded


def height_m(name: str) -> float | None:
    """The real height of ``name`` in metres, or ``None`` when the table does not know it."""

    found = _table()["heights_m"].get(name)
    return None if found is None else float(found)


def px_per_metre(subject: str | None, place: str) -> float | None:
    """Pixels per metre at the ground line of ``place`` for ``subject``'s plate (720 px frame).

    A plate with no entry of its own (a ``shared`` one) takes the scale at which the subject is
    shown on its own plates: its share of the frame over its real height."""

    table = _table()
    if subject is not None:
        own = table["px_per_metre"].get(f"{subject}/{place}")
        if own is not None:
            return float(own)
        tall = height_m(subject)
        if tall:
            share = table["subject_share"].get(subject, table["subject_share"]["default"])
            return float(share) * FRAME_HEIGHT / tall
    return None


def height_px(
    name: str, subject: str | None, place: str, *, frame_height: int = FRAME_HEIGHT,
) -> float | None:
    """How tall ``name`` stands, in pixels of a ``frame_height`` frame, on ``subject``'s plate of
    ``place``; ``None`` when the table knows neither the thing nor the plate."""

    tall, scale = height_m(name), px_per_metre(subject, place)
    if tall is None or scale is None:
        return None
    return min(tall * scale, _TOP * FRAME_HEIGHT) * frame_height / FRAME_HEIGHT


def ratio(name: str, other: str) -> float | None:
    """How tall ``name`` is beside ``other`` in the real world (a duck beside an elephant: 0.1)."""

    one, two = height_m(name), height_m(other)
    return None if one is None or not two else one / two


__all__ = ["FRAME_HEIGHT", "TABLE", "height_m", "height_px", "px_per_metre", "ratio"]
