"""The fixed-joint rig of a four-legged animal: built only on its own drawing, the motion it
drives, and the old motion kept when the rig does not belong."""

from __future__ import annotations

import json
import math
from types import SimpleNamespace
from typing import Any

import numpy as np
from PIL import Image, ImageDraw

from sketch2life.infrastructure.story_video.layers.core.picture_library import LIBRARY
from sketch2life.infrastructure.story_video.layers.families import rig_motion
from sketch2life.infrastructure.story_video.layers.families.quadruped import rig_quadruped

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


def test_quadruped_rig_is_built_on_its_own_drawing() -> None:
    for subject in ('cat', 'dog', 'elephant'):
        kept, picture = _stick(_kept(subject))
        assert rig_quadruped.build(kept, picture) is not None, subject


def test_quadruped_walk_moves_the_joints_and_keeps_the_feet_down() -> None:
    kept, picture = _stick(_kept('cat'))
    rig = rig_quadruped.build(kept, picture)
    assert rig is not None
    frames = _frames(rig, speed=120.0)
    assert len({f.size for f in frames}) == 1
    assert _changed(frames[10], frames[20]) > 0.2  # the limbs move along the way
    floors = [_lowest(f) for f in frames[8:]]
    assert max(floors) - min(floors) <= 0.03 * picture.height  # planted, not hopping


def test_quadruped_walk_never_stops_while_it_moves() -> None:
    kept, picture = _stick(_kept('cat'))
    rig = rig_quadruped.build(kept, picture)
    assert rig is not None
    frames = _frames(rig, speed=120.0, count=40)
    steps = [_changed(frames[i], frames[i + 1]) for i in range(15, 39)]
    assert min(steps) > 0.0


def test_quadruped_rig_of_another_class_or_drawing_gives_the_old_motion() -> None:
    kept, picture = _stick(_kept('cat'))
    assert rig_quadruped.build({**kept, "class": "fish"}, picture) is None
    assert rig_quadruped.build(kept, Image.new("RGBA", picture.size)) is None
    wide = picture.resize((picture.width * 2, picture.height))  # another shape: another drawing
    assert rig_quadruped.build(kept, wide) is None
    assert rig_motion.driver_for({**kept, "class": "kite"}, picture) is None


def test_quadruped_scene_subject_of_an_unknown_drawing_keeps_the_old_motion() -> None:
    kept, picture = _stick(_kept('cat'))
    renderer = _renderer(_flat(_kept('cat')), picture)
    renderer.rig = None  # no named rig and no kept thumbnail like it
    assert rig_motion.posed(renderer, None, 0.0, 0.0, 1.0) is None


def _silhouetted(subject: str) -> tuple[dict[str, Any], Image.Image]:
    from sketch2life.infrastructure.story_video.layers.core.rig_drive import silhouette

    kept, picture = _stick(_kept(subject))
    page = Image.new("RGBA", picture.size, (255, 255, 255, 255))
    page.alpha_composite(picture)
    still = {"size": list(picture.size), "mask": silhouette(page)}
    joints = {
        n: [(_PAD + v[0] * _K) / picture.width * 1000, (_PAD + v[1] * _K) / picture.height * 1000]
        for n, v in kept["joints"].items() if isinstance(v, list) and len(v) == 2
    }
    return {**kept, "joints": joints, "still": still}, picture


def test_quadruped_rig_follows_its_drawing_cropped_turned_round_and_resized() -> None:
    kept, picture = _silhouetted("dog")
    box = picture.getchannel("A").getbbox()
    assert box is not None
    cut = picture.crop((box[0], box[1] + 25, box[2], box[3]))  # the top is cut off
    shown = cut.resize((cut.width * 3 // 4, cut.height * 3 // 4)).transpose(
        Image.Transpose.FLIP_LEFT_RIGHT)
    rig = rig_quadruped.build(kept, shown)
    assert rig is not None
    assert rig.frame(0.0, 0.0).size[0] > shown.width


def test_quadruped_rig_is_not_laid_on_another_drawing() -> None:
    kept, _picture = _silhouetted("dog")
    _other_kept, other = _stick(_kept("chicken"))
    assert rig_quadruped.build(kept, other) is None


def test_quadruped_rig_with_a_paw_above_its_knee_gives_the_old_motion() -> None:
    kept, picture = _stick(_kept("cat"))
    joints = kept["joints"]
    swapped = {"front_knee_near": joints["front_foot_near"],
               "front_foot_near": joints["front_knee_near"]}
    assert rig_quadruped.build({**kept, "joints": {**joints, **swapped}}, picture) is None
