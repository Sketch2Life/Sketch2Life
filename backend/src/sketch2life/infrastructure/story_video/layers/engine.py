"""The ``layers`` video engine behind the pipeline's ports (FEAT-099 P5).

Preparation finds the child's subject in the drawing, asks where its parts are (when a reader and a
cutter are given) and chooses its place; this happens once per drawing. Rendering plans each scene
from the facts spoken in it, sets it where the script's words say and draws it on the CPU. A model
that cannot answer only means that the subject moves as a whole.
"""

from __future__ import annotations

import copy
import io
import logging
import math
import multiprocessing
import pickle
import threading
from collections.abc import Callable, Iterable, Mapping, Sequence
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from concurrent.futures.process import BrokenProcessPool
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any, Final

from PIL import Image, ImageChops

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
from sketch2life.domain.layer_places import place_for
from sketch2life.domain.layer_profiles import PROFILES, STILL, profile_for_subject
from sketch2life.domain.layer_rig import PART_CONCEPTS, antennae_among, facing_of
from sketch2life.domain.layer_scene import Beat, LayerScene, Subject, plan_scene
from sketch2life.domain.layer_stage import SceneWords, plan_stages
from sketch2life.domain.safety_receipt import PictureDecision
from sketch2life.infrastructure.story_video.ffmpeg_assembler import encode_text_free_pair_clip
from sketch2life.infrastructure.story_video.layers.art import (
    SubjectArt,
    bird_beak,
    bird_subject_mask,
    clean_subject_mask,
    cut_subject,
    outlined_subject_mask,
    person_parts,
    photo_paper_bounds,
    photo_subject_mask,
    plant_subject_mask,
    vehicle_subject,
    window_around,
)
from sketch2life.infrastructure.story_video.layers.backdrop import Picture, backdrop_for
from sketch2life.infrastructure.story_video.layers.bend import build_bending_rig
from sketch2life.infrastructure.story_video.layers.cutout import (
    clean_masks,
    fill_joint_gaps,
    pieces_of,
)
from sketch2life.infrastructure.story_video.layers.encoder import encode_mp4
from sketch2life.infrastructure.story_video.layers.goals import props_for
from sketch2life.infrastructure.story_video.layers.painted import (
    PaintedProp,
    PictureStudio,
    ScenePictures,
)
from sketch2life.infrastructure.story_video.layers.parts import (
    PartMask,
    binary,
    cropped,
    part_boxes_from_masks,
    plant_part_boxes,
    plant_part_in,
)
from sketch2life.infrastructure.story_video.layers.renderer import (
    LayerRenderer,
    RenderReport,
    _water_band_level,
    sized_subject,
)
from sketch2life.infrastructure.story_video.layers.safety_grid import (
    AssetTile,
    backdrop_tile,
    check_asset_grid,
    picture_tile,
)
from sketch2life.infrastructure.story_video.layers.setting import VIEW_SIZE, Setting, setting_for
from sketch2life.infrastructure.story_video.layers.things import thing_picture, things_for
from sketch2life.infrastructure.story_video.layers.verbs import travel_spans, travels
from sketch2life.infrastructure.svg.recipe_guide import find_recipe

_LOG = logging.getLogger(__name__)
SIZE: Final = (1280, 720)
BACKGROUND: Final = "SET"  # the world is drawn or taken from the reviewed set
PAINTED: Final = "AI"  # FEAT-101: painted for this scene and looked at before use
PICTURES: Final = Path(__file__).resolve().parents[3] / "resources" / "video_backgrounds"
PAINTED_THINGS: Final = PICTURES.with_name("video_things")
_GRID: Final = 20
_SPARE: Final = 0.08  # the model's subject box is widened by this share on every side
_REMEMBERED: Final = 8
_POLL_SECONDS: Final = 0.5  # how often a cancel is looked for while scenes are drawn elsewhere
# How a subject nobody has a drawing recipe for moves, told by what the reading saw.
_BY_FAMILY: Final = {
    "legs": ("travel", "dust"), "wheels": ("travel", "dust"),
    "swim": ("float", "bubbles"), "wings": ("float", "sparkles"),
    "person": ("travel", "none"), "static": ("sway", "leaves"),
}
_QUADRUPEDS: Final = frozenset({
    "cat", "cow", "deer", "dog", "elephant", "goat", "horse", "pig", "rabbit", "turtle", "unicorn",
})
_NOT_FLOWERS: Final = ("hoa tai", "hoa quả", "hoa văn", "hoa đăng", "hoa tuyết", "hoa lửa")
_TRAVELLERS: Final = ("legs", "wheels", "person", "wings", "swim", "boat")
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
    pushes: tuple[tuple[Image.Image, int] | None, tuple[Image.Image, int] | None] = (None, None)


