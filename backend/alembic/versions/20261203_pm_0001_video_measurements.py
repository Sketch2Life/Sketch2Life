"""Store the pacing measurements of a video generation."""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision = "20261203_pm_0001"
down_revision = "20261203_g4_0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "video_generations",
        sa.Column("technical_validation_measurements", JSONB(none_as_null=True), nullable=True),
        schema="story",
    )
    op.create_check_constraint(
        "ck_video_technical_measurements_object", "video_generations",
        "technical_validation_measurements IS NULL OR "
        "jsonb_typeof(technical_validation_measurements) = 'object'", schema="story",
    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_video_technical_measurements_object", "video_generations",
        schema="story", type_="check",
    )
    op.drop_column("video_generations", "technical_validation_measurements", schema="story")
