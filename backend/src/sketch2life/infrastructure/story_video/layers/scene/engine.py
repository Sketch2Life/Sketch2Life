"""The ``layers`` video engine behind the pipeline's ports (FEAT-099 P5).

Preparation finds the child's subject in the drawing, asks where its parts are (when a reader and a
cutter are given) and chooses its place; this happens once per drawing. Rendering plans each scene
from the facts spoken in it, sets it where the script's words say and draws it on the CPU. A model
that cannot answer only means that the subject moves as a whole.
"""

from __future__ import annotations

import copy
import logging
import multiprocessing
import os
import pickle
import re
import threading
import time
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from concurrent.futures.process import BrokenProcessPool
from dataclasses import dataclass, replace
from functools import partial
from pathlib import Path
from typing import Any, Final

from PIL import Image, ImageOps

from sketch2life.application.video_pipeline.age_profile import FPS, MAX_SCENES
from sketch2life.application.video_pipeline.ports import (
    AssetVerdict,
    ComposedAsset,
    PreparedScene,
    SceneClip,
    ScenePrepJob,
    SceneRenderJob,
    VideoPipelineError,
)
from sketch2life.domain.layer_rig import PART_CONCEPTS
from sketch2life.domain.layer_scene import Beat, LayerScene, Subject, plan_scene
from sketch2life.domain.layer_stage import (
    _BACKDROP_OF,
    SceneWords,
    Stage,
    light_of,
    plan_stages,
    things_named,
)
from sketch2life.domain.safety_receipt import PictureDecision
from sketch2life.infrastructure.story_video.ffmpeg_assembler import encode_text_free_pair_clip
from sketch2life.infrastructure.story_video.layers.core import living
from sketch2life.infrastructure.story_video.layers.core.art import (
    SubjectArt,
)
from sketch2life.infrastructure.story_video.layers.core.backdrop import Picture, painted_backdrop
from sketch2life.infrastructure.story_video.layers.core.daylight import daylight_of
from sketch2life.infrastructure.story_video.layers.core.encoder import encode_mp4
from sketch2life.infrastructure.story_video.layers.core.goals import said
from sketch2life.infrastructure.story_video.layers.core.house_fire import on_the_house
from sketch2life.infrastructure.story_video.layers.core.painted import (
    PictureStudio,
    ScenePictures,
    told_things,
)
from sketch2life.infrastructure.story_video.layers.core.parts import (
    PartMask,
)
from sketch2life.infrastructure.story_video.layers.core.picture_library import (
    PictureLibrary,
    current_subject,
    needs_report,
    reading_as,
    subject_folder,
)
from sketch2life.infrastructure.story_video.layers.core.safety_grid import (
    AssetTile,
    backdrop_tile,
    check_asset_grid,
    picture_tile,
)
from sketch2life.infrastructure.story_video.layers.core.setting import (
    CAMERA,
    GRADED_LIGHTS,
    Placed,
    Setting,
    evening_sky,
    graded,
    is_toy,
    kept_in_view,
    laid_out_width,
    setting_for,
)
from sketch2life.infrastructure.story_video.layers.core.water_world import SwimWay
from sketch2life.infrastructure.story_video.layers.families import rig_motion
from sketch2life.infrastructure.story_video.layers.families.person import bend as person_bend
from sketch2life.infrastructure.story_video.layers.families.plant.parts import (
    plant_beats,
)
from sketch2life.infrastructure.story_video.layers.families.poultry import (
    staging as staging_poultry,
)
from sketch2life.infrastructure.story_video.layers.families.poultry.staging import (
    _with_call,
    _with_pecks,
)
from sketch2life.infrastructure.story_video.layers.families.quadruped.trunk import (
    trunk_spans,
)
from sketch2life.infrastructure.story_video.layers.families.vehicle import bell
from sketch2life.infrastructure.story_video.layers.families.vehicle.airplane import (
    APRON,
    parks_at,
    plane_stage,
    stands_parked,
)
from sketch2life.infrastructure.story_video.layers.families.vehicle.mover import VehicleMover
from sketch2life.infrastructure.story_video.layers.families.vehicle.story import (
    VehicleRide,
)
from sketch2life.infrastructure.story_video.layers.families.vehicle.tracks import beyond_tracks
from sketch2life.infrastructure.story_video.layers.families.vehicle.vessel import (
    boarding_of,
    cargo_of,
)
from sketch2life.infrastructure.story_video.layers.families.walker import company as walker_company
from sketch2life.infrastructure.story_video.layers.families.walker.journey import (
    OWN_VIEWS,
    WALKER_PLACES,
    WalkStory,
    job_way,
    own_views,
)
from sketch2life.infrastructure.story_video.layers.scene import crossing_plan as engine_crossings
from sketch2life.infrastructure.story_video.layers.scene import making as engine_making
from sketch2life.infrastructure.story_video.layers.scene import stagecraft, told_sounds
from sketch2life.infrastructure.story_video.layers.scene.carrying import (
    carried,
)
from sketch2life.infrastructure.story_video.layers.scene.crossing_plan import _TRAVELLERS
from sketch2life.infrastructure.story_video.layers.scene.dressing import (
    _carrying,
    _is_raindrops,
    _narrated_props,
    _revealed,
    _with_goal,
    _with_green_leaves,
)
from sketch2life.infrastructure.story_video.layers.scene.gestures import (
    carried_on,
    closing_act,
    done_by_hand,
    gesture_spans,
    gestures_of,
    held_spans,
    hose_taken,
    sound_spans,
    sprayed_on,
    vase_kept,
    vase_scene,
)
from sketch2life.infrastructure.story_video.layers.scene.renderer import LayerRenderer, RenderReport
from sketch2life.infrastructure.story_video.layers.scene.ride_sound import air_of, bed
from sketch2life.infrastructure.story_video.layers.scene.ride_story import RideStory, roles_of
from sketch2life.infrastructure.story_video.layers.scene.shared_views import SharedView
from sketch2life.infrastructure.story_video.layers.scene.teaching import water_words
from sketch2life.infrastructure.story_video.layers.scene.told_story import ToldStory
from sketch2life.infrastructure.story_video.layers.scene.transitions import SceneEdge
from sketch2life.infrastructure.story_video.layers.scene.verbs import (
    goes_round,
    pace_of,
    travel_spans,
    travels,
)
from sketch2life.infrastructure.story_video.layers.scene.weather import (
    cloud_blown,
    rain_stops_at,
    rains_now,
)

_LOG = logging.getLogger(__name__)
SIZE: Final = (1280, 720)
BACKGROUND: Final = "SET"  # the world is drawn or taken from the reviewed set
PAINTED: Final = "AI"  # FEAT-101: painted for this scene and looked at before use
PICTURES: Final = Path(__file__).resolve().parents[4] / "resources" / "video_backgrounds"
PAINTED_THINGS: Final = PICTURES.with_name("video_things")
_REMEMBERED: Final = 8
_POLL_SECONDS: Final = 0.5  # how often a cancel is looked for while scenes are drawn elsewhere
_CARRY_END_MS: Final = 300  # it stops walking this long before the scene ends
_CARRY_LEAST_MS: Final = 1200
_BIRD_ARRIVES_MS: Final = 150  # a walking bird stands this long before the next words
_COUNTABLE: Final = frozenset(
    PART_CONCEPTS[name] for name in ("leg", "wheel", "wing", "fin", "antenna")
)

Encode = Callable[..., bytes]


@dataclass(frozen=True)
class LayerAssets:
    name: str
    art: SubjectArt
    masks: tuple[PartMask, ...]  # over the subject's own box
    parts: Mapping[str, tuple]  # part name -> boxes, for what is pointed at
    family: str | None
    facing: str | None
    motion: str
    effect: str
    place: str
    renderer: LayerRenderer
    drawing_sha256: str = ""
    pictures: Mapping[str, Sequence[Picture]] | None = None
    things: Mapping[str, Image.Image] | None = None  # painted ones, one of each, for this drawing
    pictured: ScenePictures | None = None  # FEAT-101: painted for one scene
    crossings: tuple[bool, bool] = (False, False)
    pushes: tuple[SceneEdge | None, SceneEdge | None] = (None, None)
    shared: SharedView | None = None  # the view kept from the scene before, in the same place
    # Where the scene before left a walker that goes on in the same picture (shares of the frame).
    start_at: tuple[float, float] | None = None
    stood: tuple[Placed, ...] = ()  # what the scene before laid out, for a walker still there
    goes_home: bool = False  # the scene ends with the subject going into its home
    # A vehicle's drawing as the child made it, for the opening, and where the vehicle is on it.
    card: Image.Image | None = None
    card_box: tuple[float, float, float, float] = (0.0, 0.0, 1.0, 1.0)
    design: Image.Image | None = None  # the model's clean redraw the subject was cut from
    # With painted places the story is told over a rolling world, with the redrawn sides.
    views: Mapping[str, Image.Image] | None = None
    plates: Mapping[str, Image.Image] | None = None
    walker: Any | None = None  # a redrawn person or animal, ready for the journey
    pedalled: bool = False  # a vehicle its rider drives: no lamps, shown side on
    work: tuple[str, ...] = ()  # the places of a job, the workplace first
    lamps: bool = True  # a vehicle with head and tail lamps to light
    companions: Mapping[str, tuple] | None = None  # code -> (still, walk frames or None)
    swim: SwimWay | None = None  # the scene's part of a way through one stretch of water
    fresh: frozenset[str] = frozenset()  # things this scene shows that the one before did not


