from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest

from sketch2life.domain.platform_admin import AdminError
from sketch2life.infrastructure.billing import quota_commerce
from sketch2life.infrastructure.persistence.billing_models import (
    BillingInvoiceModel,
    BillingPaymentEventModel,
)


def test_legacy_momo_invoice_is_readable_without_a_live_checkout():
    invoice = BillingInvoiceModel(
        invoice_id="legacy", product_id="product", offer_id="offer", owner_kind="ORGANIZATION",
        owner_ref="school", units=2, amount_vnd=10_000, state="PENDING", provider="MOMO",
        payment_mode="MANUAL", revision=1,
    )
    attempt = SimpleNamespace(
        provider="MOMO", state="OPEN", checkout_url="https://example.test/legacy",
        expires_at=None,
    )

    class FakeSession:
        def get(self, model, key):
            assert model is BillingInvoiceModel and key == invoice.invoice_id
            return invoice

        def scalars(self, statement):
            return [attempt]

    service = quota_commerce.QuotaCommerceService(FakeSession(), "school-admin", SimpleNamespace())

    history = service.invoice_view(invoice)
    assert history["provider"] == "MOMO"
    assert history["state"] == "PENDING"
    assert history["attempts"] == [
        {"provider": "MOMO", "state": "OPEN", "checkout_url": None, "expires_at": None},
    ]
    assert attempt.checkout_url == "https://example.test/legacy"
    with pytest.raises(AdminError, match="PAYMENT_PROVIDER_NOT_SUPPORTED"):
        service.reconcile_invoice(invoice.invoice_id)


def test_expired_vnpay_invoice_canceled_after_signed_query_reports_no_transaction(monkeypatch):
    now = datetime(2026, 11, 23, 12, tzinfo=UTC)
    invoice = SimpleNamespace(
        invoice_id="invoice-expired-vnpay",
        state="PENDING",
        provider="VNPAY",
        amount_vnd=10_000,
        revision=1,
    )
    attempt = SimpleNamespace(
        state="OPEN",
        provider_order_ref="S2L-expired-order",
        provider_transaction_date="20261123190000",
        provider_order_info="Quota video S2Lexpiredorder",
        expires_at=now - timedelta(seconds=1),
        updated_at=None,
        revision=1,
    )

    class FakeSession:
        def __init__(self):
            self.rows = [invoice, attempt]
            self.added = []
            self.committed = False

        def execute(self, *_args, **_kwargs):
            return None

        def scalar(self, _statement):
            return self.rows.pop(0)

        def add(self, row):
            self.added.append(row)

        def commit(self):
            self.committed = True

    db = FakeSession()
    monkeypatch.setattr(
        quota_commerce,
        "query_vnpay_transaction",
        lambda *_args, **_kwargs: {"state": "PENDING", "provider": "VNPAY", "no_transaction": True},
    )
    service = quota_commerce.QuotaCommerceService(
        db, "school-admin", SimpleNamespace(), clock=lambda: now
    )

    result = service.cancel_expired_vnpay_invoice(invoice.invoice_id)

    assert result["state"] == "CANCELED"
    assert result["canceled"] is True
    assert invoice.state == "CANCELED"
    assert attempt.state == "CANCELED"
    assert db.committed is True
    assert len(db.added) == 1
    assert isinstance(db.added[0], BillingPaymentEventModel)
    assert db.added[0].outcome == "CANCELED"


def test_vnpay_invoice_cannot_be_canceled_while_checkout_link_is_active(monkeypatch):
    now = datetime(2026, 11, 23, 12, tzinfo=UTC)
    invoice = SimpleNamespace(invoice_id="invoice-active", state="PENDING", provider="VNPAY")
    attempt = SimpleNamespace(
        state="OPEN",
        expires_at=now + timedelta(minutes=1),
    )

    class FakeSession:
        def __init__(self):
            self.rows = [invoice, attempt]

        def execute(self, *_args, **_kwargs):
            return None

        def scalar(self, _statement):
            return self.rows.pop(0)

    service = quota_commerce.QuotaCommerceService(
        FakeSession(), "school-admin", SimpleNamespace(), clock=lambda: now
    )
    def reject_query(*args, **kwargs):
        pytest.fail("active checkout must not be queried for cancellation")

    monkeypatch.setattr(quota_commerce, "query_vnpay_transaction", reject_query)

    with pytest.raises(AdminError, match="PAYMENT_CHECKOUT_STILL_ACTIVE"):
        service.cancel_expired_vnpay_invoice(invoice.invoice_id)
