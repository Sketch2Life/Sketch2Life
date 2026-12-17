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
import pickle
import threading
from collections.abc import Callable, Iterable, Mapping, Sequence
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from concurrent.futures.process import BrokenProcessPool
from dataclasses import dataclass, replace
from functools import partial
from pathlib import Path
from typing import Any, Final

from PIL import Image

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
from sketch2life.domain.layer_stage import SceneWords, Stage, plan_stages, things_named
from sketch2life.domain.safety_receipt import PictureDecision
from sketch2life.infrastructure.story_video.ffmpeg_assembler import encode_text_free_pair_clip
from sketch2life.infrastructure.story_video.layers.core.art import (
    SubjectArt,
)
from sketch2life.infrastructure.story_video.layers.core.backdrop import Picture
from sketch2life.infrastructure.story_video.layers.core.daylight import daylight_of
from sketch2life.infrastructure.story_video.layers.core.encoder import encode_mp4
from sketch2life.infrastructure.story_video.layers.core.painted import (
    PictureStudio,
    ScenePictures,
)
from sketch2life.infrastructure.story_video.layers.core.parts import (
    PartMask,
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
    Setting,
    evening_sky,
    graded,
    is_toy,
    laid_out_width,
    setting_for,
)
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
from sketch2life.infrastructure.story_video.layers.families.vehicle.mover import VehicleMover
from sketch2life.infrastructure.story_video.layers.families.vehicle.story import (
    VehicleRide,
)
from sketch2life.infrastructure.story_video.layers.families.walker.journey import (
    WALKER_PLACES,
    WalkStory,
)
from sketch2life.infrastructure.story_video.layers.scene import crossing_plan as engine_crossings
from sketch2life.infrastructure.story_video.layers.scene import making as engine_making
from sketch2life.infrastructure.story_video.layers.scene.carrying import (
    carried,
)
from sketch2life.infrastructure.story_video.layers.scene.crossing_plan import _TRAVELLERS
from sketch2life.infrastructure.story_video.layers.scene.dressing import (
    _carrying,
    _is_raindrops,
    _revealed,
    _with_goal,
    _with_green_leaves,
)
from sketch2life.infrastructure.story_video.layers.scene.gestures import (
    gesture_spans,
    sound_spans,
)
from sketch2life.infrastructure.story_video.layers.scene.renderer import LayerRenderer, RenderReport
from sketch2life.infrastructure.story_video.layers.scene.ride_sound import bed
from sketch2life.infrastructure.story_video.layers.scene.ride_story import RideStory, roles_of
from sketch2life.infrastructure.story_video.layers.scene.shared_views import SharedView
from sketch2life.infrastructure.story_video.layers.scene.transitions import SceneEdge
from sketch2life.infrastructure.story_video.layers.scene.verbs import (
    goes_round,
    travel_spans,
    travels,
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
    goes_home: bool = False  # the scene ends with the subject going into its home
    # A vehicle's drawing as the child made it, for the opening, and where the vehicle is on it.
    card: Image.Image | None = None
    card_box: tuple[float, float, float, float] = (0.0, 0.0, 1.0, 1.0)
    design: Image.Image | None = None  # the model's clean redraw the subject was cut from
    # With painted places the story is told over a rolling world, with the redrawn sides.
    views: Mapping[str, Image.Image] | None = None
    plates: Mapping[str, Image.Image] | None = None
    walker: Any | None = None  # a redrawn person or animal, ready for the journey


def ride_of(
    assets: LayerAssets, scene: LayerScene, setting: Setting | None, index: int, count: int,
    light: str | None,
) -> tuple[VehicleRide | None, Setting | None]:
    """What a scene of a vehicle's story adds, by its place in the story: the opening from the
    drawing, the bridge in the last but one scene on a road, the sunset at the end. A scene that
    points at parts keeps its road level, so that its labels stay where the parts are.
    """

    if assets.family != "wheels" or setting is None or count < 1:
        return None, setting
    first, last = index == 1, index == count
    still = all(event.template == "move" for event in scene.events)
    bridge = (not first and not last and index == max(2, count - 1) and still
              and setting.stage.place == "road")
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
        sunset=last and count > 1 and light not in ("evening", "night"),
    )
    return ride, setting


