"""Exercise the expiry scheduler without a database or payment provider."""

import asyncio
from collections.abc import Coroutine
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest

from sketch2life.infrastructure.billing import reconciliation_worker as worker


def test_outage_backoff_caps_resets_and_logs_once_per_outage(
    caplog: pytest.LogCaptureFixture,
) -> None:
    async def exercise() -> None:
        runtime = SimpleNamespace(
            session_factory=object(),
            settings=SimpleNamespace(
                billing_real_payments_enabled=True, vnpay_payment_configured=True
            ),
        )
        finished = asyncio.Event()
        delays: list[int] = []
        outcomes = ["UNAVAILABLE"] * 6 + [None, "UNAVAILABLE", None]

        async def wait(event: Coroutine[Any, Any, bool], timeout: int) -> None:
            delays.append(timeout)
            if len(delays) == len(outcomes):
                finished.set()
                await event
                return
            event.close()
            raise TimeoutError

        calls = AsyncMock(side_effect=outcomes)
        with (
            patch.object(asyncio, "to_thread", calls),
            patch.object(asyncio, "wait_for", wait),
        ):
            async with worker.reconciliation_lifespan(runtime):
                async with asyncio.timeout(2):
                    await finished.wait()
        assert delays == [300, 600, 1200, 2400, 3600, 3600, 30, 300, 30]

    asyncio.run(exercise())
    assert caplog.messages.count("payment_expiry_reconciliation_deferred code=UNAVAILABLE") == 2
