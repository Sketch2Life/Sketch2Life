"""Durable queue of refused-drawing objects waiting to be deleted (G1, F8).

A refused picture is deleted at once; when the storage call fails the object must not survive
silently. The refusal writes one row per object in its own transaction, and a periodic pass deletes
the objects and drops the rows. A row holds an opaque object key and a retry clock, never any
drawing content, and it goes away with its run.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol


@dataclass(frozen=True, slots=True)
class PendingDeletion:
    deletion_id: str
    run_id: str
    asset_ref: str
    attempts: int


class DrawingDeletionQueue(Protocol):
    def enqueue(self, *, run_id: str, asset_refs: tuple[str, ...], now: datetime) -> None:
        """Idempotent per (run, object); part of the caller's transaction."""
        ...

    def claim_due(self, *, now: datetime, limit: int) -> tuple[PendingDeletion, ...]: ...

    def complete(self, deletion_id: str) -> None:
        """The object is gone: drop the row."""
        ...

    def reschedule(self, deletion_id: str, *, attempts: int, next_attempt_at: datetime) -> None:
        """The delete failed: keep the row, count the attempt, try again later."""
        ...


__all__ = ["DrawingDeletionQueue", "PendingDeletion"]
