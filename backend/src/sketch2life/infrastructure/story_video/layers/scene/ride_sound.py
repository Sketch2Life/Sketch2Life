"""The quiet bed under a told journey: the air of the place each scene is in, and two honks of a
vehicle or one whole call of an animal.

Made by code from the scene times and places; the horn is the lesson's own real sound, when there
is one. Birds are heard only in open country by day, and only now and then.
"""

from __future__ import annotations

import array
import io
import math
import random
import re
import wave
from collections.abc import Sequence
from typing import Final

RATE: Final = 24_000
HONKS: Final = (0.3, 0.42)  # shares of the greeting scene
HONK_MS: Final = 550
CALL_MS: Final = 2_200  # the longest an animal's call is played
_HORN_PEAK: Final = 0.5
_CRY: Final = 0.5  # 6 dB under a horn
_TWEET: Final = 0.028
_CROSS: Final = RATE // 2  # one place's air turns into the next over this long
# How loud each place's air is (RMS, full scale 1.0): all far under the voice.
_LEVEL: Final = {
    "meadow": 0.008, "sky": 0.014, "street": 0.011, "water": 0.018, "underwater": 0.020,
    "rain": 0.012, "indoor": 0.0025, "kitchen": 0.007, "market": 0.012,
}
# Words that say where a scene is; the first that fits wins over the staged place.
_SAID: Final = (
    ("rain", r"(?<!tránh )\bmưa (?:rơi|to)|trời (?:bỗng |lại )?mưa|cơn mưa|qua mưa"),
    ("market", r"\bchợ\b"),
    ("kitchen", r"\b(?:bếp|nấu|khuấy)\b"),
    ("indoor", r"\b(?:bệnh viện|lớp học|trong lớp|trong nhà|phòng)\b"),
)
_STAGED: Final = {
    "water": "water", "open_water": "water", "pond": "water", "beach": "water", "sea": "water",
    "stream": "water", "sky": "sky", "mountain": "sky", "snow": "sky", "airport": "sky",
    "road": "street", "street": "street", "room": "indoor", "classroom": "indoor",
    "hospital": "indoor", "kitchen": "kitchen",
}


def air_of(spoken: str, place: str | None, *, under_water: bool = False) -> str:
    """Which air a scene has: from its words first, then from the place it is staged in."""

    if under_water:
        return "underwater"
    words = spoken.casefold()
    for air, pattern in _SAID:
        if re.search(pattern, words):
            return air
    return _STAGED.get(place or "", "meadow")


