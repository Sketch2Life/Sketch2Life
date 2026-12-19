"""A crayon line drawing cut from the paper keeps its strokes and loses the paper it shut in."""

from __future__ import annotations

import numpy as np
from PIL import Image, ImageDraw

from sketch2life.infrastructure.story_video.layers.core.open_strokes import open_strokes

_PAPER = (206, 202, 204, 255)
_INK = (40, 36, 34, 255)


def _wheel_cut() -> Image.Image:
    """A wheel drawn as a ring and spokes, cut out with the paper inside it (and a speck)."""

    cut = Image.new("RGBA", (300, 300))
    draw = ImageDraw.Draw(cut)
    draw.ellipse((20, 20, 280, 280), fill=_PAPER)
    draw.ellipse((20, 20, 280, 280), outline=_INK, width=8)
    for end in ((150, 28), (150, 272), (28, 150), (272, 150)):
        draw.line([(150, 150), end], fill=_INK, width=4)
    draw.ellipse((41, 41, 44, 44), fill=(230, 150, 160, 255))  # a pink speck of paper noise
    return cut


def test_the_paper_inside_a_drawn_wheel_turns_see_through() -> None:
    alpha = np.asarray(open_strokes(_wheel_cut()))[..., 3] / 255
    assert alpha[90, 90] < 0.1 and alpha[200, 210] < 0.1  # the hollow between the spokes
    assert alpha[150, 24] > 0.9 and alpha[150, 276] > 0.9  # the tyre
    assert alpha[100, 150] > 0.9  # a spoke


def test_a_lone_speck_of_paper_noise_is_dropped() -> None:
    alpha = np.asarray(open_strokes(_wheel_cut()))[..., 3] / 255
    assert alpha[42, 42] < 0.1


def test_the_kept_stroke_loses_the_paper_mixed_into_its_fringe() -> None:
    cut = _wheel_cut()
    ImageDraw.Draw(cut).line([(60, 230), (120, 230)], fill=(120, 117, 118, 255), width=3)
    out = np.asarray(open_strokes(cut)).astype(int)
    fringe = out[230, 90]
    assert fringe[3] > 100 and fringe[:3].sum() < 3 * 120  # darker than the half-paper grey


def test_a_body_coloured_in_keeps_its_fill() -> None:
    body = Image.new("RGBA", (300, 300))
    draw = ImageDraw.Draw(body)
    draw.ellipse((20, 20, 280, 280), fill=(225, 220, 222, 255), outline=_INK, width=6)
    draw.ellipse((60, 60, 240, 240), fill=(214, 80, 60, 255))
    assert np.array_equal(np.asarray(open_strokes(body)), np.asarray(body))


def _engine_cut() -> Image.Image:
    """An engine drawn as a hatched box outline over two ring wheels, cut with its paper."""

    cut = Image.new("RGBA", (400, 300))
    draw = ImageDraw.Draw(cut)
    draw.rectangle((20, 20, 380, 280), fill=_PAPER)
    draw.rectangle((40, 30, 360, 190), outline=_INK, width=6)
    for x in range(60, 360, 40):
        draw.line([(x, 185), (x + 30, 35)], fill=_INK, width=3)
    for left in (70, 250):
        draw.ellipse((left, 190, left + 80, 270), outline=_INK, width=6)
    return cut


def test_a_solid_vehicle_keeps_its_body_shut_and_its_wheels_open() -> None:
    cut = _engine_cut()
    opened = np.asarray(open_strokes(cut))[..., 3] / 255
    shut = np.asarray(open_strokes(cut, solid=True))[..., 3] / 255
    assert opened[110, 95] < 0.1  # a frame one rides shows the street between its strokes
    assert shut[110, 95] > 0.9 and shut[60, 330] > 0.9  # a body: nothing shows through it
    assert shut[230, 110] < 0.1 and shut[230, 290] < 0.1  # ...but its wheels stay open
    assert shut[10, 10] < 0.1  # and the paper round it goes
