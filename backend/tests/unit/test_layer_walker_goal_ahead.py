"""What a pet goes to (its ball, a pile of leaves) lies ahead of it, never behind."""

from __future__ import annotations

from types import SimpleNamespace

from sketch2life.infrastructure.story_video.layers.families.walker.journey import W, WalkStory


def _ahead(person: bool, name: str, left: float, wide: float) -> int:
    return WalkStory._ahead(SimpleNamespace(person=person), name, left, wide)  # type: ignore[arg-type]


def test_a_pets_goal_on_the_right_is_laid_on_the_left() -> None:
    assert _ahead(False, "red_ball", 900.0, 100.0) == W - 900 - 100
    assert _ahead(False, "fallen_leaves", 300.0, 100.0) == 300  # already ahead of it


def test_a_person_and_other_things_keep_their_place() -> None:
    assert _ahead(True, "red_ball", 900.0, 100.0) == 900
    assert _ahead(False, "lamp", 900.0, 100.0) == 900
