"""The Platform Admin lesson suggestion authorizes the admin before any provider call."""

from __future__ import annotations

from typing import Any, cast

import pytest
from fastapi import HTTPException

from sketch2life.domain.platform_admin import AdminError
from sketch2life.interfaces.http.routers import platform_admin


class _Service:
    def __init__(self, error: AdminError | None = None) -> None:
        self._error = error

    def identity(self) -> None:
        if self._error is not None:
            raise self._error


def test_non_admin_never_reaches_the_provider(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[Any] = []
    monkeypatch.setattr(platform_admin, "run_lesson_plan_suggestion", calls.append)
    with pytest.raises(HTTPException) as caught:
        platform_admin.suggest_platform_lesson_plan(
            cast(Any, object()), _Service(AdminError("FORBIDDEN", 403))
        )
    assert caught.value.status_code == 403
    assert calls == []


def test_admin_gets_the_shared_suggestion(monkeypatch: pytest.MonkeyPatch) -> None:
    payload = cast(Any, object())
    monkeypatch.setattr(
        platform_admin, "run_lesson_plan_suggestion", lambda value: {"echo": value}
    )
    assert platform_admin.suggest_platform_lesson_plan(payload, _Service()) == {"echo": payload}