def story_of(assets: LayerAssets, job: SceneRenderJob) -> RideStory | None:
    """The scene of a journey over painted places, for a redrawn vehicle, person or animal;
    ``None`` keeps the drawn set.
    """

    if assets.plates is None or assets.design is None:
        return None
    if assets.walker is not None:
        return _journey(assets, job, assets.walker)
    if assets.family != "wheels":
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
    return _journey(assets, job, VehicleMover(side, wheels, assets.views))


def _journey(assets: LayerAssets, job: SceneRenderJob, traveller: Any) -> RideStory:
    assert assets.plates is not None
    index, right = job.scene.index, assets.facing == "right"
    story: Callable[..., RideStory] = RideStory
    if assets.walker is not None:  # places of its own kind, never the road
        story = partial(
            WalkStory, places=WALKER_PLACES[assets.family or "person"],
            said={said.index: said.narration for said in job.words},
            where={said.index: said.setting for said in job.words},
            moves={
                said.index: said.proposed.action if said.proposed else None for said in job.words
            },
            beats=job.beats,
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
    for scene, stage in zip(words, stages, strict=True):
        if scene.index == index:
            pictures = _with_green_leaves(
                _with_goal(assets, words, index, size), scene.narration, size,
            )
            props = pictures.props if pictures else ()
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
                spoken = scene.narration.casefold()
                playing = playing or any(word in spoken for word in ("m\u1ed5", "peck"))
                if playing and toy is None and scene.part is None and (
                    "ball" in spoken or "b\u00f3ng" in spoken
                ):
                    stage = replace(stage, action="play", goal="ball", things=("ball",))
            if scene.part is None and toy is not None and playing:
                stage = replace(stage, action="play", goal=toy.name)
            if scene.directed and stage.action == "go_to":
                target = next((prop for prop in props if prop.side == "right"), None)
                if target is not None:
                    stage = replace(stage, goal=target.name)
                elif assets.family in ("person", "wings", "swim", "wheels") and stage.things:
                    stage = replace(stage, goal=stage.things[0])
                else:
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
                )
            if gestures and not spans and stage.action in ("cross", "leave"):
                # The words tell what it does where it stands: it does not walk away meanwhile.
                stage = replace(stage, action="stay", goal=None)
            if gestures and not spans and stage.action == "go_to" and gestures[0][0] >= 900:
                # It is at the thing before the words tell what it does there: a walk hides
                # what is done where it stands.
                # It sets off as soon as the scene's words begin.
                arrived = gestures[0][0] - 100
                spans = ((0, min(arrived, 2 * _ARRIVING_MS), "walk"),)
                if is_toy(stage.goal or ""):
                    # It has found what it looked for: it looks down at it as it gets there,
                    # and for a while after.
                    reached = spans[0][1]
                    look = (max(0, reached - 600), min(reached + 1_200, duration_ms), "spot")
                    gestures = tuple(sorted((look, *gestures)))
            # Rain falls over the whole frame when the words say so; a painted raindrops prop
            # alone is a small patch of drops, so it is replaced by the rain, or dropped.
            raining = (
                scene.directed and scene.setting.casefold().startswith("rain ")
            ) or (
                any(word in scene.narration.casefold() for word in ("mưa", "rain"))
                # Shelter from the rain is told, not rain: none falls on the one that keeps dry.
                and "tránh mưa" not in scene.narration.casefold()
            )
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
            setting = setting_for(
                stage, index, size, key=assets.drawing_sha256,
                facing=assets.renderer.profile or assets.facing,
                pictures=assets.pictures, painted_things=assets.things,
                painted=pictures,
                landing=landing,
                # A walker that the words send round a thing passes behind it.
                round_goal=assets.family == "legs" and bool(spans) and any(
                    goes_round(beat.text) for beat in beats
                ),
                rain=raining,
                bird=assets.renderer._bird,
                plant=assets.renderer._plant,
                subject_width=laid_out_width(
                    assets.renderer._subject.width, stage.view, assets.family == "wheels",
                ),
                rolls=assets.family == "wheels",
            )
            setting = replace(
                setting, in_the_way=_in_the_way(assets, words, stages, size),
            )
            if spans and setting.stage.action in ("cross", "go_to"):
                setting = replace(setting, travel=spans)
            gestures = _with_pecks(assets.renderer, gestures, beats, duration_ms)
            if gestures:
                setting = replace(setting, gestures=gestures)
            if assets.family == "legs" and duration_ms and scene.part is None:
                sounds = _with_call(
                    assets.renderer, sound_spans(beats, duration_ms), beats, duration_ms,
                )
                setting = replace(setting, sounds=sounds)
            pointing = any(beat.part is not None or beat.kind == "PART" for beat in beats)
            # The camera moves in on a person only while it stays where it is: moving in while
            # it walks across reads as the person growing.
            walking = assets.family == "person" and bool(setting.travel)
            if (scene.directed and scene.part is None and not pointing and not walking
                    and assets.family in ("legs", "person") and not assets.renderer._bird):
                setting = replace(setting, camera=CAMERA[setting.stage.view])
            if carrier and duration_ms:
                setting = _revealed(setting, assets, words, index, beats, size)
                if load is not None:
                    setting = _carrying(setting, load, scene.narration)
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


