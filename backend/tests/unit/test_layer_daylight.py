"""The time of day a scene's words tell is shown on its scenery: dawn comes on and goes within
the scene; a scene told by plain day is the very same picture.
"""

from __future__ import annotations

from PIL import Image, ImageStat

from sketch2life.domain.layer_stage import SceneWords
from sketch2life.infrastructure.story_video.layers.core.daylight import (
    Daylight,
    daylight_of,
    daylit,
    daylit_strip,
    strength,
    time_told,
)


def _words(*narrations: str) -> list[SceneWords]:
    return [SceneWords(index, text) for index, text in enumerate(narrations, start=1)]


def test_dawn_is_heard_in_the_words_and_plain_day_is_not() -> None:
    assert time_told("Gà trống gáy ò ó o lúc trời sắp sáng.") == "dawn"
    assert time_told("Bình minh lên, Cồ thức dậy.") == "dawn"
    assert time_told("Cồ đi ra giữa vườn. Cồ ngẩng đầu nhìn trời.") is None
    assert time_told("Trời sáng rồi, nắng chiếu khắp vườn.") is None  # daylight, not dawn


def test_a_scene_already_told_at_night_keeps_its_own_light() -> None:
    words = _words("Ban đêm trời tối, trăng lên. Sáng sớm mai Cồ sẽ gáy.")
    assert daylight_of(words, 1) is None


def test_the_light_stays_on_through_a_cut_to_a_scene_at_the_same_time() -> None:
    words = _words("Cồ bước ra vườn.", "Trời sắp sáng.", "Bình minh, Cồ gáy.", "Cồ mổ thóc.")
    assert daylight_of(words, 1) is None
    assert daylight_of(words, 2) == Daylight("dawn", fade_in=True, fade_out=False)
    assert daylight_of(words, 3) == Daylight("dawn", fade_in=False, fade_out=True)
    assert daylight_of(words, 4) is None


def test_dawn_comes_on_after_the_cut_and_goes_before_the_next() -> None:
    dawn = Daylight("dawn")
    assert strength(dawn, 0.0, 6000.0) == 0.0
    assert 0.0 < strength(dawn, 400.0, 6000.0) < 1.0
    assert strength(dawn, 3000.0, 6000.0) == 1.0
    assert strength(dawn, 6000.0, 6000.0) == 0.0
    held = Daylight("dawn", fade_in=False, fade_out=False)
    assert strength(held, 0.0, 6000.0) == strength(held, 6000.0, 6000.0) == 1.0


def test_by_plain_day_the_scenery_is_the_same_picture() -> None:
    picture = Image.new("RGB", (64, 36), (120, 180, 230))
    assert daylit(picture, None, 1000.0, 5000.0) is picture
    assert daylit(picture, Daylight("dawn"), 0.0, 5000.0) is picture


def test_at_dawn_the_sky_is_warm_low_down_and_the_place_a_little_dim() -> None:
    sky = Image.new("RGB", (96, 54), (150, 200, 240))
    lit = daylit(sky, Daylight("dawn"), 2500.0, 5000.0)
    assert lit.size == sky.size and lit.mode == sky.mode
    low = lit.crop((0, 28, 96, 33)).getpixel((48, 2))
    assert isinstance(low, tuple)
    assert low[0] / low[2] > 150 / 240 + 0.3  # far warmer near the horizon: pink-peach
    assert ImageStat.Stat(lit.convert("L")).mean[0] < ImageStat.Stat(sky.convert("L")).mean[0]
    rgba = daylit(sky.convert("RGBA"), Daylight("dawn"), 2500.0, 5000.0)
    assert rgba.mode == "RGBA"


def test_at_dawn_a_plain_sky_has_no_line_across_it_at_the_horizon() -> None:
    lit = daylit(Image.new("RGB", (64, 360), (150, 200, 240)), Daylight("dawn"), 2500.0, 5000.0)
    column = [lit.getpixel((32, row)) for row in range(360)]
    for above, below in zip(column, column[1:], strict=False):
        assert isinstance(above, tuple) and isinstance(below, tuple)
        assert max(abs(a - b) for a, b in zip(above, below, strict=True)) <= 3


def test_at_dawn_a_strip_of_ground_laid_back_over_the_scenery_is_in_the_same_light() -> None:
    ground = Image.new("RGB", (64, 360), (248, 203, 136))
    dawn = Daylight("dawn")
    lit = daylit(ground, dawn, 2500.0, 5000.0)
    strip = ground.crop((0, 280, 64, 320)).convert("RGBA")
    shown = daylit_strip(strip, (0, 280), ground.size, dawn, 2500.0, 5000.0)
    assert shown.mode == "RGBA" and shown.getchannel("A").getextrema() == (255, 255)
    assert shown.convert("RGB").tobytes() == lit.crop((0, 280, 64, 320)).tobytes()
    assert daylit_strip(strip, (0, 280), ground.size, None, 2500.0, 5000.0) is strip
