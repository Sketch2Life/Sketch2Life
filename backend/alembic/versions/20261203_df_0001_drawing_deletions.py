"""Durable queue of refused-drawing objects to delete (F8): opaque keys only, gone with the run."""

from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision = "20261203_df_0001"
down_revision = "20261203_sr_0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "drawing_deletions",
        sa.Column("deletion_id", sa.String(36), primary_key=True),
        sa.Column("run_id", sa.String(36), nullable=False),
        sa.Column("asset_ref", sa.String(512), nullable=False),
        sa.Column("attempts", sa.Integer, nullable=False, server_default="0"),
        sa.Column("next_attempt_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["run_id"], ["story.runs.run_id"], ondelete="CASCADE",
                                name="fk_drawing_deletion_run"),
        sa.CheckConstraint("attempts >= 0", name="ck_drawing_deletion_attempts"),
        schema="story",
    )
    op.create_index("ix_drawing_deletion_due", "drawing_deletions", ["next_attempt_at"],
                    schema="story")


def downgrade() -> None:
    op.drop_table("drawing_deletions", schema="story")
