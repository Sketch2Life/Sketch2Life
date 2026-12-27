"""A person's side views drawn facing right are turned over, so the walk never goes backwards."""

from __future__ import annotations

import pytest
from PIL import Image

from sketch2life.infrastructure.gemini import designer
from sketch2life.infrastructure.story_video.layers.scene import making


def _figure(marked: int) -> Image.Image:
    figure = Image.new("RGBA", (4, 2))
    figure.putpixel((marked, 0), (0, 0, 0, 255))
    return figure


def _said(monkeypatch: pytest.MonkeyPatch, *answers: str | None) -> None:
    given = iter(answers)
    monkeypatch.setattr(making, "own_profile", lambda figure: next(given))


def test_figures_facing_right_are_turned_over_in_their_order(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _said(monkeypatch, "right", None, "right")

    turned = making._turned_left([_figure(0), _figure(1), _figure(0)])

    assert [figure.getbbox() for figure in turned] == [(3, 0, 4, 1), (2, 0, 3, 1), (3, 0, 4, 1)]


@pytest.mark.parametrize("answers", [("left", None), (None, None), ("right", "left")])
def test_figures_stay_unless_most_of_those_read_face_right(
    monkeypatch: pytest.MonkeyPatch, answers: tuple[str | None, str | None],
) -> None:
    _said(monkeypatch, *answers)
    figures = [_figure(0), _figure(1)]

    assert making._turned_left(figures) is figures


def test_a_paid_board_that_cannot_be_cut_is_kept_and_named(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    painter = designer.GeminiDrawingDesigner.__new__(designer.GeminiDrawingDesigner)
    kept: list[tuple[str, bytes]] = []
    painter.keep = lambda name, data: kept.append((name, data))

    def one_picture(source, name, words, aspect, run, accept, attempts=1):  # type: ignore[no-untyped-def]
        return b"drawn" if accept(name, b"drawn") else None

    monkeypatch.setattr(painter, "_sheet", one_picture, raising=False)
    monkeypatch.setattr(designer.board, "split", lambda found, bend=False: None)

    assert painter._board(b"model", "person", "run", lambda name, found: True) == {}
    assert kept == [("board", b"drawn")]
    assert "gemini_board_not_used" in caplog.text


def test_a_profession_with_every_sheet_lacks_nothing() -> None:
    assert making._missing_sheets({"turnaround", "states"}, [object()], [_figure(0)]) == []  # type: ignore[list-item]


def test_a_profession_names_every_sheet_it_still_lacks() -> None:
    assert making._missing_sheets({"states"}, [], []) == ["turnaround", "motion", "poses"]
