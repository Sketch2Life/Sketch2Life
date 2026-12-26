"""Permit the occurrence-scoped presentation video upload purpose."""
from alembic import op

revision = "20261226_pv_0001"
down_revision = "20261208_sh_0002"
branch_labels = None
depends_on = None


def _set_purposes(extra: str) -> None:
    op.drop_constraint("ck_core_upload_purpose", "core_upload_sessions", schema="public", type_="check")
    op.create_check_constraint(
        "ck_core_upload_purpose", "core_upload_sessions",
        "purpose IN ('PROFILE_IMAGE', 'RUN_ARTWORK', 'RUN_AUDIO', 'LESSON_SOURCE', "
        "'OCCURRENCE_DOCUMENT', 'PRESENTATION_IMAGE'" + extra + ")",
        schema="public",
    )


def upgrade() -> None:
    _set_purposes(", 'PRESENTATION_VIDEO'")


def downgrade() -> None:
    # The database refuses the downgrade if existing uploaded videos would violate the old constraint.
    _set_purposes("")
