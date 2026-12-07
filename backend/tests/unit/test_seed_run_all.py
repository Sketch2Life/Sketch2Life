from datetime import UTC, datetime
from secrets import token_urlsafe

import pytest

from tools.seed import data, run_all, s10_inbox_data
from tools.seed.stage_common import StageError


def test_demo_expiry_fixtures() -> None:
    assert datetime(2099, 12, 31, tzinfo=UTC) == data.MEMBERSHIP_EXPIRES_AT
    assert all(item.expires_at is None for item in s10_inbox_data.ITEMS)


def test_emulator_preflight_refuses_existing_email(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = []

    def lookup(_path: str, query: dict) -> dict:
        calls.append(query)
        return {"users": [{}]} if "email" in query else {}

    monkeypatch.setattr(run_all, "emulator_call", lookup)
    with pytest.raises(StageError, match="EMULATOR_ACCOUNT_EXISTS"):
        run_all.check_emulator_empty()
    assert len(calls) == 2


def test_logins_use_fixed_subject_and_password_without_printing(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    calls = []

    def create(path: str, body: dict) -> dict:
        calls.append((path, body))
        return {"localId": body["localId"]}

    monkeypatch.setattr(run_all, "emulator_call", create)
    password = token_urlsafe(16)
    run_all.create_logins(password)
    assert len(calls) == len(data.DEMO_ACCOUNT_PROFILES)
    assert {body["localId"] for _, body in calls} == set(data.DEMO_ACCOUNT_PROFILES)
    assert all(body["emailVerified"] and body["password"] == password for _, body in calls)
    assert not capsys.readouterr().out


def test_missing_password_stops_before_opening_database(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("S2L_DEMO_PASSWORD", raising=False)
    monkeypatch.setattr(run_all, "open_guarded_engine", lambda: pytest.fail("opened database"))
    assert run_all.main() == 2
