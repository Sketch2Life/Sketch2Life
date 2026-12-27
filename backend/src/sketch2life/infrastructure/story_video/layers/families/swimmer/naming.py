"""Which named subjects swim: by the lesson's subject, or by a word of the label."""

from __future__ import annotations

from collections.abc import Set
from typing import Final

_SWIMMER_SUBJECTS: Final = frozenset({"fish", "dolphin", "octopus", "seahorse", "whale"})
_SWIMMER_WORDS: Final = frozenset({"fish", "shrimp", "jellyfish", "cá", "tôm", "sứa"})


def named_swimmer(subject_id: str | None, words: Set[str]) -> bool:
    """Whether the subject's recipe or a word of its label names something that swims."""

    return subject_id in _SWIMMER_SUBJECTS or bool(words & _SWIMMER_WORDS)
