"""Ground-fowl staging of the layers engine: a fowl that stays through a cut, its home and food,
and the cut it walks with on its two legs.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from typing import TYPE_CHECKING, Final

from PIL import Image

from sketch2life.domain.layer_stage import departs
from sketch2life.infrastructure.story_video.layers.core.art import (
    SubjectArt,
    bird_legs,
)
from sketch2life.infrastructure.story_video.layers.core.bend import BIRD_WALK, build_bending_rig
from sketch2life.infrastructure.story_video.layers.core.parts import (
    PartMask,
)
from sketch2life.infrastructure.story_video.layers.core.setting import (
    Placed,
    Setting,
    graded,
)
from sketch2life.infrastructure.story_video.layers.scene.gestures import (
    Gesture,
    said_spans,
    strike_spans,
)
from sketch2life.infrastructure.story_video.layers.scene.set_pieces import (
    beak_tip,
    front_foot,
    helping,
    home_placed,
    kind_of,
    shares_left,
)
from sketch2life.infrastructure.story_video.layers.scene.staging_shared import _differ

if TYPE_CHECKING:
    from sketch2life.application.video_pipeline.ports import SceneRenderJob
    from sketch2life.domain.layer_scene import Beat, LayerScene
    from sketch2life.infrastructure.story_video.layers.scene.engine import (
        LayerAssets,
        LayersSceneRenderer,
    )
    from sketch2life.infrastructure.story_video.layers.scene.renderer import LayerRenderer


_FOOD_FROM_HOME: Final = 6  # pixels between a helping and a home's foot or ramp


def _bird_stays(
    one: LayerAssets, other: LayerAssets, here: Setting | None, there: Setting | None,
) -> bool:
    """Whether a bird on its two legs goes from one scene to the next in the same place and
    light with nothing set down in either but its home and its food: it then stays where it
    stands through the cut, so what the last words tell it to do there is never cut short by a
    walk out of the picture, and its home stands where it stood.
    """

    if here is None or there is None:
        return False
    return (
        one.renderer._walking_bird and other.renderer._walking_bird
        and one.facing in ("left", "right") and one.facing == other.facing
        and here.stage.place == there.stage.place and here.stage.light == there.stage.light
        and here.painted == there.painted
        and _set_pieces_only(here) and _set_pieces_only(there)
        and not _differ(here.backdrop.at(0.0), there.backdrop.at(0.0))
    )


def _set_pieces_only(setting: Setting) -> bool:
    return all(thing.origin is not None for thing in setting.things)


def _homes_of(
    run: Sequence[Setting], goer: tuple[tuple[int, int], float] | None = None,
) -> tuple[Placed, ...] | None:
    """The things of scenes that show only a home and food, as they stand through all of them:
    every home once, large and at the same place; the food is served later, where it is eaten
    (``_served``). Nothing when the scenes show other things, or none. ``goer`` is the size of
    the subject that goes in and the share of its height it can crouch by: a home is made as
    large as its door needs for it, as far as the frame lets it (``home_placed``).
    """

    listed = [thing for scene in run for thing in scene.things]
    if not listed or any(thing.origin is None for thing in listed):
        return None
    first = run[0]
    homes: dict[str, Placed] = {}
    for thing in listed:
        origin = thing.origin
        if origin is None or kind_of(thing.name) != "home" or thing.name in homes:
            continue
        art, corner, doorway = home_placed(
            origin.picture, origin.way_in, first.size, first.backdrop.ground_y,
            not first.mirrored, goer,
        )
        if first.stage.light != "day":
            art = graded(art, first.stage.light)
        homes[thing.name] = Placed(thing.name, art, corner, origin=origin, doorway=doorway)
    return tuple(homes.values())


def _clear_of_homes(art: Image.Image, corner: tuple[int, int], setting: Setting) -> tuple[int, int]:
    """A helping does not lie on a home's foot or ramp: it moves along the ground, away from the
    home, until it is clear of it (the subject is kept clear of the home before it pecks, so
    the beak is still over it).
    """

    drawn = art.getchannel("A").getbbox() or (0, 0, art.width, art.height)
    left, right = corner[0] + drawn[0], corner[0] + drawn[2]
    for thing in setting.things:
        if kind_of(thing.name) != "home":
            continue
        box = thing.picture.getchannel("A").getbbox()
        if box is None:
            continue
        near, far = thing.corner[0] + box[0], thing.corner[0] + box[2]
        if right + _FOOD_FROM_HOME <= near or left - _FOOD_FROM_HOME >= far:
            continue
        if (left + right) / 2 >= (near + far) / 2:
            shift = far + _FOOD_FROM_HOME - left
        else:
            shift = near - _FOOD_FROM_HOME - right
        corner = (corner[0] + shift, corner[1])
        left, right = left + shift, right + shift
    return corner


def _peck_moments(setting: Setting) -> list[float]:
    """When the beak is down in this scene: once for every peck the words tell."""

    for name in ("strike", "peck"):
        moments = [(start + end) / 2 for start, end, told in setting.gestures if told == name]
        if moments:
            return moments
    return []


def _with_pecks(
    renderer: LayerRenderer, gestures: tuple[Gesture, ...], beats: Sequence[Beat],
    duration_ms: int | None,
) -> tuple[Gesture, ...]:
    """The gestures the words tell, and for a bird on its two legs one peck more for every
    "mổ" it is told.
    """

    if gestures and renderer._walking_bird and duration_ms:
        return tuple(sorted((*gestures, *strike_spans(beats, duration_ms))))
    return gestures


def _with_call(
    renderer: LayerRenderer, sounds: tuple[tuple[int, int], ...], beats: Sequence[Beat],
    duration_ms: int,
) -> tuple[tuple[int, int], ...]:
    """When the mouth opens; a bird on its two legs also opens its beak with each note of its
    call ("ò ó o") when the voice says it.
    """

    if renderer._walking_bird:
        return tuple(sorted((*sounds, *said_spans(beats, duration_ms, ("ò", "ó", "o")))))
    return sounds


def _walking_bird(
    art: SubjectArt, subject: Image.Image, chosen: Sequence[PartMask],
    offered: Sequence[list[PartMask]], facing: str,
) -> list[PartMask] | None:
    """The cut with which a bird seen from the side can walk on its own two legs: a cut of a
    model that has them, else the chosen one with the legs traced here from the outline.
    """

    tries = [list(chosen), *(list(masks) for masks in offered)]
    traced = bird_legs(art)
    if traced:
        tries.append([*(part for part in chosen if part.concept != "leg"), *traced])
    for masks in tries:
        if sum(part.concept == "leg" for part in masks) == 2 and build_bending_rig(
            subject, BIRD_WALK, masks, art.paper, facing,
        )[1] == "ok":
            return masks
    return None


def _served(
    self: LayersSceneRenderer, jobs: list[SceneRenderJob],
    staged: list[tuple[LayerRenderer, LayerScene, Setting | None]],
    told: Sequence[Setting | None], held: Sequence[bool],
) -> None:
    """In scenes held among a home and food: serve the food where the subject pecks, one
    helping at each stand, less of it after every peck; and let a subject whose story ends
    with its way home go into the home.
    """

    start = 0
    while start < len(held):
        end = start
        while end < len(held) and held[end]:
            end += 1
        scenes = range(start, end + 1)
        first = staged[start][2]
        run = [told[i] for i in scenes]
        if (end > start and first is not None and all(s is not None for s in run)
                and _homes_of([s for s in run if s is not None]) is not None):
            self._serve_run(jobs, staged, run, scenes)
        start = end + 1


def _serve_run(
    self: LayersSceneRenderer, jobs: list[SceneRenderJob],
    staged: list[tuple[LayerRenderer, LayerScene, Setting | None]],
    told: Sequence[Setting | None], scenes: range,
) -> None:
    # The engine imports this module: its reader of a job's layers is imported here.
    from sketch2life.infrastructure.story_video.layers.scene.engine import _assets_of

    food = next(
        (thing for scene in told if scene is not None for thing in scene.things
         if kind_of(thing.name) == "food" and thing.origin is not None), None,
    )
    # Every peck: its scene, its moment, where the beak comes down and where the feet are.
    pecks: list[tuple[int, float, tuple[float, float], float | None]] = []
    for i in scenes if food is not None else ():
        renderer, scene, setting = staged[i]
        assert setting is not None
        moments = _peck_moments(setting)
        if not moments:
            continue
        ready, _count = renderer._ready(scene, setting)
        for ms in moments:
            layer, x, y, _corner = renderer._pose(ready, ms, renderer.report.motion_scale)
            tip = beak_tip(layer, (x, y), setting.mirrored)
            if tip is not None:
                pecks.append((i, ms, tip, front_foot(layer, (x, y), setting.mirrored)))
    width = staged[scenes[0]][0].size[0]
    stands: list[list[tuple[int, float, tuple[float, float], float | None]]] = []
    for peck in pecks:
        if stands and abs(peck[2][0] - stands[-1][0][2][0]) < 0.06 * width:
            stands[-1].append(peck)
        else:
            stands.append([peck])
    extra: dict[int, list[Placed]] = {i: [] for i in scenes}
    for stand in stands:
        assert food is not None and food.origin is not None
        setting = staged[stand[0][0]][2]
        assert setting is not None
        tip = (
            sum(peck[2][0] for peck in stand) / len(stand),
            min(peck[2][1] for peck in stand),
        )
        feet = [peck[3] for peck in stand if peck[3] is not None]
        foot = min(feet, key=lambda at: abs(at - tip[0])) if feet else None
        art, corner = helping(
            food.origin.picture, tip, foot, setting.size, setting.backdrop.ground_y,
            setting.mirrored,
        )
        corner = _clear_of_homes(art, corner, setting)
        if setting.stage.light != "day":
            art = graded(art, setting.stage.light)
        left = shares_left(len(stand))
        eaten = 0
        # What is left of it is not in the way of a bird that walks on after the last peck:
        # it is eaten by then, and the bird does not cross it with its feet hidden.
        last_peck = max(peck[0] for peck in pecks)
        for i in scenes:
            after = staged[i][2]
            if i > last_peck and after is not None and after.stage.action in (
                "cross", "leave", "enter",
            ):
                continue
            here = [(-1.0, left[eaten])]
            for scene_index, ms, _tip, _foot in stand:
                if scene_index == i:
                    eaten += 1
                    here.append((ms, left[eaten]))
            extra[i].append(Placed(
                food.name, art, corner, front=True, origin=food.origin, eaten=tuple(here),
            ))
    if food is not None and not stands:
        for i in scenes:
            extra[i].append(food)  # nothing pecks at it: it lies where it was put
    last = scenes[-1]
    for i in scenes:
        assets = _assets_of(jobs[i])
        setting = staged[i][2]
        assert setting is not None and assets.shared is not None
        words = next((w for w in jobs[i].words if w.index == jobs[i].scene.index), None)
        goes_home = bool(
            i == last and jobs[i].scene.index == jobs[i].scene_count
            and words is not None and departs(words.narration)
            and setting.stage.action in ("cross", "leave")
            and any(thing.doorway is not None for thing in assets.shared.things)
        )
        if not extra[i] and not goes_home:
            continue
        jobs[i] = replace(jobs[i], layers=replace(
            assets, goes_home=goes_home,
            shared=replace(assets.shared, things=(*assets.shared.things, *extra[i])),
        ))
        staged[i] = self._staged(jobs[i])
