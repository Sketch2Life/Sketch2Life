"""The fixed-joint rig of an aeroplane: built only on its own drawing, the motion it drives,
and the old motion kept when the rig does not belong."""

from __future__ import annotations

import json
import math
from types import SimpleNamespace
from typing import Any

import numpy as np
import pytest
from PIL import Image, ImageDraw

from sketch2life.infrastructure.story_video.layers.core.picture_library import LIBRARY
from sketch2life.infrastructure.story_video.layers.families.vehicle import rig_aircraft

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


def test_aircraft_rig_is_built_on_its_own_drawing() -> None:
    kept, picture = _stick(_kept("airplane"))
    assert rig_aircraft.build(kept, picture) is not None


def test_aircraft_wings_flex_and_gear_wheels_roll() -> None:
    kept, picture = _stick(_kept("airplane"))
    rig = rig_aircraft.build(kept, picture)
    assert rig is not None
    still = rig.frame(0.0, 0.0)
    assert _changed(still, rig.frame(0.4, 0.0)) > 0.0  # the wing flexes in the air
    assert _changed(rig.frame(0.0, 0.0), rig.frame(0.0, 25.0)) > 0.0  # wheels on the runway


def test_aircraft_without_landing_gear_is_still_driven() -> None:
    kept, picture = _stick({**_kept("airplane"), "landing_gear": []})
    assert rig_aircraft.build(kept, picture) is not None
    kept, picture = _stick({k: v for k, v in _kept("airplane").items() if k != "landing_gear"})
    assert rig_aircraft.build(kept, picture) is not None


def test_aircraft_rig_of_another_class_or_missing_wing_gives_the_old_motion() -> None:
    kept, picture = _stick(_kept("airplane"))
    joints = {n: v for n, v in kept["joints"].items() if n != "wing_tip"}
    assert rig_aircraft.build({**kept, "joints": joints}, picture) is None
    assert rig_aircraft.build({**kept, "class": "vessel"}, picture) is None


def _gear_rig() -> Any:
    """The plane with no wheels drawn: its gear is drawn in the drawing's crayon."""

    kept, _drawn = _stick(_kept("airplane"))
    _bare, picture = _stick({**_kept("airplane"), "landing_gear": []})
    rig = rig_aircraft.build({**kept, "subject": "airplane"}, picture)
    assert rig is not None and rig.gear is not None and len(rig.legs) == 2
    return rig


def _ink_rows(picture: Image.Image) -> np.ndarray:
    return np.nonzero((np.asarray(picture)[..., 3] > 40).any(axis=1))[0]


def test_aircraft_gear_is_down_on_the_ground_and_drawn_up_in_the_air() -> None:
    rig = _gear_rig()
    untold = rig.frame(0.0, 0.0)
    flying = rig.frame(0.0, 0.0, ground=0.0)
    landed = rig.frame(0.0, 0.0, ground=1.0)
    assert _changed(untold, flying) == 0.0  # in the air (or not told) no gear shows
    assert _ink_rows(landed).max() > _ink_rows(flying).max()  # the wheels stand lowest
    halfway = rig.frame(0.0, 0.0, ground=0.5)
    assert _ink_rows(flying).max() <= _ink_rows(halfway).max() < _ink_rows(landed).max()


def test_aircraft_gear_wheels_roll_by_the_way_gone_and_hold_still_when_parked() -> None:
    rig = _gear_rig()
    parked = rig.frame(0.0, 0.0, ground=1.0)
    assert _changed(parked, rig.frame(0.0, 0.0, ground=1.0)) == 0.0  # no flicker
    assert _changed(parked, rig.frame(0.0, 15.0, ground=1.0)) > 0.0


def test_aircraft_gear_is_drawn_in_the_drawing_crayon() -> None:
    from sketch2life.infrastructure.story_video.layers.families.vehicle import landing_gear

    rig = _gear_rig()
    landed = np.asarray(rig.frame(0.0, 0.0, ground=1.0)).astype(int)
    flying = np.asarray(rig.frame(0.0, 0.0, ground=0.0)).astype(int)
    added = (landed[..., 3] > 120) & (flying[..., 3] == 0)
    assert added.sum() > 50
    strokes = landed[added][:, :3]
    outline = np.asarray(rig.gear.outline)
    near = np.abs(strokes - outline).sum(axis=1) < 90
    assert near.mean() > 0.4  # most of the gear is the drawing's own outline colour
    assert landing_gear.style_of(Image.new("RGBA", (40, 40))) is None


_PLANE_W, _PLANE_H = 600, 338  # the airplane still's shape (1344 x 756)


def _drawn_plane(outline: tuple[int, int, int], fill: tuple[int, int, int], wide: int,
                 hatch: bool, seed: int) -> tuple[dict[str, Any], Image.Image]:
    """A plane drawn over the airplane rig's joints, as a child would: an outline in one crayon or
    marker, coloured in lightly, with no landing gear of its own."""

    import random

    chance = random.Random(seed)

    def at(x: float, y: float) -> tuple[float, float]:
        return x / 1000 * _PLANE_W, y / 1000 * _PLANE_H

    shapes = [
        [at(3, 415), at(80, 300), at(700, 330), at(996, 440), at(996, 520), at(700, 570),
         at(80, 560)],
        [at(400, 540), at(660, 540), at(620, 902), at(530, 902)],
        [at(760, 360), at(857, 15), at(940, 30), at(940, 380)],
    ]
    picture = Image.new("RGBA", (_PLANE_W, _PLANE_H))
    draw = ImageDraw.Draw(picture)
    for shape in shapes:
        draw.polygon(shape, fill=(*fill, 255))
    if hatch:
        for _ in range(120):
            x, y = chance.uniform(0, _PLANE_W), chance.uniform(0, _PLANE_H)
            if picture.getpixel((int(x), int(y)))[3]:
                draw.line([(x, y), (x + 14, y - 8)], fill=(*outline, 255), width=1)
    for shape in shapes:
        for _ in range(2):
            ring = [(x + chance.uniform(-1, 1), y + chance.uniform(-1, 1)) for x, y in shape]
            draw.line([*ring, ring[0]], fill=(*outline, 255), width=wide, joint="curve")
    box = picture.getchannel("A").getbbox()
    assert box is not None
    kept = _kept("airplane")
    still = {"size": [_PLANE_W, _PLANE_H],
             "box": [box[0] / _PLANE_W * 1000, box[1] / _PLANE_H * 1000,
                     box[2] / _PLANE_W * 1000, box[3] / _PLANE_H * 1000]}
    return {**kept, "still": still, "subject": "airplane"}, picture


