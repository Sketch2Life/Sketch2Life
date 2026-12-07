"""Validate the content-free version 1 pacing measurement document."""

from __future__ import annotations

import logging
import math

_LOG = logging.getLogger(__name__)
_VERSION = "sketch2life.video-technical-measurements.v1"
_KEYS = {"schema_version", "raw_silence_share", "longest_gap_ms", "gaps_over_900ms", "voice_rate"}


def validated_measurements(value: object, generation_id: str) -> dict[str, object] | None:
    if value is None:
        return None
    try:
        if (not isinstance(value, dict) or set(value) != _KEYS
                or value["schema_version"] != _VERSION):
            raise ValueError
        share = value["raw_silence_share"]
        rate = value["voice_rate"]
        if (type(share) not in (int, float) or not math.isfinite(share)
                or not 0 <= share <= 1 or abs(share * 10000 - round(share * 10000)) > 1e-8):
            raise ValueError
        if type(rate) not in (int, float) or rate not in (1.0, 0.91):
            raise ValueError
        if any(type(value[key]) is not int or value[key] < 0
               for key in ("longest_gap_ms", "gaps_over_900ms")):
            raise ValueError
        return dict(value)
    except Exception:  # noqa: BLE001 - measurements cannot fail video publication
        _LOG.warning("code=VIDEO_MEASUREMENTS_INVALID generation=%s", generation_id)
        return None
