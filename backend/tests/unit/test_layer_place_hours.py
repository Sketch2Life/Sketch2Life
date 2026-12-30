"""A painted place through the day: its own sun goes down the sky, and evening and night come
over it as the story tells them."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from sketch2life.infrastructure.story_video.layers.core import living
from sketch2life.infrastructure.story_video.layers.core.backdrop import Backdrop, Layer
from sketch2life.infrastructure.story_video.layers.families.walker import journey

_SIZE = (1280, 720)
_LEVEL = 576
_SKY = (60, 150, 230)
_SUN = (980, 110)


def _lived(place: str = "street", *, sun: bool = True) -> living.LivingBackdrop:
    plate = Image.new("RGB", _SIZE, _SKY)
    draw = ImageDraw.Draw(plate)
    if sun:
        draw.ellipse((_SUN[0] - 40, _SUN[1] - 40, _SUN[0] + 40, _SUN[1] + 40), fill=(255, 208, 40))
    draw.rectangle((0, 330, *_SIZE), fill=(90, 170, 70))
    draw.rectangle((300, 200, 420, 330), fill=(170, 90, 60))  # a house before the sky
    plate = plate.filter(ImageFilter.GaussianBlur(1))
    still = Backdrop(place, _LEVEL / _SIZE[1], _SIZE, (Layer(plate.convert("RGBA")),))
    lived = living.alive(still)
    assert isinstance(lived, living.LivingBackdrop)
    return lived


def _suns(frame: Image.Image) -> np.ndarray:
    rgb = np.asarray(frame.convert("RGB"), int)[:330]
    return (rgb[..., 0] > 220) & (rgb[..., 1] > 150) & (rgb[..., 2] < 120)


def test_a_place_with_a_sun_painted_keeps_one_sun_and_it_goes_a_little_way_down() -> None:
    place = _lived()
    assert place.day is not None and place.day.sun is not None

    early, late = _suns(place.at(0.0)), _suns(place.at(36.0))

    for seen in (early, late):  # one sun, where the hour has it: no second one left painted
        ys, xs = np.nonzero(seen)
        assert seen.sum() > 2000 and xs.max() - xs.min() < 140 and ys.max() - ys.min() < 140
    down = np.nonzero(late)[0].mean() - np.nonzero(early)[0].mean()
    assert 3 < down < 60  # a little way, not down to the land


def test_no_word_of_the_time_leaves_the_place_in_daylight() -> None:
    place = _lived()
    assert living.untold(0.0) == 0.0
    assert living.untold(500.0) == living.DAY_GOES < 0.25
    sky = np.asarray(place.at(36.0).convert("RGB"), int)[20:60, 100:260].reshape(-1, 3).mean(axis=0)
    assert sky[2] > sky[0] + 80  # as blue as ever


def test_evening_and_night_come_over_sky_and_land_when_they_are_told() -> None:
    place = _lived()
    day, evening, night = (
        np.asarray(place.at(20.0, 0.0, tod).convert("RGB"), int) for tod in (0.0, 1.0, 2.0)
    )

    def sky(frame: np.ndarray) -> np.ndarray:
        return frame[20:60, 100:260].reshape(-1, 3).mean(axis=0)

    def land(frame: np.ndarray) -> float:
        return float(frame[400:440, 600:800].mean())

    assert sky(evening)[0] > sky(evening)[2]  # a warm sky
    assert sky(night).sum() < 0.6 * sky(day).sum() and sky(night)[2] > sky(night)[0]
    assert land(night) < 0.8 * land(day)
    house = night[240:300, 330:390].reshape(-1, 3).mean(axis=0)
    assert house[0] > house[2] - 10  # the house is land: no night sky is painted over it


def test_greenery_at_the_side_of_a_picture_brings_no_dark_line_in_as_it_leans() -> None:
    size = (1250, 720)  # (its side is not on a line of the mesh the wind goes by)
    land = Image.new("RGB", size, (40, 130, 50))
    cell = living._CELL
    bend = np.ones((size[1] // cell + 2, size[0] // cell + 2))  # the wind reaches all of it

    for at in (2.0, 9.5, 34.0):
        frame = land.copy()
        living._lean(frame, land, bend, at)
        seen = np.asarray(frame, int)
        assert seen[:, :3].sum(axis=2).min() > 200 and seen[:, -3:].sum(axis=2).min() > 200
        assert np.abs(seen - np.asarray(land, int)).max() <= 2


def test_a_room_and_a_place_without_sky_have_no_hours() -> None:
    wall = Image.new("RGBA", _SIZE, (232, 214, 180, 255))
    room = living.alive(Backdrop("classroom", _LEVEL / _SIZE[1], _SIZE, (Layer(wall),)))
    assert getattr(room, "day", None) is None


def _walk(said: dict[int, str], scene: int, *, light: str = "day", name: str = "pond") -> Any:
    return SimpleNamespace(
        world=SimpleNamespace(tells_hours=True), name=name, plates={name: None},
        setting=SimpleNamespace(stage=SimpleNamespace(light=light)),
        said=said[scene], _said_all=said, _scene_no=scene,
    )


def _hour(walk: Any, share: float) -> float | None:
    return journey.WalkStory._hour(walk, share, None)


def test_a_story_that_tells_no_time_gives_the_place_none() -> None:
    walk = _walk({1: "Bông đi ra hồ.", 2: "Bông uống nước."}, 2)
    assert _hour(walk, 0.5) is None


def test_evening_falls_as_its_sentence_is_heard_and_stays() -> None:
    said = {1: "Bông đi ra hồ.", 2: "Bông uống nước. Chiều xuống rồi, Bông về nhà.", 3: "Bông ngủ."}
    walk = _walk(said, 2)
    hours = [_hour(walk, share) or 0.0 for share in (0.0, 0.45, 0.6, 0.7, 0.85, 1.0)]
    assert hours[0] == hours[1] == 0.0  # daylight while the words before are heard
    assert all(a <= b for a, b in zip(hours, hours[1:],
                                                               strict=False))
    assert 0.0 < hours[2] < 1.0 and hours[-1] == 1.0
    assert _hour(_walk(said, 3, light="evening"), 0.0) == 1.0  # the scene after stays in it


def test_night_comes_from_the_evening_the_scene_before_came_to() -> None:
    said = {1: "Chiều xuống, Bông về nhà.", 2: "Trăng lên. Bông ngủ ngon."}
    walk = _walk(said, 2, light="night")
    assert _hour(walk, 0.0) == 1.0
    assert _hour(walk, 1.0) == 2.0


def test_a_painted_evening_takes_no_more_evening() -> None:
    said = {1: "Chiều xuống rồi."}
    walk = _walk(said, 1, light="evening", name="meadow_sunset")
    assert _hour(walk, 0.9) == 0.0


def test_the_words_of_night_are_whole_words() -> None:
    assert journey._NIGHT_WORDS.search("Trăng lên rồi") is not None
    assert journey._NIGHT_WORDS.search("Bông đi trăng trắng") is not None
    assert journey._NIGHT_WORDS.search("cái đêmm") is None
