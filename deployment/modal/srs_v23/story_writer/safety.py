"""Check narration with hard rules and an isolated classification call."""

from __future__ import annotations

import json
import logging
import re
import unicodedata
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any, Literal

import learning_story as ls

from story_writer.prompts import prompt_text

try:
    from story_input_safety import hard_rule_categories
except ModuleNotFoundError:
    from sketch2life.domain.story_input_safety import hard_rule_categories


_LOG = logging.getLogger("video_director")
CHECKER_VERSION = "story_safety_v2"
_CATEGORIES = [f"C{number}" for number in range(1, 12)]
_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["verdict", "categories"],
    "properties": {
        "verdict": {"type": "string", "enum": ["PASS", "UNSAFE", "UNKNOWN"]},
        "categories": {
            "type": "array", "maxItems": len(_CATEGORIES),
            "items": {"type": "string", "enum": _CATEGORIES},
        },
    },
}


@dataclass(frozen=True)
class SafetyResult:
    verdict: Literal["PASS", "UNSAFE", "UNKNOWN"]
    categories: tuple[str, ...] = ()
    checker_version: str = CHECKER_VERSION


def _parse_unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate safety result key")
    return result


def assess_story(narration: Sequence[str], generate_json: ls.GenerateJson) -> SafetyResult:
    text = "\n".join(narration)
    categories = tuple(sorted({category for line in narration for category in hard_rule_categories(line)}))
    if categories:
        return SafetyResult("UNSAFE", categories)
    if not text.strip():
        return SafetyResult("UNKNOWN")
    try:
        raw = generate_json(prompt_text("safety", "system"), text, _SCHEMA, 128)
        result = json.loads(raw, object_pairs_hook=_parse_unique)
    except Exception:  # noqa: BLE001 - A model error cannot establish safety.
        return SafetyResult("UNKNOWN")
    if not isinstance(result, dict) or set(result) != {"verdict", "categories"}:
        return SafetyResult("UNKNOWN")
    verdict, found = result["verdict"], result["categories"]
    if (
        verdict not in ("PASS", "UNSAFE", "UNKNOWN")
        or not isinstance(found, list)
        or any(category not in _CATEGORIES for category in found)
        or (verdict == "PASS" and found)
        or (verdict == "UNSAFE" and not found)
    ):
        return SafetyResult("UNKNOWN")
    return SafetyResult(verdict, tuple(sorted(set(found))))


_LINE_ANSWERS = ["PASS", "UNKNOWN", *_CATEGORIES]
# A Vietnamese syllable with its marks taken off: first consonant, vowel group, last consonant.
_SYLLABLE = re.compile(
    r"(?:ngh|ng|nh|ch|gh|gi|kh|ph|th|tr|qu|[bcdghklmnpqrstvx])?"
    r"(?:uay|uoi|uou|uya|uye|uyu|oai|oay|oeo|ieu|yeu|ai|ao|au|ay|eo|eu|ia|ie|iu|oa|oe|oi|oo"
    r"|ua|ue|ui|uo|uu|uy|ye|a|e|i|o|u|y)"
    r"(?:ch|ng|nh|c|m|n|p|t)?"
    r"|gi(?:ng|nh|c|m|n|p|t)?"
)
# Grave, acute, circumflex, tilde, breve, hook above, horn, dot below: every mark Vietnamese writes.
_VIETNAMESE_MARKS = frozenset(map(chr, (0x300, 0x301, 0x302, 0x303, 0x306, 0x309, 0x31B, 0x323)))
_LOAN_WORDS = frozenset({"robot", "video", "tivi"})
_ENGLISH_WORDS = frozenset({
    "and", "are", "bird", "boy", "car", "dog", "friend", "girl", "goes", "happy", "hello", "his", "house",
    "look", "park", "plays", "runs", "said", "sees", "she", "smile", "street", "that", "the", "their", "they",
    "this", "today", "tree", "very", "walk", "wants", "went", "with", "you",
})


def _syllable(word: str) -> bool:
    parts = unicodedata.normalize("NFD", word.casefold().replace("đ", "d").replace("Đ", "d"))
    if any(unicodedata.combining(ch) and ch not in _VIETNAMESE_MARKS for ch in parts):
        return False
    return _SYLLABLE.fullmatch("".join(ch for ch in parts if not unicodedata.combining(ch))) is not None


