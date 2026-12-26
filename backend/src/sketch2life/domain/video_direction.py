"""The pictures a pipeline scene asks for, and the doubts of its review (FEAT-101 P2).

Checked again by the backend whatever the worker answered. A direction that may not be painted is
left out; the scene then keeps its drawn place. Pure code: no files, images, HTTP or model.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any, Final

from sketch2life.domain.story_video.approved_catalogue import is_library_place, is_library_prop

SIDES: Final = ("left", "right", "middle")
SIZES: Final = ("small", "medium", "large")
MOST_PROPS: Final = 3
FLAGS: Final = ("AGE", "NEW_CLAIM", "PICTURE", "SAFETY")
_BACKGROUND_LENGTHS: Final = (8, 300)
_NAME_LENGTHS: Final = (3, 40)
_PEOPLE_EN: Final = re.compile(
    r"\b(child|children|kid|kids|boy|boys|girl|girls|baby|toddler|person|people|man|woman|mother|"
    r"father|mom|dad|parent|parents|adult|adults|human|someone|hand|hands|finger|fingers)\b",
    re.IGNORECASE,
)


def _paintable(value: Any, lengths: tuple[int, int]) -> str | None:
    if not isinstance(value, str):
        return None
    text = " ".join(value.split())
    if (
        not lengths[0] <= len(text) <= lengths[1]
        or any(ch.isalpha() and not ch.isascii() for ch in text)
        or _PEOPLE_EN.search(text)
    ):
        return None
    return text


def checked_direction(value: Any) -> dict[str, Any] | None:
    """A background and up to three props that may be painted, else nothing."""

    if not isinstance(value, Mapping):
        return None
    # A code of the picture library (``yard``, ``dock``) is short and exact: it is kept as it is.
    raw = value.get("background_en")
    background = str(raw).strip() if is_library_place(raw) else _paintable(raw, _BACKGROUND_LENGTHS)
    if background is None:
        return None
    listed = value.get("props") if isinstance(value.get("props"), list) else []
    props = [
        {"name_en": name, "side": prop["side"], "size": prop["size"]}
        for prop in listed
        if isinstance(prop, Mapping)
        and (name := (
            prop["name_en"].strip() if is_library_prop(prop.get("name_en"))
            else _paintable(prop.get("name_en"), _NAME_LENGTHS)
        ))
        and prop.get("side") in SIDES
        and prop.get("size") in SIZES
    ]
    return {"background_en": background, "props": props[:MOST_PROPS]}


def checked_review(value: Any, scene_count: int) -> dict[str, Any] | None:
    """The listed doubts of existing scenes; ``None`` when the script was not reviewed."""

    if not isinstance(value, Mapping) or not isinstance(value.get("scenes"), list):
        return None
    scenes = []
    for entry in value["scenes"]:
        if not isinstance(entry, Mapping) or type(entry.get("scene_index")) is not int:
            continue
        listed = entry.get("flags") if isinstance(entry.get("flags"), list) else []
        flags = sorted({flag for flag in listed if flag in FLAGS})
        if flags and 1 <= entry["scene_index"] <= scene_count:
            scenes.append({"scene_index": entry["scene_index"], "flags": flags})
    return {"scenes": scenes}


__all__ = ["FLAGS", "MOST_PROPS", "SIDES", "SIZES", "checked_direction", "checked_review"]