def subject_of(assets: LayerAssets) -> Subject:
    """What a scene plan needs to know about the prepared subject."""

    return Subject(
        assets.name, assets.parts, countable=_COUNTABLE, motion=assets.motion,
        effect=assets.effect, plant=assets.renderer._plant,
    )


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
            pictures = _with_goal(assets, words, index, size)
            props = pictures.props if pictures and pictures.background is not None else ()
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
            if spans and travels(stage.action):
                stage = replace(stage, action="cross", goal=None)
            elif stage.action != "go_to":
                spans = ()
            # Rain falls over the whole frame when the words say so; a painted raindrops prop
            # alone is a small patch of drops, so it is replaced by the rain, or dropped.
            raining = (
                scene.directed and scene.setting.casefold().startswith("rain ")
            ) or any(word in scene.narration.casefold() for word in ("mưa", "rain"))
            if pictures is not None and not raining:
                kept = tuple(prop for prop in pictures.props if not _is_raindrops(prop.name))
                if len(kept) != len(pictures.props):
                    pictures = replace(pictures, props=kept)
            setting = setting_for(
                stage, index, size, key=assets.drawing_sha256, facing=assets.facing,
                pictures=assets.pictures, painted_things=assets.things,
                painted=pictures,
                rain=raining,
                bird=assets.renderer._bird,
                plant=assets.renderer._plant,
                subject_width=math.ceil(assets.renderer._subject.width * VIEW_SIZE[stage.view]),
            )
            if spans and setting.stage.action in ("cross", "go_to"):
                setting = replace(setting, travel=spans)
            return setting
    return None


def _is_raindrops(name: str) -> bool:
    words = name.casefold().replace("_", " ")
    return ("raindrop" in words or "giọt mưa" in words) and "rainbow" not in words


def _with_goal(
    assets: LayerAssets, words: Sequence[SceneWords], index: int, size: tuple[int, int],
) -> ScenePictures | None:
    """What was painted for a scene, with the thing the story sets out to find kept out of it
    until the words say it is there, and standing in it from then on (see ``goals``). When no
    painting of it was made, one drawn by the engine stands in.
    """

    pictures = assets.pictured
    if pictures is None or pictures.background is None:
        return pictures
    props, goal, missing = props_for(words, index, pictures.props, pictures.reserve)
    if missing and goal is not None:
        told = " ".join(
            scene.narration.casefold() for scene in words
            if goal.there_from is not None and scene.index >= goal.there_from
        )
        yellow = goal.thing == "flower" and any(word in told for word in ("vàng", "yellow"))
        painted = None if yellow else (assets.things or {}).get(goal.thing)
        try:
            picture = painted.convert("RGBA") if painted is not None else thing_picture(
                "yellow flower" if yellow else goal.thing, round(size[1] * 0.45),
            )
        except KeyError:  # a thing the engine cannot draw: the scene goes without it
            picture = None
        if picture is not None:
            props = (PaintedProp(goal.thing, "right", "large", picture), *props)
    return replace(pictures, props=props)


