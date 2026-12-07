"""Real SQL expiry guards and late settlement, without network or real identities."""

import asyncio
import threading
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import create_engine, event, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from sketch2life.domain.platform_admin import AdminError
from sketch2life.infrastructure.billing import quota_commerce, reconciliation_worker
from sketch2life.infrastructure.billing.quota_commerce import QuotaCommerceService
from sketch2life.infrastructure.persistence.billing_models import (
    BillingBase,
    BillingInvoiceModel,
    BillingPaymentAttemptModel,
    BillingPaymentEventModel,
    VideoQuotaGrantModel,
)

NOW = datetime(2026, 12, 5, tzinfo=UTC)
SETTINGS = SimpleNamespace(billing_real_payments_enabled=True, vnpay_payment_configured=True)


def test_user_cancel_closes_expired_order_without_gateway_and_accepts_late_payment(
    sessions, monkeypatch
):
    def must_not_query(*args, **kwargs):
        raise AssertionError("User cancellation must not depend on gateway availability")

    monkeypatch.setattr(quota_commerce, "query_vnpay_transaction", must_not_query)
    with sessions() as db:
        service = QuotaCommerceService(db, "test-manager", SETTINGS, lambda: NOW)
        result = checkout(service, product(service), "cancel-test")
        invoice_id = result["invoice_id"]
        with pytest.raises(AdminError) as error:
            service.cancel_expired_vnpay_invoice(invoice_id, user_requested=True)
        assert error.value.code == "PAYMENT_CHECKOUT_STILL_ACTIVE"
        service.clock = lambda: NOW + timedelta(minutes=16)
        canceled = service.cancel_expired_vnpay_invoice(invoice_id, user_requested=True)
        assert canceled["state"] == "CANCELED" and not canceled["reconciled"]
        assert service.cancel_expired_vnpay_invoice(invoice_id, user_requested=True)["canceled"]
        assert len(list(db.scalars(select(BillingPaymentEventModel)))) == 1
        assert not list(db.scalars(select(VideoQuotaGrantModel)))
        attempt = db.scalar(select(BillingPaymentAttemptModel))
        payment = dict(
            provider="VNPAY",
            order_ref=attempt.provider_order_ref,
            transaction_ref="late-paid",
            amount_vnd=100000,
            paid=True,
            payload_digest="verified",
        )
        assert service.settle_verified(**payment)["state"] == "PAID"
        assert service.settle_verified(**payment)["duplicate"]
        assert len(list(db.scalars(select(VideoQuotaGrantModel)))) == 1


@pytest.fixture
def sessions():
    engine = create_engine("sqlite://", poolclass=StaticPool)

    @event.listens_for(engine, "connect")
    def setup(connection, _record):
        connection.execute("ATTACH DATABASE ':memory:' AS billing")
        connection.create_function("hashtextextended", 2, lambda *_: 1)
        connection.create_function("pg_advisory_xact_lock", 1, lambda *_: 1)
        connection.create_function("pg_try_advisory_xact_lock", 1, lambda *_: 1)

    BillingBase.metadata.create_all(engine)
    yield sessionmaker(engine, expire_on_commit=False)
    engine.dispose()


def product(service):
    return service.save_product(
        {
            "owner_kind": "ORGANIZATION",
            "display_name": "Test quota",
            "offer_kind": "TOP_UP",
            "units": 100,
            "amount_vnd": 100000,
        },
        "product",
    )["product_id"]


def checkout(service, product_id, key):
    return service.checkout(product_id, "ORGANIZATION", "test-school", "VNPAY", "MANUAL", key)


@pytest.fixture(autouse=True)
def gateway(monkeypatch):
    monkeypatch.setattr(
        quota_commerce,
        "create_vnpay_checkout",
        lambda *_, **kw: {
            "checkout_url": "https://sandbox.vnpayment.vn/test",
            "expires_at": datetime.strptime(kw["transaction_date"], "%Y%m%d%H%M%S")
            .replace(tzinfo=ZoneInfo("Asia/Ho_Chi_Minh"))
            .astimezone(UTC)
            + timedelta(minutes=15),
        },
    )


