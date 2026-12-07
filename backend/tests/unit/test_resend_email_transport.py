from unittest.mock import Mock, patch

import pytest

from sketch2life.infrastructure.platform_admin.email_worker import (
    build_action_message,
    send_via_resend,
)


def test_resend_sends_existing_plain_and_html_action_message():
    message = build_action_message(
        "Sketch2Life <hello@example.test>",
        "teacher@example.test",
        recovery=False,
        link="https://example.test/reset?code=secret",
        verification="https://example.test/verify?code=secret",
    )
    with patch(
        "sketch2life.infrastructure.platform_admin.email_worker.httpx.post",
        return_value=Mock(status_code=200),
    ) as post:
        send_via_resend(message, "private-api-key")

    args, kwargs = post.call_args
    assert args == ("https://api.resend.com/emails",)
    assert kwargs["headers"] == {"Authorization": "Bearer private-api-key"}
    assert kwargs["json"]["to"] == ["teacher@example.test"]
    assert kwargs["json"]["from"] == "Sketch2Life <hello@example.test>"
    assert "https://example.test/reset?code=secret" in kwargs["json"]["text"]
    assert "https://example.test/verify?code=secret" in kwargs["json"]["html"]
    assert kwargs["timeout"] == 15


def test_resend_failure_does_not_expose_provider_response():
    message = build_action_message(
        "hello@example.test", "teacher@example.test", recovery=True,
        link="https://example.test/reset?code=secret", verification=None,
    )
    with patch(
        "sketch2life.infrastructure.platform_admin.email_worker.httpx.post",
        return_value=Mock(status_code=403, text="private provider detail"),
    ):
        with pytest.raises(RuntimeError, match="provider rejected") as error:
            send_via_resend(message, "private-api-key")
    assert "private" not in str(error.value)
