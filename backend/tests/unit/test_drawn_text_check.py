from __future__ import annotations

import logging
import unicodedata
from dataclasses import replace

import pytest

from sketch2life.domain.drawn_text_check import (
    G4_DRAWN_TEXT_MISMATCH,
    DrawnText,
    DrawnTextCheckResult,
    ExpectedDrawnText,
    check_drawn_text,
    log_dropped_label_count,
    select_drawn_part_label,
)

_EXPECTED = ExpectedDrawnText(
    approved_narration="",
    scene_part_words={0: ("tai",), 1: ("đuôi",)},
    name="Mây",
    move_words=("nhảy",),
    invitation="Mình cùng đếm nhé",
    subject_part_words=("tai", "đuôi", "tai mèo"),
    scene_narrations={0: "tai tai mèo", 1: "đuôi"},
)
_PART_WORDS = ("tai", "đuôi")


def _record(kind: str, text: str, *, scene: int = 0, start_ms: float = 0) -> DrawnText:
    return DrawnText(kind, text, scene, start_ms, start_ms + 100, (10, 20, 60, 40))


def test_exact_labels_and_captions_pass() -> None:
    records = [
        _record("caption", "có hai tai.", start_ms=100),
        _record("part", "tai"),
        _record("count", "đuôi", scene=1),
        _record("caption", "Bạn mèo"),
        _record("name", "Mây"),
        _record("move", "nhảy"),
        _record("invitation", "Mình cùng đếm nhé"),
    ]
    expected = replace(_EXPECTED, approved_narration="Bạn mèo có hai tai.")

    assert check_drawn_text(
        records, expected, closed_part_words=_PART_WORDS, text_composed=True
    ) == DrawnTextCheckResult()


@pytest.mark.parametrize(("value", "scene", "passes"), [
    ("1", 0, True), ("4", 0, True), ("5", 0, False), ("0", 0, False),
    ("04", 0, False), ("４", 0, False), ("1", 1, False), ("tai", 0, False),
])
def test_numeric_badges_require_canonical_integers_bounded_for_the_scene(value, scene, passes):
    checked = check_drawn_text(
        [replace(_record("count", value, scene=scene), numeric_badge=True)],
        replace(_EXPECTED, numeric_badge_limits={0: 4}),
        closed_part_words=_PART_WORDS, text_composed=True,
    )
    assert (checked.refusal_code is None and not checked.dropped_label_indices) is passes


def test_unlisted_words_and_prefixes_drop_whole_labels() -> None:
    result = check_drawn_text(
        [_record("part", "mũi"), _record("count", "tai mèo"), _record("part", "tai")],
        replace(_EXPECTED, scene_part_words={0: ("mũi", "tai mèo", "tai")}),
        closed_part_words=_PART_WORDS,
        text_composed=True,
    )

    assert result == DrawnTextCheckResult(dropped_label_indices=(0, 1))


def test_caller_must_supply_the_closed_list() -> None:
    assert check_drawn_text(
        [_record("part", "tai")], _EXPECTED, closed_part_words=(), text_composed=True
    ) == DrawnTextCheckResult(dropped_label_indices=(0,))


def test_an_explicitly_listed_phrase_matches_as_a_whole() -> None:
    result = check_drawn_text(
        [_record("part", "tai mèo"), _record("part", "tai")],
        replace(_EXPECTED, scene_part_words={0: ("tai mèo", "tai")}),
        closed_part_words=("tai mèo",),
        text_composed=True,
    )

    assert result == DrawnTextCheckResult(dropped_label_indices=(1,))


@pytest.mark.parametrize("kind", ["part", "count"])
@pytest.mark.parametrize("scene", [1, 2])
def test_closed_list_entry_requires_the_word_in_that_scene(kind: str, scene: int) -> None:
    result = check_drawn_text(
        [_record(kind, "tai", scene=scene)],
        _EXPECTED,
        closed_part_words=_PART_WORDS,
        text_composed=True,
    )

    assert result == DrawnTextCheckResult(G4_DRAWN_TEXT_MISMATCH, (0,))


