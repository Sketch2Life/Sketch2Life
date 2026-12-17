"""The real call of the lesson's animal (or vehicle), heard right after the line that invites the
child to listen ("Mình cùng nghe Vàng kêu gâu gâu nào: gâu gâu!").

The sound is joined to the end of that clause's voice after a short breath, so it is never mixed
over speech and the clause's time on screen covers it. The loud bursts of the sound are kept,
so the subject's mouth opens with them.
"""

from __future__ import annotations

import array
import io
import math
import unicodedata
import wave
from collections.abc import Sequence
from dataclasses import dataclass

BREATH_MS = 250  # quiet between the invitation and the call
_FRAME_MS = 10
_LOUD = 0.12  # of the loudest moment: louder than this is part of a call
_JOIN_MS = 60  # bursts closer than this are one call
_SHORTEST_MS = 60
LONGEST_CALL_MS = 1_500  # a call is cut to at most this long
_HEARD = 0.1  # of the loudest moment: where the call begins and ends
_LEAD_FRAMES = 4
_TAIL_FRAMES = 8
_FADE_MS = 30
_PEAK_LEVEL = 0.9  # of full scale
_LONGEST_MS = 400  # one bark is shorter: a longer loud run is several
_PEAK = 0.45  # of a run's loudest moment: its barks

Spans = tuple[tuple[int, int], ...]


@dataclass(frozen=True, slots=True)
class CalledClause:
    """A clause's voice with the call joined to it."""

    wav: bytes
    head_ms: int
    tail_ms: int
    speech_ms: int  # the words and the call together
    spoken_ms: int  # the words alone
    calls_ms: Spans  # the call's loud bursts, from the start of the speech


def invites(text: str) -> bool:
    """Does this clause invite the child to listen to the call?"""

    return "mình cùng" in unicodedata.normalize("NFC", text).casefold()


def invitation_index(clauses: Sequence[str]) -> int | None:
    """The clause of the story after which the call is heard: the last invitation."""

    found = [number for number, text in enumerate(clauses) if invites(text)]
    return found[-1] if found else None


