"""FEAT-099 P5: the scene pictures a Parent sees while reading the script."""

from __future__ import annotations

import base64
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

import sketch2life.interfaces.http.routers.parent_ai as parent_ai
from sketch2life.application.ports.parent_story_runs import ParentStoryRunError
from sketch2life.interfaces.http.app import create_app
from sketch2life.interfaces.http.be1_runtime import get_db, get_verified_adult

RUN, REVISION = uuid4(), uuid4()


class Stills:
    def __init__(self) -> None:
        self.asked: list[tuple[str, str]] = []

    def read(self, run_id: str, story_revision_id: str, *, redraw: bool = False):
        self.redraw = redraw
        self.asked.append((run_id, story_revision_id))
        return ((1, b"jpeg-one"), (2, b"jpeg-two"))


def _client(monkeypatch: pytest.MonkeyPatch, stills=None, owned: bool = True) -> TestClient:
    application = create_app()
    application.dependency_overrides[get_verified_adult] = lambda: object()
    application.dependency_overrides[get_db] = lambda: object()
    monkeypatch.setattr(parent_ai, "_require_parent", lambda _db, _principal: None)

    class Repository:
        def __init__(self, _db) -> None:
            pass

        def get_run(self, *, principal, run_id):
            if not owned:
                raise ParentStoryRunError(404, "RESOURCE_NOT_FOUND")
            return parent_ai.ParentStoryRunRecord.__new__(parent_ai.ParentStoryRunRecord)

    monkeypatch.setattr(parent_ai, "SqlParentStoryRunRepository", Repository)
    application.state.video_scene_stills = stills
    return TestClient(application)


def _read(client: TestClient):
    return client.get(
        f"/api/parent/v1/ai/story-runs/{RUN}/scene-stills",
        params={"story_revision_id": str(REVISION)},
    )


def test_the_owner_gets_one_picture_per_scene_that_is_never_stored(monkeypatch) -> None:
    stills = Stills()

    response = _read(_client(monkeypatch, stills))

    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "private, no-store"
    body = response.json()
    assert body["story_revision_id"] == str(REVISION)
    assert [item["scene_index"] for item in body["stills"]] == [1, 2]
    assert body["stills"][0]["media_type"] == "image/jpeg"
    assert base64.b64decode(body["stills"][0]["image_base64"]) == b"jpeg-one"
    assert stills.asked == [(str(RUN), str(REVISION))]


def test_without_the_layers_engine_there_are_no_pictures(monkeypatch) -> None:
    response = _read(_client(monkeypatch, None))

    assert response.status_code == 200 and response.json()["stills"] == []


def test_another_adults_story_is_not_found_and_nothing_is_drawn(monkeypatch) -> None:
    stills = Stills()

    response = _read(_client(monkeypatch, stills, owned=False))

    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "RESOURCE_NOT_FOUND"
    assert stills.asked == []
