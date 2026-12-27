"""A subject stands beside the things of its scene: it never walks over a painted prop."""

from __future__ import annotations

import pytest
from PIL import Image, ImageDraw
from test_layer_renderer import _art, _scene

from sketch2life.domain.layer_stage import Stage
from sketch2life.infrastructure.story_video.layers.core.painted import PaintedProp, ScenePictures
from sketch2life.infrastructure.story_video.layers.scene.renderer import LayerRenderer
from sketch2life.infrastructure.story_video.layers.core.setting import setting_for

SIZE = (640, 360)


def _flower() -> Image.Image:
    picture = Image.new("RGBA", (90, 90), (0, 0, 0, 0))
    ImageDraw.Draw(picture).ellipse((4, 4, 86, 86), fill=(226, 60, 90, 255))
    return picture


def _staged(action: str, facing: str | None, sides: tuple[str, ...] = ("right",)):
    props = tuple(PaintedProp(f"flower {side}", side, "medium", _flower()) for side in sides)
    painted = ScenePictures(Image.new("RGB", (1280, 768), (90, 150, 90)), props)
    goal = props[0].name if action == "go_to" else None
    stage = Stage("garden", action=action, goal=goal)
    renderer = LayerRenderer(_art(), size=SIZE, fps=12)
    setting = setting_for(stage, 1, SIZE, key="drawing", facing=facing, painted=painted)
    list(renderer.frames(_scene(duration=5_000, motion="travel"), setting))
    return renderer, setting


def _prop_box(thing) -> tuple[int, int, int, int]:
    left, top, right, bottom = thing.picture.getchannel("A").getbbox()
    x, y = thing.corner
    return x + left, y + top, x + right, y + bottom


def _gap(box, prop) -> int:
    """Clear pixels between two boxes across the picture; negative when they overlap."""

    if box[3] <= prop[1] or box[1] >= prop[3]:
        return 10_000
    return max(prop[0] - box[2], box[0] - prop[2])


@pytest.mark.parametrize("facing", [None, "left"])
def test_going_to_a_prop_the_subject_stops_beside_it_with_a_gap(facing: str | None) -> None:
    renderer, setting = _staged("go_to", facing)
    assert setting.stage.action == "go_to"
    prop = _prop_box(setting.things[0])
    boxes = renderer.report.subject_boxes

    gaps = [_gap(box, prop) for box in boxes]

    assert min(gaps) >= 0.02 * SIZE[0]  # never over the prop, a clear gap all the way
    assert gaps[-1] <= 0.12 * SIZE[0]  # and it does arrive beside it
    assert abs(boxes[-1][0] - boxes[0][0]) > 0.08 * SIZE[0]  # having gone there


@pytest.mark.parametrize("facing", [None, "left"])
@pytest.mark.parametrize("action", ["stay", "enter", "leave", "bob", "wag"])
def test_no_staged_movement_takes_the_subject_over_a_prop(action: str, facing: str | None) -> None:
    renderer, setting = _staged(action, facing, sides=("right", "left"))
    props = [_prop_box(thing) for thing in setting.things]

    for box in renderer.report.subject_boxes:
        assert all(_gap(box, prop) >= 0.015 * SIZE[0] for prop in props), (box, props)


@pytest.mark.parametrize("facing", [None, "left"])
def test_crossing_a_scene_the_subject_stops_short_of_the_prop_that_slides_with_the_view(
    facing: str | None,
) -> None:
    renderer, setting = _staged("cross", facing)
    boxes = renderer.report.subject_boxes

    for index, box in enumerate(boxes):
        left, top, right, bottom = _prop_box(setting.things[0])
        along = setting.shift(index / len(boxes))
        assert _gap(box, (left + along, top, right + along, bottom)) >= 0.015 * SIZE[0], index
    assert abs(boxes[-1][0] - boxes[0][0]) > 0.08 * SIZE[0]  # it still crosses
