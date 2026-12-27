"""The fixed-joint rig of a boat: built only on its own drawing, the motion it drives,
and the old motion kept when the rig does not belong."""

from __future__ import annotations

import json
import math
from types import SimpleNamespace
from typing import Any

import numpy as np
from PIL import Image, ImageDraw

from sketch2life.infrastructure.story_video.layers.core.picture_library import LIBRARY
from sketch2life.infrastructure.story_video.layers.families.vehicle import rig_vessel

_K = 0.4  # the drawing is the rig's 0-1000 square at this size
_PAD = 12


def _kept(subject: str) -> dict[str, Any]:
    whole: dict[str, Any] = json.loads((LIBRARY / subject / "rig.json").read_text(encoding="utf8"))
    whole["joints"] = {n: v for n, v in whole["joints"].items() if v is not None}
    return whole


def _wheels(kept: dict[str, Any]) -> list[dict[str, Any]]:
    gear = [leg["wheel"] for leg in kept.get("landing_gear") or [] if leg.get("wheel")]
    return list(kept.get("wheels") or []) + gear


def _stick(kept: dict[str, Any]) -> tuple[dict[str, Any], Image.Image]:
    """A stick drawing of the rig itself, with the still box that lays the rig on it."""

    size = round(1000 * _K) + 2 * _PAD
    picture = Image.new("RGBA", (size, size))
    draw = ImageDraw.Draw(picture)
    points = [
        (_PAD + v[0] * _K, _PAD + v[1] * _K) for v in kept["joints"].values()
        if isinstance(v, list) and len(v) == 2
    ]
    for x, y in points:
        near = sorted(points, key=lambda p: math.dist(p, (x, y)))[1:3]
        for other in near:
            draw.line([(x, y), other], fill=(60, 60, 200, 255), width=16)
        draw.ellipse((x - 10, y - 10, x + 10, y + 10), fill=(60, 60, 200, 255))
    for wheel in _wheels(kept):
        cx, cy = _PAD + wheel["centre"][0] * _K, _PAD + wheel["centre"][1] * _K
        r = wheel["radius"] * _K
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), outline=(30, 30, 30, 255), width=8)
        for turn in range(4):
            a = turn * math.pi / 4
            ends = [(cx - r * math.cos(a), cy - r * math.sin(a)),
                    (cx + r * math.cos(a), cy + r * math.sin(a))]
            draw.line(ends, fill=(30, 30, 30, 255), width=4)
    box = picture.getchannel("A").getbbox()
    assert box is not None
    still = {"size": [1000, 1000], "box": [(v - _PAD) / _K for v in box]}
    return {**kept, "still": still}, picture


def _frames(rig: Any, speed: float, count: int = 30) -> list[Image.Image]:
    return [rig.frame(i * 0.04, i * 0.04 * speed) for i in range(count)]


def _changed(a: Image.Image, b: Image.Image) -> float:
    return float(np.abs(np.asarray(a, dtype=np.int16) - np.asarray(b, dtype=np.int16)).mean())


def _lowest(picture: Image.Image) -> int:
    rows = np.nonzero((np.asarray(picture)[..., 3] > 40).any(axis=1))[0]
    return int(rows.max())


def _renderer(rig: dict[str, Any], picture: Image.Image, old: Any = None) -> Any:
    return SimpleNamespace(rig=rig, _rig=old, _subject=picture, _start_seconds=0.0)


def _flat(kept: dict[str, Any]) -> dict[str, Any]:
    return {"class": kept["class"], **kept["joints"]}


def test_vessel_rig_is_built_on_its_own_drawing() -> None:
    kept, picture = _stick(_kept("boat"))
    assert rig_vessel.build(kept, picture) is not None


def test_vessel_sail_sways_all_the_time() -> None:
    kept, picture = _stick(_kept("boat"))
    rig = rig_vessel.build(kept, picture)
    assert rig is not None
    frames = [rig.frame(i * 0.1, i * 4.0) for i in range(30)]
    assert len({f.size for f in frames}) == 1
    assert max(_changed(frames[0], f) for f in frames[1:]) > 0.05
    steps = [_changed(frames[i], frames[i + 1]) for i in range(29)]
    assert sum(1 for s in steps if s == 0.0) <= 2  # it does not stop


def test_vessel_without_a_mast_or_of_another_class_gives_the_old_motion() -> None:
    kept, picture = _stick(_kept("boat"))
    joints = {n: v for n, v in kept["joints"].items() if n not in ("mast_base", "mast_top")}
    assert rig_vessel.build({**kept, "joints": joints}, picture) is None
    assert rig_vessel.build({**kept, "class": "aircraft"}, picture) is None
