"""StoryRun-lite persistence metadata; no provider or framework behavior lives here."""

from __future__ import annotations

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    MetaData,
    Numeric,
    SmallInteger,
    String,
    Table,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID

CORE_METADATA = MetaData()
STORY_SCHEMA = "story"
STORY_METADATA = MetaData(schema=STORY_SCHEMA)

upload_sessions = Table(
    "storyrun_upload_sessions",
    CORE_METADATA,
    Column("upload_session_id", String(36), primary_key=True),
    Column("actor_scope_kind", String(32), nullable=False),
    Column("actor_scope_ref", String(128), nullable=False),
    Column("target_kind", String(32), nullable=False),
    Column("target_ref", String(128), nullable=False),
    Column("purpose", String(32), nullable=False),
    Column("expected_media_type", String(32), nullable=False),
    Column("expected_size_bytes", BigInteger, nullable=False),
    Column("expected_sha256", String(64), nullable=False),
    Column("part_size_bytes", Integer, nullable=False),
    Column("max_total_bytes", BigInteger, nullable=False),
    Column("max_parts", Integer, nullable=False),
    Column("state", String(24), nullable=False),
    Column("state_version", BigInteger, nullable=False),
    Column("staging_key", String(128), nullable=False),
    Column("aggregate_sha256", String(64)),
    Column("actual_size_bytes", BigInteger),
    Column("asset_ref", String(256)),
    Column("asset_version", Integer),
    Column("derived_asset_ref", String(256)),
    Column("derived_asset_version", Integer),
    Column("error_code", String(64)),
    Column("admission_gate_open", Boolean, nullable=False, server_default=text("false")),
    Column("claim_version", BigInteger),
    Column("expires_at", DateTime(timezone=True), nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    Column("updated_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    CheckConstraint(
        "expected_size_bytes BETWEEN 1 AND 20971520", name="ck_core_upload_expected_size"
    ),
    CheckConstraint("length(expected_sha256) = 64", name="ck_core_upload_expected_sha"),
    CheckConstraint(
        "part_size_bytes = 4194304 AND max_parts = 5 AND max_total_bytes = 20971520",
        name="ck_core_upload_limits",
    ),
    CheckConstraint(
        "state IN ('RECEIVING','PENDING','PROCESSING','READY','FAILED','ABORTED','EXPIRED')",
        name="ck_core_upload_state",
    ),
    CheckConstraint("state_version > 0", name="ck_core_upload_version"),
)
Index(
    "ix_storyrun_upload_owner_state",
    upload_sessions.c.actor_scope_kind,
    upload_sessions.c.actor_scope_ref,
    upload_sessions.c.state,
)
Index("ix_storyrun_upload_recovery", upload_sessions.c.state, upload_sessions.c.updated_at)

upload_parts = Table(
    "storyrun_upload_parts",
    CORE_METADATA,
    Column("upload_part_id", String(36), primary_key=True),
    Column(
        "upload_session_id",
        String(36),
        ForeignKey("storyrun_upload_sessions.upload_session_id", ondelete="CASCADE"),
        nullable=False,
    ),
    Column("part_number", Integer, nullable=False),
    Column("byte_size", Integer, nullable=False),
    Column("sha256", String(64), nullable=False),
    Column("storage_object_ref", String(128), nullable=False),
    Column("received_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    UniqueConstraint("upload_session_id", "part_number", name="uq_core_upload_part_number"),
    CheckConstraint("part_number BETWEEN 1 AND 5", name="ck_core_upload_part_number"),
    CheckConstraint("byte_size BETWEEN 1 AND 4194304", name="ck_core_upload_part_size"),
    CheckConstraint("length(sha256) = 64", name="ck_core_upload_part_sha"),
)

upload_command_receipts = Table(
    "core_upload_command_receipts",
    CORE_METADATA,
    Column("receipt_id", String(36), primary_key=True),
    Column("actor_scope_kind", String(32), nullable=False),
    Column("actor_scope_ref", String(128), nullable=False),
    Column("operation", String(32), nullable=False),
    Column("idempotency_scope_kind", String(32), nullable=False),
    Column("idempotency_scope_ref", String(128), nullable=False),
    Column("idempotency_key_sha256", String(64), nullable=False),
    Column("request_fingerprint_sha256", String(64), nullable=False),
    Column("state", String(12), nullable=False),
    Column("response_status", Integer),
    Column("response_resource_version", BigInteger),
    Column("response_body", JSONB),
    Column(
        "resource_ref",
        String(36),
        ForeignKey("storyrun_upload_sessions.upload_session_id", ondelete="RESTRICT"),
    ),
    Column("resource_version", BigInteger),
    Column("state_version", BigInteger, nullable=False, server_default=text("1")),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    Column("finalized_at", DateTime(timezone=True)),
    UniqueConstraint(
        "actor_scope_kind",
        "actor_scope_ref",
        "operation",
        "idempotency_scope_kind",
        "idempotency_scope_ref",
        "idempotency_key_sha256",
        name="uq_core_upload_receipt_identity",
    ),
    CheckConstraint(
        "actor_scope_kind IN ('PARENT_ACCOUNT','ORGANIZATION')",
        name="ck_core_upload_receipt_actor_kind",
    ),
    CheckConstraint(
        "operation IN ('CREATE_UPLOAD_SESSION','COMPLETE_UPLOAD','ABORT_UPLOAD')",
        name="ck_core_upload_receipt_operation",
    ),
    CheckConstraint(
        "idempotency_scope_kind IN ('COLLECTION','UPLOAD_SESSION')",
        name="ck_core_upload_receipt_scope_kind",
    ),
    CheckConstraint(
        "length(idempotency_key_sha256) = 64 AND length(request_fingerprint_sha256) = 64",
        name="ck_core_upload_receipt_hashes",
    ),
    CheckConstraint("state IN ('PENDING','FINAL')", name="ck_core_upload_receipt_state"),
    CheckConstraint("state_version > 0", name="ck_core_upload_receipt_version"),
    CheckConstraint(
        "response_body IS NULL OR octet_length(response_body::text) <= 262144",
        name="ck_core_upload_receipt_body_bound",
    ),
    CheckConstraint(
        "(state = 'PENDING' AND response_status IS NULL AND "
        "response_resource_version IS NULL AND response_body IS NULL "
        "AND finalized_at IS NULL) OR "
        "(state = 'FINAL' AND response_status BETWEEN 100 AND 599 "
        "AND response_body IS NOT NULL AND finalized_at IS NOT NULL)",
        name="ck_core_upload_receipt_final_shape",
    ),
)
Index(
    "ix_core_upload_receipt_recovery",
    upload_command_receipts.c.state,
    upload_command_receipts.c.created_at,
)

asset_lineage = Table(
    "core_asset_lineage",
    CORE_METADATA,
    Column("lineage_id", String(36), primary_key=True),
    Column("source_asset_ref", String(256), nullable=False),
    Column("source_asset_version", Integer, nullable=False),
    Column("derived_asset_ref", String(256), nullable=False),
    Column("derived_asset_version", Integer, nullable=False),
    Column("source_sha256", String(64), nullable=False),
    Column("derived_sha256", String(64), nullable=False),
    Column("source_size_bytes", BigInteger, nullable=False),
    Column("derived_size_bytes", BigInteger, nullable=False),
    Column("transform_kind", String(48), nullable=False),
    Column("transform_version", String(48), nullable=False),
    Column("scanner_name", String(64), nullable=False),
    Column("scanner_version", String(128), nullable=False),
    Column("scanner_sha256", String(64), nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    UniqueConstraint(
        "source_asset_ref",
        "source_asset_version",
        "derived_asset_ref",
        "derived_asset_version",
        "transform_kind",
        name="uq_core_asset_lineage_edge",
    ),
    CheckConstraint(
        "source_asset_version > 0 AND derived_asset_version > 0",
        name="ck_core_asset_lineage_versions",
    ),
    CheckConstraint(
        "length(source_sha256) = 64 AND length(derived_sha256) = 64 "
        "AND length(scanner_sha256) = 64",
        name="ck_core_asset_lineage_hashes",
    ),
    CheckConstraint(
        "source_size_bytes > 0 AND derived_size_bytes > 0", name="ck_core_asset_lineage_sizes"
    ),
    # The migration adds the composite FKs to core_asset_metadata; it is mapped by the existing
    # Core metadata object, which is kept separate to preserve the approved file boundary.
)

story_runs = Table(
    "runs",
    STORY_METADATA,
    Column("run_id", String(36), primary_key=True),
    Column("actor_scope_kind", String(32), nullable=False),
    Column("actor_scope_ref", String(128), nullable=False),
    # FR-C-08 (D-218 A-4): NULL only on the DELETED tombstone; code keeps it required for
    # every run that is not DELETED.
    Column("profile_ref", String(128), nullable=True),
    Column("child_age_months", Integer, nullable=True),
    Column("run_state", String(32), nullable=False),
    Column("revision", BigInteger, nullable=False),
    Column("version", BigInteger, nullable=False),
    Column("job_state", String(32)),
    Column("retryable", Boolean, nullable=False, server_default=text("false")),
    Column("action_required", String(32)),
    Column("asset_ref", String(256)),
    Column("derived_asset_ref", String(256)),
    Column("understanding_revision", Integer),
    Column("subject_label", String(256)),
    Column("confidence", Numeric(4, 3)),
    Column("result_sha256", String(64)),
    Column("raw_body_sha256", String(64)),
    Column("provider_job_id", String(36)),
    Column("provider_attempt_id", String(36)),
    Column("dispatch_gate_open", Boolean, nullable=False, server_default=text("false")),
    Column("dispatch_claimed_version", BigInteger),
    Column("error_code", String(64)),
    Column("active_owner_parent_account_id", String(128)),
    Column("current_input_revision", Integer),
    # DDL-B1 part 2 (T-1a): the current video generation of the run (REG l.373; the run match is
    # enforced in code), the adult-wait clock and the closeout markers T-1d1 reads.
    Column(
        "current_video_generation_id",
        String(36),
        ForeignKey(
            "story.video_generations.video_generation_id",
            ondelete="SET NULL",
            use_alter=True,
            name="fk_story_run_current_video_generation",
        ),
    ),
    Column("adult_wait_started_at", DateTime(timezone=True)),
    Column("last_meaningful_activity_at", DateTime(timezone=True)),
    Column("finished_at", DateTime(timezone=True)),
    # DDL-B2 (T-4b2, owner approval by name): the Teacher lock (the Parent lock stays above), the
    # lesson occurrence the run was created for and the creator (provenance only, SRS l.553).
    Column("active_owner_teacher_id", String(36)),
    Column("occurrence_ref", String(36)),
    Column("created_by_actor_ref", String(36)),
    # T-6b DDL-BE1: immutable class binding and the epoch invalidating stale owner claims.
    Column("organization_ref", String(128)),
    Column("class_ref", String(128)),
    Column("owner_epoch", BigInteger, nullable=False, server_default=text("0")),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    Column("updated_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    UniqueConstraint(
        "run_id", "actor_scope_kind", "actor_scope_ref", name="uq_story_run_owner_scope"
    ),
    CheckConstraint(
        "actor_scope_kind IN ('PARENT_ACCOUNT','ORGANIZATION')", name="ck_story_run_owner_kind"
    ),
    CheckConstraint("revision > 0 AND version > 0", name="ck_story_run_versions"),
    CheckConstraint(
        "current_input_revision IS NULL OR current_input_revision > 0",
        name="ck_story_run_current_input_revision",
    ),
    CheckConstraint(
        "run_state IN ('DRAFT','INPUT_PROCESSING','INPUT_REVIEW','SUBJECT_REVIEW',"
        "'PREPARATION_REVIEW','STORY_GENERATING','SCRIPT_REVIEW','VIDEO_ADMISSION_PENDING',"
        "'VIDEO_QUEUED','VIDEO_GENERATING','VIDEO_SAFETY_VALIDATING','VIDEO_READY',"
        "'SAFETY_BLOCKED','COMPLETED','FAILED','ABANDONED','DELETE_PENDING','DELETED',"
        "'SCRIPT_GENERATING','SCRIPT_GENERATION_UNKNOWN')",
        name="ck_story_run_state",
    ),
    CheckConstraint(
        "child_age_months IS NULL OR child_age_months BETWEEN 36 AND 120",
        name="ck_story_run_child_age_months",
    ),
    CheckConstraint(
        "job_state IS NULL OR job_state IN ('QUEUED','RUNNING','SUCCEEDED',"
        "'FAILED','AWAITING_RECONCILIATION')",
        name="ck_story_run_job_state",
    ),
    CheckConstraint(
        "confidence IS NULL OR confidence BETWEEN 0 AND 1", name="ck_story_run_confidence"
    ),
    CheckConstraint(
        "(occurrence_ref IS NULL) = (created_by_actor_ref IS NULL) AND "
        "(organization_ref IS NULL) = (class_ref IS NULL)",
        name="ck_story_run_teacher_pins",
    ),
    CheckConstraint(
        "occurrence_ref IS NULL OR (organization_ref IS NOT NULL AND class_ref IS NOT NULL)",
        name="ck_story_run_teacher_binding",
    ),
    CheckConstraint(
        "active_owner_teacher_id IS NULL OR (occurrence_ref IS NOT NULL "
        "AND organization_ref IS NOT NULL AND class_ref IS NOT NULL "
        "AND actor_scope_kind = 'ORGANIZATION' AND active_owner_parent_account_id IS NULL)",
        name="ck_story_run_teacher_owner",
    ),
    CheckConstraint(
        "active_owner_teacher_id IS NULL OR run_state NOT IN "
        "('COMPLETED','FAILED','ABANDONED','DELETE_PENDING','DELETED')",
        name="ck_story_run_teacher_lock_state",
    ),
    CheckConstraint("owner_epoch >= 0", name="ck_story_run_owner_epoch"),
)
Index(
    "uq_story_run_active_teacher",
    story_runs.c.active_owner_teacher_id,
    unique=True,
    postgresql_where=story_runs.c.active_owner_teacher_id.is_not(None),
)
Index(
    "uq_story_run_active_occurrence",
    story_runs.c.occurrence_ref,
    unique=True,
    postgresql_where=story_runs.c.active_owner_teacher_id.is_not(None),
)
Index(
    "ix_story_run_occurrence",
    story_runs.c.occurrence_ref,
    postgresql_where=story_runs.c.occurrence_ref.is_not(None),
)
Index(
    "ix_story_run_teacher_class_owner",
    story_runs.c.organization_ref,
    story_runs.c.class_ref,
    story_runs.c.active_owner_teacher_id,
    postgresql_where=story_runs.c.active_owner_teacher_id.is_not(None),
)
Index(
    "uq_story_run_active_parent",
    story_runs.c.active_owner_parent_account_id,
    unique=True,
    postgresql_where=story_runs.c.active_owner_parent_account_id.is_not(None),
)
Index(
    "ix_story_run_owner_updated",
    story_runs.c.actor_scope_kind,
    story_runs.c.actor_scope_ref,
    story_runs.c.updated_at,
)

run_audio_inputs = Table(
    "run_audio_inputs",
    STORY_METADATA,
    Column("audio_input_id", String(36), primary_key=True),
    Column(
        "run_id", String(36), ForeignKey("story.runs.run_id", ondelete="CASCADE"), nullable=False
    ),
    Column("owner_subject", String(256), nullable=False),
    Column("idempotency_key_sha256", String(64), nullable=False),
    Column("request_sha256", String(64), nullable=False),
    Column("asset_ref", String(256), nullable=False),
    Column("asset_sha256", String(64), nullable=False),
    Column("media_type", String(32), nullable=False),
    Column("size_bytes", BigInteger, nullable=False),
    Column("duration_ms", Integer, nullable=False),
    Column("scanner_name", String(64), nullable=False),
    Column("scanner_version", String(128), nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    UniqueConstraint("run_id", "audio_input_id", name="uq_story_run_audio_owner"),
    UniqueConstraint("run_id", "idempotency_key_sha256", name="uq_story_run_audio_idempotency"),
    CheckConstraint(
        "length(idempotency_key_sha256) = 64 AND length(request_sha256) = 64",
        name="ck_story_run_audio_request_hashes",
    ),
    CheckConstraint("length(asset_sha256) = 64", name="ck_story_run_audio_asset_hash"),
    CheckConstraint(
        "media_type IN ('audio/wav','audio/mp4','audio/webm','audio/ogg')",
        name="ck_story_run_audio_media_type",
    ),
    CheckConstraint("size_bytes BETWEEN 1 AND 20971520", name="ck_story_run_audio_size"),
    CheckConstraint("duration_ms BETWEEN 1 AND 120000", name="ck_story_run_audio_duration"),
)
Index(
    "ix_story_run_audio_asset",
    run_audio_inputs.c.asset_ref,
    run_audio_inputs.c.created_at,
)

parent_audio_transcript_revisions = Table(
    "parent_audio_transcript_revisions",
    STORY_METADATA,
    Column("transcript_revision_id", String(36), primary_key=True),
    Column("run_id", String(36), nullable=False),
    Column("audio_input_id", String(36), nullable=False),
    Column("revision_no", Integer, nullable=False),
    Column("transcript_raw", String(4000), nullable=False),
    Column("transcript_confirmed", String(500)),
    Column("language", String(16), nullable=False),
    Column("language_probability", Numeric(5, 4), nullable=False),
    Column("model_id", String(160), nullable=False),
    Column("model_revision", String(80), nullable=False),
    Column("provider_call_id", String(96), nullable=False),
    Column("state", String(16), nullable=False),
    Column("created_by", String(256), nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    Column("confirmed_by", String(256)),
    Column("confirmed_at", DateTime(timezone=True)),
    ForeignKeyConstraint(
        ["run_id", "audio_input_id"],
        ["story.run_audio_inputs.run_id", "story.run_audio_inputs.audio_input_id"],
        ondelete="RESTRICT",
        name="fk_story_transcript_audio",
    ),
    UniqueConstraint("run_id", "transcript_revision_id", name="uq_story_transcript_owner"),
    UniqueConstraint("run_id", "revision_no", name="uq_parent_audio_transcript_revision"),
    CheckConstraint("revision_no > 0", name="ck_story_transcript_revision_no"),
    CheckConstraint("state IN ('DRAFT','CONFIRMED','SUPERSEDED')", name="ck_story_transcript_state"),
    CheckConstraint("language = 'vi'", name="ck_story_transcript_language"),
    CheckConstraint(
        "language_probability BETWEEN 0 AND 1", name="ck_story_transcript_probability"
    ),
    CheckConstraint(
        "length(trim(transcript_raw)) <= 4000", name="ck_story_transcript_raw_length"
    ),
    CheckConstraint(
        "transcript_confirmed IS NULL OR "
        "length(trim(transcript_confirmed)) BETWEEN 1 AND 500",
        name="ck_story_transcript_confirmed_length",
    ),
    CheckConstraint(
        "(state = 'CONFIRMED' AND transcript_confirmed IS NOT NULL "
        "AND confirmed_by IS NOT NULL AND confirmed_at IS NOT NULL) OR "
        "(state IN ('DRAFT','SUPERSEDED'))",
        name="ck_story_transcript_confirmation_shape",
    ),
)

run_inputs = Table(
    "run_inputs",
    STORY_METADATA,
    Column("run_input_id", String(36), primary_key=True),
    Column(
        "run_id", String(36), ForeignKey("story.runs.run_id", ondelete="CASCADE"), nullable=False
    ),
    Column("input_revision", Integer, nullable=False),
    Column("typed_idea", String(500)),
    Column("idea_source", String(16)),
    Column("audio_input_id", String(36)),
    Column("transcript_revision_id", String(36)),
    # DDL-B1 part 1 (T-2c): the voice idea; hash, type and size live in core_asset_metadata.
    Column("voice_asset_ref", String(256)),
    Column("voice_asset_version", Integer),
    Column("voice_duration_ms", Integer),
    Column("original_asset_ref", String(256)),
    Column("original_asset_version", Integer),
    Column("original_sha256", String(64)),
    Column("original_media_type", String(32)),
    Column("original_size_bytes", BigInteger),
    Column("derived_asset_ref", String(256)),
    Column("derived_asset_version", Integer),
    Column("derived_sha256", String(64)),
    Column("derived_media_type", String(32)),
    Column("derived_size_bytes", BigInteger),
    Column("source_profile_revision_ref", PG_UUID(as_uuid=False)),
    Column("context_revision", Integer),
    Column("context_snapshot", JSONB),
    Column("context_snapshot_sha256", String(64)),
    Column("lesson_pin_snapshot", JSONB),
    Column("lesson_pin_snapshot_sha256", String(64)),
    Column("context_confirmed_by", String(256)),
    Column("context_confirmed_at", DateTime(timezone=True)),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    UniqueConstraint("run_id", "input_revision", name="uq_story_run_input_revision"),
    UniqueConstraint("run_id", "run_input_id", name="uq_story_run_input_owner"),
    ForeignKeyConstraint(
        ["run_id", "audio_input_id"],
        ["story.run_audio_inputs.run_id", "story.run_audio_inputs.audio_input_id"],
        ondelete="RESTRICT",
        name="fk_story_run_input_audio",
    ),
    ForeignKeyConstraint(
        ["run_id", "transcript_revision_id"],
        [
            "story.parent_audio_transcript_revisions.run_id",
            "story.parent_audio_transcript_revisions.transcript_revision_id",
        ],
        ondelete="RESTRICT",
        name="fk_story_run_input_transcript",
    ),
    CheckConstraint(
        "input_revision > 0 AND ("
        "(original_asset_ref IS NULL AND original_asset_version IS NULL "
        "AND original_sha256 IS NULL AND original_media_type IS NULL "
        "AND original_size_bytes IS NULL "
        "AND derived_asset_ref IS NULL AND derived_asset_version IS NULL "
        "AND derived_sha256 IS NULL AND derived_media_type IS NULL "
        "AND derived_size_bytes IS NULL) OR "
        "(original_asset_ref IS NOT NULL AND original_asset_version IS NOT NULL "
        "AND original_asset_version > 0 AND original_sha256 IS NOT NULL "
        "AND original_media_type IS NOT NULL AND original_size_bytes IS NOT NULL "
        "AND original_size_bytes > 0 AND derived_asset_ref IS NOT NULL "
        "AND derived_asset_version IS NOT NULL AND derived_asset_version > 0 "
        "AND derived_sha256 IS NOT NULL AND derived_media_type IS NOT NULL "
        "AND derived_size_bytes IS NOT NULL AND derived_size_bytes > 0))",
        name="ck_story_run_input_versions",
    ),
    CheckConstraint(
        "(typed_idea IS NULL AND voice_asset_ref IS NULL AND idea_source IS NULL) OR "
        "(typed_idea IS NOT NULL AND length(typed_idea) BETWEEN 1 AND 500 "
        "AND voice_asset_ref IS NULL AND idea_source = 'TEXT') OR "
        "(typed_idea IS NOT NULL AND length(typed_idea) BETWEEN 1 AND 500 "
        "AND voice_asset_ref IS NULL AND idea_source = 'TRANSCRIPT') OR "
        "(typed_idea IS NULL AND voice_asset_ref IS NOT NULL AND idea_source = 'VOICE') OR "
        "(typed_idea IS NOT NULL AND length(typed_idea) BETWEEN 1 AND 500 "
        "AND voice_asset_ref IS NOT NULL AND idea_source = 'TEXT_AND_VOICE')",
        name="ck_story_run_input_idea",
    ),
    CheckConstraint(
        "(voice_asset_ref IS NULL AND voice_asset_version IS NULL "
        "AND voice_duration_ms IS NULL) OR "
        "(voice_asset_ref IS NOT NULL AND voice_asset_version IS NOT NULL "
        "AND voice_asset_version > 0 AND voice_duration_ms IS NOT NULL "
        "AND voice_duration_ms BETWEEN 1 AND 120000)",
        name="ck_story_run_input_voice",
    ),
    CheckConstraint(
        "(original_sha256 IS NULL AND derived_sha256 IS NULL) OR "
        "(original_sha256 IS NOT NULL AND derived_sha256 IS NOT NULL "
        "AND length(original_sha256) = 64 AND length(derived_sha256) = 64)",
        name="ck_story_run_input_hashes",
    ),
    CheckConstraint(
        "(original_size_bytes IS NULL AND derived_size_bytes IS NULL) OR "
        "(original_size_bytes IS NOT NULL AND derived_size_bytes IS NOT NULL "
        "AND original_size_bytes BETWEEN 1 AND 20971520 "
        "AND derived_size_bytes BETWEEN 1 AND 5000000)",
        name="ck_story_run_input_sizes",
    ),
    CheckConstraint(
        "(context_snapshot IS NULL AND context_snapshot_sha256 IS NULL "
        "AND context_revision IS NULL AND source_profile_revision_ref IS NULL "
        "AND context_confirmed_by IS NULL "
        "AND context_confirmed_at IS NULL) OR "
        "(context_snapshot IS NOT NULL AND context_snapshot_sha256 IS NOT NULL "
        "AND context_snapshot_sha256 ~ '^[0-9a-f]{64}$' "
        "AND context_revision IS NOT NULL AND context_revision > 0 "
        "AND source_profile_revision_ref IS NOT NULL "
        "AND ((context_confirmed_by IS NULL AND context_confirmed_at IS NULL) OR "
        "(context_confirmed_by IS NOT NULL AND context_confirmed_at IS NOT NULL)) "
        "AND octet_length(context_snapshot::text) <= 32768)",
        name="ck_story_run_input_parent_context",
    ),
    CheckConstraint(
        "(lesson_pin_snapshot IS NULL AND lesson_pin_snapshot_sha256 IS NULL) OR "
        "(lesson_pin_snapshot IS NOT NULL AND lesson_pin_snapshot_sha256 IS NOT NULL "
        "AND lesson_pin_snapshot_sha256 ~ '^[0-9a-f]{64}$' "
        "AND octet_length(lesson_pin_snapshot::text) <= 1048576)",
        name="ck_story_run_input_lesson_pin_snapshot",
    ),
)

understanding_revisions = Table(
    "understanding_revisions",
    STORY_METADATA,
    Column("understanding_revision_id", String(36), primary_key=True),
    Column("run_id", String(36), nullable=False),
    Column("run_input_id", String(36), nullable=False),
    Column("revision_no", Integer, nullable=False),
    Column("subject_label", String(256), nullable=False),
    Column("confidence", Numeric(4, 3), nullable=False),
    Column("canonical_result_sha256", String(64), nullable=False),
    Column("raw_body_sha256", String(64)),
    Column("result_snapshot", JSONB, nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    ForeignKeyConstraint(
        ["run_id", "run_input_id"],
        ["story.run_inputs.run_id", "story.run_inputs.run_input_id"],
        ondelete="CASCADE",
        name="fk_story_understanding_run_input",
    ),
    UniqueConstraint("run_id", "revision_no", name="uq_story_understanding_revision"),
    CheckConstraint(
        "revision_no > 0 AND confidence BETWEEN 0 AND 1", name="ck_story_understanding_values"
    ),
    CheckConstraint(
        "length(canonical_result_sha256) = 64 AND "
        "(raw_body_sha256 IS NULL OR length(raw_body_sha256) = 64)",
        name="ck_story_understanding_hashes",
    ),
    CheckConstraint(
        "octet_length(result_snapshot::text) <= 262144",
        name="ck_story_understanding_snapshot_bound",
    ),
)

transcript_revisions = Table(
    "transcript_revisions",
    STORY_METADATA,
    Column("transcript_revision_id", String(36), primary_key=True),
    Column("run_id", String(36), nullable=False),
    Column("run_input_id", String(36), nullable=False),
    Column("source_asset_ref", String(256), nullable=False),
    Column("revision_no", Integer, nullable=False),
    Column("origin", String(24), nullable=False),
    Column("state", String(24), nullable=False),
    Column("raw_transcript", Text),
    Column("adult_corrected_text", String(500)),
    Column("transcript_sha256", String(64)),
    Column("language", String(16)),
    Column("asr_profile_ref", String(128)),
    Column("model_revision", String(128)),
    Column("config_hash", String(64)),
    Column("segment_timing", JSONB),
    Column("error_code", String(64)),
    Column("reviewed_by", String(256)),
    Column("reviewed_at", DateTime(timezone=True)),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    ForeignKeyConstraint(
        ["run_id", "run_input_id"],
        ["story.run_inputs.run_id", "story.run_inputs.run_input_id"],
        ondelete="CASCADE",
        name="fk_story_transcript_run_input",
    ),
    UniqueConstraint("run_id", "revision_no", name="uq_story_transcript_revision"),
    CheckConstraint("revision_no > 0", name="ck_story_transcript_revision_no"),
    CheckConstraint("origin IN ('ASR','ADULT_CORRECTION')", name="ck_story_transcript_origin"),
    CheckConstraint(
        "state IN ('PENDING','NEEDS_CONFIRMATION','CONFIRMED','SUPERSEDED','FAILED')",
        name="ck_story_transcript_state",
    ),
    CheckConstraint(
        "(raw_transcript IS NULL OR length(raw_transcript) <= 20000) AND "
        "(adult_corrected_text IS NULL OR length(adult_corrected_text) BETWEEN 1 AND 500)",
        name="ck_story_transcript_text_bound",
    ),
    CheckConstraint(
        "(transcript_sha256 IS NULL OR transcript_sha256 ~ '^[0-9a-f]{64}$') AND "
        "(state NOT IN ('NEEDS_CONFIRMATION','CONFIRMED') OR "
        "(transcript_sha256 IS NOT NULL AND "
        "(raw_transcript IS NOT NULL OR adult_corrected_text IS NOT NULL)))",
        name="ck_story_transcript_hash",
    ),
    CheckConstraint(
        "state <> 'CONFIRMED' OR (reviewed_by IS NOT NULL AND reviewed_at IS NOT NULL)",
        name="ck_story_transcript_confirmed",
    ),
    CheckConstraint(
        "state <> 'FAILED' OR error_code IS NOT NULL", name="ck_story_transcript_failed"
    ),
    CheckConstraint(
        "origin <> 'ADULT_CORRECTION' OR adult_corrected_text IS NOT NULL",
        name="ck_story_transcript_correction",
    ),
    CheckConstraint(
        "segment_timing IS NULL OR octet_length(segment_timing::text) <= 65536",
        name="ck_story_transcript_timing_bound",
    ),
)
Index(
    "uq_story_transcript_confirmed",
    transcript_revisions.c.run_id,
    transcript_revisions.c.source_asset_ref,
    unique=True,
    postgresql_where=text("state = 'CONFIRMED'"),
)
Index(
    "uq_story_transcript_open",
    transcript_revisions.c.run_id,
    transcript_revisions.c.source_asset_ref,
    unique=True,
    postgresql_where=text("state IN ('PENDING','NEEDS_CONFIRMATION')"),
)

story_command_receipts = Table(
    "command_receipts",
    STORY_METADATA,
    Column("receipt_id", String(36), primary_key=True),
    Column("actor_scope_kind", String(32), nullable=False),
    Column("actor_scope_ref", String(128), nullable=False),
    Column("operation", String(32), nullable=False),
    Column("idempotency_scope_kind", String(32), nullable=False),
    Column("idempotency_scope_ref", String(128), nullable=False),
    Column("idempotency_key_sha256", String(64), nullable=False),
    Column("request_fingerprint_sha256", String(64), nullable=False),
    Column("state", String(12), nullable=False),
    Column("response_status", Integer),
    Column("response_resource_version", BigInteger),
    Column("response_body", JSONB),
    Column("resource_ref", String(36), ForeignKey("story.runs.run_id", ondelete="RESTRICT")),
    Column("resource_version", BigInteger),
    Column("state_version", BigInteger, nullable=False, server_default=text("1")),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    Column("finalized_at", DateTime(timezone=True)),
    UniqueConstraint(
        "actor_scope_kind",
        "actor_scope_ref",
        "operation",
        "idempotency_scope_kind",
        "idempotency_scope_ref",
        "idempotency_key_sha256",
        name="uq_story_command_receipt_identity",
    ),
    CheckConstraint(
        "actor_scope_kind IN ('PARENT_ACCOUNT','ORGANIZATION')", name="ck_story_receipt_actor_kind"
    ),
    CheckConstraint(
        "operation IN ('CREATE_RUN','ATTACH_ASSET','CONFIRM_SUBJECT','CONFIRM_CONTEXT',"
        "'CANCEL_RUN','GENERATE_STORY_REVISION','CONFIRM_STORY_REVISION','DELETE_RUN',"
        "'SUBMIT_IDEA','CONFIRM_TRANSCRIPT','CREATE_VIDEO_GENERATION',"
        "'MARK_VIDEO_UNSUITABLE','COMPLETE_RUN','SELECT_ACTIVITY','GENERATE_ACTIVITY_SET',"
        "'TRANSFER_TEACHER_OWNER','FORCE_CLOSE_RUN')",
        name="ck_story_receipt_operation",
    ),
    CheckConstraint(
        "idempotency_scope_kind IN ('COLLECTION','STORY_RUN')", name="ck_story_receipt_scope_kind"
    ),
    CheckConstraint(
        "length(idempotency_key_sha256) = 64 AND length(request_fingerprint_sha256) = 64",
        name="ck_story_receipt_hashes",
    ),
    CheckConstraint(
        "state IN ('PENDING','FINAL') AND state_version > 0", name="ck_story_receipt_state"
    ),
    CheckConstraint(
        "response_body IS NULL OR octet_length(response_body::text) <= 262144",
        name="ck_story_receipt_body_bound",
    ),
    CheckConstraint(
        "(state = 'PENDING' AND response_status IS NULL AND "
        "response_resource_version IS NULL AND response_body IS NULL "
        "AND finalized_at IS NULL) OR "
        "(state = 'FINAL' AND response_status BETWEEN 100 AND 599 "
        "AND response_body IS NOT NULL AND finalized_at IS NOT NULL)",
        name="ck_story_receipt_final_shape",
    ),
)
Index(
    "ix_story_receipt_recovery", story_command_receipts.c.state, story_command_receipts.c.created_at
)

review_decisions = Table(
    "review_decisions",
    STORY_METADATA,
    Column("decision_id", String(36), primary_key=True),
    Column(
        "run_id", String(36), ForeignKey("story.runs.run_id", ondelete="CASCADE"), nullable=False
    ),
    Column(
        "command_receipt_id",
        String(36),
        ForeignKey("story.command_receipts.receipt_id", ondelete="RESTRICT"),
        nullable=False,
        unique=True,
    ),
    Column("stage", String(32), nullable=False),
    Column("decision", String(24), nullable=False),
    Column("actor_scope_kind", String(32), nullable=False),
    Column("actor_scope_ref", String(128), nullable=False),
    Column("target_understanding_revision", Integer, nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    CheckConstraint(
        "stage = 'SUBJECT' AND decision = 'CONFIRM'", name="ck_story_review_decision_kind"
    ),
    CheckConstraint("target_understanding_revision > 0", name="ck_story_review_target_revision"),
)

story_revisions = Table(
    "story_revisions",
    STORY_METADATA,
    Column("story_revision_id", String(36), primary_key=True),
    Column(
        "run_id", String(36), ForeignKey("story.runs.run_id", ondelete="CASCADE"), nullable=False
    ),
    Column("revision_no", Integer, nullable=False),
    Column("status", String(32), nullable=False),
    Column("source_asset_sha256", String(64), nullable=False),
    Column("understanding_revision", Integer, nullable=False),
    Column("context_revision", Integer, nullable=False),
    Column("story_sha256", String(64)),
    Column("language", String(8)),
    Column("title", String(120)),
    Column("duration_ms", Integer),
    Column("story_content", JSONB),
    Column("schema_version", String(64), nullable=False),
    Column("prompt_version", String(64), nullable=False),
    Column("model_id", String(256), nullable=False),
    Column("model_revision", String(128), nullable=False),
    Column("request_sha256", String(64), nullable=False),
    Column("provider_call_id", String(128)),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    UniqueConstraint("run_id", "revision_no", name="uq_story_revision_run_no"),
    UniqueConstraint("run_id", "story_revision_id", name="uq_story_revision_run_owner"),
    CheckConstraint("revision_no BETWEEN 1 AND 4", name="ck_story_revision_no"),
    CheckConstraint(
        "status IN ('GENERATING','DRAFT','CONFIRMED','SUPERSEDED',"
        "'FAILED','AWAITING_RECONCILIATION')",
        name="ck_story_revision_status",
    ),
    CheckConstraint(
        "understanding_revision > 0 AND context_revision > 0", name="ck_story_revision_inputs"
    ),
    CheckConstraint(
        "length(source_asset_sha256) = 64 AND length(request_sha256) = 64",
        name="ck_story_revision_hashes",
    ),
    CheckConstraint(
        "story_sha256 IS NULL OR length(story_sha256) = 64", name="ck_story_revision_content_hash"
    ),
    CheckConstraint(
        "duration_ms IS NULL OR duration_ms BETWEEN 30000 AND 90000",
        name="ck_story_revision_duration",
    ),
    CheckConstraint(
        "(status IN ('GENERATING','FAILED','AWAITING_RECONCILIATION') AND story_sha256 IS NULL) OR "
        "(status IN ('DRAFT','CONFIRMED','SUPERSEDED') AND story_sha256 IS NOT NULL AND "
        "language = 'vi' AND title IS NOT NULL AND duration_ms IS NOT NULL "
        "AND story_content IS NOT NULL)",
        name="ck_story_revision_result_shape",
    ),
)
Index("ix_story_revision_run_status", story_revisions.c.run_id, story_revisions.c.status)

story_scenes = Table(
    "story_scenes",
    STORY_METADATA,
    Column("scene_id", String(36), primary_key=True),
    Column(
        "story_revision_id",
        String(36),
        ForeignKey("story.story_revisions.story_revision_id", ondelete="CASCADE"),
        nullable=False,
    ),
    Column("scene_index", Integer, nullable=False),
    Column("title", String(100), nullable=False),
    Column("action", String(500), nullable=False),
    Column("visual_prompt", String(900), nullable=False),
    Column("narration", String(500), nullable=False),
    Column("start_ms", Integer, nullable=False),
    Column("duration_ms", Integer, nullable=False),
    Column("character_anchors", JSONB, nullable=False),
    UniqueConstraint("story_revision_id", "scene_index", name="uq_story_scene_revision_index"),
    # DDL-B1 part 2 (T-1a): the target of the composite FK of story.video_generation_scenes.
    UniqueConstraint("story_revision_id", "scene_id", name="uq_story_scene_revision_scene"),
    CheckConstraint("scene_index BETWEEN 1 AND 15", name="ck_story_scene_index"),
    CheckConstraint(
        "start_ms >= 0 AND duration_ms BETWEEN 1000 AND 20000", name="ck_story_scene_timing"
    ),
)
Index("ix_story_scene_revision_order", story_scenes.c.story_revision_id, story_scenes.c.scene_index)

story_revision_reviews = Table(
    "story_revision_reviews",
    STORY_METADATA,
    Column("review_id", String(36), primary_key=True),
    Column("run_id", String(36), nullable=False),
    Column("story_revision_id", String(36), nullable=False),
    Column(
        "command_receipt_id",
        String(36),
        ForeignKey("story.command_receipts.receipt_id", ondelete="RESTRICT"),
        nullable=False,
        unique=True,
    ),
    Column("actor_scope_kind", String(32), nullable=False),
    Column("actor_scope_ref", String(128), nullable=False),
    Column("decision", String(24), nullable=False),
    Column("target_story_sha256", String(64), nullable=False),
    # DDL-B1c (V4-A T-1b-fix, migration 20261123_rv_0001): a re-confirmation of a spent review is
    # a new row of the same revision with the next epoch (1..3); rows are never updated.
    Column("review_epoch", SmallInteger, nullable=False, server_default=text("1")),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    ForeignKeyConstraint(
        ["run_id", "story_revision_id"],
        ["story.story_revisions.run_id", "story.story_revisions.story_revision_id"],
        ondelete="CASCADE",
        name="fk_story_revision_review_owner",
    ),
    UniqueConstraint("story_revision_id", "review_epoch", name="uq_story_revision_review_epoch"),
    # DDL-B1 part 2 (T-1a): the target of the composite FK of story.video_generations.
    UniqueConstraint(
        "run_id", "story_revision_id", "review_id", name="uq_story_review_run_revision"
    ),
    CheckConstraint("decision = 'CONFIRM'", name="ck_story_revision_review_decision"),
    CheckConstraint("review_epoch BETWEEN 1 AND 3", name="ck_story_revision_review_epoch"),
    CheckConstraint("length(target_story_sha256) = 64", name="ck_story_revision_review_hash"),
)

# DDL-B1 part 2 (T-1a, migration 20261120_vb_0002; REG l.380-381). One row is one video request
# (an intent first, then the accepted generation); the run holds the pointer to the current one.
# Opaque refs only: no quota balance, price or provider text lives here.
video_generations = Table(
    "video_generations",
    STORY_METADATA,
    Column("video_generation_id", String(36), primary_key=True),
    Column(
        "story_run_id",
        String(36),
        ForeignKey("story.runs.run_id", ondelete="CASCADE"),
        nullable=False,
    ),
    Column("story_revision_id", String(36), nullable=False),
    Column("story_review_id", String(36), nullable=False),
    Column("generation_no", Integer),
    Column("generation_kind", String(16), nullable=False),
    Column("state", String(24), nullable=False),
    Column("request_idempotency_key_hash", String(64), nullable=False),
    Column("request_fingerprint_sha256", String(64), nullable=False),
    Column("target_script_hash", String(64), nullable=False),
    Column("quality_reason_code", String(32)),
    Column("rejection_reason_code", String(32)),
    Column("compute_reservation_ref", String(128)),
    Column("compute_released_at", DateTime(timezone=True)),
    Column("billing_quota_usage_ref", String(128)),
    Column("job_ref", String(64)),
    Column("output_asset_ref", String(256)),
    Column("output_asset_version", Integer),
    Column("video_profile_ref", String(128)),
    Column("model_revision", String(128)),
    Column("config_hash", String(64)),
    Column(
        "technical_validation_state", String(16), nullable=False, server_default=text("'PENDING'")
    ),
    Column("technical_validation_measurements", JSONB(none_as_null=True), nullable=True),
    CheckConstraint(
        "technical_validation_measurements IS NULL OR "
        "jsonb_typeof(technical_validation_measurements) = 'object'",
        name="ck_video_technical_measurements_object",
    ),
    Column(
        "consistency_validation_state", String(16), nullable=False, server_default=text("'PENDING'")
    ),
    Column("safety_validation_state", String(16), nullable=False, server_default=text("'PENDING'")),
    Column("safety_policy_version", String(64)),
    Column("safety_finding_codes", JSONB),
    Column("admission_started_at", DateTime(timezone=True), nullable=False),
    Column("accepted_at", DateTime(timezone=True)),
    Column("rejected_at", DateTime(timezone=True)),
    Column("started_at", DateTime(timezone=True)),
    Column("completed_at", DateTime(timezone=True)),
    Column("safe_failure_code", String(64)),
    Column("generation_revision", Integer, nullable=False, server_default=text("1")),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    Column("updated_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    ForeignKeyConstraint(
        ["story_run_id", "story_revision_id"],
        ["story.story_revisions.run_id", "story.story_revisions.story_revision_id"],
        name="fk_vg_story_revision",
    ),
    ForeignKeyConstraint(
        ["story_run_id", "story_revision_id", "story_review_id"],
        [
            "story.story_revision_reviews.run_id",
            "story.story_revision_reviews.story_revision_id",
            "story.story_revision_reviews.review_id",
        ],
        name="fk_vg_story_review",
    ),
    UniqueConstraint("video_generation_id", "story_revision_id", name="uq_vg_generation_revision"),
    UniqueConstraint("job_ref", name="uq_vg_job_ref"),
    UniqueConstraint("story_run_id", "request_idempotency_key_hash", name="uq_vg_run_key"),
    CheckConstraint(
        "state IN ('ADMISSION_PENDING','ADMISSION_REJECTED','ACCEPTED','QUEUED','GENERATING',"
        "'TECHNICAL_VALIDATING','SAFETY_VALIDATING','READY','SAFETY_BLOCKED','FAILED',"
        "'REJECTED_BY_ADULT','SUPERSEDED')",
        name="ck_vg_state",
    ),
    CheckConstraint("generation_kind IN ('INITIAL','QUALITY_REGEN')", name="ck_vg_kind"),
    CheckConstraint(
        "technical_validation_state IN ('PENDING','PASSED','FAILED') "
        "AND consistency_validation_state IN ('PENDING','PASSED','FAILED') "
        "AND safety_validation_state IN ('PENDING','PASSED','FAILED')",
        name="ck_vg_validation_states",
    ),
    CheckConstraint(
        "length(request_idempotency_key_hash) = 64 AND length(request_fingerprint_sha256) = 64 "
        "AND length(target_script_hash) = 64",
        name="ck_vg_hashes",
    ),
    CheckConstraint("generation_revision > 0", name="ck_vg_revision"),
    CheckConstraint(
        "(output_asset_ref IS NULL AND output_asset_version IS NULL) OR "
        "(output_asset_ref IS NOT NULL AND output_asset_version IS NOT NULL "
        "AND output_asset_version > 0)",
        name="ck_vg_output",
    ),
    CheckConstraint(
        "(state = 'ADMISSION_PENDING' AND generation_no IS NULL AND accepted_at IS NULL "
        "AND rejected_at IS NULL AND billing_quota_usage_ref IS NULL AND job_ref IS NULL) OR "
        "(state = 'ADMISSION_REJECTED' AND generation_no IS NULL AND accepted_at IS NULL "
        "AND rejected_at IS NOT NULL AND billing_quota_usage_ref IS NULL AND job_ref IS NULL) OR "
        "(state NOT IN ('ADMISSION_PENDING','ADMISSION_REJECTED') "
        "AND generation_no BETWEEN 1 AND 3 AND accepted_at IS NOT NULL AND rejected_at IS NULL "
        "AND compute_reservation_ref IS NOT NULL AND billing_quota_usage_ref IS NOT NULL "
        "AND job_ref IS NOT NULL)",
        name="ck_vg_shape",
    ),
    CheckConstraint(
        "state <> 'READY' OR (output_asset_ref IS NOT NULL "
        "AND technical_validation_state = 'PASSED' AND consistency_validation_state = 'PASSED' "
        "AND safety_validation_state = 'PASSED' AND completed_at IS NOT NULL)",
        name="ck_vg_ready",
    ),
    CheckConstraint(
        "generation_kind = 'INITIAL' OR quality_reason_code IS NOT NULL", name="ck_vg_reason"
    ),
    CheckConstraint(
        "state <> 'REJECTED_BY_ADULT' OR rejection_reason_code IS NOT NULL",
        name="ck_vg_rejected_by_adult",
    ),
    CheckConstraint(
        "state NOT IN ('FAILED','ADMISSION_REJECTED') OR safe_failure_code IS NOT NULL",
        name="ck_vg_failure_code",
    ),
)
Index(
    "uq_vg_one_open",
    video_generations.c.story_run_id,
    unique=True,
    postgresql_where=text(
        "state IN ('ADMISSION_PENDING','ACCEPTED','QUEUED','GENERATING','TECHNICAL_VALIDATING',"
        "'SAFETY_VALIDATING')"
    ),
)
Index(
    "uq_vg_one_ready",
    video_generations.c.story_run_id,
    unique=True,
    postgresql_where=text("state = 'READY'"),
)
Index(
    "uq_vg_review_consumed",
    video_generations.c.story_review_id,
    unique=True,
    postgresql_where=text("state <> 'ADMISSION_REJECTED'"),
)
Index(
    "uq_vg_number",
    video_generations.c.story_run_id,
    video_generations.c.generation_no,
    unique=True,
    postgresql_where=text("generation_no IS NOT NULL"),
)

video_generation_scenes = Table(
    "video_generation_scenes",
    STORY_METADATA,
    Column("generation_scene_id", String(36), primary_key=True),
    Column("video_generation_id", String(36), nullable=False),
    Column("story_revision_id", String(36), nullable=False),
    Column("story_scene_id", String(36), nullable=False),
    Column("state", String(16), nullable=False),
    Column("clip_asset_ref", String(256)),
    Column("clip_asset_version", Integer),
    Column("source_job_ref", String(64)),
    Column("consistency_result_code", String(64)),
    Column("safe_failure_code", String(64)),
    Column("started_at", DateTime(timezone=True)),
    Column("completed_at", DateTime(timezone=True)),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    ForeignKeyConstraint(
        ["video_generation_id", "story_revision_id"],
        [
            "story.video_generations.video_generation_id",
            "story.video_generations.story_revision_id",
        ],
        ondelete="CASCADE",
        name="fk_vgs_generation",
    ),
    ForeignKeyConstraint(
        ["story_revision_id", "story_scene_id"],
        ["story.story_scenes.story_revision_id", "story.story_scenes.scene_id"],
        name="fk_vgs_scene",
    ),
    UniqueConstraint("video_generation_id", "story_scene_id", name="uq_vgs_generation_scene"),
    CheckConstraint("state IN ('QUEUED','GENERATING','READY','FAILED')", name="ck_vgs_state"),
    CheckConstraint(
        "(clip_asset_ref IS NULL AND clip_asset_version IS NULL) OR "
        "(clip_asset_ref IS NOT NULL AND clip_asset_version IS NOT NULL "
        "AND clip_asset_version > 0)",
        name="ck_vgs_clip",
    ),
)


# DDL-B3 (T-2e-a, SRS l.386, l.514, l.1412, l.1667): the Parent's main-activity selection of a run.
# Append-only (a BEFORE UPDATE trigger); a re-selection is a new row. The snapshot is lesson content
# copied into Story, so the FR-C-08 purge deletes the rows explicitly (``story_lifecycle_store``).
activity_selections = Table(
    "activity_selections",
    STORY_METADATA,
    Column("selection_id", String(36), primary_key=True),
    Column(
        "run_id", String(36), ForeignKey("story.runs.run_id", ondelete="CASCADE"), nullable=False
    ),
    Column("selection_no", Integer, nullable=False),
    Column("target_understanding_revision", Integer, nullable=False),
    Column("source_kind", String(24), nullable=False),
    Column("lesson_id", String(36)),
    Column("version_id", String(36)),
    Column("content_sha256", String(64)),
    Column("activity_index", Integer),
    Column("activity_snapshot", JSONB, nullable=False),
    Column("activity_snapshot_sha256", String(64), nullable=False),
    Column(
        "command_receipt_id",
        String(36),
        ForeignKey("story.command_receipts.receipt_id", ondelete="RESTRICT"),
        nullable=False,
    ),
    Column("actor_scope_kind", String(32), nullable=False),
    Column("actor_scope_ref", String(128), nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    UniqueConstraint("run_id", "selection_no", name="uq_as_run_selection_no"),
    UniqueConstraint("command_receipt_id", name="uq_as_command_receipt"),
    CheckConstraint("selection_no >= 1", name="ck_as_selection_no"),
    CheckConstraint("target_understanding_revision >= 1", name="ck_as_target_revision"),
    CheckConstraint("source_kind IN ('LESSON_ACTIVITY','AI_DRAFT')", name="ck_as_source_kind"),
    CheckConstraint(
        "(source_kind = 'LESSON_ACTIVITY' AND lesson_id IS NOT NULL AND version_id IS NOT NULL "
        "AND content_sha256 IS NOT NULL AND length(content_sha256) = 64 "
        "AND activity_index IS NOT NULL AND activity_index >= 0) OR "
        "(source_kind = 'AI_DRAFT' AND lesson_id IS NULL AND version_id IS NULL "
        "AND content_sha256 IS NULL AND activity_index IS NULL)",
        name="ck_as_shape",
    ),
    CheckConstraint("octet_length(activity_snapshot::text) <= 32768", name="ck_as_snapshot_bound"),
    CheckConstraint("length(activity_snapshot_sha256) = 64", name="ck_as_snapshot_hash"),
    CheckConstraint(
        "actor_scope_kind IN ('PARENT_ACCOUNT','ORGANIZATION')", name="ck_as_actor_kind"
    ),
)
Index(
    "ix_as_run_target",
    activity_selections.c.run_id,
    activity_selections.c.target_understanding_revision,
    activity_selections.c.selection_no,
)

# DDL-B4: each suggestion response is a bounded, immutable snapshot; repeated requests append a
# new set revision. The activity choice itself remains in ``activity_selections`` above.
activity_suggestion_sets = Table(
    "activity_suggestion_sets",
    STORY_METADATA,
    Column("suggestion_set_id", String(36), primary_key=True),
    Column(
        "run_id", String(36), ForeignKey("story.runs.run_id", ondelete="CASCADE"), nullable=False
    ),
    Column("set_revision", Integer, nullable=False),
    Column("understanding_revision", Integer, nullable=False),
    Column("input_revision", Integer, nullable=False),
    Column("context_revision", Integer, nullable=False),
    Column("selection_mode", String(32), nullable=False),
    Column("catalog_candidate_count", Integer, nullable=False),
    Column("activities_snapshot", JSONB, nullable=False),
    Column("activities_snapshot_sha256", String(64), nullable=False),
    Column("provider_call_id", String(128)),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    UniqueConstraint("run_id", "set_revision", name="uq_ass_run_set_revision"),
    UniqueConstraint("run_id", "suggestion_set_id", name="uq_ass_run_suggestion_set"),
    CheckConstraint("set_revision >= 1", name="ck_ass_set_revision"),
    CheckConstraint("understanding_revision >= 1", name="ck_ass_understanding_revision"),
    CheckConstraint("input_revision >= 1", name="ck_ass_input_revision"),
    CheckConstraint("context_revision >= 1", name="ck_ass_context_revision"),
    CheckConstraint(
        "selection_mode IN ('CATALOG_SELECTION','AI_GENERATED_FALLBACK')",
        name="ck_ass_selection_mode",
    ),
    CheckConstraint("catalog_candidate_count BETWEEN 0 AND 500", name="ck_ass_catalog_count"),
    CheckConstraint(
        "jsonb_typeof(activities_snapshot) = 'array' AND "
        "jsonb_array_length(activities_snapshot) BETWEEN 1 AND 24",
        name="ck_ass_snapshot_shape",
    ),
    CheckConstraint(
        "octet_length(activities_snapshot::text) <= 262144", name="ck_ass_snapshot_bound"
    ),
    CheckConstraint("length(activities_snapshot_sha256) = 64", name="ck_ass_snapshot_hash"),
    CheckConstraint(
        "provider_call_id IS NULL OR length(provider_call_id) <= 128",
        name="ck_ass_provider_call_id",
    ),
)
Index(
    "ix_ass_run_understanding_revision",
    activity_suggestion_sets.c.run_id,
    activity_suggestion_sets.c.understanding_revision,
    activity_suggestion_sets.c.set_revision,
)

# The pre-DDL-B3 Parent activity tables are retained under legacy names during the merge so rows
# already written on the dev branch survive. Current APIs use the version-pinned tables above.
legacy_parent_activity_suggestion_sets = Table(
    "legacy_parent_activity_suggestion_sets",
    STORY_METADATA,
    Column("suggestion_set_id", String(36), primary_key=True),
    Column("run_id", String(36), ForeignKey("story.runs.run_id", ondelete="CASCADE"), nullable=False),
    Column("owner_scope_kind", String(32), nullable=False),
    Column("owner_scope_ref", String(256), nullable=False),
    Column("input_revision", Integer, nullable=False),
    Column("understanding_revision", Integer, nullable=False),
    Column("selection_mode", String(32), nullable=False),
    Column("candidates_snapshot", JSONB, nullable=False),
    Column("candidates_sha256", String(64), nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    UniqueConstraint("run_id", "suggestion_set_id", name="uq_story_activity_suggestion_owner"),
    CheckConstraint("owner_scope_kind = 'PARENT_ACCOUNT'", name="ck_story_activity_suggestion_owner_kind"),
    CheckConstraint("input_revision > 0 AND understanding_revision > 0", name="ck_story_activity_suggestion_revisions"),
    CheckConstraint("selection_mode IN ('CATALOG_SELECTION','AI_GENERATED_FALLBACK')", name="ck_story_activity_suggestion_mode"),
    CheckConstraint("length(candidates_sha256) = 64", name="ck_story_activity_suggestion_hash"),
    CheckConstraint(
        "jsonb_typeof(candidates_snapshot) = 'array' AND octet_length(candidates_snapshot::text) <= 262144",
        name="ck_story_activity_suggestion_snapshot",
    ),
)
Index(
    "ix_story_activity_suggestion_current",
    legacy_parent_activity_suggestion_sets.c.run_id,
    legacy_parent_activity_suggestion_sets.c.input_revision,
    legacy_parent_activity_suggestion_sets.c.understanding_revision,
    legacy_parent_activity_suggestion_sets.c.created_at,
)
legacy_parent_activity_selections = Table(
    "legacy_parent_activity_selections",
    STORY_METADATA,
    Column("selection_id", String(36), primary_key=True),
    Column("run_id", String(36), nullable=False),
    Column("suggestion_set_id", String(36), nullable=False),
    Column("owner_scope_kind", String(32), nullable=False),
    Column("owner_scope_ref", String(256), nullable=False),
    Column("input_revision", Integer, nullable=False),
    Column("understanding_revision", Integer, nullable=False),
    Column("activity_selection_id", String(36), nullable=False),
    Column("selected_activity_sha256", String(64), nullable=False),
    Column("selected_activity_snapshot", JSONB, nullable=False),
    Column("state", String(16), nullable=False, server_default=text("'ACTIVE'")),
    Column("selected_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    ForeignKeyConstraint(
        ["run_id", "suggestion_set_id"],
        [
            "story.legacy_parent_activity_suggestion_sets.run_id",
            "story.legacy_parent_activity_suggestion_sets.suggestion_set_id",
        ],
        ondelete="RESTRICT",
        name="fk_story_activity_selection_suggestion_set",
    ),
    CheckConstraint("owner_scope_kind = 'PARENT_ACCOUNT'", name="ck_story_activity_selection_owner_kind"),
    CheckConstraint("input_revision > 0 AND understanding_revision > 0", name="ck_story_activity_selection_revisions"),
    CheckConstraint("length(selected_activity_sha256) = 64", name="ck_story_activity_selection_hash"),
    CheckConstraint("state IN ('ACTIVE','SUPERSEDED')", name="ck_story_activity_selection_state"),
    CheckConstraint(
        "jsonb_typeof(selected_activity_snapshot) = 'object' AND octet_length(selected_activity_snapshot::text) <= 65536",
        name="ck_story_activity_selection_snapshot",
    ),
)
Index(
    "uq_story_activity_selection_one_active",
    legacy_parent_activity_selections.c.run_id,
    unique=True,
    postgresql_where=text("state = 'ACTIVE'"),
)
Index(
    "ix_story_activity_selection_current",
    legacy_parent_activity_selections.c.run_id,
    legacy_parent_activity_selections.c.input_revision,
    legacy_parent_activity_selections.c.understanding_revision,
    legacy_parent_activity_selections.c.selected_at,
)


# FEAT-063 Rev67 activity suggestions use the immutable suggestion/selection records introduced
# by migration 20261114. The newer ``activity_selections`` table above is the StoryRun projection
# consumed by the first-story gate. Until the video-candidate foreign key is migrated, the
# selected row is mirrored to ``parent_activity_selections`` using the same opaque selection ID.
parent_activity_suggestion_sets = Table(
    "parent_activity_suggestion_sets",
    STORY_METADATA,
    Column("suggestion_set_id", String(36), primary_key=True),
    Column(
        "run_id", String(36), ForeignKey("story.runs.run_id", ondelete="CASCADE"), nullable=False
    ),
    Column("set_revision", Integer, nullable=False),
    Column("understanding_revision", Integer, nullable=False),
    Column("input_revision", Integer, nullable=False),
    Column("context_revision", Integer, nullable=False),
    Column("selection_mode", String(32), nullable=False),
    Column("catalog_candidate_count", Integer, nullable=False),
    Column("activities_snapshot", JSONB, nullable=False),
    Column("activities_snapshot_sha256", String(64), nullable=False),
    Column("provider_call_id", String(128)),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    UniqueConstraint("run_id", "set_revision", name="uq_story_parent_activity_set_revision"),
    UniqueConstraint("run_id", "suggestion_set_id", name="uq_story_parent_activity_set_owner"),
    CheckConstraint(
        "set_revision > 0 AND understanding_revision > 0",
        name="ck_story_parent_activity_set_revisions",
    ),
    CheckConstraint(
        "input_revision > 0 AND context_revision > 0",
        name="ck_story_parent_activity_set_inputs",
    ),
    CheckConstraint(
        "selection_mode IN ('CATALOG_SELECTION','AI_GENERATED_FALLBACK')",
        name="ck_story_parent_activity_set_mode",
    ),
    CheckConstraint(
        "catalog_candidate_count BETWEEN 0 AND 500",
        name="ck_story_parent_activity_set_candidate_count",
    ),
    CheckConstraint(
        "length(activities_snapshot_sha256) = 64",
        name="ck_story_parent_activity_set_hash",
    ),
    CheckConstraint(
        "jsonb_typeof(activities_snapshot) = 'array' "
        "AND octet_length(activities_snapshot::text) <= 262144",
        name="ck_story_parent_activity_set_snapshot",
    ),
)
Index(
    "ix_story_parent_activity_set_current",
    parent_activity_suggestion_sets.c.run_id,
    parent_activity_suggestion_sets.c.understanding_revision,
    parent_activity_suggestion_sets.c.set_revision,
)

parent_activity_selections = Table(
    "parent_activity_selections",
    STORY_METADATA,
    Column("activity_selection_id", String(36), primary_key=True),
    Column("run_id", String(36), nullable=False),
    Column("selection_revision", Integer, nullable=False),
    Column("suggestion_set_id", String(36), nullable=False),
    Column("understanding_revision", Integer, nullable=False),
    Column("activity_index", Integer, nullable=False),
    Column("activity_snapshot", JSONB, nullable=False),
    Column("activity_snapshot_sha256", String(64), nullable=False),
    Column("actor_scope_ref", String(128), nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    ForeignKeyConstraint(
        ["run_id", "suggestion_set_id"],
        [
            "story.parent_activity_suggestion_sets.run_id",
            "story.parent_activity_suggestion_sets.suggestion_set_id",
        ],
        ondelete="CASCADE",
        name="fk_story_parent_activity_selection_set_owner",
    ),
    UniqueConstraint(
        "run_id", "selection_revision", name="uq_story_parent_activity_selection_revision"
    ),
    CheckConstraint(
        "selection_revision > 0 AND understanding_revision > 0",
        name="ck_story_parent_activity_selection_revisions",
    ),
    CheckConstraint(
        "activity_index BETWEEN 0 AND 23", name="ck_story_parent_activity_selection_index"
    ),
    CheckConstraint(
        "length(activity_snapshot_sha256) = 64",
        name="ck_story_parent_activity_selection_hash",
    ),
    CheckConstraint(
        "jsonb_typeof(activity_snapshot) = 'object' "
        "AND octet_length(activity_snapshot::text) <= 32768",
        name="ck_story_parent_activity_selection_snapshot",
    ),
)
Index(
    "ix_story_parent_activity_selection_current",
    parent_activity_selections.c.run_id,
    parent_activity_selections.c.understanding_revision,
    parent_activity_selections.c.selection_revision,
)


video_generation_progress = Table(
    "video_generation_progress",
    STORY_METADATA,
    Column(
        "video_generation_id",
        String(36),
        ForeignKey("story.video_generations.video_generation_id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column("stage", String(24), nullable=False),
    Column("scene_index", SmallInteger),
    Column("scene_count", SmallInteger, nullable=False),
    Column("started_at", DateTime(timezone=True), nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False),
    Column("captions_vtt", Text),
    Column("cues", JSONB),
    CheckConstraint(
        "stage IN ('PLANNING','PREPARING_SCENES','RENDERING','NARRATING','ASSEMBLING','CHECKING')",
        name="ck_vgp_stage",
    ),
)


__all__ = [
    "CORE_METADATA",
    "STORY_METADATA",
    "STORY_SCHEMA",
    "activity_suggestion_sets",
    "activity_selections",
    "legacy_parent_activity_selections",
    "legacy_parent_activity_suggestion_sets",
    "parent_activity_selections",
    "parent_activity_suggestion_sets",
    "asset_lineage",
    "review_decisions",
    "run_inputs",
    "story_command_receipts",
    "story_revisions",
    "story_scenes",
    "story_revision_reviews",
    "story_runs",
    "transcript_revisions",
    "understanding_revisions",
    "upload_command_receipts",
    "upload_parts",
    "upload_sessions",
    "video_generation_scenes",
    "video_generation_progress",
    "video_generations",
]
