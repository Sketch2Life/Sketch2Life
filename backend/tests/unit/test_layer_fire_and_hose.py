"""A fire and the hose turned on it: the water comes down on the fire, the fire already burns in
the scene before the one that puts it out, and nobody walks up into it."""

from __future__ import annotations

import numpy as np
from PIL import Image

from sketch2life.infrastructure.story_video.layers.core.painted import (
    PaintedProp,
    ScenePictures,
    burning_before,
)
from sketch2life.infrastructure.story_video.layers.families.person import held
from sketch2life.infrastructure.story_video.layers.scene import renderer


def _water(front: Image.Image) -> np.ndarray:
    """Where the blue and white drops lie on the layer laid over the person."""

    pixels = np.asarray(front, np.int32)
    return (pixels[..., 3] > 120) & (pixels[..., 2] > 200) & (pixels[..., 2] >= pixels[..., 0])


def _hose(land: tuple[float, float] | None, forward: int = -1) -> Image.Image:
    grip = (420.0, 300.0) if forward < 0 else (380.0, 300.0)
    _behind, front = held.firehose(
        (800, 600), grip=grip, body=400.0, ground=500.0, forward=forward, height=300.0,
        seconds=0.37, land=land,
    )
    return front


def test_the_water_comes_down_on_the_fire_it_is_aimed_at() -> None:
    for forward, land in ((-1, (150.0, 480.0)), (1, (650.0, 480.0))):
        ys, xs = np.nonzero(_water(_hose(land, forward)))
        far = xs.min() if forward < 0 else xs.max()
        assert abs(far - land[0]) < 30, (forward, far)
        low = ys[np.abs(xs - land[0]) < 30]
        assert low.size and abs(low.max() - land[1]) < 30, (forward, low.max())


def test_water_aimed_at_nothing_ends_in_the_air_as_before() -> None:
    ys, _xs = np.nonzero(_water(_hose(None)))
    assert ys.max() < 400  # well above the ground at 500: the old short spray


def test_the_water_never_leaves_the_picture_for_a_far_fire() -> None:
    front = _hose((-400.0, 480.0))
    xs = np.nonzero(_water(front))[1]
    assert xs.size and xs.min() >= 0


def test_a_fire_burns_in_the_scene_before_at_the_same_place() -> None:
    fire = PaintedProp("small_fire", "left", "small", Image.new("RGBA", (8, 8)))
    hose = PaintedProp("hose_water", "right", "small", Image.new("RGBA", (8, 8)))
    scenes = [
        ScenePictures(place="fire_station"),
        ScenePictures(place="street_smoke"),
        ScenePictures(place="street_smoke", props=(fire, hose)),
        ScenePictures(place="fire_station"),
    ]
    told = burning_before(scenes)
    assert [prop.name for prop in told[1].props] == ["small_fire"]
    assert told[1].props[0] is fire
    assert told[0].props == () and told[3].props == ()
    assert told[2] is scenes[2]


def test_a_fire_is_not_carried_to_another_place() -> None:
    fire = PaintedProp("small_fire", "left", "small", Image.new("RGBA", (8, 8)))
    scenes = [ScenePictures(place="street"), ScenePictures(place="street_smoke", props=(fire,))]
    assert burning_before(scenes)[0].props == ()


def test_the_hose_is_aimed_at_the_foot_of_the_flames() -> None:
    prop = Image.new("RGBA", (100, 80))
    across, up = renderer._aim(prop, (200, 500), 700.0, 590.0)
    assert across == 250 - 700
    assert -40 < up < 0  # in the lower part of the fire, above the feet of the one who sprays


def test_no_water_comes_out_once_the_fire_is_out() -> None:
    _behind, front = held.firehose(
        (800, 600), grip=(420.0, 300.0), body=400.0, ground=500.0, forward=-1, height=300.0,
        seconds=0.37, land=(150.0, 480.0), water=False,
    )
    assert not _water(front).any()
    assert front.getchannel("A").getbbox() is not None  # the nozzle is still in the hand