def ride_of(
    assets: LayerAssets, scene: LayerScene, setting: Setting | None, index: int, count: int,
    light: str | None, narration: str = "",
) -> tuple[VehicleRide | None, Setting | None]:
    """What a scene of a vehicle's story adds, by its place in the story: the opening from the
    drawing, the bridge in the last but one scene on a road, the sunset at the end. A scene that
    points at parts keeps its road level, so that its labels stay where the parts are.
    """

    first, last = index == 1, index == count
    if (assets.family != "wheels" or setting is None or count < 1
            or assets.renderer.train or assets.renderer.taxis):
        if first and assets.card is not None:
            return VehicleRide(scene.duration_ms, card=assets.card, card_box=assets.card_box), setting
        return None, setting
    still = all(event.template == "move" for event in scene.events)
    spoken = narration.casefold()
    bridge = (
        not first and not last and still and setting.stage.place == "road"
        and bool(re.search(r"\b(qua (?:cây )?cầu|cross(?:es)? (?:the |a )?bridge)\b", spoken))
    )
    if bridge:
        setting = replace(
            setting, stage=replace(setting.stage, action="cross", goal=None), camera=1.0,
            travel=(), _kept={},
        )
    ride = VehicleRide(
        scene.duration_ms,
        card=assets.card if first else None,
        card_box=assets.card_box,
        bridge=bridge,
        sunset=last and count > 1 and light == "evening" and any(
            phrase in spoken for phrase in ("hoàng hôn", "mặt trời lặn", "sunset", "chiều xuống")
        ),
    )
    return ride, setting


# What a person of a job ends its story on when the words tell nothing at the end.
_CLOSING_ACT: Final = {"chef": "stir"}
# What a hand does to a thing of the place: with no such thing laid out, the place paints it.
_AT_PAINTED: Final = frozenset({"stir"})
_WALKS_IN_MS: Final = 2_000  # a last act told no sooner leaves time to walk in before it


def _sprays_here(words: Sequence[SceneWords], at: int, other: int) -> bool:
    """Whether scene ``at`` turns a hose on a fire, in the place scene ``other`` shows too."""

    return (words[at].setting == words[other].setting and bool(words[at].setting)
            and "spray" in gestures_of(words[at].narration, person=True))


def story_of(
    assets: LayerAssets, job: SceneRenderJob, setting: Setting | None = None,
) -> ToldStory | None:
    """The scene of a journey over painted places, for a redrawn vehicle, person or animal;
    ``None`` keeps the drawn set.
    """

    if assets.plates is None or assets.design is None or assets.renderer.train or assets.renderer.taxis:
        return None
    if assets.walker is not None:
        if not _journey_has_plates(assets, job.words):
            return None  # a place the journey has no plate of: the library's scene is drawn
        return _journey(assets, job, assets.walker, setting=setting)
    if assets.family != "wheels":
        return None
    roles = roles_of(job.scene_count)
    narrated = {word.index: word.narration.casefold() for word in job.words}
    # The ride is told in its own words: a stop for what lies or walks across the road, the
    # bridge, the day's end. Any of them shows what the painted road of that part shows.
    required = {
        "stop": ("cành khô", "dry branch", "vũng nước", "puddle", "xe dừng lại", "nhường"),
        "bridge": ("qua cầu", "crosses the bridge", "lên cầu", "dốc cầu"),
        "sunset": ("hoàng hôn", "mặt trời lặn", "sunset", "trời tối", "bật đèn"),
    }
    if any(not any(phrase in narrated.get(i, "") for phrase in required[role])
           for i, role in enumerate(roles, 1) if role in required):
        return None
    side, right = assets.art.image, assets.facing == "right"
    wheels = []
    for part in assets.masks:
        bounds = part.mask.getbbox() if part.concept == "wheel" else None
        if bounds is not None:
            left, top, far, bottom = bounds
            wheels.append(((left + far) / 2, (top + bottom) / 2, (far - left + bottom - top) / 4))
    if right:  # the story is told facing left, and its frame turned over
        side = side.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        wheels = [(side.width - x, y, radius) for x, y, radius in wheels]
    return _journey(assets, job, VehicleMover(side, wheels, assets.views, pedalled=assets.pedalled,
                                        lamps=assets.lamps))


_WRITTEN_PLACE: Final = re.compile(r"the place ([a-z_]+)", re.IGNORECASE)


# The journey draws these itself; a patient (sick_child) it takes from the scene's things.
_JOURNEY_PEOPLE: Final = frozenset(walker_company.COMPANIONS)


# What a journey's painted plates already show, so no separate picture of it is asked for.
_PLATE_PAINTS: Final = frozenset({"gate"})


def _journey_has_plates(assets: LayerAssets, words: Sequence[SceneWords]) -> bool:
    """Whether every place the script sets a scene in has a plate the journey can lay; else a
    walk over a drawn meadow would stand in for the library's own picture of it."""

    plates = assets.plates or {}
    for one in words:
        found = _WRITTEN_PLACE.search(one.setting or "")
        if found is not None and found.group(1).lower() not in plates:
            _LOG.info("walker_journey_skipped place=%s", found.group(1))
            return False
    return True


def _brought(assets: LayerAssets, words: Sequence[SceneWords]) -> frozenset[str]:
    """Every thing the script itself lays out in some scene of the story: the pictures made for
    its scenes and what its writer proposed for them."""

    pictures = assets.pictured
    painted = (*pictures.props, *pictures.reserve) if pictures is not None else ()
    return frozenset(prop.name for prop in painted) | frozenset(
        name for said in words if said.proposed is not None for name in said.proposed.things
    )


def _journey(
    assets: LayerAssets, job: SceneRenderJob, traveller: Any, *, setting: Setting | None = None,
) -> ToldStory:
    assert assets.plates is not None
    index, right = job.scene.index, assets.facing == "right"
    laid = any(
        said.index == index and ("vũng" in said.narration.lower() or (
            said.proposed is not None and "puddle" in said.proposed.things))
        for said in job.words
    )
    story: Callable[..., ToldStory] = partial(RideStory, puddle=laid)
    if assets.walker is not None:  # places of its own kind, never the road
        story = partial(
            WalkStory,
            places=(
                job_way(assets.work) if assets.work
                else WALKER_PLACES[assets.family or "person"]
            ),
            said={said.index: said.narration for said in job.words},
            where={said.index: said.setting for said in job.words},
            moves={
                said.index: said.proposed.action if said.proposed else None for said in job.words
            },
            beats=job.beats, companions=assets.companions, setting=setting,
            brought=_brought(assets, job.words), before=assets.stood,
        )
    return story(
        traveller, assets.plates, key=assets.drawing_sha256,
        index=index, count=job.scene_count,
        duration_ms=round(job.scene.target_frames * 1000 / FPS), start_ms=job.scene.start_ms,
        card=assets.card if index == 1 else None, card_box=assets.card_box, facing_right=right,
        words=job.scene.visual_prompt, told={said.index: said.action for said in job.words},
    )


def subject_of(assets: LayerAssets) -> Subject:
    """What a scene plan needs to know about the prepared subject."""

    return Subject(
        assets.name, assets.parts, countable=_COUNTABLE, motion=assets.motion,
        effect=assets.effect, plant=assets.renderer._plant,
    )


def _in_the_way(
    assets: LayerAssets, words: Sequence[SceneWords], stages: Sequence[Stage],
    size: tuple[int, int],
) -> frozenset[str]:
    """The things the words send the subject round, in any scene of the story."""

    named: set[str] = set()
    for scene, stage in zip(words, stages, strict=True):
        if stage.action != "go_to" or not goes_round(scene.narration):
            continue
        if stage.goal:
            named.add(stage.goal)
        elif scene.directed:  # it goes to the thing laid at the far side of the picture
            pictures = _with_goal(assets, words, scene.index, size)
            named.update(
                prop.name for prop in (pictures.props if pictures else ())
                if prop.side == "right"
            )
    return frozenset(named)


def _dock_plate(assets: LayerAssets, spoken: str) -> bool:
    """Does this boat scene come to the bank, where the library paints a pier? Its words say
    "bến" and the boat's library holds the pier plate."""

    return (assets.family == "boat" and cargo_of(spoken)[0]
            and PictureLibrary(subject=subject_folder(assets.name)).background("dock", "day")
            is not None)


def _apron(assets: LayerAssets, light: str) -> Image.Image | None:
    """The library's picture of the apron in this light, or ``None`` when it has none."""

    library = PictureLibrary(subject=subject_folder(assets.name))
    plate = library.background(APRON, light)
    if plate is None and light != "day":
        plate = library.background(APRON, "day")
        if plate is not None and light in GRADED_LIGHTS:
            plate = evening_sky(plate) if light == "evening" else graded(plate, light)
    return plate


def _at_the_gate(
    assets: LayerAssets, job: SceneRenderJob, setting: Setting, spoken: str, boarding: bool,
    duration_ms: int,
) -> tuple[bool, bool, tuple[float, Setting, Setting] | None]:
    """Where a plane on the ground stands in this scene: (people board it, it stands on the
    apron from the scene's start, the cut to the apron). Steps and people are only ever shown on
    the apron. A scene in which it lands and is then parked shows the runway while it comes
    down, then (from the time given) the apron, where it rolls up to its stop mark."""

    stage = setting.stage
    if stage.place != "airport" or _apron(assets, "day") is None:
        return False, False, None
    if stage.action != "descend":
        parked = stands_parked(spoken, stage.action)
        return boarding and parked, parked, None
    at = parks_at([(beat.start_ms, beat.text) for beat in job.beats], duration_ms, people=boarding)
    plate = _apron(assets, stage.light)
    if at is None or plate is None:
        return False, False, None
    backdrop = painted_backdrop(plate, setting.backdrop.ground_y, setting.size, stage.place)
    if setting.backdrop.front is None:
        backdrop = replace(backdrop, front=None)
    gate = replace(setting, backdrop=backdrop, stage=replace(stage, action="stay"),
                   pan=(0.5, 0.5), things=(), _kept={})
    return boarding, False, (float(at), gate, setting)


