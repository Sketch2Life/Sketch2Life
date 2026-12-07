from types import SimpleNamespace
from urllib.parse import parse_qs, urlsplit

from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import SecretStr

from sketch2life.infrastructure.billing import providers
from sketch2life.infrastructure.config.settings import Settings
from sketch2life.interfaces.http.routers import payment_callbacks

INVOICE = "67c21e78-34ae-46e6-a371-62421f05d950"


def _settings(**overrides):
    values = {
        "env": "test",
        "vnpay_payment_configured": True,
        "vnpay_tmn_code": "TEST0001",
        "vnpay_hash_secret": SecretStr("test-vnpay-secret"),
        "vnpay_payment_url": "https://sandbox.vnpayment.vn/paymentv2/vpcpay.html",
        "vnpay_query_url": "https://sandbox.vnpayment.vn/merchant_webapi/api/transaction",
        "vnpay_server_ip": "8.8.8.8",
        "vnpay_return_url": "https://web.example.test/parent/billing",
        "vnpay_mobile_return_target_url": "https://api.example.test/api/payment-callbacks/v1/vnpay/return/mobile",
        "billing_provider_timeout_seconds": 35,
    }
    values.update(overrides)
    return SimpleNamespace(**values)


def _return_url(target: str) -> str:
    result = providers.create_vnpay_checkout(
        _settings(),
        invoice_id=INVOICE,
        amount_vnd=10_000,
        order_ref="S2L0123456789abcdef0123456789abcdef",
        order_info="Quota video S2L0123456789abcdef0123456789abcdef",
        client_ip="127.0.0.1",
        transaction_date="20261205103000",
        return_target=target,
    )
    return parse_qs(urlsplit(result["checkout_url"]).query)["vnp_ReturnUrl"][0]


def test_web_checkout_keeps_the_web_return_url():
    assert _return_url("web").startswith("https://web.example.test/parent/billing?")


def test_mobile_checkout_returns_through_the_api_bridge():
    url = _return_url("mobile")
    assert url.startswith("https://api.example.test/api/payment-callbacks/v1/vnpay/return/mobile?")
    assert parse_qs(urlsplit(url).query) == {"invoice": [INVOICE]}


def test_mobile_return_url_is_derived_from_the_ipn_host():
    settings = Settings(
        vnpay_ipn_url="https://api.example.test/api/payment-callbacks/v1/vnpay/ipn"
    )
    assert settings.vnpay_mobile_return_target_url == (
        "https://api.example.test/api/payment-callbacks/v1/vnpay/return/mobile"
    )
    explicit = Settings(vnpay_mobile_return_url="https://pay.example.test/back")
    assert explicit.vnpay_mobile_return_target_url == "https://pay.example.test/back"
    assert Settings().vnpay_mobile_return_target_url == ""


def _client() -> TestClient:
    app = FastAPI()
    app.include_router(payment_callbacks.router)
    return TestClient(app)


def test_bridge_opens_the_app_for_a_valid_invoice_and_ignores_other_values():
    response = _client().get(
        "/api/payment-callbacks/v1/vnpay/return/mobile",
        params={"invoice": INVOICE, "vnp_ResponseCode": "00", "x": "<script>alert(1)</script>"},
    )
    assert response.status_code == 200
    assert f"sketch2life-parent://payment-return?invoice={INVOICE}" in response.text
    assert "alert(1)" not in response.text
    assert "vnp_ResponseCode" not in response.text


def test_bridge_never_echoes_a_malformed_invoice():
    response = _client().get(
        "/api/payment-callbacks/v1/vnpay/return/mobile", params={"invoice": '"><script>x</script>'}
    )
    assert response.status_code == 200
    assert "sketch2life-parent://payment-return" in response.text
    assert "<script>x" not in response.text
    assert "invoice=" not in response.text
