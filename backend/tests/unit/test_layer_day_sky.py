"""The living sky: a painted sun is found, and the day goes into night without a jump."""

import numpy as np
from PIL import Image, ImageDraw

from sketch2life.infrastructure.story_video.layers.core.day_sky import (
    DaySky,
    day_sky,
    find_sun,
)

_SIZE = (640, 360)
_SKY = (60, 150, 230)


def _plate(*, sun: bool = True) -> Image.Image:
    plate = Image.new("RGB", _SIZE, _SKY)
    draw = ImageDraw.Draw(plate)
    if sun:
        draw.ellipse((470, 30, 514, 74), fill=(255, 208, 40))
    draw.rectangle((0, 180, 640, 360), fill=(90, 170, 60))
    return plate


def _frames(sky: DaySky, plate: Image.Image, tods: list[float]) -> list[np.ndarray]:
    return [
        np.asarray(sky.apply(plate, tod, number / 24), np.int16)
        for number, tod in enumerate(tods)
    ]


def test_the_painted_sun_is_found_where_it_stands() -> None:
    sun = find_sun(_plate())
    assert sun is not None
    assert abs(sun.x - 492) < 4 and abs(sun.y - 52) < 4 and abs(sun.radius - 22) < 4


def test_a_flower_a_lamp_a_yellow_wall_and_an_empty_sky_are_no_sun() -> None:
    assert find_sun(_plate(sun=False)) is None
    flower = _plate(sun=False)
    draw = ImageDraw.Draw(flower)
    draw.ellipse((60, 30, 180, 150), fill=(60, 130, 50))  # its leaves
    draw.ellipse((98, 68, 142, 112), fill=(255, 208, 40))
    assert find_sun(flower) is None
    lamp = _plate(sun=False)
    ImageDraw.Draw(lamp).ellipse((300, 220, 344, 264), fill=(255, 208, 40))
    assert find_sun(lamp) is None
    wall = _plate(sun=False)
    ImageDraw.Draw(wall).rectangle((200, 40, 420, 200), fill=(250, 205, 90))
    assert find_sun(wall) is None


def test_the_same_moment_is_the_same_frame() -> None:
    plate = _plate()
    sky = day_sky(plate, "meadow")
    one = sky.apply(plate, 1.4, 3.0)
    assert one.tobytes() == sky.apply(plate, 1.4, 3.0).tobytes()


def test_day_becomes_evening_and_night_and_the_land_stays_readable() -> None:
    plate = _plate()
    sky = day_sky(plate, "meadow")
    day, evening, night = _frames(sky, plate, [0.0, 1.0, 2.0])
    assert evening[20, 100, 0] > day[20, 100, 0] + 80  # the sky turns warm
    assert night[20, 100].sum() < evening[20, 100].sum() - 150  # ... and then deep
    assert night[20, 100, 2] > night[20, 100, 0]
    assert night[300, 100, 1] > 0.45 * day[300, 100, 1]


def test_the_sun_goes_down_and_leaves_no_copy_behind() -> None:
    plate = _plate()
    sky = day_sky(plate, "meadow")
    night = _frames(sky, plate, [2.0])[0]
    where = night[52, 492]
    assert where[2] > where[0]  # dark sky where the sun was painted
    low = sky.sun_at(1.0)
    assert low is not None and low[1] > 150


def test_no_frame_jumps_from_the_one_before() -> None:
    plate = _plate()
    sky = day_sky(plate, "meadow")
    for start in (0.0, 0.5, 0.98, 1.3, 1.9):  # thirty seconds from day to night
        frames = _frames(sky, plate, [start + 2 * number / 720 for number in range(6)])
        for before, after in zip(frames, frames[1:], strict=False):
            assert np.abs(after - before).mean() < 1.5


def test_a_room_and_a_night_picture_are_given_no_sky() -> None:
    assert not day_sky(_plate(), "living_room").outdoors
    night = Image.new("RGB", _SIZE, (30, 40, 90))
    assert day_sky(night, "meadow").apply(night, 2.0, 1.0) is night


def test_characters_keep_their_light_and_no_sky_is_painted_over_them() -> None:
    plate = _plate()
    frame = plate.copy()
    ImageDraw.Draw(frame).rectangle((100, 100, 160, 300), fill=(220, 60, 60))
    keep = Image.new("L", _SIZE)
    ImageDraw.Draw(keep).rectangle((100, 100, 160, 300), fill=255)
    sky = day_sky(plate, "meadow")
    with_mask = np.asarray(sky.apply(frame, 2.0, 0.0, keep=keep), np.int16)
    assert with_mask[140, 130, 0] > 150
