"""The quiet outdoor bed under a told journey: soft wind, birds by day and two honks.

Made by code from the scene times; the horn is the lesson's own real sound, when there is one.
"""

from __future__ import annotations

import array
import io
import math
import random
import wave
from collections.abc import Sequence
from typing import Final

RATE: Final = 24_000
HONKS: Final = (0.3, 0.42)  # shares of the greeting scene
_HONK_MS: Final = 550
_HORN_PEAK: Final = 0.5
_WIND: Final = 0.02
_TWEET: Final = 0.05


def bed(
    scenes: Sequence[tuple[int, int]], roles: Sequence[str], horn: bytes | None,
) -> bytes:
    """A 16-bit mono WAV as long as the scenes; ``scenes`` are ``(start_ms, duration_ms)``."""

    total = max(start + length for start, length in scenes)
    samples = [0.0] * (total * RATE // 1000)
    chance = random.Random(3)
    out_from = scenes[0][0] + min(2_300, int(scenes[0][1] * 0.6))  # it has left the paper
    begin, fade = out_from * RATE // 1000, RATE
    low = 0.0
    for at in range(begin, len(samples)):
        low += 0.04 * (chance.uniform(-1, 1) - low)
        gust = 0.6 + 0.4 * math.sin(2 * math.pi * at / (RATE * 7.3))
        samples[at] = low * _WIND * 8 * gust * min((at - begin) / fade, 1.0)
    day_ends = next(
        (start for (start, _n), role in zip(scenes, roles, strict=True) if role == "sunset"),
        total,
    )
    at_ms = out_from + 600
    while at_ms < day_ends:
        for k in range(2):
            first = (at_ms + 110 * k) * RATE // 1000
            count = RATE * 7 // 100
            for i in range(min(count, len(samples) - first)):
                pitch = 3_200 + 900 * i / count
                swell = math.sin(math.pi * i / count) ** 2
                samples[first + i] += _TWEET * swell * math.sin(2 * math.pi * pitch * i / RATE)
        at_ms += 1_350 + chance.randrange(500)
    call = _horn(horn)
    for (start, length), role in zip(scenes, roles, strict=True):
        if role != "hello" or not call:
            continue
        for share in HONKS:
            first = (start + int(length * share)) * RATE // 1000
            for i, value in enumerate(call[: max(0, len(samples) - first)]):
                samples[first + i] += value
    pcm = array.array("h", (int(max(-1.0, min(1.0, v)) * 32_767) for v in samples))
    holder = io.BytesIO()
    with wave.open(holder, "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(RATE)
        out.writeframes(pcm.tobytes())
    return holder.getvalue()


def _horn(sound: bytes | None) -> list[float]:
    """One honk of a 16-bit WAV, at this bed's rate; empty when it cannot be read."""

    if not sound:
        return []
    try:
        with wave.open(io.BytesIO(sound)) as source:
            rate, channels, width = (
                source.getframerate(), source.getnchannels(), source.getsampwidth()
            )
            raw = source.readframes(source.getnframes())
    except (wave.Error, EOFError):
        return []
    if width != 2 or rate <= 0 or channels <= 0:
        return []
    samples = array.array("h", raw)[::channels]
    loudest = max((abs(v) for v in samples), default=0)
    if not loudest:
        return []
    first = next(i for i, v in enumerate(samples) if abs(v) > loudest * 0.1)
    count = min(int((len(samples) - first) * RATE / rate), RATE * _HONK_MS // 1000)
    gain = _HORN_PEAK / loudest
    fade = RATE // 30
    return [
        samples[first + int(i * rate / RATE)] * gain * min(1.0, (count - i) / fade)
        for i in range(count)
    ]


__all__ = ["HONKS", "RATE", "bed"]
