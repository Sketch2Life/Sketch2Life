"""Scenes that follow each other in one place keep one view of it."""

from __future__ import annotations

from dataclasses import replace

from PIL import Image, ImageDraw

from sketch2life.domain.layer_stage import Stage
from sketch2life.infrastructure.story_video.layers.core.backdrop import drawn_backdrop
from sketch2life.infrastructure.story_video.layers.core.setting import Placed, Setting, evening_sky
from sketch2life.infrastructure.story_video.layers.scene.renderer import LayerRenderer, SceneEdge
from sketch2life.infrastructure.story_video.layers.scene.shared_views import shared_views

_SIZE = (640, 360)


def _thing(name: str, size: tuple[int, int], corner: tuple[int, int], **more: bool) -> Placed:
    return Placed(name, Image.new("RGBA", size, (200, 40, 40, 255)), corner, **more)


def _setting(light: str, things: tuple[Placed, ...], *, zoom: float, action: str) -> Setting:
    stage = Stage("garden", light, "wide", tuple(t.name for t in things), action, None, ())
    return Setting(
        stage, drawn_backdrop("garden", _SIZE), _SIZE, zoom, (.4, .6), 0.0, .4, False,
        things=things,
    )


def _three() -> list[Setting]:
    bush = _thing("flower_bush", (200, 150), (380, 120))
    flower = _thing("flower", (90, 170), (120, 100), front=True)
    return [
        _setting("day", (bush,), zoom=1.2, action="go_to"),
        _setting("day", (flower,), zoom=1.0, action="land_on"),
        _setting("evening", (flower,), zoom=1.1, action="stay"),
    ]


def test_scenes_in_one_place_show_the_same_things_at_the_same_places() -> None:
    first, second, third = shared_views(_three(), [True, True])

    assert first is not None and second is not None and third is not None
    # A thing is there from the scene that names it, at the place the shared view gives it.
    assert [t.name for t in first.things] == ["flower_bush"]
    assert first.things[0] == second.things[0]  # the same light: the very same pictures
    assert [(t.name, t.corner, t.picture.size) for t in second.things] == [
        (t.name, t.corner, t.picture.size) for t in third.things
    ]
    assert (first.zoom, first.pan, first.camera) == (second.zoom, second.pan, second.camera)
    assert (third.zoom, third.pan) == (first.zoom, first.pan)


def test_a_later_scene_adds_a_thing_and_never_swaps_one() -> None:
    settings = _three()

    first, second, _ = shared_views(settings, [True, True])

    assert first is not None and second is not None
    names = [thing.name for thing in second.things]
    assert names[0] == "flower_bush"  # what stood there stays
    assert sorted(names) == ["flower", "flower_bush"]
    assert first.things[0].picture is settings[0].things[0].picture


def test_the_flower_to_land_on_grows_in_the_bush_that_is_there() -> None:
    _, second, _ = shared_views(_three(), [True, True])

    assert second is not None
    bush, flower = second.things
    assert bush.corner[0] <= flower.corner[0]
    assert flower.corner[0] + flower.picture.width <= bush.corner[0] + bush.picture.width
    assert bush.corner[1] <= flower.corner[1]
    assert flower.corner[1] + flower.picture.height <= bush.corner[1] + bush.picture.height


def test_another_time_of_day_is_the_same_view_in_that_light() -> None:
    first, _, third = shared_views(_three(), [True, True])

    assert first is not None and third is not None
    day = first.things[0].picture.getpixel((5, 5))
    evening = third.things[0].picture.getpixel((5, 5))
    assert evening != day and evening[2] < day[2]  # less blue toward evening


def test_scenes_that_are_not_joined_keep_their_own_view() -> None:
    assert shared_views(_three(), [False, False]) == [None, None, None]

    first, second, third = shared_views(_three(), [False, True])
    assert first is None and second is not None and third is not None
    assert [t.name for t in second.things] == ["flower"]


def test_nothing_blends_at_a_cut_inside_one_place_and_light() -> None:
    renderer = LayerRenderer.__new__(LayerRenderer)
    scenery = Image.new("RGB", _SIZE, (10, 200, 10))
    edge = SceneEdge(scenery, (320, 180), (100, 100), 0, resting=True, joined=True)
    renderer._pushes = (edge, edge)
    renderer._entry_end = 450.0
    renderer._exit_start = 5_000.0
    renderer._entry = None

    assert renderer._push_at(None, 100.0)[0] is None  # type: ignore[arg-type]
    assert renderer._push_at(None, 5_500.0)[0] is None  # type: ignore[arg-type]

    renderer._pushes = (replace(edge, joined=False), None)
    assert renderer._push_at(None, 100.0)[0] is not None  # type: ignore[arg-type]


def test_the_evening_sun_is_lower_and_orange() -> None:
    day = Image.new("RGB", (640, 360), (170, 215, 240))
    draw = ImageDraw.Draw(day)
    draw.rectangle((0, 130, 640, 360), fill=(150, 200, 110))
    draw.ellipse((440, 20, 490, 70), fill=(250, 215, 70))

    evening = evening_sky(day).convert("RGB")

    red, green, blue = evening.getpixel((465, 45))
    assert blue > 120  # the sun is gone from where it stood by day
    low = [evening.getpixel((465, row)) for row in range(75, 130)]
    sun = max(low, key=lambda colour: colour[0] - colour[2])
    assert sun[0] > 200 and sun[1] < 190 and sun[2] < 90  # orange, not yellow


def test_a_picture_without_a_sun_only_gets_evening_light() -> None:
    day = Image.new("RGB", (640, 360), (170, 215, 240))
    ImageDraw.Draw(day).rectangle((0, 130, 640, 360), fill=(150, 200, 110))

    evening = evening_sky(day).convert("RGB")

    assert evening.size == day.size
    assert evening.getpixel((320, 300))[2] < day.getpixel((320, 300))[2]
