"""A checked card for any subject: stored, else built from a source, else from a wider group.

FEAT-100 R2. Nothing found, a failure or too much time all answer ``None``: the story then
speaks only of what is in the drawing.
"""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, datetime
from typing import Any, Final, Protocol

from sketch2life.domain.open_knowledge import (
    MIN_FACTS,
    RULES_VERSION,
    CheckedCard,
    SourcePage,
    check_facts,
    facts_for_age,
    subject_key,
)

_LOG: Final = logging.getLogger(__name__)


class KnowledgeSource(Protocol):
    def pages(self, query: str) -> Sequence[SourcePage]:
        """Pages that may be about ``query``; nothing else about the request is sent."""


class KnowledgeExtractor(Protocol):
    model: str

    def extract(
        self, *, subject: str, wider: str | None, pages: Sequence[SourcePage]
    ) -> Mapping[str, Any]:
        """``page_title`` ("" when no page fits), ``group_vi`` and checked candidate ``facts``."""


class CheckedCardStore(Protocol):
    def get(self, key: str) -> CheckedCard | None: ...

    def withdrawn(self, key: str) -> bool: ...

    def save(self, card: CheckedCard) -> None: ...


def _enough(card: CheckedCard, age_months: int) -> bool:
    return bool(
        facts_for_age(card.facts, age_months=age_months, count=MIN_FACTS + 2, features=())
    )


class OpenKnowledgeService:
    def __init__(
        self,
        *,
        source: KnowledgeSource | None,
        extractor: KnowledgeExtractor | None,
        store: CheckedCardStore,
        banned: Callable[[str], bool],
        budget_seconds: float = 60.0,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._source = source
        self._extractor = extractor
        self._store = store
        self._banned = banned
        self._budget = budget_seconds
        self._clock = clock
        self._guard = threading.Lock()
        self._building: dict[str, threading.Lock] = {}  # one builder of a subject at a time

    def card_for(self, name: str, *, age_months: int) -> CheckedCard | None:
        key = subject_key(name)
        if not key or len(key) > 120:
            return None
        with self._guard:
            lock = self._building.setdefault(key, threading.Lock())
        with lock:  # a second asker waits and then finds the stored card
            return self._card(key, age_months)

    def _card(self, key: str, age_months: int) -> CheckedCard | None:
        try:
            if self._store.withdrawn(key):
                return None
            stored = self._store.get(key)
            if stored is not None and _enough(stored, age_months):
                return stored
        except Exception as error:  # without the store a card can still be built
            _LOG.warning("knowledge_store_unavailable error=%s", type(error).__name__)
        if self._source is None or self._extractor is None:
            return None
        try:
            return self._built(key, age_months)
        except Exception as error:  # knowledge never blocks a story
            _LOG.warning("knowledge_build_failed error=%s", type(error).__name__)
            return None

    def _built(self, key: str, age_months: int) -> CheckedCard | None:
        started = self._clock()
        wider: str | None = None
        for _attempt in ("subject", "group"):
            pages = list(self._source.pages(wider or key))
            if not pages or (wider is None and self._clock() - started >= self._budget):
                return None
            answer = self._extractor.extract(subject=key, wider=wider, pages=pages)
            matched = answer["page_title"]
            facts, refused = check_facts(
                [
                    fact
                    for fact in answer["facts"]
                    if isinstance(fact, Mapping) and matched and fact.get("page_title") == matched
                ],
                pages,
                group=wider is not None,
                banned=self._banned,
            )
            _LOG.info(
                "knowledge_checked level=%s kept=%d refused=%s",
                "GROUP" if wider else "SUBJECT", len(facts), ",".join(sorted(refused)) or "none",
            )
            card = CheckedCard(
                subject_key=key,
                level="GROUP" if wider else "SUBJECT",
                group_vi=wider,
                facts=tuple(facts),
                model=self._extractor.model,
                rules_version=RULES_VERSION,
                created_at=datetime.now(UTC).isoformat(timespec="seconds"),
            )
            if _enough(card, age_months):
                self._keep(card)
                return card
            if wider is not None:
                return None
            wider = subject_key(str(answer.get("group_vi") or ""))
            if not wider or wider == key or self._clock() - started >= self._budget:
                return None
        return None

    def _keep(self, card: CheckedCard) -> None:
        try:
            self._store.save(card)
        except Exception as error:  # the card still serves this story
            _LOG.warning("knowledge_store_unavailable error=%s", type(error).__name__)


__all__ = ["CheckedCardStore", "KnowledgeExtractor", "KnowledgeSource", "OpenKnowledgeService"]
