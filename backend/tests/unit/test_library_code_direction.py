"""A READY script's short library codes (``yard``, ``dock``) reach the painter as they are."""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from sketch2life.domain.story_video.approved_catalogue import (
    clear_library_tags,
    register_library_tags,
)
from sketch2life.domain.video_direction import checked_direction


@pytest.fixture(autouse=True)
def _clean_tags() -> Iterator[None]:
    clear_library_tags()
    yield
    clear_library_tags()


@pytest.mark.parametrize("code", ["yard", "dock", "garden", "airport", "kitchen", "park"])
def test_a_registered_short_place_code_is_kept_with_its_props(code: str) -> None:
    register_library_tags((code,), ("bone",))
    direction = {
        "background_en": code,
        "props": [{"name_en": "bone", "side": "left", "size": "small"}],
    }

    assert checked_direction(direction) == {
        "background_en": code,
        "props": [{"name_en": "bone", "side": "left", "size": "small"}],
    }


def test_an_unregistered_short_place_is_still_left_out() -> None:
    assert checked_direction({"background_en": "yard", "props": []}) is None


def test_a_registered_people_prop_code_is_kept() -> None:
    register_library_tags(("park",), ("lost_child", "mother"))
    direction = {
        "background_en": "park",
        "props": [{"name_en": "mother", "side": "right", "size": "medium"}],
    }

    assert checked_direction(direction)["props"] == [
        {"name_en": "mother", "side": "right", "size": "medium"}
    ]
