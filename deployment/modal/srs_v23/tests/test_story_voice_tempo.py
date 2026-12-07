"""The worker side of the video voice tempo (owner decision of 2026-12-03): walker4 only."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import learning_story as ls
from story_writer import planned_length as p
from story_writer.kinds import motion_family
from story_writer.pipeline import safety_fallback


def story(subject, seconds=7):
    return safety_fallback({
        "confirmed_subject": subject, "visible_features": [], "child_age_months": 60,
        "adult_confirmed_idea": "Nhân vật tên là Na.",
        "learning": {"plot": True, "scene_count": 5, "scene_seconds": seconds, "max_words": 23,
                     "fact_count": 0, "facts": [], "fact_source": "OBSERVATION"},
    })


@pytest.mark.parametrize("subject", ["chó", "mèo"])
def test_a_walker4_story_carries_its_tempo_and_is_sized_with_it(subject):
    made, block = story(subject)
    narrations = [scene["narration"] for scene in made["scenes"]]

    assert motion_family(subject) == "walker4" and block["voice_tempo"] == 0.91
    assert [scene["duration_ms"] // 1000 for scene in made["scenes"]] == ls.scene_seconds_for(
        narrations, 7, fit_voice=True, voice_tempo=0.91)
    assert 30 <= p.planned_total_seconds(narrations, 0.91) <= p.BAND_TARGET_SECONDS


@pytest.mark.parametrize("subject", ["bé gái", "chim", "cá", "ô tô", "cây"])
def test_every_other_family_names_no_tempo(subject):
    _, block = story(subject)

    assert "voice_tempo" not in block


def test_only_the_voice_fitted_video_of_walker4_is_slowed():
    assert p.story_voice_tempo("walker4", 5, 7) == 0.91
    assert p.story_voice_tempo("walker4", 5, 6) == 1.0
    assert p.story_voice_tempo("walker4", 7, 10) == 1.0
    assert "voice_tempo" not in story("chó", seconds=6)[1]


@pytest.mark.parametrize("tempo", [0.9, 0.95, 1.1, 0, True, "0.91", None])
def test_any_other_tempo_is_refused_by_every_estimate(tempo):
    for estimate in (p.planned_scene_seconds, p.planned_total_seconds, p.planned_silence_share):
        with pytest.raises(ValueError, match="VOICE_TEMPO_INVALID"):
            estimate(["Na đi tới bãi cỏ."] * 5, tempo)


def test_a_slower_voice_plans_longer_and_leaves_less_silence():
    narrations = [
        "Na đi tới bãi cỏ xanh mát. Hoa vàng nở trên bãi cỏ rộng. Bông hoa đợi Na ở phía trước."
    ] * 5

    assert p.planned_total_seconds(narrations, 0.91) >= p.planned_total_seconds(narrations)
    assert p.planned_silence_share(narrations, 0.91) < p.planned_silence_share(narrations)
