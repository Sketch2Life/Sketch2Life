"""A scene whose words put the subject inside a room of its story is shown in that room.

A script names each scene's place by a library code (``direction.background_en``). A writer who
leaves a scene on the way while its words say "khi lên lớp" gets a teacher who reads to her
class on a garden path. Here such a scene takes the room the words name, but only a room the
story itself shows in another scene: its picture is then known to be at hand.

Such a scene is told too early when the story is still outside after it and only later comes to
that room: it is then told on arriving there, so nobody is in class, out in the field and in
class again. Its words stay as they are.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Mapping
from typing import Any, Final

# The words that put the subject inside a room here and now, and the room's library code.
_ROOMS: Final = (
    (re.compile(r"\b(?:lên|trong|vào|ở) lớp\b|\bcho cả lớp\b"), "classroom"),
    (re.compile(r"\b(?:trong|vào) (?:căn |gian )?bếp\b"), "kitchen"),
    (re.compile(r"\b(?:trong|vào|ở|tại) phòng khám\b"), "hospital_room"),
    (re.compile(r"\b(?:trong|ở|tại) đồn\b"), "station"),
)
_WRITTEN: Final = re.compile(r"^The place [a-z_]+\.$")


def told_room(narration: str) -> str | None:
    """The room the words put the subject in, if they name one."""

    words = unicodedata.normalize("NFC", narration).casefold()
    return next((room for pattern, room in _ROOMS if pattern.search(words)), None)


def _place(scene: Any) -> str | None:
    direction = scene.get("direction") if isinstance(scene, Mapping) else None
    place = direction.get("background_en") if isinstance(direction, Mapping) else None
    return place.strip() if isinstance(place, str) and place.strip() else None


def in_told_rooms(learning: Mapping[str, Any]) -> Mapping[str, Any]:
    """``learning`` with every scene set in the room its words name. The same object is
    returned when no scene changes."""

    scenes = learning.get("scenes")
    if not isinstance(scenes, list):
        return learning
    shown = {_place(scene) for scene in scenes} - {None}
    moved: list[Any] = []
    early: list[int] = []
    changed = False
    for scene in scenes:
        here = _place(scene)
        room = told_room(str(scene.get("narration") or "")) if here is not None else None
        if room is None or room == here or room not in shown:
            moved.append(scene)
            continue
        changed = True
        placed = {**scene, "direction": {**scene["direction"], "background_en": room}}
        if isinstance(scene.get("setting_en"), str) and _WRITTEN.match(scene["setting_en"]):
            placed["setting_en"] = f"The place {room}."
        early.append(len(moved))
        moved.append(placed)
    if not changed:
        return learning
    return {**learning, "scenes": _on_arriving(moved, early)}


def _on_arriving(scenes: list[Any], early: list[int]) -> list[Any]:
    """``scenes`` with each of the ``early`` ones, whose room is reached only later, told as the
    story comes to that room. The scenes are then numbered in their new order."""

    told = list(scenes)
    for at in reversed(early):
        room = _place(scenes[at])
        later = [k for k in range(at + 1, len(told)) if _place(told[k]) == room]
        if later and later[0] > at + 1:
            told.insert(later[0] - 1, told.pop(at))
    if told == scenes or not all("scene_index" in scene for scene in told):
        return told
    return [{**scene, "scene_index": old["scene_index"]}
            for scene, old in zip(told, scenes, strict=True)]
