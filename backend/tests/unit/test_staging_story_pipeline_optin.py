from types import SimpleNamespace
from typing import Any

import pytest
from pydantic import ValidationError

from sketch2life.infrastructure.config.settings import Settings, modal_story_workers_allowed

REQUIRED: dict[str, Any] = {
    "env": "staging",
    "auth_provider": "firebase",
    "firebase_project_id": "sketch2life-test",
    "ai_provider": "modal_dev",
    "staging_synthetic_profiles_enabled": True,
    "profile_receipt_hmac_key": "r" * 40,
    "s3_endpoint": "https://storage.example.test",
    "story_playback_signing_secret": "p" * 40,
    "scanner_adapter": "modal_clamav",
}


def _settings(**changes: Any) -> Settings:
    values = {**REQUIRED, "staging_story_pipeline_enabled": True, **changes}
    return Settings(_env_file=None, **values)


def test_the_opt_in_defaults_off_and_keeps_staging_closed() -> None:
    assert Settings.model_fields["staging_story_pipeline_enabled"].default is False
    closed = _settings(staging_story_pipeline_enabled=False, scanner_adapter="clamav")
    assert modal_story_workers_allowed(closed) is False


def test_a_complete_staging_opt_in_allows_the_modal_workers() -> None:
    assert modal_story_workers_allowed(_settings()) is True


@pytest.mark.parametrize(
    ("changes", "missing"),
    [
        ({"env": "local"}, "env=staging"),
        ({"ai_provider": "disabled"}, "ai_provider=modal_dev"),
        ({"staging_synthetic_profiles_enabled": False}, "staging_synthetic_profiles_enabled"),
        ({"s3_endpoint": None}, "s3_endpoint"),
        ({"story_playback_signing_secret": None}, "story_playback_signing_secret"),
        ({"scanner_adapter": "clamav"}, "scanner_adapter=modal_clamav"),
    ],
)
def test_the_opt_in_fails_startup_when_a_requirement_is_missing(
    changes: dict[str, Any], missing: str
) -> None:
    with pytest.raises(ValidationError) as caught:
        _settings(**changes)
    assert f"the staging story pipeline requires: {missing}" in str(caught.value)
    assert "p" * 40 not in str(caught.value)


@pytest.mark.parametrize("env", ["staging", "production"])
def test_the_modal_scanner_is_refused_without_the_opt_in(env: str) -> None:
    with pytest.raises(ValidationError) as caught:
        _settings(
            env=env,
            staging_story_pipeline_enabled=False,
            staging_synthetic_profiles_enabled=False,
        )
    assert "Modal scanner adapter is available only" in str(caught.value)


def test_production_never_allows_the_modal_workers() -> None:
    settings = SimpleNamespace(env="production", staging_story_pipeline_enabled=True)
    assert modal_story_workers_allowed(settings) is False
