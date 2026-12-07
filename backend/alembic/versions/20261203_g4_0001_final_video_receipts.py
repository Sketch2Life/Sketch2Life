"""Safety receipts of the final-video gate (G4)."""

from __future__ import annotations

from alembic import op

revision = "20261203_g4_0001"
down_revision = "20261203_df_0001"
branch_labels = None
depends_on = None

_NAME = "ck_safety_receipt_gate"


def upgrade() -> None:
    _replace("gate IN ('G0', 'G1', 'G2', 'G3', 'G4')")


def downgrade() -> None:
    op.execute("DELETE FROM story.safety_receipts WHERE gate = 'G4'")
    _replace("gate IN ('G0', 'G1', 'G2', 'G3')")


def _replace(condition: str) -> None:
    op.drop_constraint(_NAME, "safety_receipts", schema="story", type_="check")
    op.create_check_constraint(_NAME, "safety_receipts", condition, schema="story")
