"""Prepare the subject's library sound for mixing under its narration."""

from __future__ import annotations

import array
import io
import math
import re
import unicodedata
import wave
from collections.abc import Sequence
from dataclasses import dataclass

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
class LibraryCall:
    wav: bytes
    duration_ms: int
    bursts_ms: Spans
    after_words: bool = False

    def offset_ms(self, speech_ms: int) -> int:
        """When the call begins, from the start of its clause. Under an invitation to listen it
        comes in with the voice; with any other words it waits until they are said, in the pause
        that follows them, so it never covers a word."""

        if self.after_words:
            return speech_ms + _AFTER_WORDS_MS
        return min(180, speech_ms // 4)


def invites(text: str) -> bool:
    """Identify invitations to hear the subject's sound."""

    return bool(re.search(r"\bnghe\b", unicodedata.normalize("NFC", text).casefold()))


def invitation_index(clauses: Sequence[str]) -> int | None:
    """Use the last invitation to listen."""

    return next((index for index in reversed(range(len(clauses))) if invites(clauses[index])), None)


_AFTER_WORDS_MS = 120
# The words that say the subject is making its sound: the call belongs with them.
_SOUND_WORDS = re.compile(
    r"\b(?:kêu|gáy|sủa|hót|rống|hú|rít|còi|chuông|tiếng|"
    r"gâu gâu|meo meo|ò ó o|cục tác|tu tu|kính coong|reng reng|bíp bíp|bim bim|tút tút|ù ù)\b")


def names_the_sound(text: str) -> bool:
    """Whether the words say that the subject makes its sound ("gáy vang ò ó o")."""

    return bool(_SOUND_WORDS.search(unicodedata.normalize("NFC", text).casefold()))


def sound_index(clauses: Sequence[str]) -> int | None:
    """The first clause that tells of the subject's sound."""

    return next((index for index, clause in enumerate(clauses) if names_the_sound(clause)), None)


def prepare_call(sound: bytes, voice_wav: bytes) -> LibraryCall | None:
    """Trim the library sample and level it relative to the voice it will play under."""

    rate, channels, voice = _read(voice_wav)
    sound_rate, _, call = _read(sound, mono=True)
    if sound_rate != rate:
        call = _resampled(call, sound_rate, rate)
    samples = fitted(call, rate, voice[::channels])
    bursts = loud_bursts(samples, rate)
    if not samples or not any(samples):
        return None
    holder = io.BytesIO()
    with wave.open(holder, "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(rate)
        out.writeframes(array.array("h", samples).tobytes())
    return LibraryCall(holder.getvalue(), round(len(samples) * 1000 / rate), bursts)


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
