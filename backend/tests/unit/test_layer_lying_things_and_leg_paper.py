"""A four-legged walker goes round behind what lies on the ground, and the paper beside a leg
over a wide foot leaves the cut.
"""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np
from PIL import Image, ImageDraw

from sketch2life.infrastructure.story_video.layers.families.quadruped.ground import _legs_over
from sketch2life.infrastructure.story_video.layers.scene.renderer import (
    LayerRenderer,
    _upper_outline,
)

SIZE = (960, 540)


def _pond(wide: int = 300, tall: int = 60) -> Image.Image:
    prop = Image.new("RGBA", (wide, tall), (0, 0, 0, 0))
    ImageDraw.Draw(prop).ellipse((0, 0, wide - 1, tall - 1), fill=(120, 200, 230, 255))
    return prop


def _walker(feet: float, lying: dict[str, tuple[Image.Image, tuple[int, int]]], goal=None):
    return SimpleNamespace(
        _flat=lying, _feet_now=feet, size=SIZE, _lying_tops={},
        _setting=SimpleNamespace(
            stage=SimpleNamespace(goal=goal), in_the_way=frozenset(lying),
            gone_round=lambda: SimpleNamespace(name=goal) if goal else None,
        ),
        _feet_reach=lambda: 60.0, _limb_spans=(),
    )


def _moved(walker: SimpleNamespace, middle: int) -> float:
    layer = Image.new("RGBA", (200, 150), (0, 0, 0, 0))
    return LayerRenderer._round_lying(walker, layer, middle - 100)  # type: ignore[arg-type]


def test_the_upper_outline_of_a_lying_thing_is_evened_and_empty_where_nothing_is_drawn() -> None:
    prop = Image.new("RGBA", (200, 40), (0, 0, 0, 0))
    draw = ImageDraw.Draw(prop)
    draw.rectangle((20, 20, 179, 39), fill=(150, 90, 40, 255))
    draw.line((100, 2, 100, 20), fill=(150, 90, 40, 255), width=2)  # one twig sticks up

    tops = _upper_outline(prop, SIZE[0])

    assert tops is not None
    assert tops[5] == -1 and tops[195] == -1
    assert tops[100] <= 2
    assert tops[100 + 10] <= 2  # the twig is no step: the outline beside it is as high
    assert tops[30] == 20


def test_a_walker_passes_behind_a_lying_thing_and_never_stands_on_it() -> None:
    pond, at = _pond(), (300, 400)
    feet = 448.0  # its line runs through the lower part of the pond
    walker = _walker(feet, {"puddle": (pond, at)})

    far = _moved(walker, 900)
    beside = [_moved(walker, x) for x in range(150, 760, 10)]

    assert far == 0.0
    assert all(move <= 0.0 for move in beside)  # it only ever goes up the picture
    tops = _upper_outline(pond, SIZE[0])
    assert tops is not None
    for x, move in zip(range(150, 760, 10), beside, strict=True):
        for column in range(max(x - 60, at[0]), min(x + 60, at[0] + pond.width)):
            assert feet + move < at[1] + tops[column - at[0]]  # its feet are above the water
    # It comes up and goes down along a slope, never at once.
    steps = [abs(a - b) for a, b in zip(beside, beside[1:], strict=False)]
    assert max(steps) <= 0.45 * 10 + 1e-6


def test_at_the_thing_it_came_to_it_stands_nearer_than_at_one_it_passes() -> None:
    pond, at = _pond(), (300, 400)
    passing = _moved(_walker(448.0, {"puddle": (pond, at)}), 450)
    arrived = _moved(_walker(448.0, {"puddle": (pond, at)}, goal="puddle"), 450)

    assert passing < arrived < 0.0


def test_paper_beside_a_leg_over_a_wide_foot_is_no_leg() -> None:
    lines = np.zeros((100, 60), dtype=bool)
    lines[:80, 20] = lines[:80, 30] = True  # the leg's two lines
    lines[80:, 10:50] = True  # a foot wider than its leg
    feet = np.zeros(60, dtype=bool)
    feet[10:50] = True

    over = _legs_over(feet, lines, grain=3)

    assert over[40, 20:31].all()  # the paper between the leg's own lines is the leg
    assert not over[40, 12:17].any() and not over[40, 35:48].any()  # beside it: not the leg
    assert over[90, 10:50].all()  # the foot itself
    assert not over[:, :10].any() and not over[:, 50:].any()


def test_stepping_round_a_thing_is_travel_at_a_walk() -> None:
    from sketch2life.infrastructure.story_video.layers.scene.verbs import goes_round, pace_of

    assert pace_of("Bông bước vòng qua cành khô.") == "walk"
    assert goes_round("Bông bước vòng qua cành khô.")