def bed(
    scenes: Sequence[tuple[int, int]], roles: Sequence[str], horn: bytes | None,
    *, whole: bool = False, events: Sequence[tuple[str, int]] = (), airs: Sequence[str] = (),
) -> bytes:
    """A 16-bit mono WAV as long as the scenes; ``scenes`` are ``(start_ms, duration_ms)``."""

    total = max(start + length for start, length in scenes)
    samples = [0.0] * (total * RATE // 1000)
    chance = random.Random(3)
    out_from = scenes[0][0] + min(2_300, int(scenes[0][1] * 0.6))  # it has left the paper
    places = list(airs) or ["meadow"] * len(scenes)
    _lay_air(samples, scenes, places, out_from * RATE // 1000)
    day_ends = next(
        (start for (start, _n), role in zip(scenes, roles, strict=True) if role == "sunset"),
        total,
    )
    _lay_birds(samples, scenes, places, out_from + 900, day_ends)
    call = _horn(horn, CALL_MS if whole else HONK_MS)
    for (start, length), role in zip(scenes, roles, strict=True):
        if role != "hello" or not call:
            continue
        for share in HONKS[:1] if whole else HONKS:
            first = (start + int(length * share)) * RATE // 1000
            end = (start + length) * RATE // 1000
            for i, value in enumerate(call[:end - first]):
                # An animal's whole cry is long: full strength covers the narration.
                samples[first + i] += value * (_CRY if whole else 1.0)
    for kind, at_ms in events:
        end_ms = next((start + length for start, length in scenes if start <= at_ms < start + length), None)
        if end_ms is None:
            continue
        first = at_ms * RATE // 1000
        remaining = end_ms * RATE // 1000 - first
        effect = _effect(kind, chance)
        fade = RATE // 100
        for i, value in enumerate(effect[:remaining]):
            samples[first + i] += value * min(1.0, (remaining - i) / fade)
    pcm = array.array("h", (int(max(-1.0, min(1.0, v)) * 32_767) for v in samples))
    holder = io.BytesIO()
    with wave.open(holder, "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(RATE)
        out.writeframes(pcm.tobytes())
    return holder.getvalue()


def _lay_air(
    samples: list[float], scenes: Sequence[tuple[int, int]], airs: Sequence[str], begin: int,
) -> None:
    """Each scene's own air, cross-faded into its neighbours; silent while still on the paper."""

    for index, ((start, length), air) in enumerate(zip(scenes, airs, strict=True)):
        first = max(start * RATE // 1000 - _CROSS // 2, begin)
        end = (start + length) * RATE // 1000 + (_CROSS // 2 if index + 1 < len(scenes) else 0)
        end = min(end, len(samples))
        if end <= first:
            continue
        made = _air(air, end - first, first)
        fade = min(_CROSS, len(made) // 2) or 1
        for i, value in enumerate(made):
            samples[first + i] += value * min(1.0, (i + 1) / fade, (len(made) - i) / fade)


def _air(kind: str, count: int, at: int) -> list[float]:
    """``count`` samples of one place's air, at its own level."""

    chance = random.Random(f"{kind}:{at}")
    soft = {"underwater": 0.012, "street": 0.02, "water": 0.12, "rain": 0.45,
            "market": 0.07}.get(kind, 0.04)
    turn = {"water": 2.9, "underwater": 5.1, "rain": 11.0, "market": 0.9}.get(kind, 7.3)
    deep = {"water": 0.75, "market": 0.5, "rain": 0.12}.get(kind, 0.35)
    low, out = 0.0, []
    shift = chance.uniform(0, turn)
    for i in range(count):
        low += soft * (chance.uniform(-1, 1) - low)
        second = (at + i) / RATE + shift
        swell = 1 - deep + deep * math.sin(2 * math.pi * second / turn)
        if kind == "market":  # many far voices: an uneven hum
            swell *= 0.7 + 0.3 * math.sin(2 * math.pi * 3.7 * second) * math.sin(
                2 * math.pi * 2.3 * second)
        out.append(low * swell)
    gain = _LEVEL[kind] / (math.sqrt(sum(v * v for v in out) / len(out)) or 1.0)
    out = [v * gain for v in out]
    if kind in ("underwater", "kitchen"):  # bubbles, rising in pitch
        gap, base = (RATE, 340) if kind == "underwater" else (RATE // 4, 520)
        first = chance.randrange(gap)
        while first < count:
            length = RATE * chance.randrange(35, 80) // 1000
            pitch = base + chance.randrange(260)
            strength = chance.uniform(0.008, 0.022)
            for i in range(min(length, count - first)):
                share = i / length
                out[first + i] += strength * math.sin(math.pi * share) ** 2 * math.sin(
                    2 * math.pi * pitch * (1 + 0.5 * share) * i / RATE)
            first += gap // 2 + chance.randrange(gap)
    return out


def _lay_birds(
    samples: list[float], scenes: Sequence[tuple[int, int]], airs: Sequence[str],
    from_ms: int, until_ms: int,
) -> None:
    """A short far bird now and then, only in open country by day."""

    chance = random.Random(f"birds:{sum(length for _start, length in scenes)}")
    at_ms = from_ms + chance.randrange(1_500)
    while at_ms < until_ms:
        inside = next((air for (start, length), air in zip(scenes, airs, strict=True)
                       if start <= at_ms < start + length), None)
        if inside == "meadow":
            base = chance.randrange(2_400, 3_400)
            for k in range(chance.randrange(1, 4)):
                first = (at_ms + 130 * k) * RATE // 1000
                count = RATE * chance.randrange(50, 90) // 1000
                for i in range(min(count, len(samples) - first)):
                    swell = math.sin(math.pi * i / count) ** 2
                    pitch = base + 500 * i / count
                    samples[first + i] += _TWEET * swell * math.sin(2 * math.pi * pitch * i / RATE)
        at_ms += 4_200 + chance.randrange(3_500)


def _effect(kind: str, chance: random.Random) -> list[float]:
    """A train's beat, a duck's quack or a splash of water, made by code."""

    if kind in ("train", "high_speed_train"):
        express = kind == "high_speed_train"
        count = RATE * (12 if express else 20) // 100
        low, samples = 0.0, []
        for index in range(count):
            low += (.34 if express else .12) * (chance.uniform(-1, 1) - low)
            share = index / count
            samples.append(low * (.09 if express else .22) * math.sin(math.pi * share) ** 2)
        return samples
    if kind == "quack":
        count = RATE * 16 // 100
        return [
            0.11 * math.sin(math.pi * i / count) * math.tanh(3 * math.sin(
                2 * math.pi * (520 - 160 * i / count) * i / RATE))
            * (0.7 + 0.3 * math.sin(2 * math.pi * 70 * i / RATE))
            for i in range(count)
        ]
    count, high, last = RATE * 9 // 10, [], 0.0  # water
    for i in range(count):
        raw = chance.uniform(-1, 1)
        swell = math.sin(math.pi * i / count) * (0.6 + 0.4 * math.sin(2 * math.pi * 13 * i / RATE))
        high.append((raw - last) * 0.09 * swell)
        last = raw
    return high


def _horn(sound: bytes | None, longest: int) -> list[float]:
    """The first ``longest`` milliseconds of the call in a 16-bit WAV, at this bed's rate; empty
    when it cannot be read."""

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
    count = min(int((len(samples) - first) * RATE / rate), RATE * longest // 1000)
    gain = _HORN_PEAK / loudest
    fade = RATE // 30
    return [
        samples[first + int(i * rate / RATE)] * gain * min(1.0, (count - i) / fade)
        for i in range(count)
    ]


__all__ = ["CALL_MS", "HONKS", "RATE", "air_of", "bed"]
