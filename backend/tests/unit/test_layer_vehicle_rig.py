"""The fixed-joint rig of a wheeled vehicle: built only on its own drawing, the motion it
drives, and the old motion kept when the rig does not belong."""

from __future__ import annotations

import json
import math
from types import SimpleNamespace
from typing import Any

import numpy as np
import pytest
from PIL import Image, ImageDraw

from sketch2life.infrastructure.story_video.layers.core.picture_library import LIBRARY
from sketch2life.infrastructure.story_video.layers.families import rig_motion
from sketch2life.infrastructure.story_video.layers.families.vehicle import (
    rider,
    rig_vehicle,
    wagons,
)
from sketch2life.infrastructure.story_video.layers.families.vehicle.story import lamp_at
from sketch2life.infrastructure.story_video.layers.scene.renderer import LayerRenderer


@pytest.fixture(autouse=True)
def _stick_riders(monkeypatch: pytest.MonkeyPatch) -> None:
    """These tests are of the stick rider; the parts rider has its own tests."""

    monkeypatch.setenv("SKETCH2LIFE_RIDER_PARTS", "none")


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


def test_vehicle_rig_is_built_on_its_own_drawing() -> None:
    for subject in ("bicycle", "train"):
        kept, picture = _stick(_kept(subject))
        assert rig_vehicle.build(kept, picture) is not None, subject


def test_vehicle_wheels_roll_by_the_way_gone_and_stay_on_the_ground() -> None:
    kept, picture = _stick(_kept("bicycle"))
    rig = rig_vehicle.build(kept, picture)
    assert rig is not None
    frames = [rig.frame(i * 0.04, i * 0.04 * 150.0) for i in range(30)]
    assert _changed(frames[10], frames[17]) > 0.05  # the spokes turn
    floors = [_lowest(f) for f in frames]
    assert max(floors) - min(floors) <= 0.02 * picture.height


def test_vehicle_car_keeps_the_motion_its_old_rig_gives() -> None:
    kept, picture = _stick(_kept("car"))
    renderer = _renderer(_flat(_kept("car")), picture, old=object())
    assert rig_motion.posed(renderer, None, 0.5, 40.0, 1.0) is None


def test_vehicle_rig_of_another_class_or_drawing_gives_the_old_motion() -> None:
    kept, picture = _stick(_kept("bicycle"))
    assert rig_vehicle.build({**kept, "class": "vessel"}, picture) is None
    assert rig_vehicle.build(kept, Image.new("RGBA", picture.size)) is None
    renderer = _renderer({"class": "fish", "mouth": [1, 1]}, picture)
    assert rig_motion.posed(renderer, None, 0.0, 0.0, 1.0) is None


def test_vehicle_rig_with_wheels_above_the_road_gives_the_old_motion() -> None:
    kept, picture = _stick(_kept("train"))
    raised = [{**wheel, "centre": [wheel["centre"][0], wheel["centre"][1] - 450]}
              for wheel in kept["wheels"]]
    assert rig_vehicle.build({**kept, "wheels": raised}, picture) is None


def _point(kept: dict[str, Any], name: str) -> tuple[float, float]:
    x, y = kept["joints"][name]
    return _PAD + x * _K, _PAD + y * _K


