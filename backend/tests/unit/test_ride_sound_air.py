"""The bed under a story sounds like the place each scene is in."""

from __future__ import annotations

from sketch2life.infrastructure.story_video.layers.scene.ride_sound import air_of, bed


def test_the_words_name_the_air_before_the_staged_place() -> None:
    assert air_of("Trời bỗng mưa. Đầu bếp đội mũ.", "room") == "rain"
    assert air_of("Đầu bếp ra chợ mua rau.", "road") == "market"
    assert air_of("Chuồng giúp gà tránh mưa gió.", "farm") == "meadow"
    assert air_of("Thuyền chở người qua sông.", "open_water") == "water"
    assert air_of("Cá quẫy đuôi.", "water", under_water=True) == "underwater"


def test_no_place_lays_a_steady_noise_under_the_voice() -> None:
    scenes = [(0, 4_000), (4_000, 8_000)]
    roles = ("intro", "sunset")
    silent = bed(scenes, roles, None, airs=("indoor", "indoor"))
    for air in ("water", "rain", "sky", "street", "market"):
        assert bed(scenes, roles, None, airs=(air, air)) == silent
    heard = {bed(scenes, roles, None, airs=(air, air)) for air in ("meadow", "underwater")}
    assert len(heard) == 2 and silent not in heard  # birds and bubbles stay
