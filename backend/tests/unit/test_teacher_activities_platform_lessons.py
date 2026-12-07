"""Teacher activity list: published platform lessons appear beside the school's own."""

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

from sqlalchemy import create_engine
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import Session

from sketch2life.infrastructure.lesson_library.service import LessonLibraryService
from sketch2life.infrastructure.lesson_library.tables import (
    ACCESS_GRANTS,
    LIBRARY_ITEMS,
    LIBRARY_VERSIONS,
    VERSION_ACTIVITIES,
)

ORG = "org-1"


@compiles(JSONB, "sqlite")
def _jsonb_as_json_on_sqlite(_type: Any, _compiler: Any, **_kw: Any) -> str:
    return "JSON"


def _session() -> Session:
    engine = create_engine("sqlite://").execution_options(
        schema_translate_map={"lesson": None}
    )
    for table in (LIBRARY_ITEMS, LIBRARY_VERSIONS, VERSION_ACTIVITIES, ACCESS_GRANTS):
        table.create(engine)
    return Session(engine)


def _version(db: Session, lesson_id: str, number: int, state: str, title: str) -> str:
    version_id = str(uuid4())
    db.execute(
        LIBRARY_VERSIONS.insert().values(
            version_id=version_id,
            lesson_id=lesson_id,
            version_no=number,
            content_json={"title": title, "topic": "Topic"},
            structured_content_hash="a" * 64,
            review_state=state,
            authored_by="author",
            created_at=datetime.now(UTC),
        )
    )
    activity = {
        key: "text"
        for key in (
            "title",
            "objective",
            "materials_text",
            "preparation_text",
            "instructions_text",
            "observation_notes",
            "safety_notes",
        )
    }
    db.execute(
        VERSION_ACTIVITIES.insert().values(
            activity_id=str(uuid4()),
            version_id=version_id,
            activity_order=1,
            activity_json={**activity, "activity_kind": "indoor"},
        )
    )
    return version_id


def _platform_lesson(
    db: Session,
    title: str,
    *,
    grant_state: str | None = "ACTIVE",
    moderation: str = "VISIBLE",
    expires_at: datetime | None = None,
    newer_draft: bool = False,
) -> None:
    lesson_id = str(uuid4())
    published = _version(db, lesson_id, 1, "APPROVED", title)
    current = (
        _version(db, lesson_id, 2, "DRAFT", f"{title} draft") if newer_draft else published
    )
    db.execute(
        LIBRARY_ITEMS.insert().values(
            lesson_id=lesson_id,
            organization_id=None,
            owner_kind="PLATFORM",
            created_by="author",
            state="ACTIVE",
            visibility="PUBLIC",
            internal_visibility="PRIVATE",
            moderation_state=moderation,
            current_version_id=current,
            revision=1,
            created_at=datetime.now(UTC),
            updated_at=datetime.now(UTC),
        )
    )
    if grant_state is None:
        return
    db.execute(
        ACCESS_GRANTS.insert().values(
            access_grant_id=str(uuid4()),
            lesson_id=lesson_id,
            version_id=published,
            organization_id="platform",
            audience_kind="PUBLIC",
            capability="VIEW",
            state=grant_state,
            granted_by="author",
            approved_by="reviewer",
            approved_at=datetime.now(UTC),
            expires_at=expires_at,
            revision=1,
        )
    )


def test_only_published_platform_versions_reach_the_teacher_list() -> None:
    with _session() as db:
        _platform_lesson(db, "published")
        _platform_lesson(db, "revised", newer_draft=True)
        _platform_lesson(db, "approved only", grant_state=None)
        _platform_lesson(db, "unpublished", grant_state="REVOKED")
        _platform_lesson(db, "hidden", moderation="HIDDEN")
        _platform_lesson(db, "expired", expires_at=datetime.now(UTC) - timedelta(days=1))
        service = LessonLibraryService(
            db, storage=None, parser=None, scanner=None  # type: ignore[arg-type]
        )

        page = service.list_teacher_activities(
            organization_id=ORG, actor="teacher-1", manager=False, limit=25, cursor=None
        )

    assert sorted(item["lesson_title"] for item in page["items"]) == ["published", "revised"]
