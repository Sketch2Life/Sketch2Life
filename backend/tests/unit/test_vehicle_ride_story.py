"""The told journey of a vehicle over painted places: its roles, rules and the pictures it uses."""

from __future__ import annotations

import numpy as np
from PIL import Image, ImageDraw

from sketch2life.infrastructure.story_video.layers.core.ride_world import (
    ROAD_BOTTOM,
    ROAD_TOP,
    RideWorld,
    _bared,
    _painted_bridge,
    _road_rows,
)
from sketch2life.infrastructure.story_video.layers.families.vehicle.mover import VehicleMover
from sketch2life.infrastructure.story_video.layers.families.vehicle.redraw import (
    design_mask,
    design_wheels,
)
from sketch2life.infrastructure.story_video.layers.scene.ride_story import RideStory, roles_of


def _side() -> Image.Image:
    side = Image.new("RGBA", (300, 150))
    draw = ImageDraw.Draw(side)
    draw.rectangle((10, 20, 290, 110), fill=(40, 90, 220, 255))
    for left in (40, 200):
        draw.ellipse((left, 90, left + 60, 150), fill=(30, 30, 30, 255))
    return side


def _road() -> Image.Image:
    road = Image.new("RGB", (1280, 720), (150, 200, 240))
    draw = ImageDraw.Draw(road)
    draw.rectangle((0, 300, 1279, 719), fill=(100, 180, 90))
    draw.rectangle((0, 540, 1279, 650), fill=(110, 110, 112))
    draw.rectangle((0, 560, 1279, 570), fill=(250, 220, 90))  # the dashed line
    return road


def _story(index: int, facing_right: bool = False, words: str = "") -> RideStory:
    wheels = [(70.0, 120.0, 30.0), (230.0, 120.0, 30.0)]
    return RideStory(
        VehicleMover(_side(), wheels), {"road": _road()}, key="test-ride", index=index, count=5,
        duration_ms=6000, facing_right=facing_right, words=words,
    )


def test_what_is_in_the_way_crosses_only_when_the_stop_scene_says_so() -> None:
    walking = "A mother duck and her ducklings walk across the road while the car waits."
    assert _story(3, words=walking).crossing
    assert not _story(3, words="A branch lies on the road.").crossing
    assert not _story(4, words=walking).crossing  # only the stop scene has a thing in the way
    frame = _story(3, words=walking).frame(3000)
    assert frame.size == (1280, 720)


def test_every_story_length_opens_on_the_drawing_and_closes_on_the_evening() -> None:
    for count in range(2, 9):
        roles = roles_of(count)
        assert len(roles) == count
        assert roles[0] == "intro" and roles[-1] == "sunset"


def test_scenes_join_where_the_last_one_ended() -> None:
    for index in range(2, 6):
        assert _story(index - 1).travelled(1.0) == _story(index).travelled(0.0)


def test_the_red_light_shows_only_while_it_stands() -> None:
    stop = _story(3)
    for step in range(101):
        share = step / 100
        if stop.braking(share) > 0:
            assert stop.speed(share) == 0
    assert stop.braking(0.6) == 1
    assert all(_story(index).braking(0.6) == 0 for index in (2, 4, 5))


def test_the_traveller_stays_inside_the_frame_and_seen() -> None:
    for index in range(1, 6):
        story = _story(index, facing_right=index % 2 == 0)
        for step in range(5):
            picture = story.frame(step * 1500)
            left, top, right, bottom = story.box
            assert picture.size == (1280, 720)
            assert 0 <= left < right <= 1280 and 0 <= top < bottom <= 720
            assert right - left >= 100


def test_a_dashed_line_does_not_end_the_road() -> None:
    import numpy as np

    top, bottom = _road_rows(np.asarray(_road()))
    assert abs(top - 540) <= 2 and abs(bottom - 651) <= 2
    assert bottom > top and ROAD_BOTTOM > 0


def test_tyres_standing_apart_in_white_arches_are_still_the_wheels() -> None:
    design = Image.new("RGB", (600, 400), (255, 255, 255))
    draw = ImageDraw.Draw(design)
    draw.rectangle((60, 80, 540, 270), fill=(40, 90, 220))
    for left in (120, 380):
        draw.ellipse((left, 282, left + 100, 382), outline=(40, 40, 40), width=14)
    mask = design_mask(design)
    assert mask is not None
    assert mask.getbbox()[3] > 370  # the tyres are part of the subject
    wheels = design_wheels(design, mask)
    assert wheels is not None and len(wheels) == 2
    first, second = (wheel.mask.getbbox() for wheel in wheels)
    assert first[0] < 250 < second[0]


def _bridge() -> Image.Image:
    """A road over water with a brown rail on each side, and a brown bank behind the far one."""

    plate = Image.new("RGB", (1280, 720), (100, 180, 90))
    draw = ImageDraw.Draw(plate)
    draw.rectangle((0, 440, 1279, 550), fill=(110, 110, 112))
    draw.rectangle((400, 551, 880, 719), fill=(60, 120, 220))
    for top, foot in ((408, 440), (500, 542)):
        draw.rectangle((400, top, 880, top + 6), fill=(130, 80, 40))
        for left in range(400, 880, 60):
            draw.rectangle((left, top, left + 8, foot), fill=(130, 80, 40))
    draw.rectangle((430, 415, 440, 428), fill=(130, 80, 40))  # the bank
    return plate


def test_no_rail_of_the_painted_bridge_lies_on_the_road() -> None:
    built = _painted_bridge(_bridge())
    assert built is not None
    alpha = built[0][..., 3]
    left = 1280 // 2 - 415
    assert not alpha[ROAD_TOP:ROAD_BOTTOM].any()  # the road is the world's own, with no rail on it
    assert alpha[ROAD_TOP - 15, 520 + 4 - left] > 0  # the far rail still has its posts
    assert not alpha[ROAD_TOP - 20 : ROAD_TOP - 13, 435 - left].any()  # and no bank between them

    road = np.full((40, 90, 3), 100, np.uint8)
    road[30:, 40:46] = (60, 140, 60)  # a tuft of the verge
    _bared(road)
    assert (road == 100).all()

    world = RideWorld({"road": _road(), "bridge": _bridge()}, 4000, 2000)
    frame = Image.new("RGBA", (1280, 720), "white")
    world.over(frame, 2000)
    assert frame.getextrema()[:3] == ((255, 255),) * 3  # nothing goes over the wheels
