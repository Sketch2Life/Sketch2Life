"""Exercise eligibility SQL in memory and lifecycle writes with a recording session."""

from datetime import UTC, datetime, timedelta
from io import StringIO
from pathlib import Path
from runpy import run_path
from unittest.mock import Mock, patch
from uuid import uuid4

import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from pydantic import ValidationError
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from sketch2life.infrastructure.config.settings import Settings
from sketch2life.infrastructure.persistence.child_media_retention import (
    delete_pending_profiles,
    expire_runs,
)
from sketch2life.infrastructure.persistence.parent_story_repository import (
    SqlParentStoryRunRepository,
)

NOW = datetime(2027, 1, 1, tzinfo=UTC)


def test_profile_migration_preserves_mutation_guards_for_live_profiles() -> None:
    path = Path(__file__).parents[2] / "alembic/versions/20270101_child_media_retention.py"
    migration = run_path(str(path))
    output = StringIO()
    context = MigrationContext.configure(
        dialect_name="postgresql", opts={"as_sql": True, "output_buffer": output}
    )
    with Operations.context(context):
        migration["upgrade"]()
        upgrade = output.getvalue()
        migration["downgrade"]()
    assert "ALTER COLUMN current_revision_no DROP NOT NULL" in upgrade
    assert upgrade.count("TG_OP = 'DELETE'") == 2
    assert upgrade.count("p.state = 'DELETED' AND p.deleted_at IS NOT NULL") == 2
    assert upgrade.count("p.current_revision_no IS NULL") == 2
    assert upgrade.count("RAISE EXCEPTION") == 2
    downgrade = output.getvalue()[len(upgrade):]
    assert "ALTER COLUMN current_revision_no SET NOT NULL" in downgrade
    assert "RETURN OLD" not in downgrade


def test_retention_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    key = "SKETCH2LIFE_CHILD_MEDIA_RETENTION_DAYS"
    monkeypatch.delenv(key, raising=False)
    assert Settings(_env_file=None).child_media_retention_days == 30  # type: ignore[call-arg]
    monkeypatch.setenv(key, "0")
    assert Settings(_env_file=None).child_media_retention_days == 0  # type: ignore[call-arg]
    monkeypatch.setenv(key, "-1")
    with pytest.raises(ValidationError):
        Settings(_env_file=None)  # type: ignore[call-arg]


def test_retention_cutoff_fallback_and_busy_exclusions() -> None:
    engine = create_engine("sqlite://", execution_options={"schema_translate_map": {"story": None}})
    with (
        Session(engine) as session,
        patch.object(SqlParentStoryRunRepository, "queue_system_lifecycle") as queue,
    ):
        session.execute(
            text("""CREATE TABLE runs (run_id, actor_scope_kind, actor_scope_ref,
            run_state, revision, version, finished_at, updated_at, job_state, retryable,
            last_meaningful_activity_at, adult_wait_started_at)""")
        )
        session.execute(text("CREATE TABLE video_generations (story_run_id, state)"))
        session.execute(text("CREATE TABLE transcript_revisions (run_id, state)"))
        session.execute(text("INSERT INTO video_generations VALUES ('video','GENERATING')"))
        session.execute(text("INSERT INTO transcript_revisions VALUES ('audio','PENDING')"))
        cutoff = NOW - timedelta(days=7)
        old, young = cutoff - timedelta(seconds=1), cutoff + timedelta(seconds=1)
        for key, state, end, updated, job in [
            ("completed", "COMPLETED", old, young, None),
            ("failed", "FAILED", None, old, "FAILED"),
            ("abandoned", "ABANDONED", old, old, None),
            ("boundary", "COMPLETED", cutoff, old, None),
            ("young", "FAILED", young, old, None),
            ("review", "SCRIPT_REVIEW", None, old, None),
            ("video", "FAILED", old, old, None),
            ("busy", "FAILED", old, old, "AWAITING_RECONCILIATION"),
            ("idle", "INPUT_PROCESSING", None, old, "FAILED"),
            ("audio", "INPUT_PROCESSING", None, old, "FAILED"),
            ("recent", "INPUT_PROCESSING", None, young, "FAILED"),
        ]:
            session.execute(
                text("""INSERT INTO runs VALUES
                (:key,NULL,NULL,:state,1,1,:end,:updated,:job,1,NULL,NULL)"""),
                dict(
                    key=key,
                    state=state,
                    end=end.strftime("%Y-%m-%d %H:%M:%S.%f") if end else None,
                    updated=updated.strftime("%Y-%m-%d %H:%M:%S.%f"),
                    job=job,
                ),
            )
        assert expire_runs(session, NOW, 20, 0) == {"queued": 0}
        assert expire_runs(session, NOW, 20, 7) == {"queued": 4}
        assert {c.args[0]["run_id"] for c in queue.call_args_list} == {
            "completed",
            "failed",
            "abandoned",
            "idle",
        }
        assert expire_runs(session, NOW, 1, 7) == {"queued": 1}


