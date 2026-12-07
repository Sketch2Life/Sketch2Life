"""FEAT-101: all narration clauses of a video in one call, each kept for a short while.

One call replaces one call per clause. A clause is kept under the hash of its words, voice and voice
model, so the video run finds what was spoken while the adult reviewed the script, and a changed
script speaks only its new lines. Pure code: the voice is given as a function.
"""

from __future__ import annotations

import contextlib
import hashlib
import io
import zipfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

VOICE = "Hải Đăng"
MOST_CLAUSES = 120
MOST_CHARS = 100
TTL_SECONDS = 2 * 60 * 60
_MAGIC = b"RIFF"
_SMALLEST_WAV = 44


def check_input(data: Any) -> list[str]:
    """The clauses of a listed request."""

    if not isinstance(data, dict) or set(data) != {"texts", "voice"} or data["voice"] != VOICE:
        raise ValueError("MODAL_INPUT_NOT_ALLOWED")
    texts = data["texts"]
    if (
        not isinstance(texts, list)
        or not 1 <= len(texts) <= MOST_CLAUSES
        or any(
            not isinstance(text, str) or not text.strip() or len(text) > MOST_CHARS
            for text in texts
        )
    ):
        raise ValueError("MODAL_INPUT_NOT_ALLOWED")
    return list(texts)


def _is_wav(sound: bytes) -> bool:
    return sound.startswith(_MAGIC) and len(sound) >= _SMALLEST_WAV


def _purge(root: Path, now: float) -> None:
    for path in root.glob("*"):
        with contextlib.suppress(OSError):
            if now - path.stat().st_mtime > TTL_SECONDS:
                path.unlink()


def _found(path: Path) -> bytes | None:
    try:
        sound = path.read_bytes()
    except OSError:
        return None
    return sound if _is_wav(sound) else None


def _keep(path: Path, sound: bytes) -> None:
    """Best effort: a clause that cannot be kept is only spoken again later."""

    partial = path.with_suffix(".part")
    with contextlib.suppress(OSError):
        partial.write_bytes(sound)
        partial.replace(path)


def spoken(
    texts: list[str],
    *,
    voice: str,
    revision: str,
    root: Path,
    synthesize: Callable[[str], bytes],
    now: float,
) -> tuple[bytes, dict[str, int]]:
    """A ZIP of ``000.wav``, ``001.wav`` … in the order of ``texts``, and how many were kept."""

    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    _purge(root, now)
    sounds: dict[str, bytes] = {}
    kept = 0
    for text in texts:
        if text in sounds:
            continue
        key = hashlib.sha256(f"{revision}\x00{voice}\x00{text}".encode()).hexdigest()
        path = root / f"{key}.wav"
        sound = _found(path)
        if sound is None:
            sound = synthesize(text)
            if not _is_wav(sound):
                raise RuntimeError("MODAL_OUTPUT_INVALID")
            _keep(path, sound)
        else:
            kept += 1
        sounds[text] = sound
    archive = io.BytesIO()
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_STORED) as packed:
        for number, text in enumerate(texts):
            packed.writestr(f"{number:03}.wav", sounds[text])
    return archive.getvalue(), {"clauses": len(texts), "kept": kept}


__all__ = ["MOST_CHARS", "MOST_CLAUSES", "TTL_SECONDS", "VOICE", "check_input", "spoken"]
