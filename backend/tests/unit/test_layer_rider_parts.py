"""The rider made of crayon parts: two-bone legs that reach both pedals at every crank angle."""

from __future__ import annotations

import importlib.util
import math
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from PIL import Image

from sketch2life.infrastructure.story_video.layers.families.vehicle import (
    rider,
    rider_parts,
    rig_vehicle,
)

_HELPERS = Path(__file__).with_name("test_layer_vehicle_rig.py")


def _helpers() -> Any:
    spec = importlib.util.spec_from_file_location("_rig_helpers", _HELPERS)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _rider() -> tuple[Any, rider_parts.PartsRider]:
    helpers = _helpers()
    kept, picture = helpers._stick(helpers._kept("bicycle"))
    rig = rig_vehicle.build(kept, helpers._with_crank(kept, picture))
    assert rig is not None
    seated = rider.seat(rig)
    assert isinstance(seated, rider_parts.PartsRider)
    return rig, seated


def test_the_sheet_is_cut_into_parts_that_have_an_axis() -> None:
    cut = rider_parts.parts()
    assert cut is not None
    for piece in (cut.head, cut.line, cut.upper, cut.fore, cut.thigh, cut.shin, cut.foot,
                  cut.arm, cut.plate):
        assert piece.image.getchannel("A").getbbox() is not None
        assert piece.image.width > 4 and piece.image.height > 4


def test_a_part_is_stretched_along_its_axis_between_two_joints() -> None:
    piece = rider_parts.Piece(Image.new("RGBA", (10, 40), (0, 0, 0, 255)), (5.0, 0.0), (5.0, 39.0))
    image, x, y = rider_parts.place(piece, np.array([100.0, 100.0]), np.array([100.0, 160.0]), 1.0)
    box = image.getchannel("A").getbbox()
    assert box is not None
    assert box[3] - box[1] == pytest.approx(60, abs=6)  # 40 tall, stretched to ~60
    assert y + box[1] == pytest.approx(100, abs=4)
    assert x + (box[0] + box[2]) / 2 == pytest.approx(100, abs=2)


def test_both_feet_reach_both_pedals_at_every_crank_angle_and_no_leg_is_stretched() -> None:
    rig, seated = _rider()
    reach = seated.length + seated.shin
    seen = set()
    for step in range(24):
        rig.frame(0.0, step * math.pi * max(rig.radii.values()) / 6)
        hip = seated.seat()
        near, far = seated.feet()
        assert math.dist(near, far) == pytest.approx(2 * seated.crank, rel=0.05)
        for plate in (near, far):
            knee, ankle = seated.joints(hip, plate)
            assert math.dist(hip, knee) == pytest.approx(seated.length, rel=0.01)
            assert math.dist(knee, ankle) == pytest.approx(seated.shin, rel=0.01)
            assert math.dist(hip, ankle) < reach  # never stretched straight
            # the foot is on its plate: the ankle is a shoe's height above the side it stands on
            assert abs(ankle[0] - plate[0]) < 1.0 * seated.thick * 90
            assert seated.plate_rise() > 0  # the plate's top lies over the pedal's axle
            stood_on = plate[1] - seated.plate_rise()
            assert stood_on - ankle[1] == pytest.approx(seated.sole * seated.thick, abs=0.5)
            # the knee points forward of the line from hip to foot
            side = (knee[0] - (hip[0] + ankle[0]) / 2) * seated.forward
            assert side > -1e-6
        seen.add(tuple(np.round(near, 0)))
    assert len(seen) > 6  # the feet go round with the crank


def test_the_rider_is_drawn_from_the_parts_on_a_picture_grown_to_hold_it() -> None:
    rig, seated = _rider()
    layer = rig.frame(0.0, 0.0)
    grown, x, y = seated.on(layer, 100, 200)
    assert grown.height > layer.height and y < 200
    assert grown.getchannel("A").getbbox() is not None


def test_a_vehicle_without_parts_keeps_the_stick_rider(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(rider_parts.FOLDER_ENV, "none")
    helpers = _helpers()
    kept, picture = helpers._stick(helpers._kept("bicycle"))
    rig = rig_vehicle.build(kept, helpers._with_crank(kept, picture))
    assert rig is not None
    seated = rider.seat(rig)
    assert seated is not None and not isinstance(seated, rider_parts.PartsRider)


def test_the_height_the_camera_frames_by_stays_while_it_pedals() -> None:
    rig, seated = _rider()
    tops, reached = set(), []
    for index in range(24):
        rig.frame(index / 24, index * 9.0)
        tops.add(seated.top())
        reached.append(seated.body()[2][1] - seated.body()[3])
    assert len(tops) == 1
    assert tops.pop() <= min(reached) + 1
