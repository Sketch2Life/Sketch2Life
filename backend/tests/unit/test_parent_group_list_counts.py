from datetime import UTC, datetime, timedelta

import sqlalchemy as sa
from sqlalchemy.orm import Session

from sketch2life.infrastructure.lesson_library.service import LessonLibraryService
from sketch2life.infrastructure.lesson_library.tables import PARENT_GROUP_MEMBERS, PARENT_GROUPS


def test_the_group_list_counts_only_accepted_members_of_each_group() -> None:
    engine = sa.create_engine("sqlite://")
    PARENT_GROUPS.create(engine)
    PARENT_GROUP_MEMBERS.create(engine)
    now = datetime.now(UTC)
    with Session(engine) as db:
        for group_id, organization_id in (("g-1", "org-1"), ("g-2", "org-1"), ("g-x", "org-2")):
            db.execute(PARENT_GROUPS.insert().values(
                parent_group_id=group_id, organization_id=organization_id,
                display_name=group_id, state="active", created_by="manager", created_at=now,
            ))
        members = (("g-1", "active"), ("g-1", "active"), ("g-1", "invited"),
                   ("g-1", "revoked"), ("g-x", "active"))
        for index, (group_id, state) in enumerate(members):
            db.execute(PARENT_GROUP_MEMBERS.insert().values(
                membership_id=f"m-{index}", parent_group_id=group_id,
                parent_principal_ref=f"parent-{index}", state=state, invited_by="manager",
                invited_at=now, expires_at=now + timedelta(days=1),
            ))
        service = LessonLibraryService.__new__(LessonLibraryService)
        service.db = db

        page = service.list_parent_groups(organization_id="org-1", limit=25, cursor=None)

    counts = {item["parent_group_id"]: item["member_count"] for item in page["items"]}
    assert counts == {"g-1": 2, "g-2": 0}