def _four_separate_legs(art: SubjectArt, masks: list[PartMask]) -> list[PartMask] | None:
    """Recover a failed or incomplete cut from four distinct, grounded leg strokes."""

    legs = [part.mask for part in masks if part.concept == "leg"]
    if len(legs) not in (1, 2, 4) or art.whole_card:
        return None
    width, height = art.image.size
    # Trace the silhouette at a bounded resolution so a large photo costs the same as a scan.
    sample = art.image.getchannel("A")
    sample.thumbnail((400, 400), Image.Resampling.LANCZOS)
    solid = binary(sample)
    w, h = solid.size
    hints = [binary(mask.resize(solid.size, Image.Resampling.NEAREST)) for mask in legs]
    hint_areas = [hint.histogram()[255] for hint in hints]
    for level in range(58, 74, 2):
        y = round(h * level / 100)
        pieces = pieces_of(solid.crop((0, y, w, h)), 0.15)
        if len(pieces) != 4:
            continue
        boxes = [box for piece in pieces if (box := piece.getbbox()) is not None]
        if len(boxes) != len(pieces) or any(
            top > 1 or bottom + y < 0.88 * h or right - left > 0.14 * w
            for left, top, right, bottom in boxes
        ):
            continue
        traced = []
        for piece in pieces:
            mask = Image.new("L", solid.size)
            mask.paste(piece, (0, y))
            traced.append(mask)
        areas = [piece.histogram()[255] for piece in traced]
        matched = [
            {
                index for index, piece in enumerate(traced)
                if hint_area and ImageChops.darker(piece, hint).histogram()[255] >= min(
                    0.4 * areas[index], 0.7 * hint_area
                )
            }
            for hint, hint_area in zip(hints, hint_areas, strict=True)
        ]
        if any(not match for match in matched) or len(set().union(*matched)) < 2:
            continue
        recovered = [
            PartMask("leg", mask.resize((width, height), Image.Resampling.NEAREST))
            for mask in traced
        ]
        return [part for part in masks if part.concept != "leg"] + recovered
    return None


def _moving_cut(
    art: SubjectArt, family: str | None, offered: Sequence[list[PartMask]], facing: str | None,
    subject: Image.Image, *, bird: bool = False,
) -> list[PartMask]:
    """The first cut whose parts can move; the first one, for pointing at, when none can."""

    def moves(masks: list[PartMask]) -> bool:
        return build_bending_rig(subject, family, masks, art.paper, facing, bird=bird)[1] == "ok"

    if family == "legs":
        for masks in offered:
            if sum(part.concept == "leg" for part in masks) >= 4 and moves(masks):
                return masks
        for masks in offered:
            recovered = _four_separate_legs(art, masks)
            if recovered and moves(recovered):
                return recovered
    if family == "person":
        best, count = None, 0
        for masks in offered:
            rig, _ = build_bending_rig(subject, family, masks, art.paper, facing)
            if rig is not None and len(rig.pieces) > count:
                best, count = masks, len(rig.pieces)
        if best is not None:
            return best
    elif len(offered) > 1:
        for masks in offered:
            if moves(masks):
                return masks
    return list(offered[0]) if offered else []


def _shares(mask: Image.Image) -> tuple[float, float, float, float]:
    left, top, right, bottom = mask.getbbox()
    return left / mask.width, top / mask.height, right / mask.width, bottom / mask.height


def _with_feelers(masks: list[PartMask], subject: str) -> list[PartMask]:
    """The cut with the "legs" that are the animal's feelers named as antennae."""

    legs = [index for index, part in enumerate(masks) if part.concept == "leg"]
    bodies = [_shares(part.mask) for part in masks if part.concept == "body"]
    if not legs or not bodies:
        return masks
    body = (
        min(box[0] for box in bodies), min(box[1] for box in bodies),
        max(box[2] for box in bodies), max(box[3] for box in bodies),
    )
    found = antennae_among([_shares(masks[index].mask) for index in legs], body, subject)
    feelers = {legs[position] for position in found}
    return [
        PartMask("antenna", part.mask, part.hidden) if index in feelers else part
        for index, part in enumerate(masks)
    ]


def _looks(offered: Sequence[list[PartMask]], said: str | None) -> str | None:
    """Which way the subject looks: where its feelers are; else the side the reading names; else,
    when it names none, the side its head is on.
    """

    def side(concept: str) -> str | None:
        for masks in offered:
            boxes = [_shares(part.mask) for part in masks if part.concept == concept]
            if boxes:
                return facing_of({PART_CONCEPTS["head"]: boxes})
        return None

    named = said if said in ("left", "right") else None
    return side("antenna") or named or side("head") or said


