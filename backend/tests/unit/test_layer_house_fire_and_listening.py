"""A fire on a street with a house burns at the house, not on logs in the road; a doctor's tube
runs from the ear to the chest of the one examined; a dog's nose is where its rig has it."""

from __future__ import annotations

from dataclasses import replace

import numpy as np
from PIL import Image, ImageDraw

from sketch2life.domain.layer_stage import Stage
from sketch2life.infrastructure.story_video.layers.core import house_fire
from sketch2life.infrastructure.story_video.layers.core.setting import Placed, Setting, setting_for
from sketch2life.infrastructure.story_video.layers.families.person import held

SIZE = (1280, 720)


def _campfire() -> Image.Image:
    """Flames on brown logs under a grey puff of smoke."""

    picture = Image.new("RGBA", (400, 600), (0, 0, 0, 0))
    draw = ImageDraw.Draw(picture)
    draw.ellipse((160, 10, 240, 80), fill=(150, 150, 150, 255))
    draw.ellipse((80, 130, 320, 460), fill=(240, 90, 30, 255))
    draw.rectangle((40, 480, 360, 580), fill=(130, 80, 40, 255))
    return picture


def _street() -> Setting:
    setting = setting_for(Stage(place="road"), 4, SIZE, key="fire", facing="left")
    fire = Placed(house_fire.FIRE, _campfire(), (500, 400))
    return replace(setting, things=(fire,))


def test_only_the_flames_are_kept_of_a_fire_on_logs() -> None:
    flames = house_fire.flames_of(_campfire())
    assert flames is not None
    assert abs(flames.width - 240) < 20 and abs(flames.height - 330) < 20
    seen = np.asarray(flames)
    shown = seen[seen[..., 3] > 128]
    assert (shown[:, 0].astype(int) - shown[:, 2] > 70).all(), "no log and no smoke is left"


def test_a_fire_without_flames_is_left_alone() -> None:
    assert house_fire.flames_of(Image.new("RGBA", (50, 50), (90, 90, 90, 255))) is None


def test_the_fire_burns_at_the_window_of_the_house() -> None:
    street = _street()
    burning = house_fire.on_the_house(street, "street_smoke").things[0]
    left, _top, right, _bottom = street._window(0.0)
    share = (burning.corner[0] + burning.picture.width / 2) / street.zoom + left
    assert abs(share / SIZE[0] - house_fire._BURNING_WINDOW["street_smoke"][0]) < 0.01
    assert burning.corner[1] + burning.picture.height < 0.75 * SIZE[1], "off the road"
    assert burning.hung and right > left


def test_a_fire_in_another_place_stays_where_it_was() -> None:
    street = _street()
    assert house_fire.on_the_house(street, "forest_path") is street


def test_the_listening_tube_runs_from_the_ear_to_the_chest() -> None:
    tube = held.listening_tube(
        (400, 500), ear=(260, 100), collar=(250, 170), hand=(180, 260), end=(130, 290), height=400)
    drawn = np.asarray(tube)[..., 3] > 100
    for x, y in ((260, 100), (250, 170), (180, 260), (130, 290)):
        assert drawn[y - 6:y + 7, x - 6:x + 7].any(), (x, y)
    metal = np.asarray(tube)[290, 130]
    assert metal[3] == 255 and metal[:3].min() > 150, "its round end is metal"
    assert not drawn[:, :100].any() and not drawn[400:].any()
