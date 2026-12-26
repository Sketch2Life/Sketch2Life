"""The spoken sentences of one scene as beats, each knowing the fact it tells (FEAT-099 P5).

Pure code.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Mapping, Sequence
from typing import Any

from sketch2life.domain.drawn_part_words import PART_WORDS
from sketch2life.domain.layer_scene import Beat

# A sentence of the story that says the subject has a part ("Cồ có cái mào đỏ.") shows that part,
# like a taught fact does: the child hears its name while it is pointed at.
_HAS_PART = re.compile(
    r"(?<!\w)có (?:cái |chiếc |đôi |một |hai )?("
    + "|".join(sorted((re.escape(word) for word in PART_WORDS), key=len, reverse=True))
    + r")(?!\w)"
)


def _normal(value: str) -> str:
    return " ".join(unicodedata.normalize("NFC", value).casefold().split())


def scene_facts(learning: Mapping[str, Any], scene_index: int) -> list[Mapping[str, Any]]:
    """The facts a scene of a stored learning script teaches: its first and, if any, its second."""

    entry = next(
        (item for item in learning.get("scenes", ()) if item.get("scene_index") == scene_index), {}
    )
    told = (entry.get("fact_id"), entry.get("also_fact_id"))
    return [fact for fact in learning.get("facts", ()) if fact.get("id") in told]


def scene_beats(
    clauses: Sequence[tuple[Any, ...]],
    facts: Sequence[Mapping[str, Any]], *, visible_parts: bool = False
) -> tuple[Beat, ...]:
    """``clauses`` are ``(text, start_ms, end_ms)``, with when each word is heard as a fourth
    value where the voice was read and when a joined call is loud as a fifth; each fact goes
    to the one that says the most of its key terms (the first of equals). A sentence telling no
    fact is a beat without one, unless it says the subject has a part, which it then shows
    where the parts a drawing shows are known (``visible_parts``).
    """

    if not clauses:
        return ()
    texts = [_normal(clause[0]) for clause in clauses]
    # Speech is timed in clauses, including splits at commas within one sentence.
    sentence_ends: list[int | None] = [None] * len(clauses)
    sentence_end = clauses[-1][2]
    for index in range(len(clauses) - 1, -1, -1):
        text, _, end = clauses[index][:3]
        if text.rstrip().endswith((".", "!", "?", "…")):
            sentence_end = end
        if sentence_end > end:
            sentence_ends[index] = sentence_end

    told: dict[int, list[Mapping[str, Any]]] = {}
    for fact in facts:
        terms = [_normal(term) for term in fact.get("key_terms", ()) if term]
        part = _normal(str(fact.get("part") or ""))
        scores = [
            (len(terms) + 1 if text == _normal(str(fact.get("text") or "")) else sum(term in text for term in terms))
            if not part or re.search(rf"\b{re.escape(part)}\b", text) else 0
            for text in texts
        ]
        best = max(scores)
        if best:
            told.setdefault(scores.index(best), []).append(fact)
    beats: list[Beat] = []
    for number, clause in enumerate(clauses):
        text, start, end = clause[:3]
        words = clause[3] if len(clause) > 3 else ()
        calls = clause[4] if len(clause) > 4 else ()
        if number not in told:
            has = _HAS_PART.search(_normal(text)) if visible_parts else None
            beats.append(
                Beat(text, start, end, "PART", has.group(1), visible_parts,
                     sentence_end_ms=sentence_ends[number], words_ms=words, calls_ms=calls)
                if has else Beat(text, start, end, words_ms=words, calls_ms=calls)
            )
        beats += [
            Beat(text, start, end, fact.get("kind"), fact.get("part"), visible_parts,
                 sentence_end_ms=sentence_ends[number], words_ms=words, calls_ms=calls)
            for fact in told.get(number, ())
        ]
    return tuple(beats)


__all__ = ["scene_beats", "scene_facts"]