def _png(picture: Image.Image) -> bytes:
    out = io.BytesIO()
    picture.save(out, "PNG")
    return out.getvalue()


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
    ) -> None:
        self._studio = studio
        # A scene mostly waits for pictures, so none queues behind another.
        self.parallel = 1 if studio is None else MAX_SCENES
        self._reader = reader
        self._parts_unavailable = False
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
        if self._parts_unavailable:
            return [self._prepared(assets, None) for assets in layers]
        painted = self._studio.scenes([
            (job.drawing_sha256, job.direction, job.light) for job in jobs if job.direction is not None
        ])
        # Every scene knows the props of the others: a story's goal is shown where it is reached.
        every = tuple({
            prop.name: prop for scene in painted for prop in scene.props
        }.values())
        pictures = iter([replace(scene, reserve=every) for scene in painted])
        return [
            self._prepared(assets, next(pictures) if job.direction is not None else None)
            for job, assets in zip(jobs, layers, strict=True)
        ]

    def _job_assets(self, job: ScenePrepJob) -> tuple[LayerAssets, bytes]:
        return self.assets(
            job.drawing_png, job.drawing_sha256, job.subject_boxes, job.subject_labels,
            job.main_entity_id,
        )

    @staticmethod
    def _prepared(layers: tuple[LayerAssets, bytes], pictured: ScenePictures | None) -> PreparedScene:
        assets, still = layers
        background = BACKGROUND
        if pictured is not None and (pictured.background is not None or pictured.props):
            assets, background = replace(assets, pictured=pictured), PAINTED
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

    def _made(
        self, drawing_png: bytes, drawing_sha256: str, box: tuple, label: str,
        secondary: tuple = (),
    ) -> tuple[LayerAssets, bytes]:
        try:
            with Image.open(io.BytesIO(drawing_png)) as opened:
                drawing = opened.convert("RGB")
        except (OSError, ValueError):
            raise VideoPipelineError("VIDEO_SCENE_PREPARE_INPUT_INVALID") from None
        recipe = find_recipe([label]) if label else None
        subject_id = None if recipe is None else recipe.subject_id
        words = set(label.casefold().split())
        person = bool(words & {"girl", "boy", "person", "child", "human", "woman", "man", "người"})
        person = person or any(name in label.casefold() for name in ("bé gái", "bé trai"))
        vessel = (
            subject_id == "boat"
            or bool(words & {"boat", "ship", "sailboat", "canoe", "thuy\u1ec1n"})
            or "t\u00e0u th\u1ee7y" in label.casefold()
        )
        swimmer = subject_id in {"fish", "dolphin", "octopus", "seahorse", "whale"}
        swimmer = swimmer or bool(words & {"fish", "shrimp", "jellyfish", "cá", "tôm", "sứa"})
        plant = subject_id in {"corn", "flower", "leaf", "tree"}
        plant_label = label.casefold().strip()
        plant = plant or bool(words & {"plant", "flower", "tree"}) or (
            plant_label.startswith(("cây ", "bông hoa")) and not plant_label.startswith("cây cầu")
        )
        # A flower called by its kind ("hoa hồng") is a plant too; "hoa tai" and the like are not.
        plant = plant or (
            plant_label.startswith("hoa ") and not plant_label.startswith(_NOT_FLOWERS)
        )
        vehicle = subject_id in {
            "ambulance", "bicycle", "bus", "car", "carriage",
            "scooter", "tractor", "train", "truck",
        } or label.casefold().strip() in {"car", "vehicle"}
        if subject_id in _QUADRUPEDS:
            person = swimmer = plant = vehicle = False
        local_vehicle = vehicle_subject(drawing) if vehicle else None
        paper_bounds = photo_paper_bounds(drawing)
        left, top, right, bottom = (edge / _GRID for edge in box)
        spare_x, spare_y = (right - left) * _SPARE, (bottom - top) * _SPARE
        crop = (
            max(paper_bounds[0], round(max(0.0, left - spare_x) * drawing.width)),
            max(paper_bounds[1], round(max(0.0, top - spare_y) * drawing.height)),
            min(paper_bounds[2], round(min(1.0, right + spare_x) * drawing.width)),
            min(paper_bounds[3], round(min(1.0, bottom + spare_y) * drawing.height)),
        )
        if crop[2] <= crop[0] or crop[3] <= crop[1]:
            crop = paper_bounds
        region = drawing.crop(crop)
        if region.width < 8 or region.height < 8:
            crop = paper_bounds
            region = drawing.crop(crop)
        mask = clean_subject_mask(
            photo_subject_mask(region), crop, drawing.size, box, secondary, _GRID
        )
        local_wheels: list[PartMask] = []
        vehicle_facing = None
        if local_vehicle is not None:
            region = drawing
            mask, local_wheels, vehicle_facing = local_vehicle
        bird = subject_id in {
            "chicken", "dove", "duck", "owl", "parrot", "peacock", "sparrow", "swan",
        }
        bird = bird or (subject_id not in _QUADRUPEDS and bool({"bird", "chim"} & words))
        if local_vehicle is None:
            drawn = mask
            mask = bird_subject_mask(region, mask) if bird else outlined_subject_mask(region, mask)
            if plant and not bird:
                mask = plant_subject_mask(region, drawn, mask)
        frame = mask.getbbox() or (0, 0, *region.size)
        reading, offered = self._parts(region, frame)
        family = None if reading is None or reading.family == "none" else reading.family
        if bird:
            family = "wings"
        elif vessel:
            family = "boat"
        elif vehicle:
            family = "wheels"
        elif person:
            family = "person"
        elif swimmer and family is None:
            family = "swim"
        elif plant:
            family = "static"
        if local_wheels:
            offered.append(local_wheels)
        art = cut_subject(region, mask)
        if not art.whole_card:  # no paper may show where two parts meet
            art = replace(art, image=fill_joint_gaps(art.image, art.paper))
        frame = (0, 0, *region.size) if art.whole_card else mask.getbbox()
        offered = [
            _with_feelers([part for part in cropped(masks, frame) if part.mask.getbbox()], label)
            for masks in offered
        ]
        read_facing = None if reading is None else reading.facing
        local_beak, bird_facing = bird_beak(art) if bird else (None, None)
        named_facing = bird_facing or vehicle_facing or read_facing
        facing = "front" if person else _looks(offered, named_facing)
        if person:
            local_limbs = person_parts(art)
            if local_limbs:
                offered = [
                    [*parts, *(limb for limb in local_limbs if not any(
                        part.concept == limb.concept for part in parts
                    ))]
                    for parts in offered
                ]
                offered.append(local_limbs)
        # Four-legged animals and winged subjects share the established character size.
        four_legs = family == "legs" and any(
            sum(part.concept == "leg" for part in candidate) == 4 for candidate in offered
        )
        scale = 0.68 if (
            family == "wings" or ((subject_id in _QUADRUPEDS or four_legs) and not art.whole_card)
        ) else 1.0
        masks = _moving_cut(
            art, family, offered, facing, sized_subject(art, self._size, scale), bird=bird,
        )
        if local_beak is not None and not any(part.concept == "beak" for part in masks):
            masks.append(local_beak)
        if vessel:
            motion, effect = "sway", "clouds"
        elif bird:
            motion, effect = "float", "none"
        elif family in ("person", "static"):
            motion, effect = _BY_FAMILY[family]
        elif swimmer and family == "swim":
            motion, effect = _BY_FAMILY["swim"]
        elif subject_id in PROFILES:
            motion, effect = profile_for_subject(subject_id)
        else:
            motion, effect = _BY_FAMILY.get(family or "", STILL)
        place = place_for(effect, motion, family)
        parts = (
            part_boxes_from_masks(
                clean_masks(art.image, masks, art.paper), (0, 0, *art.image.size)
            )
            if masks
            else {}
        )
        if family == "legs" and len(parts.get(PART_CONCEPTS["leg"], ())) == 3:
            motion = "hop"  # three legs have no walk
        rooted = plant and family == "static"
        if rooted and subject_id not in ("corn", "leaf") and not art.whole_card:
            # Plants only: the trunk and the crown are read from the outline, to be pointed at.
            flower = subject_id == "flower" or bool(words & {"hoa", "flower"})
            parts = {**plant_part_boxes(art.image, flower=flower), **parts}
        renderer = LayerRenderer(
            art,
            family=family,
            bird=bird,
            parts=parts,
            masks=masks,
            facing=facing,
            backdrop=backdrop_for(place, self._size, drawing_sha256, self._pictures),
            size=self._size,
            fps=FPS,
            subject_scale=scale,
            plant=rooted,
        )
        assets = LayerAssets(
            label, art, tuple(masks), parts, family, facing, motion, effect, place, renderer,
            drawing_sha256, self._pictures, things_for(self._things, drawing_sha256),
        )
        _LOG.info(
            "layers_prepared family=%s parts=%d rig=%s place=%s",
            family, len(masks), renderer.report.rig, place,
        )
        first = next(iter(renderer.frames(LayerScene(1_000 // FPS, motion, effect, ()))))
        return assets, _png(first)

    def _parts(self, region: Image.Image, frame: tuple) -> tuple[Any, list[list[PartMask]]]:
        """What the reader says about the subject, and the cuts of its parts over ``frame``."""

        if self._reader is None:
            return None, []
        window = window_around(frame, region.size)
        crop = _png(region.crop(window))
        try:
            reading = self._reader.read(crop)
        except VideoPipelineError as error:
            self._parts_unavailable = True
            _LOG.warning("layers_parts_unavailable code=%s", error.code)
            return None, []
        if reading.family == "none" or self._cutter is None:
            return reading, []
        several = getattr(self._cutter, "candidates", None)
        try:
            if several is None:
                offered = [self._cutter.cut(crop, reading.parts, window)]
            else:
                offered = several(crop, reading.parts, window)
        except VideoPipelineError as error:
            self._parts_unavailable = True
            _LOG.warning("layers_parts_unavailable code=%s", error.code)
            return reading, []
        cuts = []
        for found in offered:
            masks = []
            for part in found:
                whole = Image.new("L", region.size, 0)
                whole.paste(part.mask, window[:2])
                if whole.getbbox() is not None:
                    masks.append(PartMask(part.concept, whole))
            if masks:
                cuts.append(masks)
        return reading, cuts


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
            backdrop = setting.backdrop if setting is not None else renderer._backdrop
            if backdrop is None:
                tiles.append(picture_tile("BACKGROUND", renderer._background))
            else:
                tiles.append(backdrop_tile(backdrop))
                if backdrop.front is not None:
                    tiles.append(picture_tile("BACKGROUND", backdrop.front))
            if setting is not None:
                tiles.extend(picture_tile("PROP", prop.picture) for prop in setting.things)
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

    def _prepare_crossings(self, jobs: Sequence[SceneRenderJob]) -> list[SceneRenderJob]:
        """Plan cuts together before jobs are sent to separate processes."""
        staged = [self._staged(job) for job in jobs]
        cuts = []
        for i in range(len(jobs) - 1):
            a, b = staged[i], staged[i + 1]
            aa, bb = _assets_of(jobs[i]), _assets_of(jobs[i + 1])
            cuts.append(bool(
                jobs[i + 1].scene.index == jobs[i].scene.index + 1
                and a[2] is not None and b[2] is not None
                and aa.family in _TRAVELLERS and aa.family == bb.family
                and aa.facing in ("left", "right") and aa.facing == bb.facing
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
        pushes = [None] * len(cuts)
        for i in range(len(cuts)):
            a, b = staged[i], staged[i + 1]
            if (cuts[i] or a[2] is None or b[2] is None
                    or jobs[i + 1].scene.index != jobs[i].scene.index + 1):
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
            if eligible:
                direction = 1 if _assets_of(jobs[i]).facing == "left" else -1
                old = a[2].behind(a[0]._last_ms(a[1]) / 1000, 1.0)
                new = b[2].behind(0.0, 0.0)
                pushes[i] = ((old, direction), (new, direction))
        return [replace(job, layers=replace(
            _assets_of(job), crossings=(i > 0 and cuts[i - 1], i < len(cuts) and cuts[i]),
            pushes=(pushes[i - 1][0] if i > 0 and pushes[i - 1] else None,
                    pushes[i][1] if i < len(pushes) and pushes[i] else None),
        )) for i, job in enumerate(jobs)]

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

    def _staged(self, job: SceneRenderJob) -> tuple[LayerRenderer, LayerScene, Setting | None]:
        assets = _assets_of(job)
        beats = job.beats
        if assets.renderer._plant:
            names = tuple(assets.parts)
            beats = tuple(
                replace(beat, part=part)
                if beat.kind == "PART" and beat.part and beat.part not in assets.parts
                and (part := plant_part_in(beat.part, names)) is not None
                else beat
                for beat in beats
            )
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
        renderer.text_scene = job.scene.index
        renderer.expected_drawn_text = job.expected_drawn_text
        setting = setting_of(
            assets, job.words, job.scene.index, renderer.size, job.beats, scene.duration_ms,
        )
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
