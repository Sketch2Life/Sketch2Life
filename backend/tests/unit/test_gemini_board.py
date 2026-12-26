import io
from typing import Any

import numpy as np
import pytest
from PIL import Image, ImageDraw

from sketch2life.infrastructure.gemini import board


def _page(bands: int) -> bytes:
    picture = Image.new("RGB", (1200, 1200), "white")
    draw = ImageDraw.Draw(picture)
    for index in range(bands):
        top = 40 + index * 210
        for cell in range(4):
            draw.rectangle((60 + cell * 280, top, 260 + cell * 280, top + 150), fill=(170, 80, 30))
    out = io.BytesIO()
    picture.save(out, format="PNG")
    return out.getvalue()


def test_four_bands_become_three_sheets() -> None:
    sheets = board.split(_page(4))
    assert sheets is not None
    assert set(sheets) == {"turnaround", "states", "motion"}
    heights = {n: Image.open(io.BytesIO(p)).height for n, p in sheets.items()}
    assert heights["motion"] > 1.8 * heights["turnaround"]  # both walk rows kept together


def test_other_band_counts_are_not_cut() -> None:
    assert board.split(_page(3)) is None
    assert board.split(_page(5)) is None


def test_two_bands_give_a_square_side_view_model_and_two_sheets() -> None:
    sheets = board.split_all(_page(2))
    assert sheets is not None
    assert set(sheets) == {"model", "turnaround", "states"}
    width, height = Image.open(io.BytesIO(sheets["model"])).size
    assert width == height


def test_a_made_thing_board_keeps_three_bands_and_its_own_model_band() -> None:
    sheets = board.split_all(_page(3), made=True)
    assert sheets is not None
    assert set(sheets) == {"model", "turnaround", "states"}
    assert board.split_all(_page(2), made=True) is None


def test_a_living_board_needs_exactly_two_bands() -> None:
    assert board.split_all(_page(3)) is None
    assert board.split_all(_page(4)) is None


def test_bands_drawn_closer_than_asked_still_split_into_two() -> None:
    picture = Image.new("RGB", (1024, 1024), "white")
    draw = ImageDraw.Draw(picture)
    for top, tall in ((100, 300), (410, 300)):  # first gap is only 10 px, under 1.2 %
        draw.rectangle((100, top, 900, top + tall), fill=(170, 80, 30))
    out = io.BytesIO()
    picture.save(out, format="PNG")
    assert board.split_all(out.getvalue()) is not None


def test_the_board_words_ask_for_no_walk_rows() -> None:
    words = board.board_all_words("1) standing still.", "walk words")
    assert "exactly two horizontal bands" in words
    assert "walk" not in words


def test_every_figure_shares_one_style_and_none_is_a_copy() -> None:
    words = board.board_all_words("1) standing still.")
    assert "do not trace or copy the picture's strokes" in words
    assert "All figures on the page share exactly one clean crayon style" in words
    assert "Band 1: its model" not in words


def test_a_made_thing_board_asks_four_motion_frames_and_no_feet() -> None:
    words = board.board_all_words("1) level; 2) tipped up.", made=True)
    assert "a made thing" in words and "four figures in one row" in words
    assert "feet" not in words and "no water, no sky, no people" in words


def test_a_number_written_under_a_figure_is_not_cut_with_it() -> None:
    ink = np.zeros((100, 60), dtype=bool)
    ink[10:70, 10:50] = True  # the figure
    ink[80:90, 28:32] = True  # its number, below a clear gap
    kept = board._without_number(ink)
    assert kept[:75].any() and not kept[75:].any()


def _scribble_png(seed: int, size: int = 200) -> bytes:
    rng = np.random.default_rng(seed)
    pixels = np.full((size, size, 3), 255, dtype=np.uint8)
    for _ in range(60):
        x, y = rng.integers(10, size - 40, 2)
        w, h = rng.integers(5, 30, 2)
        pixels[y:y + h, x:x + w] = rng.integers(0, 150, 3)
    out = io.BytesIO()
    Image.fromarray(pixels).save(out, format="PNG")
    return out.getvalue()


