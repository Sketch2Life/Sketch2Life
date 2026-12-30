"""An elephant's raised trunk and spread ears swing out of one drawing, with no jump on the way."""

from __future__ import annotations

import numpy as np
from PIL import Image, ImageDraw

from sketch2life.infrastructure.story_video.layers.families.walker import mover

INK = (120, 120, 120, 255)


def _elephant(trunk_up: bool = False) -> Image.Image:
    """A plain elephant that looks left, its trunk held up in front of it or its ears spread."""

    picture = Image.new("RGBA", (640, 400), (0, 0, 0, 0))
    draw = ImageDraw.Draw(picture)
    draw.ellipse((210, 60, 600, 300), fill=INK)
    for x in (260, 330, 480, 550):
        draw.rectangle((x, 250, x + 40, 380), fill=INK)
    draw.ellipse((130, 70, 280, 230), fill=INK)
    if trunk_up:
        way = [(40, 60), (45, 120), (65, 170), (105, 195), (170, 190)]
        draw.line(way, fill=INK, width=36, joint="curve")
        for x, y in way:
            draw.ellipse((x - 18, y - 18, x + 18, y + 18), fill=INK)
    return picture


def test_a_raised_trunk_comes_down_in_small_ways() -> None:
    drawn = _elephant(trunk_up=True)
    ends = [mover._trunk_spot(drawn, up / 20) for up in range(21)]
    assert all(end is not None for end in ends)
    line = np.array(ends, dtype=float)
    assert line[0, 1] > line[-1, 1] + 100  # hanging, its end is far below where it was drawn
    ways = np.hypot(*np.diff(line, axis=0).T)
    assert ways.max() < 40  # ... and it gets there bit by bit


def test_a_trunk_that_is_up_is_the_drawing_itself() -> None:
    drawn = _elephant(trunk_up=True)
    assert mover._trunk_swung(drawn, 1.0) is drawn
    half = mover._trunk_swung(drawn, 0.5)
    assert np.asarray(half.getchannel("A")).any()
    assert half.tobytes() != drawn.tobytes()


def test_a_figure_with_no_raised_trunk_has_none_to_swing() -> None:
    drawn = _elephant()
    assert mover._trunk_spot(drawn, 0.5) is None
    assert mover._trunk_swung(drawn, 0.5) is drawn


def test_ears_fold_in_step_by_step_and_leave_the_body_alone() -> None:
    drawn = _elephant()
    ImageDraw.Draw(drawn).rectangle((300, 100, 360, 180), fill=(30, 30, 30, 255))
    shown = [np.asarray(mover._ears_swung(drawn, mover._FOLDED_EARS, open_ / 10), np.float32)
             for open_ in range(11)]
    assert mover._ears_swung(drawn, mover._FOLDED_EARS, 1.0) is drawn
    whole = np.abs(shown[0] - shown[-1]).mean()
    steps = [np.abs(one - other).mean() for one, other in zip(shown, shown[1:], strict=False)]
    assert whole > 0
    assert max(steps) < 0.6 * whole
    assert np.allclose(shown[0][:, 540:], shown[-1][:, 540:], atol=2)


def test_a_drawing_without_a_far_ear_keeps_its_two_pictures() -> None:
    plain = Image.new("RGBA", (640, 400), (0, 0, 0, 0))
    ImageDraw.Draw(plain).ellipse((60, 60, 600, 360), fill=INK)  # nothing stands out in front
    assert mover._spread_ears(plain) is None
