"""Append-only safety receipt adapters; transaction boundaries belong to the caller."""

from __future__ import annotations

from dataclasses import asdict

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from sketch2life.domain.safety_receipt import SafetyReceipt

_table = sa.Table(
    "safety_receipts", sa.MetaData(),
    sa.Column("receipt_id", sa.String(36), primary_key=True),
    sa.Column("run_id", sa.String(36), nullable=False),
    sa.Column("decision_id", sa.String(36), nullable=False),
    sa.Column("gate", sa.String(2), nullable=False),
    sa.Column("subject_kind", sa.String(64), nullable=False),
    sa.Column("subject_sha256", sa.String(64), nullable=False),
    sa.Column("hash_format", sa.String(128), nullable=False),
    sa.Column("checker_version", sa.String(128), nullable=False),
    sa.Column("rule_id", sa.String(128), nullable=False),
    sa.Column("rule_version", sa.String(128), nullable=False),
    sa.Column("verdict", sa.String(7), nullable=False),
    sa.Column("reason_code", sa.String(64), nullable=False),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    schema="story",
)


class InMemorySafetyReceiptRepository:
    def __init__(self) -> None:
        self._receipts: dict[str, SafetyReceipt] = {}

    def append_once(self, receipt: SafetyReceipt) -> None:
        existing = self._receipts.get(receipt.decision_id)
        if existing is not None and existing != receipt:
            raise ValueError("decision id already belongs to a different receipt")
        if existing is None and any(
            r.receipt_id == receipt.receipt_id for r in self._receipts.values()
        ):
            raise ValueError("receipt id already exists")
        self._receipts[receipt.decision_id] = receipt

    def find_by_subject(
        self, *, run_id: str, subject_kind: str, subject_sha256: str
    ) -> tuple[SafetyReceipt, ...]:
        return tuple(sorted(
            (r for r in self._receipts.values() if r.run_id == run_id
             and r.subject_kind == subject_kind and r.subject_sha256 == subject_sha256),
            key=lambda r: (r.created_at, r.decision_id),
        ))

    def purge_run(self, *, run_id: str) -> None:
        self._receipts = {k: v for k, v in self._receipts.items() if v.run_id != run_id}


class SqlSafetyReceiptRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def append_once(self, receipt: SafetyReceipt) -> None:
        stmt = insert(_table).values(**asdict(receipt)).on_conflict_do_nothing(
            index_elements=[_table.c.decision_id]
        ).returning(_table.c.decision_id)
        if self._session.execute(stmt).scalar_one_or_none() is None:
            row = self._session.execute(
                sa.select(_table).where(_table.c.decision_id == receipt.decision_id)
            ).mappings().one()
            if SafetyReceipt(**dict(row)) != receipt:
                raise ValueError("decision id already belongs to a different receipt")

    def find_by_subject(
        self, *, run_id: str, subject_kind: str, subject_sha256: str
    ) -> tuple[SafetyReceipt, ...]:
        rows = self._session.execute(sa.select(_table).where(
            _table.c.run_id == run_id, _table.c.subject_kind == subject_kind,
            _table.c.subject_sha256 == subject_sha256,
        ).order_by(_table.c.created_at, _table.c.decision_id)).mappings()
        return tuple(SafetyReceipt(**dict(row)) for row in rows)

    def purge_run(self, *, run_id: str) -> None:
        self._session.execute(sa.delete(_table).where(_table.c.run_id == run_id))