def test_expiry_releases_checkout_but_keeps_unresolved_invoice_and_late_payment(sessions):
    with sessions() as db:
        service = QuotaCommerceService(db, "test-manager", SETTINGS, lambda: NOW)
        product_id = product(service)
        first = checkout(service, product_id, "first")
        with pytest.raises(AdminError) as error:
            checkout(service, product_id, "blocked")
        assert error.value.code == "PAYMENT_ATTEMPT_ALREADY_OPEN"
        service.clock = lambda: NOW + timedelta(minutes=15)
        second = checkout(service, product_id, "second")
        assert second["invoice_id"] != first["invoice_id"]
        old = db.get(BillingInvoiceModel, first["invoice_id"])
        assert old.state == "PENDING"
        assert service.invoice_view(old)["attempts"][0]["checkout_url"] is None
        assert not list(db.scalars(select(VideoQuotaGrantModel)))
        with pytest.raises(AdminError) as error:
            checkout(service, product_id, "third")
        assert error.value.code == "PAYMENT_ATTEMPT_ALREADY_OPEN"
        attempts = list(db.scalars(select(BillingPaymentAttemptModel)))
        for attempt in attempts:
            result = service.settle_verified(
                provider="VNPAY",
                order_ref=attempt.provider_order_ref,
                transaction_ref=attempt.attempt_id,
                amount_vnd=100000,
                paid=True,
                payload_digest="test",
            )
            assert result["state"] == "PAID"
            assert service.settle_verified(
                provider="VNPAY",
                order_ref=attempt.provider_order_ref,
                transaction_ref=attempt.attempt_id,
                amount_vnd=100000,
                paid=True,
                payload_digest="test",
            )["duplicate"]
        assert len(list(db.scalars(select(VideoQuotaGrantModel)))) == 2


def test_failed_auto_reconciliation_is_throttled_and_does_not_cancel(sessions, monkeypatch):
    with sessions() as db:
        service = QuotaCommerceService(db, "test-manager", SETTINGS, lambda: NOW)
        result = checkout(service, product(service), "first")
        attempt = db.scalar(select(BillingPaymentAttemptModel))
        attempt.updated_at = NOW
        db.commit()
    calls = []

    def unavailable(self, invoice_id):
        calls.append(invoice_id)
        raise AdminError("PAYMENT_PROVIDER_UNAVAILABLE", 503)

    monkeypatch.setattr(QuotaCommerceService, "cancel_expired_vnpay_invoice", unavailable)
    later = NOW + timedelta(minutes=16)
    reconciliation_worker.reconcile_expired_once(sessions, SETTINGS, later)
    reconciliation_worker.reconcile_expired_once(sessions, SETTINGS, later + timedelta(minutes=1))
    assert calls == [result["invoice_id"]]
    with sessions() as db:
        assert db.get(BillingInvoiceModel, result["invoice_id"]).state == "PENDING"
        assert not list(db.scalars(select(VideoQuotaGrantModel)))
    reconciliation_worker.reconcile_expired_once(sessions, SETTINGS, later + timedelta(minutes=5))
    assert len(calls) == 2


@pytest.mark.parametrize("absent, expected", [(True, "CANCELED"), (False, "PENDING")])
def test_auto_cancel_requires_verified_absence(sessions, monkeypatch, absent, expected):
    with sessions() as db:
        service = QuotaCommerceService(db, "test-manager", SETTINGS, lambda: NOW)
        result = checkout(service, product(service), "first")
        attempt = db.scalar(select(BillingPaymentAttemptModel))
        attempt.updated_at = NOW
        db.commit()
    monkeypatch.setattr(
        quota_commerce,
        "query_vnpay_transaction",
        lambda *_, **kw: {
            "state": "PENDING",
            "no_transaction": absent,
        },
    )
    reconciliation_worker.reconcile_expired_once(sessions, SETTINGS, NOW + timedelta(minutes=16))
    with sessions() as db:
        assert db.get(BillingInvoiceModel, result["invoice_id"]).state == expected
        assert not list(db.scalars(select(VideoQuotaGrantModel)))


def test_worker_starts_and_stops_with_api_lifespan(monkeypatch):
    called = threading.Event()
    monkeypatch.setattr(reconciliation_worker, "reconcile_expired_once", lambda *_: called.set())
    runtime = SimpleNamespace(session_factory=object(), settings=SETTINGS)

    async def check():
        async with reconciliation_worker.reconciliation_lifespan(runtime):
            assert await asyncio.wait_for(asyncio.to_thread(called.wait, 1), timeout=2)
        assert not any(
            task.get_name() == "payment-expiry-reconciliation" for task in asyncio.all_tasks()
        )

    asyncio.run(check())
