"""The checked knowledge cards (FEAT-100): subject names and public sentences, no child data."""

from sqlalchemy import JSON, CheckConstraint, Column, DateTime, MetaData, String, Table, func
from sqlalchemy.dialects.postgresql import JSONB

SCHEMA = "knowledge"
METADATA = MetaData(schema=SCHEMA)

CHECKED_CARD = Table(
    "checked_card",
    METADATA,
    Column("subject_key", String(120), primary_key=True),
    Column("rules_version", String(40), primary_key=True),
    Column("status", String(16), nullable=False),
    Column("card", JSON().with_variant(JSONB(), "postgresql"), nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
    CheckConstraint(
        "status IN ('AI_VERIFIED', 'APPROVED', 'WITHDRAWN')", name="ck_knowledge_checked_card_status"
    ),
)
