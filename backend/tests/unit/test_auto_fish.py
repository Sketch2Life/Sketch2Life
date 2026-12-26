"""The fish's skeleton is read off its own silhouette, and the posed frames really move."""

from __future__ import annotations

import numpy as np
from PIL import Image, ImageDraw

from sketch2life.infrastructure.story_video.layers.families.swimmer import auto_fish, auto_rig


def _fish(head_left: bool = True) -> Image.Image:
    """Oval body, neck, forked tail fin, a dorsal and a belly fin, on a transparent ground."""

    pic = Image.new("RGBA", (600, 360), (0, 0, 0, 0))
    d = ImageDraw.Draw(pic)
    orange = (240, 120, 20, 255)
    d.ellipse((20, 100, 400, 280), fill=orange)  # body, centre y 190, half depth 90
    d.polygon([(150, 110), (260, 110), (240, 20)], fill=orange)  # dorsal fin
    d.polygon([(180, 270), (260, 270), (240, 345)], fill=orange)  # belly fin
    d.rectangle((395, 175, 440, 205), fill=orange)  # neck
    d.polygon([(435, 190), (580, 80), (580, 300)], fill=orange)  # tail fin
    return pic if head_left else pic.transpose(Image.Transpose.FLIP_LEFT_RIGHT)


def test_fit_finds_head_tail_and_fins() -> None:
    joints = auto_rig.fit_fish(_fish())
    assert joints is not None
    assert joints["head"] == "left"
    mouth, root, tip = joints["mouth"], joints["root"], joints["tip"]
    assert mouth[0] < 30 and 150 < mouth[1] < 230  # type: ignore[index]
    assert 380 < root[0] < 450  # type: ignore[index]
    assert tip[0] > 560  # type: ignore[index]
    assert joints["dorsal"] is not None and joints["dorsal"][1][1] < 60  # type: ignore[index]
    assert joints["pectoral"] is not None and joints["pectoral"][1][1] > 310  # type: ignore[index]


def test_fit_reads_the_head_side_from_the_silhouette() -> None:
    joints = auto_rig.fit_fish(_fish(head_left=False))
    assert joints is not None and joints["head"] == "right"


def test_no_fish_in_a_blob_or_nothing() -> None:
    assert auto_rig.fit_fish(Image.new("RGBA", (200, 200))) is None
    square = Image.new("RGBA", (200, 200), (0, 0, 0, 0))
    ImageDraw.Draw(square).rectangle((50, 50, 150, 150), fill=(9, 9, 9, 255))
    assert auto_rig.fit_fish(square) is None


def test_frames_differ_in_time_and_keep_the_head_still() -> None:
    rig = auto_fish.build(_fish())
    assert rig is not None
    a, b = rig.frame(0.0, 0.0), rig.frame(0.3, 0.0)
    margin = rig.skin.margin
    assert a.size == (600 + 2 * margin, 360 + 2 * margin)
    assert np.abs(np.asarray(a, int) - np.asarray(b, int)).sum() > 0
    # the tail end moves sideways more than the head does
    def centre(img: Image.Image, x0: int, x1: int) -> float:
        alpha = np.asarray(img.getchannel("A"))[:, x0 + margin:x1 + margin] > 128
        return float(np.nonzero(alpha)[0].mean())
    heads = [centre(rig.frame(t / 10, 0.0), 30, 90) for t in range(12)]
    tails = [centre(rig.frame(t / 10, 0.0), 520, 575) for t in range(12)]
    assert np.ptp(tails) > 3 * np.ptp(heads)


def test_swimming_never_freezes_without_distance() -> None:
    rig = auto_fish.build(_fish())
    assert rig is not None
    frames = [np.asarray(rig.frame(t * 0.2, 0.0)).astype(int) for t in range(4)]
    assert all(np.abs(x - y).sum() > 0 for x, y in zip(frames, frames[1:], strict=False))
