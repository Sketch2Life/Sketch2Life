"""FEAT-117: link a parent-group membership to the Parent's own children.

A Parent with two children sees each group under the child it is for. Rows are owned by the Parent and are removed
with their membership.
"""

from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision = "20261208_pgc_0001"
down_revision = "20261204_sv_0002"
branch_labels = None
depends_on = None

TABLE = "be1_parent_group_member_children"


def upgrade() -> None:
    op.create_table(
        TABLE,
        sa.Column(
            "membership_id",
            sa.String(36),
            sa.ForeignKey("be1_parent_group_members.membership_id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("parent_profile_id", sa.String(36), primary_key=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )


def downgrade() -> None:
    op.drop_table(TABLE)
