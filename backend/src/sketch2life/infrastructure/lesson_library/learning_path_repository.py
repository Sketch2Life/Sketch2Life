"""Read only current, visible, published platform lessons."""

import sqlalchemy as sa
from sqlalchemy.orm import Session

from sketch2life.infrastructure.lesson_library.tables import LIBRARY_ITEMS, LIBRARY_VERSIONS


def find_published(db: Session, digest: str) -> tuple[str, str] | None:
    i, v = LIBRARY_ITEMS, LIBRARY_VERSIONS
    stmt = (
        sa.select(i.c.lesson_id, v.c.version_id)
        .select_from(
            i.join(
                v, sa.and_(i.c.current_version_id == v.c.version_id, i.c.lesson_id == v.c.lesson_id)
            )
        )
        .where(
            i.c.owner_kind == "PLATFORM",
            i.c.state == "ACTIVE",
            i.c.visibility == "PUBLIC",
            i.c.moderation_state == "VISIBLE",
            v.c.review_state == "APPROVED",
            v.c.structured_content_hash == digest,
        )
        .order_by(i.c.lesson_id)
    )
    rows = db.execute(stmt).all()
    return (str(rows[0][0]), str(rows[0][1])) if len(rows) == 1 else None
