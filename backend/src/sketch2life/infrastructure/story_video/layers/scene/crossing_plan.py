"""Planning the crossings between the scenes of a story: who walks over each cut."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from typing import TYPE_CHECKING, Any, Final

from sketch2life.application.video_pipeline.ports import SceneRenderJob
from sketch2life.domain.layer_stage import departs
from sketch2life.infrastructure.story_video.layers.core.water import _water_band_level
from sketch2life.infrastructure.story_video.layers.families import rig_motion
from sketch2life.infrastructure.story_video.layers.families.bird.staging import _rests
from sketch2life.infrastructure.story_video.layers.families.poultry.staging import _bird_stays
from sketch2life.infrastructure.story_video.layers.families.quadruped.staging import _walks_on
from sketch2life.infrastructure.story_video.layers.scene.shared_views import (
    _held_views,
    _thing_names,
    shared_views,
)
from sketch2life.infrastructure.story_video.layers.scene.staging_shared import _differ
from sketch2life.infrastructure.story_video.layers.scene.swim_way import swim_ways
from sketch2life.infrastructure.story_video.layers.scene.transitions import FLAT_SHARE, SceneEdge

if TYPE_CHECKING:
    from PIL import Image

    from sketch2life.domain.layer_scene import LayerScene
    from sketch2life.infrastructure.story_video.layers.core.setting import Setting
    from sketch2life.infrastructure.story_video.layers.core.water_world import SwimWay
    from sketch2life.infrastructure.story_video.layers.scene.engine import (
        LayerAssets,
        LayersSceneRenderer,
    )
    from sketch2life.infrastructure.story_video.layers.scene.renderer import LayerRenderer

_TRAVELLERS: Final = ("legs", "wheels", "person", "wings", "swim", "boat")
# Whoever walks on foot over a cut walks out of the picture it is in, which stays still, and
# then in at the edge of the next one: the scenery never slides by under its feet.
_ON_FOOT: Final = ("legs", "person")
_SAME_SIZE: Final = 0.03  # of its height: no more of a change in size is taken for none


def _span(prop: Image.Image) -> tuple[int, int]:
    """Between which columns a thing's picture is drawn."""

    box = prop.getchannel("A").getbbox() or (0, 0, prop.width, prop.height)
    return box[0], box[2]


def _height(prop: Image.Image) -> int:
    """How tall a thing's picture is drawn."""

    box = prop.getchannel("A").getbbox() or (0, 0, prop.width, prop.height)
    return box[3] - box[1]


def _plain(setting: Setting) -> frozenset[str]:
    """The things that only stand on the ground of a picture (not the sky's, not food, not
    what is carried).
    """

    return frozenset(
        thing.name for thing in setting.things
        if thing.eaten is None and not thing.carried and not thing.picked
        and thing.emerges is None and thing.name not in ("cloud", "rainbow", "raindrops")
    )


def _same_size(
    one: tuple[LayerRenderer, LayerScene, Setting | None],
    other: tuple[LayerRenderer, LayerScene, Setting | None],
) -> bool:
    """Whether the subject is drawn as tall, and looking the same way, where one scene ends
    as where the next begins.
    """

    if one[2] is None or other[2] is None or one[2].mirrored != other[2].mirrored:
        return False
    here = one[0].scene_edge(one[1], one[2], end=True).size[1]
    there = other[0].scene_edge(other[1], other[2], end=False).size[1]
    return abs(here - there) <= _SAME_SIZE * max(here, there)


def _waits_on(
    one: LayerAssets, other: LayerAssets,
    here: tuple[LayerRenderer, LayerScene, Setting | None],
    there: tuple[LayerRenderer, LayerScene, Setting | None],
) -> bool:
    """Whether wheels end one scene waiting at a thing that lies across their way, and the
    next scene is in the same place and light: they are then still there when it begins.
    """

    if here[2] is None or there[2] is None:
        return False
    return (
        one.family == other.family == "wheels"
        and one.facing in ("left", "right") and one.facing == other.facing
        and here[0]._rig is not None and there[0]._rig is not None
        and here[2].stage.place == there[2].stage.place
        and here[2].stage.light == there[2].stage.light
        and here[2].painted == there[2].painted
        and not _differ(here[2].backdrop.at(0.0), there[2].backdrop.at(0.0))
        and here[0]._blocked_ahead(here[2])
    )