@pytest.mark.parametrize("kind", ["PARENT_ACCOUNT", "ORGANIZATION"])
def test_system_command_preserves_owner_scope(kind: str) -> None:
    session = Mock()
    session.execute.return_value.rowcount = 1
    row = dict(
        run_id=str(uuid4()),
        actor_scope_kind=kind,
        actor_scope_ref="owner",
        revision=2,
        version=4,
        run_state="COMPLETED",
    )
    SqlParentStoryRunRepository(session).queue_system_lifecycle(
        row, now=NOW, profile_deletion=False
    )
    writes = [c.args[0].compile().params for c in session.execute.call_args_list]
    event = next(w for w in writes if "event_type" in w)
    assert event["owner_scope_kind"] == kind
    assert event["owner_scope_ref"] == "owner"
    assert event["payload"]["actor_ref"] == "system:media-retention"
    assert writes[-1]["operation"] == "DELETE_RUN"
    assert writes[-1]["actor_scope_ref"] == "system:media-retention"
    session.commit.assert_not_called()


@pytest.mark.parametrize(
    ("state", "operation"),
    [
        ("VIDEO_READY", "CANCEL_RUN"),
        ("VIDEO_GENERATING", "CANCEL_RUN"),
        ("COMPLETED", "DELETE_RUN"),
        ("FAILED", "DELETE_RUN"),
    ],
)
def test_profile_requests_use_shared_lifecycle(state: str, operation: str) -> None:
    session = Mock()
    session.execute.return_value.rowcount = 1
    row = dict(
        run_id=str(uuid4()),
        actor_scope_kind="PARENT_ACCOUNT",
        actor_scope_ref="owner",
        revision=2,
        version=4,
        run_state=state,
    )
    SqlParentStoryRunRepository(session).queue_system_lifecycle(row, now=NOW, profile_deletion=True)
    receipt = session.execute.call_args.args[0].compile().params
    assert receipt["operation"] == operation
    assert receipt["actor_scope_ref"] == "system:profile-deletion"


def test_profile_waits_for_purge_and_removes_all_snapshots_once() -> None:
    session = Mock()
    profile = Mock(parent_profile_id=uuid4(), state="DELETE_PENDING", deleted_at=None)
    session.scalars.return_value.all.side_effect = [[profile], [profile], [profile], []]
    session.execute.return_value.mappings.return_value.all.side_effect = [[{"run_id": "a"}], [], []]
    session.scalar.side_effect = [True, False]
    with patch.object(SqlParentStoryRunRepository, "queue_system_lifecycle") as queue:
        assert delete_pending_profiles(session, NOW, 1) == {"queued": 1, "deleted": 0}
        queue.assert_called_once_with({"run_id": "a"}, now=NOW, profile_deletion=True)
        assert delete_pending_profiles(session, NOW, 1) == {"queued": 0, "deleted": 0}
        assert profile.deleted_at is None
        session.flush.assert_not_called()
        assert delete_pending_profiles(session, NOW, 1) == {"queued": 0, "deleted": 1}
        assert profile.state == "DELETED" and profile.current_revision_no is None
        assert profile.deleted_at == NOW
        assert delete_pending_profiles(session, NOW, 1) == {"queued": 0, "deleted": 0}
    deletes = [c.args[0] for c in session.execute.call_args_list if c.args[0].is_delete]
    assert {d.table.name for d in deletes} == {
        "profile_revisions",
        "profile_context_entries",
        "profile_support_needs",
        "command_receipts",
    }
    assert all(
        str(profile.parent_profile_id) in {str(v) for v in d.compile().params.values()}
        for d in deletes
    )
