"""Family cards and the subject-to-family map, stored as JSON in the backend package.

A subject name is matched by the labels of its knowledge card, approved or not: only the card id
is taken from it, never a fact.
"""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path
from typing import Any

from sketch2life.domain.knowledge_card import card_for_subject
from sketch2life.domain.knowledge_family import (
    KnowledgeFamily,
    KnowledgeFamilyError,
    parse_family,
)
from sketch2life.infrastructure.knowledge.card_repository import KnowledgeCardRepository

FAMILY_DIRECTORY = Path(__file__).resolve().parents[2] / "resources" / "knowledge_families"
_MAP = "family_map.json"
_SOUNDS = "sound_codes.json"


class KnowledgeFamilyRepository:
    def __init__(
        self,
        directory: Path = FAMILY_DIRECTORY,
        cards: KnowledgeCardRepository | None = None,
    ) -> None:
        self._directory = Path(directory)
        self._cards = cards or KnowledgeCardRepository()

    def _json(self, name: str) -> Any:
        try:
            return json.loads((self._directory / name).read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as error:
            raise KnowledgeFamilyError("KNOWLEDGE_FAMILY_UNREADABLE", detail=name) from error

    def sound_codes(self) -> tuple[str, ...]:
        try:
            return tuple(str(item["code"]) for item in self._json(_SOUNDS)["sounds"])
        except (KeyError, TypeError):
            raise KnowledgeFamilyError("KNOWLEDGE_FAMILY_INVALID", detail=_SOUNDS) from None

    def mapping(self) -> tuple[dict[str, str], tuple[str, ...]]:
        """``card_id -> family_id`` and the card ids that have no family on purpose."""

        try:
            raw = self._json(_MAP)
            return dict(raw["families"]), tuple(raw["unassigned"])
        except (KeyError, TypeError, ValueError):
            raise KnowledgeFamilyError("KNOWLEDGE_FAMILY_INVALID", detail=_MAP) from None

    def family(self, family_id: str) -> KnowledgeFamily:
        found = parse_family(self._json(f"{family_id}.json"), sound_codes=self.sound_codes())
        if found.family_id != family_id:
            raise KnowledgeFamilyError("KNOWLEDGE_FAMILY_INVALID", detail=family_id)
        return found

    def all_families(self) -> tuple[KnowledgeFamily, ...]:
        return tuple(
            self.family(path.stem)
            for path in sorted(self._directory.glob("*.json"))
            if path.name not in (_MAP, _SOUNDS)
        )

    def for_subject(self, subject_label: str) -> KnowledgeFamily | None:
        name = " ".join(subject_label.casefold().split())
        if any(term in name for term in (
            "tàu cao tốc", "tàu hỏa cao tốc", "tàu hoả cao tốc",
            "high-speed train", "high speed train", "bullet train",
        )):
            return self.family("high_speed_train")
        if any(term in name for term in ("tàu hơi nước", "tàu hỏa hơi nước", "steam train")):
            return self.family("train")
        card = card_for_subject(self._cards.all_cards(), subject_label)
        family_id = None if card is None else self.mapping()[0].get(card.card_id)
        if family_id is not None:
            return self.family(family_id)
        return self._job(subject_label)

    def job_places(self, subject_label: str) -> tuple[str, ...]:
        """Where a job of this name works, the workplace first; empty for anything else."""

        found = self._job(subject_label)
        return () if found is None else found.places

    def _job(self, subject_label: str) -> KnowledgeFamily | None:
        """A job has no knowledge card: its name leads to a family, with the job's own places."""

        wanted = " ".join(subject_label.casefold().split())
        try:
            for job in self._json(_MAP).get("jobs", ()):
                if wanted in job["labels"]:
                    family = self.family(job["family"])
                    return replace(family, places=tuple(job["places"]))
        except (AttributeError, KeyError, TypeError):
            raise KnowledgeFamilyError("KNOWLEDGE_FAMILY_INVALID", detail=_MAP) from None
        return None


__all__ = ["FAMILY_DIRECTORY", "KnowledgeFamilyRepository"]
