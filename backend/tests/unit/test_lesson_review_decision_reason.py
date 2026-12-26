"""FEAT-116 follow-up 2: who reads why the School Manager returned a lesson version (SQLite)."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from pydantic import ValidationError
from sqlalchemy import create_engine, insert, update
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from sketch2life.contracts.schemas.lesson_library import (
    LessonAccessGrantV1,
    LessonVersionV1,
)
from sketch2life.infrastructure.lesson_library.service import LessonLibraryService
from sketch2life.infrastructure.lesson_library.tables import (
    ACCESS_GRANTS,
    LIBRARY_ITEMS,
    LIBRARY_VERSIONS,
    VERSION_ACTIVITIES,
)

ORG_ID = "reason-org"
AUTHOR = "reason-teacher-author"
OTHER_TEACHER = "reason-teacher-other"
MANAGER = "reason-manager"
PARENT = "reason-parent"
LESSON_ID = "reason-lesson"
OLD_VERSION = "reason-version-1"
CURRENT_VERSION = "reason-version-2"
CONTENT_HASH = "d" * 64
NOW = datetime(2026, 12, 9, 8, 0, tzinfo=UTC)
REASON = "Cần bổ sung mục tiêu và bước vẽ thứ ba."


@compiles(JSONB, "sqlite")
def _jsonb_as_json_on_sqlite(_type: Any, _compiler: Any, **_kw: Any) -> str:
    return "JSON"


def _add_version(db: Session, version_id: str, version_no: int, review_state: str) -> None:
    db.execute(
        insert(LIBRARY_VERSIONS).values(
            version_id=version_id,
            lesson_id=LESSON_ID,
            version_no=version_no,
            content_json={"title": "Bài học bướm", "topic": "Con bướm"},
            structured_content_hash=CONTENT_HASH,
            review_state=review_state,
            authored_by=AUTHOR,
            created_at=NOW,
        )
    )


def _add_grant(
    db: Session,
    grant_id: str,
    *,
    version_id: str = CURRENT_VERSION,
    audience_kind: str = "PUBLIC",
    state: str = "CHANGES_REQUESTED",
    reason: str | None = REASON,
    approved: bool = False,
    minutes: int = 0,
) -> None:
    db.execute(
        insert(ACCESS_GRANTS).values(
            access_grant_id=grant_id,
            lesson_id=LESSON_ID,
            version_id=version_id,
            organization_id=ORG_ID,
            audience_kind=audience_kind,
            audience_ref=None if audience_kind == "PUBLIC" else PARENT,
            capability="VIEW",
            state=state,
            granted_by=AUTHOR,
            approved_by=MANAGER if approved else None,
            approved_at=NOW if approved else None,
            decision_reason=reason,
            revision=2,
            created_at=NOW + timedelta(minutes=minutes),
        )
    )


def _set_review_state(db: Session, version_id: str, review_state: str) -> None:
    db.execute(
        update(LIBRARY_VERSIONS)
        .where(LIBRARY_VERSIONS.c.version_id == version_id)
        .values(review_state=review_state)
    )


@pytest.fixture
def library() -> Iterator[tuple[Session, LessonLibraryService]]:
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    with engine.connect() as connection:
        connection.exec_driver_sql("ATTACH DATABASE ':memory:' AS lesson")
    for table in (LIBRARY_ITEMS, LIBRARY_VERSIONS, VERSION_ACTIVITIES, ACCESS_GRANTS):
        table.create(engine)
    db = Session(engine)
    db.execute(
        insert(LIBRARY_ITEMS).values(
            lesson_id=LESSON_ID,
            organization_id=ORG_ID,
            owner_kind="ORGANIZATION",
            created_by=AUTHOR,
            state="ACTIVE",
            # SCHOOL: another Teacher of the school may read this lesson and its versions.
            visibility="SCHOOL",
            internal_visibility="SCHOOL",
            moderation_state="VISIBLE",
            current_version_id=CURRENT_VERSION,
            revision=2,
            created_at=NOW,
            updated_at=NOW,
        )
    )
    _add_version(db, OLD_VERSION, 1, "DRAFT")
    _add_version(db, CURRENT_VERSION, 2, "CHANGES_REQUESTED")
    db.commit()
    service = LessonLibraryService(db, storage=object(), parser=object(), scanner=object())
    try:
        yield db, service
    finally:
        db.close()
        engine.dispose()


def _lesson_reason(service: LessonLibraryService, actor: str, *, manager: bool = False) -> Any:
    detail = service.get_lesson(
        organization_id=ORG_ID, lesson_id=LESSON_ID, actor=actor, manager=manager
    )
    return detail["current_version"].get("review_decision_reason", "ABSENT")


def _version_reason(service: LessonLibraryService, actor: str, version_id: str) -> Any:
    version = service.get_lesson_version(
        organization_id=ORG_ID, lesson_id=LESSON_ID, version_id=version_id, actor=actor
    )
    return version.get("review_decision_reason", "ABSENT")


def test_author_and_manager_read_the_reason_of_a_returned_lesson(
    library: tuple[Session, LessonLibraryService],
) -> None:
    db, service = library
    _add_grant(db, "grant-returned")
    db.commit()

    assert _lesson_reason(service, AUTHOR) == REASON
    assert _lesson_reason(service, MANAGER, manager=True) == REASON


def test_another_teacher_reads_the_shared_lesson_without_the_reason(
    library: tuple[Session, LessonLibraryService],
) -> None:
    db, service = library
    _add_grant(db, "grant-returned")
    db.commit()

    detail = service.get_lesson(
        organization_id=ORG_ID, lesson_id=LESSON_ID, actor=OTHER_TEACHER, manager=False
    )
    # The lesson itself stays readable; only the reason is withheld.
    assert detail["current_version"]["review_state"] == "CHANGES_REQUESTED"
    assert detail["current_version"].get("review_decision_reason") is None
    assert _version_reason(service, OTHER_TEACHER, CURRENT_VERSION) == "ABSENT"


@pytest.mark.parametrize("review_state", ["DRAFT", "PENDING_REVIEW", "APPROVED"])
def test_reason_is_given_only_while_the_version_is_returned(
    library: tuple[Session, LessonLibraryService], review_state: str
) -> None:
    db, service = library
    _add_grant(db, "grant-returned")
    _set_review_state(db, CURRENT_VERSION, review_state)
    db.commit()

    assert _lesson_reason(service, AUTHOR) is None
    assert _lesson_reason(service, MANAGER, manager=True) is None
    assert _version_reason(service, AUTHOR, CURRENT_VERSION) is None


def test_newest_returned_request_of_the_version_wins(
    library: tuple[Session, LessonLibraryService],
) -> None:
    db, service = library
    _add_grant(db, "grant-b-second", reason="Lý do lần hai", minutes=10)
    _add_grant(db, "grant-a-first", reason="Lý do lần đầu", minutes=0)
    db.commit()

    assert _lesson_reason(service, AUTHOR) == "Lý do lần hai"


def test_equal_times_fall_back_to_the_grant_id_so_the_answer_is_stable(
    library: tuple[Session, LessonLibraryService],
) -> None:
    db, service = library
    _add_grant(db, "grant-1", reason="Lý do A")
    _add_grant(db, "grant-2", reason="Lý do B")
    db.commit()

    assert _lesson_reason(service, AUTHOR) == "Lý do B"


def test_reason_of_another_version_is_never_used(
    library: tuple[Session, LessonLibraryService],
) -> None:
    db, service = library
    _add_grant(db, "grant-old", version_id=OLD_VERSION, reason="Lý do của bản cũ", minutes=30)
    _set_review_state(db, OLD_VERSION, "CHANGES_REQUESTED")
    db.commit()

    # The current version was returned too, but no decided request of it is stored.
    assert _lesson_reason(service, AUTHOR) is None
    assert _version_reason(service, AUTHOR, OLD_VERSION) == "Lý do của bản cũ"
    assert _version_reason(service, AUTHOR, CURRENT_VERSION) is None


def test_private_shares_pending_and_approved_requests_are_not_return_reasons(
    library: tuple[Session, LessonLibraryService],
) -> None:
    db, service = library
    # An approval note, a pending request and a private share, all newer than nothing else.
    _add_grant(
        db, "grant-approved", state="ACTIVE", reason="Ghi chú khi duyệt", approved=True, minutes=5
    )
    _add_grant(db, "grant-pending", state="PENDING_REVIEW", reason=None, minutes=6)
    _add_grant(
        db, "grant-parent", audience_kind="PRINCIPAL", state="ACTIVE",
        reason="Không phải quyết định duyệt", minutes=7,
    )
    db.commit()
    assert _lesson_reason(service, AUTHOR) is None

    _add_grant(db, "grant-returned", minutes=1)
    db.commit()
    assert _lesson_reason(service, AUTHOR) == REASON


def test_a_request_revoked_after_it_was_returned_still_explains_the_state(
    library: tuple[Session, LessonLibraryService],
) -> None:
    db, service = library
    _add_grant(db, "grant-returned-then-revoked", state="REVOKED")
    db.commit()

    assert _lesson_reason(service, AUTHOR) == REASON


def test_a_blank_stored_reason_reads_as_no_reason(
    library: tuple[Session, LessonLibraryService],
) -> None:
    db, service = library
    _add_grant(db, "grant-blank", reason="   ")
    db.commit()

    assert _lesson_reason(service, AUTHOR) is None


def test_other_lesson_responses_do_not_carry_the_reason(
    library: tuple[Session, LessonLibraryService],
) -> None:
    db, service = library
    _add_grant(db, "grant-returned")
    db.commit()

    # `_detail` builds the body of create, update and archive answers.
    detail = service._detail(LESSON_ID, ORG_ID)
    assert "review_decision_reason" not in detail["current_version"]


def test_manager_grant_list_carries_the_reason_of_public_requests_only(
    library: tuple[Session, LessonLibraryService],
) -> None:
    db, service = library
    _add_grant(db, "grant-returned", minutes=3)
    _add_grant(db, "grant-pending", state="PENDING_REVIEW", reason=None, minutes=2)
    _add_grant(
        db, "grant-parent", audience_kind="PRINCIPAL", state="INVITED",
        reason="Không được lộ cho phụ huynh", minutes=1,
    )
    db.commit()

    page = service.list_access_grants(
        organization_id=ORG_ID, audience_kind=None, state=None, lesson_id=None,
        limit=25, cursor=None,
    )
    reasons = {item["access_grant_id"]: item["decision_reason"] for item in page["items"]}
    assert reasons == {"grant-returned": REASON, "grant-pending": None, "grant-parent": None}


def test_parent_invitation_list_never_carries_a_reason(
    library: tuple[Session, LessonLibraryService],
) -> None:
    db, service = library
    _add_grant(
        db, "grant-parent", audience_kind="PRINCIPAL", state="INVITED",
        reason="Không được lộ cho phụ huynh",
    )
    db.commit()
    service._parent_audience_refs = lambda _ref: [PARENT]  # type: ignore[method-assign]

    page = service.list_lesson_invitations(parent_principal_ref=PARENT, limit=25, cursor=None)
    assert [item["access_grant_id"] for item in page["items"]] == ["grant-parent"]
    assert page["items"][0]["decision_reason"] is None


def _version_body(**extra: Any) -> dict[str, Any]:
    return {
        "contract": "LessonVersionV1",
        "lesson_id": LESSON_ID,
        "version_id": CURRENT_VERSION,
        "version_no": 2,
        "review_state": "CHANGES_REQUESTED",
        "structured_content_hash": CONTENT_HASH,
        "source_document_revision_id": None,
        "authored_principal_ref": AUTHOR,
        "created_at": NOW,
        **extra,
    }


def _grant_body(**extra: Any) -> dict[str, Any]:
    return {
        "contract": "LessonAccessGrantV1",
        "access_grant_id": "grant-returned",
        "lesson_id": LESSON_ID,
        "version_id": CURRENT_VERSION,
        "audience_kind": "PUBLIC",
        "audience_ref": None,
        "capability": "VIEW",
        "state": "CHANGES_REQUESTED",
        "granted_by": AUTHOR,
        "revision": 2,
        **extra,
    }


def test_contracts_keep_the_reason_optional_and_bounded() -> None:
    # Older stored answers (command receipts) have no such key and must still validate.
    assert LessonVersionV1.model_validate(_version_body()).review_decision_reason is None
    assert LessonAccessGrantV1.model_validate(_grant_body()).decision_reason is None

    version = LessonVersionV1.model_validate(_version_body(review_decision_reason=REASON))
    grant = LessonAccessGrantV1.model_validate(_grant_body(decision_reason=REASON))
    assert version.review_decision_reason == REASON
    assert grant.decision_reason == REASON

    limit = "x" * 1000
    assert LessonVersionV1.model_validate(
        _version_body(review_decision_reason=limit)
    ).review_decision_reason == limit
    with pytest.raises(ValidationError):
        LessonVersionV1.model_validate(_version_body(review_decision_reason=limit + "x"))
    with pytest.raises(ValidationError):
        LessonAccessGrantV1.model_validate(_grant_body(decision_reason=limit + "x"))
