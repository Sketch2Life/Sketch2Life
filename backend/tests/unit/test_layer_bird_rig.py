"""The fixed-joint rig of a ground bird: built only on its own drawing, the motion it drives,
and the old motion kept when the rig does not belong."""

from __future__ import annotations

import json
import math
from types import SimpleNamespace
from typing import Any

import numpy as np
from PIL import Image, ImageDraw

from sketch2life.infrastructure.story_video.layers.core.picture_library import LIBRARY
from sketch2life.infrastructure.story_video.layers.families import rig_motion
from sketch2life.infrastructure.story_video.layers.families.bird import rig_bird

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


def test_bird_rig_is_built_on_its_own_drawing() -> None:
    for subject in ('chicken',):
        kept, picture = _stick(_kept(subject))
        assert rig_bird.build(kept, picture) is not None, subject


def test_bird_walk_moves_the_joints_and_keeps_the_feet_down() -> None:
    kept, picture = _stick(_kept('chicken'))
    rig = rig_bird.build(kept, picture)
    assert rig is not None
    frames = _frames(rig, speed=120.0)
    assert len({f.size for f in frames}) == 1
    assert _changed(frames[10], frames[20]) > 0.2  # the limbs move along the way
    floors = [_lowest(f) for f in frames[8:]]
    assert max(floors) - min(floors) <= 0.03 * picture.height  # planted, not hopping


def test_bird_walk_never_stops_while_it_moves() -> None:
    kept, picture = _stick(_kept('chicken'))
    rig = rig_bird.build(kept, picture)
    assert rig is not None
    frames = _frames(rig, speed=120.0, count=40)
    steps = [_changed(frames[i], frames[i + 1]) for i in range(15, 39)]
    assert min(steps) > 0.0


def test_bird_rig_of_another_class_or_drawing_gives_the_old_motion() -> None:
    kept, picture = _stick(_kept('chicken'))
    assert rig_bird.build({**kept, "class": "fish"}, picture) is None
    assert rig_bird.build(kept, Image.new("RGBA", picture.size)) is None
    wide = picture.resize((picture.width * 2, picture.height))  # another shape: another drawing
    assert rig_bird.build(kept, wide) is None
    assert rig_motion.driver_for({**kept, "class": "kite"}, picture) is None


def test_bird_scene_subject_of_an_unknown_drawing_keeps_the_old_motion() -> None:
    kept, picture = _stick(_kept('chicken'))
    renderer = _renderer(_flat(_kept('chicken')), picture)
    renderer.rig = None  # no named rig and no kept thumbnail like it
    assert rig_motion.posed(renderer, None, 0.0, 0.0, 1.0) is None


def test_bird_rig_with_feet_off_the_ground_gives_the_old_motion() -> None:
    kept, picture = _stick(_kept("chicken"))
    joints = kept["joints"]
    lifted = {name: [joints[name][0], joints[name][1] - 300]
              for name in ("leg_near_hip", "leg_near_knee", "leg_near_foot",
                           "leg_far_hip", "leg_far_knee", "leg_far_foot") if name in joints}
    assert rig_bird.build({**kept, "joints": {**joints, **lifted}}, picture) is None
