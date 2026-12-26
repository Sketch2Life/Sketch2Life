"""A walker turns to us, or away to the house, standing: its walk is over before it turns, and a
view drawn from the front or the back is never moved over the ground."""

from __future__ import annotations

from functools import partial
from types import SimpleNamespace

import pytest

from sketch2life.infrastructure.story_video.layers.core.picture_library import reading_as
from sketch2life.infrastructure.story_video.layers.core.ride_world import X_TRAVELLER
from sketch2life.infrastructure.story_video.layers.families.walker import journey
from sketch2life.infrastructure.story_video.layers.families.walker.journey import WalkStory

_LENGTH = 6000.0
_FOUND = "A, bóng đỏ đây rồi! Mèo vui vẻ kêu meo meo. Nào, mình cùng kêu meo meo nào!"
_HEARD_FOUND = [
    ("a, bóng đỏ đây rồi!", 0.0, 0.3), ("mèo vui vẻ kêu meo meo.", 0.3, 0.6),
    ("nào, mình cùng kêu meo meo nào!", 0.6, 1.0),
]


def _walker(
    said: str, *, move: str, role: str = "stop", name: str = "park",
    goal: tuple[float, float] | None = None, person: bool = False,
) -> SimpleNamespace:
    walker = SimpleNamespace(
        person=person, said=said, role=role, name=name, move=move, setting=None, ducking=False,
        others=(), calls=(), duration_ms=_LENGTH, _green_world=None,
        traveller=SimpleNamespace(width=300, height=200),
        _tends=lambda: False, _goal_stop=lambda: goal, _ball_walk=lambda: None,
        _fetch_end=lambda: None, _ambles=lambda: False, _clear_of_scenery=lambda x: x,
        _walker_height=lambda: 200.0, _acts_from=lambda heard: None, _brings_toy=lambda: False,
        _visitor_scene=lambda: False, _approaches=lambda: False,
        _same_before=False, _found_here=False, _off_the_pile=lambda: None,
    )
    for own in ("_faces_us_until", "_faces_us_at", "_looks_away", "_way"):
        setattr(walker, own, partial(getattr(WalkStory, own), walker))
    return walker


def _at(walker: SimpleNamespace, share: float, heard: list[tuple[str, float, float]],
        subject: str = "cat") -> tuple[float, float, float]:
    with reading_as(subject):
        return walker._way(share, _LENGTH, heard)  # type: ignore[no-any-return]


def test_a_pet_has_come_to_its_ball_before_it_turns_to_us() -> None:
    walker = _walker(_FOUND, move="go_to", goal=(900.0, 500.0))
    turns = journey._turns_to_us_at(_FOUND, _HEARD_FOUND)
    assert turns == [0.6]
    for share in (0.59, 0.6, 0.7, 0.9, 1.0):  # from before the turn begins to the cut
        x, _walked, moving = _at(walker, share, _HEARD_FOUND)
        assert x == pytest.approx(500.0)  # at the ball: the whole way, not a shorter one
        assert moving == 0.0
    assert _at(walker, 0.3, _HEARD_FOUND)[2] == 1.0  # and until then it walks


def test_a_pet_that_only_passes_by_goes_a_shorter_way_rather_than_rush() -> None:
    said = "Mướp đi qua công viên. Nào, mình cùng kêu meo meo nào!"
    heard = [("mướp đi qua công viên.", 0.0, 0.3), ("nào, mình cùng kêu meo meo nào!", 0.3, 1.0)]
    walker = _walker(said, move="cross", role="cruise")
    start = _at(walker, 0.0, heard)[0]
    rest = 0.3 - journey._TURNS_AT_REST
    x, _walked, moving = _at(walker, rest, heard)
    assert moving == 0.0  # it stands as the turn begins
    assert _at(walker, 1.0, heard)[0] == pytest.approx(x)
    whole = 620.0  # the way of a walker that crosses the picture
    assert 0.0 < start - x < whole
    assert (start - x) / rest <= journey._NO_RUSH * whole / 0.92 + 1e-6


def test_a_walker_that_never_turns_to_us_walks_on_as_its_words_are_heard() -> None:
    said = "Voi đi qua đồng cỏ. Nào, mình cùng kêu nào!"
    heard = [("voi đi qua đồng cỏ.", 0.0, 0.3), ("nào, mình cùng kêu nào!", 0.3, 1.0)]
    walker = _walker(said, move="cross", role="cruise")
    assert _at(walker, 0.6, heard, subject="elephant")[2] == 1.0
    assert _at(walker, 1.0, heard, subject="elephant")[0] == pytest.approx(X_TRAVELLER - 290.0)


def test_a_turn_as_the_scene_begins_does_not_take_the_walk_away() -> None:
    said = "Đây là con mèo tên Mướp. Hôm nay, Mướp đi tìm quả bóng đỏ của mình."
    heard = [("đây là con mèo tên mướp.", 0.0, 0.4),
             ("hôm nay, mướp đi tìm quả bóng đỏ của mình.", 0.4, 1.0)]
    walker = _walker(said, move="cross", role="cruise")
    x, _walked, moving = _at(walker, 0.2, heard)
    assert moving == 1.0  # it walks, and it keeps its side for it
    assert journey._turned_at_rest(journey._turned(said, 0.2, heard), moving) == 0.0
    assert _at(walker, 1.0, heard)[0] == pytest.approx(X_TRAVELLER - 290.0)


def test_a_pet_stands_before_it_looks_away_to_the_house() -> None:
    said = "Mèo sống trong nhà để được chăm sóc. Vì vậy, Mướp đi về nhà."
    heard = [("mèo sống trong nhà để được chăm sóc.", 0.0, 0.5),
             ("vì vậy, mướp đi về nhà.", 0.5, 1.0)]
    walker = _walker(said, move="go_to", role="sunset", name="yard", goal=(900.0, 500.0))
    with reading_as("cat"):
        assert walker._looks_away()
    for share in (journey._LOOKS_AWAY - journey._TURNS_AT_REST, journey._LOOKS_AWAY, 0.9, 1.0):
        x, _walked, moving = _at(walker, share, heard)
        assert x == pytest.approx(500.0)
        assert moving == 0.0


def test_a_view_turned_to_us_is_never_on_the_move() -> None:
    assert journey._turned_at_rest(1.0, 0.0) == 1.0
    assert journey._turned_at_rest(1.0, 1.0) == 0.0
    assert journey._turned_at_rest(1.0, 0.35) == 0.0  # a walker on the move keeps its side
    assert journey._turned_at_rest(0.0, 0.0) == 0.0
    steps = [journey._turned_at_rest(1.0, pace / 20) for pace in range(21)]
    assert steps == sorted(steps, reverse=True)  # it turns as it comes to rest, never back
