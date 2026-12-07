"""Whether typed words are the whole name of a subject (FEAT-100).

"con cá" names the fish; "cá sấu", "con cá voi" and "quả cà tím" are other things, although
they hold its letters. Accents are compared as typed. Words typed without any accent may name a
subject written with them.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable
from typing import Final

# Words that count one thing of a kind; the rest of the words still name it.
_COUNTING: Final = frozenset(
    {
        "con", "chiếc", "cái", "chú", "bạn", "quả", "trái", "củ", "bông", "đám", "hòn", "ngôi",
        "quyển", "cuốn", "đôi", "ổ", "đoàn",
    }
)
_PLAIN_COUNTING: Final = frozenset({"con", "chiếc", "cái"})  # left off a stored name too
_SIZES: Final = frozenset({"nhỏ", "to"})


def spoken(text: str) -> tuple[str, ...]:
    """The words of a text, lower case, accents kept."""

    composed = unicodedata.normalize("NFC", text).casefold()
    return tuple(re.findall(r"[^\W_]+", composed))


def plain(words: Iterable[str]) -> tuple[str, ...]:
    """The same words without their accents."""

    return tuple(
        "".join(
            ch
            for ch in unicodedata.normalize("NFD", word.replace("đ", "d"))
            if unicodedata.category(ch) != "Mn"
        )
        for word in words
    )


def _without_looks(words: tuple[str, ...]) -> tuple[str, ...]:
    """``words`` without a trailing colour or size: "ô tô màu đỏ" is still a car."""

    if "màu" in words[1:]:
        return words[: words.index("màu", 1)]
    return words[:-1] if len(words) > 1 and words[-1] in _SIZES else words


def _without_counting(words: tuple[str, ...], counting: frozenset[str]) -> tuple[str, ...]:
    return words[1:] if len(words) > 1 and words[0] in counting else words


def core(text: str) -> str:
    """The words that say what the thing is."""

    return " ".join(_without_counting(_without_looks(spoken(text)), _COUNTING))


def names_it(typed: str, names: Iterable[str]) -> bool:
    """Is ``typed`` the whole of one of ``names``?"""

    said = _without_looks(spoken(typed))
    if not said:
        return False
    forms = {said, _without_counting(said, _COUNTING)}
    unaccented = plain(said) == said
    for name in names:
        stored = spoken(name)
        if not stored:
            continue
        known = {stored, _without_counting(stored, _PLAIN_COUNTING)}
        if forms & known:
            return True
        if unaccented and {plain(form) for form in forms} & {plain(form) for form in known}:
            return True
    return False


__all__ = ["core", "names_it", "plain", "spoken"]
