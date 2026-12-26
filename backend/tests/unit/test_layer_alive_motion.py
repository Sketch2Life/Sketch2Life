"""A subject on screen is never a still picture, and a walker or a boat moves with weight
(FEAT-118 P15)."""

import pytest
from PIL import Image, ImageChops, ImageDraw
from test_layer_boat_on_water import plate
from test_layer_legs import outlined
from test_layer_renderer import _art, _scene

from sketch2life.domain.layer_stage import Stage
from sketch2life.infrastructure.story_video.layers.core.art import SubjectArt
from sketch2life.infrastructure.story_video.layers.core.painted import ScenePictures
from sketch2life.infrastructure.story_video.layers.core.setting import setting_for
from sketch2life.infrastructure.story_video.layers.scene.renderer import LayerRenderer

SIZE, FPS = (320, 180), 12


def _longest_still(frames):
    """The longest run of frames (in seconds) that are the same picture."""

    longest = run = 1
    for before, after in zip(frames, frames[1:], strict=False):
        same = ImageChops.difference(before.convert("RGB"), after.convert("RGB")).getbbox() is None
        run = run + 1 if same else 1
        longest = max(longest, run)
    return longest / FPS


def _boat():
    image = Image.new("RGBA", (100, 100), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.polygon([(5, 72), (95, 72), (80, 95), (20, 95)], fill="blue")
    draw.polygon([(50, 5), (50, 72), (85, 68)], fill="yellow")
    return SubjectArt(image)


def _standing(renderer, place="garden", painted=None, motion="travel", seconds=6):
    setting = setting_for(Stage(place, action="stay"), 1, SIZE, key="alive", facing="right",
                          painted=painted)
    frames = list(renderer.frames(_scene(duration=seconds * 1000, motion=motion), setting))
    return frames[FPS:-FPS]  # the middle: a scene eases in and out of its movement


def test_standing_walker_with_cut_parts_is_never_still_for_half_a_second():
    image, masks = outlined()
    renderer = LayerRenderer(SubjectArt(image), size=SIZE, fps=FPS, facing="right",
                             family="legs", masks=masks)
    assert _longest_still(_standing(renderer)) <= 0.5
    assert renderer.report.outside_frame == 0


def test_standing_subject_without_cut_parts_still_breathes():
    renderer = LayerRenderer(_art(), size=SIZE, fps=FPS, facing="right", family="legs")
    assert _longest_still(_standing(renderer)) <= 0.5


def test_breathing_keeps_the_feet_on_the_ground_line():
    renderer = LayerRenderer(_art(), size=SIZE, fps=FPS, facing="right", family="legs")
    setting = setting_for(Stage("garden", action="stay"), 1, SIZE, key="alive", facing="right")
    list(renderer.frames(_scene(duration=4000, motion="travel"), setting))
    ground = round(setting.backdrop.ground_y * SIZE[1])
    assert all(abs(box[3] - ground) <= 1 for box in renderer.report.subject_boxes)
    tops = [box[1] for box in renderer.report.subject_boxes]
    assert max(tops) - min(tops) >= 1  # it sinks and rises


def test_boat_always_rocks_and_bobs_while_it_stays():
    renderer = LayerRenderer(_boat(), size=SIZE, fps=FPS, family="boat", facing="right",
                             subject_scale=0.6)
    frames = _standing(renderer, "water", ScenePictures(plate()), motion="sway")
    assert _longest_still(frames) <= 0.5
    boxes = renderer.report.subject_boxes
    assert all(70 <= box[3] < 126 for box in boxes)  # the keel stays in the water
    tops = [box[1] for box in boxes]
    assert max(tops) - min(tops) >= 2  # it rises and sinks with the waves
    assert max(box[2] - box[0] for box in boxes) > min(box[2] - box[0] for box in boxes)  # rolls
    assert renderer.report.motion_scale == 1.0


def test_boat_in_a_tight_frame_still_rolls_a_little():
    renderer = LayerRenderer(_boat(), size=SIZE, fps=FPS, family="boat", facing="right")
    frames = _standing(renderer, "water", ScenePictures(plate()), motion="sway")
    assert renderer.report.motion_scale > 0
    assert _longest_still(frames) <= 0.5
    assert renderer.report.outside_frame == 0


def test_boat_rocking_runs_on_over_a_cut():
    renderer = LayerRenderer(_boat(), size=SIZE, fps=FPS, family="boat", facing="right")
    renderer._start_seconds = 3.0
    late = renderer._afloat(2_000.0)
    renderer._start_seconds = 5.0
    assert renderer._afloat(0.0) == pytest.approx(late)


def test_still_picture_of_a_scene_is_unchanged_by_idle_motion():
    renderer = LayerRenderer(_art(), size=SIZE, fps=FPS, facing="right", family="legs")
    setting = setting_for(Stage("garden", action="stay"), 1, SIZE, key="alive", facing="right")
    scene = _scene(duration=4000, motion="travel")
    boxes = []
    for ms in (700, 1900):
        renderer.still(scene, ms, setting)
        boxes.append(renderer.report.subject_boxes[-1])
    assert boxes[0] == boxes[1]


def test_walker_leans_ahead_and_rises_more_while_it_walks():
    image, masks = outlined()
    renderer = LayerRenderer(SubjectArt(image), size=(640, 360), fps=FPS, facing="right",
                             family="legs", masks=masks)
    setting = setting_for(Stage("garden", action="cross"), 1, (640, 360), key="alive",
                          facing="right")
    list(renderer.frames(_scene(duration=6000, motion="travel"), setting))
    assert renderer.report.walked_px > 40
    assert renderer.report.outside_frame == 0
    tops = [box[1] for box in renderer.report.subject_boxes]
    assert max(tops) - min(tops) >= 2