@pytest.mark.parametrize(
    ("kind", "text"),
    [
        ("name", "Mày"),
        ("name", unicodedata.normalize("NFD", "Mây")),
        ("name", ""),
        ("move", "Nhảy"),
        ("move", "nhảy "),
        ("invitation", "Mình cùng đếm nhé!"),
        ("unrecorded_kind", "tai"),
    ],
)
def test_unexpected_string_or_kind_refuses(kind: str, text: str) -> None:
    result = check_drawn_text(
        [_record(kind, text)], _EXPECTED, closed_part_words=_PART_WORDS, text_composed=True
    )

    assert result == DrawnTextCheckResult(G4_DRAWN_TEXT_MISMATCH, (0,))


@pytest.mark.parametrize("shown", ["Mày", "Mây ", " Mây", "Mâ\u200by"])
def test_caption_comparison_preserves_characters_and_whitespace(shown: str) -> None:
    result = check_drawn_text(
        [_record("caption", shown)],
        replace(_EXPECTED, approved_narration="Mây"),
        closed_part_words=_PART_WORDS,
        text_composed=True,
    )

    assert result == DrawnTextCheckResult(G4_DRAWN_TEXT_MISMATCH, (0,))


def test_caption_swap_refuses_all_cues_but_leaves_drop_indices_available() -> None:
    result = check_drawn_text(
        [
            _record("caption", "Bạn", start_ms=100),
            _record("part", "mũi"),
            _record("caption", "mèo"),
        ],
        replace(_EXPECTED, approved_narration="Bạn mèo"),
        closed_part_words=_PART_WORDS,
        text_composed=True,
    )

    assert result == DrawnTextCheckResult(G4_DRAWN_TEXT_MISMATCH, (0, 2), (1,))


@pytest.mark.parametrize(
    ("records", "text_composed"), [([_record("part", "tai")], True), ([], False)]
)
def test_missing_captions_refuse_when_narration_is_expected(
    records: list[DrawnText], text_composed: bool
) -> None:
    result = check_drawn_text(
        records,
        replace(_EXPECTED, approved_narration="Bạn mèo"),
        closed_part_words=_PART_WORDS,
        text_composed=text_composed,
    )

    assert result == DrawnTextCheckResult(G4_DRAWN_TEXT_MISMATCH)


@pytest.mark.parametrize("kind", ["caption", "part", "count", "name", "move", "invitation"])
def test_hard_rules_refuse_even_when_all_expected_values_match(kind: str) -> None:
    blocked = "đồ ngu"
    expected = ExpectedDrawnText(
        approved_narration=blocked if kind == "caption" else "",
        scene_part_words={0: (blocked,)},
        name=blocked,
        move_words=(blocked,),
        invitation=blocked,
        subject_part_words=(blocked,),
        scene_narrations={0: blocked},
    )
    result = check_drawn_text(
        [_record(kind, blocked)], expected, closed_part_words=(blocked,), text_composed=True
    )

    assert result == DrawnTextCheckResult(G4_DRAWN_TEXT_MISMATCH, (0,))


def test_hard_rules_check_out_of_list_labels_and_phrases_split_across_cues() -> None:
    result = check_drawn_text(
        [
            _record("caption", "đồ"),
            _record("caption", "ngu", start_ms=100),
            _record("part", "đồ ngu"),
        ],
        replace(_EXPECTED, approved_narration="đồ ngu"),
        closed_part_words=_PART_WORDS,
        text_composed=True,
    )

    assert result == DrawnTextCheckResult(G4_DRAWN_TEXT_MISMATCH, (0, 1, 2))


@pytest.mark.parametrize("records", [None, []])
@pytest.mark.parametrize("text_composed", [True, False])
def test_missing_records_refuse_when_text_was_composed(
    records: list[DrawnText] | None, text_composed: bool
) -> None:
    result = check_drawn_text(
        records, _EXPECTED, closed_part_words=_PART_WORDS, text_composed=text_composed
    )

    assert result == DrawnTextCheckResult(G4_DRAWN_TEXT_MISMATCH if text_composed else None)


