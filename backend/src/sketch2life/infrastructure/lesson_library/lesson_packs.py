"""Strict, review-gated lesson pack loading."""

from datetime import datetime
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from sketch2life.contracts.schemas.lesson_library import LessonContentInputV1
from sketch2life.domain.lesson_library.model import canonical_content_hash, validate_content
from sketch2life.domain.preschool_content import check_fact_text, check_lesson_notes


class Review(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["DRAFT", "APPROVED"]
    author: str
    reviewer: str | None = None
    reviewed_at: datetime | None = None
    approved_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    previous_approved_sha256: list[str] = Field(default_factory=list)


class LessonPack(BaseModel):
    model_config = ConfigDict(extra="forbid")
    schema_version: Literal["sketch2life.lesson-pack.v1"]
    pack_key: str
    topic_key: str
    order: int = Field(ge=1, le=5)
    subject_id: str
    content: LessonContentInputV1
    review: Review

    @property
    def content_hash(self) -> str:
        return canonical_content_hash(
            self.content.model_copy(update={"illustration": None}).stored_dict()
        )

    @model_validator(mode="after")
    def validate_pack(self) -> "LessonPack":
        c = self.content
        validate_content(c.stored_dict())
        if c.illustration is not None or (c.target_age_band_ref, c.target_age_band_version) != (
            "age-36-71-months-v1",
            1,
        ):
            raise ValueError("invalid age or illustration")
        if len(c.objectives) > 6 or any(len(x) > 200 or check_fact_text(x) for x in c.objectives):
            raise ValueError("invalid objectives")
        if check_lesson_notes(c.subject_learning_notes) or not c.script_following_allowed:
            raise ValueError("invalid notes or direction setting")
        if (
            c.script_direction is None
            or len(c.script_direction) > 600
            or check_fact_text(c.script_direction)
        ):
            raise ValueError("invalid direction")
        if len(c.activities) != 1 or c.activities[0].activity_kind != "outdoor":
            raise ValueError("one outdoor activity required")
        if len(" ".join(c.activities[0].instructions_text.split())) > 700:
            raise ValueError("activity instruction too long")
        import re

        if any(not re.fullmatch(r"[0-9a-f]{64}", h) for h in self.review.previous_approved_sha256):
            raise ValueError("invalid previous hash")
        if self.review.status == "APPROVED":
            r = self.review
            if (
                not r.author.strip()
                or not r.reviewer
                or not r.reviewer.strip()
                or r.author.strip().casefold() == r.reviewer.strip().casefold()
                or not r.reviewed_at
                or r.approved_sha256 != self.content_hash
            ):
                raise ValueError("invalid approval")
        return self


def load_pack(path: Path) -> LessonPack:
    return LessonPack.model_validate_json(path.read_text(encoding="utf-8"))


def load_packs(directory: Path) -> dict[str, LessonPack]:
    packs: dict[str, LessonPack] = {}
    for path in sorted(directory.glob("*.json")):
        pack = load_pack(path)
        if pack.pack_key in packs:
            raise ValueError("duplicate pack key")
        packs[pack.pack_key] = pack
    return packs
