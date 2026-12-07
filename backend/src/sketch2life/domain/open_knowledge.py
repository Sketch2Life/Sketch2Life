"""Sentences looked up for a subject, and the rules code puts on them (FEAT-100 R2).

A candidate is a sentence with a quote from a named page and the answer of a second check. It
is kept only when the quote is on that page, the sentence says no more than the rules allow and
the check found it supported. Passing these rules is not proof that a sentence is true.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import asdict, dataclass
from typing import Any, Final

from sketch2life.domain.subject_name import spoken

RULES_VERSION: Final = "open-knowledge-v1"
MIN_FACTS: Final = 3
KINDS: Final = ("WHAT_IT_IS", "PART", "USE")
BAND_WORDS: Final = {"36-71": 12, "72-107": 18, "108-120": 22}  # youngest first
_BAND_STARTS: Final = (36, 72, 108)
_QUOTE_LENGTHS: Final = (12, 400)
_NUMBERS: Final = {
    "hai": "2", "ba": "3", "bốn": "4", "năm": "5", "sáu": "6", "bảy": "7", "bẩy": "7",
    "tám": "8", "chín": "9", "mười": "10", "trăm": "100", "nghìn": "1000", "ngàn": "1000",
    "triệu": "1000000", "tỷ": "1000000000", "tỉ": "1000000000",
}
_HEDGES: Final = (
    "một số", "một vài", "nhiều", "hầu hết", "đa số", "phần lớn", "thường", "có thể",
    "có loài", "tùy loài", "đôi khi", "ít", "hiếm",
)
_GROUP_HEDGES: Final = (
    "nhiều", "thường", "hầu hết", "đa số", "phần lớn", "một số", "có loài",
)
_ABSOLUTES: Final = ("tất cả", "mọi", "luôn", "chỉ", "duy nhất", "nhất", "không bao giờ")
_NEGATIONS: Final = ("không", "chẳng", "chưa")


@dataclass(frozen=True, slots=True)
class SourcePage:
    title: str
    url: str
    revision: str
    text: str


@dataclass(frozen=True, slots=True)
class CheckedFact:
    id: str
    band: str
    kind: str
    part: str | None
    text: str
    key_terms: tuple[str, ...]
    quote: str
    source_title: str
    source_url: str
    source_revision: str


@dataclass(frozen=True, slots=True)
class CheckedCard:
    """Sentences about one subject that passed code and the second check, not a person's review."""

    subject_key: str
    level: str  # "SUBJECT", or "GROUP" when only a wider group had enough
    group_vi: str | None
    facts: tuple[CheckedFact, ...]
    model: str
    rules_version: str
    created_at: str
    status: str = "AI_VERIFIED"

    def record(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_record(cls, record: Mapping[str, Any]) -> CheckedCard:
        facts = tuple(
            CheckedFact(**{**fact, "key_terms": tuple(fact["key_terms"])})
            for fact in record["facts"]
        )
        return cls(**{**record, "facts": facts})


def subject_key(name: str) -> str:
    return " ".join(spoken(name))


def _line(text: str) -> str:
    return f" {' '.join(spoken(text))} "


def _says(line: str, phrases: Iterable[str]) -> bool:
    return any(f" {phrase} " in line for phrase in phrases)


def _numbers(text: str) -> set[str]:
    return {
        _NUMBERS.get(word, word)
        for word in spoken(text)
        if word.isdigit() or word in _NUMBERS
    }


def _rejection(
    candidate: Any,
    pages: Mapping[str, SourcePage],
    *,
    group: bool,
    banned: Callable[[str], bool],
) -> str | None:
    if not isinstance(candidate, Mapping):
        return "SHAPE_INVALID"
    names = ("band", "kind", "part", "text", "quote", "page_title")
    if any(not isinstance(candidate.get(name), str) for name in names):
        return "SHAPE_INVALID"
    terms = candidate.get("key_terms")
    if (
        candidate["band"] not in BAND_WORDS
        or candidate["kind"] not in KINDS
        or (candidate["kind"] == "PART" and not 1 <= len(candidate["part"].strip()) <= 40)
        or not isinstance(terms, list)
        or not 1 <= len(terms) <= 3
        or any(not isinstance(term, str) or not spoken(term) for term in terms)
    ):
        return "SHAPE_INVALID"
    page = pages.get(candidate["page_title"])
    if page is None:
        return "PAGE_UNKNOWN"
    text, quote = candidate["text"].strip(), candidate["quote"].strip()
    if not _QUOTE_LENGTHS[0] <= len(quote) <= _QUOTE_LENGTHS[1]:
        return "QUOTE_TOO_SHORT"
    said, quoted = _line(text), _line(quote)
    if quoted not in _line(page.text):
        return "QUOTE_NOT_ON_PAGE"
    sentences = [part for part in re.split(r"[.!?…]+(?:\s|$)", text) if part.strip()]
    if len(sentences) != 1 or not text.endswith((".", "!")) or "?" in text or len(text) < 8:
        return "NOT_A_SENTENCE"
    if any(ch.isalpha() and "LATIN" not in unicodedata.name(ch, "") for ch in text):
        return "NOT_VIETNAMESE"
    if len(text.split()) > BAND_WORDS[candidate["band"]]:
        return "TOO_LONG"
    if banned(text):
        return "WORD_NOT_ALLOWED"
    if any(_line(term) not in said for term in terms):
        return "KEY_TERM_MISSING"
    if _numbers(text) - _numbers(quote):
        return "NUMBER_NOT_IN_QUOTE"
    if _says(quoted, _HEDGES) and not _says(said, _HEDGES):
        return "SCOPE_LOST"
    if any(f" {word} " in said and f" {word} " not in quoted for word in _ABSOLUTES):
        return "SCOPE_ADDED"
    if _says(said, _NEGATIONS) != _says(quoted, _NEGATIONS):
        return "NEGATION_CHANGED"
    if group and not _says(said, _GROUP_HEDGES):
        return "GROUP_WITHOUT_SCOPE"
    if candidate.get("verdict") != "SUPPORTED":
        return "NOT_SUPPORTED"
    return None


def check_facts(
    candidates: Iterable[Any],
    pages: Sequence[SourcePage],
    *,
    group: bool,
    banned: Callable[[str], bool],
) -> tuple[list[CheckedFact], list[str]]:
    """The candidates that pass, numbered in order, and why each other one was refused."""

    by_title = {page.title: page for page in pages}
    kept: list[CheckedFact] = []
    refused: list[str] = []
    seen: set[str] = set()
    for candidate in candidates:
        reason = _rejection(candidate, by_title, group=group, banned=banned)
        if reason is None and _line(candidate["text"]) in seen:
            reason = "REPEATED"
        if reason is not None:
            refused.append(reason)
            continue
        seen.add(_line(candidate["text"]))
        page = by_title[candidate["page_title"]]
        kept.append(
            CheckedFact(
                id=f"f{len(kept) + 1}",
                band=candidate["band"],
                kind=candidate["kind"],
                part=candidate["part"].strip() if candidate["kind"] == "PART" else None,
                text=candidate["text"].strip(),
                key_terms=tuple(term.strip() for term in candidate["key_terms"]),
                quote=candidate["quote"].strip(),
                source_title=page.title,
                source_url=page.url,
                source_revision=page.revision,
            )
        )
    return kept, refused


def facts_for_age(
    facts: Sequence[CheckedFact], *, age_months: int, count: int, features: Sequence[str]
) -> list[CheckedFact]:
    """Up to ``count`` sentences for a child: what it is, parts, then what it does.

    Sentences of the child's band come before younger ones; parts the drawing shows come first.
    Fewer than ``MIN_FACTS`` is nothing.
    """

    child = sum(age_months >= start for start in _BAND_STARTS) - 1
    bands = list(BAND_WORDS)
    eligible = sorted(
        (fact for fact in facts if bands.index(fact.band) <= child),
        key=lambda fact: -bands.index(fact.band),
    )
    shown = _line(" ".join(features))
    names = [fact for fact in eligible if fact.kind == "WHAT_IT_IS"][:1]
    uses = [fact for fact in eligible if fact.kind == "USE"]
    parts: dict[str, CheckedFact] = {}
    for fact in eligible:
        if fact.kind == "PART":
            parts.setdefault(_line(fact.part or ""), fact)
    ordered = sorted(parts.items(), key=lambda item: item[0] not in shown)
    middle = [fact for _part, fact in ordered][: max(0, count - len(names) - bool(uses))]
    more_uses = max(1, count - len(names) - len(middle))
    chosen = [*names, *middle, *uses[:more_uses]][:count]
    return chosen if len(chosen) >= MIN_FACTS else []


__all__ = [
    "BAND_WORDS", "KINDS", "MIN_FACTS", "RULES_VERSION", "CheckedCard", "CheckedFact",
    "SourcePage", "check_facts", "facts_for_age", "subject_key",
]
