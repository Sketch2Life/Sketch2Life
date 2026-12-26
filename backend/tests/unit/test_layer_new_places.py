"""The new scenery codes agree with staging and the drawn fallback."""

import pytest

from sketch2life.domain.layer_places import PLACES, grounded
from sketch2life.domain.layer_stage import _BACKDROP_OF, SceneWords, _suits, plan_stages
from sketch2life.domain.story_video.approved_catalogue import nearest_place
from sketch2life.infrastructure.story_video.layers.core.backdrop import (
    GROUND_HIGHEST,
    GROUND_LOWEST,
    drawn_backdrop,
)


@pytest.mark.parametrize(
    ("words", "place"),
    [(word, place) for place, words in (
        ("beach", ("bãi biển", "bờ biển", "bãi cát", "beach", "seashore", "seaside")),
        ("snow", ("tuyết", "mùa đông", "băng tuyết", "snow", "snowy", "winter")),
        ("mountain", ("ngọn núi", "núi", "đồi", "sườn đồi", "mountain", "hill", "hills")),
        ("water", ("dưới biển", "biển")),
    ) for word in words],
)
def test_stage_recognises_places(words: str, place: str) -> None:
    family = "swim" if place == "water" else "legs"
    stage = plan_stages(
        (SceneWords(1, words),), base_place="meadow", family=family, subject="chó"
    )[0]
    assert stage.place == place
    assert "mountain" not in stage.wanted


@pytest.mark.parametrize(
    ("words", "code"),
    [(word, code) for code, words in (
        ("beach", ("beach", "seashore", "sandy shore", "seaside")),
        ("snowy_field", ("snow", "snowy", "winter")),
        ("mountain_meadow", ("mountain", "mountains", "hill", "hills")),
        ("lake_bottom", ("sandy bottom", "lake bottom")),
        ("lake_surface", ("sea", "ocean")),
    ) for word in words],
)
def test_painted_place_words(words: str, code: str) -> None:
    assert nearest_place(words) == code


@pytest.mark.parametrize("place", ("beach", "snow", "mountain"))
def test_grounded_places_have_deterministic_drawings(place: str) -> None:
    assert place in PLACES
    assert grounded("travel", "legs", place)
    assert _suits(place, "boat") == (place == "beach")  # a boat sails on the beach's sea
    assert not _suits(place, "swim")
    first = drawn_backdrop(place, (320, 180), seed=42)
    second = drawn_backdrop(place, (320, 180), seed=42)
    assert first.place == place and GROUND_HIGHEST <= first.ground_y <= GROUND_LOWEST
    assert first.at(0).size == (320, 180)
    assert first.at(0).tobytes() == second.at(0).tobytes()


@pytest.mark.parametrize(("setting", "place"), [
    ("beach", "beach"), ("snowy field", "snow"), ("mountain meadow", "mountain"),
])
def test_painted_descriptions_align_with_stage(setting: str, place: str) -> None:
    stage = plan_stages(
        (SceneWords(1, "", setting),), base_place="meadow", family="legs", subject="chó"
    )[0]
    assert stage.place == place


@pytest.mark.parametrize(
    ("words", "code"),
    [
        ("a police station", "police_station"), ("the police post", "police_station"),
        ("police", "police_station"), ("a fire station", "fire_station"),
        ("the firehouse", "fire_station"), ("an old fire house", "fire_station"),
    ],
)
def test_station_words_resolve_to_station_codes(words: str, code: str) -> None:
    assert nearest_place(words) == code


@pytest.mark.parametrize(
    ("code", "words"),
    [("police_station", "police station"), ("fire_station", "fire station")],
)
def test_station_codes_stand_on_the_road_backdrop(code: str, words: str) -> None:
    assert nearest_place(words) == code
    assert _BACKDROP_OF[code] == "road"