def _views_of(
    assets: LayerAssets, words: Sequence[SceneWords], stages: Sequence[Stage],
) -> list[str | None]:
    """The view of its own each scene is shown in (see ``own_views``); none for a subject whose
    journey has its own places, or whose folder holds no views."""

    folder = subject_folder(assets.name)
    if (folder not in OWN_VIEWS or assets.walker is not None or assets.renderer.train
            or assets.renderer.taxis or assets.family not in ("legs", "person")):
        return []
    library = PictureLibrary(subject=folder)
    held = [view for view in OWN_VIEWS[folder] if library.background(view, "day") is not None]
    return own_views(
        [stage.place for stage in stages], [scene.narration for scene in words], folder, held)


def _scenery_for(
    pictures: ScenePictures | None, place: str, light: str, proposed_light: str,
    *, exact: str | None = None, subject: str | None = None,
) -> ScenePictures | None:
    if pictures is None or (not pictures.place and exact is None):
        return pictures
    matches = (pictures.place == exact and pictures.background is not None if exact
               else _BACKDROP_OF.get(pictures.place) == place)
    if matches and light == proposed_light:
        return pictures
    choices = pictures.day_places or {}
    if exact is None and pictures.background is not None and pictures.place:
        # The scene's scripted place (its library picture) wins over the place its words
        # suggest ("sân" is not another picture than the script's garden): only its light changes.
        if light == proposed_light:
            return pictures
        code: str | None = pictures.place
    else:
        code = exact or next((code for code in choices if _BACKDROP_OF.get(code) == place), None)
    if code is None:
        return replace(pictures, background=None)
    background: Image.Image | None
    if code in choices:
        background, source = choices[code]
    else:
        library = PictureLibrary(subject=subject)
        background = library.background(code, light)
        if background is not None:
            return replace(pictures, background=background, background_source="library", place=code)
        background = library.background(code, "day")
        if background is None:
            return replace(pictures, background=None)
        source = "library"
    if light in GRADED_LIGHTS:
        background = evening_sky(background) if light == "evening" else graded(background, light)
    return replace(pictures, background=background, background_source=source, place=code)


def _reading(subject: str | None, frames: Iterable[Image.Image]) -> Iterator[Image.Image]:
    """The frames of a scene, each drawn while pictures are read as the scene's subject."""

    taken = iter(frames)
    while True:
        with reading_as(subject):
            frame = next(taken, None)
        if frame is None:
            return
        yield frame


def _facing_of(assets: LayerAssets) -> str | None:
    """The way a scene's story runs: the way the subject looks, but a bird that goes home
    walks to a home that stands behind it while it is about, so its story runs the other way."""

    facing = assets.renderer.profile or assets.facing
    if assets.goes_home and assets.renderer._walking_bird and facing in ("left", "right"):
        return "right" if facing == "left" else "left"
    return facing


def _bends(jobs: Iterable[ScenePrepJob]) -> bool:
    """Whether the words of any of the scenes tell of someone bending down."""

    return any(
        person_bend.told(line.text)
        for job in jobs for line in getattr(job.scene, "lines", ())
    )


def library_pictured(
    studio: PictureStudio, assets: LayerAssets,
    asked: Sequence[tuple[str, Mapping[str, Any], str]], narrations: Sequence[str],
) -> list[LayerAssets]:
    """``assets`` once per asked scene, with that scene's library pictures: nothing is painted."""

    subject = _subject_of(assets)
    painted = _one_place(asked, studio.drawn(list(asked), subject=subject))
    painted = told_things(painted, list(narrations), studio._library_of(subject))
    every = tuple({prop.name: prop for scene in painted for prop in scene.props}.values())
    return [
        replace(assets, pictured=replace(scene, reserve=every))
        if scene.background is not None or scene.props else assets
        for scene in painted
    ]


def _subject_of(assets: LayerAssets) -> str | None:
    """The library folder of the prepared subject: the only one its pictures are read from."""

    return subject_folder(assets.name)


def _swim_leg(setting: Setting, words: Sequence[SceneWords], index: int) -> tuple[int, int]:
    """Which part of a swimmer's way to a thing this scene shows. Scenes that follow each other
    and each say that it swims to the same thing share the way: it does not arrive in the first
    and start again from afar in the next."""

    if setting.stage.action not in ("go_to", "cross"):
        return 1, 1
    thing = next((t for t in setting.things if t.name == setting.stage.goal), None) or next(
        (t for t in setting.things if not t.anchored), None)
    if thing is None:
        return 1, 1
    at = next((place for place, scene in enumerate(words) if scene.index == index), None)
    if at is None:
        return 1, 1

    def goes_on(scene: SceneWords) -> bool:
        return said(thing.name, scene.narration) and pace_of(scene.narration) is not None

    if not goes_on(words[at]):
        return 1, 1
    before = after = 0
    while at - before > 0 and goes_on(words[at - before - 1]):
        before += 1
    while at + after + 1 < len(words) and goes_on(words[at + after + 1]):
        after += 1
    return before + 1, before + 1 + after


def _swim_told_to_go(stage: Any, narration: str) -> Any:
    """A swimmer whose words say it swims to a thing of the scene (``để bơi tới cây rong``)
    goes there, though the writer left the scene standing: its purpose clause names the place.
    One that is on its way goes to the thing its words name (the white stone), not to another
    thing of the scene that they do not speak of (the weed it has left)."""

    named = next((name for name in stage.things if said(name, narration)), None)
    if stage.action in ("go_to", "cross"):
        if named is None or (stage.goal is not None and said(stage.goal, narration)):
            return stage
        return replace(stage, goal=named)
    if stage.action != "stay" or pace_of(narration) is None:
        return stage
    return stage if named is None else replace(stage, action="go_to", goal=named)


def _swim_beside(
    stages: Sequence[Any], words: Sequence[SceneWords], index: int, setting: Setting,
) -> str | None:
    """The thing the scene before sent a swimmer to, when this scene sends it nowhere new and
    still shows that thing: the swimmer stays beside it, it does not drift back to the far side."""

    if setting.stage.action in ("go_to", "cross"):
        return None
    at = next((place for place, scene in enumerate(words) if scene.index == index), None)
    if at is None or at == 0:
        return None
    before = _swim_told_to_go(stages[at - 1], words[at - 1].narration)
    goal = before.goal if before.action in ("go_to", "cross") else None
    if goal is None or not any(thing.name == goal for thing in setting.things):
        return None
    return goal