def test_the_train_and_the_bicycle_are_posed_by_their_joints_beside_an_old_rig(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for subject in ("train", "bicycle"):
        kept, picture = _stick(_kept(subject))
        kept = {**kept, "subject": subject}
        monkeypatch.setattr(rig_motion, "kept_rig", lambda rig, kept=kept: kept)
        renderer = _renderer(_flat(_kept(subject)), picture, old=object())
        assert rig_motion.posed(renderer, None, 0.5, 40.0, 1.0) is not None, subject


def _with_crank(kept: dict[str, Any], picture: Image.Image) -> Image.Image:
    """The stick bicycle with a brown chainring and a pedal arm drawn about its pedal joint."""

    drawn = picture.copy()
    draw = ImageDraw.Draw(drawn)
    x, y = _point(kept, "pedal")
    draw.ellipse((x - 14, y - 14, x + 14, y + 14), outline=(130, 75, 50, 255), width=7)
    draw.line([(x, y), (x - 10, y + 34)], fill=(130, 75, 50, 255), width=7)
    draw.rectangle((x - 22, y + 30, x + 2, y + 40), fill=(130, 75, 50, 255))
    return drawn


def test_a_drawn_crank_turns_three_times_for_every_two_turns_of_the_wheels() -> None:
    kept, picture = _stick(_kept("bicycle"))
    rig = rig_vehicle.build(kept, _with_crank(kept, picture))
    assert rig is not None and rig.crank
    turns = rig.turns(300.0)
    wheel = max(rig.radii.values())
    assert turns["crank"] == pytest.approx(1.5 * 300.0 / wheel * (1 if rig.sign < 0 else -1))
    x, y = (round(v + rig.skin.margin) for v in _point(kept, "pedal"))
    near = (x - 45, y - 45, x + 45, y + 45)
    still, turned = rig.frame(0.0, 0.0), rig.frame(0.0, wheel * math.pi)  # a half wheel turn
    assert _changed(still.crop(near), turned.crop(near)) > 1.0
    # A drawing in one colour has no crank to tell from its frame: nothing turns on its own.
    plain = rig_vehicle.build(kept, picture)
    assert plain is not None and not plain.crank


def test_a_wheel_the_cut_out_left_hollow_is_filled_like_the_fullest_wheel() -> None:
    kept, picture = _stick(_kept("train"))
    wheels = [(_PAD + w["centre"][0] * _K, _PAD + w["centre"][1] * _K, w["radius"] * _K)
              for w in kept["wheels"]]
    filled = picture.copy()
    draw = ImageDraw.Draw(filled)
    for cx, cy, r in wheels[:-1]:  # every wheel but the last is coloured in
        draw.ellipse((cx - r + 4, cy - r + 4, cx + r - 4, cy + r - 4), fill=(225, 225, 225, 255))
        draw.ellipse((cx - 3, cy - 3, cx + 3, cy + 3), fill=(30, 30, 30, 255))
    rig = rig_vehicle.build(kept, filled)
    assert rig is not None
    cx, cy, r = wheels[-1]
    layer = np.asarray(rig.skin.layers[f"wheel{len(wheels) - 1}"].convert("RGBA"))
    inside = layer[round(cy - 0.5 * r):round(cy + 0.5 * r), round(cx - 0.5 * r):round(cx + 0.5 * r)]
    assert (inside[..., 3] > 200).mean() > 0.95
    # An engine's see-through wheels are redrawn as clean discs, all alike.
    hollow = rig_vehicle.build(kept, picture)
    assert hollow is not None
    cx, cy, r = wheels[0]
    layer = np.asarray(hollow.skin.layers["wheel0"].convert("RGBA"))[..., 3]
    ys, xs = np.mgrid[0:layer.shape[0], 0:layer.shape[1]]
    ring = (np.hypot(xs - cx, ys - cy) > 0.45 * r) & (np.hypot(xs - cx, ys - cy) < 0.75 * r)
    assert (layer[ring] > 200).mean() > 0.95


def test_a_bicycles_wheels_are_redrawn_open_with_fine_spokes() -> None:
    kept, picture = _stick(_kept("bicycle"))
    rig = rig_vehicle.build(kept, picture)
    assert rig is not None
    wheels = [(_PAD + w["centre"][0] * _K, _PAD + w["centre"][1] * _K, w["radius"] * _K)
              for w in kept["wheels"]]
    cx, cy, r = wheels[0]
    layer = np.asarray(rig.skin.layers["wheel0"].convert("RGBA"))[..., 3]
    ys, xs = np.mgrid[0:layer.shape[0], 0:layer.shape[1]]
    ring = (np.hypot(xs - cx, ys - cy) > 0.45 * r) & (np.hypot(xs - cx, ys - cy) < 0.75 * r)
    assert (layer[ring] > 200).mean() < 0.4  # open between the hub and the tyre
    assert layer[ring].max() > 0  # but the spokes are there to show it turning


def test_the_wagons_stand_on_the_engine_wheel_line_close_behind_it() -> None:
    kept, picture = _stick(_kept("train"))
    coloured = picture.copy()
    ImageDraw.Draw(coloured).rectangle((40, 140, 380, 300), outline=(200, 40, 40, 255), width=6)
    rig = rig_vehicle.build(kept, coloured)
    assert rig is not None
    consist = wagons.build(rig, coloured, "train")
    assert consist is not None
    canvas = Image.new("RGBA", (1600, 700))
    engine = rig.frame(0.0, 0.0)
    canvas.alpha_composite(engine, (100, 100))
    lowest_engine = 100 + rig.skin.margin + max(
        rig.skin.bones[name].a[1] + radius for name, radius in rig.radii.items())
    behind = Image.new("RGBA", canvas.size)
    consist.draw(behind, (100, 100), faces_left=True, turn=0.0)
    ink = np.asarray(behind)[..., 3] > 40
    assert abs(_lowest(behind) - lowest_engine) <= 0.04 * picture.height  # one wheel line
    columns = np.nonzero(ink.any(axis=0))[0]
    engine_end = 100 + consist.rear
    assert abs(columns.min() - engine_end) <= 1  # hung on the engine itself
    # No empty gap anywhere along the two wagons and their couplings.
    along = ink[:, round(engine_end):round(engine_end + 2 * consist.length)].any(axis=0)
    assert along.all()


def test_the_wagon_wheels_turn_with_the_engine() -> None:
    kept, picture = _stick(_kept("train"))
    rig = rig_vehicle.build(kept, picture)
    assert rig is not None
    consist = wagons.build(rig, picture, "train")
    assert consist is not None
    still, turned = Image.new("RGB", (1600, 700)), Image.new("RGB", (1600, 700))  # a frame
    consist.draw(still, (0, 0), True, 0.0)
    consist.draw(turned, (0, 0), True, 0.7)
    assert _changed(still, turned) > 0.01


def test_the_smoke_comes_out_of_the_drawn_chimney_top() -> None:
    kept, picture = _stick(_kept("train"))
    rig = rig_vehicle.build(kept, picture)
    assert rig is not None
    rig.frame(0.0, 0.0)
    top = rig.chimney()
    assert top is not None
    x, y = _point(kept, "chimney_top")
    assert math.dist(top, (x + rig.skin.margin, y + rig.skin.margin)) <= 0.01 * picture.height + 1


def test_the_train_runs_on_and_brakes_to_a_stop_in_the_last_scene() -> None:
    renderer = SimpleNamespace(_start_seconds=20.0)
    last = SimpleNamespace(is_last=True, duration_ms=8000)
    other = SimpleNamespace(is_last=False, duration_ms=8000)
    clock: Any = LayerRenderer._train_clock
    assert clock(renderer, other, 3000) == pytest.approx(23.0)  # full pace before the last
    times = [clock(renderer, last, ms) for ms in range(0, 8001, 250)]
    assert all(b >= a for a, b in zip(times, times[1:], strict=False))
    paces = [b - a for a, b in zip(times, times[1:], strict=False)]
    assert paces[0] == pytest.approx(0.25)  # still running as the scene begins
    assert paces[-1] == pytest.approx(0.0)  # stood still at the market


def test_the_wagons_are_no_longer_than_the_picture_has_room_for() -> None:
    kept, picture = _stick(_kept("train"))
    rig = rig_vehicle.build(kept, picture)
    assert rig is not None
    roomy, narrow = wagons.build(rig, picture, "train"), wagons.build(rig, picture, "train", 60)
    assert roomy is not None and narrow is not None
    assert narrow.length == 60 < roomy.length


def test_a_posed_vehicle_stays_in_one_place_across_a_cut_but_not_across_places() -> None:
    from sketch2life.infrastructure.story_video.layers.scene.crossing_plan import _rolls_on

    garden = SimpleNamespace(stage=SimpleNamespace(place="garden"))
    shed = SimpleNamespace(stage=SimpleNamespace(place="shed"))
    assert _rolls_on("wheels", garden, garden, posed=True)  # type: ignore[arg-type]
    assert not _rolls_on("wheels", garden, shed, posed=True)  # type: ignore[arg-type]
    # The car, rolled by its old rig, keeps its old cuts; other travellers keep theirs.
    assert not _rolls_on("wheels", garden, garden, posed=False)  # type: ignore[arg-type]
    assert not _rolls_on("legs", garden, garden, posed=True)  # type: ignore[arg-type]


def _seated(turn_crank: bool = True) -> tuple[Any, Any, dict[str, Any]]:
    kept, picture = _stick(_kept("bicycle"))
    rig = rig_vehicle.build(kept, _with_crank(kept, picture) if turn_crank else picture)
    assert rig is not None
    return rig, rider.seat(rig), kept


def test_a_bent_leg_keeps_its_two_bones_and_its_knee_points_forward() -> None:
    hip, foot = np.array([0.0, 0.0]), np.array([10.0, 60.0])
    knee = rider._knee(hip, foot, 40.0, 1.0)
    assert math.dist(knee, hip) == pytest.approx(40.0)
    assert math.dist(knee, foot) == pytest.approx(40.0)
    assert knee[0] > 5.0  # ahead of the line from hip to foot
    assert rider._knee(hip, foot, 40.0, -1.0)[0] < 5.0


def test_the_rider_sits_on_the_saddle_and_its_feet_ride_the_turning_pedals() -> None:
    rig, seated, kept = _seated()
    assert seated is not None
    margin = rig.skin.margin
    saddle = np.array(_point(kept, "saddle")) + margin
    hub = np.array(_point(kept, "pedal")) + margin
    lows = []
    for way in (0.0, 60.0, 120.0):
        rig.frame(0.0, way)
        near, far = seated.legs()
        assert math.dist(near[0], saddle) < 0.15 * seated.height
        # The pedal plates are on opposite ends of the crank, round its hub; the feet stand on them.
        plates = seated.feet()
        assert math.dist(plates[0], hub) == pytest.approx(seated.crank, rel=0.05)
        assert (plates[0] + plates[1]) / 2 == pytest.approx(hub, abs=2.0)
        for leg, plate in zip((near, far), plates, strict=True):
            assert math.dist(leg[2], plate) <= seated.wide
            assert math.dist(leg[0], leg[1]) == pytest.approx(seated.length, rel=0.02)
        lows.append(tuple(near[2]))
    assert len(set(lows)) == 3  # the feet go round with the crank


def test_the_rider_is_drawn_on_a_picture_grown_to_hold_it() -> None:
    rig, seated, _ = _seated()
    layer = rig.frame(0.0, 0.0)
    grown, x, y = seated.on(layer, 100, 200)
    assert grown.height > layer.height and y < 200  # the head stands above the bicycle
    alpha = np.asarray(grown.getchannel("A"))
    assert (alpha > 0).sum() > (np.asarray(layer.getchannel("A")) > 0).sum()


def test_there_is_no_rider_without_a_saddle_a_handlebar_and_a_pedal() -> None:
    plain, drawing = _stick(_kept("car"))
    car = rig_vehicle.build(plain, drawing)
    assert car is not None and rider.seat(car) is None


def test_the_stick_rider_is_drawn_in_a_darker_shade_of_the_vehicle_crayon() -> None:
    rig, seated, _ = _seated()
    assert seated is not None
    layer = rig.frame(0.0, 0.0)
    grown, _, _ = seated.on(layer, 0, 0)
    pixels = np.asarray(grown).astype(int)
    head_rows = pixels[: max(1, grown.height - layer.height)]
    ink = head_rows[head_rows[..., 3] > 150][:, :3]
    face = ink.sum(axis=1) >= 750
    assert face.any()  # the face is white, not the scene behind it
    ink = ink[~face]
    assert len(ink) > 20  # the head stands above the vehicle
    outline = np.array(seated.style.outline)
    assert np.median(ink.sum(axis=1)) < outline.sum()  # pressed harder: darker
    # Its stick is at least as thick as the vehicle's own stroke.
    assert seated.wide >= seated.style.width


def test_the_hands_hold_the_grip_at_every_frame_of_a_pedal_turn() -> None:
    rig, seated, _ = _seated()
    assert seated is not None
    turn = 2 * math.pi * max(rig.radii.values()) / 1.5  # two thirds of a wheel turn
    for step in range(24):
        rig.frame(step / 24, turn * step / 24)
        _, shoulder, _, _ = seated.body()
        arm = seated.arm(shoulder)
        assert math.dist(arm[2], seated.grip()) <= 0.03 * rig.skin.picture.height
        assert arm[1][1] >= min(arm[0][1], arm[2][1]) - 1.0  # the elbow hangs, never pokes up


# Handlebars as children draw them, about the joint at (0, 0), the rider to the right (+x).
_BARS: dict[str, list[list[tuple[float, float]]]] = {
    "curls up": [[(-24, -6), (0, 0), (20, -4), (28, -20)]],
    "curls down": [[(-24, -6), (0, 0), (20, 4), (26, 20)]],
    "straight": [[(-26, 0), (24, 0)]],
    "two horns": [[(-18, -22), (0, 0), (18, -22)]],
    "loop": [[(0, 0), (8, -12), (24, -14), (30, -4), (20, 6), (0, 0)]],
    "short stub": [[(-4, 0), (8, -2)]],
}


def _with_bar(kept: dict[str, Any], picture: Image.Image, shape: str) -> Image.Image:
    drawn = picture.copy()
    x, y = _point(kept, "handlebar")
    for line in _BARS[shape]:
        ImageDraw.Draw(drawn).line([(x - dx, y + dy) for dx, dy in line],  # faces left
                                   fill=(120, 70, 40, 255), width=6, joint="curve")
    return drawn


@pytest.mark.parametrize("shape", list(_BARS))
def test_the_hands_hold_any_drawn_handlebar_within_reach(shape: str) -> None:
    kept, picture = _stick(_kept("bicycle"))
    drawn = _with_bar(kept, picture, shape)
    rig = rig_vehicle.build(kept, _with_crank(kept, drawn))
    assert rig is not None
    seated = rider.seat(rig)
    assert seated is not None
    height = rig.skin.picture.height
    ink = np.argwhere(np.asarray(rig.skin.picture)[..., 3] > 100)[:, ::-1] + rig.skin.margin
    turn = 4 * math.pi * max(rig.radii.values())
    for step in range(24):
        rig.frame(step / 24, turn * step / 24)
        _, shoulder, _, _ = seated.body()
        upper, elbow, hand = seated.arm(shoulder)
        grip = seated.grip()
        lifted = np.array(seated.bar) - grip  # the posed bounce, taken off to meet the drawing
        assert np.hypot(*(ink - (hand + lifted)).T).min() <= 0.03 * height, shape
        assert math.dist(upper, elbow) <= seated.upper + 1e-6
        assert math.dist(elbow, hand) <= seated.forearm + 1e-6
        assert math.dist(upper, hand) <= seated.upper + seated.forearm, shape


def test_the_hand_holds_the_bar_end_nearest_the_rider() -> None:
    picture = Image.new("RGBA", (400, 400))
    ImageDraw.Draw(picture).line([(60, 90), (100, 100), (140, 80)], fill=(120, 70, 40, 255),
                                 width=6)
    saddle = np.array([300.0, 140.0])
    behind_left, behind_right = np.array([30.0, 20.0]), np.array([170.0, 20.0])
    to_right = rider.grip_of(picture, (102.0, 103.0), saddle, 1.0, behind_left, 200.0, 8.0)
    to_left = rider.grip_of(picture, (102.0, 103.0), saddle, -1.0, behind_right, 200.0, 8.0)
    assert to_right is not None and to_left is not None
    assert to_right[0] < 80  # facing right, the rider is on the left: the left end
    assert to_left[0] > 120
    # Out of reach, no grip is found: the rider leans further for it.
    assert rider.grip_of(picture, (102.0, 103.0), saddle, -1.0, behind_right, 20.0, 8.0) is None


def test_the_stick_child_keeps_its_proportions() -> None:
    rig, seated, _ = _seated()
    assert seated is not None
    rig.frame(0.0, 0.0)
    hip, shoulder, head, radius = seated.body()
    unit = 2 * radius  # one head across
    assert unit >= 0.14 * rig.skin.picture.height - 1e-6
    assert seated.torso == pytest.approx(1.8 * seated.unit)
    # A hunched rider's shoulder sits on the curved back, short of the neck's base.
    if seated.posture() == "upright":  # a hunched child: a short back, a big head
        assert radius == pytest.approx(1.15 * seated.unit / 2)
        assert 1.0 * seated.unit <= math.dist(hip, shoulder) <= 1.6 * seated.unit
    unit = seated.unit
    assert math.dist(head, shoulder) >= radius  # a neck
    assert (seated.upper, seated.forearm) == pytest.approx((1.1 * unit, 1.0 * unit))
    assert (seated.length, seated.shin, seated.shoe) == pytest.approx(
        (1.6 * unit, 1.6 * unit, 0.5 * unit))
    # The head looks ahead: it never leans back.
    look = math.atan2((head[0] - shoulder[0]) * seated.forward, shoulder[1] - head[1])
    assert look >= -1e-6


# Grips as the three ways children ride place them, from the saddle in body lengths: ahead and up.
_POSTURES: dict[str, tuple[float, float]] = {
    "upright": (0.6, 0.35),  # close and a little over the saddle: sits up, elbows bent down
    "lean": (1.7, 0.1),  # low and far ahead: bends over
    "reach": (1.15, 0.45),  # high and far ahead: sits up, arms stretched forward
}


def _posed_for(posture: str) -> tuple[Any, Any]:
    kept, picture = _stick(_kept("bicycle"))
    plain = rig_vehicle.build(kept, picture)
    assert plain is not None
    first = rider.seat(plain)  # the child's body length on this bicycle
    assert first is not None
    ahead, up = _POSTURES[posture]
    margin = first.rig.skin.margin
    hip = first.saddle - margin
    x, y = hip[0] + first.forward * ahead * first.torso, hip[1] - up * first.torso
    joints = {**kept["joints"], "handlebar": [(x - _PAD) / _K, (y - _PAD) / _K]}
    moved = {**kept, "joints": joints}
    drawn = _with_bar(moved, picture, "straight")
    rig = rig_vehicle.build(moved, _with_crank(moved, drawn))
    assert rig is not None
    return rig, rider.seat(rig)


@pytest.mark.parametrize("posture", list(_POSTURES))
def test_the_child_rides_each_bicycle_the_way_its_handlebar_asks(posture: str) -> None:
    rig, seated = _posed_for(posture)
    assert seated is not None
    assert seated.posture() == posture
    degrees = math.degrees(seated.lean)
    assert 5 - 1e-6 <= degrees <= 50 + 1e-6
    if posture == "lean":
        assert degrees > 30
    elif posture == "upright":
        assert degrees >= 28 - 1e-6  # hunched at a natural riding lean, never sat up stiff
    else:
        assert degrees <= 20
    arm = seated.upper + seated.forearm
    ink = np.argwhere(np.asarray(rig.skin.picture)[..., 3] > 100)[:, ::-1] + rig.skin.margin
    turn = 4 * math.pi * max(rig.radii.values())
    for step in range(24):
        rig.frame(step / 24, turn * step / 24)
        _, shoulder, _, _ = seated.body()
        upper, elbow, hand = seated.arm(shoulder)
        assert math.dist(upper, hand) <= arm
        lifted = np.array(seated.bar) - seated.grip()
        assert np.hypot(*(ink - (hand + lifted)).T).min() <= 0.03 * rig.skin.picture.height
        assert elbow[1] >= min(upper[1], hand[1]) - 1.0  # the elbow bends down, away
        if posture == "upright":
            _, _, head, radius = seated.body()
            assert abs(head[0] - shoulder[0]) <= 2 * radius  # the head tucked over the chest
            assert elbow[1] > upper[1]  # the elbow hangs below the shoulder...
            assert (elbow[0] - upper[0]) * seated.forward > 0  # ...and ahead of it, never winged
            hip, _, _, _ = seated.body()
            axis = math.degrees(math.atan2((shoulder[0] - hip[0]) * seated.forward,
                                           hip[1] - shoulder[1]))
            assert 15 <= axis <= 30  # hunched forward, never sat up stiff
            out, back = elbow - upper, hand - elbow
            bend = math.degrees(math.acos(float(np.dot(-out, back)) / (
                float(np.hypot(*out)) * float(np.hypot(*back)))))
            assert 120 <= bend <= 160  # the elbow opens wide, no chicken wing


def test_the_library_bicycle_is_ridden_sitting_up_within_reach() -> None:
    kept, picture = _stick(_kept("bicycle"))
    rig = rig_vehicle.build(kept, _with_crank(kept, _with_bar(kept, picture, "curls up")))
    assert rig is not None
    seated = rider.seat(rig)
    assert seated is not None
    assert seated.posture() == "upright"
    assert 5 - 1e-6 <= math.degrees(seated.lean) <= 50 + 1e-6
    rig.frame(0.0, 0.0)
    _, shoulder, _, _ = seated.body()
    assert math.dist(shoulder, seated.grip()) <= seated.upper + seated.forearm


def test_the_knees_stay_under_the_hip_and_the_crank_clears_the_ground() -> None:
    rig, seated, kept = _seated()
    assert seated is not None
    floor = _point(kept, "ground")[1] + rig.skin.margin
    hub = _point(kept, "pedal")[1] + rig.skin.margin
    assert seated.crank <= 0.55 * (floor - hub) + 1e-6
    turn = 4 * math.pi * max(rig.radii.values())
    for step in range(24):
        rig.frame(step / 24, turn * step / 24)
        for leg in seated.legs():
            assert leg[1][1] >= leg[0][1] - 0.01 * rig.skin.picture.height  # thigh at most level
            assert leg[2][1] < floor


def test_a_red_painted_frame_is_not_taken_for_a_tail_light() -> None:
    layer = Image.new("RGBA", (600, 300), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    for wheel in (80, 520):
        draw.ellipse((wheel - 70, 140, wheel + 70, 280), outline=(30, 30, 30, 255), width=8)
    draw.rectangle((200, 150, 400, 260), fill=(40, 60, 160, 255))  # most of it is not red
    draw.line([(80, 210), (300, 90), (520, 210)], fill=(220, 30, 30, 255), width=12)
    assert lamp_at(layer, "tail") is None  # the red tube runs on past either end's share
    draw.ellipse((560, 100, 590, 130), fill=(240, 30, 25, 255))
    found = lamp_at(layer, "tail")
    assert found is not None and found[2] == 1 and found[0] > 550


def test_a_wagon_painted_for_a_scene_never_stands_loose_beside_its_train() -> None:
    from sketch2life.infrastructure.story_video.layers.scene.dressing import _coupled

    assert _coupled("train_wagon") and _coupled("high_speed_train_wagon")
    assert not _coupled("market_stall") and not _coupled("wagon wheel")


def test_a_train_on_a_plate_without_rails_gets_rails_under_its_wheels() -> None:
    from PIL import Image

    from sketch2life.infrastructure.story_video.layers.families.vehicle.tracks import draw_tracks

    contact = 400
    market = Image.new("RGB", (640, 480), (200, 196, 180))
    draw_tracks(market, contact, shift=17, place="train_market")
    rows = np.asarray(market).astype(int)
    steel = np.nonzero(np.abs(rows[:, 320] - (150, 150, 152)).sum(axis=1) < 6)[0]
    near = steel[steel >= contact - 2]
    assert near.size and near.min() == contact  # the wheels' contact is the near rail's top
    assert steel.min() < contact - 10  # and a far rail lies beyond it

    railway = Image.new("RGB", (640, 480), (200, 196, 180))
    draw_tracks(railway, contact, place="railway")  # its plate lays its own rails
    assert railway.getcolors() == [(640 * 480, (200, 196, 180))]


def test_a_plain_ring_wheel_gets_spokes_to_show_it_turning_but_a_spoked_one_does_not() -> None:
    from PIL import Image, ImageDraw

    from sketch2life.infrastructure.story_video.layers.families.vehicle.rig_vehicle import (
        turning_marks,
    )

    plain = Image.new("RGBA", (100, 100))
    ImageDraw.Draw(plain).ellipse((10, 10, 90, 90), outline=(30, 30, 30, 255), width=7)
    ImageDraw.Draw(plain).ellipse((45, 45, 55, 55), fill=(30, 30, 30, 255))
    marked = turning_marks(plain, (50, 50), 40)
    assert marked is not None
    inked = (np.asarray(marked)[..., 3] > 0).sum() - (np.asarray(plain)[..., 3] > 0).sum()
    assert inked > 40  # a soft crank pin off the hub (no black cross)

    spoked = plain.copy()
    for angle in range(0, 360, 45):
        end = (50 + 38 * math.cos(math.radians(angle)), 50 + 38 * math.sin(math.radians(angle)))
        ImageDraw.Draw(spoked).line([(50, 50), end], fill=(30, 30, 30, 255), width=3)
    assert turning_marks(spoked, (50, 50), 40) is None


def test_the_country_going_by_a_train_is_never_mirrored_and_keeps_its_rails() -> None:
    from PIL import Image

    from sketch2life.infrastructure.story_video.layers.scene.renderer import _rolled

    ramp = np.tile(np.linspace(0, 255, 640).astype(np.uint8), (360, 1))
    plate = np.dstack([ramp, ramp, ramp])
    plate[288] = 0  # the rail line, at 0.8 of the height
    picture = Image.fromarray(plate, "RGB")
    lefts = []
    for share in (0.0, 0.3, 0.7, 1.0):
        shown = np.asarray(_rolled(picture, share, to_right=True, ground=0.8)).astype(int)
        assert (np.diff(shown[30, :, 0]) >= -2).all()  # one painting as painted: no copy reversed
        assert shown[:, 320, 0].argmin() in (287, 288, 289)  # the rails stay under the wheels
        lefts.append(shown[30, 0, 0])
    assert lefts == sorted(lefts, reverse=True)  # it goes by one way, to the right


def test_the_country_goes_by_opposite_to_the_way_a_vehicle_faces() -> None:
    from sketch2life.infrastructure.story_video.layers.scene.renderer import scenery_goes_right

    assert scenery_goes_right("left")  # nose to the left: it goes left, the country goes right
    assert not scenery_goes_right("right")


def test_a_left_facing_scene_slides_its_plate_so_things_move_right() -> None:
    from PIL import Image

    from sketch2life.infrastructure.story_video.layers.scene.renderer import (
        _rolled,
        scenery_goes_right,
    )

    plate = np.zeros((90, 160, 3), np.uint8)
    plate[:, 70:74] = 255  # a pole
    picture = Image.fromarray(plate, "RGB")

    def pole_at(share: float) -> int:
        shown = np.asarray(_rolled(picture, share, to_right=scenery_goes_right("left"), ground=0.8))
        return int(shown[10, :, 0].argmax())

    assert pole_at(0.8) > pole_at(0.2)  # a pole passes the left-facing train toward the right


def test_a_whistle_blows_a_big_burst_of_steam_that_trails_back() -> None:
    from sketch2life.infrastructure.story_video.layers.families.vehicle.vessel import steam

    base = Image.new("RGB", (640, 360), (40, 40, 40))
    young, old = base.copy(), base.copy()
    steam(young, (300, 200), 1.0, True, 0.5)
    steam(old, (300, 200), 1.0, True, 3.0)
    assert np.asarray(young).astype(int).sum() > np.asarray(base).astype(int).sum() + 200_000
    assert (np.asarray(old) == np.asarray(base)).all()  # every cloud has gone by then
    drift = Image.new("RGB", (640, 360), (40, 40, 40))
    steam(drift, (300, 200), 1.0, True, 1.2)
    xs = np.nonzero((np.asarray(drift)[..., 0] > 100).any(axis=0))[0]
    assert xs.min() > 280 and xs.mean() > 320  # carried back, away from a left-facing nose


def test_a_pedalled_vehicle_shows_its_stick_rider_only_when_it_is_in_the_scene(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    assert rig_motion.RIDER_SHOWN is True
    monkeypatch.setattr(rig_motion, "_driver", lambda renderer: None)  # no rig: no rider
    layer = Image.new("RGBA", (40, 30))

    assert rig_motion.with_rider(SimpleNamespace(), layer, 3, 4) == (layer, 3, 4)
