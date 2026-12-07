"""What a typed subject is, as far as rules can tell without a model (FEAT-100).

The rules only decide the clear cases. They run before any model, and a model's answer never
loosens them: an unsuitable subject stays unsuitable and a person is never looked up.
"""

from __future__ import annotations

import unicodedata
from enum import StrEnum
from typing import Final

from sketch2life.domain.subject_name import core, plain, spoken


class SubjectKind(StrEnum):
    REAL = "REAL"  # a living thing, object, place or event that can be looked up
    IMAGINARY = "IMAGINARY"  # told as a story
    PERSON = "PERSON"  # a person or home of the family: no lookup, no facts about them
    UNSUITABLE = "UNSUITABLE"
    UNCLEAR = "UNCLEAR"
    UNKNOWN = "UNKNOWN"  # nobody could tell: treated as nothing to look up


SAFE_CHOICES: Final = ("con mèo", "bông hoa", "chiếc máy bay")

_UNSUITABLE: Final = (
    "giết", "máu me", "súng", "dao găm", "bom", "mìn", "lựu đạn", "chết", "xác chết",
    "tự tử", "đánh nhau", "bạo lực", "ma quỷ", "ma quỉ", "kinh dị", "rượu", "chai bia",
    "lon bia", "cốc bia", "thuốc lá", "xì gà", "ma túy", "ma tuý",
)
_ONLY_THEMSELVES: Final = ("bia",)  # "bia đá" is a stone tablet
_INNOCENT: Final = ("hoa súng", "bông súng")  # the water lily
_KIN: Final = frozenset(
    {
        "bà", "ông", "bà ngoại", "bà nội", "ông ngoại", "ông nội", "mẹ", "bố", "ba", "má",
        "bố mẹ", "ba mẹ", "anh trai", "chị gái", "em trai", "em gái", "em bé", "gia đình",
        "bạn thân", "cô giáo", "thầy giáo", "bé", "em", "con", "mình",
    }
)
_HOMES: Final = frozenset({"nhà", "phòng"})
_OWNERS: Final = ("của con", "của em", "của bé", "của mình", "con", "em", "bé")
_CALLED: Final = frozenset({"bé", "anh", "chị"})  # followed by a capital, they name someone
_NOTHING: Final = frozenset(
    {"cái đó", "cái này", "con đó", "con này", "gì đó", "cái gì", "con gì", "không biết"}
)
_MADE_UP: Final = (
    "rồng", "kỳ lân", "nàng tiên", "ông tiên", "siêu nhân", "phù thủy", "phù thuỷ",
    "người ngoài hành tinh", "quái vật", "yêu tinh", "người cá", "đũa phép", "phép thuật",
    "doraemon",
)


def _holds(words: tuple[str, ...], phrases: tuple[str, ...], *, folded: bool) -> bool:
    spoken_line = f" {' '.join(plain(words) if folded else words)} "
    return any(
        f" {' '.join(plain(spoken(phrase)) if folded else spoken(phrase))} " in spoken_line
        for phrase in phrases
    )


def _unsuitable(words: tuple[str, ...]) -> bool:
    if _holds(words, _INNOCENT, folded=False):
        return False
    if " ".join(words) in _ONLY_THEMSELVES:
        return True
    # A text typed without any accent is compared without them.
    return _holds(words, _UNSUITABLE, folded=plain(words) == words)


def _kin(phrase: str) -> bool:
    for owner in _OWNERS[:4]:
        phrase = phrase.removesuffix(f" {owner}")
    return phrase in _KIN


def _person(subject: str, words: tuple[str, ...]) -> bool:
    line = " ".join(words)
    if all(_kin(part) for part in line.split(" và ")):
        return True
    if words[0] in _HOMES and " ".join(words[1:]) in _OWNERS:
        return True
    typed = unicodedata.normalize("NFC", subject).split()
    return (
        len(typed) > 1
        and typed[0].casefold() in _CALLED
        and all(word[:1].isupper() for word in typed[1:])
    )


def by_rules(subject: str) -> SubjectKind | None:
    """The kind of a clear case; ``None`` when a catalog or a model has to say."""

    words = spoken(subject)
    if not any(ch.isalpha() for word in words for ch in word):
        return SubjectKind.UNCLEAR
    if _unsuitable(words):
        return SubjectKind.UNSUITABLE
    if " ".join(words) in _NOTHING:
        return SubjectKind.UNCLEAR
    if _person(subject, words):
        return SubjectKind.PERSON
    name = f" {core(subject)} "
    if any(f" {phrase} " in name for phrase in _MADE_UP):
        return SubjectKind.IMAGINARY
    return None


__all__ = ["SAFE_CHOICES", "SubjectKind", "by_rules"]