def setting_of(
    assets: LayerAssets, words: Sequence[SceneWords], index: int, size: tuple[int, int],
    beats: Sequence[Beat] = (), duration_ms: int | None = None,
) -> Setting | None:
    """Where one scene of a script is set; nothing for a scene the script does not have.

    ``beats`` are the scene's spoken clauses on its clock. While one of them says that the subject
    walks, runs, swims or flies along, a subject that can travel does so, also in a scene the
    script had set standing.
    """

    stages = plan_stages(words, base_place=assets.place, family=assets.family, subject=assets.name)
    if assets.family == "person" and len(words) > 1:
        heard = plan_stages(
            (words[0], *(replace(word, directed=False) for word in words[1:])),
            base_place=assets.place, family=assets.family, subject=assets.name,
        )
        stages = tuple(replace(stage, place=word.place) for stage, word in zip(stages, heard, strict=True))
    views = dict(zip((scene.index for scene in words), _views_of(assets, words, stages),
                     strict=False))
    raining = False
    rained_at: str | None = None
    plane_place = "airport"
    light = stages[0].light if stages else "day"
    passed_rain = False  # the scene before went through the rain: it is behind now
    for scene, stage in zip(words, stages, strict=True):
        spoken = scene.narration.casefold()
        plane_action = None
        if passed_rain:
            raining = passed_rain = False
        if assets.renderer.taxis:
            plane_place, plane_action = plane_stage(plane_place, spoken)
        heard_light = light_of(replace(scene, proposed=None, setting=""))
        if heard_light != "day" or re.search(
            r"\b(ban ngày|trời sáng|buổi sáng|daylight|morning)\b", spoken,
        ):
            light = heard_light
        rained = raining and (rained_at is None or stage.place == rained_at)
        raining = rains_now(spoken, stage.place, raining=raining, rained_at=rained_at)
        if raining and re.search(r"\bqua (cơn )?mưa\b", spoken):
            passed_rain = True  # this scene goes through the rain; the next one is dry
        rained_at = stage.place if raining else None
        if scene.index == index:
            stage = replace(stage, light=light)
            walks_plates = assets.walker is not None and _journey_has_plates(assets, words)
            found = _with_goal(assets, words, index, size)
            seen_place = views.get(scene.index) or (found.place if found else None)
            pictures = _with_green_leaves(
                _narrated_props(found,
                                scene.narration, stage.things, size,
                                _PLATE_PAINTS if walks_plates else frozenset(),
                                # A class is never empty before the one who teaches it.
                                ("pupils",) if (seen_place == "classroom"
                                                and assets.family == "person"
                                                and not walks_plates) else ()),
                scene.narration, size,
            )
            exact_place = views.get(scene.index)
            if assets.family == "swim":
                # Show pond and stream stories from below the surface, at the fish's scale.
                stage = replace(_swim_told_to_go(stage, scene.narration), place="water")
                exact_place = "lake_bottom"
            elif assets.family == "boat" and (
                stage.place != "beach"
                or re.search(r"\b(ao|hồ|sông|suối|pond|lake|stream|river|brook|creek)\b", spoken)
            ):
                stage = replace(stage, place="open_water")
                exact_place = "dock" if _dock_plate(assets, spoken) else "lake_surface"
            if assets.renderer.taxis:
                runway = "airport" if plane_action in ("rise", "descend") else plane_place
                stage = replace(stage, place=runway, action=plane_action or stage.action)
                if runway == "airport":
                    stage = replace(stage, things=tuple(
                        thing for thing in stage.things if thing not in ("rainbow", "cloud")
                    ))
                    # On the ground it is the library's airport picture, never plain paper: the
                    # runway where it rolls, takes off and lands, the apron where it stands.
                    exact_place = "airport"
                    if stands_parked(spoken, plane_action) and _apron(assets, "day") is not None:
                        exact_place = APRON
                        stage = replace(stage, action="stay")
                    if pictures is not None:
                        pictures = replace(pictures, props=tuple(
                            prop for prop in pictures.props if prop.name not in ("cloud", "rainbow")
                        ))
                else:
                    exact_place = "sky_clouds"
            if assets.renderer.train:
                road_props = {"branch", "dry_branch", "puddle", "traffic_light", "crosswalk"}
                stage = replace(
                    stage, place="meadow" if stage.place == "road" else stage.place,
                    things=tuple(name for name in stage.things if name not in road_props),
                    goal=None if stage.goal in road_props else stage.goal,
                )
                if pictures is not None:
                    background = pictures.background
                    if pictures.place in ("village_road", "village_market", "parking_lot", "airport"):
                        background = None
                    pictures = replace(pictures, background=background, props=tuple(
                        prop for prop in pictures.props if prop.name not in road_props
                    ))
            if stage.place != "airport" or exact_place in ("airport", APRON):
                pictures = _scenery_for(
                    pictures, stage.place, light, light_of(scene), exact=exact_place,
                    subject=subject_folder(assets.name),
                )
            if (exact_place == "dock" and pictures is not None and pictures.background is not None
                    and assets.renderer._facing == "left"):
                # The plate's pier lies on the right, where a boat that looks right sails to:
                # one that looks left comes to a pier on the left.
                pictures = replace(pictures, background=ImageOps.mirror(pictures.background))
            props = pictures.props if pictures else ()
            if (pictures is not None and assets.walker is not None
                    and any(prop.name in _JOURNEY_PEOPLE for prop in props)
                    and _journey_has_plates(assets, words)):
                # The journey draws the people the words speak of itself, walking and hugging.
                pictures = replace(pictures, props=tuple(
                    prop for prop in props if prop.name not in _JOURNEY_PEOPLE))
                props = pictures.props
            if (pictures is not None and assets.family in ("legs", "person")
                    and not assets.renderer._bird):
                # What the words say it carries home comes along from the scene it was found in.
                brought = carried(scene.narration, [prop.name for prop in pictures.reserve])
                if brought is not None and all(prop.name != brought for prop in props):
                    along = next(prop for prop in pictures.reserve if prop.name == brought)
                    pictures = replace(pictures, props=(*props, along))
                    props = pictures.props
            toy = next((
                prop for prop in props
                if any(word in prop.name.casefold() for word in ("ball", "b\u00f3ng"))
                or (prop.size == "small" and any(
                    word in prop.name.casefold() for word in ("toy", "\u0111\u1ed3 ch\u01a1i")
                ))
            ), None)
            playing = any(word in scene.narration.casefold() for word in (
                "ch\u01a1i", "\u0111\u00f9a", "l\u0103n b\u00f3ng", "play", "playing", "nudge"
            ))
            if assets.renderer._bird:
                playing = playing or any(word in spoken for word in ("m\u1ed5", "peck"))
                if playing and toy is None and scene.part is None and (
                    "ball" in spoken or "b\u00f3ng" in spoken
                ):
                    stage = replace(stage, action="play", goal="ball", things=("ball",))
            if scene.part is None and toy is not None and playing:
                stage = replace(stage, action="play", goal=toy.name)
            if scene.directed and stage.action == "go_to":
                target = next((prop for prop in props if prop.name == stage.goal), None)
                if target is None:
                    target = next((prop for prop in props if prop.side == "right"), None)
                if target is not None:
                    stage = replace(stage, goal=target.name)
                elif assets.family in ("person", "wings", "swim", "wheels") and stage.things:
                    stage = replace(stage, goal=stage.things[0])
                elif not (assets.family == "person"
                          and current_subject() in rig_motion.PROFESSIONS):
                    # (a person of a job goes to what its place paints in, and stops there:
                    # the route knows where; it does not walk on out of the picture)
                    stage = replace(stage, action="cross")
            spans = travel_spans(beats, duration_ms) if assets.family in _TRAVELLERS else ()
            # A four-legged animal carries in its mouth, a person in a hand; a bird does not.
            carrier = (
                (assets.family == "legs" and not assets.renderer._bird)
                or assets.family == "person"
            )
            load = carried(scene.narration, [prop.name for prop in props]) if carrier else None
            if (load is not None and not spans and duration_ms
                    and duration_ms - _CARRY_END_MS >= _CARRY_LEAST_MS):
                # What it carries it takes along the whole scene: it has it in its mouth from the
                # start (picked up in the scene before), so it does not stand and wait for the
                # words that say so.
                spans = ((0, duration_ms - _CARRY_END_MS, "walk"),)
            if (assets.family == "wings" and stage.action == "land_on" and pictures
                    and pictures.background is not None and not assets.renderer._bird):
                target = next((p for p in props if stage.goal in things_named(p.name)
                               or p.name == stage.goal), None)
                stage = (replace(stage, goal=target.name) if target
                         else replace(stage, action="stay", goal=None))
            if spans and travels(stage.action):
                stage = replace(stage, action="cross", goal=None)
            elif stage.action != "go_to":
                spans = ()
            if spans and assets.renderer._walking_bird and duration_ms:
                # A bird's steps are short: it walks on after the words that send it, until the
                # next words are said (to the end of the scene after the last ones).
                starts = sorted(beat.start_ms for beat in beats)
                spans = tuple(
                    (start, max(end, min(
                        (at - _BIRD_ARRIVES_MS for at in starts if at > end), default=duration_ms,
                    )), pace)
                    for start, end, pace in spans
                )
            gestures: tuple[tuple[int, int, str], ...] = ()
            if assets.family == "legs" and duration_ms:
                # A clause that points at a part tells no gesture; the others still do.
                gestures = gesture_spans(
                    beats, duration_ms, last_scene=index == words[-1].index,
                    bird=assets.renderer._walking_bird,
                    trunk=current_subject() in rig_motion.TRUNK_SUBJECTS,
                )
            elif (assets.family == "person" and duration_ms
                    and current_subject() in rig_motion.PROFESSIONS):
                # A person posed by its own skeleton: the arm stirs, picks, holds, greets, sings.
                gestures = tuple(sorted((
                    *gesture_spans(
                        beats, duration_ms, last_scene=index == words[-1].index, person=True,
                    ),
                    *held_spans(beats, duration_ms),
                )))
                # What it already holds stays in its hand; the story ends on what it does.
                gestures = carried_on(
                    gestures, [w.narration for w in words if w.index < index], duration_ms,
                )
                # A flower put in a vase in a scene before, in this very place: it stands there.
                before = [w for w in words if w.index < index]
                put_in = vase_scene([w.narration for w in before])
                if put_in is not None and (
                    stages[put_in].place == stage.place
                    or (scene.setting and before[put_in].setting == scene.setting)
                ):
                    gestures = vase_kept(gestures, duration_ms)
                gestures = sprayed_on(gestures, duration_ms)
                at = [w.index for w in words].index(index)
                gestures = hose_taken(
                    gestures, duration_ms,
                    next_sprays=at + 1 < len(words) and _sprays_here(words, at + 1, at),
                    had=at > 0 and _sprays_here(words, at, at - 1),
                )
                if index == words[-1].index:
                    gestures = closing_act(
                        gestures, duration_ms, _CLOSING_ACT.get(current_subject() or "", "wave"),
                    )
            told = done_by_hand(gestures)
            if (assets.family == "person" and index == words[-1].index and not spans
                    and stage.action == "cross" and told and told[0][0] >= _WALKS_IN_MS
                    and current_subject() in rig_motion.PROFESSIONS):
                # It comes home first, and does what the words end on when it is there.
                stage = replace(stage, action="enter", goal=None)
            if gestures and not spans and stage.action in ("cross", "leave"):
                # The words tell what it does where it stands: it does not walk away meanwhile.
                stage = replace(stage, action="stay", goal=None)
            if (assets.family == "person" and current_subject() in rig_motion.PROFESSIONS
                    and stage.action == "stay" and not props and index != words[0].index
                    and any(name in _AT_PAINTED for _start, _end, name in gestures)):
                # What it stirs is painted into its place (the pots of a kitchen), with no
                # thing of its own laid out: it goes over to it, and does not stir the air
                # in the middle of the room.
                stage = replace(stage, action="go_to", goal=None)
            acts = done_by_hand(gestures)  # (a book in its hand all the way is no act there)
            if acts and not spans and stage.action == "go_to" and acts[0][0] >= 900:
                # It is at the thing before the words tell what it does there: a walk hides
                # what is done where it stands.
                # It sets off as soon as the scene's words begin.
                arrived = acts[0][0] - 100
                spans = ((0, min(arrived, 2 * _ARRIVING_MS), "walk"),)
                if is_toy(stage.goal or ""):
                    # It has found what it looked for: it looks down at it as it gets there,
                    # and for a while after.
                    reached = spans[0][1]
                    look = (max(0, reached - 600), min(reached + 1_200, duration_ms), "spot")
                    gestures = tuple(sorted((look, *gestures)))
            if assets.renderer.train and duration_ms:  # its whistle ("Tu tu!"): a puff of steam
                # Each call is its own blast: two told close together are not run into one.
                gestures = tuple(sorted(
                    g for beat in beats for g in gesture_spans([beat], duration_ms)
                    if g[2] == "call"))
            # Rain falls over the whole frame when the words say so; a painted raindrops prop
            # alone is a small patch of drops, so it is replaced by the rain, or dropped.
            raining = raining and stage.place != "room" and "tránh mưa" not in spoken
            if pictures is not None and not raining:
                kept = tuple(prop for prop in pictures.props if not _is_raindrops(prop.name))
                if len(kept) != len(pictures.props):
                    pictures = replace(pictures, props=kept)
            # What the story's flyer lands on is a thing of its own in every scene that shows it.
            flies = assets.family == "wings" and not assets.renderer._bird
            landing = frozenset(
                s.goal for s in (*stages, stage)
                if flies and s.action == "land_on" and s.goal and s.goal != "branch"
            )
            # What is pedalled (a saddle, a crank and a bar for its rider) is ridden while the
            # words only tell of it, between its first scene and its last: nobody sits on it
            # with a foot on the ground for a whole scene, and its wheels and pedals are seen to
            # turn as they are named. Where it has come to a thing, does what the words tell or
            # has just ended a ride, it stands.
            pedalled = bool(assets.pedalled and assets.family == "wheels" and duration_ms)
            rides_by = pedalled and _rides_by(words, stages, index)
            if rides_by and duration_ms:
                stage = replace(stage, action="cross")
                spans = ((0, duration_ms, "walk"),)
            setting = setting_for(
                stage, index, size, key=assets.drawing_sha256,
                facing=_facing_of(assets),
                pictures=assets.pictures, painted_things=assets.things,
                painted=pictures,
                landing=landing,
                # A walker that the words send round a thing passes behind it.
                round_goal=assets.family in ("legs", "person") and bool(spans) and any(
                    goes_round(beat.text) for beat in beats
                ),
                rain=raining,
                bird=assets.renderer._bird,
                aquatic=assets.family in ("boat", "swim"),
                floating_leaves=any(phrase in scene.narration.casefold() for phrase in (
                    "trên mặt nước", "trên nước", "on the water", "on water",
                )),
                plant=assets.renderer._plant,
                subject_width=laid_out_width(
                    assets.renderer._subject.width, stage.view, assets.family == "wheels",
                ),
                rolls=assets.family == "wheels",
                swims=assets.family == "swim",
                to_scenery=(assets.family == "person"
                            and current_subject() in rig_motion.PROFESSIONS),
            )
            setting = replace(setting, things=without_own_hose(
                setting.things, assets.family, [beat.text for beat in beats]))
            if pictures is not None:
                setting = on_the_house(replace(setting, plate=pictures.place), pictures.place)
            if assets.family == "swim":
                setting = replace(setting, leg=_swim_leg(setting, words, index))
                setting = replace(setting, beside=_swim_beside(stages, words, index, setting))
            if assets.renderer.train:
                setting = replace(setting, things=tuple(
                    beyond_tracks(thing, size, setting.backdrop.ground_y)
                    for thing in setting.things
                ))
            if assets.renderer._tracks_subject:
                zoom = max(1.16, 1 / (1 - 2 * setting.horizontal_inset - .12))
                setting = replace(setting, zoom=zoom, pan=(.43, .57), camera=1.0)
            if (assets.pedalled and assets.family == "wheels" and setting.stage.action == "stay"
                    and 1 < index < len(stages)):
                # It is still rolling when a scene after its ride begins: the road goes by a
                # little further and it comes to a stop (``_scenery_progress``), so it is never
                # a bike pedalling on the spot, nor one that creeps along with still legs.
                if stages[index - 2].action in ("go_to", "cross"):
                    roll = -_ROLL_ON if setting.mirrored else _ROLL_ON
                    setting = replace(setting, rides_in=True, pan=(
                        setting.pan[0], setting.pan[0] + roll))
            if (assets.family == "swim" and setting.stage.action in ("go_to", "cross") and any(
                    thing.kept_clear and not thing.anchored for thing in setting.things)):
                # It swims across the picture to the thing: the camera holds still, so the
                # thing waits at the edge and the water between them is seen to close.
                setting = replace(setting, pan=(setting.pan[0], setting.pan[0]))
            if assets.family in ("legs", "person") and (
                setting.stage.action == "cross"
                or (assets.family == "person" and setting.stage.action == "stay"
                    and current_subject() in rig_motion.PROFESSIONS)
            ):
                # Whoever walks on foot walks across a picture that stays still: the scenery
                # never slides along with it (it walks out of the frame's edge at the cut).
                held = (setting.pan[0] + setting.pan[1]) / 2
                setting = replace(setting, pan=(held, held))
            setting = replace(
                kept_in_view(setting), in_the_way=_in_the_way(assets, words, stages, size),
            )
            if spans and setting.stage.action in ("cross", "go_to"):
                setting = replace(setting, travel=spans)
                if (assets.pedalled and duration_ms and index < len(stages)
                        and setting.stage.action == "cross" and not setting.things):
                    # A ride is one even ride from cut to cut, with road enough going by for the
                    # pedals to be seen to turn all the while its words are said.
                    setting = replace(setting, travel=((0, duration_ms, "walk"),),
                                      zoom=max(setting.zoom, _RIDE_ZOOM))
            if pedalled and setting.stage.action == "cross" and setting.travel:
                came = _rides_by(words, stages, index - 1)
                goes = rides_by and _rides(words, stages, index + 1)
                rolls_on = goes or (
                    index < len(stages) and setting.travel == ((0, duration_ms, "walk"),))
                setting = replace(setting, ridden=(came, rolls_on, goes))
                if goes or came:
                    # One ride over two scenes: one stretch of road, on at the cut from where it
                    # was, and looked at from nearer so that there is road enough for both.
                    setting = replace(setting, zoom=max(setting.zoom, _LONG_RIDE_ZOOM))
                edge = 0.5 / setting.zoom + setting.horizontal_inset
                begins, ends = (min(max(at, edge), 1 - edge) for at in setting.pan)
                if goes or came:
                    begins, ends = (1 - edge, edge) if begins > ends else (edge, 1 - edge)
                    cut = begins + _RIDE_CUT * (ends - begins)
                    begins, ends = (begins, cut) if goes else (cut, ends)
                setting = replace(setting, pan=(begins, ends))
            gestures = _with_pecks(assets.renderer, gestures, beats, duration_ms)
            if assets.family == "swim" and duration_ms:
                # A fish's tail flick ('quẫy đuôi') is told wide; it swims on meanwhile.
                gestures = tuple(
                    gesture for gesture in gesture_spans(
                        beats, duration_ms, last_scene=index == words[-1].index, bird=False,
                    ) if gesture[2] == "wag"
                )
            if duration_ms:
                setting = replace(
                    setting, duration_ms=duration_ms, blown=cloud_blown(beats, duration_ms),
                    rain_begins=raining and not rained and index != words[0].index,
                    rain_ends=rain_stops_at(beats) if rained and not raining
                    and stage.place != "room" else None,
                )
            if gestures:
                setting = replace(setting, gestures=gestures)
            if assets.family == "legs" and duration_ms and scene.part is None:
                sounds = _with_call(
                    assets.renderer, sound_spans(beats, duration_ms), beats, duration_ms,
                )
                setting = replace(setting, sounds=sounds)
            pointing = any(beat.part is not None or beat.kind == "PART" for beat in beats)
            # The camera moves in on a walker only while it stays where it is: moving in while
            # it walks across reads as the walker growing, and a camera that follows it makes
            # the whole scenery slide along with it.
            walking = assets.family in ("person", "legs") and bool(setting.travel)
            if (scene.directed and scene.part is None and not pointing and not walking
                    and assets.family in ("legs", "person") and not assets.renderer._bird):
                # Measured from the medium view, which scenes that point at a part keep: the
                # subject is the same size in every medium scene of the story (one world scale).
                setting = replace(setting, camera=max(
                    1.0, CAMERA[setting.stage.view] / CAMERA["medium"],
                ))
            if carrier and duration_ms:
                setting = _revealed(setting, assets, words, index, beats, size)
                if load is not None:
                    setting = _carrying(setting, load, scene.narration, house=not walks_plates)
                else:
                    # What the next scene carries is picked up here if the subject comes to it.
                    after = next((w for w in words if w.index == index + 1), None)
                    taken = None if after is None else carried(
                        after.narration, [thing.name for thing in setting.things],
                    )
                    if taken is not None:
                        setting = replace(setting, things=tuple(
                            replace(thing, picked=True) if thing.name == taken else thing
                            for thing in setting.things
                        ))
            return setting
    return None