PLANES: dict[str, tuple[tuple[int, int, int], tuple[int, int, int], int, bool]] = {
    "blue crayon": ((20, 110, 210), (215, 228, 245), 4, True),
    "red marker": ((200, 25, 30), (250, 225, 220), 9, False),
    "green pencil": ((40, 140, 60), (232, 242, 228), 2, False),
}


def test_aircraft_gear_follows_each_drawing_colour_and_stroke() -> None:
    widths = {}
    for index, (name, (outline, fill, wide, hatch)) in enumerate(PLANES.items()):
        kept, picture = _drawn_plane(outline, fill, wide, hatch, index)
        rig = rig_aircraft.build(kept, picture)
        assert rig is not None and rig.gear is not None, name
        landed = np.asarray(rig.frame(0.0, 0.0, ground=1.0)).astype(int)
        flying = np.asarray(rig.frame(0.0, 0.0, ground=0.0)).astype(int)
        added = (landed[..., 3] > 150) & (flying[..., 3] == 0)
        gear_colour = np.median(landed[added][:, :3], axis=0)
        assert np.abs(gear_colour - np.asarray(outline)).sum() < 110, (name, gear_colour)
        assert 0.6 * wide <= rig.gear.width <= 1.8 * wide, (name, rig.gear.width)
        assert rig.gear.hatch == hatch, name  # coloured in with strokes only if the drawing is
        widths[name] = rig.gear.width
    assert widths["red marker"] > 2 * widths["green pencil"]


def test_aircraft_gear_of_an_unreadable_drawing_is_a_plain_pencil() -> None:
    from sketch2life.infrastructure.story_video.layers.families.vehicle import landing_gear

    flat = Image.new("RGBA", (_PLANE_W, _PLANE_H))
    ImageDraw.Draw(flat).ellipse((10, 80, 590, 250), fill=(120, 170, 220, 255))  # one wash
    style = landing_gear.style_of(flat, "airplane")
    assert style is not None and not style.hatch
    assert style.outline == landing_gear.plain(flat).outline


def test_aircraft_with_its_own_drawn_gear_gets_none_drawn() -> None:
    kept, picture = _stick(_kept("airplane"))  # the stick drawing draws the rig's wheels
    rig = rig_aircraft.build({**kept, "subject": "airplane"}, picture)
    assert rig is not None and rig.gear is None


def _renderer(picture: Image.Image, subject: str, old_rig: Any = None) -> Any:
    """What the fixed rigs read of a scene renderer: its kept joints, its subject, its old rig."""

    from types import SimpleNamespace

    kept = _kept(subject)
    joints = {n: v for n, v in kept["joints"].items() if v is not None}
    return SimpleNamespace(rig={"class": kept["class"], **joints}, _subject=picture,
                           _rig=old_rig, _start_seconds=0.0)


def test_the_renderer_hook_draws_the_plane_gear_by_the_ground_and_skips_the_old_gear(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from sketch2life.infrastructure.story_video.layers.families import rig_motion

    kept, _drawn = _stick(_kept("airplane"))
    _bare, picture = _stick({**_kept("airplane"), "landing_gear": []})
    # The stored rig laid on this stick drawing, as the library's is laid on its own still.
    monkeypatch.setattr(rig_motion, "kept_rig", lambda rig: {**kept, "subject": "airplane"})
    renderer = _renderer(picture, "airplane")
    assert rig_motion.drives(renderer) and rig_motion.draws_gear(renderer)
    flying = rig_motion.posed(renderer, None, 0.0, 0.0, 1.0, ground=0.0)
    landed = rig_motion.posed(renderer, None, 0.0, 0.0, 1.0, ground=1.0)
    assert flying is not None and landed is not None
    assert _ink_rows(landed)[-1] > _ink_rows(flying)[-1]  # the wheels hang below the belly


def test_the_renderer_hook_leaves_a_car_on_its_old_rolling_rig() -> None:
    from sketch2life.infrastructure.story_video.layers.families import rig_motion

    picture = Image.new("RGBA", (200, 120), (200, 40, 40, 255))
    renderer = _renderer(picture, "car", old_rig=object())
    assert not rig_motion.drives(renderer)
    assert rig_motion.posed(renderer, None, 0.0, 10.0, 1.0) is None


def test_the_renderer_hook_leaves_the_fish_to_its_own_reader() -> None:
    from types import SimpleNamespace

    from sketch2life.infrastructure.story_video.layers.families import rig_motion

    renderer = SimpleNamespace(rig={"class": "fish", "head": [10, 10]},
                               _subject=Image.new("RGBA", (50, 50)), _rig=None)
    assert rig_motion.posed(renderer, None, 0.0, 0.0, 1.0) is None