def _one_place(
    asked: Sequence[tuple[str, Any, str]], painted: Sequence[ScenePictures],
) -> list[ScenePictures]:
    """A place shown again at another time of day is the same picture in that light, not
    another painting of it: the garden of the morning is the garden of the evening.
    """

    by_day: dict[str, Image.Image] = {}
    for (_drawing, direction, light), scene in zip(asked, painted, strict=True):
        place = direction.get("background_en")
        if light == "day" and scene.background is not None and isinstance(place, str):
            by_day.setdefault(place, scene.background)
    shown = []
    for (_drawing, direction, light), scene in zip(asked, painted, strict=True):
        first = by_day.get(direction.get("background_en"))
        if light in GRADED_LIGHTS and first is not None:
            lit = evening_sky(first) if light == "evening" else graded(first, light)
            scene = replace(scene, background=lit.convert("RGB"))
        shown.append(scene)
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
    ) -> None:
        self._designer = designer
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
        layers = self._job_assets(job)
        pictured = None
        if self._studio is not None and job.direction is not None:
            pictured = self._studio.scene(job.drawing_sha256, job.direction, job.light)
        return self._prepared(layers, pictured)

    def prepare_many(self, jobs: Sequence[ScenePrepJob]) -> list[PreparedScene]:
        if self._studio is None:
            return [self.prepare(job) for job in jobs]
        self._parts_unavailable = False
        layers = [self._job_assets(job) for job in jobs]
        asked = [
            (job.drawing_sha256, job.direction, job.light)
            for job in jobs if job.direction is not None
        ]
        # A failed reading means the models are not answering: no painting is waited for. The
        # props the engine draws itself need no model, so every scene still gets its own things.
        # A failed cut alone (a cold cutter) stops neither.
        painted = (
            self._studio.drawn(asked) if self._parts_unavailable else self._studio.scenes(asked)
        )
        # Every scene knows the props of the others: a story's goal is shown where it is reached.
        painted = _one_place(asked, painted)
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

    def _job_assets(self, job: ScenePrepJob) -> tuple[LayerAssets, bytes]:
        return self.assets(
            job.drawing_png, job.drawing_sha256, job.subject_boxes, job.subject_labels,
            job.main_entity_id,
        )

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
            self._studio.ahead(job.drawing_sha256, job.direction, job.light)

    def assets(
        self,
        drawing_png: bytes,
        drawing_sha256: str,
        boxes: Mapping[str, Sequence[int]],
        labels: Mapping[str, str],
        main: str,
    ) -> tuple[LayerAssets, bytes]:
        """The layers of a drawing's main subject and a still of them, made once per drawing."""

        box = boxes.get(main)
        if not drawing_png or box is None:
            raise VideoPipelineError("VIDEO_SCENE_PREPARE_INPUT_INVALID")
        secondary = tuple(tuple(value) for name, value in sorted(boxes.items()) if name != main)
        key = (drawing_sha256, tuple(box), main, secondary)
        with self._lock:
            if key not in self._kept:
                if len(self._kept) >= _REMEMBERED:
                    self._kept.pop(next(iter(self._kept)))
                self._kept[key] = self._made(
                    drawing_png, drawing_sha256, tuple(box), labels.get(main, ""), secondary
                )
            return self._kept[key]

    _made = engine_making._made

    _parts = engine_making._parts


