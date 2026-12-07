"""Backend-owned safety decisions, removed with their Story run."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "20261203_sr_0001"
down_revision = "20261127_mg_0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "safety_receipts",
        sa.Column("receipt_id", sa.String(36), primary_key=True),
        sa.Column("run_id", sa.String(36), nullable=False),
        sa.Column("decision_id", sa.String(36), nullable=False, unique=True),
        sa.Column("gate", sa.String(2), nullable=False),
        sa.Column("subject_kind", sa.String(64), nullable=False),
        sa.Column("subject_sha256", sa.String(64), nullable=False),
        sa.Column("hash_format", sa.String(128), nullable=False),
        sa.Column("checker_version", sa.String(128), nullable=False),
        sa.Column("rule_id", sa.String(128), nullable=False),
        sa.Column("rule_version", sa.String(128), nullable=False),
        sa.Column("verdict", sa.String(7), nullable=False),
        sa.Column("reason_code", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["run_id"], ["story.runs.run_id"], ondelete="CASCADE",
                                name="fk_safety_receipt_run"),
        sa.CheckConstraint("gate IN ('G0', 'G1', 'G2', 'G3')", name="ck_safety_receipt_gate"),
        sa.CheckConstraint("verdict IN ('PASS', 'UNSAFE', 'UNKNOWN')",
                           name="ck_safety_receipt_verdict"),
        sa.CheckConstraint("subject_sha256 ~ '^[0-9a-f]{64}$'", name="ck_safety_receipt_hash"),
        sa.CheckConstraint("reason_code ~ '^[A-Z][A-Z0-9_]{0,63}$'",
                           name="ck_safety_receipt_reason"),
        sa.CheckConstraint("subject_kind ~ '^[A-Z][A-Z0-9_]{0,63}$'",
                           name="ck_safety_receipt_kind"),
        schema="story",
    )
    op.create_index("ix_safety_receipt_run", "safety_receipts", ["run_id"], schema="story")
    op.create_index("ix_safety_receipt_subject", "safety_receipts",
                    ["run_id", "gate", "subject_kind", "subject_sha256"], schema="story")
    op.create_index("ix_safety_receipt_hash", "safety_receipts", ["subject_sha256"], schema="story")


def downgrade() -> None:
    op.drop_table("safety_receipts", schema="story")
