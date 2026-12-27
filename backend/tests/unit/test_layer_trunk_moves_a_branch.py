"""A trunk that moves a thing out of the way takes hold low, lifts, and lays it down low."""

from __future__ import annotations

from sketch2life.infrastructure.story_video.layers.families.walker.journey import trunk_height


def test_the_trunk_is_low_when_it_takes_hold_and_when_it_lets_go() -> None:
    assert trunk_height(0.0) == trunk_height(0.12) == 0.0
    assert trunk_height(0.48) == 1.0
    assert trunk_height(0.84) == trunk_height(1.0) == 0.0


def test_the_trunk_goes_up_once_and_down_once() -> None:
    heights = [trunk_height(step / 100) for step in range(101)]
    top = heights.index(1.0)
    assert heights[: top + 1] == sorted(heights[: top + 1])
    assert heights[top:] == sorted(heights[top:], reverse=True)
