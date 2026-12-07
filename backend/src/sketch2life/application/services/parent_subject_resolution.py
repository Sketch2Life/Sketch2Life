"""What the product knows about a drawing subject an adult typed (FEAT-100 R0 and R1).

The typed words are always kept. Rules decide the clear cases, then the catalog, then a model
where one is given. A model's answer is checked by the same rules, and its name for the thing is
used for lookups only.
"""

from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import Any, Final, Protocol

from sketch2life.application.services.parent_topic_suggestions import ParentTopicSuggestionService
from sketch2life.domain.subject_kind import SAFE_CHOICES, SubjectKind, by_rules
from sketch2life.domain.subject_name import core, spoken

_LOG: Final = logging.getLogger(__name__)
_LOOKED_UP: Final = (SubjectKind.REAL, SubjectKind.IMAGINARY)
_FITS: Final = ("FITS", "OTHER_TOPIC", "NOT_CHECKED")
_CHOICES: Final = 3


class SubjectReader(Protocol):
    def read(self, *, topic: str | None, subject: str) -> Mapping[str, Any]:
        """``kind``, ``canonical_vi``, ``topic_fit`` and ``suggestions`` for the subject."""


def _message(kind: SubjectKind, fit: str, subject: str, other: str | None) -> str:
    if kind is SubjectKind.UNSUITABLE:
        return "Chủ thể này chưa phù hợp cho trẻ. Bạn chọn một gợi ý hoặc nhập tên khác."
    if kind is SubjectKind.PERSON:
        return "Đã giữ đúng chữ bạn nhập. Với người thân, video chỉ kể chuyện và quan sát tranh."
    if kind is SubjectKind.UNCLEAR:
        return "Chưa rõ bé muốn vẽ gì. Chọn một gợi ý, hoặc cứ giữ chữ bạn đã nhập."
    if fit == "OTHER_TOPIC":
        where = f"thường thuộc chủ đề {other}" if other else "có vẻ thuộc chủ đề khác"
        return f"“{subject}” {where}. Bạn vẫn có thể vẽ, hoặc đổi chủ đề."[:240]
    if kind is SubjectKind.IMAGINARY:
        return "Đây là điều tưởng tượng, video sẽ kể như một câu chuyện."
    return "Đã giữ đúng chữ bạn nhập. Bạn có thể tiếp tục."


class ParentSubjectResolutionService:
    def __init__(
        self,
        *,
        reader: SubjectReader | None = None,
        topics: ParentTopicSuggestionService | None = None,
    ) -> None:
        self._reader = reader
        self._topics = topics or ParentTopicSuggestionService()

    def resolve(
        self, *, topic_id: str | None, topic: str | None, subject: str
    ) -> dict[str, Any]:
        typed = " ".join(subject.split())
        label = " ".join((topic or "").split()) or None
        category = (
            self._topics.resolve_topic(topic_id=topic_id, topic=label) if label else None
        )
        kind = by_rules(typed)
        if kind in (SubjectKind.UNSUITABLE, SubjectKind.PERSON):
            return self._answer(typed, kind, "RULES")
        if kind is SubjectKind.UNCLEAR:
            return self._answer(
                typed, kind, "RULES", suggestions=self._topics.subject_names(category)
            )
        homes = self._topics.topics_naming(typed)
        if homes:
            fit, other = self._fit(category, homes)
            known = kind or SubjectKind.REAL
            return self._answer(typed, known, "CATALOG", fit=fit, other=other, name=core(typed))
        if kind is SubjectKind.IMAGINARY:
            return self._answer(typed, kind, "RULES", name=core(typed))
        return self._read(typed, label)

    @staticmethod
    def _fit(category: str | None, homes: list[tuple[str, str]]) -> tuple[str, str | None]:
        if category is None:
            return "NOT_CHECKED", None
        if any(key == category for key, _title in homes):
            return "FITS", None
        return "OTHER_TOPIC", homes[0][1]

    def _read(self, typed: str, topic: str | None) -> dict[str, Any]:
        unknown = self._answer(typed, SubjectKind.UNKNOWN, "NONE")
        if self._reader is None:
            return unknown
        try:
            found = self._reader.read(topic=topic, subject=typed)
            kind = SubjectKind(found["kind"])
            name = " ".join(str(found["canonical_vi"]).split())[:80]
            fit = found["topic_fit"] if topic else "NOT_CHECKED"
            if fit not in _FITS:
                return unknown
            suggestions = [str(item) for item in found["suggestions"]]
        except Exception as error:  # a model that fails or answers oddly never blocks the adult
            _LOG.warning("subject_reading_unavailable error=%s", type(error).__name__)
            return unknown
        strict = by_rules(name) if name else None
        if strict in (SubjectKind.UNSUITABLE, SubjectKind.PERSON):
            kind = strict
        if kind is SubjectKind.UNKNOWN:
            return unknown
        if set(spoken(name)) < set(spoken(core(typed))):
            name = core(typed)  # "cá" for "cá sấu" is another animal
        return self._answer(
            typed,
            kind,
            "AI",
            fit=fit if kind in _LOOKED_UP else "NOT_CHECKED",
            name=name or core(typed),
            suggestions=suggestions,
        )

    @staticmethod
    def _answer(
        subject: str,
        kind: SubjectKind,
        source: str,
        *,
        fit: str = "NOT_CHECKED",
        other: str | None = None,
        name: str | None = None,
        suggestions: list[str] | tuple[str, ...] = (),
    ) -> dict[str, Any]:
        if kind is SubjectKind.UNSUITABLE:
            choices = list(SAFE_CHOICES)
        else:
            choices = list(
                dict.fromkeys(
                    cleaned
                    for item in suggestions
                    if 2 <= len(cleaned := " ".join(item.split())) <= 80
                    and by_rules(cleaned) in (None, SubjectKind.IMAGINARY)
                )
            )[:_CHOICES]
            if kind is SubjectKind.UNCLEAR and not choices:
                choices = list(SAFE_CHOICES)
        return {
            "subject": subject,
            "kind": kind.value,
            "source": source,
            "topic_fit": fit,
            "other_topic_vi": other,
            "lookup_name": name if kind in _LOOKED_UP and name else None,
            "suggestions": choices,
            "can_continue": kind is not SubjectKind.UNSUITABLE,
            "message_vi": _message(kind, fit, subject, other),
        }


__all__ = ["ParentSubjectResolutionService", "SubjectReader"]
