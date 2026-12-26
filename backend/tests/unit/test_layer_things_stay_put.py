"""Things of a place lie where they belong: a stone on the bed of the water, a ball on the floor
before the pet that brings it, a nose under its own label, rails where the picture has none."""

from __future__ import annotations

import numpy as np
import pytest
from PIL import Image, ImageDraw

from sketch2life.domain.layer_stage import Stage
from sketch2life.infrastructure.story_video.layers.core.painted import PaintedProp, ScenePictures
from sketch2life.infrastructure.story_video.layers.core.setting import setting_for
from sketch2life.infrastructure.story_video.layers.families.vehicle import tracks
from sketch2life.infrastructure.story_video.layers.families.walker import journey

SIZE = (640, 360)


def _stone_foot(place: str) -> float:
    """How far down the picture (0-1) the foot of a stone lies in a plate of ``place``."""

    stone = Image.new("RGBA", (60, 40), (0, 0, 0, 0))
    ImageDraw.Draw(stone).ellipse((0, 0, 59, 39), fill=(240, 240, 240, 255))
    pictures = ScenePictures(
        background=Image.new("RGB", SIZE, (90, 170, 220)),
        props=(PaintedProp("white_pebble", "left", "small", stone),),
        background_source="library", place=place,
    )
    setting = setting_for(
        Stage(place="pond", action="stay", things=("white_pebble",)), 2, SIZE, key="fish",
        facing="left", painted=pictures,
    )
    (thing,) = [t for t in setting.things if t.name == "white_pebble"]
    return (thing.corner[1] + thing.picture.height) / SIZE[1]


def test_a_stone_lies_on_the_bed_of_the_lake() -> None:
    assert _stone_foot("lake_bottom") > _stone_foot("meadow") + 0.05


def test_no_second_track_is_drawn_over_a_picture_that_has_its_own() -> None:
    picture = Image.new("RGB", SIZE, (200, 220, 180))
    tracks.draw_tracks(picture, 280, 0, "railway")
    assert len(picture.getcolors() or ()) == 1
    tracks.draw_tracks(picture, 280, 0, "meadow")
    assert len(picture.getcolors() or ()) > 1


def test_a_ball_turns_as_far_as_it_rolls() -> None:
    ball = Image.new("RGBA", (40, 40), (0, 0, 0, 0))
    ImageDraw.Draw(ball).rectangle((18, 0, 22, 19), fill=(255, 255, 255, 255))
    quarter = np.pi / 4 * 40  # a quarter of the way round
    turned = np.asarray(journey._rolled(ball, -quarter).getchannel("A")) > 100
    ys, xs = np.nonzero(turned)
    assert xs.mean() < 15 and ys.mean() == pytest.approx(19.5, abs=2), "rolled to the left"
    whole = journey._rolled(ball, 4 * quarter)
    assert np.abs(np.asarray(whole, float) - np.asarray(ball, float)).mean() < 2


def test_the_nose_is_read_from_what_is_drawn_not_from_its_shadow() -> None:
    layer = Image.new("RGBA", SIZE, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    draw.rectangle((50, 300, 500, 320), fill=(0, 0, 0, 60))  # the soft shadow
    draw.rectangle((100, 100, 299, 299), fill=(150, 90, 50, 255))
    assert journey._nose_in(layer, (0.1, 0.5)) == pytest.approx((120, 200), abs=1)
    assert journey._nose_in(layer, None) is None
    assert journey._nose_in(Image.new("RGBA", SIZE), (0.1, 0.5)) is None