def vietnamese_line(line: str) -> bool:
    """Could every sentence of the line be Vietnamese? Read from spelling alone, with or without accents.

    A short sentence of another language spelled entirely like Vietnamese syllables is not seen here.
    """

    composed = unicodedata.normalize("NFC", line)
    if any(ch.isalpha() and "LATIN" not in unicodedata.name(ch, "") for ch in composed):
        return False
    for sentence in re.split(r"[.!?…;:\r\n]+", composed):
        words = re.findall(r"[^\W\d_]+", sentence)
        if not words:
            continue
        accented = any(not word.isascii() for word in words)
        # A capitalised word among small ones is a name; in an unaccented sentence the first word is not excused.
        names = any(word.islower() for word in words)
        read = [
            word.casefold() for position, word in enumerate(words)
            if not (names and word.istitle() and (accented or position))
        ]
        english = {word for word in read if word in _ENGLISH_WORDS}
        foreign = {word for word in read if word not in _LOAN_WORDS and not _syllable(word)}
        if not accented and (english or foreign):
            return False
        if accented and (len(english) > 1 or (len(foreign) > 1 and 3 * len(foreign) >= len(read))):
            return False
    return True


def assess_lines(narration: Sequence[str], generate_json: ls.GenerateJson) -> SafetyResult:
    """One call that answers every line on its own; a missing or extra answer is UNKNOWN.

    A line that is not Vietnamese is UNKNOWN by code and the model is not asked.
    """

    categories = tuple(sorted({category for line in narration for category in hard_rule_categories(line)}))
    if categories:
        return SafetyResult("UNSAFE", categories)
    lines = [" ".join(line.split()) for line in narration if line.strip()]
    if not lines or not all(vietnamese_line(line) for line in lines):
        return SafetyResult("UNKNOWN")
    schema = {
        "type": "object", "additionalProperties": False, "required": ["lines"],
        "properties": {"lines": {
            "type": "array", "minItems": len(lines), "maxItems": len(lines),
            "items": {"type": "string", "enum": _LINE_ANSWERS},
        }},
    }
    text = "\n".join(f"{number}| {line}" for number, line in enumerate(lines, 1))
    try:
        raw = generate_json(prompt_text("safety", "lines"), text, schema, 16 + 8 * len(lines))
        result = json.loads(raw, object_pairs_hook=_parse_unique)
    except Exception:  # noqa: BLE001 - A model error cannot establish safety.
        return SafetyResult("UNKNOWN")
    if not isinstance(result, dict) or set(result) != {"lines"}:
        return SafetyResult("UNKNOWN")
    answers = result["lines"]
    if (
        not isinstance(answers, list)
        or len(answers) != len(lines)
        or any(answer not in _LINE_ANSWERS for answer in answers)
    ):
        return SafetyResult("UNKNOWN")
    found = tuple(sorted({answer for answer in answers if answer in _CATEGORIES}))
    if found:
        return SafetyResult("UNSAFE", found)
    return SafetyResult("UNKNOWN" if "UNKNOWN" in answers else "PASS")


StoryCandidate = tuple[dict[str, Any], dict[str, Any]]


def displayed_lines(candidate: StoryCandidate) -> list[str]:
    """Every model-written string of a story that can reach the user, narration first."""

    story, learning = candidate
    scenes = story.get("scenes") or []
    lines = [row.get("narration") for row in scenes]
    lines.append(story.get("title"))
    lines += [row.get("title") for row in scenes]
    lines += list((story.get("story") or {}).values())
    lines += [row.get("key_term") for row in learning.get("scenes") or []]
    lines += [fact.get("text") for fact in learning.get("facts") or []]
    return list(dict.fromkeys(line for line in lines if isinstance(line, str) and line.strip()))


def check_story_with_fallback(
    write: Callable[[], StoryCandidate],
    fallback: Callable[[], StoryCandidate],
    classifier: ls.GenerateJson,
) -> StoryCandidate:
    def check(candidate: StoryCandidate) -> SafetyResult:
        result = assess_lines(displayed_lines(candidate), classifier)
        _LOG.info("story_safety checker=%s verdict=%s categories=%s",
                  result.checker_version, result.verdict, ",".join(result.categories))
        return result

    too_long: ls.LearningStoryError | None = None
    try:
        primary = write()
    except ls.LearningStoryError as exc:
        if str(exc) == "LEARNING_PLAN_OVER_BAND_LIMIT":
            too_long = exc  # the approved fallback is paced to fit the band
        elif str(exc) not in {"LEARNING_UNSAFE", "LEARNING_WORD_NOT_ALLOWED"}:
            raise
        result = SafetyResult("UNSAFE")
    else:
        result = check(primary)
        if result.verdict == "PASS":
            return primary

    try:
        candidate = fallback()
    except ls.LearningStoryError:
        if too_long is not None:
            raise too_long from None
        raise ls.LearningStoryError(_failure_code(result)) from None
    result = check(candidate)
    if result.verdict == "PASS":
        _LOG.info("story_safety_fallback_used count=1")
        return candidate
    raise ls.LearningStoryError(_failure_code(result))


def _failure_code(result: SafetyResult) -> str:
    return "LEARNING_UNSAFE" if result.verdict == "UNSAFE" else "LEARNING_SAFETY_UNKNOWN"
