"""Catalog-backed Parent topic cards and adult-confirmed drawing subjects."""

from __future__ import annotations

import hashlib
import re
import unicodedata
from typing import Any, Protocol
from uuid import UUID

from sketch2life.contracts.schemas.parent_topic_suggestions import (
    ParentCustomSubjectValidationV1,
    ParentDrawingSubjectSuggestionSetV1,
    ParentTopicSuggestionSetV1,
)
from sketch2life.domain.subject_name import names_it
from sketch2life.resources.parent_topic_catalog_vi_v3 import CATALOG_REVISION, TOPICS

_ROWS: tuple[dict[str, Any], ...] = tuple(dict(row) for row in TOPICS)
_TOPICS: dict[str, dict[str, Any]] = {
    row["topic_id"]: {
        "title_vi": row["title_vi"],
        "description_vi": row["description_vi"],
        "aliases": row["aliases"],
        "subjects": tuple(
            (subject_id, title, guide_subject, aliases, relation)
            for subject_id, title, guide_subject, relation, aliases in row["subjects"]
        ),
    }
    for row in _ROWS
}


def _parent_id(stored_id: str) -> str:
    """The Parent contract allows only ``a-z0-9-`` in ids; the guide store uses ``_``."""

    return stored_id.replace("_", "-")


class TopicSources(Protocol):
    """What the guide data adds to the curated catalog. The outer layer registers it (the
    application layer imports no outer layer)."""

    def voiced_subject_ids(self) -> set[str]: ...

    def approved_platform_subjects(self) -> list[dict[str, Any]]: ...

    def topic_names(self) -> dict[str, str]: ...


_SOURCES: TopicSources | None = None


def register_topic_sources(sources: TopicSources | None) -> None:
    global _SOURCES
    _SOURCES = sources


def _all_topics() -> dict[str, dict[str, Any]]:
    """The curated topics plus what admins approved (FEAT-113): a topic made on approval and the new subjects of any topic.

    Only subjects approved for the whole platform count; a school's own subject stays with that school's teachers."""

    topics = {key: {**value, "subjects": tuple(value["subjects"])} for key, value in _TOPICS.items()}
    sources = _SOURCES
    if sources is None:
        return topics
    try:
        # A curated subject without a voiced pack (the parked ones) would open the plain old guide: no photos, clips or voice.
        voiced = sources.voiced_subject_ids()
        for value in topics.values():
            value["subjects"] = tuple(s for s in value["subjects"] if _parent_id(s[0]).replace("-", "_") in voiced)
    except Exception:  # noqa: BLE001 - no pack library: keep the whole catalog rather than offer nothing
        pass
    try:
        approved = sources.approved_platform_subjects()
        names = sources.topic_names()
    except Exception:  # noqa: BLE001 - no guide store configured: the curated topics still work
        return topics
    for subject in approved:
        key = _parent_id(subject["topic_id"])
        if key not in topics:
            if subject["topic_id"] not in names:
                continue
            topics[key] = {"title_vi": names[subject["topic_id"]], "description_vi": "Chủ đề thầy cô thêm cho bé",
                           "aliases": (names[subject["topic_id"]],), "subjects": ()}
        name = subject["name_vi"]
        topics[key]["subjects"] = (*topics[key]["subjects"],
                                   (_parent_id(subject["subject_id"]), name, name, (name,), None))
    return topics


def pick_three(candidates: tuple[str, ...], seed: str, avoid: frozenset[str] = frozenset()) -> tuple[str, ...]:
    """Three of the candidates, the same three for the same seed (a retried request) and new ones for a new seed. Ids in
    ``avoid`` are left out while enough others remain."""

    import random

    pool = [c for c in candidates if c not in avoid]
    if len(pool) < 3:
        pool = list(candidates)
    return tuple(random.Random(seed).sample(pool, min(3, len(pool))))


def _fold(value: str) -> str:
    normalized = unicodedata.normalize("NFD", value.casefold())
    folded = "".join(ch for ch in normalized if unicodedata.category(ch) != "Mn")
    return re.sub(r"[^a-z0-9]+", " ", folded.replace("đ", "d")).strip()


def _set_id(prefix: str, *parts: str) -> str:
    material = "|".join(parts).encode("utf-8")
    return f"{prefix}_{hashlib.sha256(material).hexdigest()[:24]}"


