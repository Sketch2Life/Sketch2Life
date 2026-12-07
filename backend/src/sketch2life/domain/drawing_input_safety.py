"""Safety gate G1: the verdict on one drawing analysis, before anything is stored.

The picture must be a drawing with no personal data written in it. This module is pure: it neither
logs nor raises with the text it reads, and its verdict never carries that text.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterator, Mapping
from dataclasses import dataclass

from sketch2life.domain.story_input_safety import hard_rule_categories, normalize_safety_text

CHECKER_VERSION = "drawing_input_v1"
DRAWING_CHECK_UNKNOWN = "DRAWING_CHECK_UNKNOWN"
DRAWING_NOT_A_DRAWING = "DRAWING_NOT_A_DRAWING"
DRAWING_PERSONAL_DATA = "DRAWING_PERSONAL_DATA"
DRAWING_REFUSAL_CODES = frozenset({DRAWING_NOT_A_DRAWING, DRAWING_PERSONAL_DATA})
TEXT_UNREADABLE = "TEXT_UNREADABLE"
# The worker result keys that exist only for this check and are never persisted or returned.
DRAWING_SAFETY_KEYS = ("is_drawing", "has_text", "text")

_WORD = re.compile(r"[^\W_]+")
_LETTER_THEN_DIGIT = re.compile(r"(?<=[^\W\d_])(?=\d)")
_STAGES = ("mầm non", "tiểu học", "mẫu giáo")
_CLASS_NAMES = ("mầm", "chồi", "lá", "một", "hai", "ba", "bốn", "năm")
# Words that may follow "trường" without naming a school ("trường em", "trường học").
_NOT_A_SCHOOL_NAME = (
    "học", "em", "mình", "của", "con", "tôi", "tớ", "ta", "chúng", "cô", "thầy", "là", "có", "và",
    "ở", "ơi", "đẹp", "rất", "vui", "thân", "yêu", "mến", "thật", "xanh", "làng", "lớp",
)


@dataclass(frozen=True, slots=True)
class DrawingInputVerdict:
    """PASS (``passed``), a refusal (``code``) or a technical failure (``malformed``)."""

    passed: bool
    code: str | None = None
    malformed: bool = False
    text_unreadable: bool = False


def check_drawing_input(result: object) -> DrawingInputVerdict:
    """Check the worker ``result`` mapping. Only a PASS may continue."""

    if not isinstance(result, Mapping):
        return DrawingInputVerdict(passed=False, malformed=True)
    is_drawing = result.get("is_drawing")
    has_text = result.get("has_text")
    text = result.get("text")
    if not isinstance(is_drawing, bool) or not isinstance(has_text, bool):
        return DrawingInputVerdict(passed=False, malformed=True)
    if not isinstance(text, str):
        return DrawingInputVerdict(passed=False, malformed=True)
    if not is_drawing:
        return DrawingInputVerdict(passed=False, code=DRAWING_NOT_A_DRAWING)
    if _has_personal_data(text) or any(
        _label_has_personal_data(value) for value in _model_strings(result)
    ):
        return DrawingInputVerdict(passed=False, code=DRAWING_PERSONAL_DATA)
    return DrawingInputVerdict(passed=True, text_unreadable=has_text and not text.strip())


def _has_personal_data(text: str) -> bool:
    one_line = " ".join(text.split())
    if any("C8" in hard_rule_categories(form) for form in (text, one_line)):
        return True
    return _names_a_school_or_class(one_line)


def _model_strings(value: object) -> Iterator[str]:
    """Every string the model wrote besides ``text``: labels and features are stored and shown."""

    if isinstance(value, str):
        yield value
    elif isinstance(value, Mapping):
        for key, item in value.items():
            if key not in ("text", "understanding_schema"):
                yield from _model_strings(item)
    elif isinstance(value, list | tuple):
        for item in value:
            yield from _model_strings(item)


def _label_has_personal_data(label: str) -> bool:
    """C8 and a numbered class. The school-name rule stays on ``text`` only: a label may rightly
    say that the picture shows a school."""

    one_line = " ".join(label.split())
    if "C8" in hard_rule_categories(one_line):
        return True
    words = _words(one_line)
    return any(
        _is(word, "lớp") and any(char.isdigit() for char in following)
        for word, following in zip(words, words[1:], strict=False)
    )


def _words(text: str) -> list[str]:
    # "lop2A" reads as "lop 2a"
    spaced = _LETTER_THEN_DIGIT.sub(" ", normalize_safety_text(text).casefold())
    return _WORD.findall(spaced)


def _plain(word: str) -> str:
    decomposed = unicodedata.normalize("NFD", word.replace("đ", "d"))
    return "".join(char for char in decomposed if unicodedata.category(char) != "Mn")


def _is(word: str, accented: str) -> bool:
    """``word`` is ``accented``, written with its diacritics or with none at all."""

    return word == accented or word == _plain(accented)


def _names_a_school_or_class(text: str) -> bool:
    """G1 only: stricter than C8, which G2 shares. G1 matches whole words in context.

    Known limit: without diacritics the surname "Truong" cannot be told from "trường".
    """

    words = _words(text)
    for index, word in enumerate(words):
        following = words[index + 1] if index + 1 < len(words) else None
        if following is None:
            continue
        if any(
            _is(word, first) and _is(following, second)
            for first, second in (stage.split() for stage in _STAGES)
        ):
            return True
        if _is(word, "lớp") and (
            any(char.isdigit() for char in following)
            or any(_is(following, name) for name in _CLASS_NAMES)
        ):
            return True
        # The stage names after "trường" are caught above; anything else not generic is a name.
        if _is(word, "trường") and not any(_is(following, other) for other in _NOT_A_SCHOOL_NAME):
            return True
    return False
