"""The real call of a lesson's animal or vehicle, from ``resources/sounds`` (FEAT-118).

One file per subject. It is decoded here, with ffmpeg, to the 16-bit PCM WAV the pipeline joins
after the invitation line; cutting and levelling happen when it is joined
(``sketch2life.application.video_pipeline.call_sound``).
"""

from __future__ import annotations

import logging
import re
import subprocess
import unicodedata
from collections.abc import Callable
from pathlib import Path
from typing import Final

_LOG = logging.getLogger(__name__)

SOUNDS: Final = Path(__file__).resolve().parents[2] / "resources" / "sounds"
# The word of the subject -> its file. A longer name wins over a shorter one inside it.
SOUND_FILES: Final = {
    "chó": "dog.mp3", "mèo": "cat.mp3", "gà": "chicken.ogg", "cá": "fish.ogg",
    "voi": "elephant.mp3", "ô tô": "car.ogg", "tàu hỏa": "train.ogg", "xe đạp": "bicycle.ogg",
    "thuyền": "boat.ogg", "máy bay": "airplane.ogg",
}
_RATE: Final = 24_000

Runner = Callable[[list[str]], bytes]


def sound_file_for(subject: str | None) -> Path | None:
    """The sound file of the drawing's subject ("con chó" -> dog.mp3); none for other subjects."""

    text = unicodedata.normalize("NFC", subject or "").casefold()
    for name in sorted(SOUND_FILES, key=len, reverse=True):
        if re.search(rf"(?<!\w){re.escape(name)}(?!\w)", text):
            return SOUNDS / SOUND_FILES[name]
    return None


def _ffmpeg(arguments: list[str]) -> bytes:
    return subprocess.run(arguments, check=True, capture_output=True, timeout=60).stdout


def call_sound_for(subject: str | None, *, runner: Runner = _ffmpeg) -> bytes | None:
    """The subject's call as mono 16-bit WAV, or none: no file, or it cannot be decoded (the
    video is then made without it)."""

    path = sound_file_for(subject)
    if path is None or not path.is_file():
        return None
    try:
        wav = runner([
            "ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(_RATE),
            "-sample_fmt", "s16", "-f", "wav", "-",
        ])
    except (OSError, subprocess.SubprocessError) as error:
        _LOG.warning("call_sound_unavailable file=%s error=%s", path.name, type(error).__name__)
        return None
    return wav or None


__all__ = ["SOUNDS", "SOUND_FILES", "call_sound_for", "sound_file_for"]
