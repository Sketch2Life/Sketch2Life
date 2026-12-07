from types import SimpleNamespace

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from pydantic import SecretStr
from redis.exceptions import RedisError

from sketch2life.application.ports.identity import VerifiedPrincipal
from sketch2life.infrastructure.identity import web_session_registry as registry
from sketch2life.interfaces.http.be1_runtime import get_runtime, get_verified_adult
from sketch2life.interfaces.http.routers.web_session import router

SID1 = "first_session_12345"
SID2 = "second_session_1234"


class FakeRedis:
    data = {}
    fail = False
    calls = []

    @classmethod
    def from_url(cls, url, **kwargs):
        cls.calls.append((url, kwargs))
        return cls()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def eval(self, script, count, key, *args):
        if self.fail:
            raise RedisError("sensitive details")
        if "HSET" in script:
            self.data[key] = (args[0], args[1])
            return 1
        entry = self.data.get(key)
        return entry[1].encode() if entry and entry[0] != args[0] else None


@pytest.fixture
def setup(monkeypatch):
    FakeRedis.data = {}
    FakeRedis.calls = []
    FakeRedis.fail = False
    monkeypatch.setattr(registry, "Redis", FakeRedis)
    settings = SimpleNamespace(web_single_session_enabled=True, redis_url=SecretStr("redis://test"))

    class Verifier:
        async def verify(self, token):
            return VerifiedPrincipal("subject", "test", frozenset())

    runtime = SimpleNamespace(settings=settings, identity_verifier=Verifier())
    app = FastAPI()
    app.dependency_overrides[get_runtime] = lambda: runtime
    app.include_router(router)

    @app.get("/parent")
    async def parent(principal=Depends(get_verified_adult)):  # noqa: B008
        return {"ok": True}

    with TestClient(app) as client:
        yield client, settings


def headers(sid=None):
    result = {"Authorization": "Bearer test"}
    if sid is not None:
        result["X-Web-Session-Id"] = sid
    return result


def test_claim_supersede_and_parent_without_header(setup):
    client, _ = setup
    claim = "/api/auth/v1/web-session/claim"
    status = "/api/auth/v1/web-session/status"
    assert client.post(claim, headers=headers(SID1)).json() == {"active": True}
    assert client.get(status, headers=headers(SID1)).json() == {"active": True}
    assert client.post(claim, headers=headers(SID2)).json() == {"active": True}
    response = client.get(status, headers=headers(SID1))
    assert response.status_code == 401
    assert response.json()["detail"]["code"] == "SESSION_SUPERSEDED"
    assert "T" in response.json()["detail"]["claimed_at"]
    assert client.get(status, headers=headers(SID2)).json() == {"active": True}
    assert client.get("/parent", headers=headers()).status_code == 200
    assert client.get("/parent", headers=headers("bad")).status_code == 200
    assert list(FakeRedis.data)[0] == registry._key("subject")
    assert "subject" not in list(FakeRedis.data)[0]
    assert "46800" in registry._CLAIM
    assert FakeRedis.calls[0][1] == {"socket_connect_timeout": 1, "socket_timeout": 1}


def test_invalid_header_and_fail_open(setup, caplog):
    client, settings = setup
    claim = "/api/auth/v1/web-session/claim"
    status = "/api/auth/v1/web-session/status"
    for sid in (None, "bad", "x" * 65, "a" * 16 + "!"):
        assert client.post(claim, headers=headers(sid)).status_code == 400
        assert client.get(status, headers=headers(sid)).status_code == 400
    settings.web_single_session_enabled = False
    assert client.post(claim, headers=headers(SID1)).json() == {"active": False}
    assert client.get(status, headers=headers(SID1)).json() == {"active": False}
    settings.web_single_session_enabled = True
    settings.redis_url = None
    assert client.post(claim, headers=headers(SID1)).json() == {"active": False}
    assert client.get(status, headers=headers(SID1)).json() == {"active": True}
    settings.redis_url = SecretStr("redis://test")
    FakeRedis.fail = True
    assert client.post(claim, headers=headers(SID1)).json() == {"active": False}
    assert client.get(status, headers=headers(SID1)).json() == {"active": True}
    assert "sensitive details" not in caplog.text
    assert SID1 not in caplog.text
    assert "subject" not in caplog.text
