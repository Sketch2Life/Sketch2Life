import pytest
from fastapi.testclient import TestClient

from sketch2life.infrastructure.config.settings import Settings
from sketch2life.interfaces.http.app import create_app


def test_cors_origins_default_to_disabled() -> None:
    assert Settings(_env_file=None).parsed_cors_allowed_origins == ()  # type: ignore[call-arg]


def test_cors_origins_are_trimmed_deduplicated_and_normalized() -> None:
    settings = Settings(
        _env_file=None,  # type: ignore[call-arg]
        cors_allowed_origins=(
            " http://localhost:5173/,https://preview.example.test,"
            "https://preview.example.test "
        ),
    )

    assert settings.parsed_cors_allowed_origins == (
        "http://localhost:5173",
        "https://preview.example.test",
    )


@pytest.mark.parametrize(
    "origin",
    [
        "*",
        "preview.example.test",
        "https://preview.example.test/api",
        "https://user:password@preview.example.test",
        "https://preview.example.test?source=test",
    ],
)
def test_cors_origins_refuse_unsafe_or_non_origin_values(origin: str) -> None:
    settings = Settings(_env_file=None, cors_allowed_origins=origin)  # type: ignore[call-arg]

    with pytest.raises(ValueError, match="CORS"):
        settings.parsed_cors_allowed_origins


@pytest.mark.parametrize(
    ("method", "path", "headers"),
    [
        ("PUT", "/v1/upload-sessions/u/parts/1", "authorization,content-type,x-part-sha256"),
        (
            "PUT",
            "/api/lesson-library/v1/upload-sessions/u/parts/1",
            "authorization,content-range,content-type,x-part-sha256",
        ),
        ("GET", "/v1/jobs/j", "authorization,if-none-match"),
        ("GET", "/v1/playback", "authorization,range,x-playback-token"),
        ("GET", "/api/auth/v1/me", "authorization,x-web-session-id"),
    ],
)
def test_cors_preflight_allows_the_headers_the_web_app_sends(
    method: str, path: str, headers: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    origin = "https://web.example.test"
    settings = Settings(_env_file=None, env="test", cors_allowed_origins=origin)  # type: ignore[call-arg]
    monkeypatch.setattr("sketch2life.interfaces.http.app.get_settings", lambda: settings)

    response = TestClient(create_app()).options(
        path,
        headers={
            "Origin": origin,
            "Access-Control-Request-Method": method,
            "Access-Control-Request-Headers": headers,
        },
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == origin
