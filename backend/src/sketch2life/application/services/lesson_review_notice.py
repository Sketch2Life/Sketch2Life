"""Build the Teacher inbox command for a Public lesson decision (FEAT-116 item 19).

The command names the lesson and its version by opaque references only. The Manager's reason is
free text and is never copied into ``safe_parameters``.
"""

from __future__ import annotations

from sketch2life.application.ports.notifications import NotificationCommandV1
from sketch2life.domain.lesson_review_notice import (
    LESSON_REVIEW_RECIPIENT_ROLE,
    LESSON_REVIEW_TEMPLATE_VERSION,
    lesson_review_notification_type,
    lesson_review_trigger_id,
)


def build_lesson_review_notice(
    *,
    recipient_account_id: str,
    organization_id: str,
    access_grant_id: str,
    lesson_id: str,
    version_no: int,
    revision: int,
    decision: str,
) -> NotificationCommandV1 | None:
    """The inbox command for the lesson's Teacher author, or ``None`` for an unknown decision."""

    notification_type = lesson_review_notification_type(decision)
    if notification_type is None:
        return None
    trigger_id = lesson_review_trigger_id(access_grant_id, revision, decision)
    return NotificationCommandV1(
        recipient_account_id=recipient_account_id,
        recipient_role=LESSON_REVIEW_RECIPIENT_ROLE,
        notification_type=notification_type,
        template_version=LESSON_REVIEW_TEMPLATE_VERSION,
        trigger_id=trigger_id,
        dedupe_key=trigger_id,
        safe_parameters={"lesson_ref": lesson_id, "version_no": version_no},
        organization_ref=organization_id,
    )


__all__ = ["build_lesson_review_notice"]
