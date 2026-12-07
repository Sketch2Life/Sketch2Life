"""FEAT-099 S7: which drawn parts may move, and the steps of a walk that never slides a foot."""

from __future__ import annotations

import math

import pytest

from sketch2life.domain.layer_profiles import rig_family_for_subject
from sketch2life.domain.layer_rig import (
    SWING_LIMIT,
    body_boxes,
    facing_of,
    merge_boxes,
    part_boxes,
    plan_walk,
)


@pytest.mark.parametrize(
    ("subject", "family"),
    [
        ("deer", "legs"),
        ("car", "wheels"),
        ("fish", "swim"),
        ("butterfly", "wings"),
        ("house", None),
        ("windmill", None),  # its pole runs through the sails: they stay still
        (None, None),
    ],
)
def test_each_subject_has_at_most_one_family_of_moving_parts(subject, family):
    assert rig_family_for_subject(subject) == family


def test_parts_are_chosen_by_family():
    parts = {
        "thân": ((0.1, 0.2, 0.8, 0.6),),
        "đầu": ((0.7, 0.0, 1.0, 0.3),),
        "chân trước": ((0.6, 0.6, 0.7, 1.0),),
        "chân sau": ((0.2, 0.6, 0.3, 1.0),),
        "đuôi": ((0.0, 0.2, 0.1, 0.4),),
    }
    assert part_boxes("legs", parts) == ((0.2, 0.6, 0.3, 1.0), (0.6, 0.6, 0.7, 1.0))
    assert body_boxes(parts) == ((0.1, 0.2, 0.8, 0.6), (0.7, 0.0, 1.0, 0.3))
    assert part_boxes("wheels", parts) == ()


def test_wings_are_not_petals_and_fins_swim_with_the_tail():
    parts = {
        "cánh hoa": ((0.0, 0.0, 0.2, 0.2),),
        "gân cánh": ((0.3, 0.3, 0.4, 0.4),),
        "cánh trên": ((0.5, 0.0, 0.9, 0.4),),
        "vây trên": ((0.3, 0.0, 0.5, 0.2),),
        "đuôi": ((0.8, 0.5, 1.0, 0.9),),
    }
    assert part_boxes("wings", parts) == ((0.5, 0.0, 0.9, 0.4),)
    assert part_boxes("swim", parts) == ((0.3, 0.0, 0.5, 0.2), (0.8, 0.5, 1.0, 0.9))


def test_strokes_of_one_piece_become_one_box_and_neighbours_stay_apart():
    wheel, hub = (0.0, 0.5, 0.4, 1.0), (0.15, 0.7, 0.25, 0.8)
    other = (0.39, 0.5, 0.8, 1.0)  # only touches the first
    assert merge_boxes((wheel, hub, other)) == (wheel, other)


@pytest.mark.parametrize(
    ("head", "facing"),
    [
        ((0.7, 0.0, 1.0, 0.3), "right"),
        ((0.0, 0.0, 0.3, 0.3), "left"),
        ((0.35, 0.0, 0.65, 0.3), None),
    ],
)
def test_the_head_says_which_way_the_animal_looks(head, facing):
    assert facing_of({"đầu": (head,)}) == facing


def test_without_a_head_nothing_says_which_way_to_walk():
    assert facing_of({"thân": ((0.0, 0.0, 1.0, 1.0),)}) is None


@pytest.mark.parametrize("legs", [2, 4])
def test_a_walk_starts_and_ends_as_drawn_and_no_standing_foot_moves(legs):
    walk = plan_walk(distance=240.0, duration=5.0, legs=legs, leg_length=150.0)
    times = [index / 24 for index in range(round(6 * 24))]

    assert walk.body(0.0) == 0.0
    assert walk.body(5.0) == pytest.approx(walk.distance)
    assert 0 < walk.distance <= 240.0
    for leg in range(legs):
        assert walk.foot(leg, 0.0) == (0.0, 0.0)
        offset, lift = walk.foot(leg, 6.0)
        assert offset == pytest.approx(walk.distance)
        assert lift == 0.0
        lifted = False
        for earlier, later in zip(times, times[1:], strict=False):
            (a, lift_a), (b, lift_b) = walk.foot(leg, earlier), walk.foot(leg, later)
            lifted = lifted or lift_b > 0.5
            if lift_a == 0.0 and lift_b == 0.0 and not walk.swings_between(leg, earlier, later):
                assert b == pytest.approx(a), f"leg {leg} slid at {later:.2f}s"
        assert lifted, "every leg takes a step"


def test_legs_never_stretch_too_far_and_most_stay_on_the_ground():
    walk = plan_walk(distance=300.0, duration=6.0, legs=4, leg_length=150.0)
    for index in range(round(6 * 48)):
        seconds = index / 48
        feet = [walk.foot(leg, seconds) for leg in range(4)]
        assert sum(lift > 0 for _offset, lift in feet) <= 2
        for offset, _lift in feet:
            lean = math.atan(abs(offset - walk.body(seconds)) / 150.0)
            assert lean <= SWING_LIMIT


def test_a_long_way_is_shortened_to_what_the_legs_can_walk_in_the_time():
    walk = plan_walk(distance=2_000.0, duration=4.0, legs=4, leg_length=100.0)
    assert walk.distance < 400.0


def test_no_room_or_no_time_means_no_walk():
    assert plan_walk(distance=4.0, duration=5.0, legs=4, leg_length=150.0) is None
    assert plan_walk(distance=200.0, duration=0.8, legs=4, leg_length=150.0) is None
