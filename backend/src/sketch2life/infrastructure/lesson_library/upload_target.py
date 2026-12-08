"""Upload target of a lesson picture (FEAT-114 revision 6; SRS presentation upload).

A Teacher uploads one illustration picture to a lesson through the generic upload sessions with
purpose ``PRESENTATION_IMAGE``. The purpose keeps its occurrence target; a ``target_ref`` of the
form ``lesson:<lesson_id>`` names a lesson instead, so no new purpose (and no schema change) is
needed. Only the Teacher who created an active lesson, with an active teacher assignment in the
lesson's organization, gets a scope; every other caller gets ``None`` (the uniform 404).
"""

from __future__ import annotations

from typing import Final

from sqlalchemy import select
from sqlalchemy.orm import Session

from sketch2life.application.ports.identity import VerifiedPrincipal
from sketch2life.application.ports.upload_sessions import (
    ORGANIZATION_SCOPE,
    UploadScope,
    UploadTargetNotAccepting,
    UploadTargetResolver,
)
from sketch2life.infrastructure.lesson_library.tables import LIBRARY_ITEMS
from sketch2life.infrastructure.persistence.be1_models import OrganizationAssignmentModel

LESSON_TARGET_PREFIX: Final = "lesson:"
_MAX_LESSON_ID_LENGTH: Final = 36


def lesson_illustration_target_ref(lesson_id: str) -> str:
    return f"{LESSON_TARGET_PREFIX}{lesson_id}"


class LessonIllustrationUploadTargetResolver:
    def __init__(self, db: Session) -> None:
        self._db = db

    def _lesson(self, principal: VerifiedPrincipal, target_ref: str) -> dict[str, str] | None:
        if not target_ref.startswith(LESSON_TARGET_PREFIX):
            return None
        lesson_id = target_ref[len(LESSON_TARGET_PREFIX) :]
        if not 0 < len(lesson_id) <= _MAX_LESSON_ID_LENGTH:
            return None
        row = (
            self._db.execute(
                select(
                    LIBRARY_ITEMS.c.lesson_id,
                    LIBRARY_ITEMS.c.organization_id,
                    LIBRARY_ITEMS.c.state,
                ).where(
                    LIBRARY_ITEMS.c.lesson_id == lesson_id,
                    LIBRARY_ITEMS.c.owner_kind == "ORGANIZATION",
                    LIBRARY_ITEMS.c.created_by == principal.subject,
                )
            )
            .mappings()
            .one_or_none()
        )
        if row is None or row["organization_id"] is None:
            return None
        assigned = self._db.scalar(
            select(OrganizationAssignmentModel.subject)
            .where(
                OrganizationAssignmentModel.organization_id == row["organization_id"],
                OrganizationAssignmentModel.subject == principal.subject,
                OrganizationAssignmentModel.role == "teacher",
                OrganizationAssignmentModel.active.is_(True),
            )
            .limit(1)
        )
        if assigned is None:
            return None
        return {
            "lesson_id": str(row["lesson_id"]),
            "organization_id": str(row["organization_id"]),
            "state": str(row["state"]),
        }

    def resolve(self, principal: VerifiedPrincipal, target_ref: str) -> UploadScope | None:
        lesson = self._lesson(principal, target_ref)
        if lesson is None:
            return None
        organization_id = lesson["organization_id"]
        return UploadScope(
            owner_scope_kind=ORGANIZATION_SCOPE,
            owner_scope_ref=None,
            organization_id=organization_id,
            object_prefix=f"lessons/{organization_id}/{lesson['lesson_id']}/",
        )

    def ensure_accepting(self, principal: VerifiedPrincipal, target_ref: str) -> None:
        lesson = self._lesson(principal, target_ref)
        if lesson is None or lesson["state"] != "ACTIVE":
            raise UploadTargetNotAccepting("INVALID_STATE_TRANSITION")


class PresentationImageUploadTargetResolver:
    """``PRESENTATION_IMAGE``: a lesson for ``lesson:<id>``, else the given occurrence resolver."""

    def __init__(self, db: Session, occurrence_resolver: UploadTargetResolver) -> None:
        self._lesson = LessonIllustrationUploadTargetResolver(db)
        self._occurrence = occurrence_resolver

    def _for(self, target_ref: str) -> UploadTargetResolver:
        if target_ref.startswith(LESSON_TARGET_PREFIX):
            return self._lesson
        return self._occurrence

    def resolve(self, principal: VerifiedPrincipal, target_ref: str) -> UploadScope | None:
        return self._for(target_ref).resolve(principal, target_ref)

    def ensure_accepting(self, principal: VerifiedPrincipal, target_ref: str) -> None:
        self._for(target_ref).ensure_accepting(principal, target_ref)


__all__ = [
    "LESSON_TARGET_PREFIX",
    "LessonIllustrationUploadTargetResolver",
    "PresentationImageUploadTargetResolver",
    "lesson_illustration_target_ref",
]
