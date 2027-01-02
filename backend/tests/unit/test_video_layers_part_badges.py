"""A badge that names a part, not a movement, is vetted as a part label before it is drawn."""

from __future__ import annotations

from types import SimpleNamespace

from sketch2life.domain.drawn_text_check import ExpectedDrawnText
from sketch2life.domain.layer_scene import Event
from sketch2life.infrastructure.story_video.layers.scene import labels


def _renderer(label: str, part_words: tuple[str, ...]) -> SimpleNamespace:
    narration = f"Con thuyền có {label}."
    return SimpleNamespace(
        _label_event=Event("move", 0, 1000, label), _plant=False, _selected_labels={},
        text_scene=1, report=SimpleNamespace(dropped_labels=set()),
        expected_drawn_text=ExpectedDrawnText(
            approved_narration=narration, scene_part_words={1: part_words}, name=None,
            subject="con thuyền", move_words=frozenset({"bay"}), invitation="",
            subject_part_words=frozenset(part_words), scene_narrations={1: narration},
        ),
    )


def test_a_sail_badge_is_drawn_only_as_an_eligible_part_of_the_subject() -> None:
    assert labels._part_text(_renderer("buồm", ("buồm",)), "buồm") == "buồm"

    refused = _renderer("buồm", ())

    assert labels._part_text(refused, "buồm") is None
    assert refused.report.dropped_labels


def test_a_sail_is_named_as_a_sail_not_as_a_wing() -> None:
    assert labels._part_text(_renderer("cánh buồm", ("buồm",)), "cánh buồm") == "buồm"


def test_a_movement_word_is_drawn_as_it_is() -> None:
    assert labels._part_text(_renderer("bay", ()), "bay") == "bay"
