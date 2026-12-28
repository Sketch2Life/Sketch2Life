from __future__ import annotations

import pytest

from sketch2life.domain.layer_scene import Beat
from sketch2life.infrastructure.story_video.layers.scene import weather


@pytest.mark.parametrize("words", [
    "Mưa tạnh rồi.", "Gió đẩy mây ra xa khỏi gà.", "Một vệt sáng dần hé ra.",
    "Cầu vồng rực rỡ hiện lên trên trời.", "Cầu vồng hiện ra sau cơn mưa.",
    "Trời hửng nắng, hết mưa.",
])
def test_words_of_a_clearing_sky_end_the_rain(words: str) -> None:
    assert weather.dries_up(words)


@pytest.mark.parametrize("words", [
    "Bỗng nhiên, những giọt mưa rơi xuống.", "Chú muốn thấy cầu vồng xuất hiện.",
    "Bé mong mưa tạnh.", "Gió thổi mây đến và mưa rơi.", "Cốm đứng yên dưới mưa.",
])
def test_rain_goes_on_when_its_end_is_only_wished_for_or_it_is_told_after(words: str) -> None:
    assert not weather.dries_up(words)


def test_rain_goes_on_through_scenes_until_words_end_it() -> None:
    assert weather.rains_now("Giọt mưa rơi.", "garden", raining=False, rained_at=None)
    assert weather.rains_now("Cốm bới đất.", "garden", raining=True, rained_at="garden")
    assert not weather.rains_now("Cốm bới đất.", "barn", raining=True, rained_at="garden")
    assert not weather.rains_now(
        "Cầu vồng rực rỡ hiện lên.", "garden", raining=True, rained_at="garden")


def test_wind_takes_the_cloud_away_from_the_clause_that_says_so() -> None:
    beats = (Beat("Cốm nhìn lên.", 0, 1500), Beat("Gió đẩy mây ra xa khỏi gà.", 1600, 3200))
    begins, ends = weather.cloud_blown(beats, 9000) or (0, 0)
    assert begins == 1600 and ends - begins >= 2000
    assert weather.rain_stops_at(beats) == 1600
    assert weather.cloud_blown((Beat("Mây trắng trôi qua.", 0, 1500),), 9000) is None


def test_a_thing_named_only_in_a_wish_is_not_shown() -> None:
    assert weather.only_wished("Chú gà đứng yên. Chú muốn thấy cầu vồng.", "cầu vồng")
    assert not weather.only_wished("Chú muốn thấy cầu vồng. Cầu vồng hiện ra.", "cầu vồng")
