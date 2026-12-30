"""The hose of a fire lies on the ground, is taken up before the water and is not lost at a cut;
what a person's hand does fits what its hand holds."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from sketch2life.domain.layer_scene import Beat
from sketch2life.infrastructure.story_video.layers.families.person import poses
from sketch2life.infrastructure.story_video.layers.families.vehicle import bell
from sketch2life.infrastructure.story_video.layers.scene import route
from sketch2life.infrastructure.story_video.layers.scene.gestures import amount_at, hose_taken

_LONG = 5700


def test_a_hose_lies_there_until_it_is_taken_up() -> None:
    spans = hose_taken((), _LONG, next_sprays=True, had=False)
    assert amount_at(spans, 0.0, "hose_lies") > 0.9
    assert amount_at(spans, 0.0, "ready") == 0.0
    assert amount_at(spans, _LONG, "ready") > 0.9  # in the hands at the cut
    for ms in range(0, _LONG, 20):  # it is always seen, on the ground or in the hands
        assert (amount_at(spans, ms, "hose_lies") > 0.0
                or amount_at(spans, ms, "ready") >= poses.STARTED)


def test_pointing_is_over_before_the_hose_is_taken() -> None:
    spans = hose_taken(((3000, 6100, "show"),), _LONG, next_sprays=True, had=False)
    up = next(start for start, _end, name in spans if name == "ready")
    assert all(end <= up for _start, end, name in spans if name == "show")


def test_a_hose_that_was_held_is_held_from_the_first_frame_to_the_last() -> None:
    spans = hose_taken(((200, 4000, "spray"),), 8750, next_sprays=False, had=True)
    assert amount_at(spans, 0.0, "ready") == amount_at(spans, 8750, "ready") == 1.0
    assert (200, 4000, "spray") in spans


def test_no_hose_where_no_water_comes() -> None:
    spans = ((0, 1000, "wave"),)
    assert hose_taken(spans, _LONG, next_sprays=False, had=False) == spans


def test_a_cook_does_not_let_go_of_the_ladle_to_touch_the_hat() -> None:
    assert poses._OWN["chef"]["touch"] == "rest"


def test_the_bell_rings_with_its_words_only() -> None:
    beats = (Beat("Bé đạp xe.", 0, 1000), Beat("Kính coong!", 1000, 1800))
    spans = bell.rung_in(beats)
    assert spans == ((1000, 1800),)
    assert bell.ringing(spans, 900) is None
    assert bell.ringing(spans, 1500) == pytest.approx(0.5)
    assert bell.ringing(spans, 2500) is None
    assert bell.pressed(None) == 0.0
    assert bell.pressed(0.25) == pytest.approx(1.0)


def _goer(path: Any, *, family: str = "person", entry: float = 1500.0) -> Any:
    return SimpleNamespace(
        _setting=SimpleNamespace(stage=SimpleNamespace(action="go_to")), _exit_start=5500.0,
        _family=family, _entry_end=entry, _last_ms=lambda scene: 6000.0, _path=path,
    )


def _between(begins: float, ends: float) -> Any:
    def path(_scene: Any, ms: float) -> tuple[float, float]:
        done = min(max((ms - begins) / (ends - begins), 0.0), 1.0)
        return 0.8 - 0.5 * done, 0.9

    return path


def test_a_person_goes_on_as_it_walks_in_and_does_not_stop_for_a_blink() -> None:
    begins, ends = route._on_without_a_stop(_goer(_between(600.0, 5700.0)), SimpleNamespace())
    assert 0.0 < begins < 0.15
    assert 0.9 < ends < 1.0


def test_a_person_that_stands_for_a_while_still_stands() -> None:
    goer = _goer(_between(2500.0, 4000.0))
    assert route._on_without_a_stop(goer, SimpleNamespace()) == (0.0, 1.0)
    wheels = _goer(_between(600.0, 5700.0), family="wheels")
    assert route._on_without_a_stop(wheels, SimpleNamespace()) == (0.0, 1.0)
