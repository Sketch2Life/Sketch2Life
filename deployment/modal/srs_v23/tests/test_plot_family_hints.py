"""The plot writer is told what the subject's motion family can show."""

from __future__ import annotations

import sys
from pathlib import Path

MODAL_DIR = Path(__file__).resolve().parents[1]
if str(MODAL_DIR) not in sys.path:
    sys.path.insert(0, str(MODAL_DIR))

import video_director
from tests.test_video_director import _bird_request


def printed_prompt(capsys, **hints) -> str:
    request = _bird_request()
    request["learning"].update(hints)
    video_director.preview_plot_prompt(request)
    return capsys.readouterr().out


def test_family_hints_reach_the_plot_prompt(capsys) -> None:
    prompt = printed_prompt(capsys, motion_hints=["rise", "land_on"], setting="a garden by a tree branch")
    assert '"motion_hints"' in prompt and "land_on" in prompt
    assert '"setting_hint"' in prompt and "a garden by a tree branch" in prompt


def test_without_hints_the_plot_prompt_has_no_hint_fields(capsys) -> None:
    prompt = printed_prompt(capsys, motion_hints=[], setting="")
    assert '"motion_hints"' not in prompt and '"setting_hint"' not in prompt
