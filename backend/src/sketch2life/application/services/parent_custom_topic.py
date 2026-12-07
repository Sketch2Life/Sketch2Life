"""Subject cards for a topic an adult typed (FEAT-100 R1). The answer is never empty."""

from __future__ import annotations

import hashlib
import logging
from collections.abc import Iterable, Mapping
from typing import Any, Final, Protocol
from uuid import UUID

from sketch2life.domain.subject_kind import SAFE_CHOICES, SubjectKind, by_rules
from sketch2life.domain.subject_name import spoken

_LOG: Final = logging.getLogger(__name__)
_CARDS: Final = 3
_SHOWN: Final = (None, SubjectKind.IMAGINARY)


class TopicSuggester(Protocol):
    def suggest(self, *, topic: str, excluded: list[str]) -> list[Mapping[str, Any]]:
        """Cards with ``title_vi``, ``guide_subject`` and ``relation_to_topic_vi``."""


def _key(text: str) -> str:
    return " ".join(spoken(text))


def _card(title: str, subject: str, relation: str) -> dict[str, str]:
    digest = hashlib.sha256(_key(subject).encode("utf-8")).hexdigest()[:12]
    return {
        "subject_id": f"custom-{digest}",
        "title_vi": title[:80],
        "guide_subject": subject[:120],
        "relation_to_topic_vi": relation[:120],
    }


def _safe(excluded: set[str]) -> list[dict[str, str]]:
    cards = [
        _card(name.capitalize(), name, "Một gợi ý dễ vẽ.") for name in SAFE_CHOICES
    ]
    unseen = [card for card in cards if _key(card["guide_subject"]) not in excluded]
    return unseen or cards


class ParentCustomTopicService:
    def __init__(self, *, suggester: TopicSuggester | None = None) -> None:
        self._suggester = suggester

    def cards(
        self,
        *,
        draft_id: UUID,
        request_id: UUID,
        topic: str,
        excluded_subjects: Iterable[str],
    ) -> dict[str, Any]:
        label = " ".join(topic.split())
        if not 2 <= len(label) <= 120:
            raise ValueError("PARENT_TOPIC_INPUT_INVALID")
        shown = [" ".join(item.split()) for item in excluded_subjects]
        excluded = {_key(item) for item in shown}
        kind = by_rules(label)
        message = "Chọn một thẻ, hoặc tự nhập điều bé muốn vẽ."
        if kind is SubjectKind.UNSUITABLE:
            source, cards = "TOPIC_FALLBACK", _safe(excluded)
            message = "Chủ đề này chưa phù hợp cho trẻ. Dưới đây là vài gợi ý khác."
        else:
            source, cards = "QWEN_DRAFT", self._drafted(label, kind, shown, excluded)
            if not cards:
                source = "TOPIC_FALLBACK"
                if _key(label) in excluded:
                    cards = _safe(excluded)
                else:
                    cards = [_card(label.capitalize(), label, "Chính chủ đề bạn đã nhập.")]
        digest = hashlib.sha256(_key(label).encode("utf-8")).hexdigest()[:12]
        return {
            "contract": "ParentCustomTopicCardsV1",
            "request_id": request_id,
            "draft_id": draft_id,
            "topic_id": f"custom-{digest}",
            "topic": label,
            "source": source,
            "review_required": True,
            "cards": cards,
            "message_vi": message,
        }

    def _drafted(
        self, topic: str, kind: SubjectKind | None, shown: list[str], excluded: set[str]
    ) -> list[dict[str, str]]:
        if self._suggester is None or kind is SubjectKind.PERSON:
            return []
        try:
            offered = self._suggester.suggest(topic=topic, excluded=shown[:24])
            cards: dict[str, dict[str, str]] = {}
            for item in offered:
                title, subject, relation = (
                    " ".join(str(item[name]).split())
                    for name in ("title_vi", "guide_subject", "relation_to_topic_vi")
                )
                if (
                    min(len(title), len(subject), len(relation)) < 2
                    or by_rules(subject) not in _SHOWN
                    or by_rules(title) not in _SHOWN
                    or {_key(subject), _key(title)} & excluded
                ):
                    continue
                cards.setdefault(_key(subject), _card(title, subject, relation))
        except Exception as error:  # the typed topic still becomes a card
            _LOG.warning("topic_suggestions_unavailable error=%s", type(error).__name__)
            return []
        return list(cards.values())[:_CARDS]


__all__ = ["ParentCustomTopicService", "TopicSuggester"]
