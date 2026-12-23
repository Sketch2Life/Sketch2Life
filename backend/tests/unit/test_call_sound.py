"""Prepare a library call for the effects track while preserving its audible bursts."""

from __future__ import annotations

import array
import io
import math
import wave
from dataclasses import replace
from types import SimpleNamespace

import pytest

from sketch2life.application.video_pipeline.call_sound import (
    LONGEST_CALL_MS,
    invitation_index,
    prepare_call,
    sound_index,
)
from sketch2life.domain.layer_scene import Beat
from sketch2life.infrastructure.story_video.layers.scene.engine import _heard_things
from sketch2life.infrastructure.story_video.layers.scene.gestures import sound_spans
from sketch2life.infrastructure.story_video.layers.scene.ride_sound import RATE, bed


def _tone(parts: list[tuple[int, int]], total_ms: int, rate: int, channels: int = 1) -> bytes:
    samples = array.array("h", [0] * (rate * total_ms // 1000 * channels))
    for start, end in parts:
        for at in range(rate * start // 1000, rate * end // 1000):
            value = round(9_000 * math.sin(2 * math.pi * 330 * at / rate))
            for channel in range(channels):
                samples[at * channels + channel] = value
    holder = io.BytesIO()
    with wave.open(holder, "wb") as out:
        out.setnchannels(channels)
        out.setsampwidth(2)
        out.setframerate(rate)
        out.writeframes(samples.tobytes())
    return holder.getvalue()


def test_the_call_uses_the_last_invitation_to_listen() -> None:
    clauses = ["Đây là con chó.", "Mình cùng nghe Vàng kêu gâu gâu nào: gâu gâu!", "Vàng đi về."]

    assert invitation_index(clauses) == 1
    assert invitation_index(["Vàng đi về."]) is None


def test_the_call_goes_with_the_words_that_tell_of_the_sound() -> None:
    clauses = ["Bạn nhìn xem, đây là chú gà Cồ.", "", "Cồ gáy vang ò ó o!", "Cồ lại gáy ò ó o."]

    assert sound_index(clauses) == 2
    assert sound_index(["Kính coong, kính coong!"]) == 0
    assert sound_index(["Tu tu! Tàu chạy rồi."]) == 0
    assert sound_index(["Bạn nhìn xem.", "Xe chạy trên đường."]) is None


def test_the_call_keeps_its_bursts_on_its_own_track() -> None:
    voice = _tone([(100, 1_100)], 1_400, 24_000)
    bark = _tone([(0, 250), (450, 700)], 900, 44_100, channels=2)

    effect = prepare_call(bark, voice)

    assert effect is not None
    with wave.open(io.BytesIO(effect.wav)) as sound:
        assert sound.getframerate() == 24_000 and sound.getnchannels() == 1
        length = round(sound.getnframes() * 1000 / sound.getframerate())
    assert effect.duration_ms == pytest.approx(780, abs=20)
    assert length == effect.duration_ms
    first, second = effect.bursts_ms
    assert first[0] == pytest.approx(0, abs=20)
    assert second[0] == pytest.approx(450, abs=20)
    assert effect.offset_ms(1_000) < 1_000  # under an invitation to listen
    later = replace(effect, after_words=True)
    assert 1_000 <= later.offset_ms(1_000) < 1_300  # else in the pause after the words


def test_an_unreadable_sound_is_refused() -> None:
    with pytest.raises(ValueError):
        prepare_call(b"not a wave", _tone([(0, 500)], 600, 24_000))


def test_the_mouth_opens_with_each_bark_of_the_call() -> None:
    beat = Beat("Vàng đi về.", 1_000, 3_000, calls_ms=((1_500, 1_750), (1_950, 2_200)))

    assert sound_spans((beat,), 6_000) == ((2_500, 2_750), (2_950, 3_200))


def test_a_long_quiet_call_is_cut_short_and_made_as_loud_as_the_voice() -> None:
    voice = _tone([(0, 1_000)], 1_000, 24_000)
    quiet = array.array("h", [round(80 * math.sin(2 * math.pi * 330 * at / 24_000))
                              for at in range(24_000 * 3)])  # three seconds, very quiet
    holder = io.BytesIO()
    with wave.open(holder, "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(24_000)
        out.writeframes(quiet.tobytes())

    effect = prepare_call(holder.getvalue(), voice)
    assert effect is not None

    with wave.open(io.BytesIO(effect.wav)) as sound:
        call = array.array("h", sound.readframes(sound.getnframes()))
    assert len(call) <= 24_000 * LONGEST_CALL_MS // 1000
    assert max(abs(value) for value in call) > 5_000  # as loud as the voice, not a whisper

def test_a_duck_call_requires_staged_ducks() -> None:
    ride = SimpleNamespace(said="Đàn vịt.", walkers_seen=False)
    job = SimpleNamespace(scene=SimpleNamespace(duration_ms=1_200), beats=())
    assets = SimpleNamespace(renderer=SimpleNamespace(_limb=None), work=())

    assert _heard_things(ride, job, assets) == []
    ride.walkers_seen = True
    assert {kind for kind, _ in _heard_things(ride, job, assets)} == {"quack"}


def test_a_named_effect_fades_at_the_end_of_its_scene() -> None:
    scenes = [(0, 1_000), (1_000, 1_000)]
    plain = bed(scenes, ("intro", "sunset"), None)
    effect = bed(scenes, ("intro", "sunset"), None, events=[("water", 950)])
    with wave.open(io.BytesIO(plain)) as before, wave.open(io.BytesIO(effect)) as after:
        assert before.readframes(RATE) != after.readframes(RATE)
        assert before.readframes(RATE) == after.readframes(RATE)
