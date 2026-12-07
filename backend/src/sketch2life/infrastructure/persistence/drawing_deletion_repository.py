"""Adapters of the refused-drawing deletion queue; transactions belong to the caller."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import NAMESPACE_URL, uuid5

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from sketch2life.application.ports.drawing_deletion import PendingDeletion

_table = sa.Table(
    "drawing_deletions", sa.MetaData(),
    sa.Column("deletion_id", sa.String(36), primary_key=True),
    sa.Column("run_id", sa.String(36), nullable=False),
    sa.Column("asset_ref", sa.String(512), nullable=False),
    sa.Column("attempts", sa.Integer, nullable=False),
    sa.Column("next_attempt_at", sa.DateTime(timezone=True), nullable=False),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    schema="story",
)


def deletion_id_for(run_id: str, asset_ref: str) -> str:
    return str(uuid5(NAMESPACE_URL, f"s2l:drawing-deletion:{run_id}:{asset_ref}"))


class InMemoryDrawingDeletionQueue:
    def __init__(self) -> None:
        self.rows: dict[str, dict[str, Any]] = {}

    def enqueue(self, *, run_id: str, asset_refs: tuple[str, ...], now: datetime) -> None:
        for ref in asset_refs:
            self.rows.setdefault(deletion_id_for(run_id, ref), {
                "run_id": run_id, "asset_ref": ref, "attempts": 0, "next_attempt_at": now,
            })

    def claim_due(self, *, now: datetime, limit: int) -> tuple[PendingDeletion, ...]:
        due = sorted(
            (key for key, row in self.rows.items() if row["next_attempt_at"] <= now),
            key=lambda key: (self.rows[key]["next_attempt_at"], key),
        )
        return tuple(
            PendingDeletion(
                key, self.rows[key]["run_id"], self.rows[key]["asset_ref"],
                int(self.rows[key]["attempts"]),
            )
            for key in due[:limit]
        )

    def complete(self, deletion_id: str) -> None:
        self.rows.pop(deletion_id, None)

    def reschedule(self, deletion_id: str, *, attempts: int, next_attempt_at: datetime) -> None:
        if deletion_id in self.rows:
            self.rows[deletion_id].update(attempts=attempts, next_attempt_at=next_attempt_at)


class SqlDrawingDeletionQueue:
    def __init__(self, session: Session) -> None:
        self._session = session

    def enqueue(self, *, run_id: str, asset_refs: tuple[str, ...], now: datetime) -> None:
        for ref in asset_refs:
            self._session.execute(
                insert(_table).values(
                    deletion_id=deletion_id_for(run_id, ref), run_id=run_id, asset_ref=ref,
                    attempts=0, next_attempt_at=now, created_at=now,
                ).on_conflict_do_nothing(index_elements=[_table.c.deletion_id])
            )

    def claim_due(self, *, now: datetime, limit: int) -> tuple[PendingDeletion, ...]:
        rows = self._session.execute(
            sa.select(_table)
            .where(_table.c.next_attempt_at <= now)
            .order_by(_table.c.next_attempt_at, _table.c.deletion_id)
            .limit(limit)
            .with_for_update(skip_locked=True)
        ).mappings()
        return tuple(
            PendingDeletion(r["deletion_id"], r["run_id"], r["asset_ref"], int(r["attempts"]))
            for r in rows
        )

    def complete(self, deletion_id: str) -> None:
        self._session.execute(sa.delete(_table).where(_table.c.deletion_id == deletion_id))
        self._session.commit()

    def reschedule(self, deletion_id: str, *, attempts: int, next_attempt_at: datetime) -> None:
        self._session.execute(
            sa.update(_table).where(_table.c.deletion_id == deletion_id)
            .values(attempts=attempts, next_attempt_at=next_attempt_at)
        )
        self._session.commit()
