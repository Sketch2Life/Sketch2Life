"""A told flap shows both wings rising over the automatic chicken's back, feet on the ground."""

from __future__ import annotations

import numpy as np
from PIL import Image, ImageDraw

from sketch2life.infrastructure.story_video.layers.families.bird import auto_bird


def _chicken() -> Image.Image:
    im = Image.new("RGBA", (500, 520), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    body = (235, 170, 100, 255)
    d.ellipse((120, 230, 360, 400), fill=body)
    d.polygon([(130, 250), (170, 250), (190, 140), (140, 140)], fill=body)
    d.ellipse((120, 90, 200, 160), fill=body)
    d.polygon([(125, 115), (70, 125), (125, 135)], fill=(240, 200, 30, 255))
    d.ellipse((150, 70, 190, 95), fill=(200, 40, 60, 255))
    for k in range(6):
        d.line([(350, 260), (400 + 10 * k, 180 + 25 * k)], fill=(200, 40, 60, 255), width=3)
    for k in range(5):
        d.line([(180 + 8 * k, 290), (300 + 4 * k, 330 + 6 * k)], fill=(200, 40, 60, 255), width=4)
    for x in (210, 270):
        d.line([(x, 395), (x - 5, 480)], fill=(225, 110, 40, 255), width=8)
        d.line([(x - 5, 480), (x - 40, 500)], fill=(225, 110, 40, 255), width=6)
        d.line([(x - 5, 480), (x + 10, 500)], fill=(225, 110, 40, 255), width=6)
    return im


def _top_over(frame: Image.Image, x0: int, x1: int) -> int:
    alpha = np.asarray(frame.getchannel("A"))[:, x0:x1] > 40
    rows = np.nonzero(alpha.any(axis=1))[0]
    return int(rows[0])


def _lowest(frame: Image.Image) -> int:
    bbox = frame.getchannel("A").point(lambda v: 255 if v > 40 else 0).getbbox()
    assert bbox is not None
    return bbox[3]


def test_a_told_flap_lifts_wings_over_the_back_and_keeps_the_feet_down() -> None:
    rig = auto_bird.build(_chicken())
    assert rig is not None
    margin = rig.skin.margin
    # the back, behind the neck: from the middle of the torso to before the tail
    x0, x1 = margin + 230, margin + 330
    rest = rig.posed(1.0, 0.0, 0.0)
    rig.told = {"flap": 1.0}
    top_of_beat = 1.0 + 0.5 / auto_bird._FLAP_HZ
    up = rig.posed(top_of_beat, 0.0, 0.0)
    assert _top_over(up, x0, x1) < _top_over(rest, x0, x1) - 15
    assert abs(_lowest(up) - _lowest(rest)) <= 3


def test_the_wings_beat_down_and_up_again() -> None:
    rig = auto_bird.build(_chicken())
    assert rig is not None
    margin = rig.skin.margin
    x0, x1 = margin + 230, margin + 330
    rig.told = {"flap": 1.0}
    rig.posed(1.0, 0.0, 0.0)
    period = 1.0 / auto_bird._FLAP_HZ
    high = _top_over(rig.posed(1.0 + 0.5 * period, 0.0, 0.0), x0, x1)
    low = _top_over(rig.posed(1.0 + period, 0.0, 0.0), x0, x1)
    assert high < low - 5