_ARRIVING_MS: Final = 1_000  # a walk to a thing, when only what is done there is told
def _rides(words: Sequence[SceneWords], stages: Sequence[Stage], index: int) -> bool:
    """Do the words of scene ``index`` take a pedalled vehicle across the picture?"""

    if not 0 < index <= len(stages):
        return False
    stage = stages[index - 1]
    told = next((word.narration for word in words if word.index == index), "")
    # (a way to a thing that is not shown is a way across)
    return (stage.action == "cross" or (stage.action == "go_to" and not stage.things)
            or (travels(stage.action) and pace_of(told) is not None))


def _rides_by(words: Sequence[SceneWords], stages: Sequence[Stage], index: int) -> bool:
    """Is a pedalled vehicle ridden along in scene ``index`` although its words only tell of
    it? In the middle of the story, with nothing it has come to, and not just after a ride."""

    if not 1 < index < len(stages) or _rides(words, stages, index):
        return False
    stage = stages[index - 1]
    return (stage.action == "stay" and not stage.things and stage.goal is None
            and stages[index - 2].action != "go_to" and not _rides(words, stages, index - 1))


_ROLL_ON: Final = 0.07  # of the picture: the road a bike rolls on over after its ride's cut
_LONG_RIDE_ZOOM: Final = 1.65  # ... of a ride told over two scenes
_RIDE_CUT: Final = 0.42  # of its road: gone in the first of the two
_RIDE_ZOOM: Final = 1.45  # the picture behind a ride: its middle is shown, the rest goes by


