"""The facts of a pipeline story, chosen by the backend (FEAT-101 P1).

A story marked for the pipeline gets its facts here, before the story model writes: from a checked
card of the subject when one can be had, else sentences made by code from the drawing the adult
confirmed. The story model receives them as given facts, so their words cannot change. A knowledge
failure never blocks a story.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Final, Protocol

from sketch2life.application.video_pipeline.story_timeline import has_banned_word
from sketch2life.domain.knowledge_card import KnowledgeCard, KnowledgeFact
from sketch2life.domain.open_knowledge import MIN_FACTS, CheckedCard, CheckedFact, facts_for_age
from sketch2life.domain.subject_name import core, spoken

_LOG: Final = logging.getLogger(__name__)
CHECKED: Final = "CHECKED"
OBSERVATION: Final = "OBSERVATION"
_MOST_FEATURE_WORDS: Final = 8
_MOST_FEATURE_LETTERS: Final = 40
# A story tells at most four ideas: a lesson with that many sentences needs no card.
_LESSON_SENTENCES: Final = 4
_MOST_NOTE_LETTERS: Final = 5000
_AHEAD_AGE_MONTHS: Final = 60  # the age a card is made for before the child's age is at hand


class Cards(Protocol):
    def card_for(self, name: str, *, age_months: int) -> CheckedCard | None: ...


class ApprovedCards(Protocol):
    def approved_for_subject(self, subject_label: str) -> KnowledgeCard | None: ...


@dataclass(frozen=True, slots=True)
class Enriched:
    worker_input: Mapping[str, Any]
    # fact id -> {"title", "url", "quote"} of each looked-up sentence
    sources: Mapping[str, Mapping[str, str]] = field(default_factory=dict)


def _fact(number: int, kind: str, part: str | None, text: str, term: str) -> dict[str, Any]:
    return {"id": f"f{number}", "kind": kind, "part": part, "text": text, "key_terms": [term]}


def _usable(feature: str) -> bool:
    return (
        0 < len(feature) <= _MOST_FEATURE_LETTERS
        and 0 < len(spoken(feature)) <= _MOST_FEATURE_WORDS
        and "?" not in feature
        and not has_banned_word(feature)
    )


def observation_facts(
    subject: str, features: Sequence[str], *, count: int
) -> list[dict[str, Any]]:
    """Sentences that only say what the adult confirmed: the name and what the drawing shows."""

    name = " ".join(subject.split())
    called = f"{name[:1].upper()}{name[1:]}"
    short = core(name)
    term = short if short and short in name.casefold() else name
    seen = list(
        dict.fromkeys(
            cleaned
            for feature in features
            if "?" not in str(feature)
            if _usable(cleaned := " ".join(str(feature).split()).strip(" .,;!"))
        )
    )[: max(0, count - 1)]
    sentences = [("WHAT_IT_IS", None, f"Bức vẽ có hình {name}.", term)]
    ways_to_look = ("Bức vẽ cho thấy {part}.",)
    sentences += [
        ("PART", part, ways_to_look[index % len(ways_to_look)].format(part=part), part)
        for index, part in enumerate(seen)
    ]
    # A sentence about the picture leads the story to frames and rooms: only to reach the minimum.
    closing = [
        ("USE", None, f"Bức tranh này vẽ {name}.", term),
        ("USE", None, f"{called} đang ở trong bức tranh.", term),
    ]
    sentences += closing[: max(0, MIN_FACTS - len(sentences))]
    return [_fact(number, *sentence) for number, sentence in enumerate(sentences, start=1)]


def _longest(worker_input: Mapping[str, Any], block: Mapping[str, Any]) -> int:
    """The longest fact the writer tells in a plot scene: shorter for a preschool child."""

    age = int(worker_input["child_age_months"])
    return min(10 if age < 72 else 12, int(block["max_words"]) - 6)


def _wanted(facts: Sequence[KnowledgeFact], count: int) -> list[KnowledgeFact]:
    """The name, parts and one use, ``count`` sentences at most; too few is nothing."""

    names = [fact for fact in facts if fact.kind == "WHAT_IT_IS"][:1]
    uses = [fact for fact in facts if fact.kind == "USE"][:1]
    parts = [fact for fact in facts if fact.kind == "PART"]
    chosen = [*names, *parts[: max(0, count - len(names) - len(uses))], *uses][:count]
    return chosen if len(chosen) >= MIN_FACTS else []


def _from_card(facts: Sequence[CheckedFact]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    chosen, sources = [], {}
    for number, fact in enumerate(facts, start=1):
        chosen.append(
            {
                "id": f"f{number}", "kind": fact.kind, "part": fact.part, "text": fact.text,
                "key_terms": list(fact.key_terms),
            }
        )
        sources[f"f{number}"] = {
            "title": fact.source_title, "url": fact.source_url, "quote": fact.quote,
        }
    return chosen, sources


def _sentences(text: str) -> list[str]:
    return [piece for piece in re.split(r"(?<=[.!?])\s+|\n+", text.strip()) if piece]


class StoryKnowledge:
    def __init__(self, cards: Cards | None, approved: ApprovedCards | None = None) -> None:
        self._cards = cards
        self._approved = approved

    def warm(self, subject: str, age_months: int = _AHEAD_AGE_MONTHS) -> None:
        """Look a confirmed subject up before its story is asked for, so that its card is kept."""

        if self._cards is None:
            return
        try:
            self._cards.card_for(core(subject) or subject, age_months=age_months)
        except Exception as error:  # noqa: BLE001 - only a speed-up
            _LOG.warning("story_knowledge_unavailable error=%s", type(error).__name__)

    def enrich(self, worker_input: Mapping[str, Any]) -> Enriched:
        """The story input with its facts; unchanged when it is not a pipeline story or has them.

        A card a person approved comes before a looked-up one. A lesson keeps its own notes and
        an approved card only fills the room a short lesson leaves.
        """

        block = worker_input.get("learning")
        if not isinstance(block, Mapping) or not block.get("direction") or block.get("facts"):
            return Enriched(worker_input)
        if block.get("fact_source") == "LESSON":
            return self._with_lesson(worker_input, block)
        subject = str(worker_input["confirmed_subject"])
        features = [str(item) for item in worker_input.get("visible_features") or []]
        approved = self._approved_facts(
            subject, int(worker_input["child_age_months"]), features,
            longest=_longest(worker_input, block),
        )
        # CHECKED, not CARD: the worker treats a checked sentence as knowledge it must not act out.
        chosen = _wanted(approved, block["fact_count"])
        if chosen:
            facts = [
                {"id": f"f{number}", "kind": fact.kind, "part": fact.part, "text": fact.text,
                 "key_terms": list(fact.key_terms)}
                for number, fact in enumerate(chosen, start=1)
            ]
            _LOG.info("story_knowledge source=APPROVED_CARD facts=%d", len(facts))
            learning = {**block, "facts": facts, "fact_count": len(facts), "fact_source": CHECKED}
            return Enriched({**worker_input, "learning": learning})
        card_facts = self._looked_up(
            subject, int(worker_input["child_age_months"]), block["fact_count"], features,
            # A fact is told word for word and leaves half of its scene for the story.
            longest=int(block["max_words"]) // 2,
        )
        if card_facts:
            facts, sources = _from_card(card_facts)
            source = CHECKED
        else:
            facts, sources = observation_facts(subject, features, count=block["fact_count"]), {}
            source = OBSERVATION
        _LOG.info("story_knowledge source=%s facts=%d", source, len(facts))
        learning = {**block, "facts": facts, "fact_count": len(facts), "fact_source": source}
        return Enriched({**worker_input, "learning": learning}, sources)

    def _approved_facts(
        self, subject: str, age_months: int, features: Sequence[str], *, longest: int
    ) -> list[KnowledgeFact]:
        """The sentences of the approved card that suit the child."""

        if self._approved is None:
            return []
        try:
            card = self._approved.approved_for_subject(subject)
            if card is None:
                return []
            facts = card.facts
        except Exception as error:  # noqa: BLE001 - knowledge never blocks a story
            _LOG.warning("story_knowledge_unavailable error=%s", type(error).__name__)
            return []
        # Short sentences are picked among all of the card's: drawn parts, then the older ones.
        seen = " ".join(features).casefold()
        fitting = [
            fact for fact in facts
            if fact.min_age_months <= age_months and len(fact.text.split()) <= longest
        ]
        return sorted(
            fitting,
            key=lambda fact: ((fact.part or "").casefold() not in seen, -fact.min_age_months),
        )

    def _with_lesson(
        self, worker_input: Mapping[str, Any], block: Mapping[str, Any]
    ) -> Enriched:
        """The teacher's notes first; approved sentences follow while the notes are short.

        Notes of another subject stay as they are, and so do the notes of a ready-made script,
        which the worker finds by their exact words.
        """

        notes = str(worker_input.get("lesson_subject_learning_notes") or "").strip()
        subject = str(worker_input.get("confirmed_subject") or "")
        name = (core(subject) or subject).casefold()
        said = notes.casefold()
        room = _LESSON_SENTENCES - len(_sentences(notes))
        if (
            not notes or not name or room <= 0 or block.get("script") == "READY"
            or not re.search(rf"(?<!\w){re.escape(name)}(?!\w)", said)
        ):
            return Enriched(worker_input)
        approved = self._approved_facts(
            subject, int(worker_input["child_age_months"]),
            [str(item) for item in worker_input.get("visible_features") or []],
            longest=_longest(worker_input, block),
        )
        added = [
            fact.text
            for fact in sorted(approved, key=lambda fact: fact.kind != "PART")
            if not any(
                term.casefold() in said for term in fact.key_terms if term.casefold() != name
            )
        ][:room]
        if not added:
            return Enriched(worker_input)
        ended = notes if notes.endswith((".", "!", "?")) else f"{notes}."
        joined = " ".join([ended, *added])
        if len(joined) > _MOST_NOTE_LETTERS:
            return Enriched(worker_input)
        _LOG.info("story_knowledge source=LESSON card_sentences=%d", len(added))
        return Enriched({**worker_input, "lesson_subject_learning_notes": joined})

    def _looked_up(
        self, subject: str, age_months: int, count: int, features: Sequence[str], *, longest: int
    ) -> list[CheckedFact]:
        if self._cards is None:
            return []
        try:
            card = self._cards.card_for(core(subject) or subject, age_months=age_months)
        except Exception as error:  # noqa: BLE001 - knowledge never blocks a story
            _LOG.warning("story_knowledge_unavailable error=%s", type(error).__name__)
            return []
        if card is None:
            return []
        short = tuple(fact for fact in card.facts if len(fact.text.split()) <= longest)
        return facts_for_age(short, age_months=age_months, count=count, features=features)


__all__ = ["CHECKED", "OBSERVATION", "Enriched", "StoryKnowledge", "observation_facts"]
