from inspect import signature
from typing import Any

import pytest
from sqlalchemy.orm import sessionmaker

from sketch2life.application.ports.story_video import (
    AckStatus,
    ReservationStatus,
    VideoComputeReservationPort,
    VideoRequestScope,
)
from sketch2life.application.services.story_run_video import VIDEO_WORST_CASE
from sketch2life.infrastructure.config.settings import Settings
from sketch2life.infrastructure.story_video.composition import build_story_video_adapters
from sketch2life.infrastructure.story_video.staging_reservation import (
    UnbudgetedVideoComputeReservation,
)


def _staging(**changes: Any) -> Settings:
    values: dict[str, Any] = {
        "env": "staging",
        "auth_provider": "firebase",
        "firebase_project_id": "sketch2life-test",
        "ai_provider": "modal_dev",
        "staging_synthetic_profiles_enabled": True,
        "profile_receipt_hmac_key": "r" * 40,
        "s3_endpoint": "https://storage.example.test",
        "story_playback_signing_secret": "p" * 40,
        "scanner_adapter": "modal_clamav",
        "story_video_adapters": "billing",
        "staging_story_pipeline_enabled": True,
        **changes,
    }
    return Settings(_env_file=None, **values)


def test_the_staging_opt_in_composes_video_admission() -> None:
    adapters = build_story_video_adapters(_staging(), session_factory=sessionmaker())
    assert adapters is not None
    assert isinstance(adapters.reservation, UnbudgetedVideoComputeReservation)


def test_staging_without_the_opt_in_stays_closed() -> None:
    closed = _staging(staging_story_pipeline_enabled=False, scanner_adapter="clamav")
    assert build_story_video_adapters(closed, session_factory=sessionmaker()) is None


def test_a_repeated_request_gets_the_same_reference_and_closes() -> None:
    adapter = UnbudgetedVideoComputeReservation(env="staging")
    scope = VideoRequestScope("ORGANIZATION", "org-1")
    request: dict[str, Any] = {
        "scope": scope,
        "request_ref": "a",
        "idempotency_key": "k",
        "fingerprint": "f",
        "worst_case": VIDEO_WORST_CASE,
    }
    first = adapter.reserve(**request)
    assert first.status is ReservationStatus.RESERVED
    assert adapter.reserve(**request) == first
    close = {"scope": scope, "reservation_ref": first.reservation_ref, "idempotency_key": "k"}
    assert adapter.release(**close) is AckStatus.DONE
    assert adapter.settle(outcome="COMPLETED", **close) is AckStatus.DONE


@pytest.mark.parametrize("method", ["reserve", "release", "settle"])
def test_each_method_takes_the_arguments_of_the_port(method: str) -> None:
    def arguments(owner: type) -> set[str]:
        return set(signature(getattr(owner, method)).parameters)

    assert arguments(UnbudgetedVideoComputeReservation) == arguments(VideoComputeReservationPort)


@pytest.mark.parametrize("env", ["local", "production"])
def test_it_is_refused_outside_staging(env: str) -> None:
    with pytest.raises(ValueError):
        UnbudgetedVideoComputeReservation(env=env)
