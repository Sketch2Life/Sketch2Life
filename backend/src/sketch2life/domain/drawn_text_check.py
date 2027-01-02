"""Compare recorded composition text with values held by the backend."""

from __future__ import annotations

import logging
import unicodedata
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, field

from sketch2life.domain.story_input_safety import hard_rule_categories

G4_DRAWN_TEXT_MISMATCH = "G4_DRAWN_TEXT_MISMATCH"
_LOG = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class DrawnText:
    """One drawn string, with its box in left, top, right, bottom pixel coordinates."""

    kind: str
    text: str
    scene: int
    start_ms: float
    end_ms: float
    box: tuple[float, float, float, float]
    numeric_badge: bool = False


@dataclass(frozen=True, slots=True)
class TextMaskRegion:
    """A half-open screen box and time interval covered by a text overlay."""

    start_ms: float
    end_ms: float
    box: tuple[float, float, float, float]


@dataclass(frozen=True, slots=True)
class ExpectedDrawnText:
    approved_narration: str
    scene_part_words: Mapping[int, Collection[str]]
    name: str | None
    move_words: Collection[str]
    invitation: str
    subject_part_words: Collection[str]
    scene_narrations: Mapping[int, str]
    numeric_badge_limits: Mapping[int, int] = field(default_factory=dict)
    subject: str | None = None


@dataclass(frozen=True, slots=True)
class DrawnTextCheckResult:
    """Indices refer to the input sequence, in its original order."""

    refusal_code: str | None = None
    refused_indices: tuple[int, ...] = ()
    dropped_label_indices: tuple[int, ...] = ()


def check_drawn_text(
    records: Sequence[DrawnText] | None,
    expected: ExpectedDrawnText,
    *,
    closed_part_words: Collection[str],
    text_composed: bool,
) -> DrawnTextCheckResult:
    """Check exact strings and report which records need refusal or omission.

    Caption cues are joined in start-time order with one space between cues. Each
    cue is compared as written. The caller supplies the approved narration in
    joined form and the composition flag independently of the records.
    """
    records = () if records is None else records
    if text_composed and not records:
        return DrawnTextCheckResult(G4_DRAWN_TEXT_MISMATCH)

    refused: set[int] = set()
    dropped: list[int] = []
    captions: list[int] = []

    for index, record in enumerate(records):
        text = record.text
        if record.kind == "caption":
            captions.append(index)
        if record.kind == "caption":
            # The safety rules read the joined narration below: a cut inside a sentence can
            # part a sound from the word that explains it ("kêu | tu tu thật vang").
            if not text.strip():
                refused.add(index)
            continue
        if not text.strip() or hard_rule_categories(text):
            refused.add(index)
            continue
        if record.numeric_badge:
            limit = expected.numeric_badge_limits.get(record.scene, 0)
            if record.kind != "count" or text not in map(str, range(1, limit + 1)):
                refused.add(index)
            continue
        is_part = record.kind in ("part", "count")
        if is_part and not _contains_exact(closed_part_words, text):
            dropped.append(index)
        elif is_part:
            if select_drawn_part_label(text, record.scene, expected, closed_part_words) != text:
                refused.add(index)
        elif not _matches_expected(record, expected):
            refused.add(index)

    ordered_captions = sorted(captions, key=lambda index: records[index].start_ms)
    shown_narration = " ".join(records[index].text for index in ordered_captions)
    bad_narration = shown_narration != expected.approved_narration or (
        bool(captions) and bool(hard_rule_categories(shown_narration))
    )
    if bad_narration:
        refused.update(captions)

    return DrawnTextCheckResult(
        refusal_code=G4_DRAWN_TEXT_MISMATCH if refused or bad_narration else None,
        refused_indices=tuple(sorted(refused)),
        dropped_label_indices=tuple(dropped),
    )


def _matches_expected(record: DrawnText, expected: ExpectedDrawnText) -> bool:
    match record.kind:
        case "name":
            return record.text == expected.name
        case "subject":
            return record.text == expected.subject
        case "move":
            return _contains_exact(expected.move_words, record.text)
        case "invitation":
            return record.text == expected.invitation
        case _:
            return False


def _contains_exact(choices: Collection[str], text: str) -> bool:
    return not isinstance(choices, str) and any(text == choice for choice in choices)


def _word_char(char: str) -> bool:
    return char.isalnum() or char == "_" or unicodedata.category(char).startswith("M")


def _tokens(text: str, choices: Collection[str], *, ignore_case: bool = False) -> list[str]:
    entries = sorted(
        (choice for choice in choices if choice and choice.strip() == choice),
        key=lambda choice: (-len(choice.split()), -len(choice)),
    ) if not isinstance(choices, str) else []
    tokens: list[str] = []
    position = 0
    while position < len(text):
        if position and _word_char(text[position - 1]):
            position += 1
            continue
        for entry in entries:
            end = position + len(entry)
            candidate = text[position:end]
            matches = candidate.lower() == entry.lower() if ignore_case else candidate == entry
            if matches and (end == len(text) or not _word_char(text[end])):
                tokens.append(entry)
                position = end
                break
        else:
            position += 1
    return tokens


def longest_part_word(phrase: str, closed_part_words: Collection[str]) -> str | None:
    tokens = _tokens(phrase, closed_part_words)
    if "buồm" in tokens and "cánh buồm" in phrase.lower():
        tokens = [token for token in tokens if token != "cánh"]  # a sail, not a wing
    return min(tokens, key=lambda token: (-len(token.split()), -len(token)), default=None)


def select_drawn_part_label(
    phrase: str,
    scene: int,
    expected: ExpectedDrawnText,
    closed_part_words: Collection[str],
) -> str | None:
    """Select a scene's longest eligible part label before drawing."""
    word = longest_part_word(phrase, closed_part_words)
    if word is None:
        return None
    scene_tokens = [
        token
        for part in expected.scene_part_words.get(scene, ())
        for token in _tokens(part, closed_part_words)
    ]
    if not _contains_exact(expected.subject_part_words, word) or word not in scene_tokens:
        return None
    narration_tokens = _tokens(
        expected.scene_narrations.get(scene, ""), closed_part_words, ignore_case=True
    )
    return word if word in narration_tokens else None


def log_dropped_label_count(result: DrawnTextCheckResult, *, omitted: int = 0) -> None:
    """Log the count for one check without including any recorded values."""
    _LOG.info("drawn_text_labels_dropped count=%d", omitted + len(result.dropped_label_indices))
