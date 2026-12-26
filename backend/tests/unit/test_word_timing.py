"""The mouth keeps time with the voice: each word's time is read from the clause's own sound."""

from __future__ import annotations

import array
import io
import math
import wave

from sketch2life.application.video_pipeline.word_timing import word_count, word_spans
from sketch2life.domain.layer_scene import Beat
from sketch2life.infrastructure.story_video.layers.scene.gestures import sound_spans

RATE = 24_000


def _voice(words_ms: list[tuple[int, int]], total_ms: int) -> bytes:
    """A tone for every word, quiet between them."""

    samples = array.array("h", [0] * (RATE * total_ms // 1000))
    for start, end in words_ms:
        for at in range(RATE * start // 1000, RATE * end // 1000):
            samples[at] = round(8_000 * math.sin(2 * math.pi * 220 * at / RATE))
    holder = io.BytesIO()
    with wave.open(holder, "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(RATE)
        out.writeframes(samples.tobytes())
    return holder.getvalue()


def test_each_word_is_found_where_it_is_heard() -> None:
    heard = [(0, 180), (300, 520), (700, 840), (1000, 1250)]
    spans = word_spans(_voice(heard, 1300), 0, 1300, 4)

    assert len(spans) == 4
    for (start, end), (said_start, said_end) in zip(spans, heard, strict=True):
        assert start <= said_start + 60 and end >= said_end - 60


def test_a_voice_that_cannot_be_read_gives_no_times() -> None:
    assert word_spans(b"not a wave", 0, 800, 3) == ()
    assert word_spans(_voice([(0, 900)], 900), 0, 900, 0) == ()


def test_the_mouth_opens_on_each_call_as_it_is_heard_and_never_after_the_voice() -> None:
    text = "Mình cùng nghe Vàng kêu gâu gâu nào: gâu gâu!"
    heard = tuple((n * 200, n * 200 + 150) for n in range(word_count(text)))
    beat = Beat(text, 1_000, 3_000, words_ms=heard)

    spans = sound_spans((beat,), 6_000)

    calls = [n for n, word in enumerate(text.replace(":", "").replace("!", "").split())
             if word == "gâu"]
    assert spans == tuple((1_000 + heard[n][0], 1_000 + heard[n][1]) for n in calls)
    assert max(end for _start, end in spans) <= beat.end_ms
