"""Identity rules for the Teacher inbox notice of a Public lesson decision (FEAT-116 item 19)."""

from __future__ import annotations

from typing import Final

LESSON_PUBLIC_APPROVED: Final = "LESSON_PUBLIC_APPROVED"
LESSON_PUBLIC_CHANGES_REQUESTED: Final = "LESSON_PUBLIC_CHANGES_REQUESTED"
LESSON_REVIEW_TEMPLATE_VERSION: Final = 1
LESSON_REVIEW_TEMPLATE_KIND: Final = "LESSON_REVIEW"
LESSON_REVIEW_RECIPIENT_ROLE: Final = "teacher"
_TRIGGER_PREFIX: Final = "lesson-review."
_TYPES: Final = {
    "APPROVE": LESSON_PUBLIC_APPROVED,
    "REQUEST_CHANGES": LESSON_PUBLIC_CHANGES_REQUESTED,
}


def lesson_review_notification_type(decision: str) -> str | None:
    """The notice type for a Manager decision, or ``None`` when the decision has no notice."""

    return _TYPES.get(decision)


def lesson_review_trigger_id(access_grant_id: str, revision: int, decision: str) -> str:
    """One trigger per decided grant revision, so a retried decision makes no second notice."""

    return f"{_TRIGGER_PREFIX}{access_grant_id}.{revision}.{decision}"


__all__ = [
    "LESSON_PUBLIC_APPROVED",
    "LESSON_PUBLIC_CHANGES_REQUESTED",
    "LESSON_REVIEW_RECIPIENT_ROLE",
    "LESSON_REVIEW_TEMPLATE_KIND",
    "LESSON_REVIEW_TEMPLATE_VERSION",
    "lesson_review_notification_type",
    "lesson_review_trigger_id",
]