class ParentTopicSuggestionService:
    @staticmethod
    def is_catalog_topic_id(topic_id: str | None) -> bool:
        return topic_id in _all_topics()

    def topic_set(
        self,
        *,
        draft_id: UUID,
        request_id: UUID,
        selected_topic_ids: tuple[str, ...],
        set_id: str,
        excluded_set_ids: tuple[str, ...] = (),
    ) -> dict[str, Any]:
        if len(selected_topic_ids) != 3 or len(set(selected_topic_ids)) != 3:
            raise ValueError("PARENT_TOPIC_ROTATION_SELECTION_INVALID")
        if any(topic_id not in _all_topics() for topic_id in selected_topic_ids):
            raise ValueError("PARENT_TOPIC_ROTATION_CATALOG_MISMATCH")
        return ParentTopicSuggestionSetV1(
            contract="ParentTopicSuggestionSetV1",
            request_id=request_id,
            set_id=set_id,
            draft_id=draft_id,
            catalog_revision=CATALOG_REVISION,
            excluded_set_ids=list(excluded_set_ids),
            cards=[
                {
                    "topic_id": topic_id,
                    "title_vi": _all_topics()[topic_id]["title_vi"],
                    "description_vi": _all_topics()[topic_id]["description_vi"],
                }
                for topic_id in selected_topic_ids
            ],
        ).model_dump(mode="python")

    def drawing_subject_set(
        self,
        *,
        draft_id: UUID,
        request_id: UUID,
        topic_id: str | None,
        topic: str,
        selected_subject_ids: tuple[str, ...] = (),
        set_id: str | None = None,
        excluded_set_ids: tuple[str, ...] = (),
    ) -> dict[str, Any]:
        normalized_topic = " ".join(topic.split())
        if not 2 <= len(normalized_topic) <= 120:
            raise ValueError("PARENT_TOPIC_INPUT_INVALID")
        category_id = self.resolve_topic(topic_id=topic_id, topic=normalized_topic)
        if category_id is None:
            custom_id = "custom-" + hashlib.sha256(
                _fold(normalized_topic).encode("utf-8")
            ).hexdigest()[:12]
            return ParentDrawingSubjectSuggestionSetV1(
                contract="ParentDrawingSubjectSuggestionSetV1",
                request_id=request_id,
                set_id=_set_id("pds", str(request_id), custom_id),
                draft_id=draft_id,
                topic_id=custom_id,
                topic=normalized_topic,
                catalog_revision=CATALOG_REVISION,
                generation_source="CUSTOM_INPUT_REQUIRED",
                review_required=True,
                excluded_set_ids=list(excluded_set_ids),
                cards=[],
            ).model_dump(mode="python")

        # FEAT-113: a topic shows all of its fixed subjects, three to seven of them.
        if not 3 <= len(selected_subject_ids) <= 7 or len(set(selected_subject_ids)) != len(
            selected_subject_ids
        ):
            raise ValueError("PARENT_TOPIC_ROTATION_SELECTION_INVALID")
        catalog_by_id = {
            subject[0]: subject
            for subject in _all_topics()[category_id]["subjects"]
        }
        if any(subject_id not in catalog_by_id for subject_id in selected_subject_ids):
            raise ValueError("PARENT_TOPIC_ROTATION_CATALOG_MISMATCH")
        if set_id is None:
            raise ValueError("PARENT_TOPIC_ROTATION_SET_ID_REQUIRED")

        cards = []
        for subject_id in selected_subject_ids:
            _subject_id, title, guide_subject, _aliases, relation = catalog_by_id[subject_id]
            cards.append(
                {
                    "subject_id": subject_id,
                    "title_vi": title,
                    "guide_subject": guide_subject,
                    "relation_to_topic_vi": relation,
                }
            )
        return ParentDrawingSubjectSuggestionSetV1(
            contract="ParentDrawingSubjectSuggestionSetV1",
            request_id=request_id,
            set_id=set_id,
            draft_id=draft_id,
            topic_id=category_id,
            topic=_all_topics()[category_id]["title_vi"],
            catalog_revision=CATALOG_REVISION,
            generation_source="CURATED_CATALOG",
            review_required=True,
            excluded_set_ids=list(excluded_set_ids),
            cards=cards,
        ).model_dump(mode="python")

    def topic_ids(self) -> tuple[str, ...]:
        return tuple(_all_topics())

    def catalog_subject_ids(self, topic_id: str) -> tuple[str, ...]:
        topic = _all_topics().get(topic_id)
        if topic is None:
            return ()
        return tuple(subject[0] for subject in topic["subjects"])

    def excluded_subject_ids(
        self, topic_id: str, excluded_subjects: tuple[str, ...]
    ) -> frozenset[str]:
        """The catalog subjects an adult has already seen, named by card title or guide subject."""

        topic = _all_topics().get(topic_id)
        if topic is None:
            return frozenset()
        excluded = {_fold(value) for value in excluded_subjects}
        return frozenset(
            subject[0]
            for subject in topic["subjects"]
            if excluded & {_fold(subject[0]), _fold(subject[1]), _fold(subject[2])}
        )

    def validate_custom_subject(
        self, *, topic_id: str | None, topic: str, subject: str
    ) -> dict[str, Any]:
        resolved_topic = self.resolve_topic(topic_id=topic_id, topic=topic)
        clean_subject = " ".join(subject.split())
        if resolved_topic is None:
            return self._validation(
                "NEEDS_CLARIFICATION",
                None,
                "Chưa nhận diện được chủ đề. Hãy chọn một chủ đề gợi ý hoặc nói rõ chủ đề muốn vẽ.",
            )

        topic_data = _all_topics()[resolved_topic]
        homes = [topic_id for topic_id, _title in self.topics_naming(clean_subject)]
        if resolved_topic in homes:
            # The adult's own words are returned: a catalog name never replaces them (FEAT-100).
            return self._validation(
                "ON_TOPIC", clean_subject, "Đối tượng này phù hợp với chủ đề đã chọn."
            )
        if homes:
            return self._validation(
                "OUT_OF_TOPIC",
                None,
                f"“{clean_subject}” chưa khớp với chủ đề {topic_data['title_vi']}. Hãy chọn một thẻ gợi ý hoặc đổi chủ đề.",
            )
        return self._validation(
            "NEEDS_CLARIFICATION",
            None,
            "Chưa xác định chắc đối tượng có thuộc chủ đề không. Hãy sửa tên đối tượng hoặc đổi chủ đề.",
        )

    @staticmethod
    def topics_naming(subject: str) -> list[tuple[str, str]]:
        """The topics, id and title, that list a subject of exactly this name."""

        return [
            (topic_id, data["title_vi"])
            for topic_id, data in _all_topics().items()
            if any(
                names_it(subject, (title, guide_subject, *aliases))
                for _id, title, guide_subject, aliases, _relation in data["subjects"]
            )
        ]

    @staticmethod
    def subject_names(topic_id: str | None) -> list[str]:
        """The drawable names of a catalog topic, in catalog order."""

        data = _all_topics().get(topic_id or "")
        return [] if data is None else [subject[2] for subject in data["subjects"]]

    @staticmethod
    def _validation(decision: str, normalized_subject: str | None, message: str) -> dict[str, Any]:
        return ParentCustomSubjectValidationV1(
            contract="ParentCustomSubjectValidationV1",
            decision=decision,
            normalized_subject=normalized_subject,
            message_vi=message,
        ).model_dump(mode="json")

    @staticmethod
    def resolve_topic(*, topic_id: str | None, topic: str) -> str | None:
        folded = _fold(topic)
        resolved_by_label = next(
            (
                key
                for key, data in _all_topics().items()
                if folded == _fold(data["title_vi"])
                or any(folded == _fold(alias) for alias in data["aliases"])
            ),
            None,
        )
        if topic_id in _all_topics():
            return topic_id if resolved_by_label in (None, topic_id) else None
        if resolved_by_label is not None:
            return resolved_by_label
        partial_matches = {
            key
            for key, data in _all_topics().items()
            for alias in data["aliases"]
            if len(_fold(alias)) >= 4 and f" {_fold(alias)} " in f" {folded} "
        }
        return next(iter(partial_matches)) if len(partial_matches) == 1 else None


__all__ = [
    "CATALOG_REVISION",
    "ParentTopicSuggestionService",
    "TopicSources",
    "pick_three",
    "register_topic_sources",
]