def _two_band_board(figure: bytes, count_top: int = 5, count_bottom: int = 2) -> bytes:
    fig = Image.open(io.BytesIO(figure)).resize((120, 160))
    page = Image.new("RGB", (1000, 800), "white")
    for i in range(count_top):
        page.paste(fig, (20 + i * 195, 40))
    for i in range(count_bottom):
        page.paste(fig, (150 + i * 400, 460))
    out = io.BytesIO()
    page.save(out, format="PNG")
    return out.getvalue()


def test_a_figure_drawn_over_the_childs_cut_is_flagged_and_a_fresh_one_is_not() -> None:
    child = _scribble_png(1)
    assert board.traced_figures(_two_band_board(child), child) == [1, 2, 3, 4, 5, 6, 7]
    assert board.traced_figures(_two_band_board(_scribble_png(2)), child) == []


def test_both_boards_ask_for_about_45_percent_new_and_55_percent_true() -> None:
    for made in (False, True):
        words = board.board_all_words("1) level.", made=made)
        assert "about 45% of it differs from the picture and about 55%" in words
        assert "one seventh" not in words


def test_a_made_thing_board_numbers_its_figures_and_asks_for_one_clean_style() -> None:
    words = board.board_all_words("1) level; 2) tipped up.", made=True)
    assert "1 under band 1; 2 to 6 under band 2" in words and "7 to 10 under band 3" in words
    assert "that same clean crayon style" in words and "never pen-like lines" in words


