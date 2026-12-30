"""A walking bird's planted foot stays on its ground point while the body goes over it."""

from __future__ import annotations

import numpy as np

from sketch2life.infrastructure.story_video.layers.families.bird import auto_bird


class _Legs:
    """Only what the gait of a bird needs: the length of its legs."""

    _gait = auto_bird.AutoBirdRig._gait

    def __init__(self, leg: float = 100.0) -> None:
        self._leg_length = leg
        self._reach = auto_bird._REACH * leg
        self._cycle = 2 * self._reach / auto_bird._DUTY
        self._turns: float | None = 0.0
        self._stride = 1.0
        self._settling = 0.0


def _planted_drift(stride: float, step: float) -> float:
    """The most a planted foot moves over the ground from frame to frame, in pixels."""

    legs = _Legs()
    legs._stride = stride
    worst, before, gone = 0.0, None, 0.0
    for _ in range(240):
        feet = legs._gait(gone, 1.0)
        if before is not None:
            for (x0, lift0), (x1, lift1) in zip(before, feet, strict=True):
                if lift0 == 0.0 and lift1 == 0.0:  # on the ground in both frames
                    # under the body a foot goes back by the way the body went forward
                    worst = max(worst, abs(abs(x1 - x0) - step))
        before = feet
        gone += step
        legs._turns += step / (legs._cycle * legs._stride)
    return worst


def test_a_planted_foot_does_not_slide_at_a_walk():
    assert _planted_drift(1.0, 3.0) < 0.01


def test_a_planted_foot_does_not_slide_when_it_strides_longer_to_go_faster():
    assert _planted_drift(2.0, 9.0) < 0.01


def test_a_swinging_foot_is_lifted_off_the_ground():
    legs = _Legs()
    lifts = []
    for i in range(200):
        legs._turns = i / 200
        lifts.append(max(lift for _x, lift in legs._gait(0.0, 1.0)))
    assert np.max(lifts) > 0.08 * legs._leg_length
