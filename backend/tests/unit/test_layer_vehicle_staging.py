"""How a scene is set for a vehicle: painted props keep their colour and their shape, a car stops
at a branch lying across the road and never drives over it, a bush grows beside the road, and a
cloud the story names is met large on a flyer's way."""

from __future__ import annotations

import math

from PIL import Image, ImageDraw
from test_layer_renderer import _art, _scene

from sketch2life.domain.layer_stage import Stage
from sketch2life.infrastructure.story_video.layers.core.painted import PaintedProp, ScenePictures
from sketch2life.infrastructure.story_video.layers.core.setting import (
    VIEW_SIZE,
    laid_out_width,
    setting_for,
)
from sketch2life.infrastructure.story_video.layers.scene.renderer import LayerRenderer

SIZE = (640, 360)
_SUBJECT = 220  # pixels: how wide the subject is shown


def _branch() -> Image.Image:
    picture = Image.new("RGBA", (420, 100), (0, 0, 0, 0))
    ImageDraw.Draw(picture).rectangle((0, 35, 419, 64), fill=(214, 200, 180, 255))
    return picture


def _blob(colour: tuple[int, int, int]) -> Image.Image:
    picture = Image.new("RGBA", (200, 140), (0, 0, 0, 0))
    ImageDraw.Draw(picture).ellipse((0, 0, 199, 139), fill=(*colour, 255))
    return picture


def _set(stage: Stage, *props: PaintedProp, facing: str | None = "left", rolls: bool = False):
    painted = ScenePictures(Image.new("RGB", (1280, 768), (150, 190, 210)), props)
    return setting_for(stage, 1, SIZE, key="drawing", facing=facing, painted=painted,
                       subject_width=_SUBJECT, rolls=rolls)


def _box(thing) -> tuple[int, int, int, int]:
    left, top, right, bottom = thing.picture.getchannel("A").getbbox()
    x, y = thing.corner
    return x + left, y + top, x + right, y + bottom


def test_a_painted_prop_keeps_its_own_colour() -> None:
    plain = (60, 170, 80)
    drawn = _set(Stage("meadow"), PaintedProp("flower_bush", "right", "medium", _blob(plain)))
    painted = _set(Stage("meadow"), PaintedProp(
        "flower_bush", "right", "medium", _blob(plain), painted=True,
    ))

    def spread(setting) -> int:
        picture = setting.things[0].picture
        middle = picture.crop((picture.width // 3, picture.height // 3,
                               2 * picture.width // 3, 2 * picture.height // 3)).convert("RGB")
        low, high = middle.getchannel("G").getextrema()
        return high - low

    assert spread(painted) < spread(drawn)  # no crayon grain laid over a painting


def test_a_painted_branch_beside_a_car_keeps_its_shape_and_its_room() -> None:
    setting = _set(Stage("road"), PaintedProp("dry_branch", "right", "medium", _branch(),
                                              painted=True))
    branch = setting.things[0]
    left, top, right, bottom = _box(branch)
    shape = 420 / 30
    assert abs((right - left) / (bottom - top) / shape - 1) < 0.35  # not stretched flat
    subject_left = SIZE[0] * 0.55 - _SUBJECT / 2  # mirrored: the subject stands at 0.55
    assert right <= subject_left  # it lies ahead of the subject, not under it


def test_a_bush_grows_beside_the_road_not_on_it() -> None:
    bush = PaintedProp("flower_bush", "left", "medium", _blob((60, 170, 80)), painted=True)
    on_road = _box(_set(Stage("road", action="cross"), bush).things[0])
    in_meadow = _box(_set(Stage("meadow", action="cross"), bush).things[0])

    assert on_road[3] < in_meadow[3] - 0.05 * SIZE[1]


def test_a_cloud_the_story_names_is_met_large_on_the_flyers_way() -> None:
    cloud = PaintedProp("cloud", "right", "medium", _blob((245, 245, 245)), painted=True)
    in_sky = _set(Stage("sky", action="stay"), cloud).things[0]
    over_meadow = _set(Stage("meadow"), cloud).things[0]

    sky_box, meadow_box = _box(in_sky), _box(over_meadow)
    assert sky_box[2] - sky_box[0] >= 0.35 * SIZE[0]
    assert meadow_box[2] - meadow_box[0] <= 0.29 * SIZE[0]
    middle = (sky_box[1] + sky_box[3]) / 2
    assert 0.3 * SIZE[1] < middle < 0.6 * SIZE[1]  # at a flyer's height, not at the top


def test_wheels_stop_before_a_branch_lying_across_the_way() -> None:
    branch = PaintedProp("dry_branch", "right", "medium", _branch(), painted=True)
    setting = _set(Stage("road", action="go_to", goal="dry_branch"), branch, facing=None)
    renderer = LayerRenderer(_art(), size=SIZE, fps=12, family="wheels")
    list(renderer.frames(_scene(duration=5_000, motion="travel"), setting))
    lying = _box(setting.things[0])

    for left, _top, right, _bottom in renderer.report.subject_boxes:
        assert right <= lying[0] or left >= lying[2]  # never over it
    assert renderer._blocked_ahead(setting)  # and it does not drive on over it to leave


def test_only_a_subject_on_wheels_is_laid_out_at_its_drawn_width() -> None:
    for view, share in VIEW_SIZE.items():
        assert laid_out_width(300, view, rolls=True) == 300
        assert laid_out_width(300, view, rolls=False) == math.ceil(300 * share)


def test_an_unpainted_thing_lying_ahead_of_wheels_fits_the_room_ahead() -> None:
    puddle = PaintedProp("puddle", "left", "medium", _branch())
    wide = 2 * SIZE[0]  # a subject so wide that the thing grown to its width leaves the frame
    stage = Stage("meadow", action="go_to", goal="puddle")
    painted = ScenePictures(Image.new("RGB", (1280, 768), (150, 190, 210)), (puddle,))
    rolling = setting_for(stage, 1, SIZE, key="drawing", facing="left", painted=painted,
                          subject_width=wide // 4, rolls=True).things[0]
    walking = setting_for(stage, 1, SIZE, key="drawing", facing="left", painted=painted,
                          subject_width=wide // 4).things[0]
    room = SIZE[0] * (1 - 0.45 - 0.02) - wide // 8
    assert rolling.picture.width <= room + 1
    assert walking.picture.width > rolling.picture.width  # a walker's layout is as it was


def test_a_rainbow_in_a_flyers_sky_stands_behind_the_flyer() -> None:
    rainbow = PaintedProp("rainbow", "left", "medium", _blob((240, 200, 160)), painted=True)
    stage = Stage("sky", action="stay")
    facing_left = _box(_set(stage, rainbow, facing="left").things[0])
    facing_right = _box(_set(stage, rainbow, facing="right").things[0])
    assert (facing_left[0] + facing_left[2]) / 2 > SIZE[0] / 2
    assert (facing_right[0] + facing_right[2]) / 2 < SIZE[0] / 2

