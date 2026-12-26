"""Local UTC cost ledger. Reserve before sending, including across worker processes."""

from __future__ import annotations

import json
import logging
import os
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from tempfile import gettempdir
from typing import Any
from uuid import uuid4

_LOG = logging.getLogger(__name__)


class CostCap(RuntimeError):
    pass


class Ledger:
    def __init__(
        self,
        path: Path | None = None,
        price: Decimal = Decimal("0.034"),
        run_cap: Decimal | None = None,
        day_cap: Decimal | None = None,
    ) -> None:
        # None = no cap (the product). A cap is a testing budget the tester sets on purpose.
        self.path = path or Path(gettempdir()) / "sketch2life/gemini-cost.json"
        self._default_path = path is None
        self.price, self.run_cap, self.day_cap = price, run_cap, day_cap

    @contextmanager
    def _locked(self) -> Iterator[dict[str, Any]]:
        if self._default_path and self.path.resolve().is_relative_to(
            Path(__file__).resolve().parents[5]
        ):
            raise ValueError("Gemini ledger must be outside the repository")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.with_name(self.path.name + ".lock").open("a+b") as lock:
            if sys.platform == "win32":
                import msvcrt

                lock.seek(0)
                msvcrt.locking(lock.fileno(), msvcrt.LK_LOCK, 1)
            else:
                import fcntl

                fcntl.flock(lock, fcntl.LOCK_EX)
            records = json.loads(self.path.read_bytes()) if self.path.exists() else {}
            yield records
            temp = self.path.with_name(self.path.name + ".new")
            with temp.open("w", encoding="utf-8") as out:
                json.dump(records, out, allow_nan=False)
                out.flush()
                os.fsync(out.fileno())
            temp.replace(self.path)

    def reserve(self, run: str) -> str:
        try:
            with self._locked() as records:
                day = datetime.now(UTC).date().isoformat()
                daily = per_run = Decimal(0)
                for entry in records.values():
                    amount = Decimal(entry["price_usd"]) * entry["count"]
                    if entry["day"] == day:
                        daily += amount
                    if entry["run"] == run:
                        per_run += amount
                if (self.day_cap is not None and daily + self.price > self.day_cap) or (
                    self.run_cap is not None and per_run + self.price > self.run_cap
                ):
                    raise CostCap("GEMINI_COST_CAP")
                ticket = uuid4().hex
                records[ticket] = dict(
                    day=day,
                    run=run,
                    count=1,
                    price_usd=str(self.price),
                    pending=True,
                    usageMetadata=None,
                )
                return ticket
        except Exception:
            _LOG.warning("GEMINI_COST_CAP")
            raise CostCap("GEMINI_COST_CAP") from None

    def finish(self, ticket: str, paid: bool, usage: object = None) -> None:
        try:
            with self._locked() as records:
                if not paid:
                    del records[ticket]
                    return
                records[ticket].update(pending=False, usageMetadata=usage)
        except Exception:
            # The reservation remains charged if the final write fails.
            _LOG.warning("GEMINI_COST_CAP")
            raise CostCap("GEMINI_COST_CAP") from None
        _LOG.info("gemini_paint count=1 price_usd=%s usageMetadata=%s", self.price, usage)
