"""The quiet bed under a told journey: the small sounds of each scene's place, and two honks of a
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
from collections.abc import Callable, Sequence
from typing import Final

RATE: Final = 24_000
HONKS: Final = (0.3, 0.42)  # shares of the greeting scene
HONK_MS: Final = 550
CALL_MS: Final = 2_200  # the longest an animal's call is played
_HORN_PEAK: Final = 0.5
_CRY: Final = 0.5  # 6 dB under a horn
_TWEET: Final = 0.028
_CROSS: Final = RATE // 2  # one place's air turns into the next over this long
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
    """``count`` samples of one place's air. No steady noise is laid under any place (it was heard
    as a waterfall behind the voice): only the bubbles under water and over a kitchen pot."""

    chance = random.Random(f"{kind}:{at}")
    out = [0.0] * count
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


# Beats of the story: (the notes in Hz, seconds from one to the next, how long each rings, how
# loud). Soft, under the narration.
_NOTES: Final = {
    "chime": ((1318.5, 1975.5), 0.11, 0.55, 0.035),
    "twinkle": ((1046.5, 1318.5, 1568.0, 2093.0, 2637.0), 0.085, 0.5, 0.026),
}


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
    if kind in _NOTES:
        # A beat of the story: a few bell notes, each ringing out over the next.
        notes, apart, ring, loud = _NOTES[kind]
        count = int(RATE * (apart * (len(notes) - 1) + ring))
        samples = [0.0] * count
        for k, pitch in enumerate(notes):
            first = int(RATE * apart * k)
            for i in range(count - first):
                t = i / RATE
                samples[first + i] += loud * math.exp(-t * 5 / ring) * min(1.0, t * 400) * (
                    math.sin(2 * math.pi * pitch * t) + 0.3 * math.sin(4 * math.pi * pitch * t)
                )
        return samples
    if kind == "pop":
        count = RATE * 9 // 100
        return [
            0.085 * math.sin(math.pi * i / count) ** 2
            * math.sin(2 * math.pi * (760 - 380 * i / count) * i / RATE)
            for i in range(count)
        ]
    if kind in _TOLD:
        return _TOLD[kind](chance)
    if kind == "whoosh":
        count, low, samples = RATE * 55 // 100, 0.0, []
        for i in range(count):
            share = i / count
            low += (0.05 + 0.3 * share) * (chance.uniform(-1, 1) - low)
            samples.append(low * 0.085 * math.sin(math.pi * share) ** 2)
        return samples
    count, high, last = RATE * 9 // 10, [], 0.0  # water
    for i in range(count):
        raw = chance.uniform(-1, 1)
        swell = math.sin(math.pi * i / count) * (0.6 + 0.4 * math.sin(2 * math.pi * 13 * i / RATE))
        high.append((raw - last) * 0.09 * swell)
        last = raw
    return high


def _noise(count: int, chance: random.Random, soft: float) -> list[float]:
    """``count`` samples of hiss; the nearer ``soft`` is to 0, the duller and lower it sounds."""

    low, out = 0.0, []
    for _ in range(count):
        low += soft * (chance.uniform(-1, 1) - low)
        out.append(low)
    return out


def _swell(share: float) -> float:
    return math.sin(math.pi * share) ** 2


def _struck(pitches: Sequence[float], seconds: float, loud: float, fall: float) -> list[float]:
    """One stroke on something that rings: ``pitches`` together, dying away."""

    count = int(RATE * seconds)
    return [
        loud * math.exp(-fall * i / RATE) * min(1.0, i / 24) * sum(
            math.sin(2 * math.pi * pitch * i / RATE) / (k + 1) for k, pitch in enumerate(pitches)
        )
        for i in range(count)
    ]


def _laid(strokes: Sequence[tuple[float, list[float]]]) -> list[float]:
    """``(seconds from the start, a sound)`` mixed into one."""

    out = [0.0] * max(int(RATE * at) + len(sound) for at, sound in strokes)
    for at, sound in strokes:
        first = int(RATE * at)
        for i, value in enumerate(sound):
            out[first + i] += value
    return out


def _burst(chance: random.Random, seconds: float, loud: float, soft: float) -> list[float]:
    count = int(RATE * seconds)
    return [loud * _swell(i / count) * value for i, value in enumerate(_noise(count, chance, soft))]


def _thud(chance: random.Random, seconds: float, loud: float, pitch: float) -> list[float]:
    """A foot or a thing coming down: a low knock that falls in pitch, with a little grit."""

    count = int(RATE * seconds)
    grit = _noise(count, chance, 0.25)
    return [
        loud * math.exp(-5.0 * i / count) * min(1.0, i / 30) * (
            math.sin(2 * math.pi * pitch * (1 - 0.35 * i / count) * i / RATE) + 0.35 * grit[i])
        for i in range(count)
    ]


def _siren(_chance: random.Random) -> list[float]:
    count = int(RATE * 1.4)
    out = []
    for i in range(count):
        t = i / RATE
        pitch = 560.0 if int(t / 0.35) % 2 == 0 else 760.0
        out.append(0.05 * min(1.0, i / 600, (count - i) / 1_200) * math.tanh(
            1.6 * math.sin(2 * math.pi * pitch * t)))
    return out


def _whistle(_chance: random.Random) -> list[float]:
    count = int(RATE * 0.5)
    return [
        0.04 * min(1.0, i / 300, (count - i) / 900)
        * (0.65 + 0.35 * math.sin(2 * math.pi * 27 * i / RATE))
        * math.sin(2 * math.pi * 2_350 * i / RATE)
        for i in range(count)
    ]


def _toot(_chance: random.Random) -> list[float]:
    one = [
        0.03 * min(1.0, i / 700, (int(RATE * 0.38) - i) / 1_500) * sum(
            math.sin(2 * math.pi * pitch * i / RATE) for pitch in (440.0, 554.4, 659.3))
        for i in range(int(RATE * 0.38))
    ]
    return _laid([(0.0, one), (0.46, one)])


def _heart(chance: random.Random) -> list[float]:
    return _laid([
        (at, _thud(chance, 0.11, loud, 95.0))
        for at, loud in ((0.0, 0.16), (0.17, 0.11), (0.66, 0.16), (0.83, 0.11))
    ])


def _breath(chance: random.Random) -> list[float]:
    count = int(RATE * 0.95)
    hiss = _noise(count, chance, 0.12)
    return [0.11 * _swell(i / count) * (0.4 + 0.6 * i / count) * hiss[i] for i in range(count)]


def _rustle(chance: random.Random) -> list[float]:
    count = int(RATE * 0.55)
    hiss, last, out = _noise(count, chance, 0.9), 0.0, []
    for i, value in enumerate(hiss):
        crackle = 0.35 + 0.65 * abs(math.sin(2 * math.pi * 31 * i / RATE + 3 * hiss[i // 400 * 400]))
        out.append(0.05 * _swell(i / count) * crackle * (value - last))
        last = value
    return out


def _puff(chance: random.Random) -> list[float]:
    """Air let go as something comes to a stop."""

    count = int(RATE * 0.5)
    return [
        0.12 * min(1.0, i / 200) * math.exp(-4.0 * i / count) * value
        for i, value in enumerate(_noise(count, chance, 0.3))
    ]


_TOLD: Final[dict[str, Callable[[random.Random], list[float]]]] = {
    # A footfall: a person's shoe, a pet's paw, a heavy animal's foot.
    "step": lambda chance: _thud(chance, 0.06, 0.075, chance.uniform(120.0, 150.0)),
    "pat": lambda chance: _thud(chance, 0.035, 0.045, chance.uniform(210.0, 260.0)),
    "thud": lambda chance: _thud(chance, 0.14, 0.13, chance.uniform(62.0, 74.0)),
    "thump": lambda chance: _thud(chance, 0.1, 0.09, 100.0),
    "siren": _siren,
    "whistle": _whistle,
    "toot": _toot,
    "heart": _heart,
    "breath": _breath,
    "rustle": _rustle,
    # A fire bell: its hammer strikes many times a second.
    "alarm": lambda _chance: _laid([
        (0.062 * k, _struck((1_250.0, 2_510.0, 3_340.0), 0.3, 0.028, 14.0)) for k in range(14)]),
    # A bicycle bell: "kính coong".
    "ring": lambda _chance: _laid([
        (0.0, _struck((2_217.0, 4_434.0), 0.5, 0.045, 9.0)),
        (0.2, _struck((1_760.0, 3_520.0), 0.6, 0.045, 7.0))]),
    # A spoon going round a pot.
    "stir": lambda _chance: _laid([
        (0.24 * k, _struck((1_900.0 + 130.0 * (k % 2), 3_150.0), 0.16, 0.04, 30.0))
        for k in range(3)]),
    "peck": lambda chance: _struck((chance.uniform(1_500.0, 1_900.0), 3_900.0), 0.045, 0.07, 90.0),
    # A freewheel ticking as the pedals go round.
    "tick": lambda _chance: _laid([
        (0.085 * k, _struck((3_200.0, 5_100.0), 0.02, 0.05, 220.0)) for k in range(6)]),
    "flap": lambda chance: _laid([(0.115 * k, _burst(chance, 0.08, 0.2, 0.2)) for k in range(4)]),
    "sniff": lambda chance: _laid([(0.2 * k, _burst(chance, 0.12, 0.09, 0.5)) for k in range(2)]),
    "page": lambda chance: _burst(chance, 0.26, 0.07, 0.75),
    "roll": lambda chance: _burst(chance, 0.7, 0.42, 0.035),
    "puff": _puff,
    # Bubbles going up: a few rising blips.
    "bubble": lambda chance: _laid([
        (0.11 * k, [
            0.03 * _swell(i / (RATE * 0.06)) * math.sin(
                2 * math.pi * pitch * (1 + 0.6 * i / (RATE * 0.06)) * i / RATE)
            for i in range(int(RATE * 0.06))])
        for k, pitch in enumerate(chance.uniform(380.0, 640.0) for _ in range(4))]),
}
KINDS: Final = frozenset(_TOLD) | {
    "train", "high_speed_train", "quack", "chime", "twinkle", "pop", "whoosh", "water"}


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


__all__ = ["CALL_MS", "HONKS", "KINDS", "RATE", "air_of", "bed"]
