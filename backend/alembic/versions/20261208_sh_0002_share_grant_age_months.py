"""Allow the opt-in AGE_MONTHS field on Parent profile-share grants (FEAT-116)."""

from __future__ import annotations

from alembic import op

revision = "20261208_sh_0002"
down_revision = "20261126_dc_0001"
branch_labels = None
depends_on = None

SCHEMA = "parent"
TABLE = "profile_share_grants"
CONSTRAINT = "ck_psg_fields"

_OLD = (
    "CASE WHEN jsonb_typeof(granted_fields) = 'array' THEN "
    "jsonb_array_length(granted_fields) BETWEEN 1 AND 3 AND granted_fields "
    "<@ '[\"DISPLAY_NAME\",\"AGE_BAND\",\"INTERESTS_SUMMARY\"]'::jsonb "
    "ELSE false END"
)
_NEW = (
    "CASE WHEN jsonb_typeof(granted_fields) = 'array' THEN "
    "jsonb_array_length(granted_fields) BETWEEN 1 AND 4 AND granted_fields "
    "<@ '[\"DISPLAY_NAME\",\"AGE_BAND\",\"INTERESTS_SUMMARY\",\"AGE_MONTHS\"]'::jsonb "
    "ELSE false END"
)


def upgrade() -> None:
    op.drop_constraint(CONSTRAINT, TABLE, schema=SCHEMA, type_="check")
    op.create_check_constraint(CONSTRAINT, TABLE, _NEW, schema=SCHEMA)


def downgrade() -> None:
    # Grants are immutable and cannot be deleted, so a grant that already carries AGE_MONTHS
    # cannot be narrowed: refuse rather than leave rows that break the restored constraint.
    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (
                SELECT 1 FROM parent.profile_share_grants
                WHERE granted_fields @> '["AGE_MONTHS"]'::jsonb
            ) THEN
                RAISE EXCEPTION 'FEAT-116 downgrade refused: AGE_MONTHS share grants exist';
            END IF;
        END;
        $$
        """
    )
    op.drop_constraint(CONSTRAINT, TABLE, schema=SCHEMA, type_="check")
    op.create_check_constraint(CONSTRAINT, TABLE, _OLD, schema=SCHEMA)
