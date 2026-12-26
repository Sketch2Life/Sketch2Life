"""FEAT-116 item 19: Teacher inbox notice for a Public lesson decision (pure rules + service)."""

from __future__ import annotations

from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any

import pytest

from sketch2life.application.ports.notifications import (
    NotificationCommandV1,
    NotificationRejected,
)
from sketch2life.application.services import notifications as notification_rules
from sketch2life.application.services.lesson_review_notice import build_lesson_review_notice
from sketch2life.application.services.notification_templates import (
    is_push_eligible,
    lookup_template,
)
from sketch2life.infrastructure.lesson_library import service as lesson_service

GRANT_ID = "8f1c2b7e-0000-4000-8000-000000000001"
LESSON_ID = "8f1c2b7e-0000-4000-8000-000000000002"
ACCOUNT_ID = "8f1c2b7e-0000-4000-8000-000000000003"


def _build(decision: str) -> NotificationCommandV1 | None:
    return build_lesson_review_notice(
        recipient_account_id=ACCOUNT_ID,
        organization_id="org-synthetic-1",
        access_grant_id=GRANT_ID,
        lesson_id=LESSON_ID,
        version_no=3,
        revision=2,
        decision=decision,
    )


@pytest.mark.parametrize(
    ("decision", "notification_type"),
    [("APPROVE", "LESSON_PUBLIC_APPROVED"), ("REQUEST_CHANGES", "LESSON_PUBLIC_CHANGES_REQUESTED")],
)
def test_notice_is_a_valid_teacher_command_with_opaque_refs(
    decision: str, notification_type: str
) -> None:
    command = _build(decision)
    assert command is not None
    notification_rules.validate_command(command, created_at=datetime.now(UTC))
    assert command.recipient_role == "teacher"
    assert command.notification_type == notification_type
    assert command.template_version == 1
    assert command.organization_ref == "org-synthetic-1"
    assert command.safe_parameters == {"lesson_ref": LESSON_ID, "version_no": 3}
    assert command.trigger_id == command.dedupe_key == f"lesson-review.{GRANT_ID}.2.{decision}"
    spec = lookup_template(notification_type, 1)
    assert spec is not None
    assert spec.recipient_role == "teacher"
    assert spec.kind == "LESSON_REVIEW"
    assert set(command.safe_parameters) == set(spec.allowed_parameters)
    assert not is_push_eligible(notification_type, 1)


def test_unknown_decision_has_no_notice() -> None:
    assert _build("REVOKE") is None


class _FakeDb:
    def __init__(self, identity: Any, scalars: list[Any]) -> None:
        self._identity = identity
        self._scalars = list(scalars)

    def get(self, _model: Any, _key: str) -> Any:
        return self._identity

    def scalar(self, _statement: Any) -> Any:
        return self._scalars.pop(0)


class _Producer:
    commands: list[NotificationCommandV1] = []
    error: Exception | None = None

    def __init__(self, _db: Any) -> None:
        pass

    def enqueue(self, command: NotificationCommandV1) -> None:
        if _Producer.error is not None:
            raise _Producer.error
        _Producer.commands.append(command)


def _notify(
    monkeypatch: pytest.MonkeyPatch, identity: Any, scalars: list[Any], decision: str = "APPROVE"
) -> list[NotificationCommandV1]:
    _Producer.commands = []
    monkeypatch.setattr(lesson_service, "SqlNotificationProducer", _Producer)
    service = object.__new__(lesson_service.LessonLibraryService)
    service.db = _FakeDb(identity, scalars)  # type: ignore[assignment]
    service._notify_lesson_author(
        organization_id="org-synthetic-1",
        author="synthetic-teacher",
        grant={"access_grant_id": GRANT_ID, "lesson_id": LESSON_ID, "version_id": "v-1"},
        revision=2,
        decision=decision,
    )
    return _Producer.commands


def _identity(role: str = "teacher", state: str = "active") -> SimpleNamespace:
    return SimpleNamespace(account_id=ACCOUNT_ID, account_role=role, state=state)


def test_service_queues_one_notice_for_an_assigned_teacher(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    commands = _notify(monkeypatch, _identity(), ["assignment-1", 3], decision="REQUEST_CHANGES")
    assert [c.notification_type for c in commands] == ["LESSON_PUBLIC_CHANGES_REQUESTED"]
    assert commands[0].recipient_account_id == ACCOUNT_ID


@pytest.mark.parametrize(
    ("identity", "scalars"),
    [
        (None, []),
        (_identity(role="school_manager"), []),
        (_identity(state="disabled"), []),
        (_identity(), [None]),
        (_identity(), ["assignment-1", None]),
    ],
    ids=["no-identity", "not-teacher", "inactive", "not-assigned-in-org", "no-version"],
)
def test_service_skips_authors_who_are_not_active_teachers_of_the_org(
    monkeypatch: pytest.MonkeyPatch, identity: Any, scalars: list[Any]
) -> None:
    assert _notify(monkeypatch, identity, scalars) == []


def test_a_refused_notice_never_blocks_the_decision(monkeypatch: pytest.MonkeyPatch) -> None:
    _Producer.error = NotificationRejected("safe_parameters", "INVALID_FORMAT")
    try:
        assert _notify(monkeypatch, _identity(), ["assignment-1", 3]) == []
    finally:
        _Producer.error = None
