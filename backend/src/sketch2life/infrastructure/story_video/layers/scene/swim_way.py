"""The way of a swimmer through one stretch of water told over several scenes.

Scenes that show the same water are one place: the swimmer goes on where it was at the cut, and
the bed, the weed and the stone go by it. Every thing of the story has one spot on that bed, so
what it leaves slides away behind it and what it comes to slides in ahead.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from typing import TYPE_CHECKING, Final

from sketch2life.infrastructure.story_video.layers.core.setting import Placed, Setting
from sketch2life.infrastructure.story_video.layers.core.water_world import SwimWay
from sketch2life.infrastructure.story_video.layers.scene.route import _ink, _subject_room

if TYPE_CHECKING:
    from sketch2life.domain.layer_scene import LayerScene
    from sketch2life.infrastructure.story_video.layers.scene.renderer import LayerRenderer

# All as shares of the picture's width.
_RESTS_AT: Final = 0.30  # from the side it swims to: where a thing is when it has been reached
_APART: Final = 0.40  # between one thing and the next on the bed
_ROOM: Final = 0.05  # a waiting swimmer keeps this far from the side behind it
_OPEN_WAY: Final = 0.35  # how far it swims in a scene that shows no thing yet
_IDLE_WAY: Final = 0.10  # ... and while the words tell of it, a thing ahead in view
_NOSE: Final = 0.02
_INTRO_LEFT: Final = 0.35  # of a scene: the least that is left to swim in after an opening


def swim_ways(
    staged: Sequence[tuple[LayerRenderer, LayerScene, Setting | None]],
) -> list[SwimWay | None]:
    """The way each scene shows; nothing when they are not all one stretch of water."""

    none: list[SwimWay | None] = [None] * len(staged)
    settings = [setting for _renderer, _scene, setting in staged]
    first = settings[0] if settings else None
    if len(staged) < 2 or first is None or any(
        renderer._family != "swim" or setting is None or renderer._water_bounds is None
        or setting.plate != first.plate or setting.stage.light != first.stage.light
        or setting.mirrored != first.mirrored
        or renderer._subject.size != staged[0][0]._subject.size
        for renderer, _scene, setting in staged
    ):
        return none
    renderer = staged[0][0]
    width, height = renderer.size
    way = 1 if first.mirrored else -1  # the bed goes by the other way than it swims
    order: list[Placed] = []
    for one in settings:
        for thing in () if one is None else one.things:
            if not thing.anchored and all(thing.name != kept.name for kept in order):
                order.append(thing)
    if not order:
        return none
    goals = [_goal(renderer_, setting) for renderer_, _scene, setting in staged]
    seen = [
        next((t.name for t in setting.things if not t.anchored), None) if setting else None
        for setting in settings
    ]

    # How far each scene takes it, and where it is in the picture when the scene ends.
    body = _ink(renderer._subject)
    low, high = _subject_room(renderer, body, width)
    waits = high - _ROOM if first.mirrored else low + _ROOM
    parts = [_parts(goals, at) for at in range(len(goals))]
    spots: dict[str, float] = {}  # how far along the bed the way ends at each thing
    ends: list[float] = []
    gone = 0.0
    reached: str | None = None
    for at, goal in enumerate(goals):
        if goal is None:
            gone += _OPEN_WAY if seen[at] is None else _IDLE_WAY
        elif goal != reached:
            part, whole = parts[at]
            if part == 1:
                left = _APART if reached is not None else 2 * _IDLE_WAY
                start, stop = gone, gone + left
                spots[goal] = stop
            else:
                start, stop = ends[at - part], spots[goal]
            gone = start + (stop - start) * part / whole
            if part == whole:
                reached = goal
        ends.append(gone)
    known = max(spots.values(), default=gone)
    for thing in order:  # shown, never swum to: it lies ahead on the bed
        if thing.name not in spots:
            known += _APART
            spots[thing.name] = known

    def laid(thing: Placed) -> Placed:
        ink = _ink(thing.picture)
        across = _RESTS_AT * width if way > 0 else (1 - _RESTS_AT) * width
        edge = ink[0] if way > 0 else ink[2]
        return replace(thing, corner=(
            round(across - edge - way * spots[thing.name] * width), thing.corner[1],
        ))

    things = tuple(laid(thing) for thing in order)
    middle = renderer._water_y
    ways: list[SwimWay | None] = []
    centre, level, before = 0.5, middle, 0.0
    for at, (drawn, scene, setting) in enumerate(staged):
        assert setting is not None
        goal, (part, whole) = goals[at], parts[at]
        to, down = waits, middle
        if goal is None and seen[at] is None and at + 1 < len(goals) and seen[at + 1] is None:
            to = 0.5
        if goal is not None and part == whole:
            thing = next(t for t in order if t.name == goal)
            to = _beside(renderer, thing, body, way, width)
            down = _level(renderer, thing, middle, height)
        elif goal is None and reached_before(goals, at) and seen[at] is None:
            to = centre
        intro = getattr(drawn.ride, "intro_ms", 0.0) / max(scene.duration_ms, 1)
        begins = min(max(intro, 0.0), 1.0 - _INTRO_LEFT)
        ways.append(SwimWay(
            things=things, way=way, gone=(before * width, ends[at] * width),
            centre=(centre, min(max(to, low), high)), level=(level, down), begins=begins,
            goal=goal, whole=ends[-1] * width,
        ))
        centre, level, before = min(max(to, low), high), down, ends[at]
    return ways


def reached_before(goals: Sequence[str | None], at: int) -> bool:
    return any(goal is not None for goal in goals[:at])


def _goal(renderer: LayerRenderer, setting: Setting | None) -> str | None:
    if setting is None:
        return None
    prop = renderer._swim_target()
    if prop is not None and not prop.anchored:
        return str(prop.name)
    return setting.beside


def _parts(goals: Sequence[str | None], at: int) -> tuple[int, int]:
    """Which part of the way to its thing a scene shows, among the scenes that go to it."""

    before = after = 0
    while at - before > 0 and goals[at - before - 1] == goals[at]:
        before += 1
    while at + after + 1 < len(goals) and goals[at + after + 1] == goals[at]:
        after += 1
    return before + 1, before + 1 + after


def _beside(
    renderer: LayerRenderer, thing: Placed, body: tuple[int, int, int, int], way: int, width: int,
) -> float:
    """Its middle when its nose stands just short of the thing it has come to."""

    ink = _ink(thing.picture)
    wide = (ink[2] - ink[0]) / width
    half = renderer._subject.width / 2
    if way > 0:
        return _RESTS_AT + wide + _NOSE + (half - body[0]) / width
    return 1 - _RESTS_AT - wide - _NOSE - (body[2] - half) / width


def _level(renderer: LayerRenderer, thing: Placed, middle: float, height: int) -> float:
    ink = _ink(thing.picture)
    centre = (thing.corner[1] + (ink[1] + ink[3]) / 2) / height
    foot = (thing.corner[1] + ink[3]) / height
    return max(middle, min(centre, foot - renderer._subject.height / (2 * height)))
