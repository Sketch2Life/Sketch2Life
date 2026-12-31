"""The last scene of a person's story ends on something it does, not on a still."""

from sketch2life.infrastructure.story_video.layers.scene.gestures import closing_act


def test_a_book_only_held_is_put_away_before_the_closing_wave() -> None:
    spans = ((-4000, 10000, "has_book"), (-4000, 10000, "vase_full"))

    closed = closing_act(spans, 6000, "wave")

    assert (-4000, 4320, "has_book") in closed
    assert (4320, 6000, "wave") in closed
    assert (-4000, 10000, "vase_full") in closed


def test_hands_busy_at_the_end_are_left_as_they_are() -> None:
    spans = ((3000, 6000, "stir"),)

    assert closing_act(spans, 6000, "wave") == spans
