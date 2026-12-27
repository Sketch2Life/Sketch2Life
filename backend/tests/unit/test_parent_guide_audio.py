"""FEAT-113: a recorded clip is served by its hash name, and only when the file exists."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient

from sketch2life.interfaces.http.be1_runtime import get_verified_adult
from sketch2life.interfaces.http.routers.parent_guide_audio import (
    AUDIO_DIRECTORY_ENV,
    router,
)

CLIP = "a" * 64


def _client() -> TestClient:
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_verified_adult] = lambda: object()
    return TestClient(app)


def test_serves_the_named_clip(tmp_path, monkeypatch) -> None:
    (tmp_path / f"{CLIP}.wav").write_bytes(b"JPEGDATA")
    monkeypatch.setenv(AUDIO_DIRECTORY_ENV, str(tmp_path))
    reply = _client().get(f"/api/parent/v1/guide-audio/{CLIP}.wav")
    assert reply.status_code == 200 and reply.headers["content-type"] == "audio/wav"


def test_missing_clip_or_directory_is_404(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv(AUDIO_DIRECTORY_ENV, str(tmp_path))
    assert _client().get(f"/api/parent/v1/guide-audio/{CLIP}.wav").status_code == 404
    monkeypatch.delenv(AUDIO_DIRECTORY_ENV)
    assert _client().get(f"/api/parent/v1/guide-audio/{CLIP}.wav").status_code == 404


def test_a_name_that_is_not_a_hash_is_refused(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv(AUDIO_DIRECTORY_ENV, str(tmp_path))
    assert _client().get("/api/parent/v1/guide-audio/..%2Fsecret.wav").status_code in (404, 422)


def test_serves_the_2d_illustration_and_404s_without_a_picture(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("SKETCH2LIFE_GUIDE_CUSTOM_DIR", str(tmp_path))
    drawn = _client().get("/api/parent/v1/guide-photo/ill_cat.jpg")
    assert drawn.headers["content-type"] == "image/jpeg" and drawn.content[:2] == bytes([0xFF, 0xD8])
    assert _client().get("/api/parent/v1/guide-photo/ill_nothing.jpg").status_code == 404
    assert _client().get("/api/parent/v1/guide-photo/dog.jpg").status_code == 404  # the old photo folder is retired
