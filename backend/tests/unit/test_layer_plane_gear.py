"""The plane's gear laid under its own body, its path along the runway and sky, its wing pins."""

from types import SimpleNamespace

import numpy as np
from PIL import Image, ImageDraw

from sketch2life.domain.layer_scene import LayerScene
from sketch2life.infrastructure.story_video.layers.families.vehicle import gear_overlay
from sketch2life.infrastructure.story_video.layers.families.vehicle.wing_boxes import wing_boxes
from sketch2life.infrastructure.story_video.layers.scene.route import _plane_x, plane_tilt


def _figure() -> Image.Image:
    art = Image.new("RGBA", (300, 160))
    ink = ImageDraw.Draw(art)
    ink.ellipse((10, 20, 290, 90), fill=(60, 130, 200, 255))  # the body, crayon blue
    for x in (90, 210):  # two struts with a dark tyre each
        ink.rectangle((x - 3, 90, x + 3, 125), fill=(150, 150, 150, 255))
        ink.ellipse((x - 16, 120, x + 16, 152), fill=(25, 25, 25, 255))
    return art


def _model() -> Image.Image:
    art = Image.new("RGBA", (300, 160))
    ImageDraw.Draw(art).ellipse((10, 20, 290, 90), fill=(70, 140, 210, 255))
    return art


def test_the_gear_is_cut_out_of_the_figure_as_wheels_and_struts_only():
    found = gear_overlay.gear_of(_figure())
    assert found is not None
    gear, _off_x, off_y = found
    colour = np.asarray(gear)
    solid = colour[..., 3] > 0
    blue = (colour[..., 2] > 150) & (colour[..., 0] < 100) & solid
    assert not blue.any()  # none of the body's blue is carried over
    assert off_y >= 60 and gear.height < 100


def test_the_plane_keeps_its_own_body_and_only_the_gear_comes_and_goes():
    model = _model()
    plain = model.copy()
    down = gear_overlay.with_gear(plain, model, _figure(), 1.0)
    up = gear_overlay.with_gear(plain, model, _figure(), 0.0)
    assert up is plain  # gear gone: not a pixel changed, so no second body to ghost
    bottom = np.asarray(down)[..., 3][100:].sum()
    assert bottom > 0  # wheels show below the body when it is on the runway
    body = np.asarray(plain)[..., 3] > 0
    margin = (down.width - plain.width) // 2  # the picture grows round the plane for the gear
    again = np.asarray(down)[margin: margin + plain.height, margin: margin + plain.width]
    # The body's pixels are the plane's own wherever the body is drawn.
    assert (again[..., :3][body & (np.asarray(plain)[..., 3] == 255)]
            == np.asarray(plain)[..., :3][body & (np.asarray(plain)[..., 3] == 255)]).all()


def _plane(altitude: float, facing: str = "left") -> SimpleNamespace:
    return SimpleNamespace(
        _facing=facing, _last_ms=lambda _scene: 5_000.0, _altitude=lambda _scene, _ms: altitude)


def _scene(first: bool = False) -> LayerScene:
    return LayerScene(5_000, "rest", "none", (), is_last=False, reveal=first)


def test_a_plane_rolls_on_the_runway_before_it_lifts():
    plane, scene = _plane(0.0), _scene()
    start = _plane_x(plane, scene, 0.0, "rise")
    lift_off = _plane_x(plane, scene, 0.3 * 5_000, "rise")
    away = _plane_x(plane, scene, 5_000.0, "rise")
    assert start > lift_off  # facing left: it moves left, along the runway
    assert abs(start - lift_off) > 0.12  # it covers real ground before the wheels leave it
    assert lift_off > away


def test_a_plane_in_the_sky_crosses_the_picture_and_banks():
    plane, scene = _plane(1.0), _scene()
    early, late = _plane_x(plane, scene, 0.0, "stay"), _plane_x(plane, scene, 5_000.0, "stay")
    assert abs(late - early) > 0.05
    tilts = {round(plane_tilt(plane, scene, ms, "stay"), 1) for ms in range(0, 5_000, 500)}
    assert max(tilts) - min(tilts) > 4  # it banks, it does not hang level


def test_a_parked_plane_stays_in_the_middle():
    assert _plane_x(_plane(0.0), _scene(), 2_000.0, "stay") == 0.5


def test_the_first_wing_pin_is_on_the_near_wing_and_the_second_on_the_far_one():
    art = Image.new("RGBA", (440, 210))
    ink = ImageDraw.Draw(art)
    ink.rectangle((10, 80, 430, 140), fill=(60, 130, 200, 255))  # the fuselage
    ink.rectangle((150, 40, 230, 80), fill=(60, 130, 200, 255))  # the far wing's bump
    ink.rectangle((380, 10, 420, 80), fill=(60, 130, 200, 255))  # the tail fin
    ink.rectangle((230, 140, 290, 200), fill=(60, 130, 200, 255))  # the near wing
    at = {"nose": (10.0, 110.0), "tail_end": (430.0, 100.0),
          "wing_root": (230.0, 140.0), "wing_tip": (290.0, 200.0)}
    near, far = wing_boxes(art, at)
    assert near[1] > 0.55 and near[3] >= 0.95  # low on the picture
    assert far[3] <= 0.4 and 0.3 < far[0] < far[2] < 0.6  # up above the fuselage, not the fin
    assert wing_boxes(art, None) == ()


def test_a_boat_that_sails_reads_only_fields_a_scene_has():
    from sketch2life.infrastructure.story_video.layers.scene.route import _sail_x

    boat = SimpleNamespace(_at_dock=False, _last_ms=lambda _scene: 5_000.0)
    setting = SimpleNamespace(mirrored=False, stage=SimpleNamespace(action="go_to"))
    sails = _sail_x(boat, _scene(), 1_000.0, setting)
    assert sails != 0.5  # a boat sent across moves ...
    first = SimpleNamespace(_at_dock=False, _last_ms=lambda _scene: 5_000.0)
    assert _sail_x(first, _scene(True), 1_000.0, setting) == 0.5  # ... but not in its first scene
