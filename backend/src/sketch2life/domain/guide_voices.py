"""The voices a guide can be read in (FEAT-113, amendment 9).

A voice is named ``<engine>/<name>``. A clip file is named by the hash of its voice and words, so a different voice is a different
file and a teacher can change the voice without touching a clip that already exists. Nothing here knows an engine or a file.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any, Final

DEFAULT_VOICE: Final = "vieneu-v3-turbo/hai-dang"
MAX_CLAUSE_CHARS: Final = 100
MAX_CLAUSES: Final = 3


def voice_ids(voices: Sequence[Mapping[str, Any]]) -> tuple[str, ...]:
    return tuple(str(item["voice_id"]) for item in voices)


def known(voice_id: object, voices: Sequence[Mapping[str, Any]]) -> bool:
    return isinstance(voice_id, str) and voice_id in voice_ids(voices)


def check_text(text: object) -> list[str]:
    """Why a sentence cannot be turned into a clip, empty when it can."""

    if not isinstance(text, str) or not text.strip():
        return ["VOICE_TEXT_EMPTY"]
    return [] if len(text.strip()) <= MAX_CLAUSE_CHARS * MAX_CLAUSES else ["VOICE_TEXT_TOO_LONG"]