def with_call(wav: bytes, head_ms: int, speech_ms: int, sound: bytes) -> CalledClause:
    """``wav`` (its speech starts ``head_ms`` in and lasts ``speech_ms``) with ``sound`` after
    it. The sound is made mono, brought to the voice's rate, cut to the call and made as loud
    as the voice; the quiet after the speech is dropped. Raises ``ValueError`` when either is
    not 16-bit PCM.
    """

    rate, channels, voice = _read(wav)
    sound_rate, _sound_channels, call = _read(sound, mono=True)
    if sound_rate != rate:
        call = _resampled(call, sound_rate, rate)
    call = fitted(call, rate, voice[::channels])
    keep = round((head_ms + speech_ms) * rate / 1000)
    breath = [0] * round(BREATH_MS * rate / 1000)
    mono_voice = voice[::channels][:keep]
    joined = array.array("h", [*mono_voice, *breath, *call])
    holder = io.BytesIO()
    with wave.open(holder, "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(rate)
        out.writeframes(joined.tobytes())
    call_start = speech_ms + BREATH_MS
    call_ms = round(len(call) * 1000 / rate)
    bursts = tuple((call_start + start, call_start + end) for start, end in loud_bursts(call, rate))
    return CalledClause(
        holder.getvalue(), head_ms, 0, call_start + call_ms, speech_ms, bursts,
    )


def fitted(call: Sequence[int], rate: int, voice: Sequence[int]) -> list[int]:
    """``call`` cut to the call itself (no long lead-in, at most ``LONGEST_CALL_MS``, ending in
    its quietest moment) and made as loud as ``voice``, never past ``_PEAK_LEVEL``."""

    levels = _levels(call, rate)
    if not levels or max(levels) <= 0:
        return list(call)
    heard = [number for number, level in enumerate(levels) if level > _HEARD * max(levels)]
    first = max(0, heard[0] - _LEAD_FRAMES)
    last = min(len(levels), heard[-1] + _TAIL_FRAMES)
    most = LONGEST_CALL_MS // _FRAME_MS
    if last - first > most:  # end in the quietest moment, not in the middle of a call
        last = min(range(first + int(0.6 * most), first + most), key=levels.__getitem__)
    step = max(1, round(_FRAME_MS * rate / 1000))
    cut = list(call[first * step:last * step])
    fade = min(len(cut), round(_FADE_MS * rate / 1000))
    for number in range(fade):
        cut[-1 - number] = round(cut[-1 - number] * number / fade)
    own, wanted = _loud_level(cut, rate), _loud_level(voice, rate)
    loudest = max((abs(value) for value in cut), default=0)
    if own <= 0 or wanted <= 0 or loudest <= 0:
        return cut
    gain = min(wanted / own, _PEAK_LEVEL * 32_767 / loudest)
    return [max(-32_767, min(32_767, round(value * gain))) for value in cut]


def _levels(samples: Sequence[int], rate: int) -> list[float]:
    step = max(1, round(_FRAME_MS * rate / 1000))
    return [
        math.sqrt(sum(value * value for value in samples[at:at + step])
                  / len(samples[at:at + step]))
        for at in range(0, len(samples), step)
    ]


def _loud_level(samples: Sequence[int], rate: int) -> float:
    """How loud the loud moments are: the mean of those above a third of the loudest."""

    levels = _levels(samples, rate)
    if not levels or max(levels) <= 0:
        return 0.0
    loud = [level for level in levels if level > 0.3 * max(levels)]
    return sum(loud) / len(loud)


def loud_bursts(samples: Sequence[int], rate: int) -> Spans:
    """When a sound is loud, in milliseconds from its start: each bark or toot."""

    levels = _levels(samples, rate)
    if not levels or max(levels) <= 0:
        return ()
    found: list[tuple[int, int]] = []
    for start, end in _above(levels, _LOUD * max(levels)):
        if end - start <= _LONGEST_MS:
            found.append((start, end))
            continue
        # A run of barks with no quiet between them: its loudest moments are the barks.
        inside = levels[start // _FRAME_MS:end // _FRAME_MS]
        found += [(start + a, start + b) for a, b in _above(inside, _PEAK * max(inside))] or [
            (start, end)]
    return tuple(found)


def _above(levels: Sequence[float], floor: float) -> Spans:
    spans: list[list[int]] = []
    for number, level in enumerate(levels):
        if level < floor:
            continue
        start = number * _FRAME_MS
        if spans and start - spans[-1][1] <= _JOIN_MS:
            spans[-1][1] = start + _FRAME_MS
        else:
            spans.append([start, start + _FRAME_MS])
    return tuple((start, end) for start, end in spans if end - start >= _SHORTEST_MS)


def _read(wav: bytes, *, mono: bool = False) -> tuple[int, int, array.array[int]]:
    try:
        with wave.open(io.BytesIO(wav)) as sound:
            rate, channels, width = sound.getframerate(), sound.getnchannels(), sound.getsampwidth()
            raw = sound.readframes(sound.getnframes())
    except (wave.Error, EOFError) as error:
        raise ValueError("CALL_SOUND_UNREADABLE") from error
    if width != 2 or rate <= 0 or channels <= 0:
        raise ValueError("CALL_SOUND_UNREADABLE")
    samples = array.array("h", raw)
    if mono and channels > 1:
        samples = array.array("h", samples[::channels])
    return rate, channels, samples


def _resampled(samples: Sequence[int], rate: int, wanted: int) -> list[int]:
    count = max(1, round(len(samples) * wanted / rate))
    last = len(samples) - 1
    out = []
    for number in range(count):
        at = number * rate / wanted
        low = min(int(at), last)
        high = min(low + 1, last)
        share = at - low
        out.append(round(samples[low] * (1 - share) + samples[high] * share))
    return out
