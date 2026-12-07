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


def reconcile_expired_once(
    session_factory: Callable[[], Session], settings: Any, now: datetime | None = None
) -> None:
    """At most one provider call per pass; shared DB lock prevents replica overlap."""
    now = now or datetime.now(UTC)
    with session_factory() as db:
        # Keep the worker lease on a separate transaction: settlement commits its own.
        if not db.scalar(
            text("SELECT pg_try_advisory_xact_lock(hashtextextended('billing-expiry-worker', 0))")
        ):
            return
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
                return
            attempt_id, invoice_id = attempt.attempt_id, attempt.invoice_id
            try:
                QuotaCommerceService(
                    work, "billing-expiry-worker", settings, clock=lambda: now
                ).cancel_expired_vnpay_invoice(invoice_id)
            except AdminError as error:
                work.rollback()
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
        while not stop.is_set():
            try:
                await asyncio.to_thread(
                    reconcile_expired_once, runtime.session_factory, runtime.settings
                )
            except Exception as error:
                # Exception messages can contain SQL parameters or connection credentials.
                _LOG.warning("payment_expiry_worker_failed type=%s", type(error).__name__)
            with suppress(TimeoutError):
                await asyncio.wait_for(stop.wait(), timeout=30)

    task = asyncio.create_task(run(), name="payment-expiry-reconciliation")
    try:
        yield
    finally:
        stop.set()
        await task