def _rolls_on(family: str | None, here: Setting | None, there: Setting | None, posed: bool) -> bool:
    """Whether a vehicle posed by its own joints goes on in the picture from one scene to the
    next in the same place, instead of leaving by one edge and coming back by the other."""

    return (
        family == "wheels" and posed and here is not None and there is not None
        and here.stage.place == there.stage.place
    )


def _prepare_crossings(
    self: LayersSceneRenderer, jobs: Sequence[SceneRenderJob],
) -> list[SceneRenderJob]:
    """Plan cuts together before jobs are sent to separate processes."""
    # lazy: the engine imports this module
    from sketch2life.infrastructure.story_video.layers.scene.engine import _assets_of
    staged = [self._staged(job) for job in jobs]
    # Scenes that follow each other in one place while a butterfly rests keep one view.
    same = [
        jobs[i + 1].scene.index == jobs[i].scene.index + 1
        and (here := staged[i][2]) is not None and (there := staged[i + 1][2]) is not None
        and here.stage.place == there.stage.place
        and _rests(_assets_of(jobs[i]), here, end=True)
        and _rests(_assets_of(jobs[i + 1]), there, end=False)
        for i in range(len(jobs) - 1)
    ]
    views = shared_views([setting for _, _, setting in staged], same)
    jobs = [
        job if view is None else replace(job, layers=replace(_assets_of(job), shared=view))
        for job, view in zip(jobs, views, strict=True)
    ]
    staged = [
        item if view is None else self._staged(job)
        for item, job, view in zip(staged, jobs, views, strict=True)
    ]
    # A four-legged walker stays in the picture from scene to scene in one place. Among
    # the same things nothing changes at the cut: it goes on from where it stood.
    walker = [
        jobs[i + 1].scene.index == jobs[i].scene.index + 1 and views[i] is None
        and views[i + 1] is None
        and _walks_on(_assets_of(jobs[i]), _assets_of(jobs[i + 1]), staged[i][2],
                      staged[i + 1][2])
        for i in range(len(jobs) - 1)
    ]
    # Wheels wait at a thing lying across their way. In one place they are still there when
    # the next scene begins: nothing jumps at the cut.
    waiter = [
        jobs[i + 1].scene.index == jobs[i].scene.index + 1 and views[i] is None
        and views[i + 1] is None
        and _waits_on(_assets_of(jobs[i]), _assets_of(jobs[i + 1]), staged[i], staged[i + 1])
        for i in range(len(jobs) - 1)
    ]
    # A person walks on too, on its two legs, to whatever place comes next: the picture goes
    # by and nothing blends, so a place is never seen twice over itself and nobody dashes out.
    # Drawn at another size in the next scene, it cannot stay in the picture through the cut.
    strider = [
        jobs[i + 1].scene.index == jobs[i].scene.index + 1 and views[i] is None
        and views[i + 1] is None
        and staged[i][2] is not None and staged[i + 1][2] is not None
        and _assets_of(jobs[i]).family == _assets_of(jobs[i + 1]).family == "person"
        and staged[i][0]._rig is not None and staged[i + 1][0]._rig is not None
        and _same_size(staged[i], staged[i + 1])
        for i in range(len(jobs) - 1)
    ]
    # A person that stays in one place among the same things is not walked out of it and in
    # again: the place is not seen twice side by side and whoever stands with it stays with it.
    stayer = [
        strider[i] and (here := staged[i][2]) is not None
        and (there := staged[i + 1][2]) is not None and here.stage.place == there.stage.place
        for i in range(len(jobs) - 1)
    ]
    # To another place it does not walk on through the picture either: two places side by side
    # with it astride the line between them is one picture cut in two. It stands where it has
    # come to while the one place gives way to the other, and goes on from there.
    moved = [
        strider[i] and not stayer[i] and (here := staged[i][2]) is not None
        and (there := staged[i + 1][2]) is not None and here.stage.place != there.stage.place
        for i in range(len(jobs) - 1)
    ]
    # A bird on its two legs is not hurried out of one picture and into the next either: no
    # stride of its short legs keeps up with that. It stands while the place changes round it.
    for i in range(len(jobs) - 1):
        here, there = staged[i][2], staged[i + 1][2]
        if (jobs[i + 1].scene.index == jobs[i].scene.index + 1 and views[i] is None
                and views[i + 1] is None and here is not None and there is not None
                and _assets_of(jobs[i]).family == _assets_of(jobs[i + 1]).family == "legs"
                and staged[i][0]._walking_bird and staged[i + 1][0]._walking_bird
                and (here.plate or here.stage.place) != (there.plate or there.stage.place)
                and _same_size(staged[i], staged[i + 1])):
            moved[i] = True
    held = [
        ((walker[i] or waiter[i] or stayer[i]) and bool(_thing_names(staged[i][2]))
         and _thing_names(staged[i][2]) == _thing_names(staged[i + 1][2]))
        or (jobs[i + 1].scene.index == jobs[i].scene.index + 1 and views[i] is None
            and views[i + 1] is None
            and _bird_stays(_assets_of(jobs[i]), _assets_of(jobs[i + 1]), staged[i][2],
                            staged[i + 1][2]))
        for i in range(len(jobs) - 1)
    ]
    told = [setting for _, _, setting in staged]
    goer = None
    if jobs:
        shown = _assets_of(jobs[0]).renderer
        goer = (shown.subject_size, shown.crouch_share())
    kept = _held_views(told, held, goer, bird=bool(jobs) and shown._walking_bird)
    shared = [_assets_of(job).shared for job in jobs]
    self._chained(jobs, staged, kept, held, shared)
    self._served(jobs, staged, told, held)
    if any(thing.eaten is not None for job in jobs
           for thing in (_assets_of(job).shared.things if _assets_of(job).shared else ())):
        # Where it stops walking keeps clear of the food served (``_clear_of_food``): the
        # scenes go on from there, and the food is served anew where it then pecks.
        self._chained(jobs, staged, kept, held, shared, served=True)
        self._chained(jobs, staged, kept, held, shared, again=True)
        self._served(jobs, staged, told, held)
    for i in range(len(jobs) - 1):
        here = staged[i][2]
        if (waiter[i] or moved[i]) and not held[i] and here is not None:
            # Among other things (the way is clear now) it sets off from where it waited.
            stood = staged[i][0].end_position(staged[i][1], here)
            jobs[i + 1] = replace(jobs[i + 1], layers=replace(
                _assets_of(jobs[i + 1]), start_at=stood,
            ))
            staged[i + 1] = self._staged(jobs[i + 1])
    # A vehicle in one place stays in the picture across the cut: the next scene sets off from
    # where this one stopped. (A vehicle the old rig rolls, the car, keeps its old cuts.)
    rolling = [
        jobs[i + 1].scene.index == jobs[i].scene.index + 1 and not held[i]
        and _rolls_on(_assets_of(jobs[i]).family, staged[i][2], staged[i + 1][2],
                      rig_motion.drives(staged[i][0]))
        for i in range(len(jobs) - 1)
    ]
    for i in range(len(jobs) - 1):
        here = staged[i][2]
        if rolling[i] and not waiter[i] and not moved[i] and here is not None:
            stood = staged[i][0].end_position(staged[i][1], here)
            jobs[i + 1] = replace(jobs[i + 1], layers=replace(
                _assets_of(jobs[i + 1]), start_at=stood,
            ))
            staged[i + 1] = self._staged(jobs[i + 1])
    for i in range(len(jobs) - 1):  # a plane still in the air flies on from where it is
        here, there = staged[i][2], staged[i + 1][2]
        if (here is not None and there is not None and staged[i][0].taxis
                and jobs[i + 1].scene.index == jobs[i].scene.index + 1
                and staged[i][0].flies_at(staged[i][1], here, end=True)
                and staged[i + 1][0].flies_at(staged[i + 1][1], there, end=False)):
            jobs[i + 1] = replace(jobs[i + 1], layers=replace(
                _assets_of(jobs[i + 1]), start_at=staged[i][0].end_position(staged[i][1], here),
            ))
            staged[i + 1] = self._staged(jobs[i + 1])
    # A person who stays at one place is not sent out by one edge and back in by the other:
    # over the same scenery that reads as a jump. The next scene sets off where it stood.
    settled = [
        jobs[i + 1].scene.index == jobs[i].scene.index + 1 and not held[i]
        and _assets_of(jobs[i]).family == _assets_of(jobs[i + 1]).family == "person"
        and (here := staged[i][2]) is not None and (there := staged[i + 1][2]) is not None
        and here.stage.place == there.stage.place
        and not _differ(here.backdrop.at(0), there.backdrop.at(0))
        for i in range(len(jobs) - 1)
    ]
    for i in range(len(jobs) - 1):
        here = staged[i][2]
        if settled[i] and not waiter[i] and not moved[i] and here is not None:
            stood = staged[i][0].end_position(staged[i][1], here)
            jobs[i + 1] = replace(jobs[i + 1], layers=replace(
                _assets_of(jobs[i + 1]), start_at=stood,
            ))
            staged[i + 1] = self._staged(jobs[i + 1])
    cuts = []
    for i in range(len(jobs) - 1):
        a, b = staged[i], staged[i + 1]
        aa, bb = _assets_of(jobs[i]), _assets_of(jobs[i + 1])
        cuts.append(bool(
            not held[i] and not moved[i] and not rolling[i] and not settled[i] and
            jobs[i + 1].scene.index == jobs[i].scene.index + 1
            and a[2] is not None and b[2] is not None
            and aa.family in _TRAVELLERS and aa.family == bb.family
            and not a[0]._tracks_subject
            and ((aa.facing in ("left", "right") and aa.facing == bb.facing) or strider[i])
            and (
                (aa.family == "boat" and _water_band_level(a[2].backdrop) is not None
                 and _water_band_level(b[2].backdrop) is not None)
                or (aa.family != "boat" and aa.renderer._rig is not None
                    and bb.renderer._rig is not None)
            )
        ))
    # A middle scene needs enough room for both walks and all its facts.
    for i, (renderer, scene, setting) in enumerate(staged):
        enter = i > 0 and cuts[i - 1]
        leave = i < len(cuts) and cuts[i]
        if not (enter or leave):
            continue
        renderer._ready(scene, setting, enter=enter, leave=leave)
        if enter and renderer._entry is None:
            cuts[i - 1] = False
        if leave and renderer._exit is None:
            cuts[i] = False
    # A walker whose story ends with a goodbye or a way home walks out of the last picture.
    departing = False
    final = staged[-1][2] if staged else None
    if final is not None:
        renderer, scene, setting = staged[-1][0], staged[-1][1], final
        assets = _assets_of(jobs[-1])
        told = next((w for w in jobs[-1].words if w.index == jobs[-1].scene.index), None)
        if (
            jobs[-1].scene.index == jobs[-1].scene_count and told is not None
            and assets.family == "legs" and assets.facing in ("left", "right")
            and renderer._rig is not None and not setting.gestures
            and setting.stage.action in ("cross", "leave") and departs(told.narration)
        ):
            enter = len(cuts) > 0 and cuts[-1]
            renderer._ready(scene, setting, enter=enter, leave=True)
            departing = renderer._exit is not None and (
                not enter or renderer._entry is not None
            )
    pushes: list[tuple[SceneEdge, SceneEdge] | None] = [None] * len(cuts)
    for i in range(len(cuts)):
        a, b = staged[i], staged[i + 1]
        if (a[2] is None or b[2] is None or held[i]
                or jobs[i + 1].scene.index != jobs[i].scene.index + 1):
            continue
        if a[0]._tracks_subject:
            # Follow the subject across the cut. A changed place dissolves behind it.
            # The plane carries its own transition from the runway to the sky.
            if a[0].taxis or not _differ(a[2].backdrop.at(0), b[2].backdrop.at(0)):
                continue
            if a[0]._family in ("person", "legs"):
                # A walker followed into another place gets a clean cut: two places sliding
                # side by side read as a broken picture.
                continue
            # Another place: a short dissolve with the subject held where it stands (never a
            # strip of the next plate sliding in beside the old one).
            old = a[0].scene_edge(a[1], a[2], end=True, start_ms=jobs[i].scene.start_ms)
            new = b[0].scene_edge(b[1], b[2], end=False, start_ms=jobs[i + 1].scene.start_ms)
            old = replace(old, resting=True, joined=False, direction=0, wipe=True)
            new = replace(new, centre=old.centre, resting=True, joined=False, direction=0,
                          wipe=True)
            pushes[i] = old, new
            continue
        if _assets_of(jobs[i]).family in _ON_FOOT and (
            cuts[i] or _differ(a[2].backdrop.at(0), b[2].backdrop.at(0))
        ):
            # A walker leaves one still picture by its edge and comes into the next by its
            # edge: a clean cut, never the scenery going by or two places side by side.
            continue
        # Reserve room for all crossings and pushes on both sides of a scene.
        eligible = True
        for j in (i, i + 1):
            renderer, scene, setting = staged[j]
            enter = j > 0 and (cuts[j - 1] or pushes[j - 1] is not None or j - 1 == i)
            leave = j < len(cuts) and (cuts[j] or j == i)
            renderer._ready(scene, setting, enter=enter, leave=leave)
            if (enter and not renderer._entry_end) or (leave and renderer._exit_start is None):
                eligible = False
        flyer = (
            _assets_of(jobs[i]).family == _assets_of(jobs[i + 1]).family == "wings"
            and not a[0]._bird and not b[0]._bird
            and a[2].stage.place == b[2].stage.place
            and a[2].stage.action != "leave" and b[2].stage.action != "enter"
        )
        if eligible or flyer:
            # Propagate the actual incoming anchor through a chain of short holds.
            if flyer and i and (incoming := pushes[i - 1]) is not None:
                a[0]._pushes = (incoming[0], None)
            old = a[0].scene_edge(a[1], a[2], end=True)
            new = b[0].scene_edge(b[1], b[2], end=False)
            # A traveller leaves by an edge and comes in by the other, the same way on both
            # sides of the cut; one that walks across (``cuts``) or stands keeps the blend.
            family, facing, way = _assets_of(jobs[i]).family, _assets_of(jobs[i]).facing, 0
            if family in _TRAVELLERS and not cuts[i]:
                way = 1 if new.centre[0] <= old.centre[0] else -1
                if facing in ("left", "right"):
                    way = -1 if facing == "left" else 1
            if (family == "wheels" and a[0]._blocked_ahead(a[2])) or moved[i]:
                way = 0  # it waits where it stands while the pictures blend
            if rolling[i] or settled[i]:
                # It stays where it stopped while the pictures of its one place blend.
                way = 0
                one = a[2].stage.light == b[2].stage.light
                old = replace(old, resting=True, joined=one)
                new = replace(new, centre=old.centre, resting=True, joined=one)
            if flyer or (
                _rests(_assets_of(jobs[i]), a[2], end=True)
                and _rests(_assets_of(jobs[i + 1]), b[2], end=False)
            ):
                # Keep one anchor while the light changes or the next flight starts.
                way = 0
                # In the same place and light nothing blends: only the butterfly moves.
                one = (flyer or same[i]) and a[2].stage.light == b[2].stage.light
                pan = 0
                if flyer and one and not same[i] and _differ(old.scenery, new.scenery):
                    # Another view of the place: it slides in from where the flyer is going.
                    began = a[0].scene_edge(a[1], a[2], end=False).centre[0]
                    gone = old.centre[0] - began
                    if abs(gone) < 0.02 * old.scenery.width:
                        gone = -1 if facing == "left" else 1
                    pan = 1 if gone > 0 else -1
                old = replace(old, resting=True, joined=one, pan=pan)
                new = replace(new, centre=old.centre, resting=True, joined=one, pan=pan)
            if (walker[i] or strider[i]) and cuts[i]:
                # The picture goes by while it walks on: nothing blends.
                old, new = replace(old, joined=True), replace(new, joined=True)
            if strider[i] and cuts[i]:
                # A thing both pictures show goes over as one thing (``_carried_over``); every
                # other thing stays in its picture and goes with it, whole.
                both = _plain(a[2]) & _plain(b[2])
                lying = a[0].scene_edge(a[1], a[2], end=True, without=_plain(a[2])).spots
                going = -1 if a[2].mirrored else 1
                # Only a thing that lies flat is stepped round; one that stands stays in its
                # picture and goes by behind the walker, which it never hides.
                tall = a[0]._subject.height
                ahead = frozenset(
                    name for name, (prop, at) in lying.items()
                    if name not in both and _height(prop) < FLAT_SHARE * tall and going * (
                        at[0] + _span(prop)[0 if going > 0 else 1] - old.centre[0]
                    ) > 0
                )
                if both:
                    bare = a[0].scene_edge(a[1], a[2], end=True, without=both)
                    old = replace(old, scenery=bare.scenery, spots=bare.spots)
                if ahead:
                    # It stays in its picture; where it lies tells the walker how to step
                    # round it.
                    old = replace(
                        old, spots={**old.spots, **{name: lying[name] for name in ahead}},
                    )
                if both:
                    bare = b[0].scene_edge(b[1], b[2], end=False, without=both)
                    new = replace(new, scenery=bare.scenery, spots=bare.spots)
                # Two views of one painted place meet on a line; two places fade over a strip.
                apart = _differ(a[2].backdrop.at(0.0), b[2].backdrop.at(0.0))
                old = replace(old, soft=apart, kept=both, ahead=ahead)
                new = replace(new, soft=apart, kept=both, ahead=ahead)
            if old.rain and not new.rain and not old.joined:
                # The next scene blends from this picture: the rain has stopped in it by then.
                dry = a[0].scene_edge(a[1], a[2], end=True, dry=True)
                old = replace(old, scenery=dry.scenery, rain=False)
            if _differ(a[2].backdrop.at(0.0), b[2].backdrop.at(0.0)):
                # Two different places: a short dissolve with the subject held where it stands,
                # never plates side by side.
                old = replace(old, resting=True, joined=False, wipe=True)
                new = replace(new, centre=old.centre, resting=True, joined=False, wipe=True)
                way = 0
            pushes[i] = (replace(old, direction=way), replace(new, direction=way))
    crossings = [
        (i > 0 and cuts[i - 1],
         (i < len(cuts) and cuts[i]) or (departing and i == len(jobs) - 1))
        for i in range(len(jobs))
    ]
    # A four-legged walker whose story begins with it coming in walks into the first picture
    # by its edge, instead of fading in where it stands.
    if staged and staged[0][2] is not None and not crossings[0][0]:
        renderer, scene, setting = staged[0]
        first = _assets_of(jobs[0])
        if (
            first.card is None and first.family == "legs" and first.facing in ("left", "right")
            and renderer._rig is not None and setting.stage.action in ("enter", "cross")
            and not setting.gestures
        ):
            renderer._pushes = (None, pushes[0][0] if pushes and pushes[0] else None)
            renderer._ready(scene, setting, enter=True, leave=crossings[0][1])
            if renderer._entry is not None:
                crossings[0] = (True, crossings[0][1])
    for i in range(len(cuts)):
        edges = pushes[i]
        if edges is None or not ((walker[i] or strider[i]) and cuts[i]):
            continue
        # How long each side of the cut gives to the walk, with every window as it is drawn.
        for j in (i, i + 1):
            renderer, scene, setting = staged[j]
            renderer._pushes = (
                prev[0] if j > 0 and (prev := pushes[j - 1]) else None,
                following[1] if j < len(pushes) and (following := pushes[j]) else None,
            )
            renderer._ready(scene, setting, enter=crossings[j][0], leave=crossings[j][1])
        left, entered = staged[i][0]._exit_start, staged[i + 1][0]._entry_end
        if left is None or not entered:
            continue
        span = (staged[i][0]._last_ms(staged[i][1]) - left, entered)
        pushes[i] = (
            replace(edges[0], ground=True, span=span),
            replace(edges[1], ground=True, span=span),
        )
    ways: list[SwimWay | None] = [None] * len(jobs)
    if jobs and all(_assets_of(job).family == "swim" for job in jobs):
        for job, (renderer, scene, setting) in zip(jobs, staged, strict=True):
            renderer._ready(scene, setting, start_ms=job.scene.start_ms)
        ways = swim_ways(staged)
    # What a journey's scene shows lying or standing there, for the next one that stays there.
    things_there: list[tuple[Any, ...]] = [
        () if (place := getattr(renderer.ride, "setting", None)) is None else tuple(place.things)
        for renderer, _, _ in staged
    ]
    return [replace(job, layers=replace(
        _assets_of(job), crossings=crossings[i], swim=ways[i],
        stood=things_there[i - 1] if i > 0 else (),
        fresh=(_thing_names(staged[i][2]) - _thing_names(staged[i - 1][2])
               if i > 0 and staged[i - 1][2] is not None else frozenset()),
        pushes=(prev[0] if i > 0 and (prev := pushes[i - 1]) else None,
                following[1] if i < len(pushes) and (following := pushes[i]) else None),
    )) for i, job in enumerate(jobs)]