def test_the_digits_under_a_made_things_figures_are_rubbed_out_of_every_band() -> None:
    picture = Image.new("RGB", (1200, 1200), "white")
    draw = ImageDraw.Draw(picture)
    for top, count in ((60, 1), (460, 5), (860, 4)):
        wide = 1200 // count
        for cell in range(count):
            left = cell * wide + wide // 4
            draw.rectangle((left, top, left + wide // 2, top + 200), fill=(170, 80, 30))
            draw.rectangle((left + wide // 4 - 6, top + 235, left + wide // 4 + 6, top + 265),
                           fill=(0, 0, 0))  # the digit
    out = io.BytesIO()
    picture.save(out, format="PNG")
    sheets = board.split_all(out.getvalue(), made=True)
    assert sheets is not None
    for name, count in board._MADE_FIGURES.items():
        pixels = np.asarray(Image.open(io.BytesIO(sheets[name])).convert("RGB"))
        black = (pixels.max(axis=2) < 60).sum()
        assert black == 0, (name, count)


def test_the_generic_made_board_is_not_the_bicycle_board() -> None:
    words = board.board_all_words("1) level.", made=True)

    assert "Make the picture square" not in words and "riding over a bump" not in words


def test_the_bicycle_board_words_are_the_owners_chosen_prompt() -> None:
    words = board.BICYCLE_BOARD_WORDS

    assert "exactly two horizontal bands" in words and "sails" not in words.lower()
    assert "(riding over a bump)" in words and "Band 2: four figures" in words
    assert "The wheels, basket, handlebar, saddle and every part stay the same" in words
    assert "about 45% of it differs" in words and "about 55%" in words
    assert "1 to 5 under band 1 from left to right, then 6 to 9 under band 2" in words
    assert words.endswith("Make the picture square, 1:1.")
    assert "Keep figures 1, 2, 4 and 5 exactly" in board.BICYCLE_REDRAW_WORDS
    assert "Redraw figures 3, 6, 7, 8 and 9" in board.BICYCLE_REDRAW_WORDS
    assert not hasattr(board, "BICYCLE_NUMBER_WORDS")  # the digits come with call 1


def test_a_bicycle_board_is_cut_into_a_side_view_model_and_two_sheets() -> None:
    sheets = board.split_bicycle(_page(2))

    assert sheets is not None and set(sheets) == {"model", "turnaround", "states"}
    width, height = Image.open(io.BytesIO(sheets["model"])).size
    assert width == height
    assert board.split_bicycle(_page(3)) is None and board.split_bicycle(_page(1)) is None


def test_a_bicycle_board_is_asked_in_two_calls_and_cut_into_three_sheets(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from sketch2life.infrastructure.gemini import designer

    asked = []
    instance = object.__new__(designer.GeminiDrawingDesigner)
    instance.one_board = True
    page = _page(2)

    def sheet(
        source: bytes, name: str, words: str, aspect: str, run: str, accept: Any,
        attempts: int = 2,
    ) -> bytes:
        asked.append((name, words, aspect, run))
        assert attempts == 1  # a rejected board is not paid for a second time
        assert accept(name, page)
        return page

    monkeypatch.setattr(instance, "_sheet", sheet)
    found = instance.sheets(b"child", kind="bicycle")

    assert [name for name, *_ in asked] == ["board", "board-redraw"]  # two paid calls, no more
    assert [words for _name, words, *_ in asked] == [
        board.BICYCLE_BOARD_WORDS, board.BICYCLE_REDRAW_WORDS]
    assert {aspect for _name, _words, aspect, _run in asked} == {"1:1"}
    assert len({run for *_rest, run in asked}) == 2
    assert {"model", "turnaround", "rock"} <= set(found)


def test_a_failed_bicycle_redraw_keeps_the_first_board(monkeypatch: pytest.MonkeyPatch) -> None:
    from sketch2life.infrastructure.gemini import designer

    instance = object.__new__(designer.GeminiDrawingDesigner)
    instance.one_board = True
    page = _page(2)
    asked = []

    def sheet(
        source: bytes, name: str, words: str, aspect: str, run: str, accept: Any,
        attempts: int = 2,
    ) -> bytes | None:
        asked.append(name)
        return page if name == "board" else None

    monkeypatch.setattr(instance, "_sheet", sheet)

    assert {"model", "turnaround", "rock"} <= set(instance.sheets(b"child", kind="bicycle"))
    assert asked == ["board", "board-redraw"]


def test_a_bicycle_is_a_made_thing_whose_motion_sheet_is_not_the_vessels() -> None:
    from sketch2life.infrastructure.gemini import designer

    assert designer.SUBJECT_MOTION["bicycle"] == "rock" and "bicycle" in designer._MADE
    sheets = designer.sheet_instructions("bicycle")
    assert set(sheets) == {"rock", "turnaround"}
    assert "sail" not in sheets["rock"][1].lower() and "riding over a bump" in sheets["rock"][1]
    assert "sail" in designer.sheet_instructions("vessel")["rock"][1].lower()


def test_the_fish_board_words_are_the_owners_chosen_prompt() -> None:
    words = board.FISH_BOARD_WORDS

    assert "exactly two horizontal bands" in words and "legs" not in words.lower()
    assert "1) mouth wide open and fins spread wide; 2) tail fin swept strongly" in words
    assert "always smiling, never a frown" in words and "never a view from above" in words
    assert "then 6 and 7 under band 2" in words and words.endswith("Make the picture square, 1:1.")
    assert board.FISH_REDRAW_WORDS.startswith("Keep figures 1, 2, 4, 5, 6 and 7 exactly")
    assert "Redraw figure 3 from scratch" in board.FISH_REDRAW_WORDS


def test_a_fish_board_is_asked_in_two_calls_and_nothing_else(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from sketch2life.infrastructure.gemini import designer

    asked = []
    instance = object.__new__(designer.GeminiDrawingDesigner)
    instance.one_board = True
    page = _two_band_board(_scribble_png(1))

    def sheet(
        source: bytes, name: str, words: str, aspect: str, run: str, accept: Any,
        attempts: int = 2,
    ) -> bytes:
        asked.append((name, words))
        assert attempts == 1
        return page

    monkeypatch.setattr(instance, "_sheet", sheet)
    found = instance.sheets(b"child", kind="fish")

    assert [name for name, _ in asked] == ["board", "board-redraw"]  # no third paid call
    assert [words for _, words in asked] == [board.FISH_BOARD_WORDS, board.FISH_REDRAW_WORDS]
    assert {"model", "turnaround", "states"} <= set(found)


def test_a_failed_fish_redraw_keeps_the_first_board(monkeypatch: pytest.MonkeyPatch) -> None:
    from sketch2life.infrastructure.gemini import designer

    instance = object.__new__(designer.GeminiDrawingDesigner)
    instance.one_board = True
    page = _two_band_board(_scribble_png(1))
    asked = []

    def sheet(
        source: bytes, name: str, words: str, aspect: str, run: str, accept: Any,
        attempts: int = 2,
    ) -> bytes | None:
        asked.append(name)
        return page if name == "board" else None

    monkeypatch.setattr(instance, "_sheet", sheet)

    assert {"model", "turnaround", "states"} <= set(instance.sheets(b"child", kind="fish"))
    assert asked == ["board", "board-redraw"]


def test_a_person_model_is_drawn_first_with_two_separate_legs_even_on_the_one_board_path(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from sketch2life.infrastructure.gemini import designer

    asked = []
    instance = object.__new__(designer.GeminiDrawingDesigner)
    instance.one_board = True

    def sheet(
        source: bytes, name: str, words: str, aspect: str, run: str, accept: Any,
        attempts: int = 2,
    ) -> bytes | None:
        asked.append((name, words))
        return b"picture" if name == "model" else None

    monkeypatch.setattr(instance, "_sheet", sheet)
    monkeypatch.setattr(instance, "_board", lambda *args, **kwargs: {})
    instance.sheets(b"child", kind="person")

    assert asked[0][0] == "model"  # the model comes first, not inside a one-call board
    assert asked[0][1] == designer.PERSON_MODEL_SHEET[2]
    assert "two separate legs" in asked[0][1]


def test_a_person_model_prompt_does_not_ask_for_the_drawn_legs_and_new_legs_at_once() -> None:
    from sketch2life.infrastructure.gemini import designer

    words = designer.PERSON_MODEL_SHEET[2]

    assert "two separate legs" in words and "ends above the knee" in words
    assert "mid-step" in words and "true side view" in words
    assert "still holds that same thing" in words  # a ladle or a book is not lost with the pose
    # The general keep-the-drawing clause (same leg and foot shapes, nothing that is not drawn)
    # contradicts the legs asked for; a person's model has its own.
    assert designer.board.CLEAN_REDRAW not in words
    assert "leg and foot shapes" not in words
    assert words.endswith(designer._KEEP_PERSON + designer._PAGE)
    assert "Apart from that stance, those two legs and that garment length" in words


def test_a_person_board_keeps_the_two_legs_rule(monkeypatch: pytest.MonkeyPatch) -> None:
    from sketch2life.infrastructure.gemini import designer

    asked = []
    instance = object.__new__(designer.GeminiDrawingDesigner)

    def sheet(
        source: bytes, name: str, words: str, aspect: str, run: str, accept: Any,
        attempts: int = 2,
    ) -> bytes | None:
        asked.append(words)
        return None

    monkeypatch.setattr(instance, "_sheet", sheet)
    for kind in ("person", "animal"):
        instance._board(b"model", kind, "run", lambda _name, _found: True)

    assert "ends above the knee" in asked[0]
    assert "ends above the knee" not in asked[1]


def test_no_board_of_a_thing_or_an_animal_asks_to_keep_the_scribbles() -> None:
    from sketch2life.infrastructure.gemini import designer

    for words in (board.BICYCLE_BOARD_WORDS, board.FISH_BOARD_WORDS, designer.TRAIN_BOARD_WORDS,
                  designer.TRAIN_SIDE_WORDS, board.BICYCLE_REDRAW_WORDS, board.FISH_REDRAW_WORDS):
        lowered = words.lower()
        assert not any(old in lowered for old in (
            "do not tidy", "rough criss-cross", "rough wax", "wobbly", "child's own scribble"))
