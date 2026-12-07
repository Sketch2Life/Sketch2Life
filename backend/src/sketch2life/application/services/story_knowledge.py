"""The facts of a pipeline story, chosen by the backend (FEAT-101 P1).

A story marked for the pipeline gets its facts here, before the story model writes: from a checked
card of the subject when one can be had, else sentences made by code from the drawing the adult
confirmed. The story model receives them as given facts, so their words cannot change. A knowledge
failure never blocks a story.
"""

from __future__ import annotations

import logging
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Final, Protocol

from sketch2life.application.video_pipeline.story_timeline import has_banned_word
from sketch2life.domain.open_knowledge import MIN_FACTS, CheckedCard, CheckedFact, facts_for_age
from sketch2life.domain.subject_name import core, spoken

_LOG: Final = logging.getLogger(__name__)
CHECKED: Final = "CHECKED"
OBSERVATION: Final = "OBSERVATION"
_MOST_FEATURE_WORDS: Final = 8
_MOST_FEATURE_LETTERS: Final = 40
_AHEAD_AGE_MONTHS: Final = 60  # the age a card is made for before the child's age is at hand


class Cards(Protocol):
    def card_for(self, name: str, *, age_months: int) -> CheckedCard | None: ...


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


class StoryKnowledge:
    def __init__(self, cards: Cards | None) -> None:
        self._cards = cards

    def warm(self, subject: str, age_months: int = _AHEAD_AGE_MONTHS) -> None:
        """Look a confirmed subject up before its story is asked for, so that its card is kept."""

        if self._cards is None:
            return
        try:
            self._cards.card_for(core(subject) or subject, age_months=age_months)
        except Exception as error:  # noqa: BLE001 - only a speed-up
            _LOG.warning("story_knowledge_unavailable error=%s", type(error).__name__)

    def enrich(self, worker_input: Mapping[str, Any]) -> Enriched:
        """The story input with its facts; unchanged when it is not a pipeline story or has them."""

        block = worker_input.get("learning")
        if (
            not isinstance(block, Mapping)
            or not block.get("direction")
            or block.get("facts")
            or block.get("fact_source") == "LESSON"
        ):
            return Enriched(worker_input)
        subject = str(worker_input["confirmed_subject"])
        features = [str(item) for item in worker_input.get("visible_features") or []]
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