def _one_place(
    asked: Sequence[tuple[str, Any, str]], painted: Sequence[ScenePictures],
) -> list[ScenePictures]:
    """A place shown again at another time of day is the same picture in that light, not
    another painting of it: the garden of the morning is the garden of the evening.
    """

    by_drawing: dict[str, dict[str, tuple[Image.Image, str]]] = {}
    for (drawing, direction, light), scene in zip(asked, painted, strict=True):
        place = scene.place or direction.get("background_en")
        if light == "day" and scene.background is not None and isinstance(place, str):
            by_drawing.setdefault(drawing, {}).setdefault(place, (
                scene.background, scene.background_source,
            ))
    shown = []
    for (drawing, direction, light), scene in zip(asked, painted, strict=True):
        places = by_drawing.get(drawing, {})
        first = places.get(scene.place or direction.get("background_en"))
        if first is not None:
            background, source = first
            if light in GRADED_LIGHTS:
                background = evening_sky(background) if light == "evening" else graded(background, light)
            scene = replace(scene, background=background, background_source=source)
        shown.append(replace(scene, day_places=places))
    return shown


class LayersScenePreparation:
    def __init__(
        self,
        *,
        reader: Any | None = None,  # ``read(crop_png) -> PartReading``
        cutter: Any | None = None,  # ``cut(crop_png, boxes, window) -> masks``
        pictures: Mapping[str, Sequence[Picture]] | None = None,
        things: Mapping[str, Sequence[Image.Image]] | None = None,
        size: tuple[int, int] = SIZE,
        studio: PictureStudio | None = None,  # FEAT-101: paints a scene's background and props
        designer: Any | None = None,  # ``design(drawing_png) -> png | None``; off unless given
        scenery: Any | None = None,  # ``plates() -> {name: png}``; with it a story is told
        # The video worker: a subject that has a redraw is never shown as the child's raw cut.
        require_redraw: bool = False,
    ) -> None:
        self._designer = designer
        self._require_redraw = require_redraw
        self._people: dict[str, tuple] = {}  # who shares a grown-up's story, once each
        self._scenery = scenery
        self._studio = studio
        # A scene mostly waits for pictures, so none queues behind another.
        self.parallel = 1 if studio is None else MAX_SCENES
        self._reader = reader
        self._parts_unavailable = False  # the reading failed: nothing is known about the subject
        self._boxed = False  # the cutter failed: the parts were cut here from the reading's boxes
        self._cutter = cutter
        self._pictures = pictures
        self._things = things or {}
        self._size = size
        self._lock = threading.Lock()
        self._kept: dict[tuple, tuple[LayerAssets, bytes]] = {}

    def prepare(self, job: ScenePrepJob) -> PreparedScene:
        return self._alone(job, _bends((job,)))

    def _alone(self, job: ScenePrepJob, bends: bool) -> PreparedScene:
        layers = self._job_assets(job, bends)
        pictured = None
        if self._studio is not None and job.direction is not None:
            pictured = self._studio.scene(
                job.drawing_sha256, job.direction, job.light, subject=_subject_of(layers[0]),
            )
        return self._prepared(layers, pictured)

    def prepare_many(self, jobs: Sequence[ScenePrepJob]) -> list[PreparedScene]:
        # Known from the whole story before its drawing's character sheet is asked for: the
        # sheet of a person that bends down in any scene holds its poses of bending.
        bends = _bends(jobs)
        if self._studio is None:
            return [self._alone(job, bends) for job in jobs]
        self._parts_unavailable = False
        layers = [self._job_assets(job, bends) for job in jobs]
        asked = [
            (job.drawing_sha256, job.direction, job.light)
            for job in jobs if job.direction is not None
        ]
        # A failed reading means the models are not answering: no painting is waited for. The
        # props the engine draws itself need no model, so every scene still gets its own things.
        # A failed cut alone (a cold cutter) stops neither.
        subject = _subject_of(layers[0][0]) if layers else None
        painted = (
            self._studio.drawn(asked, subject=subject) if self._parts_unavailable
            else self._studio.scenes(asked, subject=subject)
        )
        # Every scene knows the props of the others: a story's goal is shown where it is reached.
        painted = _one_place(asked, painted)
        painted = told_things(
            painted,
            [" ".join(line.text for line in getattr(job.scene, "lines", ()))
             for job in jobs if job.direction is not None],
            self._studio._library_of(subject),
        )
        every = tuple({
            prop.name: prop for scene in painted for prop in scene.props
        }.values())
        pictures = iter([replace(scene, reserve=every) for scene in painted])
        return [
            self._prepared(
                assets, next(pictures) if job.direction is not None else None,
                painted=not self._parts_unavailable,
            )
            for job, assets in zip(jobs, layers, strict=True)
        ]

    def _job_assets(self, job: ScenePrepJob, bends: bool = False) -> tuple[LayerAssets, bytes]:
        assets, still = self.assets(
            job.drawing_png, job.drawing_sha256, job.subject_boxes, job.subject_labels,
            job.main_entity_id, bends=bends,
        )
        if assets.walker is not None and assets.family == "person":
            said = " ".join(line.text for line in getattr(job.scene, "lines", ()))
            codes = ("lost_child", "mother", *walker_company.mentioned(said))
            with self._lock:
                for code in codes:
                    if code not in self._people:
                        self._people |= engine_making._companions(self, (code,))
                assets = replace(assets, companions=dict(self._people))
        return assets, still

    @staticmethod
    def _prepared(
        layers: tuple[LayerAssets, bytes], pictured: ScenePictures | None, *, painted: bool = True,
    ) -> PreparedScene:
        """``painted`` is false when no painting model was asked: the scene then shows only what
        the engine drew itself, and is not reported as a painted one."""

        assets, still = layers
        background = BACKGROUND
        if pictured is not None and (pictured.background is not None or pictured.props):
            assets = replace(assets, pictured=pictured)
            background = PAINTED if painted else BACKGROUND
        return PreparedScene(keyframe_png=still, background=background, layers=assets)

    def prepare_ahead(self, job: ScenePrepJob) -> None:
        if self._studio is not None and job.direction is not None:
            label = job.subject_labels.get(job.main_entity_id, "")
            self._studio.ahead(
                job.drawing_sha256, job.direction, job.light, subject=subject_folder(label),
            )

    def assets(
        self,
        drawing_png: bytes,
        drawing_sha256: str,
        boxes: Mapping[str, Sequence[int]],
        labels: Mapping[str, str],
        main: str,
        *,
        bends: bool = False,
    ) -> tuple[LayerAssets, bytes]:
        """The layers of a drawing's main subject and a still of them, made once per drawing.
        ``bends``: its story has a person bend down, so its character sheet is asked for the
        drawn poses of bending too. It counts when the drawing's layers are first made."""

        box = boxes.get(main)
        if not drawing_png or box is None:
            raise VideoPipelineError("VIDEO_SCENE_PREPARE_INPUT_INVALID")
        secondary = tuple(tuple(value) for name, value in sorted(boxes.items()) if name != main)
        key = (drawing_sha256, tuple(box), main, secondary)
        with self._lock:
            if key not in self._kept:
                if len(self._kept) >= _REMEMBERED:
                    self._kept.pop(next(iter(self._kept)))
                label = labels.get(main, "")
                with reading_as(subject_folder(label)):
                    self._kept[key] = self._made(
                        drawing_png, drawing_sha256, tuple(box), label, secondary, bends,
                    )
            return self._kept[key]

    _made = engine_making._made

    _parts = engine_making._parts


def _encoded(frames: Iterable[Image.Image], *, size: tuple[int, int], fps: int) -> bytes:
    return encode_mp4(frames, size=size, fps=fps, timeout=600)


def without_own_hose(
    things: Sequence[Any], family: str | None, said: Sequence[str],
) -> tuple[Any, ...]:
    """The scene's things without its own hose (coil, nozzle and water at the side) when the
    person of the scene sprays: that person holds the hose itself, and a second one lying beside
    it would show two."""

    if family != "person" or not any(walker_company.SPRAY.search(text) for text in said):
        return tuple(things)
    return tuple(thing for thing in things if thing.name != "hose_water")


def _heard_things(ride: WalkStory, job: SceneRenderJob, assets: LayerAssets) -> list[tuple[str, int]]:
    """Relative times for effects that have a visible source in the staged scene."""

    events: list[tuple[str, int]] = []
    length = job.scene.duration_ms
    if ride.walkers_seen:
        events.extend(("quack", int(length * share)) for share in (0.12, 0.17, 0.34, 0.46, 0.58, 0.7))
    if assets.renderer._limb is not None or assets.work[:1] == ("fire_station",):
        events.extend(
            ("water", beat.start_ms + 160) for beat in job.beats
            if walker_company.SPRAY.search(beat.text) or walker_company.SIP.search(beat.text)
        )
    if assets.family != "swim":
        # Its feet are heard as they come down: a shoe, a paw, or the foot of a heavy animal.
        kind = "step" if ride.person else "thud" if assets.renderer._limb is not None else "pat"
        with reading_as(_subject_of(assets)):
            events.extend((kind, at) for at in ride.footfalls() if at < length - 80)
    return events


