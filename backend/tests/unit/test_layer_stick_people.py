"""The stick people on a boat's deck, its pier and a plane's steps."""

from __future__ import annotations

import numpy as np
from PIL import Image, ImageDraw

from sketch2life.infrastructure.story_video.layers.families.vehicle.stick_people import (
    stick_person,
)
from sketch2life.infrastructure.story_video.layers.families.vehicle.vessel import (
    boarding_party,
    on_deck,
)

_SKY = (150, 200, 230, 255)


def _canvas() -> Image.Image:
    return Image.new("RGBA", (640, 360), _SKY)


def _ink(picture: Image.Image) -> np.ndarray:
    return np.asarray(picture.convert("RGB")).astype(int).sum(axis=2) != sum(_SKY[:3])


def test_a_standing_person_stands_on_its_feet_inside_its_height() -> None:
    picture = _canvas()
    stick_person(picture, (320, 300), 120, ahead=1, travelled=0.0, moving=False, seconds=0.0)
    rows = np.nonzero(_ink(picture).any(axis=1))[0]
    assert rows.min() >= 300 - 130 and rows.max() <= 302


def test_a_walking_person_changes_its_pose_with_the_way_gone() -> None:
    first, second = _canvas(), _canvas()
    stick_person(first, (320, 300), 120, ahead=1, travelled=0.0, moving=True, seconds=0.0)
    stick_person(second, (320, 300), 120, ahead=1, travelled=20.0, moving=True, seconds=0.0)
    assert (_ink(first) != _ink(second)).sum() > 100


def test_a_walking_person_keeps_its_foot_on_the_ground_when_planted() -> None:
    picture = _canvas()
    stick_person(picture, (320, 300), 120, ahead=1, travelled=0.0, moving=True, seconds=0.0)
    rows = np.nonzero(_ink(picture).any(axis=1))[0]
    assert rows.max() >= 298  # one foot is planted


def test_the_two_ways_of_walking_are_mirror_images() -> None:
    right, left = _canvas(), _canvas()
    stick_person(right, (320, 300), 120, ahead=1, travelled=15.0, moving=True, seconds=0.0)
    stick_person(left, (320, 300), 120, ahead=-1, travelled=15.0, moving=True, seconds=0.0)
    mirrored = np.fliplr(_ink(right))
    # The mirror of a pixel column is one to the side, by which side its sheet is rounded to.
    apart = min((np.roll(mirrored, by, axis=1) != _ink(left)).sum() for by in (-1, 0, 1))
    assert apart < 0.05 * _ink(left).sum()


def test_a_boat_load_is_two_stick_people_that_move_when_it_walks() -> None:
    still, going = _canvas(), _canvas()
    on_deck(still, (100, 100, 300, 250), people=True, boxes=False, left=True, walk=0.0)
    on_deck(going, (100, 100, 300, 250), people=True, boxes=False, left=True, walk=0.4,
            ground=280.0)
    assert _ink(still).any() and _ink(going).any()
    assert (_ink(still) != _ink(going)).sum() > 200


def test_those_who_leave_a_boat_are_on_the_plank_or_the_pier_never_on_the_water() -> None:
    hull = Image.new("RGBA", (300, 160), (0, 0, 0, 0))
    ImageDraw.Draw(hull).polygon([(0, 80), (299, 80), (250, 159), (50, 159)],
                                 fill=(150, 90, 50, 255))
    shown = (100.0, 100.0, 400.0, 260.0)

    def sheet(walk: float, plank: float) -> np.ndarray:
        picture = _canvas()
        picture.paste(hull, (100, 100), hull)
        on_deck(picture, shown, people=True, boxes=False, left=True, walk=walk, plank=plank,
                ground=300.0, body=hull, corner=(100, 100))
        return np.asarray(picture.convert("RGB")).astype(int)

    aboard = sheet(0.0, 0.0)
    assert (aboard[262:] == np.array(_SKY[:3])).all()  # nobody and nothing on the water
    pushed = sheet(0.0, 1.0)
    assert (pushed[262:] != np.array(_SKY[:3])).any()  # the plank goes down to the pier first
    ashore = sheet(1.0, 1.0)
    rows = np.flatnonzero((ashore != pushed).any(axis=(1, 2)))
    assert rows.max() <= 304  # their feet are on the pier's line


def _parked_plane() -> tuple[Image.Image, Image.Image]:
    """A picture with a plane's body on it, nose to the left, and that body's own layer."""

    body = Image.new("RGBA", (400, 200), (0, 0, 0, 0))
    ImageDraw.Draw(body).rounded_rectangle((0, 40, 399, 120), 30, fill=(240, 244, 250, 255))
    picture = _canvas()
    picture.paste(body, (100, 100), body)
    return picture, body


def test_a_parked_plane_gets_an_open_door_and_steps_that_reach_the_ground() -> None:
    picture, body = _parked_plane()
    before = np.asarray(picture.convert("RGB")).astype(int)
    boarding_party(picture, (100, 140, 500, 300), left=True, stairs=1.0, walk=0.0,
                   body=body, corner=(100, 100), ground=300.0)
    after = np.asarray(picture.convert("RGB")).astype(int)
    changed = np.abs(after - before).sum(axis=2) > 60
    door = round(100 + 0.29 * 400)
    assert (after[150:215, door - 4: door + 4].sum(axis=2) < 300).any()  # the dark doorway
    assert not changed[:, 330:].any()  # nothing over the wing and the tail behind the door
    rows = np.flatnonzero(changed.any(axis=1))
    assert rows.max() >= 296  # the steps stand on the ground the wheels stand on
    columns = np.flatnonzero(changed[260:].any(axis=0))
    assert columns.min() < door - 40  # they come down toward the nose


def test_the_people_climb_the_steps_from_the_ground_to_the_door() -> None:
    def climber(walk: float) -> tuple[float, float]:
        plain, body = _parked_plane()
        boarding_party(plain, (100, 140, 500, 300), left=True, stairs=1.0, walk=0.0,
                       body=body, corner=(100, 100), ground=300.0)
        walked, _ = _parked_plane()
        boarding_party(walked, (100, 140, 500, 300), left=True, stairs=1.0, walk=walk,
                       body=body, corner=(100, 100), ground=300.0)
        moved = np.abs(np.asarray(walked.convert("RGB")).astype(int)
                       - np.asarray(plain.convert("RGB")).astype(int)).sum(axis=2) > 60
        ys, xs = np.nonzero(moved)
        return float(xs.mean()), float(ys.min())

    low, high = climber(0.3), climber(0.9)
    assert high[1] < low[1] - 20  # higher up the steps
    assert high[0] > low[0]  # and nearer the door


def test_the_steps_are_wheeled_up_before_anyone_climbs() -> None:
    far, body = _parked_plane()
    boarding_party(far, (100, 140, 500, 300), left=True, stairs=0.1, walk=0.5,
                   body=body, corner=(100, 100), ground=300.0)
    near, _ = _parked_plane()
    boarding_party(near, (100, 140, 500, 300), left=True, stairs=1.0, walk=0.0,
                   body=body, corner=(100, 100), ground=300.0)
    plain, _ = _parked_plane()

    def left_edge(picture: Image.Image) -> int:
        moved = np.abs(np.asarray(picture.convert("RGB")).astype(int)
                       - np.asarray(plain.convert("RGB")).astype(int)).sum(axis=2) > 60
        return int(np.flatnonzero(moved[230:].any(axis=0)).min())

    assert left_edge(far) < left_edge(near) - 10  # still out ahead of the nose
