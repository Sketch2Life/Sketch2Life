"""Bounded lifecycle requests. The sweep worker owns the transaction."""

from datetime import datetime, timedelta

from sqlalchemy import and_, delete, exists, func, or_, select
from sqlalchemy.orm import Session

from sketch2life.application.ports.story_run_lifecycle import DELETE_ELIGIBLE_STATES
from sketch2life.domain.story_run_closeout import ACTIVE_JOB_STATES
from sketch2life.domain.story_video.model import OPEN_STATES
from sketch2life.infrastructure.persistence.parent_models import (
    ParentChildProfileModel,
    ParentCommandReceiptModel,
    ParentProfileContextEntryModel,
    ParentProfileRevisionModel,
    ParentProfileSupportNeedsModel,
)
from sketch2life.infrastructure.persistence.parent_story_repository import (
    SqlParentStoryRunRepository,
)
from sketch2life.infrastructure.story_run_lite.tables import (
    story_runs,
    transcript_revisions,
    video_generations,
)

run = story_runs.c
COMMAND_COLUMNS = (
    run.run_id,
    run.actor_scope_kind,
    run.actor_scope_ref,
    run.run_state,
    run.revision,
    run.version,
)


def expire_runs(session: Session, now: datetime, batch: int, days: int) -> dict[str, int]:
    if not days or days >= now.toordinal():
        return {"queued": 0}
    video = video_generations.c
    transcript = transcript_revisions.c
    cutoff = now - timedelta(days=days)
    ended = func.coalesce(run.finished_at, run.updated_at)
    # A failed drawing stays retryable in INPUT_PROCESSING indefinitely. Only
    # cancel it after a full quiet window, with no pending transcript or video.
    stalled = and_(
        run.run_state == "INPUT_PROCESSING",
        run.job_state == "FAILED",
        run.retryable.is_(True),
        run.updated_at < cutoff,
        func.coalesce(run.last_meaningful_activity_at, run.updated_at) < cutoff,
        func.coalesce(run.adult_wait_started_at, run.updated_at) < cutoff,
        ~exists().where(transcript.run_id == run.run_id, transcript.state == "PENDING"),
    )
    candidates = (
        session.execute(
            select(*COMMAND_COLUMNS)
            .where(
                or_(and_(run.run_state.in_(DELETE_ELIGIBLE_STATES), ended < cutoff), stalled),
                or_(run.job_state.is_(None), run.job_state.not_in(ACTIVE_JOB_STATES)),
                ~exists().where(video.story_run_id == run.run_id, video.state.in_(OPEN_STATES)),
            )
            .order_by(ended, run.run_id)
            .limit(batch)
            .with_for_update(skip_locked=True)
        )
        .mappings()
        .all()
    )
    repository = SqlParentStoryRunRepository(session)
    for row in candidates:
        repository.queue_system_lifecycle(dict(row), now=now, profile_deletion=False)
    return {"queued": len(candidates)}


def delete_pending_profiles(session: Session, now: datetime, batch: int) -> dict[str, int]:
    profile = ParentChildProfileModel
    profiles = session.scalars(
        select(profile)
        .where(profile.state == "DELETE_PENDING", profile.deleted_at.is_(None))
        .order_by(profile.updated_at, profile.parent_profile_id)
        .limit(batch)
        .with_for_update(skip_locked=True)
    ).all()
    queued = deleted = 0
    repository = SqlParentStoryRunRepository(session)
    for item in profiles:
        profile_id = item.parent_profile_id
        # Teacher runs use a separate managed child namespace.
        remaining = and_(
            run.actor_scope_kind == "PARENT_ACCOUNT",
            run.profile_ref == str(profile_id),
            run.run_state != "DELETED",
        )
        rows = (
            session.execute(
                select(*COMMAND_COLUMNS)
                .where(remaining, run.run_state != "DELETE_PENDING")
                .order_by(run.run_id)
                .limit(batch - queued)
                .with_for_update(skip_locked=True)
            )
            .mappings()
            .all()
        )
        # Rotate waiting profiles behind others, even if a purge needs intervention.
        item.updated_at = now
        for row in rows:
            repository.queue_system_lifecycle(dict(row), now=now, profile_deletion=True)
            queued += 1
        if queued == batch:
            break
        if rows or session.scalar(select(exists().where(remaining))):
            continue
        item.state = "DELETED"
        item.deleted_at = now
        item.current_revision_no = None
        session.flush()  # guarded revision and support deletes require the tombstone
        for model in (
            ParentProfileContextEntryModel,
            ParentProfileSupportNeedsModel,
            ParentProfileRevisionModel,
        ):
            session.execute(delete(model).where(model.parent_profile_id == profile_id))
        # A patch replay stores the complete snapshot, including name and notes.
        session.execute(
            delete(ParentCommandReceiptModel).where(
                ParentCommandReceiptModel.resource_scope == str(profile_id),
                ParentCommandReceiptModel.operation_scope.in_(
                    ("patch_profile", "create_context_entry")
                ),
            )
        )
        deleted += 1
    return {"queued": queued, "deleted": deleted}