def test_drop_counter_logs_only_the_count(caplog: pytest.LogCaptureFixture) -> None:
    result = check_drawn_text(
        [_record("part", "mũi"), _record("count", "tai mèo"), _record("part", "tai")],
        _EXPECTED,
        closed_part_words=_PART_WORDS,
        text_composed=True,
    )

    with caplog.at_level(logging.INFO, logger="sketch2life.domain.drawn_text_check"):
        log_dropped_label_count(result)
        log_dropped_label_count(DrawnTextCheckResult())

    assert caplog.messages == [
        "drawn_text_labels_dropped count=2",
        "drawn_text_labels_dropped count=0",
    ]
    assert [record.args for record in caplog.records] == [(2,), (0,)]


def test_flower_is_not_a_dog_part() -> None:
    expected = replace(_EXPECTED, scene_part_words={0: ("hoa",)},
                       subject_part_words=("tai",), scene_narrations={0: "Bông hoa"})
    assert select_drawn_part_label("hoa", 0, expected, ("hoa",)) is None
    assert check_drawn_text([_record("part", "hoa")], expected,
                            closed_part_words=("hoa",), text_composed=True) == (
        DrawnTextCheckResult(G4_DRAWN_TEXT_MISMATCH, (0,))
    )


@pytest.mark.parametrize(("long_word", "short_word"),
                         [("vây lưng", "vây"), ("vây lưng", "lưng"),
                          ("thân xe", "thân"), ("cánh hoa", "cánh")])
def test_long_entry_blocks_shorter_parts_in_phrase_and_narration(
    long_word: str, short_word: str
) -> None:
    choices = (short_word, long_word)
    expected = replace(_EXPECTED, scene_part_words={0: (short_word, long_word)},
                       subject_part_words=(short_word,), scene_narrations={0: long_word})
    assert select_drawn_part_label(long_word, 0, expected, choices) is None
    assert select_drawn_part_label(short_word, 0, expected, choices) is None


def test_scene_part_phrase_requires_subject_and_same_scene_narration() -> None:
    expected = replace(_EXPECTED, scene_part_words={0: ("tai cụp",), 1: ("tai cụp",)},
                       subject_part_words=("tai",), scene_narrations={0: "Tai cụp", 1: ""})
    assert select_drawn_part_label("tai cụp", 0, expected, ("tai",)) == "tai"
    assert select_drawn_part_label("tai cụp", 1, expected, ("tai",)) is None
    assert select_drawn_part_label("tai cụp", 0, replace(expected, subject_part_words=()),
                                   ("tai",)) is None


def test_incomplete_multiword_entry_does_not_match() -> None:
    expected = replace(_EXPECTED, scene_part_words={0: ("bánh",)},
                       subject_part_words=("bánh xe",), scene_narrations={0: "bánh xe"})
    assert select_drawn_part_label("bánh", 0, expected, ("bánh xe",)) is None


def test_punctuation_breaks_multiword_entry() -> None:
    expected = replace(_EXPECTED, scene_part_words={0: ("vây",)},
                       subject_part_words=("vây",), scene_narrations={0: "vây, lưng"})
    assert select_drawn_part_label("vây, lưng", 0, expected, ("vây", "vây lưng")) == "vây"


def test_a_cut_inside_a_sentence_does_not_part_the_train_sound_from_its_cue() -> None:
    result = check_drawn_text(
        [
            _record("caption", "Nào, mình cùng kêu"),
            _record("caption", "tu tu thật vang nhé.", start_ms=100),
        ],
        replace(_EXPECTED, approved_narration="Nào, mình cùng kêu tu tu thật vang nhé."),
        closed_part_words=_PART_WORDS,
        text_composed=True,
    )

    assert result.refusal_code is None
