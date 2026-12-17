"""Which named subjects are plants: by the lesson's subject or by the label's words, and which of
them have a trunk and a crown (a stem and a head) to be read from the outline."""

from __future__ import annotations

from collections.abc import Set
from typing import Final

_PLANT_SUBJECTS: Final = frozenset({"corn", "flower", "leaf", "tree"})
_PLANT_WORDS: Final = frozenset({"plant", "flower", "tree"})
_NOT_FLOWERS: Final = ("hoa tai", "hoa quả", "hoa văn", "hoa đăng", "hoa tuyết", "hoa lửa")
_NO_OUTLINE_PARTS: Final = ("corn", "leaf")  # no plain trunk under a crown to point at
_FLOWER_WORDS: Final = frozenset({"hoa", "flower"})


def named_plant(subject_id: str | None, words: Set[str], label: str) -> bool:
    """Whether the subject's recipe, a word of its label or how the label begins names a plant."""

    plant = subject_id in _PLANT_SUBJECTS
    plant_label = label.casefold().strip()
    plant = plant or bool(words & _PLANT_WORDS) or (
        plant_label.startswith(("cây ", "bông hoa")) and not plant_label.startswith("cây cầu")
    )
    # A flower called by its kind ("hoa hồng") is a plant too; "hoa tai" and the like are not.
    return plant or (
        plant_label.startswith("hoa ") and not plant_label.startswith(_NOT_FLOWERS)
    )


def reads_outline_parts(subject_id: str | None) -> bool:
    """Whether the plant's trunk and crown are read from its outline (not for corn or a leaf)."""

    return subject_id not in _NO_OUTLINE_PARTS


def named_flower(subject_id: str | None, words: Set[str]) -> bool:
    """Whether the plant is a flower: a stem and a head rather than a trunk and a crown."""

    return subject_id == "flower" or bool(words & _FLOWER_WORDS)
