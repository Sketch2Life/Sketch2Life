"""Where the sky of a painted place ends and its land begins, read from the picture itself."""

from __future__ import annotations

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from sketch2life.infrastructure.story_video.layers.core import living
from sketch2life.infrastructure.story_video.layers.core.backdrop import Backdrop, Layer

_SIZE = (1280, 720)
_LEVEL = 576
_SKY = (120, 180, 235)
_GRASS = (90, 170, 70)
_HORIZON = 330


def _place(sky: tuple[int, int, int] = _SKY) -> tuple[Image.Image, ImageDraw.ImageDraw]:
    plate = Image.new("RGB", _SIZE, sky)
    draw = ImageDraw.Draw(plate)
    draw.rectangle((0, _HORIZON, *_SIZE), fill=_GRASS)
    return plate, draw


def _line(plate: Image.Image) -> np.ndarray:
    line = living.skyline(plate, _LEVEL)
    assert line is not None
    return line


def test_a_plain_horizon_is_the_line() -> None:
    plate, _ = _place()
    assert np.abs(_line(plate) - _HORIZON).max() <= 6


def test_a_blue_sign_on_a_pole_belongs_to_the_land() -> None:
    plate, draw = _place()
    draw.rectangle((800, 240, 808, 400), fill=(130, 130, 130))
    draw.ellipse((754, 170, 854, 270), fill=(20, 90, 200))
    line = _line(plate)
    assert line[804] <= 174
    assert line[770] < 230  # its side too, not the middle alone
    assert abs(line[400] - _HORIZON) <= 6


def test_a_blue_flag_held_by_its_outline_belongs_to_the_land() -> None:
    plate, draw = _place()
    draw.rectangle((600, 60, 608, 400), fill=(150, 150, 150))
    draw.rectangle((606, 80, 700, 140), fill=(70, 130, 215), outline=(20, 40, 90), width=2)
    line = _line(plate)
    assert line[650] <= 84 and line[690] <= 84


def test_blue_hills_far_away_belong_to_the_land() -> None:
    plate, draw = _place(sky=(200, 225, 248))
    top = 280
    draw.rectangle((0, top, 1280, _HORIZON), fill=(150, 190, 235))
    line = _line(plate)
    assert np.median(line) <= top + 2
    assert np.median(line) > top - 40


def test_the_foot_of_a_cloud_is_no_hill() -> None:
    plate, draw = _place()
    draw.ellipse((300, 60, 620, 180), fill=(255, 255, 255))
    assert np.abs(_line(plate) - _HORIZON).max() <= 6


def test_one_thing_on_bare_paper_is_not_a_place() -> None:
    plate = Image.new("RGB", _SIZE, (255, 255, 255))
    ImageDraw.Draw(plate).ellipse((340, 120, 940, 900), fill=_GRASS)
    assert living.skyline(plate, _LEVEL) is None


def _sky(plate: Image.Image) -> tuple[np.ndarray, np.ndarray]:
    line = _line(plate)
    return np.ascontiguousarray(np.asarray(plate)[: int(line.max()) + 6]), line


def test_a_cloud_standing_free_is_lifted_and_plain_sky_is_left_where_it_stood() -> None:
    plate, draw = _place()
    draw.ellipse((300, 60, 620, 180), fill=(255, 255, 255))
    sky, line = _sky(plate.filter(ImageFilter.GaussianBlur(1)))

    bare, clouds = living.lifted(sky, line)

    assert len(clouds) == 1
    cloud = clouds[0]
    assert cloud.x < 300 and cloud.x + cloud.art.width > 620 and cloud.pace > 0
    assert np.asarray(cloud.art)[..., 3].max() == 255
    assert np.abs(bare[70:170, 310:610].astype(int) - _SKY).max() <= 6  # sky, and not white
    assert np.array_equal(bare[200:], sky[200:])  # nothing else of the sky is touched


def test_a_cloud_that_a_tower_hides_in_part_stays_painted() -> None:
    plate, draw = _place()
    draw.ellipse((300, 60, 620, 180), fill=(255, 255, 255))
    draw.rectangle((560, 40, 700, 400), fill=(170, 60, 50))
    sky, line = _sky(plate.filter(ImageFilter.GaussianBlur(1)))

    bare, clouds = living.lifted(sky, line)

    assert clouds == () and bare is sky


def test_a_cloud_cut_by_the_edge_of_the_picture_stays_painted() -> None:
    plate, draw = _place()
    draw.ellipse((-160, 60, 180, 180), fill=(255, 255, 255))
    sky, line = _sky(plate.filter(ImageFilter.GaussianBlur(1)))

    assert living.lifted(sky, line)[1] == ()


def test_a_sun_is_no_cloud_and_no_sky_is_made_up_behind_the_land() -> None:
    plate, draw = _place()
    draw.rectangle((500, 40, 700, 400), fill=(170, 60, 50))  # a tower close by the sun
    draw.ellipse((720, 60, 800, 140), fill=(255, 205, 40))
    plate = plate.filter(ImageFilter.GaussianBlur(1))
    sky, line = _sky(plate)

    bare, clouds = living.lifted(sky, line)

    assert clouds == () and bare is sky
    still = Backdrop("garden", _LEVEL / _SIZE[1], _SIZE, (Layer(plate.convert("RGBA")),))
    place = living.alive(still)
    assert isinstance(place, living.LivingBackdrop) and place.deep
    # (At one time of day: the sun itself lives, so the sky round it is left out.)
    early, late = (np.asarray(place.at(at, 0.0, 0.0).convert("RGB"), int) for at in (0.0, 19.0))
    away = np.ones(_SIZE[0], bool)
    away[640:880] = False
    assert np.abs(early[:250, away] - late[:250, away]).max() <= 2  # the same sky as the clock goes
    painted = np.asarray(plate, int)[:250, away]
    assert np.abs(early[:250, away] - painted).max() <= 60  # the plate's own sky
    yellow = np.flatnonzero((late[100, :, 0] > late[100, :, 2] + 60) & (late[100, :, 1] > 150))
    assert len(yellow) and yellow.max() - yellow.min() < 110  # one sun


def test_a_line_that_goes_from_the_far_land_into_the_ground_is_not_broken_where_they_meet() -> None:
    plate, draw = _place()
    draw.rectangle((634, 360, 646, _SIZE[1]), fill=(250, 250, 250))  # a road's line
    plate = plate.filter(ImageFilter.GaussianBlur(1))
    still = Backdrop("street", _LEVEL / _SIZE[1], _SIZE, (Layer(plate.convert("RGBA")),))
    place = living.alive(still)
    assert isinstance(place, living.LivingBackdrop) and place.deep

    # (When the far land is at its farthest aside.)
    aside = np.asarray(place.at(living.FAR_PERIOD / 4).convert("RGB"), int)

    def middle(row: int) -> float:
        return float(np.flatnonzero(aside[row].min(axis=1) > 200).mean())

    assert abs(middle(380) - (640 + living.FAR_SHIFT)) <= 2  # far off it has gone with the land
    assert abs(middle(place.seam - 8) - 640) <= 1  # at the ground it is where the ground has it
    steps = [abs(middle(row + 1) - middle(row)) for row in range(380, place.seam + 20)]
    assert max(steps) <= 1.5  # and nowhere between does it jump
