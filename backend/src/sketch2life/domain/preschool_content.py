"""Preschool notes are ordered by idea. Content reviewers own the shared Vietnamese lists."""

import json
import re
import unicodedata
from importlib.resources import files
from typing import Final

IDEA_KINDS: Final = ("WHAT_IT_IS", "PART", "USE", "PLACE")
_RULES: Final[dict[str, list[str]]] = json.loads(
    files("sketch2life.resources").joinpath("preschool_content_vi.json").read_text(encoding="utf-8")
)


def _words(text: str) -> list[str]:
    return re.findall(r"[^\W_]+", unicodedata.normalize("NFC", text.lower()))


def _phrases(key: str) -> set[str]:
    return {" ".join(_words(term)) for term in _RULES[key]}


_UNITS = _phrases("units")
_SCIENCE = _phrases("science")
_ABBREVIATIONS = _phrases("abbreviations")


def _contains(words: list[str], terms: set[str]) -> bool:
    sentence = " " + " ".join(words) + " "
    return any(f" {term} " in sentence for term in terms)


def check_fact_text(text: str) -> list[str]:
    """D17 permits ordinary counts. A pack has a separate limit for the youngest children."""
    words = _words(text)
    issues = []
    if any(c.isdecimal() for c in text):
        issues.append("DIGIT")
    if _contains(words, _ABBREVIATIONS):
        issues.append("UNIT_ABBREVIATION")
    if set(words).intersection(_RULES["largeNumbers"]):
        issues.append("LARGE_NUMBER")
    for i, word in enumerate(words):
        if word not in _RULES["numbers"] and not (
            word in {"lăm", "tư", "mốt"} and i and words[i - 1] == "mười"
        ):
            continue
        if words[i : i + 3] == ["một", "ngày", "nọ"]:
            continue
        if any(" ".join(words[i + 1 : i + n]) in _UNITS for n in (2, 3, 4)):
            issues.append("MEASUREMENT")
            break
    if _contains(words, _SCIENCE):
        issues.append("SCIENCE_TERM")
    return issues


def check_lesson_notes(text: str) -> list[str]:
    """Check four sentence slots. Reviewers verify the meaning of each slot in IDEA_KINDS order."""
    sentences = [s.strip() for s in re.split(r"[.!?…\n]+", text) if s.strip()]
    issues = []
    if len(sentences) != len(IDEA_KINDS):
        issues.append("IDEA_COUNT")
    for sentence in sentences:
        if len(sentence.split()) > 10:
            issues.append("IDEA_TOO_LONG")
        issues.extend(check_fact_text(sentence))
        if set(_words(sentence)).intersection(_RULES["aboveFive"]):
            issues.append("COUNT_ABOVE_FIVE")
    return list(dict.fromkeys(issues))
