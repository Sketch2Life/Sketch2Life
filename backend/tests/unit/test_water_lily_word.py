"""FEAT-100 R0: "hoa súng" (water lily) can be spoken; a gun still cannot."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

from sketch2life.application.video_pipeline import story_timeline

_WORKER = Path(__file__).resolve().parents[3] / "deployment/modal/srs_v23/learning_story.py"
_SPEC = importlib.util.spec_from_file_location("learning_story_water_lily", _WORKER)
learning_story = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(learning_story)

CHECKS = (story_timeline.has_banned_word, learning_story.has_banned_word)


@pytest.mark.parametrize("check", CHECKS)
@pytest.mark.parametrize(
    "line",
    ["Đây là hoa súng.", "Bông súng nở trên mặt ao.", "Hoa súng, bông súng đều đẹp."],
)
def test_the_water_lily_is_not_a_gun(check, line: str) -> None:
    assert not check(line)


@pytest.mark.parametrize("check", CHECKS)
@pytest.mark.parametrize(
    "line",
    ["Chú ấy cầm súng.", "Hoa súng nở cạnh khẩu súng.", "Có một cây súng.", "cai sung nay"],
)
def test_a_gun_is_still_refused(check, line: str) -> None:
    assert check(line)
