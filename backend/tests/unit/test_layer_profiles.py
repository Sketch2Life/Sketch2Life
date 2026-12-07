"""FEAT-099 Rev 4: every suggested subject has a movement and an effect; anything else stands still.
"""

from __future__ import annotations

import pytest

from sketch2life.domain.layer_profiles import PROFILES, profile_for_subject
from sketch2life.domain.layer_scene import EFFECTS, MOTIONS
from sketch2life.infrastructure.svg.recipe_guide import RECIPE_DIRECTORY

SUBJECT_IDS = sorted(path.name.split(".")[1] for path in RECIPE_DIRECTORY.glob("*.json"))


def test_every_profile_uses_a_movement_and_an_effect_the_engine_draws() -> None:
    assert all(motion in MOTIONS and effect in EFFECTS for motion, effect in PROFILES.values())


@pytest.mark.parametrize(
    "subject, motion, effect",
    [
        ("chicken", "travel", "dust"),
        ("butterfly", "float", "sparkles"),
        ("whale", "float", "bubbles"),
        ("car", "travel", "dust"),
        ("rocket", "float", "clouds"),
        ("spinning_top", "spin", "none"),
        ("windmill", "rest", "clouds"),  # spinning the whole drawing would turn the tower
        ("flower", "sway", "leaves"),
        ("drum", "hop", "sparkles"),
        ("sun", "rest", "sparkles"),
        ("house", "rest", "none"),
    ],
)
def test_a_subject_moves_the_way_its_kind_does(subject: str, motion: str, effect: str) -> None:
    assert profile_for_subject(subject) == (motion, effect)


def test_an_unknown_subject_stands_still_without_an_effect() -> None:
    assert profile_for_subject("khung-long-ngoai-hanh-tinh") == ("rest", "none")
    assert profile_for_subject(None) == ("rest", "none")


def test_every_listed_subject_exists_in_the_drawing_guides() -> None:
    assert set(PROFILES) - set(SUBJECT_IDS) == set()
