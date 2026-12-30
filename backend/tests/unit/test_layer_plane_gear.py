"""The plane's gear laid under its own body, its path along the runway and sky, its wing pins."""

from types import SimpleNamespace

import numpy as np
from PIL import Image, ImageDraw

from sketch2life.domain.layer_scene import LayerScene
from sketch2life.infrastructure.story_video.layers.families.vehicle import gear_overlay
from sketch2life.infrastructure.story_video.layers.families.vehicle.airplane import (
    LAND_LEAST_MS,
    PARK_LEAST_MS,
    T_MARK,
    parks_at,
    stands_parked,
)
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
        _facing=facing, _last_ms=lambda _scene: 5_000.0, _altitude=lambda _scene, _ms: altitude,
        _start_at=None)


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


def test_each_wheel_stands_where_the_drawing_sheet_has_it():
    model = _model()
    down = np.asarray(gear_overlay.with_gear(model.copy(), model, _figure(), 1.0))
    margin = (down.shape[1] - model.width) // 2
    dark = (down[..., :3].sum(axis=2) < 200) & (down[..., 3] > 200)  # the tyres
    columns = np.flatnonzero(dark[100:].any(axis=0)) - margin
    assert abs(columns[columns < 150].mean() - 90) < 6
    assert abs(columns[columns >= 150].mean() - 210) < 6
    assert abs(gear_overlay.nose_wheel_at(model, _figure()) - (90 - 10) / 280) < 0.03


def test_a_plane_that_only_stands_is_on_the_apron_and_one_that_rolls_or_flies_is_not():
    assert stands_parked("đây là chiếc máy bay. hôm nay, máy bay muốn bay đi thật xa.", "stay")
    assert stands_parked("máy bay đỗ ở sân bay để người lên xuống.", None)
    assert not stands_parked("máy bay có bánh xe để chạy trên đường băng.", "stay")
    assert not stands_parked("máy bay cất cánh bay lên trời.", "rise")
    assert not stands_parked("cuối cùng, máy bay hạ cánh nhẹ nhàng.", "descend")


def test_a_landing_goes_on_to_the_apron_where_the_words_park_the_plane():
    clauses = [(0, "Cuối cùng, máy bay hạ cánh nhẹ nhàng."),
               (3_400, "Sau đó, máy bay đỗ ở sân bay để người lên xuống.")]
    assert parks_at(clauses, 8_000, people=True) == 3_400
    assert parks_at(clauses[:1], 8_000, people=False) is None  # it ends on the runway
    assert parks_at(clauses[:1], 8_000, people=True) == 4_000  # people, no clause: the half
    # Neither the landing nor the apron is cut short.
    assert parks_at([(0, "máy bay hạ cánh."), (500, "rồi đỗ ở sân bay.")], 8_000,
                    people=False) == LAND_LEAST_MS
    assert parks_at([(0, "máy bay hạ cánh."), (7_500, "rồi đỗ ở sân bay.")], 8_000,
                    people=False) == 8_000 - PARK_LEAST_MS


def _on_the_apron(gate: tuple[float, None, None] | None = None) -> SimpleNamespace:
    return SimpleNamespace(
        _start_at=None,
        _facing="left", _last_ms=lambda _scene: 8_000.0, _altitude=lambda _scene, _ms: 0.0,
        _subject=_model(), gear_figures=(_figure(), _figure(), _figure()), size=(1280, 720),
        _parked=gate is None, _gate=gate)


def _nose_wheel(plane: SimpleNamespace, x: float) -> float:
    """Where on the picture (0-1) the plane's nose wheel is when its middle is at ``x``."""

    bounds = plane._subject.getchannel("A").getbbox()
    at = gear_overlay.nose_wheel_at(plane._subject, plane.gear_figures[0])
    wheel = bounds[0] + at * (bounds[2] - bounds[0]) - plane._subject.width / 2
    return x + wheel / plane.size[0]


def test_a_plane_on_the_apron_stands_with_its_nose_wheel_on_the_stop_mark():
    plane = _on_the_apron()
    scene = LayerScene(8_000, "rest", "none", (), is_last=True, reveal=False)
    assert abs(_nose_wheel(plane, _plane_x(plane, scene, 3_000.0, "stay")) - T_MARK) < 0.005


def test_a_plane_that_lands_rolls_off_the_runway_and_in_to_its_stop_mark():
    plane = _on_the_apron((3_400.0, None, None))
    scene = LayerScene(8_000, "rest", "none", (), is_last=True, reveal=False)
    down = [_plane_x(plane, scene, ms, "descend") for ms in (0.0, 1_700.0, 3_390.0)]
    assert down[0] > down[1] > down[2]  # facing left: it comes down and rolls on leftward
    arrives = [_plane_x(plane, scene, ms, "descend") for ms in (3_400.0, 4_000.0, 5_200.0, 7_900.0)]
    assert arrives[0] > arrives[1] > arrives[2] == arrives[3]  # in from the right, then it stands
    assert abs(_nose_wheel(plane, arrives[3]) - T_MARK) < 0.005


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

    boat = SimpleNamespace(
        _at_dock=False, _last_ms=lambda _scene: 5_000.0, _scene_count=5, text_scene=2,
    )
    setting = SimpleNamespace(mirrored=False, stage=SimpleNamespace(action="go_to"))
    sails = _sail_x(boat, _scene(), 1_000.0, setting)
    assert sails != 0.5  # a boat on the lake sails ...
    alone = SimpleNamespace(_at_dock=False, _last_ms=lambda _scene: 5_000.0)
    assert _sail_x(alone, _scene(True), 1_000.0, setting) == 0.5  # ... a lone scene floats
