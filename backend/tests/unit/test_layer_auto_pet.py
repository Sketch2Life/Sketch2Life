"""A dog's or a cat's skeleton read off its own silhouette and the soft bend that poses it
(``auto_pet``), on a synthetic side-view dog with an upright, curled tail."""

from __future__ import annotations

import numpy as np
from PIL import Image, ImageDraw

from sketch2life.infrastructure.story_video.layers.families.quadruped.auto_pet import (
    AutoPetRig,
    build,
    fit_pet,
)

_FUR = (150, 100, 60, 255)
_INK = (30, 30, 30, 255)


def _dog(facing_left: bool = True) -> Image.Image:
    """A side-view dog: body, a head out in front above the shoulders, four legs and a thin tail
    that rises and curls from the rump, drawn on a transparent picture."""

    picture = Image.new("RGBA", (520, 380), (0, 0, 0, 0))
    draw = ImageDraw.Draw(picture)
    draw.ellipse((120, 140, 420, 260), fill=_FUR, outline=_INK, width=4)  # body
    draw.ellipse((40, 60, 190, 190), fill=_FUR, outline=_INK, width=4)  # head
    draw.polygon([(150, 150), (200, 120), (220, 190)], fill=_FUR)  # neck
    for left in (140, 190, 340, 385):  # legs
        draw.rectangle((left, 220, left + 30, 360), fill=_FUR, outline=_INK, width=3)
    draw.line([(410, 180), (450, 140), (470, 90), (460, 50)], fill=_FUR, width=14)  # tail
    return picture if facing_left else picture.transpose(Image.Transpose.FLIP_LEFT_RIGHT)


def test_fit_finds_legs_head_in_front_and_tail_along_its_length() -> None:
    joints = fit_pet(_dog())

    assert joints is not None
    feet = [joints[f"leg{index}"][-1][0] for index in range(4)]
    assert feet == sorted(feet)
    assert joints["facing"][0][0] == -1.0
    neck, _centre, tip = joints["head"]
    assert tip[0] < 70 and tip[0] < neck[0]  # the muzzle, out at the front
    tail = joints["tail"]
    assert len(tail) == 5
    assert tail[0][1] > tail[-1][1] + 60  # it rises from the rump to its tip
    assert tail[-1][1] < 80


def test_fit_reads_a_pet_facing_the_other_way() -> None:
    joints = fit_pet(_dog(facing_left=False))

    assert joints is not None
    assert joints["facing"][0][0] == 1.0
    assert joints["head"][2][0] > 450


def test_fit_gives_none_for_a_blob_without_legs() -> None:
    picture = Image.new("RGBA", (300, 200), (0, 0, 0, 0))
    ImageDraw.Draw(picture).ellipse((20, 20, 280, 180), fill=_FUR)

    assert fit_pet(picture) is None


def _alpha(frame: Image.Image) -> np.ndarray:
    return np.asarray(frame.getchannel("A")) > 40


def _posed(rig: AutoPetRig, told: dict[str, float], seconds: float = 3.0,
           travel: float = 0.0, walk: float = 0.0) -> np.ndarray:
    rig._eased_at = None
    rig.told = told
    rig._ease(seconds - 2.0)  # long enough for the told movement to settle
    return _alpha(rig.posed(seconds, travel, walk))


def test_sniffing_lowers_the_muzzle_and_calling_lifts_it() -> None:
    rig = build(_dog())
    assert rig is not None
    margin = rig.skin.margin
    front = slice(margin, margin + 70)  # the columns of the muzzle

    def muzzle_rows(mask: np.ndarray) -> float:
        ys = np.nonzero(mask[:, front])[0]
        return float(ys.mean())

    rest = muzzle_rows(_posed(rig, {}))
    assert muzzle_rows(_posed(rig, {"nose_down": 1.0})) > rest + 8
    assert muzzle_rows(_posed(rig, {"call": 1.0})) < rest - 4
    # its nose put to the ground goes lower than its head does to drink
    assert (muzzle_rows(_posed(rig, {"nose_down": 1.0}))
            > muzzle_rows(_posed(rig, {"drink": 1.0})) + 4)


def test_wagging_swings_the_tail_and_leaves_the_body() -> None:
    rig = build(_dog())
    assert rig is not None
    a = _posed(rig, {"wag": 1.0}, seconds=3.0)
    b = _posed(rig, {"wag": 1.0}, seconds=3.0 + 0.5 / 3.2)  # half a wag later
    margin = rig.skin.margin
    tail = (slice(margin, margin + 130), slice(margin + 420, a.shape[1]))
    body = (slice(margin + 170, margin + 230), slice(margin + 220, margin + 330))
    assert (a[tail] != b[tail]).sum() > 300
    assert (a[body] != b[body]).sum() == 0


def test_walking_moves_the_legs_and_keeps_the_feet_on_the_floor() -> None:
    rig = build(_dog())
    assert rig is not None
    one = _posed(rig, {}, travel=0.2 * rig._cycle, walk=1.0)
    two = _posed(rig, {}, travel=0.7 * rig._cycle, walk=1.0)
    margin = rig.skin.margin
    legs = (slice(margin + 270, margin + 360), slice(None))
    assert (one[legs] != two[legs]).sum() > 500
    floor = margin + 360
    for mask in (one, two):
        lowest = int(np.flatnonzero(mask.any(axis=1)).max())
        assert abs(lowest - floor) <= 4


def test_the_nose_spot_is_on_the_muzzle_and_follows_the_head() -> None:
    rig = build(_dog())
    assert rig is not None
    _posed(rig, {})
    assert rig.nose_spot is not None
    across, down = rig.nose_spot
    assert across < 0.15 and 0.1 < down < 0.5, "at the front of the face, not on the forehead"
    _posed(rig, {"nose_down": 1.0})
    assert rig.nose_spot[1] > down + 0.05, "it goes down with the head"


def test_the_nose_spot_reads_the_same_for_a_pet_facing_the_other_way() -> None:
    spots = []
    for facing_left in (True, False):
        rig = build(_dog(facing_left))
        assert rig is not None
        _posed(rig, {})
        assert rig.nose_spot is not None
        spots.append(rig.nose_spot)
    assert np.allclose(spots[0], spots[1], atol=0.05), "told as if it faced left"
