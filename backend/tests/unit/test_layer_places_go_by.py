"""The sea bed and the sky a story travels through go by on one clock, nearer things faster."""

from __future__ import annotations

import numpy as np
import pytest
from PIL import Image, ImageDraw

from sketch2life.infrastructure.story_video.layers.core.sky_world import SkyWorld
from sketch2life.infrastructure.story_video.layers.core.water_world import SwimWay, WaterWorld
from sketch2life.infrastructure.story_video.layers.scene.swim_way import _parts

_SIZE = (320, 180)


def _striped(size: tuple[int, int] = _SIZE) -> Image.Image:
    """A picture whose every column has its own colour, so that a shift can be read off it."""

    wide, tall = size
    across = np.linspace(0, 255, wide)[None, :, None]
    return Image.fromarray(np.broadcast_to(across, (tall, wide, 3)).astype(np.uint8), "RGB")


def _way(way: int = 1, begins: float = 0.2) -> SwimWay:
    return SwimWay(
        things=(), way=way, gone=(20.0, 80.0), centre=(200.0, 100.0), level=(90.0, 120.0),
        begins=begins, goal=None, whole=80.0,
    )


def test_a_swimmer_waits_for_the_opening_and_has_arrived_before_the_cut() -> None:
    way = _way()
    assert way.share(0.0) == way.share(0.2) == 0.0
    assert way.share(0.94) == way.share(1.0) == 1.0
    assert way.pace(0.1) == way.pace(1.0) == 0.0  # its tail rests when it does
    assert way.pace(0.57) == pytest.approx(1.0, abs=0.01)
    assert (way.along(0.0), way.along(1.0)) == (20.0, 80.0)
    assert way.at(1.0) == (100.0, 120.0)


def test_the_far_water_goes_by_slower_than_the_bed() -> None:
    world = WaterWorld(_striped(), _way())
    starts = world._starts(40.0) - world._starts(0.0)
    assert abs(starts[0]) < abs(starts[-1])
    assert np.all(np.diff(np.abs(starts)) >= -1e-6)  # no row tears away from the next
    assert world.behind(40.0).size == _SIZE


@pytest.mark.parametrize("way", [1, -1])
def test_the_bed_goes_by_against_the_way_it_swims(way: int) -> None:
    world = WaterWorld(_striped(), _way(way))
    moved = float(world._starts(40.0)[-1] - world._starts(0.0)[-1])
    assert moved * way < 0  # the window goes left where the bed is to go right


def test_scenes_that_go_to_one_thing_share_the_way_to_it() -> None:
    goals = [None, "stone", "stone", "weed"]
    assert _parts(goals, 1) == (1, 2)
    assert _parts(goals, 2) == (2, 2)
    assert _parts(goals, 3) == (1, 1)


def _sky(*, to_right: bool) -> SkyWorld:
    bank = Image.new("RGBA", (400, 60), (0, 0, 0, 0))
    ImageDraw.Draw(bank).ellipse((20, 10, 380, 90), fill=(255, 255, 255, 255))
    cloud = Image.new("RGBA", (60, 40), (250, 250, 250, 255))
    return SkyWorld(_SIZE, _striped(), bank, cloud, to_right=to_right)


def _column(picture: Image.Image) -> float:
    return float(np.asarray(picture)[4, 160, 0])


def test_the_far_land_goes_on_slowly_without_a_jump() -> None:
    sky = _sky(to_right=True)
    seen = [_column(sky.behind(second)) for second in np.arange(5.0, 8.0, 0.25)]
    steps = np.diff(seen)
    assert np.max(np.abs(steps)) <= 3.0
    assert np.all(steps <= 0) or np.all(steps >= 0)


def test_the_cloud_the_words_name_is_only_there_as_it_is_flown_through() -> None:
    sky = _sky(to_right=False)
    for share, there in ((0.0, False), (0.5, True), (1.0, False)):
        picture = Image.new("RGB", _SIZE)
        sky.through(picture, share, (160.0, 60.0))
        assert (picture.getbbox() is not None) is there


def test_the_ground_sinks_away_as_the_plane_climbs() -> None:
    sky = _sky(to_right=True)
    ground = Image.new("RGB", _SIZE, (10, 200, 10))
    assert sky.left_below(ground, 3.0, 0.0) is ground
    green = [
        int((np.asarray(sky.left_below(ground, 3.0, high)) == (10, 200, 10)).all(axis=2).sum())
        for high in (0.2, 0.5, 0.9)
    ]
    assert green[0] > green[1] > green[2]
