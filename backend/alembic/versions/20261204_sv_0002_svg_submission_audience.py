"""Record the requested audience on immutable SVG submissions."""

from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision = "20261204_sv_0002"
down_revision = "20261204_sv_0001"
branch_labels = None
depends_on = None

TABLE = "core_svg_catalog_submissions"


def upgrade() -> None:
    op.add_column(
        TABLE, sa.Column("audience", sa.String(16), nullable=False, server_default="ORGANIZATION")
    )
    op.create_check_constraint(
        "ck_svg_submission_audience", TABLE, "audience IN ('ORGANIZATION','PUBLIC')"
    )


def downgrade() -> None:
    op.drop_constraint("ck_svg_submission_audience", TABLE, type_="check")
    op.drop_column(TABLE, "audience")
