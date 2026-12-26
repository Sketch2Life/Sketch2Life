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
from sketch2life.infrastructure.story_video.layers.core.things import prop_code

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
# How the words name a painted prop that is not a goal, by its code: a prop the words named in an
# earlier scene and no longer name is left behind once the story's goal is there.
_SAID: Final = {
    "seaweed": ("rong", "seaweed", "weed"),
    "flower_bush": ("bụi hoa", "bụi cây", "bush"),
    "dry_branch": ("cành khô", "cành cây", "branch"),
    "fallen_leaves": ("lá rụng", "lá khô", "đống lá", "fallen leaves"),
    "puddle": ("vũng nước", "vũng mưa", "puddle"),
    "white_pebble": ("hòn đá", "viên đá", "hòn sỏi", "viên sỏi", "pebble", "stone"),
}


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


def _said(prop_name: str, text: str) -> bool:
    """Do the words name this prop? Only props whose names are known (``_SAID``) are told."""

    code = prop_code(prop_name) or "_".join(re.findall(r"[a-z]+", prop_name.casefold()))
    names = _SAID.get(code)
    if names is None:
        return False
    spoken = _normal(text)
    return any(f" {_normal(name).strip()} " in spoken for name in names)


def said(prop_name: str, text: str) -> bool:
    """Do the words name this prop? (See ``_said``.)"""

    return _said(prop_name, text)


def props_for(
    words: Sequence[SceneWords], index: int, props: Sequence[PaintedProp],
    reserve: Sequence[PaintedProp] = (),
) -> tuple[tuple[PaintedProp, ...], Goal | None, bool]:
    """The painted props of scene ``index`` once the story's goal is taken into account: the
    props to show, the goal, and whether it is missing from a scene that should show it.

    The scene that only wishes for the goal leaves it out when a later scene says it is there
    (its cue); when no scene does, the wishing scene shows it small and ahead, far off. The
    scenes after it that do not name it leave it out. From the scene that says it is there, it
    stands first and large, on the
    side the subject faces. It is the scene's own prop, else one painted for another scene
    (``reserve``).
    """

    goal = goal_of(words)
    if goal is None:
        return tuple(props), None, False
    mine = [prop for prop in props if shows(prop.name, goal.thing)]
    others = tuple(prop for prop in props if prop not in mine)
    this = next((scene for scene in words if scene.index == index), None)
    wished_here = this is not None and _wishes(this.narration)
    found = mine or [prop for prop in reserve if shows(prop.name, goal.thing)]
    if wished_here and goal.there_from is not None:
        # Only wished for: it is not in the picture before the words say it is there (its cue).
        return others, goal, False
    if wished_here:
        # Never said to be found: seen far off ahead, the thing the subject sets out for.
        if not found:
            return others, goal, True
        chosen = max(found, key=lambda prop: _SIZES.index(prop.size) if prop.size in _SIZES else 0)
        return (replace(chosen, side="right", size="small"), *others), goal, False
    if goal.there_from is None:
        # The words never say it is found: elsewhere it is left where the script put it.
        return tuple(props), goal, False
    if index < goal.there_from:
        return others, goal, False
    # The story has moved on to its goal: what an earlier scene named and this one does not is
    # left behind there, not carried into the goal's scenes.
    earlier = " ".join(scene.narration for scene in words if scene.index < index)
    now = this.narration if this is not None else ""
    others = tuple(prop for prop in others if not (_said(prop.name, earlier)
                                                   and not _said(prop.name, now)))
    if not found:
        return others, goal, True
    chosen = max(found, key=lambda prop: _SIZES.index(prop.size) if prop.size in _SIZES else 0)
    return (replace(chosen, side="right", size="large"), *others), goal, False


__all__ = ["WISHES", "Goal", "goal_of", "props_for", "said", "shows"]
