"""Teacher submissions of organization SVG drawings for content-admin review."""

from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision = "20261204_sv_0001"
down_revision = "20261203_sr_0001"
branch_labels = None
depends_on = "20261113_svg_catalog_review"

TABLE = "core_svg_catalog_submissions"


def upgrade() -> None:
    op.create_table(
        TABLE,
        sa.Column("submission_id", sa.String(36), primary_key=True),
        sa.Column("asset_ref", sa.String(256), nullable=False),
        sa.Column("asset_version", sa.Integer(), nullable=False),
        sa.Column("organization_id", sa.String(128), nullable=False),
        sa.Column("source_sha256", sa.String(64), nullable=False),
        sa.Column("guide_revision_id", sa.String(36)),
        sa.Column("guide_sha256", sa.String(64)),
        sa.Column("submitted_by", sa.String(256), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.CheckConstraint("length(source_sha256) = 64", name="ck_svg_submission_source_hash"),
        sa.CheckConstraint(
            "(guide_revision_id IS NULL AND guide_sha256 IS NULL) OR "
            "(guide_revision_id IS NOT NULL AND guide_sha256 IS NOT NULL "
            "AND length(guide_sha256) = 64)",
            name="ck_svg_submission_guide_fields",
        ),
        sa.ForeignKeyConstraint(
            ["asset_ref", "asset_version"],
            ["core_svg_catalog_assets.asset_ref", "core_svg_catalog_assets.asset_version"],
            ondelete="RESTRICT",
            name="fk_svg_submission_catalog_asset",
        ),
        sa.ForeignKeyConstraint(
            ["guide_revision_id"],
            ["core_svg_catalog_guide_revisions.guide_revision_id"],
            ondelete="RESTRICT",
            name="fk_svg_submission_guide_revision",
        ),
    )
    op.create_index("ix_svg_submission_asset", TABLE, ["asset_ref", "asset_version", "created_at"])
    op.execute(
        sa.text(
            f"CREATE TRIGGER trg_{TABLE}_immutable BEFORE UPDATE OR DELETE ON {TABLE} "
            "FOR EACH ROW EXECUTE FUNCTION core_svg_catalog_immutable_row_guard()"
        )
    )


def downgrade() -> None:
    if op.get_bind().execute(sa.text(f"SELECT EXISTS (SELECT 1 FROM {TABLE})")).scalar_one():
        raise RuntimeError("Cannot downgrade while SVG review submissions exist.")
    op.execute(sa.text(f"DROP TRIGGER trg_{TABLE}_immutable ON {TABLE}"))
    op.drop_index("ix_svg_submission_asset", table_name=TABLE)
    op.drop_table(TABLE)
