"""The close-up picture of each guide step (FEAT-113, amendment 7).

One crayon-style picture per step of the fifteen wave-one subjects, made by the owner with an image model and checked by eye:
step ``N`` of a subject shows the part that step teaches, big and alone. The files sit beside the code as
``<subject>_<NN>.jpg`` and are served under the id ``gem_<subject>_<NN>``.
"""

from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path
from typing import Final

PREFIX: Final = "gem_"
_DIRECTORY: Final = Path(__file__).resolve().parents[2] / "resources" / "guide_gemini"
_ID: Final = re.compile(r"^gem_([a-z][a-z0-9]{0,30})_(\d{2})$")


@lru_cache(maxsize=1)
def _files() -> frozenset[str]:
    return frozenset(path.stem for path in _DIRECTORY.glob("*.jpg"))


def photo_id(subject_id: str, step_index: int) -> str | None:
    """The id of the picture of step ``step_index`` (0-based) of a subject, or ``None`` when it has none."""

    stem = f"{subject_id}_{step_index + 1:02d}"
    return PREFIX + stem if stem in _files() else None


def all_photo_ids() -> tuple[str, ...]:
    return tuple(sorted(PREFIX + stem for stem in _files()))


def photo_path(photo: str) -> Path | None:
    found = _ID.match(photo)
    if not found or f"{found.group(1)}_{found.group(2)}" not in _files():
        return None
    return _DIRECTORY / f"{found.group(1)}_{found.group(2)}.jpg"


def is_gemini_id(photo: str) -> bool:
    return photo.startswith(PREFIX)
