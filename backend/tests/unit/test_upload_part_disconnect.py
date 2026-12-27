"""Offline ASGI stream checks for interrupted uploads."""

import asyncio
import logging
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi import Request, Response

from sketch2life.interfaces.http.routers.upload_sessions import put_upload_part


@pytest.mark.parametrize("partial", [b"", b"partial"])
def test_disconnect_stops_before_storage(partial: bytes, caplog: pytest.LogCaptureFixture) -> None:
    receive = AsyncMock(side_effect=[
        {"type": "http.request", "body": partial, "more_body": True},
        {"type": "http.disconnect"},
    ])
    request = Request(
        {"type": "http", "headers": [(b"content-type", b"application/octet-stream")]},
        receive=receive,
    )
    service = Mock()
    with caplog.at_level(logging.INFO):
        result = asyncio.run(
            put_upload_part("private-id", 2, request, Response(), "a" * 64, Mock(), service)
        )
    assert isinstance(result, Response) and result.status_code == 499
    service.put_part.assert_not_called()
    assert f"upload_part_client_disconnected part=2 received={len(partial)}" in caplog.messages
    assert "private-id" not in caplog.text
    assert all(record.exc_info is None for record in caplog.records)
