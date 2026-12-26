"""Motion through the scene renderer and journey paths."""

from dataclasses import replace

import pytest
from PIL import Image, ImageDraw
from test_layer_renderer import _art, _scene

from sketch2life.domain.layer_stage import Stage
from sketch2life.infrastructure.story_video.layers.core.setting import setting_for
from sketch2life.infrastructure.story_video.layers.families.vehicle.mover import VehicleMover
from sketch2life.infrastructure.story_video.layers.families.walker.journey import _walk_progress
from sketch2life.infrastructure.story_video.layers.scene.renderer import LayerRenderer

SIZE = (320, 180)


def _staged(family, place, motion, *, action="stay", **options):
    renderer = LayerRenderer(_art(), family=family, size=SIZE, fps=12, **options)
    setting = setting_for(Stage(place, action=action), 1, SIZE, key="motion")
    scene = renderer._prepare_motion(_scene(duration=4_000, motion=motion), setting, None)
    return renderer, scene, setting


@pytest.mark.parametrize(("family", "place", "motion"), [
    ("person", "garden", "rest"),
    ("wheels", "road", "rest"),
    ("swim", "water", "rest"),
    ("wings", "garden", "rest"),
])
def test_idle_changes_the_subject_on_each_second(family, place, motion):
    renderer, scene, _ = _staged(family, place, motion, bird=family == "wings")
    for start in (500, 1500, 2500):
        poses = [renderer._pose(scene, ms, 1)[0].tobytes()
                 for ms in range(start, start + 1000, 125)]
        assert len(set(poses)) > 1


def test_airplane_banks_in_flight_and_keeps_its_runway_contact():
    renderer, scene, _ = _staged("wings", "sky", "float")
    renderer.taxis = True
    renderer._pose(scene, 600, 1)
    assert abs(renderer._part_angle) >= 2.5

    runway = setting_for(Stage("road", action="stay"), 1, SIZE, key="motion")
    scene = renderer._prepare_motion(_scene(duration=4_000, motion="rest"), runway, None)
    layer, _, y, _ = renderer._pose(scene, 600, 1)
    assert renderer._part_angle == 0
    assert y + layer.getbbox()[3] == pytest.approx(runway.backdrop.ground_y * SIZE[1], abs=1)
    assert renderer._pose(scene, 1100, 1)[0].tobytes() != layer.tobytes()


def test_walker_progress_and_pace_stop_together():
    start, end, length = 0.35, 0.8, 4000
    assert _walk_progress(0.2, start, end, length) == (0.0, 0.0)
    assert _walk_progress(0.9, start, end, length) == (1.0, 0.0)
    for at in (0.39, 0.58, 0.76):
        progress, pace = _walk_progress(at, start, end, length)
        later, _ = _walk_progress(at + 1e-6, start, end, length)
        assert (later - progress) / 1e-6 == pytest.approx(pace / (end - start - 0.0875), rel=1e-4)


def test_placed_house_limits_walker_height_without_raising_its_feet():
    renderer = LayerRenderer(_art(), family="person", size=SIZE, fps=12)
    stage = Stage("garden", action="stay", things=("house",))
    setting = setting_for(stage, 1, SIZE, key="motion")
    renderer.still(_scene(duration=4000, motion="rest"), 1500, setting)
    _, top, _, bottom = renderer.report.subject_boxes[-1]
    # A small far house sizes the walker only down to the floor share of the picture.
    assert bottom - top == pytest.approx(0.4 * SIZE[1], abs=2)
    assert bottom == pytest.approx(setting.backdrop.ground_y * SIZE[1], abs=1)


def test_fish_wave_swings_farther_when_swimming():
    renderer, _, _ = _staged("swim", "water", "float", facing="right")
    fish = Image.new("RGBA", renderer._subject.size, "orange")
    quiet = renderer._swum(fish, 0.3, 0.0, 1.0)
    active = renderer._swum(fish, 0.3, 1.0, 1.0)
    assert quiet.height > fish.height
    assert active.height > quiet.height


def test_ride_wheels_turn_at_their_own_radius_without_raising_the_axles():
    side = Image.new("RGBA", (100, 60))
    draw = ImageDraw.Draw(side)
    draw.rectangle((10, 10, 90, 30), fill="red")
    draw.ellipse((13, 33, 37, 57), fill="black")
    draw.ellipse((66, 39, 84, 57), fill="black")
    draw.rectangle((24, 35, 26, 38), fill="white")
    draw.rectangle((74, 41, 76, 44), fill="white")
    mover = VehicleMover(side, [(25, 45, 12), (75, 48, 9)], lamps=False)
    frames = [Image.new("RGBA", (350, 200)) for _ in range(2)]
    mover.draw(frames[0], 175, 160)
    mover.draw(frames[1], 175, 160, travelled=mover.wheel_radius * 1.57)
    for x in (110, 240):
        area = (x - 15, 102, x + 15, 161)
        assert frames[0].crop(area).tobytes() != frames[1].crop(area).tobytes()
    assert frames[0].getbbox()[3] == frames[1].getbbox()[3]


def test_staged_scenery_holds_while_the_walker_waits_and_after_it_stops():
    renderer, scene, setting = _staged("person", "garden", "travel", action="cross")
    setting = replace(setting, travel=((1000, 2500, "walk"),))
    scene = renderer._prepare_motion(scene, setting, None)

    def offset(ms):
        return setting.shift(renderer._scenery_progress(scene, ms))

    assert offset(0) == offset(900)
    assert offset(1200) != offset(2200)
    assert offset(2600) == offset(3800)
