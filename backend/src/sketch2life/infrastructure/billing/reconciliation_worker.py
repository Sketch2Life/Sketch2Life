"""Bounded expiry reconciliation; unknown payment outcomes are never force-canceled."""

import asyncio
import logging
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager, suppress
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select, text, update
from sqlalchemy.orm import Session

from sketch2life.domain.platform_admin import AdminError
from sketch2life.infrastructure.billing.quota_commerce import QuotaCommerceService
from sketch2life.infrastructure.persistence.billing_models import (
    BillingInvoiceModel,
    BillingPaymentAttemptModel,
)

_LOG = logging.getLogger(__name__)
_POLL_SECONDS = 30
_INITIAL_BACKOFF = 5 * 60
_MAX_BACKOFF = 60 * 60


def reconcile_expired_once(
    session_factory: Callable[[], Session], settings: Any, now: datetime | None = None
) -> str | None:
    """Return a transient error code to slow the loop during a provider outage."""
    now = now or datetime.now(UTC)
    with session_factory() as db:
        # Keep the worker lease on a separate transaction: settlement commits its own.
        if not db.scalar(
            text("SELECT pg_try_advisory_xact_lock(hashtextextended('billing-expiry-worker', 0))")
        ):
            return None
        with session_factory() as work:
            attempt = work.scalar(
                select(BillingPaymentAttemptModel)
                .join(
                    BillingInvoiceModel,
                    BillingInvoiceModel.invoice_id == BillingPaymentAttemptModel.invoice_id,
                )
                .where(
                    BillingInvoiceModel.state == "PENDING",
                    BillingPaymentAttemptModel.provider == "VNPAY",
                    BillingPaymentAttemptModel.state.in_(("REQUESTING", "OPEN", "UNKNOWN")),
                    BillingPaymentAttemptModel.expires_at <= now,
                    BillingPaymentAttemptModel.updated_at <= now - timedelta(minutes=5),
                )
                .order_by(
                    BillingPaymentAttemptModel.updated_at, BillingPaymentAttemptModel.attempt_id
                )
                .limit(1)
            )
            if attempt is None:
                return None
            deferred = None
            attempt_id, invoice_id = attempt.attempt_id, attempt.invoice_id
            try:
                QuotaCommerceService(
                    work, "billing-expiry-worker", settings, clock=lambda: now
                ).cancel_expired_vnpay_invoice(invoice_id)
            except AdminError as error:
                work.rollback()
                if error.status >= 500 or error.status in (408, 429):
                    deferred = error.code
                else:
                    # A problem specific to one invoice should not delay other invoices.
                    _LOG.warning("payment_expiry_reconciliation_deferred code=%s", error.code)
            # Preserve invoice state, signature checks and exactly-once settlement.
            # This timestamp also throttles failed/indeterminate queries for five minutes.
            work.execute(
                update(BillingPaymentAttemptModel)
                .where(
                    BillingPaymentAttemptModel.attempt_id == attempt_id,
                    BillingPaymentAttemptModel.state.in_(("REQUESTING", "OPEN", "UNKNOWN")),
                )
                .values(updated_at=now)
            )
            work.commit()
            return deferred


@asynccontextmanager
async def reconciliation_lifespan(runtime: Any) -> AsyncIterator[None]:
    enabled = (
        runtime.session_factory is not None
        and runtime.settings.billing_real_payments_enabled
        and runtime.settings.vnpay_payment_configured
    )
    if not enabled:
        yield
        return
    stop = asyncio.Event()

    async def run() -> None:
        backoff = 0
        while not stop.is_set():
            try:
                failure = await asyncio.to_thread(
                    reconcile_expired_once, runtime.session_factory, runtime.settings
                )
            except Exception as error:
                # Exception messages can contain SQL parameters or connection credentials.
                failure = type(error).__name__
            if failure:
                if not backoff:
                    _LOG.warning("payment_expiry_reconciliation_deferred code=%s", failure)
                backoff = min(_MAX_BACKOFF, backoff * 2 or _INITIAL_BACKOFF)
            else:
                backoff = 0
            with suppress(TimeoutError):
                await asyncio.wait_for(stop.wait(), timeout=backoff or _POLL_SECONDS)

    task = asyncio.create_task(run(), name="payment-expiry-reconciliation")
    try:
        yield
    finally:
        stop.set()
        await task
