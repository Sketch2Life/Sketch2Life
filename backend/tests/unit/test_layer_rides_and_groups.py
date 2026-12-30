"""A pedalled ride goes on over a cut, a drawn group stands alive, a wave is seen."""

from __future__ import annotations

import numpy as np
import pytest
from PIL import Image, ImageDraw

from sketch2life.infrastructure.story_video.layers.core import crowd
from sketch2life.infrastructure.story_video.layers.core.setting import Setting, Stage
from sketch2life.infrastructure.story_video.layers.families.person.poses import Pose, waving
from sketch2life.infrastructure.story_video.layers.scene import renderer
from sketch2life.infrastructure.story_video.layers.scene.engine import _rides, _rides_by


def _stage(action: str, things: tuple[str, ...] = (), goal: str | None = None) -> Stage:
    return Stage("garden", "day", "medium", things, action, goal)


STORY = [_stage("stay"), _stage("stay"), _stage("go_to"), _stage("go_to", ("flower",), "flower"),
         _stage("stay")]


def test_a_way_to_nothing_shown_is_a_ride_and_a_way_to_a_thing_is_none() -> None:
    assert _rides([], STORY, 3)
    assert not _rides([], STORY, 4)
    assert not _rides([], STORY, 0) and not _rides([], STORY, 6)


def test_a_bike_is_ridden_while_the_middle_of_the_story_only_tells_of_it() -> None:
    assert _rides_by([], STORY, 2)
    assert not _rides_by([], STORY, 1)  # it is shown to us first
    assert not _rides_by([], STORY, 5)  # ... and at rest at the end
    came_to = [_stage("stay"), _stage("go_to", ("flower",), "flower"), _stage("stay"),
               _stage("stay")]
    assert not _rides_by([], came_to, 3)  # it stands by what it has come to


def test_a_place_is_not_ridden_through_unless_it_is_told() -> None:
    assert Setting.ridden == (False, False, False)


def _group() -> Image.Image:
    picture = Image.new("RGBA", (300, 200))
    draw = ImageDraw.Draw(picture)
    for x in (20, 120, 220):
        draw.rectangle((x, 20, x + 60, 199), fill=(200, 90, 60, 255))
    return picture


def test_each_of_a_group_moves_over_its_own_feet() -> None:
    assert [round((a + b) / 2) for a, b in crowd.figures(_group())] == [50, 150, 250]
    one, (left, over) = crowd.alive(_group(), 0.0)
    two, _ = crowd.alive(_group(), 0.7)
    a, b = np.asarray(one).astype(int), np.asarray(two).astype(int)
    assert np.abs(a[over + 5: over + 40] - b[over + 5: over + 40]).max() > 100
    feet = one.getchannel("A").crop((0, one.height - 1, one.width, one.height)).getbbox()
    assert feet is not None and abs(feet[0] - (left + 20)) <= 2


def test_a_group_with_no_gap_is_one_figure_and_an_empty_one_none() -> None:
    solid = Image.new("RGBA", (300, 200), (200, 90, 60, 255))
    assert crowd.figures(solid) == [(0, 300)]
    assert crowd.figures(Image.new("RGBA", (300, 200))) == []


def test_a_waving_hand_goes_far_enough_to_be_seen_and_mostly_away_from_the_head() -> None:
    picture = Image.new("RGBA", (300, 400))
    draw = ImageDraw.Draw(picture)
    draw.rectangle((130, 40, 190, 399), fill=(60, 160, 60, 255))
    draw.rectangle((40, 60, 130, 90), fill=(240, 190, 160, 255))
    draw.rectangle((40, 60, 70, 180), fill=(60, 160, 60, 255))
    arm = np.zeros((400, 300), bool)
    arm[60:181, 40:130] = np.asarray(picture)[60:181, 40:130, 3] > 0
    pose = Pose(picture, 160.0, (55.0, 70.0), arm)
    hands = []
    for step in range(24):
        now = waving({"wave": pose}, step / 24, 1.0)
        hands.append(now.hand[0] - now.legs)
    rest = 55.0 - 160.0
    assert max(hands) - min(hands) > 0.08 * 400
    assert rest - min(hands) > max(hands) - rest


@pytest.mark.parametrize(("left", "lower"), [(0.9, 0.6), (0.6, 0.3), (0.3, 0.1)])
def test_a_fire_under_the_water_gets_lower_with_its_foot_where_it_was(
    left: float, lower: float,
) -> None:
    fire = Image.new("RGBA", (80, 120), (240, 120, 30, 255))
    before, at = renderer._dying(fire, (100, 200), left)
    after, then = renderer._dying(fire, (100, 200), lower)
    assert after.height < before.height
    assert at[1] + before.height == then[1] + after.height == 320


def test_a_fire_flickers() -> None:
    fire = Image.new("RGBA", (80, 120), (240, 120, 30, 255))
    assert len({renderer._dying(fire, (0, 0), 0.7, step / 10)[0].height for step in range(10)}) > 3
