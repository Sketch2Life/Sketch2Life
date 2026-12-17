"""The thing a story sets out to find, and the scenes in which it may be seen.

A story may open with a wish ("muốn tìm một bông hoa") and end where the wish comes true ("đã đến
bên bông hoa vàng"). The thing wished for is not in the picture while it is only wished for or
looked for; it stands there, large and beside the subject, from the first scene whose words say it
is there. A thing the words do not wish for is left as the script placed it. Pure code but for the
pictures it is given.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass, replace
from typing import Final

from sketch2life.domain.layer_stage import SceneWords, things_named
from sketch2life.infrastructure.story_video.layers.core.painted import PaintedProp

# Said of a thing that is not there yet: it is wanted, looked for or asked about.
WISHES: Final = (
    "muốn tìm", "muốn có", "muốn thấy", "muốn gặp", "muốn ngắm", "muốn đến", "muốn tới",
    "muốn hái", "muốn lấy", "ước có", "mơ thấy", "đi tìm", "tìm kiếm", "đang tìm", "tìm mãi",
    "tìm một", "tìm bông", "tìm quả", "tìm viên", "tìm cái", "tìm chiếc", "chưa thấy",
    "không thấy", "ở đâu", "wants to find", "wants to see", "wants a", "wishes for", "looks for",
    "is looking for", "searches for", "cannot find", "where is",
)
# What a painted prop of each thing may be called in the script's English.
_CALLED: Final = {
    "flower": ("flower", "blossom", "daisy", "sunflower", "rose", "tulip"),
    "rock": ("rock", "stone", "pebble"), "tree": ("tree",), "bush": ("bush", "shrub"),
    "house": ("house", "cottage", "hut"), "nest": ("nest",), "hive": ("hive",),
    "branch": ("branch",), "ball": ("ball",),
}
# Goals the stage's own list of things does not have.
_MORE_THINGS: Final = {
    "quả bóng": "ball", "trái bóng": "ball", "viên sỏi": "rock", "hòn sỏi": "rock",
}
_SIZES: Final = ("small", "medium", "large")


@dataclass(frozen=True, slots=True)
class Goal:
    thing: str
    wished_in: int  # the first scene that wishes for it
    there_from: int | None  # the first scene after it whose words say the thing is there


def _normal(text: str) -> str:
    spoken = unicodedata.normalize("NFC", text).casefold()
    return f" {' '.join(re.findall(r'[^\W_]+', spoken))} "


def _named(text: str) -> tuple[str, ...]:
    spoken = _normal(text)
    more = tuple(thing for phrase, thing in _MORE_THINGS.items() if f" {phrase} " in spoken)
    return tuple(dict.fromkeys((*things_named(text), *more)))


def _wishes(text: str) -> bool:
    spoken = _normal(text)
    return any(f" {phrase} " in spoken for phrase in WISHES)


def goal_of(words: Sequence[SceneWords]) -> Goal | None:
    """What the story sets out to find: the first thing a scene wishes for."""

    for place, scene in enumerate(words):
        named = _named(scene.narration)
        if not named or not _wishes(scene.narration):
            continue
        thing = named[0]
        there = next(
            (later.index for later in words[place + 1:]
             if thing in _named(later.narration) and not _wishes(later.narration)),
            None,
        )
        return Goal(thing, scene.index, there)
    return None


def shows(prop_name: str, thing: str) -> bool:
    """Is a painted prop of this name a picture of ``thing``?"""

    called = _normal(prop_name)
    return any(f" {word}" in called for word in _CALLED.get(thing, (thing,)))


def props_for(
    words: Sequence[SceneWords], index: int, props: Sequence[PaintedProp],
    reserve: Sequence[PaintedProp] = (),
) -> tuple[tuple[PaintedProp, ...], Goal | None, bool]:
    """The painted props of scene ``index`` once the story's goal is taken into account: the
    props to show, the goal, and whether it is missing from a scene that should show it.

    While the goal is only wished for, no prop of it is shown. From the scene that says it is
    there, one is: the scene's own, else one painted for another scene (``reserve``), first and
    large, on the side the subject faces.
    """

    goal = goal_of(words)
    if goal is None:
        return tuple(props), None, False
    mine = [prop for prop in props if shows(prop.name, goal.thing)]
    others = tuple(prop for prop in props if prop not in mine)
    this = next((scene for scene in words if scene.index == index), None)
    wished_here = this is not None and _wishes(this.narration)
    if goal.there_from is None:
        # The words never say it is found: it is only kept out of the scenes that wish for it.
        return (others if wished_here else tuple(props)), goal, False
    if index < goal.there_from:
        return others, goal, False
    found = mine or [prop for prop in reserve if shows(prop.name, goal.thing)]
    if not found:
        return others, goal, True
    chosen = max(found, key=lambda prop: _SIZES.index(prop.size) if prop.size in _SIZES else 0)
    return (replace(chosen, side="right", size="large"), *others), goal, False


__all__ = ["WISHES", "Goal", "goal_of", "props_for", "shows"]