def _encoded(frames: Iterable[Image.Image], *, size: tuple[int, int], fps: int) -> bytes:
    return encode_mp4(frames, size=size, fps=fps, timeout=600)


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

    def captions_on_top(self, plan: Any) -> bool:
        """A told journey keeps its road, bridge and anything in the way clear of captions."""

        return self._told_count == len(plan.scenes)

    def soundbed(self, plan: Any, call_sound: bytes | None) -> bytes | None:
        """The bed of sound under a told journey; ``None`` for every other video."""

        if self._told_count != len(plan.scenes):
            return None
        return bed(
            [(scene.start_ms, scene.duration_ms) for scene in plan.scenes],
            roles_of(len(plan.scenes)), call_sound,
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
        for job in jobs:
            # The same staging as the drawing of the scene, so the checked set is the composed set.
            renderer, _scene, setting = self._staged(job)
            assets = _assets_of(job)
            if isinstance(renderer.ride, RideStory):
                self._told_count = renderer.ride.count
                # The story composes its own places and the redrawn sides, no drawn set.
                tiles.extend(
                    picture_tile(
                        "BACKGROUND" if assets.walker is not None or name.startswith(("road", "bridge", "sunset"))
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
            backdrop = setting.backdrop if setting is not None else renderer._backdrop
            if backdrop is None:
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

        def finished(index: int, clip: SceneClip) -> None:
            clips[index] = clip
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
        return renderer, renderer.frames(
            scene, setting, enter=enter, leave=leave, start_ms=job.scene.start_ms,
        )

    def last_picture(self, job: SceneRenderJob) -> Image.Image | None:
        """The full closing frame, when this scene has a setting."""

        renderer, scene, setting = self._staged(job)
        if setting is None:
            return None
        enter, leave = _crossings_of(job, setting)
        return renderer.last_frame(
            scene, setting, enter=enter, leave=leave, start_ms=job.scene.start_ms,
        )

    def close(self) -> None:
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
        renderer = copy.copy(assets.renderer)  # a scene's state stays out of the prepared one
        renderer._pushes = assets.pushes
        renderer._begins_at = assets.start_at
        renderer._goes_home = assets.goes_home
        renderer.text_scene = job.scene.index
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
            setting = replace(
                setting, things=view.things, zoom=view.zoom, pan=view.pan, camera=view.camera,
                horizontal_inset=view.horizontal_inset, _kept={},
            )
        renderer.ride, setting = ride_of(
            assets, scene, setting, job.scene.index, job.scene_count,
            None if setting is None else setting.stage.light,
        )
        story = story_of(assets, job)
        if story is not None:
            renderer.ride = story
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
    "LayersSceneRenderer", "setting_of", "subject_of",
]
