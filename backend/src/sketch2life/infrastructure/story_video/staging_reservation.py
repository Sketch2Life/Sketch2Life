"""Compute reservation of the staging story pipeline (FEAT-108): no platform budget is kept.

Owner decision of 2026-12-05: spend on staging is bounded by the credit of the Modal workspace,
which is changed by replacing its token and secrets, and video requests stay bounded by the
Billing quota. This departs from the worst-case budget reservation of FR-B-11 / NFR-25, so it is
composed only by the staging story pipeline (synthetic data) and never in production.
"""

from __future__ import annotations

import hashlib

from sketch2life.application.ports.story_video import (
    AckStatus,
    ReservationResult,
    ReservationStatus,
    VideoRequestScope,
    VideoWorstCase,
)


class UnbudgetedVideoComputeReservation:
    """Always reserves; the reference follows from the request, so a repeat gets the same one."""

    def __init__(self, *, env: str) -> None:
        if env != "staging":
            raise ValueError("the unbudgeted video reservation is available only in staging")

    def reserve(
        self,
        *,
        scope: VideoRequestScope,
        request_ref: str,
        idempotency_key: str,
        fingerprint: str,
        worst_case: VideoWorstCase,
    ) -> ReservationResult:
        # No platform budget is kept on staging, so the worst case has nothing to be held against.
        digest = hashlib.sha256(f"{request_ref}|{idempotency_key}".encode()).hexdigest()
        return ReservationResult(ReservationStatus.RESERVED, "vcr_" + digest[:32])

    def release(
        self, *, scope: VideoRequestScope, reservation_ref: str, idempotency_key: str
    ) -> AckStatus:
        return AckStatus.DONE

    def settle(
        self, *, scope: VideoRequestScope, reservation_ref: str, outcome: str, idempotency_key: str
    ) -> AckStatus:
        return AckStatus.DONE


__all__ = ["UnbudgetedVideoComputeReservation"]
