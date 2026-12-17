"""When each word of a synthesized clause is heard, read from the clause's own voice.

Vietnamese words are one syllable each, and the voice dips between syllables. The clause is cut at
its deepest dips into as many pieces as it has words; each piece is that word's time.
"""

from __future__ import annotations

import array
import io
import math
import re
import wave
from collections.abc import Sequence

_FRAME_MS = 10
_SMOOTH = 3  # frames each side
_MIN_WORD_MS = 60
_VOICED = 0.08  # of the loudest moment: quieter than this, nothing is said
_RISE = 1.15  # the voice rises at least this much between two words


def word_count(text: str) -> int:
    """The spoken words of a clause, counted as the mouth timing counts them."""

    return len(re.findall(r"[^\W_]+", text))


def word_spans(
    wav: bytes, head_ms: int, speech_ms: int, words: int,
) -> tuple[tuple[int, int], ...]:
    """``(start_ms, end_ms)`` of each word, from the start of the clause's speech (``head_ms``
    of quiet trimmed off the front). Empty when the voice cannot be read or has fewer dips
    than the clause has words. Two words said in one breath show no dip between them: then the
    longest stretch between two dips is halved, as often as words are missing.
    """

    if words <= 0 or speech_ms <= 0:
        return ()
    heard = _loudness(wav, head_ms, speech_ms)
    voiced = [at for at, level in enumerate(heard) if level > _VOICED * max(heard, default=0.0)]
    if not voiced:
        return ()
    # Only the stretch where the voice is heard is cut into words.
    first, last = voiced[0], voiced[-1] + 1
    loudness = heard[first:last]
    if len(loudness) < words * (_MIN_WORD_MS // _FRAME_MS):
        return ()
    gap = _MIN_WORD_MS // _FRAME_MS
    # The quiet points: lowest within a word's length round them; a flat quiet stretch is one
    # point, at its middle.
    lowest = [
        at for at in range(gap, len(loudness) - gap)
        if loudness[at] <= min(loudness[at - gap:at + gap + 1])
    ]
    valleys: list[int] = []
    run: list[int] = []
    for at in lowest:
        if run and at != run[-1] + 1:
            valleys.append(run[len(run) // 2])
            run = []
        run.append(at)
    if run:
        valleys.append(run[len(run) // 2])
    cuts: list[int] = []
    for at in sorted(valleys, key=loudness.__getitem__):
        if len(cuts) == words - 1:
            break
        if all(_apart(loudness, at, cut) for cut in cuts):
            cuts.append(at)
    if len(cuts) != words - 1:
        cuts = sorted(valleys)
        if len(cuts) > words - 1:
            return ()
        while len(cuts) < words - 1:
            edges = [0, *cuts, len(loudness)]
            low, high = max(zip(edges, edges[1:], strict=False), key=lambda pair: pair[1] - pair[0])
            if high - low < 2 * gap:
                return ()
            cuts = sorted((*cuts, (low + high) // 2))
    edges = [first, *(first + cut for cut in sorted(cuts)), last]
    return tuple(
        (min(speech_ms, edges[n] * _FRAME_MS), min(speech_ms, edges[n + 1] * _FRAME_MS))
        for n in range(words)
    )


def _apart(loudness: Sequence[float], one: int, other: int) -> bool:
    """Two quiet points lie between different words: the voice rises between them."""

    low, high = sorted((one, other))
    between = max(loudness[low:high + 1])
    return high - low >= _MIN_WORD_MS // _FRAME_MS and between > _RISE * max(
        loudness[one], loudness[other]) + 1


def _loudness(wav: bytes, head_ms: int, speech_ms: int) -> list[float]:
    """The smoothed loudness of the speech, one value for every ten milliseconds."""

    try:
        with wave.open(io.BytesIO(wav)) as sound:
            rate, channels, width = sound.getframerate(), sound.getnchannels(), sound.getsampwidth()
            raw = sound.readframes(sound.getnframes())
    except (wave.Error, EOFError):
        return []
    if width != 2 or rate <= 0:
        return []
    samples: Sequence[int] = array.array("h", raw)[::max(1, channels)]
    first = round(head_ms * rate / 1000)
    step = max(1, round(_FRAME_MS * rate / 1000))
    count = max(0, round(speech_ms / _FRAME_MS))
    levels = []
    for frame in range(count):
        piece = samples[first + frame * step:first + (frame + 1) * step]
        power = sum(value * value for value in piece) / len(piece) if piece else 0.0
        levels.append(math.sqrt(power))
    return [
        sum(levels[max(0, at - _SMOOTH):at + _SMOOTH + 1])
        / len(levels[max(0, at - _SMOOTH):at + _SMOOTH + 1])
        for at in range(len(levels))
    ]
