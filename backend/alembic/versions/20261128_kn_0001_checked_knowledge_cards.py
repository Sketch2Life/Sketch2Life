"""FEAT-100: checked knowledge cards, an independent branch with no child data."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "20261128_kn_0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE SCHEMA knowledge")
    op.create_table(
        "checked_card",
        sa.Column("subject_key", sa.String(length=120), nullable=False),
        sa.Column("rules_version", sa.String(length=40), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("card", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.PrimaryKeyConstraint("subject_key", "rules_version", name="pk_knowledge_checked_card"),
        sa.CheckConstraint(
            "status IN ('AI_VERIFIED', 'APPROVED', 'WITHDRAWN')",
            name="ck_knowledge_checked_card_status",
        ),
        schema="knowledge",
    )


def downgrade() -> None:
    raise RuntimeError(
        "No automatic downgrade: withdrawn cards must stay withdrawn. Review/export them before "
        "a separately approved forward repair."
    )
