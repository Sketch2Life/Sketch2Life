"""One idempotent pass over the refused-drawing deletion queue (F8).

Object storage deletes are idempotent (a missing key is not an error), so a crash between the
delete and the row removal only repeats a harmless delete. A failed delete keeps its row and is
retried with a doubling delay; only the exception class name is logged, never a key or content.
"""

from __future__ import annotations

import logging
from collections.abc import Mapping
from datetime import datetime, timedelta

from sketch2life.application.ports.drawing_deletion import DrawingDeletionQueue
from sketch2life.application.ports.object_storage import ObjectStoragePort

_LOG = logging.getLogger(__name__)
BASE_DELAY = timedelta(minutes=1)
MAX_DELAY = timedelta(hours=6)


def retry_delay(attempts: int) -> timedelta:
    factor: int = 2 ** max(min(attempts, 20), 0)
    return min(BASE_DELAY * factor, MAX_DELAY)


def run_drawing_deletions(
    queue: DrawingDeletionQueue, storage: ObjectStoragePort, *, now: datetime, batch_size: int
) -> Mapping[str, int]:
    deleted = failed = 0
    for item in queue.claim_due(now=now, limit=batch_size):
        try:
            storage.delete_object(item.asset_ref)
        except Exception as exc:  # noqa: BLE001 - any storage fault is retried, never fatal
            failed += 1
            queue.reschedule(
                item.deletion_id,
                attempts=item.attempts + 1,
                next_attempt_at=now + retry_delay(item.attempts),
            )
            _LOG.warning("refused_drawing_delete_failed kind=%s", type(exc).__name__)
            continue
        queue.complete(item.deletion_id)
        deleted += 1
    return {"deleted": deleted, "failed": failed}


__all__ = ["BASE_DELAY", "MAX_DELAY", "retry_delay", "run_drawing_deletions"]
