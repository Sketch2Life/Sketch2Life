"""Every lesson sound named in ``resources/sounds`` is there, and a subject finds its own."""

from __future__ import annotations

import pytest

from sketch2life.infrastructure.story_video.lesson_sounds import (
    SOUND_FILES,
    SOUNDS,
    call_sound_for,
    sound_file_for,
)


@pytest.mark.parametrize("name", sorted(set(SOUND_FILES.values())))
def test_every_listed_sound_file_exists_and_its_source_is_recorded(name: str) -> None:
    assert (SOUNDS / name).is_file()
    assert name in (SOUNDS / "SOURCES.md").read_text(encoding="utf-8")


@pytest.mark.parametrize(("subject", "name"), [
    ("con chó", "dog.mp3"), ("Con Mèo", "cat.mp3"), ("con gà trống", "chicken.ogg"),
    ("chiếc ô tô", "car.ogg"), ("tàu hỏa", "train.ogg"), ("máy bay", "airplane.ogg"),
])
def test_a_subject_finds_its_own_sound(subject: str, name: str) -> None:
    found = sound_file_for(subject)
    assert found is not None and found.name == name


def test_another_subject_has_no_sound_and_a_failed_decode_gives_none() -> None:
    assert sound_file_for("con thỏ") is None and sound_file_for(None) is None
    assert call_sound_for("con thỏ") is None

    def broken(_arguments: list[str]) -> bytes:
        raise OSError("no ffmpeg")

    assert call_sound_for("con chó", runner=broken) is None
