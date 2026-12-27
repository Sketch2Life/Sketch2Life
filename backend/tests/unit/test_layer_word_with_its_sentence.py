"""A part's word goes with the sentence that says it; a flower picked waits for its vase."""

from __future__ import annotations

import math

import pytest

from sketch2life.infrastructure.story_video.layers.scene.gestures import carried_on, vase_scene
from sketch2life.infrastructure.story_video.layers.scene.labels import told_until

_UNIFORM = "chú mặc đồng phục cho dễ nhận ra."
_DUCKS = "kìa, chú giơ tay cho xe dừng để đàn vịt qua đường."


def test_a_word_ends_with_its_line() -> None:
    heard = [(_UNIFORM, 400.0, 2400.0), (_DUCKS, 2700.0, 6000.0)]
    assert told_until("đồng phục", 900.0, heard) == 2400.0


def test_a_word_ends_with_its_sentence_when_the_line_goes_on() -> None:
    heard = [(f"{_UNIFORM} {_DUCKS}", 0.0, 8000.0)]
    share = len(_UNIFORM) / len(f"{_UNIFORM} {_DUCKS}")
    assert told_until("đồng phục", 900.0, heard) == pytest.approx(8000.0 * share)


def test_a_word_no_line_says_is_not_cut_short() -> None:
    assert told_until("mũ", 0.0, [(_DUCKS, 0.0, 3000.0)]) == math.inf


def test_a_flower_picked_before_reading_still_goes_into_the_vase() -> None:
    told = ["Cô nhẹ nhàng cúi xuống hái một bông hoa.", "Khi lên lớp, cô cầm quyển sách."]
    vase = "Sau đó, cô cắm hoa vào lọ thật đẹp."
    assert vase_scene([*told, vase]) == 2
    kinds = {kind for _, _, kind in carried_on([(500, 6000, "has_vase")], told, 6000)}
    assert {"has_flower", "vase_stands", "vase_full"} <= kinds
    assert "has_vase" not in kinds