class LayersSceneRenderer:
    draws_part_labels = True  # beside the part, so the assembler adds none
    fits_voice = True  # a scene can be any length, so it ends soon after its voice

    def __init__(
        self, *, encode: Encode = _encoded, processes: int = 1,
        asset_safety: Callable[[bytes], str] | None = None,
    ) -> None:
        self._asset_safety = asset_safety
        self._encode = encode
        # FEAT-101: above 1, ``render_many`` draws scenes in that many processes, kept warm.
        self._processes = processes
        self._pool: ProcessPoolExecutor | None = None
        self.last_report: RenderReport | None = None
        self._lock = threading.Lock()
        self._told_count = 0  # scenes of the journey last staged; 0 when none is told
        self._walks = False  # a walker is drawn, so its real sound is a call, not a horn
        self._scene_sounds: dict[int, list[tuple[str, int]]] = {}
        self._scene_airs: dict[int, str] = {}  # the air of the place each scene is in

    def captions_on_top(self, plan: Any) -> bool:
        """A told journey keeps its road, bridge and anything in the way clear of captions."""

        return self._told_count == len(plan.scenes)

    def takes_call(self, layers: Any) -> bool:
        """Whether the library's call fits what is drawn: a sailing boat has no ship's horn."""

        return not getattr(getattr(layers, "renderer", None), "sailboat", False)

    def soundbed(self, plan: Any, call_sound: bytes | None) -> bytes | None:
        """Mix each scene's air and the sounds of the staged walk into the ambient bed."""

        _LOG.info("layers_soundbed %s", " | ".join(
            f"scene {scene.index} {self._scene_airs.get(scene.index, 'meadow')}: " + ", ".join(
                f"{kind}@{(scene.start_ms + offset) / 1000:.2f}"
                for kind, offset in sorted(self._scene_sounds.get(scene.index, ()), key=lambda e: e[1])
                if kind not in ("train", "high_speed_train") and offset < scene.duration_ms)
            for scene in plan.scenes))
        return bed(
            [(scene.start_ms, scene.duration_ms) for scene in plan.scenes],
            roles_of(len(plan.scenes)), call_sound, whole=self._walks,
            events=[
                (kind, scene.start_ms + offset)
                for scene in plan.scenes for kind, offset in self._scene_sounds.get(scene.index, ())
                if offset < scene.duration_ms
            ],
            airs=[self._scene_airs.get(scene.index, "meadow") for scene in plan.scenes],
        )

    def check_safety_assets(
        self,
        jobs: Sequence[SceneRenderJob],
        *,
        record: Callable[[Sequence[AssetVerdict]], None] | None = None,
        history: Callable[[Sequence[str]], Mapping[str, PictureDecision]] | None = None,
    ) -> None:
        if self._asset_safety is None:
            raise VideoPipelineError("G3_UNKNOWN")
        check_asset_grid(self._asset_tiles(jobs), self._asset_safety, record, history)

    def motion_family(self, jobs: Sequence[SceneRenderJob]) -> str | None:
        """How the drawn subject moves in this video; ``None`` when its parts were not read."""

        return _assets_of(jobs[0]).family if jobs else None

    def composed_assets(self, jobs: Sequence[SceneRenderJob]) -> tuple[ComposedAsset, ...]:
        """Every background and prop the scenes compose, once each, in order of first use."""

        found: dict[tuple[str, str], ComposedAsset] = {}
        for tile in self._asset_tiles(jobs):
            found.setdefault((tile.kind, tile.sha256), ComposedAsset(tile.kind, tile.sha256))
        return tuple(found.values())

    def _asset_tiles(self, jobs: Sequence[SceneRenderJob]) -> list[AssetTile]:
        tiles: list[AssetTile] = []
        self._scene_sounds.clear()
        self._scene_airs.clear()
        place_before: str | None = None
        things_before: frozenset[str] | None = None
        for job in jobs:
            # The same staging as the drawing of the scene, so the checked set is the composed set.
            renderer, _scene, setting = self._staged(job)
            assets = _assets_of(job)
            self._walks = assets.walker is not None
            self._scene_airs[job.scene.index] = air_of(
                next((word.narration for word in job.words if word.index == job.scene.index), ""),
                None if setting is None else setting.stage.place,
                under_water=assets.family == "swim",
            )
            if renderer.wagon_art is not None:
                tiles.append(picture_tile("PROP", renderer.wagon_art))
            if renderer.train_kind:
                start = round(renderer.ride.intro_ms) if isinstance(renderer.ride, VehicleRide) else 0
                step = 270 if renderer.train_kind == "high_speed_train" else 410
                self._scene_sounds[job.scene.index] = [
                    (renderer.train_kind, offset)
                    for offset in range(start, job.scene.duration_ms, step)
                ]
            if isinstance(renderer.ride, WalkStory):
                self._scene_sounds[job.scene.index] = _heard_things(renderer.ride, job, assets)
                # The air of the place the journey shows: no pond's water heard in the forest.
                self._scene_airs[job.scene.index] = air_of(
                    next((word.narration for word in job.words
                          if word.index == job.scene.index), ""),
                    str(renderer.ride.name).removesuffix("_sunset"),
                )
            # What the words themselves tell of is heard as they are said, whatever the subject.
            self._scene_sounds[job.scene.index] = told_sounds.joined(
                self._scene_sounds.get(job.scene.index, ()),
                told_sounds.heard(job.beats, job.scene.duration_ms),
            )
            if isinstance(renderer.ride, ToldStory):
                self._told_count = renderer.ride.count
                # The story composes its own places and the redrawn sides, no drawn set.
                tiles.extend(
                    picture_tile(
                        "BACKGROUND"
                        if assets.walker is not None
                        or name.startswith(("road", "bridge", "sunset"))
                        else "PROP", picture
                    )
                    for name, picture in sorted(renderer.ride.plates.items())
                )
                tiles.extend(
                    picture_tile("PROP", picture)
                    for _name, picture in sorted((assets.views or {}).items())
                )
                if assets.design is not None:
                    tiles.append(picture_tile("PROP", assets.design))
                continue
            if setting is not None and renderer.stagecraft:
                # What is heard on the beats the picture shows (the landing, a thing that comes,
                # a word, another place, the end).
                ride = renderer.ride
                place = setting.plate or setting.stage.place
                beats = stagecraft.beats_of(
                    _scene, setting.things, intro_ms=ride.intro_ms if ride is not None else 0.0,
                    new_place=place_before is not None and place != place_before,
                    fresh=frozenset() if things_before is None
                    else frozenset(t.name for t in setting.things) - things_before,
                )
                place_before = place
                things_before = frozenset(t.name for t in setting.things)
                self._scene_sounds.setdefault(job.scene.index, []).extend(
                    stagecraft.sounds_of(beats, job.scene.duration_ms)
                )
            backdrop = setting.backdrop if setting is not None else renderer._backdrop
            if backdrop is None:
                if renderer._background is not None:
                    tiles.append(picture_tile("BACKGROUND", renderer._background))
            else:
                tiles.append(backdrop_tile(backdrop))
                if backdrop.front is not None:
                    tiles.append(picture_tile("BACKGROUND", backdrop.front))
            if setting is not None:
                tiles.extend(picture_tile("PROP", prop.picture) for prop in setting.things)
            # The model's redraw of a vehicle is a made picture: it is checked like a prop. The
            # child's own drawing that the story opens on is the input, as before, not a made one.
            if assets.design is not None:
                tiles.append(picture_tile("PROP", assets.design))
        return tiles

    def render(self, job: SceneRenderJob) -> SceneClip:
        renderer, frames = self.frames_of(job)
        encode = encode_text_free_pair_clip if job.text_free_check else self._encode
        video = encode(frames, size=renderer.size, fps=renderer.fps)
        text_free_video = None
        if job.text_free_check:
            clean, clean_frames = self.frames_of(job, hide_text=True)
            text_free_video = encode(clean_frames, size=clean.size, fps=clean.fps)
        self.last_report = renderer.report
        final = renderer.size == SIZE and renderer.fps == FPS
        return SceneClip(
            job.scene.index, video, job.scene.target_frames, final=final,
            drawn_text=tuple(renderer.report.drawn_text),
            dropped_labels=len(renderer.report.dropped_labels),
            text_free_video=text_free_video,
            text_mask_regions=(
                tuple(renderer.report.text_mask_regions) if job.text_free_check else None
            ),
        )

    def prepared_subject(self, job: SceneRenderJob) -> Subject:
        return subject_of(_assets_of(job))

    def render_many(
        self,
        jobs: Sequence[SceneRenderJob],
        *,
        on_done: Callable[[int], None] | None = None,
        check: Callable[[], None] | None = None,
    ) -> list[SceneClip]:
        """Every scene of a video, at the same time when processes are given. ``on_done`` hears each
        finished scene; ``check`` may raise to stop the work."""

        for job in jobs:
            _assets_of(job)
        jobs = self._prepare_crossings(jobs)
        clips: dict[int, SceneClip] = {}
        started = time.monotonic()

        def finished(index: int, clip: SceneClip) -> None:
            clips[index] = clip
            # Seconds since the batch began: scenes drawn side by side share this clock.
            _LOG.info(
                "layers_scene_drawn scene=%d done=%d/%d elapsed_s=%.1f processes=%d cpus=%s",
                index, len(clips), len(jobs), time.monotonic() - started,
                self._processes, os.cpu_count(),
            )
            if on_done is not None:
                on_done(index)

        if self._processes > 1 and len(jobs) > 1:
            try:
                self._spread(jobs, finished, check)
            except (BrokenProcessPool, OSError, pickle.PicklingError) as error:
                _LOG.warning("layers_render_pool_lost error=%s", type(error).__name__)
                self.close()
        for job in jobs:
            if job.scene.index not in clips:
                if check is not None:
                    check()
                finished(job.scene.index, self.render(job))
        return [clips[job.scene.index] for job in jobs]

    _prepare_crossings = engine_crossings._prepare_crossings

    def frames_of(
        self, job: SceneRenderJob, *, hide_text: bool = False,
    ) -> tuple[LayerRenderer, Iterable[Image.Image]]:
        """A scene's own renderer and the frames it draws."""

        renderer, scene, setting = self._staged(job)
        renderer.hide_text = hide_text
        renderer.record_text_regions = job.text_free_check and not hide_text
        enter, leave = _crossings_of(job, setting)
        return renderer, _reading(_subject_of(_assets_of(job)), renderer.frames(
            scene, setting, enter=enter, leave=leave, start_ms=job.scene.start_ms,
        ))

    def last_picture(self, job: SceneRenderJob) -> Image.Image | None:
        """The full closing frame, when this scene has a setting."""

        renderer, scene, setting = self._staged(job)
        if setting is None:
            return None
        enter, leave = _crossings_of(job, setting)
        with reading_as(_subject_of(_assets_of(job))):
            return renderer.last_frame(
                scene, setting, enter=enter, leave=leave, start_ms=job.scene.start_ms,
            )

    def close(self) -> None:
        needs_report()  # a missing library picture is reported loudly, never hidden
        with self._lock:
            pool, self._pool = self._pool, None
        if pool is not None:
            pool.shutdown(wait=False, cancel_futures=True)

    _served = staging_poultry._served

    _serve_run = staging_poultry._serve_run

    def _chained(
        self, jobs: list[SceneRenderJob],
        staged: list[tuple[LayerRenderer, LayerScene, Setting | None]],
        kept: Sequence[SharedView | None], held: Sequence[bool],
        shared: Sequence[SharedView | None], *, served: bool = False, again: bool = False,
    ) -> None:
        """Each held scene starts where the one before it ends; with ``served`` the scenes keep
        the food served in them while that is worked out, otherwise their things are those of
        their view (``kept``) and the food is served afterwards. ``again`` keeps where they
        start and only takes the food away, to be served anew."""

        for i, view in enumerate(kept):
            start_at = _assets_of(jobs[i]).start_at if again else None
            if i and held[i - 1] and not again:
                before = self._staged(jobs[i - 1])
                if before[2] is not None:
                    start_at = before[0].end_position(before[1], before[2])
            assets = _assets_of(jobs[i])
            if view is not None or start_at is not None or assets.start_at is not None:
                things = assets.shared if served else (view or shared[i])
                jobs[i] = replace(jobs[i], layers=replace(
                    assets, shared=things, start_at=start_at,
                ))
                staged[i] = self._staged(jobs[i])

    def _staged(self, job: SceneRenderJob) -> tuple[LayerRenderer, LayerScene, Setting | None]:
        with reading_as(_subject_of(_assets_of(job))):
            renderer, scene, setting = self._staged_as_subject(job)
        if (setting is not None and renderer.stagecraft and not setting.blur
                and not isinstance(renderer.ride, ToldStory)
                and (renderer.taxis or _assets_of(job).family == "boat")):
            # An aeroplane's airfield and a vessel's water live too, flat under it: clouds
            # drift over the one, the water ripples, and the sun turns.
            lived = living.alive(setting.backdrop)
            if lived is not setting.backdrop:
                setting = replace(setting, backdrop=lived, _kept={})
        if (setting is not None and renderer.stagecraft and not setting.blur
                and not isinstance(renderer.ride, ToldStory)
                and not (renderer.train or renderer.taxis)
                and _assets_of(job).family not in ("swim", "boat", "wings")):
            # The painted place lives as the road of a ride does: sky, far land and ground.
            if setting.plate in living.ROOMS and setting.backdrop.place != setting.plate:
                # The room seen is a room, whatever place the scene was staged for: no grass
                # grows on its floor and no wind blows in it.
                setting = replace(
                    setting, backdrop=replace(setting.backdrop, place=setting.plate), _kept={})
            dry_day = setting.stage.light == "day" and not setting.rain
            birds = dry_day and scene.effect != "rain"
            lived = setting.backdrop
            if setting.stage.light == "day":
                # A place the library keeps in layers for a subject that stays in it: the
                # layers, each going its own way under the camera, not the one flat picture.
                lived = living.standing(lived, setting.plate or setting.stage.place, birds=birds)
            lived = living.alive(lived, birds=birds)
            if lived is not setting.backdrop:
                setting = replace(setting, backdrop=lived, _kept={})
            if isinstance(lived, living.LivingBackdrop):
                place = setting.plate or setting.stage.place
                near = PictureLibrary(
                    subject=subject_folder(_assets_of(job).name),
                ).foreground(place, green=place in living.GREEN)
                # A corner of a table that stays put before a room reads as stuck on the glass.
                if near is not None and place not in living.ROOMS:
                    # Laid out by the place, not the scene: a cut that stays there moves nothing.
                    setting = replace(setting, near=near, near_way=sum(map(ord, place)))
        return renderer, scene, setting

    def _staged_as_subject(
        self, job: SceneRenderJob,
    ) -> tuple[LayerRenderer, LayerScene, Setting | None]:
        assets = _assets_of(job)
        beats = job.beats
        if assets.renderer._plant:
            beats = plant_beats(beats, assets.parts)
        scene = plan_scene(
            beats=beats,
            subject=subject_of(assets),
            duration_ms=round(job.scene.target_frames * 1000 / FPS),
            age_months=job.age_months,
            is_first=job.scene.index == 1,
            is_last=job.scene.index == job.scene_count,
        )
        scene = water_words(scene, beats, assets.family)
        renderer = copy.copy(assets.renderer)  # a scene's state stays out of the prepared one
        renderer._face_points = dict(renderer._face_points)
        renderer._pushes = assets.pushes
        renderer._begins_at = assets.start_at
        renderer._goes_home = assets.goes_home
        renderer._turn_views = (
            dict(assets.views or {}) if assets.family == "wheels" and assets.walker is None
            and not (renderer.train or renderer.taxis or assets.pedalled) else {})
        renderer.text_scene = job.scene.index
        renderer._bell_spans = bell.rung_in(beats)
        renderer.stagecraft = not job.text_free_check
        renderer._fresh = assets.fresh
        renderer._light_right = None
        # 2 in the last scene (the bike is put away), 1 in the one before it (it comes to the shed)
        renderer._parks = (
            int(assets.pedalled) * max(0, job.scene.index - job.scene_count + 2)
        ) if job.scene.index >= job.scene_count - 1 else 0
        spoken = next((word.narration.casefold() for word in job.words
                       if word.index == job.scene.index), "")
        if assets.family == "boat":
            at_dock, people, boxes = cargo_of(spoken)
            renderer._at_dock = _dock_plate(assets, spoken)
            renderer._scene_count = job.scene_count
            # The people the story tells of are aboard from the first scene on the lake.
            told = [cargo_of(word.narration.casefold()) for word in job.words]
            people = people or any(row[1] for row in told)
            boxes = boxes or any(row[2] for row in told)
            # The library's pier plate paints the dock itself: only the people are drawn on top.
            renderer.boat_load = (at_dock and not renderer._at_dock, people, boxes)
        elif assets.renderer.train:
            renderer.rails_told = bool(re.search(r"\b(đường ray|đường sắt|rails?)\b", spoken))
        elif assets.renderer.taxis:
            renderer.boarding = boarding_of(spoken)
        elif assets.family == "swim":
            renderer.fish_swims = bool(re.search(r"\b(bơi|đuôi|swims?|swimming|tail)\b", spoken))
        if renderer._limb is not None:
            # What the words tell a limb on the head to do (drink, raise, wave).
            renderer._limb_spans = trunk_spans(job.beats, scene.duration_ms)
        renderer.expected_drawn_text = job.expected_drawn_text
        renderer.daylight = daylight_of(job.words, job.scene.index)
        setting = setting_of(
            assets, job.words, job.scene.index, renderer.size, job.beats, scene.duration_ms,
        )
        if setting is not None and assets.shared is not None:
            view = assets.shared
            # What the words have the subject carry (or take up) stays so in the shared view.
            holds = {t.name: (t.carried, t.picked) for t in setting.things
                     if t.carried or t.picked}
            shared_things = tuple(
                replace(t, carried=holds[t.name][0], picked=holds[t.name][1])
                if t.name in holds else t for t in view.things
            )
            setting = replace(
                setting, things=shared_things, zoom=view.zoom, pan=view.pan, camera=view.camera,
                horizontal_inset=view.horizontal_inset, _kept={},
            )
        if setting is not None and assets.swim is not None:
            setting = replace(setting, swim=assets.swim, things=assets.swim.things, _kept={})
        renderer.ride, setting = ride_of(
            assets, scene, setting, job.scene.index, job.scene_count,
            None if setting is None else setting.stage.light,
            spoken,
        )
        story = story_of(assets, job, setting)
        if story is not None:
            renderer.ride = story
        if renderer.ride is not None and not assets.pedalled:  # a rider would be left behind
            renderer.ride.turn_views = dict(assets.views or {})
        if assets.renderer.taxis and setting is not None:
            renderer.boarding, renderer._parked, renderer._gate = _at_the_gate(
                assets, job, setting, spoken, renderer.boarding, scene.duration_ms)
        return renderer, scene, setting

    def _spread(
        self,
        jobs: Sequence[SceneRenderJob],
        finished: Callable[[int, SceneClip], None],
        check: Callable[[], None] | None,
    ) -> None:
        with self._lock:
            if self._pool is None:
                # ``spawn``: a fork beside the pipeline's threads can deadlock.
                self._pool = ProcessPoolExecutor(
                    max_workers=self._processes, mp_context=multiprocessing.get_context("spawn")
                )
            pool = self._pool
        waiting = {
            pool.submit(_drawn_elsewhere, self._encode, job): job.scene.index for job in jobs
        }
        pending = set(waiting)
        try:
            while pending:
                if check is not None:
                    check()
                done, pending = wait(pending, timeout=_POLL_SECONDS, return_when=FIRST_COMPLETED)
                for future in done:
                    finished(waiting[future], future.result())
        finally:
            for future in pending:
                future.cancel()


def _assets_of(job: SceneRenderJob) -> LayerAssets:
    if not isinstance(job.layers, LayerAssets):
        raise VideoPipelineError("VIDEO_SCENE_RENDER_INPUT_INVALID")
    return job.layers


def _crossings_of(job: SceneRenderJob, setting: Setting | None) -> tuple[bool, bool]:
    """Use only decisions prepared with both scenes available."""
    return _assets_of(job).crossings if setting is not None else (False, False)


def _drawn_elsewhere(encode: Encode, job: SceneRenderJob) -> SceneClip:
    return LayersSceneRenderer(encode=encode).render(job)


__all__ = [
    "BACKGROUND", "PAINTED", "PAINTED_THINGS", "PICTURES", "SIZE", "LayerAssets",
    "LayersScenePreparation",
    "LayersSceneRenderer", "rains_now", "setting_of", "subject_of",
]
