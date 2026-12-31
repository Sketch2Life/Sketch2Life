"""Making a subject's layer assets from its drawing: the cut, its parts and its rig."""

from __future__ import annotations

import inspect
import io
import logging
import math
from collections.abc import Collection, Sequence
from dataclasses import replace
from typing import TYPE_CHECKING, Any, Final

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps

from sketch2life.application.video_pipeline.age_profile import FPS
from sketch2life.application.video_pipeline.ports import VideoPipelineError
from sketch2life.domain.layer_places import place_for
from sketch2life.domain.layer_profiles import PROFILES, STILL, profile_for_subject
from sketch2life.domain.layer_rig import PART_CONCEPTS, antennae_among, facing_of
from sketch2life.domain.layer_scene import LayerScene
from sketch2life.infrastructure.gemini.board import _erase_numbers
from sketch2life.infrastructure.gemini.designer import SHEET_SHAPES, STATE_NAMES, SUBJECT_MOTION
from sketch2life.infrastructure.knowledge.family_repository import KnowledgeFamilyRepository
from sketch2life.infrastructure.story_video.layers.core.art import (
    SubjectArt,
    bird_beak,
    bird_crest_box,
    bird_head,
    bird_subject_mask,
    bird_wing,
    clean_subject_mask,
    cut_subject,
    grown_crop,
    outline_filled,
    outlined_subject_mask,
    paper_lifted,
    person_parts,
    photo_paper_bounds,
    photo_subject_mask,
    vehicle_subject,
    window_around,
    with_hanging_strokes,
)
from sketch2life.infrastructure.story_video.layers.core.backdrop import backdrop_for
from sketch2life.infrastructure.story_video.layers.core.bend import build_bending_rig
from sketch2life.infrastructure.story_video.layers.core.cutout import (
    clean_masks,
    fill_joint_gaps,
    without_ground_pockets,
)
from sketch2life.infrastructure.story_video.layers.core.open_strokes import open_strokes
from sketch2life.infrastructure.story_video.layers.core.parts import (
    PartMask,
    binary,
    cropped,
    part_boxes_from_masks,
)
from sketch2life.infrastructure.story_video.layers.core.picture_library import current_subject
from sketch2life.infrastructure.story_video.layers.core.shadows import without_paper_shadows
from sketch2life.infrastructure.story_video.layers.core.sheet import (
    aligned,
    as_strong,
    repeats,
    steadied,
    stout,
    toned,
)
from sketch2life.infrastructure.story_video.layers.core.sheet import cells as sheet_cells
from sketch2life.infrastructure.story_video.layers.core.skeleton_fit import load_rig
from sketch2life.infrastructure.story_video.layers.core.straight_walk import straight_walk
from sketch2life.infrastructure.story_video.layers.core.strays import without_flecks, without_strays
from sketch2life.infrastructure.story_video.layers.core.things import things_for
from sketch2life.infrastructure.story_video.layers.families import rig_motion
from sketch2life.infrastructure.story_video.layers.families.bird.wings import wing_mask
from sketch2life.infrastructure.story_video.layers.families.person import bend as person_bend
from sketch2life.infrastructure.story_video.layers.families.person import greeting, poses, steps
from sketch2life.infrastructure.story_video.layers.families.person.cut import person_cut
from sketch2life.infrastructure.story_video.layers.families.person.profile import own_profile
from sketch2life.infrastructure.story_video.layers.families.plant.cutout import plant_subject_mask
from sketch2life.infrastructure.story_video.layers.families.plant.naming import (
    named_flower,
    named_plant,
    reads_outline_parts,
)
from sketch2life.infrastructure.story_video.layers.families.plant.parts import plant_part_boxes
from sketch2life.infrastructure.story_video.layers.families.poultry.staging import _walking_bird
from sketch2life.infrastructure.story_video.layers.families.quadruped.ground import (
    without_drawn_ground,
)
from sketch2life.infrastructure.story_video.layers.families.quadruped.staging import (
    _four_separate_legs,
)
from sketch2life.infrastructure.story_video.layers.families.quadruped.trunk import (
    head_limb_relabelled,
)
from sketch2life.infrastructure.story_video.layers.families.swimmer.naming import named_swimmer
from sketch2life.infrastructure.story_video.layers.families.vehicle.ground import clear_of_ground
from sketch2life.infrastructure.story_video.layers.families.vehicle.redraw import (
    FAITHFUL,
    design_mask,
    design_wheels,
)
from sketch2life.infrastructure.story_video.layers.families.vehicle.sheet_smoke import (
    Smoke,
    smoke_of,
)
from sketch2life.infrastructure.story_video.layers.families.vehicle.tracks import (
    has_wagons,
    train_has_carriages,
    train_kind,
    wagon_art,
)
from sketch2life.infrastructure.story_video.layers.families.vehicle.vessel import has_sail
from sketch2life.infrastructure.story_video.layers.families.walker import company
from sketch2life.infrastructure.story_video.layers.families.walker.journey import (
    DRAWN_WALK_SUBJECTS,
    LEG_EXTRA_PLACES,
    WALKER_PLACES,
    WALKER_PLATE_NAMES,
    job_way,
)
from sketch2life.infrastructure.story_video.layers.families.walker.mover import (
    SHEET_WALK_SUBJECTS,
    TALL,
    WIDE,
    WalkerFrames,
    WalkerMover,
)
from sketch2life.infrastructure.story_video.layers.families.walker.redraw import (
    board_fidelity,
    carried_masks,
    living_fidelity,
    living_mask,
)
from sketch2life.infrastructure.story_video.layers.scene.renderer import LayerRenderer
from sketch2life.infrastructure.story_video.layers.scene.subject_look import sized_subject
from sketch2life.infrastructure.svg.recipe_guide import find_recipe

if TYPE_CHECKING:
    from sketch2life.infrastructure.story_video.layers.scene.engine import (
        LayerAssets,
        LayersScenePreparation,
    )

_LOG = logging.getLogger(f"{__package__}.engine")  # the engine's logger, as before the split
# How a subject nobody has a drawing recipe for moves, told by what the reading saw.
_BY_FAMILY: Final = {
    "legs": ("travel", "dust"), "wheels": ("travel", "dust"),
    "swim": ("float", "bubbles"), "wings": ("float", "sparkles"),
    "person": ("travel", "none"), "static": ("sway", "leaves"),
}
_CREST: Final = "mào"  # a bird's crest or comb, as the stories name it
_GRID: Final = 20
_SWIMMER_SCALE: Final = 0.6  # of the full subject size, for a fish in open water
_QUADRUPEDS: Final = frozenset({
    "cat", "cow", "deer", "dog", "elephant", "goat", "horse", "pig", "rabbit", "turtle", "unicorn",
})
_TRAIN_PUFF_SHARE: Final = 0.008  # individual puffs are small parts of a steam locomotive drawing
_SPARE: Final = 0.08  # the model's subject box is widened by this share on every side
# A frame of a motion sheet is a pose of the model: raised wings or a bent body lower the
# measure well below a redraw's (0.42 to 0.9 seen), another subject's falls under it.
# A character board is drawn afresh from the cut, not traced, so its model matches the cut less
# closely than a plain redraw does; copies of the child's strokes are caught by traced_figures.
_BOARD_FAITHFUL: Final = 0.5  # of ``board_fidelity``: the mean, not the weakest part
_SHEET_FAITHFUL: Final = 0.55  # a made thing's or a swimmer's model, by ``living_fidelity``
_FRAME_FAITHFUL: Final = 0.4
_SAME_POSE: Final = 0.97  # following frames that cover each other this much are one pose


def _boxed_cut(
    reading: Any, subject: Image.Image, window: tuple[int, int, int, int],
) -> list[PartMask]:
    """A cut made here, without the cutting model: each part the reading located is what the
    subject's own silhouette holds inside that part's box. It is rough where parts touch, so it
    only stands in when the cutter gave nothing (a cold start, a time-out).
    """

    left, top, right, bottom = window
    wide, tall = right - left, bottom - top
    solid = binary(subject)
    masks = []
    for concept, (x0, y0, x1, y1) in reading.parts:
        box = (
            left + round(min(max(x0, 0.0), 1.0) * wide), top + round(min(max(y0, 0.0), 1.0) * tall),
            left + round(min(max(x1, 0.0), 1.0) * wide), top + round(min(max(y1, 0.0), 1.0) * tall),
        )
        if box[2] <= box[0] or box[3] <= box[1]:
            continue
        mask = Image.new("L", solid.size, 0)
        mask.paste(solid.crop(box), box[:2])
        if mask.getbbox() is not None:
            masks.append(PartMask(concept, mask))
    return masks


def _moving_cut(
    art: SubjectArt, family: str | None, offered: Sequence[list[PartMask]], facing: str | None,
    subject: Image.Image, *, bird: bool = False,
) -> list[PartMask]:
    """The first cut whose parts can move; the first one, for pointing at, when none can."""

    def moves(masks: list[PartMask]) -> bool:
        return build_bending_rig(subject, family, masks, art.paper, facing, bird=bird)[1] == "ok"

    if family == "legs":
        # A trunk read as a fifth leg is part of the head (quadruped/trunk.py).
        offered = [head_limb_relabelled(subject, list(masks)) for masks in offered]
        for masks in offered:
            if sum(part.concept == "leg" for part in masks) >= 4 and moves(masks):
                return masks
        for masks in offered:
            recovered = _four_separate_legs(art, masks)
            if recovered and moves(recovered):
                return recovered
    if family == "person":
        best, count, spare = None, 0, 0
        for masks in offered:
            rig, _ = build_bending_rig(subject, family, masks, art.paper, facing)
            if rig is None:
                continue
            # A person walks on two legs: a leg torn into more pieces is not a better cut.
            torn = max(0, sum(piece.kind == "leg" for piece in rig.pieces) - 2)
            if (len(rig.pieces) - torn, -torn) > (count, -spare):
                best, count, spare = masks, len(rig.pieces) - torn, torn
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


def _box_mask(concept: str, box: tuple[int, int, int, int], size: tuple[int, int]) -> PartMask:
    """A part that is only a box, for a label to point at."""

    mask = Image.new("L", size)
    mask.paste(255, box)
    return PartMask(concept, mask)


def _png(picture: Image.Image) -> bytes:
    out = io.BytesIO()
    picture.save(out, "PNG")
    return out.getvalue()


def on_white(art: SubjectArt) -> bytes:
    """The cut subject alone on plain white: the only picture the designer is sent."""

    white = Image.new("RGB", art.image.size, (255, 255, 255))
    white.paste(art.image, (0, 0), art.image)
    return _png(white)


SHEET_UNAVAILABLE: Final = "VIDEO_DRAWING_SHEET_UNAVAILABLE"
# Wheels that have a character sheet of their own; every other one is redrawn once.
_SHEETED_WHEELS: Final = frozenset({"airplane", "train", "bicycle"})


def _no_sheet(kind: str, what: str) -> VideoPipelineError:
    """The failure when the designer was asked for a subject's sheet (twice per sheet, as its
    own attempts allow) and gave no usable model: the subject is never drawn from the child's raw
    cut, and no looser redraw stands in. The code is content-free; the log names the kind."""

    _LOG.warning("layers_sheet_unavailable kind=%s sheet=%s", kind, what)
    return VideoPipelineError(SHEET_UNAVAILABLE)


def _unredrawn(self: LayersScenePreparation, kind: str, why: str) -> None:
    """Where a subject that has a redraw would keep the child's raw cut instead (no designer, a
    designer that cannot draw it, a redraw that was not accepted): nothing for a preparation
    that may show the cut, no video for one that requires the redraw (the video worker)."""

    if self._require_redraw:
        raise _no_sheet(kind, why)


def _turned_left(figures: list[Image.Image]) -> list[Image.Image]:
    """A person's side views as the story is told, facing left. A sheet drawn the other way is
    turned over whole (it would walk backwards); views that say nothing are left as they are."""

    said = [own_profile(figure) for figure in figures]
    if said.count("right") <= said.count("left"):
        return figures
    _LOG.info("layers_sheet_turned_left")
    return [ImageOps.mirror(figure) for figure in figures]


def _missing_sheets(
    drawn: Collection[str], walked: list[steps.Steps] | None, armed: list[Image.Image] | None,
) -> list[str]:
    """What a profession's character still lacks: its turnaround and states sheets, its drawn
    walk (``walked``) and its drawn arm poses (``armed``), where these are asked for."""

    lacking = [name for name in ("turnaround", "states") if name not in drawn]
    if walked is not None and not walked:
        lacking.append("motion")
    if armed is not None and not armed:
        lacking.append("poses")
    return lacking


def _sheet_walker(
    self: LayersScenePreparation, art: SubjectArt, masks: list[PartMask], family: str,
    bent: list[Image.Image] | None = None, walked: list[steps.Steps] | None = None,
    armed: list[Image.Image] | None = None,
) -> tuple[SubjectArt, list[PartMask], dict[str, Image.Image], WalkerFrames | None] | None:
    """The character sheet of a person or animal, asked for before a single redraw: its model
    takes the parts of the cut, its turnaround gives the views and its frames are played.
    ``bent`` is given for a story in which a person bends down: the sheet is then asked for
    its three drawn poses of bending as well, and they are left in ``bent`` when the sheet has
    them (it stays empty otherwise, and the bending is done by code). ``walked`` takes the drawn
    walk of a profession: it is then its standing figure that is posed, and steps by that sheet.
    ``armed`` takes its drawn arm poses; without them its gestures are bent by code."""

    ask = getattr(self._designer, "sheets", None)
    if art.whole_card:
        return None
    kind = "person" if family == "person" else "animal"
    if ask is None:
        _unredrawn(self, kind, "no_designer")
        return None
    works = kind == "person" and current_subject() in rig_motion.PROFESSIONS
    model: list[tuple[SubjectArt, list[PartMask]]] = []
    figures: dict[str, list[Image.Image]] = {}

    def accept(name: str, found: bytes) -> bool:
        picture = _picture(found)
        if picture is None:
            return False
        if name == "model":
            mask = living_mask(picture)
            if mask is None or board_fidelity(art.image, picture, mask) < _BOARD_FAITHFUL:
                return False
            drawn = cut_subject(picture, mask)
            if drawn.whole_card:
                return False
            if kind == "person":
                drawn = replace(drawn, image=_turned_left([drawn.image])[0])
            else:  # an animal's crayon is as strong as the child drew it
                drawn = replace(drawn, image=as_strong(drawn.image, art.image))
            model[:] = [(
                replace(drawn, paper=(255, 255, 255)),
                carried_masks(masks, art.image, drawn.image),
            )]
            return True
        if name == "bend":  # the poses of bending down: left out when they are not three such
            bending = None if bent is None else person_bend.figures(picture, living_mask)
            if bent is None or bending is None:
                _LOG.warning("layers_bend_poses_unusable")
                return False
            bent[:] = bending
            return True
        cut = sheet_cells(picture, *SHEET_SHAPES[name], living_mask)
        if cut is None:
            _LOG.warning("layers_sheet_uncut sheet=%s", name)
            return False
        if kind == "animal":
            cut = [as_strong(figure, art.image) for figure in cut]
        if name == "poses":  # what the hands of a profession do, shown as drawn
            arms = poses.usable([_trimmed(rig_motion.cleaned_step(figure)) for figure in cut])
            if armed is None or arms is None:
                _LOG.warning("layers_arm_poses_unusable")
                return False
            sides = [figures[sheet][at] for sheet, at in (("states", 0), ("turnaround", 2))
                     if sheet in figures]
            whole = poses.made_whole(arms, figures.get("motion", ()), _turned_left(
                [_trimmed(rig_motion.cleaned_step(side)) for side in sides]))
            if whole is None:
                _LOG.warning("layers_arm_poses_in_a_step")
                return False  # the designer draws it again
            armed[:] = whole
            return True
        if name == "motion" and works:  # the walk of a profession is played as it is drawn
            cut = _turned_left([_trimmed(rig_motion.cleaned_step(figure)) for figure in cut])
            if steps.usable(cut) is None:
                _LOG.warning("layers_walk_sheet_unusable")
                return False
            figures[name] = cut
            return True
        # An elephant is one grey in every leg, so a second row that mirrors the first is
        # still four distinct poses: it is played as they are, never swapped for the child's cut.
        if (name == "motion" and current_subject() != "elephant"
                and repeats(aligned(steadied(cut)))):
            _LOG.warning("layers_walk_repeats")
            return False  # the designer draws it again
        figures[name] = _turned_left(cut) if name == "motion" and kind == "person" else cut
        return True

    wanted: dict[str, Any] = {}
    if current_subject() in rig_motion.CODE_MOTION_SUBJECTS:  # its motion is worked out by code
        wanted["skip"] = frozenset({"motion"})
    if kind == "person" and not works and "skip" in inspect.signature(ask).parameters:
        wanted["skip"] = wanted.get("skip", frozenset()) | {"poses"}  # only a profession shows them
    if bent is not None and kind == "person" and "bends" in inspect.signature(ask).parameters:
        wanted["bends"] = True  # on the same sheet, by a designer that can draw them
    ask(on_white(art), kind=kind, accept=accept, **wanted)
    if not model:
        raise _no_sheet(kind, "model")
    views: dict[str, Image.Image] = {}
    if "turnaround" in figures:
        front, three_quarter, _side, back_quarter, rear = figures["turnaround"]
        views = {"front": front, "three_quarter_front": three_quarter, "rear": rear,
                 "three_quarter_rear": back_quarter}
        if kind == "person":  # a person is as tall from the front as from the side
            views = {name: _whole_top(_as_tall(view, _side)) for name, view in views.items()}
            drawn, at = figures.get("states", ()), STATE_NAMES[kind].index("wave")
            # Its sheet's own figure greeting from the front takes over from the front view.
            waving = None if at >= len(drawn) else greeting.fitted(
                drawn[at], views["front"], _whole_top(_as_tall(_side, _side)))
            if waving is not None:
                views["front_wave"] = waving
        if current_subject() in _TONED_SUBJECTS:  # one animal in every view: the same colour
            views = {name: toned(view, _side) for name, view in views.items()}
    frames = None
    if works:
        walk = steps.usable(figures.pop("motion", ()))
        stood = None if walk is None or "states" not in figures else _stood(figures["states"][0])
        if walk is not None and stood is not None and walked is not None:
            walked[:] = [walk]
            model[:] = [(stood, carried_masks(masks, art.image, stood.image))]
    # A profession is never played half drawn: with a sheet still missing after its attempts,
    # no video is made.
    if works and (lacking := _missing_sheets(figures, walked, armed)):
        raise _no_sheet(kind, ",".join(lacking))
    # A pet or an elephant is walked by code, and its board has no motion sheet: its states are
    # still shown.
    by_code = current_subject() in rig_motion.CODE_MOTION_SUBJECTS
    if "states" in figures and ("motion" in figures or by_code):
        if kind == "person" and "turnaround" in figures:
            # The turnaround's profile is drawn like the walk; the states sheet's often is not.
            figures["states"][0] = _as_tall(figures["turnaround"][2], figures["states"][0])
        names, stills = list(STATE_NAMES[kind]), list(figures["states"])
        if "drink" in figures:  # drawn on its own, so brought to the size of the standing one
            names.append("drink")
            stills.append(_as_tall(figures["drink"][0], stills[0]))
        if current_subject() in rig_motion.PET_RIG_SUBJECTS:  # one animal, one size
            stills = [_same_bulk(still, stills[0]) for still in stills]
        elif kind != "person":  # spread ears or a raised trunk add to the bulk, not to the legs
            stills = [_same_stance(still, stills[0]) for still in stills]
        placed = aligned(stills)
        if current_subject() in SHEET_WALK_SUBJECTS:
            placed = [_solid(still) for still in placed]
        frames = WalkerFrames(
            # Drawn by code: straight legs found in the picture, else the model's walk sheet. A
            # standing picture with fixed joints (rig.json) is posed by them as it walks.
            # A pet's own drawn walk (the model's motion sheet) is played; code bends the
            # standing picture's legs only when the sheet is not usable or for the others.
            () if "motion" not in figures else _stouter(tuple(_mended_walk(aligned(
                steadied(figures["motion"]) if (current_subject() in DRAWN_WALK_SUBJECTS
                                                 or current_subject() in SHEET_WALK_SUBJECTS
                                                 or kind == "person")
                else straight_walk(stills[0]) or steadied(figures["motion"]))))),
            dict(zip(names, placed, strict=True)),
            (),
        )
    return (*model[0], views, frames)


def _same_bulk(figure: Image.Image, stand: Image.Image) -> Image.Image:
    """``figure`` brought to the size of the standing one by the paper each covers: a turned head
    changes the height and the width of a figure, not how much of it there is. A sheet now and
    then draws one of its figures a third bigger than the rest."""

    def bulk(picture: Image.Image) -> int:
        return sum(picture.getchannel("A").histogram()[128:])

    covered = bulk(figure)
    if not covered or not bulk(stand):
        return figure
    scale = math.sqrt(bulk(stand) / covered)
    size = (max(1, round(figure.width * scale)), max(1, round(figure.height * scale)))
    return figure.resize(size, Image.Resampling.LANCZOS)


_SOLES_HIGH: Final = 0.05  # of a figure's height: the rows its feet stand in
_SAME_STANCE: Final = (0.4, 1.6)  # a figure further off than this stands another way


def _same_stance(figure: Image.Image, stand: Image.Image) -> Image.Image:
    """``figure`` brought to the size of the standing one by how far apart its outer feet are:
    a raised trunk or spread ears change its height, its width and its bulk, not its stance."""

    def stance(picture: Image.Image) -> int:
        solid = picture.getchannel("A").point(lambda value: 255 if value > 127 else 0)
        box = solid.getbbox()
        if box is None:
            return 0
        low = box[3] - max(1, round(_SOLES_HIGH * (box[3] - box[1])))
        feet = solid.crop((0, low, solid.width, box[3])).getbbox()
        return 0 if feet is None else feet[2] - feet[0]

    own, wanted = stance(figure), stance(stand)
    if not own or not wanted or not _SAME_STANCE[0] <= wanted / own <= _SAME_STANCE[1]:
        return figure
    scale = wanted / own
    size = (max(1, round(figure.width * scale)), max(1, round(figure.height * scale)))
    return figure.resize(size, Image.Resampling.LANCZOS)


def _trimmed(figure: Image.Image) -> Image.Image:
    """``figure`` cut to what is left of it once its paper is cleaned away."""

    box = figure.getbbox()
    return figure if box is None else figure.crop(box)


def _stood(figure: Image.Image) -> SubjectArt | None:
    """The drawn standing figure of the states sheet as the subject's own picture."""

    whole = rig_motion.cleaned_person(figure)
    white = Image.new("RGB", (whole.width + 40, whole.height + 40), (255, 255, 255))
    white.paste(whole, (20, 20), whole)
    mask = living_mask(white)
    if mask is None:
        return None
    drawn = cut_subject(white, mask)
    return None if drawn.whole_card else replace(drawn, paper=(255, 255, 255))


def _mended_walk(frames: list[Image.Image]) -> list[Image.Image]:
    """The drawn walk of an elephant with the frames that fold a leg away dropped (a hind leg
    bent like a boot) and the holes the cut left in its ear closed from the frames that have
    that ear whole."""

    if current_subject() != "elephant" or len(frames) < 6:
        return frames
    # Of the eight drawn frames the third, fourth, sixth, seventh and eighth fold a hind leg
    # into a boot or stretch it out behind; the first, second and fifth are clean, and the
    # second (legs passing) is shown between the two reaching ones.
    if len(frames) == 8:
        frames = [frames[i] for i in (0, 1, 2, 3)]
    else:
        areas = [int(np.asarray(frame.getchannel("A")).__gt__(128).sum()) for frame in frames]
        floor = 0.97 * float(np.median(areas))
        keep = [i for i, area in enumerate(areas) if area >= floor]
        frames = [frames[i] for i in keep] if len(keep) >= 4 else frames
    box = frames[0].getbbox()
    if box is None:
        return frames
    wide, high = box[2] - box[0], box[3] - box[1]
    left, top = box[0] + round(0.2 * wide), box[1]
    right, bottom = box[0] + round(0.52 * wide), box[1] + round(0.5 * high)
    # A pale patch in the ear top (the cut lost its pencil) is closed from the frame whose ear
    # is whole: where a frame's ear is clearly paler than that one over a stretch, its pixels
    # are copied over.
    rgba = [np.asarray(frame.convert("RGBA")).copy() for frame in frames]
    alphas = [a[top:bottom, left:right, 3] > 128 for a in rgba]
    whole = np.mean(alphas, axis=0) > 0.3  # opaque in any frame that has it: a hole is a cut flaw
    for i, art in enumerate(rgba):
        gap = whole & ~alphas[i]
        for j, other in enumerate(rgba):
            fill = gap & alphas[j]
            if j != i and fill.any():
                art[top:bottom, left:right][fill] = other[top:bottom, left:right][fill]
                gap = gap & ~fill
    parts = [a[top:bottom, left:right] for a in rgba]

    def soft(part: np.ndarray) -> np.ndarray:
        grey = Image.fromarray(part[..., :3].mean(axis=-1).astype(np.uint8))
        return np.asarray(grey.filter(ImageFilter.GaussianBlur(9)), dtype=float)

    softs = np.stack([soft(part) for part in parts])
    best = np.argmin(softs, axis=0)
    for i, art in enumerate(rgba):
        patch = (softs[i] > 200) & (softs.min(axis=0) < 185) & (parts[i][..., 3] > 128)
        patch = np.asarray(
            Image.fromarray((patch * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(5)),
        ) > 0
        if patch.any():
            source = np.take_along_axis(np.stack(parts), best[None, :, :, None], axis=0)[0]
            art[top:bottom, left:right][patch] = source[patch]
    return [Image.fromarray(a, "RGBA") for a in rgba]


def _local_colour(rgb: Image.Image, alpha: Image.Image) -> Image.Image:
    """The colour of what is drawn near each pixel (the body's own grey-white where the crayon is
    dense, paler where it is thin): a closed gap takes it, not one flat grey over scribbles."""

    weight = np.asarray(alpha, np.float32) / 255
    radius = max(4.0, 0.03 * max(rgb.size))
    near = np.asarray(rgb, np.float32) * weight[..., None]
    blur = ImageFilter.GaussianBlur(radius)
    top = np.stack([
        np.asarray(Image.fromarray(np.rint(near[..., c]).astype(np.uint8)).filter(blur),
                   np.float32) for c in range(3)], -1)
    bottom = np.asarray(alpha.filter(blur), np.float32)[..., None] / 255
    mean = np.where(bottom > 0.02, top / np.maximum(bottom, 0.02), 226.0)
    mean = 0.35 * mean + 0.65 * 240.0  # mostly paper: a gap in a leg is the paper showing through
    return Image.fromarray(np.clip(mean, 0, 255).astype(np.uint8), "RGB")


def _shut(alpha: Image.Image, size: int) -> Image.Image:
    """What the drawing of ``alpha`` closes in once its breaks narrower than ``size`` are shut."""

    margin = 40
    padded = Image.new("L", (alpha.width + 2 * margin, alpha.height + 2 * margin), 0)
    padded.paste(alpha, (margin, margin))
    shut = padded.filter(ImageFilter.MaxFilter(size)).filter(ImageFilter.MinFilter(size))
    outside = shut.point(lambda v: 255 if v > 40 else 0)
    ImageDraw.floodfill(outside, (0, 0), 128)
    whole = outside.point(lambda v: 255 if v != 128 else 0)
    return whole.crop((margin, margin, margin + alpha.width, margin + alpha.height))


def _whole_top(figure: Image.Image) -> Image.Image:
    """A view of a person with no holes above the knees: white clothes inside a broken outline
    are cut away as paper, so the background would show through the chest. The legs are left
    alone, the gap between them is real, and so is the gap beside an arm or a thing held."""

    alpha = figure.getchannel("A")
    whole = _shut(alpha, 9)  # a small break in the outline
    # A wide break is closed only for a big hole in the middle of the body (the back of a white
    # shirt): off to a side it is air, and filled it shows as a pale slab by the arm.
    feet = alpha.crop((0, round(0.95 * figure.height), *figure.size)).getbbox()
    middle = figure.width / 2 if feet is None else (feet[0] + feet[2]) / 2
    wider = ImageChops.subtract(_shut(alpha, 31), whole).filter(
        ImageFilter.MinFilter(5)).filter(ImageFilter.MaxFilter(5))
    while (box := wider.getbbox()) is not None:
        row = wider.crop((0, box[1], figure.width, box[1] + 1)).getbbox()
        assert row is not None
        ImageDraw.floodfill(wider, (row[0], box[1]), 128)
        piece = wider.point(lambda v: 255 if v == 128 else 0)
        wider = wider.point(lambda v: 0 if v == 128 else v)
        left, _top, right, _bottom = piece.getbbox() or (0, 0, 0, 0)
        big = piece.histogram()[255] >= 0.01 * figure.height**2
        if big and abs((left + right) / 2 - middle) <= 0.06 * figure.height:
            whole = ImageChops.lighter(whole, piece)
    ImageDraw.Draw(whole).rectangle((0, round(0.75 * figure.height), *figure.size), fill=0)
    gained = ImageChops.subtract(whole, alpha).point(lambda v: 255 if v > 8 else 0)
    shown = Image.composite(
        Image.new("RGB", figure.size, (244, 243, 240)), figure.convert("RGB"), gained,
    ).convert("RGBA")
    shown.putalpha(ImageChops.lighter(alpha, whole))
    return shown


def _solid(figure: Image.Image) -> Image.Image:
    """The figure with the pin-holes and gaps of its cut closed: white wisps inside a leg are
    the paper showing through, so what lies inside the outline is filled with the body's own
    pale grey and made opaque."""

    margin = 16  # the cut is tight: without room round it nothing is "outside" it
    padded = Image.new("L", (figure.width + 2 * margin, figure.height + 2 * margin), 0)
    padded.paste(figure.getchannel("A"), (margin, margin))
    shut = padded.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.MinFilter(9))
    seen = shut.point(lambda v: 255 if v > 40 else 0)
    outside = seen.copy()
    ImageDraw.floodfill(outside, (0, 0), 128)
    inside = outside.point(lambda v: 255 if v == 0 else 0)  # holes ringed by the figure
    box = (margin, margin, margin + figure.width, margin + figure.height)
    shut, inside = shut.crop(box), inside.crop(box)
    alpha = figure.getchannel("A")
    filled = ImageChops.lighter(alpha, ImageChops.lighter(shut, inside))
    gained = ImageChops.subtract(filled, alpha)
    rgb = figure.convert("RGB")
    body = _local_colour(rgb, alpha)
    mask = gained.point(lambda v: 255 if v > 8 else 0)
    rgb = Image.composite(body, rgb, mask)
    out = rgb.convert("RGBA")
    out.putalpha(filled)
    return out


def _differ(frames: list[Image.Image]) -> bool:
    """Whether a motion sheet's frames are poses of their own: aligned, no two following ones
    nearly cover each other (a sheet of one pose drawn again and again is not played)."""

    placed = [frame.getchannel("A").resize((96, 96)) for frame in aligned(frames)]
    for one, other in zip(placed, placed[1:], strict=False):
        first = one.point([0] * 128 + [255] * 128)
        second = other.point([0] * 128 + [255] * 128)
        both = ImageChops.darker(first, second).histogram()[255]
        either = ImageChops.lighter(first, second).histogram()[255]
        if either and both / either < _SAME_POSE:
            return True
    return False


def _sheet_subject(
    self: LayersScenePreparation, art: SubjectArt, masks: list[PartMask], kind: str,
) -> tuple[
    SubjectArt, list[PartMask], dict[str, Image.Image], tuple[Image.Image, ...],
    tuple[Image.Image, ...],
] | None:
    """The character sheet of a subject that is no walker (a swimmer, a bird, a vessel, an
    aircraft): its model takes the parts of the cut, as a single redraw would; its turnaround
    gives the other views of a made thing; its motion sheet is kept only when the grid cuts,
    every frame is faithful to the model and the poses differ. ``None`` keeps the single
    redraw."""

    ask = getattr(self._designer, "sheets", None)
    if art.whole_card or kind not in SUBJECT_MOTION:
        return None
    if ask is None:
        _unredrawn(self, kind, "no_designer")
        return None
    made = kind in ("vessel", "aircraft", "bicycle")
    masked = design_mask if made else living_mask
    model: list[tuple[SubjectArt, list[PartMask]]] = []
    figures: dict[str, list[Image.Image]] = {}

    def accept(name: str, found: bytes) -> bool:
        picture = _picture(found)
        if picture is None:
            return False
        if name == "model":
            mask = masked(picture)
            # A made thing is redrawn in the cut's own pose, so it is held to the strict same-pose
            # measure (a bicycle's board model is held to the board measure, as the board asks the
            # redraw to differ from the child's by about half); a living model (a bird) stands as
            # the sheet draws it, as a person's or an animal's does, and is held to the board
            # measure.
            if mask is None:
                fidelity, needed = 0.0, _SHEET_FAITHFUL
            elif made and kind != "bicycle":
                fidelity, needed = living_fidelity(art.image, picture, mask), _SHEET_FAITHFUL
            else:
                fidelity, needed = board_fidelity(art.image, picture, mask), _BOARD_FAITHFUL
            if mask is None or fidelity < needed:
                _LOG.warning("layers_sheet_model_unfaithful kind=%s fidelity=%.2f", kind, fidelity)
                return False
            drawn = cut_subject(picture, mask)
            if drawn.whole_card:
                return False
            if not made:  # a living thing's crayon is as strong as the child drew it
                drawn = replace(drawn, image=as_strong(drawn.image, art.image))
            model[:] = [(
                replace(drawn, paper=(255, 255, 255)),
                carried_masks(masks, art.image, drawn.image),
            )]
            return True
        if not model or name not in SHEET_SHAPES:
            return False
        if name == "gear":
            if kind != "aircraft":
                return False
            picture = _erase_numbers(picture, 3)
        cut = sheet_cells(picture, *SHEET_SHAPES[name], masked)
        if cut is None:
            return False
        if not made:
            cut = [as_strong(frame, art.image) for frame in cut]
        if name == SUBJECT_MOTION[kind]:
            reference = model[0][0].image
            for frame in cut:
                page = Image.new("RGB", frame.size, (255, 255, 255))
                page.paste(frame, (0, 0), frame)
                if living_fidelity(reference, page, frame.getchannel("A")) < _FRAME_FAITHFUL:
                    _LOG.warning("layers_sheet_frame_unfaithful sheet=%s", name)
                    return False
            if not _differ(cut):
                _LOG.warning("layers_sheet_repeats sheet=%s", name)
                return False
        figures[name] = cut
        return True

    ask(on_white(art), kind=kind, accept=accept)
    if not model:
        raise _no_sheet(kind, "model")
    views: dict[str, Image.Image] = {}
    if "turnaround" in figures:
        front, three_quarter, _side, back_quarter, rear = figures["turnaround"]
        views = {"front": front, "three_quarter_front": three_quarter, "rear": rear,
                 "three_quarter_rear": back_quarter}
        if current_subject() in _TONED_SUBJECTS:  # one animal in every view: the same colour
            views = {name: toned(view, _side) for name, view in views.items()}
    motion = figures.get(SUBJECT_MOTION[kind])
    cycle = tuple(aligned(motion)) if motion else ()
    return (*model[0], views, _stouter(cycle), tuple(figures.get("gear", ())))


def _sheet_train(
    self: LayersScenePreparation, art: SubjectArt, masks: list[PartMask],
) -> tuple[SubjectArt, list[PartMask], dict[str, Image.Image], Smoke | None] | None:
    """The character sheet of a locomotive: its model (a fresh side view, else the side view of
    its turnaround), the other views of its turnaround, and its smoke. ``None`` keeps the
    single redraw, and is reported, as the sheet is missing."""

    ask = getattr(self._designer, "sheets", None)
    if art.whole_card:
        return None
    if ask is None:
        _unredrawn(self, "train", "no_designer")
        return None
    model: list[tuple[SubjectArt, list[PartMask]]] = []
    figures: dict[str, list[Image.Image]] = {}

    def masked(picture: Image.Image) -> Image.Image | None:
        return design_mask(picture, min_piece_share=_TRAIN_PUFF_SHARE)

    def accept(name: str, found: bytes) -> bool:
        picture = _picture(found)
        if picture is None:
            return False
        if name == "model":
            mask = masked(picture)
            if mask is None or board_fidelity(art.image, picture, mask) < _BOARD_FAITHFUL:
                return False
            drawn = cut_subject(picture, mask)
            if drawn.whole_card:
                return False
            model[:] = [(
                replace(drawn, paper=(255, 255, 255)),
                carried_masks(masks, art.image, drawn.image),
            )]
            return True
        if name not in ("turnaround", "smoke"):
            return False
        cut = sheet_cells(picture, *SHEET_SHAPES[name], masked)
        if cut is None:
            return False
        figures[name] = cut
        return True

    ask(on_white(art), kind="train", accept=accept)
    if not model:
        raise _no_sheet("train", "model")
    views: dict[str, Image.Image] = {}
    if "turnaround" in figures:
        front, three_quarter, _side, back_quarter, rear = figures["turnaround"]
        views = {"front": front, "three_quarter_front": three_quarter, "rear": rear,
                 "three_quarter_rear": back_quarter}
    puffs = smoke_of(figures["smoke"]) if "smoke" in figures else None
    return (*model[0], views, puffs)


def _companions(
    self: LayersScenePreparation, codes: Sequence[str],
) -> dict[str, tuple[Image.Image, list[Image.Image] | None]]:
    """The 2D set of each person of ``codes``: the still picture and its walk frames, from the
    library, else drawn once by the designer. One with no picture is left out."""

    found: dict[str, tuple[Image.Image, list[Image.Image] | None]] = {}
    for code in codes:
        still = company.figure(code)
        if still is None and code in company.PEOPLE:
            still = _drawn_person(self, company.PEOPLE[code][1])
        if still is None:
            continue
        steps = company.walk_frames(code)
        if steps is None:
            steps = _drawn_walk(self, still)
        found[code] = (still, steps)
    return found


def _drawn_person(self: LayersScenePreparation, who: str) -> Image.Image | None:
    ask = getattr(self._designer, "person", None)
    if ask is None:
        return None

    def accept(data: bytes) -> bool:
        picture = _picture(data)
        return picture is not None and company.cut_figure(picture) is not None

    drawn = ask(who, style=_company_style(), accept=accept)
    picture = None if drawn is None else _picture(drawn)
    return None if picture is None else company.cut_figure(picture)


def _company_style() -> bytes | None:
    """The library's father on white: every companion is drawn like him."""

    father = company.figure("father")
    if father is None:
        return None
    page = Image.new("RGB", (father.width + 80, father.height + 80), "white")
    page.paste(father, (40, 40), father)
    buffer = io.BytesIO()
    page.save(buffer, "PNG")
    return buffer.getvalue()


def _drawn_walk(self: LayersScenePreparation, still: Image.Image) -> list[Image.Image] | None:
    ask = getattr(self._designer, "walk", None)
    if ask is None:
        return None
    page = Image.new("RGB", (still.width + 80, still.height + 80), "white")
    page.paste(still, (40, 40), still)
    buffer = io.BytesIO()
    page.save(buffer, "PNG")

    def accept(data: bytes) -> bool:
        sheet = _picture(data)
        return sheet is not None and company.walk_cells(sheet) is not None

    drawn = ask(buffer.getvalue(), accept=accept)
    sheet = None if drawn is None else _picture(drawn)
    return None if sheet is None else company.walk_cells(sheet)


def _as_tall(figure: Image.Image, other: Image.Image) -> Image.Image:
    """``figure`` cut to what is drawn and made as tall as what is drawn of ``other``."""

    drawn, like = figure.crop(figure.getbbox()), other.getbbox()
    if like is None:
        return figure
    high = like[3] - like[1]
    wide = max(1, round(drawn.width * high / drawn.height))
    return drawn.resize((wide, high), Image.Resampling.LANCZOS)


def _walker(
    self: LayersScenePreparation, art: SubjectArt, masks: list[PartMask], family: str | None,
    facing: str | None, views: dict[str, Image.Image], frames: WalkerFrames | None = None,
) -> WalkerMover:
    """The redraw as the journey draws it: rigged at the journey's own size, facing left."""

    if facing == "right":
        flip = Image.Transpose.FLIP_LEFT_RIGHT
        art = replace(art, image=art.image.transpose(flip))
        masks = [
            PartMask(part.concept, part.mask.transpose(flip),
                     None if part.hidden is None else part.hidden.transpose(flip))
            for part in masks
        ]
        facing = "left"
    parts = part_boxes_from_masks(
        clean_masks(art.image, masks, art.paper), (0, 0, *art.image.size)
    ) if masks else {}
    size = (1280, 720)
    shown = sized_subject(art, size)
    renderer = LayerRenderer(
        art, family=family, parts=parts, masks=masks, facing=facing, size=size, fps=FPS,
        subject_scale=min(TALL / shown.height, WIDE / shown.width),
        loose_limb=False,  # cut out on its own, a trunk takes the tusks across it with it
    )
    return WalkerMover(renderer, views, frames)


def _picture(found: bytes) -> Image.Image | None:
    try:
        with Image.open(io.BytesIO(found)) as opened:
            return opened.convert("RGB")
    except (OSError, ValueError):
        return None


_TONED_SUBJECTS = ("cat",)
_STOUT_SUBJECTS = ("cat",)  # their drawn walk has legs too thin to read


def _stouter(frames: tuple[Image.Image, ...]) -> tuple[Image.Image, ...]:
    """The walk frames with thicker legs, for the subjects whose drawn legs read as sticks."""

    if current_subject() not in _STOUT_SUBJECTS:
        return frames
    return tuple(stout(frame) for frame in frames)


def _redrawn(
    self: LayersScenePreparation, art: SubjectArt,
) -> tuple[SubjectArt, list[PartMask]] | None:
    """The clean redraw of a cut road vehicle (a car, a bus, a truck: the made things that have
    no character sheet), with its wheels, when the designer redraws one and its picture passes:
    one subject on white with a pair of tyres, faithful to the cut. Anything else keeps the cut,
    or makes no video where the redraw is required.
    """

    redraw = getattr(self._designer, "design", None)
    if art.whole_card:
        return None
    if redraw is None:
        _unredrawn(self, "vehicle", "no_designer")
        return None

    def checked(found: bytes) -> tuple[SubjectArt, list[PartMask]] | None:
        try:
            with Image.open(io.BytesIO(found)) as opened:
                design = opened.convert("RGB")
        except (OSError, ValueError):
            return None
        mask = design_mask(design)
        rolling = None if mask is None else design_wheels(design, mask)
        if mask is None or rolling is None or living_fidelity(art.image, design, mask) < FAITHFUL:
            _LOG.warning("layers_redraw_rejected")
            return None
        drawn = cut_subject(design, mask)
        box = mask.getbbox()
        if drawn.whole_card or box is None:
            return None
        wheels = [
            PartMask(part.concept, part.mask.crop(box)) for part in rolling
        ]
        return replace(drawn, paper=(255, 255, 255)), wheels

    kept: list[tuple[SubjectArt, list[PartMask]]] = []

    def accept(found: bytes) -> bool:
        result = checked(found)
        if result is not None:
            kept.append(result)
        return result is not None

    redraw(on_white(art), accept=accept)
    if not kept:
        _unredrawn(self, "vehicle", "side")
    return kept[0] if kept else None


def _views(self: LayersScenePreparation, cut_png: bytes) -> dict[str, Image.Image]:
    """The other redrawn sides of a road vehicle, each cut from its white."""

    ask = getattr(self._designer, "views", None)
    if ask is None:
        return {}

    def accept(found: bytes) -> bool:
        picture = _picture(found)
        return picture is not None and design_mask(picture) is not None

    cut: dict[str, Image.Image] = {}
    for name, found in ask(cut_png, accept=accept).items():
        picture = _picture(found)
        mask = None if picture is None else design_mask(picture)
        if picture is not None and mask is not None:
            view = picture.convert("RGBA")
            view.putalpha(mask)
            cut[name] = view.crop(mask.getbbox())
    return cut


def _plates(self: LayersScenePreparation) -> dict[str, Image.Image] | None:
    """The painted places of the ride story; without a road there is no story."""

    ask = getattr(self._scenery, "plates", None)
    if ask is None:
        return None
    painted = {name: _picture(found) for name, found in ask().items()}
    plates = {name: picture for name, picture in painted.items() if picture is not None}
    return plates if "road" in plates else None


def _places(
    self: LayersScenePreparation, family: str | None, work: Sequence[str] = (),
) -> dict[str, Image.Image]:
    """The painted places a walker's story may go through. A scenery source that
    has none of them is never asked for the road plates; the story then draws a meadow."""

    ask = getattr(self._scenery, "places", None)
    if ask is None:
        return {}
    names = WALKER_PLACES.get(family or "person", WALKER_PLATE_NAMES)
    may_use: tuple[str, ...] = ()
    kept = getattr(self._scenery, "kept", None)
    if work:
        # A job's story is set where the job is done (a kitchen and a market, a classroom):
        # only those places are asked for, painted or reported missing. The town a person's
        # story walks through and a garden (the writer may set a scene in one: a flower on the
        # way) are used where the library holds them, and never painted for a story that may
        # not visit them.
        may_use = tuple(dict.fromkeys((*names, "garden_path", "garden")))
        names = tuple(dict.fromkeys(job_way(work)))
        if kept is None:
            names, may_use = tuple(dict.fromkeys((*may_use, *names))), ()
    way = getattr(self._scenery, "way_plates", None)  # only what is already painted
    if kept is not None and family == "legs" and current_subject() in DRAWN_WALK_SUBJECTS:
        # A pet's story goes through the places the library holds: nothing is painted for
        # places its story never visits.
        found_all = kept(tuple(dict.fromkeys((*names, *LEG_EXTRA_PLACES)))) | (
            {} if way is None else way())
    else:
        found_all = ask(names) | ({} if way is None else way())
    if may_use and kept is not None:
        found_all = kept(may_use) | found_all
    if kept is not None and family == "legs":
        # The places of the subject's own scenes (a gate, a yard, a room) and the open ground
        # that gives its repeated scenes a plate each: only those the library already holds.
        found_all = kept(LEG_EXTRA_PLACES) | found_all
    painted = {name: _picture(found) for name, found in found_all.items()}
    return {name: picture for name, picture in painted.items() if picture is not None}


def _share_box(
    art: SubjectArt, crop: tuple[int, ...], frame: tuple[int, ...], size: tuple[int, int],
) -> tuple[float, float, float, float]:
    """Where the cut subject lies on the child's drawing, as shares of it."""

    left, top = crop[0] + frame[0], crop[1] + frame[1]
    return (left / size[0], top / size[1], (crop[0] + frame[2]) / size[0],
            (crop[1] + frame[3]) / size[1])


def _card_box(
    drawing: Image.Image,
    box: tuple[int, ...],
    found: tuple[Image.Image, list[PartMask], str | None] | None,
) -> tuple[float, float, float, float]:
    """Where the vehicle lies on the child's drawing, as shares of it."""

    bounds = None if found is None else found[0].getbbox()
    if bounds is not None:
        return (bounds[0] / drawing.width, bounds[1] / drawing.height,
                bounds[2] / drawing.width, bounds[3] / drawing.height)
    left, top, right, bottom = (min(max(edge / _GRID, 0.0), 1.0) for edge in box)
    return left, top, right, bottom


def _made(
    self: LayersScenePreparation, drawing_png: bytes, drawing_sha256: str, box: tuple, label: str,
    secondary: tuple = (), bends: bool = False,
) -> tuple[LayerAssets, bytes]:
    # lazy: the engine imports this module
    from sketch2life.infrastructure.story_video.layers.scene.engine import LayerAssets
    try:
        with Image.open(io.BytesIO(drawing_png)) as opened:
            drawing = opened.convert("RGB")
    except (OSError, ValueError):
        raise VideoPipelineError("VIDEO_SCENE_PREPARE_INPUT_INVALID") from None
    recipe = find_recipe([label]) if label else None
    subject_id = None if recipe is None else recipe.subject_id
    # The recipe (FEAT-113) says police, the story library says police_officer.
    if subject_id == "police":
        subject_id = "police_officer"
    words = set(label.casefold().split())
    if any(name in label.casefold() for name in (
        "train", "tàu hỏa", "tàu hoả", "tàu cao tốc", "tàu hơi nước",
    )):
        subject_id = "train"
    person = bool(words & {"girl", "boy", "person", "child", "human", "woman", "man", "người"})
    person = person or any(name in label.casefold() for name in ("bé gái", "bé trai"))
    vessel = (
        subject_id == "boat"
        or bool(words & {"boat", "ship", "sailboat", "canoe", "thuy\u1ec1n"})
        or "t\u00e0u th\u1ee7y" in label.casefold()
    )
    swimmer = named_swimmer(subject_id, words)
    fish = subject_id == "fish" or bool(words & {"fish", "c\u00e1"})
    plant = named_plant(subject_id, words, label)
    vehicle = subject_id in {
        "ambulance", "bicycle", "bus", "car", "carriage",
        "scooter", "tractor", "train", "truck",
    } or label.casefold().strip() in {"car", "vehicle"}
    if subject_id in _QUADRUPEDS:
        person = swimmer = plant = vehicle = False
    local_vehicle = vehicle_subject(drawing) if vehicle and subject_id != "train" else None
    card, card_box, design = None, (0.0, 0.0, 1.0, 1.0), None
    if vehicle:
        card, card_box = drawing, _card_box(drawing, box, local_vehicle)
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
    crop = grown_crop(
        drawing, (left * drawing.width, top * drawing.height,
                  right * drawing.width, bottom * drawing.height), crop, paper_bounds)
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
        mask = (
            bird_subject_mask(region, mask) if bird
            else outlined_subject_mask(region, mask, attached=not plant)
        )
        if subject_id == "train" and train_has_carriages(drawn):
            mask = drawn
        if plant and not bird:
            mask = plant_subject_mask(region, drawn, mask)
    butterfly = subject_id == "butterfly" or bool(words & {"butterfly", "bướm"})
    paired = wing_mask(region, mask) if bird or butterfly else None
    if paired is not None:
        mask = paired
    frame = mask.getbbox() or (0, 0, *region.size)
    self._boxed = False
    if paired is None:
        reading, offered = self._parts(region, frame, mask)
    else:
        reading, offered = None, []
    boxed = self._boxed
    # A drawn person is known by its arms: the reading finds two, which no animal has (a
    # doctor or a teacher is called by the job, not by a word for a person).
    person = person or (
        reading is not None and subject_id not in _QUADRUPEDS
        and not (bird or vessel or vehicle or plant or swimmer)
        and sum(concept == "arm" for concept, _ in reading.parts) >= 2
    )
    family = None if reading is None or reading.family == "none" else reading.family
    if bird or paired is not None:
        family = "wings"
    elif vessel:
        family = "boat"
    elif vehicle:
        family = "wheels"
    elif person:
        family = "person"
    elif swimmer:
        family = "swim"
    elif plant:
        family = "static"
    if local_wheels:
        offered.append(local_wheels)
    # Known to be an animal by what it is (not by the absence of other kinds: a drawn job
    # such as a firefighter is none of the others either).
    animal = (
        bird or swimmer or subject_id in _QUADRUPEDS or family in ("legs", "wings")
    ) and not (vessel or vehicle or person or plant)
    if person and local_vehicle is None:
        # A person's legs are often a light crayon line from the dark-edged clothes down to the
        # shoes: the outline leaves them out, so they are taken back from the photo mask (the
        # drawn ground they reach is dropped again by person_cut).
        mask = with_hanging_strokes(region, drawn, mask)
    if animal and family == "legs" and local_vehicle is None:
        # A legged animal does not carry the grass drawn under it in another crayon, nor the
        # paper that grass shut in between its legs.
        mask = without_drawn_ground(region, mask)
    if animal or person:
        # An animal's or a person's outline holds its body: paper it shuts in is the body's
        # (a white coat, a pale face), though a faint line let it run out. Vehicles and
        # plants keep their cut.
        mask = outline_filled(mask)
    art = cut_subject(region, mask)
    if family == "legs" and not art.whole_card:  # nor between two legs that stand close
        art = replace(art, image=without_ground_pockets(art.image, art.paper))
    if not art.whole_card:  # no paper may show where two parts meet
        art = replace(art, image=fill_joint_gaps(art.image, art.paper))
    if not art.whole_card and (animal or person):
        # An animal's or a person's body is often left paper inside its outline: that paper
        # is white, as on the table, not the photo's grey. Vehicles and plants keep their look.
        lifted, paper = paper_lifted(art.image, art.paper)
        art = replace(art, image=lifted, paper=paper)
    frame = (0, 0, *region.size) if art.whole_card else mask.getbbox()
    if card is None:
        card, card_box = drawing, _share_box(art, crop, frame, drawing.size)
    offered = [
        _with_feelers([part for part in cropped(masks, frame) if part.mask.getbbox()], label)
        for masks in offered
    ]
    if boxed and family == "legs":
        # Legs traced from the outline are cleaner than a box of it: they are tried first.
        traced = [cut for masks in offered if (cut := _four_separate_legs(art, masks))]
        offered = [*traced, *offered]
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
    if family == "swim" and not art.whole_card:
        # A fish is small in its water: room to be seen swimming a long way across it.
        scale = _SWIMMER_SCALE
    if rig_motion.RIDER_SHOWN:
        scale *= rig_motion.rider_room(subject_id, art.image)  # a bicycle carries its rider
    if family == "person" and reading is not None:
        # A cut that names a part the reading did not find (a beak on a face) is a bad cut:
        # another is taken while one is left.
        found = {concept for concept, _ in reading.parts}
        offered = [
            masks for masks in offered if all(part.concept in found for part in masks)
        ] or offered
    masks = _moving_cut(
        art, family, offered, facing, sized_subject(art, self._size, scale), bird=bird,
    )
    if not (bird or swimmer or person or plant or subject_id in _QUADRUPEDS):
        # A made thing drops a grey smudge of the paper; a living one, often left the white
        # of the paper inside sparse strokes, keeps its whole cut.
        art, masks = without_paper_shadows(art, masks)
    if family == "boat":
        # A vessel rolls on no wheels: round portholes a part finder calls wheels are not.
        masks = [part for part in masks if part.concept != "wheel"]
    child_consist = subject_id == "train" and has_wagons(art.image, masks)
    if family in ("wheels", "boat") and not art.whole_card and not child_consist:
        # A vehicle does not carry the road or the waves the child drew under it.
        art, masks = clear_of_ground(art, masks)
    views, plates = None, None
    if family == "wheels" and subject_id not in _SHEETED_WHEELS and not art.whole_card:
        # A road vehicle has no character sheet: its cut, and only the cut, is redrawn clean
        # once, and it rides the painted road of the library; motion stays in code.
        cut_png = None if self._designer is None else on_white(art)
        redrawn = _redrawn(self, art)
        if redrawn is not None and cut_png is not None:
            art, masks = redrawn
            design = art.image
            plates = _plates(self)
            if plates is not None:
                views = _views(self, cut_png)
    if family == "wheels" and not art.whole_card:
        # A vehicle drawn as crayon lines keeps only its lines: the paper it shuts in (inside a
        # wheel, between the frame tubes) is see-through, as the street behind it shows.
        # A vehicle no one rides on a frame (a train, a car) keeps its body shut instead.
        ridden = rig_motion.rider_room(subject_id) < 1.0
        art = replace(art, image=open_strokes(art.image, solid=not ridden))
    if family == "person" and not art.whole_card:
        # A person does not carry the grass drawn under the feet, nor small see-through
        # holes the cut left in pale crayon.
        art, masks = person_cut(art, masks)
    walker_views: dict[str, Image.Image] | None = None
    work: tuple[str, ...] = ()
    walker_frames: WalkerFrames | None = None
    walked: list[steps.Steps] = []  # a profession's drawn walk
    armed: list[Image.Image] = []  # ... and its drawn arm poses
    bent: list[Image.Image] = []  # a person's drawn poses of bending down, when its story bends
    if family in ("legs", "person") and not (bird or vessel or art.whole_card):
        # A person or an animal may be redrawn clean as well: as a character sheet whose
        # frames are played, else as one picture rigged and moved by code.
        cut_art = art
        sheeted = _sheet_walker(
            self, art, masks, family, bent if bends else None, walked, armed)
        if sheeted is not None:
            art, masks, walker_views, walker_frames = sheeted
            views = walker_views
        if walker_views is not None:
            design = art.image
            work = KnowledgeFamilyRepository().job_places(label)
            plates = _places(self, family, work)
            card = drawing
            card_box = _share_box(cut_art, crop, frame, drawing.size)
    if local_beak is not None and not any(part.concept == "beak" for part in masks):
        masks.append(local_beak)
    # A chicken never flies, whatever the reading says: read as a flyer it floats, crosses the
    # picture and does nothing the words tell.
    fowl = current_subject() in rig_motion.AUTO_BIRD_SUBJECTS
    flyer = reading is not None and reading.family == "wings" and not fowl
    if (bird and paired is None and facing in ("left", "right") and not art.whole_card
            and not flyer):
        # Behaviour comes from what the drawing shows, not from which bird it is: a bird
        # seen from the side, wings folded, standing on two legs it can step on walks; it
        # does not hover. Without such legs it keeps its other motion, and so does a bird
        # that the reading of the drawing finds flies with its wings.
        walking = _walking_bird(
            art, sized_subject(art, self._size, scale), masks, offered, facing,
        )
        if walking is not None:
            masks, family = walking, "legs"
            beak = next((part for part in masks if part.concept == "beak"), None)
            if beak is not None and not any(part.concept == "head" for part in masks):
                head = bird_head(art, beak, facing)
                if head is not None:
                    masks.append(head)
            if not any(part.concept == "wing" for part in masks):
                wing = bird_wing(art, next(
                    (part for part in masks if part.concept == "head"), None,
                ))
                if wing is not None:
                    masks.append(wing)
        elif fowl:
            # Its legs could not be cut: its skeleton, read off the outline, walks it all the same.
            _LOG.warning("layers_fowl_legs_uncut")
            family = "legs"
    if vessel:
        motion, effect = "sway", "clouds"
    elif bird and family == "legs":
        motion, effect = "travel", "none"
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
    place = "meadow" if subject_id == "train" else place_for(effect, motion, family)
    if swimmer:
        # What else the child drew round a swimmer (a sun, waves) does not swim with it. A
        # puff, a rope or a flag that the drawing holds on to stays with what holds it.
        art, masks = without_strays(art, masks)
    ground_bird = bird and (family == "legs" or (
        subject_id in {"chicken", "duck", "peacock"} and not flyer
    ))
    train = subject_id == "train"
    if vessel or swimmer or train:
        art, masks = without_flecks(art, masks)
    kind = train_kind(label, art.image) if train else None
    own_wagons = child_consist or train and has_wagons(art.image, masks)
    extra_wagon = (wagon_art(on_white(art), kind, self._designer)
                   if kind and not own_wagons and not art.whole_card else None)
    sailboat = vessel and not art.whole_card and has_sail(art.image)
    plane = subject_id == "airplane"
    bicycle = subject_id == "bicycle"
    cycle: tuple[Image.Image, ...] = ()
    gear_figures: tuple[Image.Image, ...] = ()
    train_smoke: Smoke | None = None
    if vessel or swimmer or train or ground_bird or plane or bird or plant or bicycle:
        # A character sheet first (model, motion, the turnaround of a made thing); else one
        # clean redraw. Either carries the labelled parts, including every wheel of a
        # locomotive.
        sheet_kind = (
            "vessel" if vessel else "fish" if fish else "swimmer" if swimmer
            else "aircraft" if plane else "bird" if bird else "bicycle" if bicycle else None
        )
        made_sheeted = None if sheet_kind is None else _sheet_subject(self, art, masks, sheet_kind)
        if (made_sheeted is not None and ground_bird and facing in ("left", "right")
                and current_subject() not in rig_motion.AUTO_BIRD_SUBJECTS):
            # A bird on two legs walks on the model's own legs, found anew where the cut's do
            # not fit them; a model it cannot walk on is not used (and the cut is shown only
            # where the redraw is not required).
            legs = _walking_bird(
                made_sheeted[0], sized_subject(made_sheeted[0], self._size, scale),
                made_sheeted[1], (),
                facing,
            )
            if legs is None:
                _LOG.warning("layers_sheet_model_unwalkable")
                _unredrawn(self, "bird", "unwalkable_model")
                made_sheeted = None
            else:
                made_sheeted = (
                    made_sheeted[0], legs, made_sheeted[2], made_sheeted[3], made_sheeted[4],
                )
        trained = None if not train or child_consist else _sheet_train(self, art, masks)
        if trained is not None:
            art, masks, train_views, train_smoke = trained
            views = train_views or views
        elif made_sheeted is not None:
            art, masks, sheet_views, cycle, gear_figures = made_sheeted
            if sheet_views:
                views = sheet_views
            if bicycle:  # the sheet's model is held open like the cut: the street shows through
                art = replace(art, image=open_strokes(art.image, solid=False, line=True))
        if trained is not None or made_sheeted is not None:
            design = art.image
        if bird and not any(part.concept == "wing" for part in masks):
            # The redraw shows a wing the child's crayon hid: it beats as a drawn one does.
            wing = bird_wing(art, next(
                (part for part in masks if part.concept == "head"), None,
            ))
            if wing is not None:
                masks.append(wing)
    parts = (
        part_boxes_from_masks(
            clean_masks(art.image, masks, art.paper), (0, 0, *art.image.size)
        )
        if masks
        else {}
    )
    if family == "legs" and len(parts.get(PART_CONCEPTS["leg"], ())) == 3:
        motion = "hop"  # three legs have no walk
    if bird and _CREST not in parts:
        # A crest or comb a story names is pointed at; it is not a part that moves alone.
        head = next((part for part in masks if part.concept == "head"), None)
        beak = next((part for part in masks if part.concept == "beak"), None)
        crest = None if head is None or beak is None else bird_crest_box(art, head, beak)
        if crest is not None:
            parts = {**parts, _CREST: part_boxes_from_masks(
                [_box_mask("head", crest, art.image.size)], (0, 0, *art.image.size),
            )[PART_CONCEPTS["head"]]}
    rooted = plant and family == "static"
    if rooted and reads_outline_parts(subject_id) and not art.whole_card:
        # Plants only: the trunk and the crown are read from the outline, to be pointed at.
        flower = named_flower(subject_id, words)
        parts = {**plant_part_boxes(art.image, flower=flower), **parts}
    renderer = LayerRenderer(
        art,
        family=family,
        bird=bird,
        parts=parts,
        masks=masks,
        facing=facing,
        # The renderer's own place stands behind a scene only when it has no setting; the
        # scenes' settings bring their own pictures, so the gap is reported when shown.
        backdrop=backdrop_for(place, self._size, drawing_sha256, self._pictures, report=False),
        size=self._size,
        fps=FPS,
        subject_scale=scale,
        plant=rooted,
    )
    renderer.taxis = plane
    renderer.cycle = cycle
    if plane:
        renderer._wings = None
    renderer.gear_figures = gear_figures
    renderer.bend_figures = tuple(bent)
    renderer.walk_steps = walked[0] if walked else None
    renderer.arm_poses = tuple(armed)
    renderer.sailboat = sailboat
    renderer.train = train
    renderer.smoke_sheet = train_smoke
    renderer.big_ears = subject_id == "elephant" or "voi" in words
    renderer.rig = load_rig(subject_id, art.image)
    if family == "boat":  # it sails the way its bow points, whichever way it was drawn
        bow = rig_motion.vessel_facing(renderer)
        if bow is not None:
            facing = renderer._facing = bow
    renderer.train_kind = kind
    renderer.wagons = train and not own_wagons and not art.whole_card
    renderer.wagon_art = extra_wagon
    renderer.lamps = not renderer.train
    if walker_frames is not None and subject_id != "elephant" and "voi" not in words:
        # Spread ears are an elephant's flap; on a cat or a dog they only blow up.
        walker_frames = replace(walker_frames, states={
            name: still for name, still in walker_frames.states.items() if name != "ears"})
    walker = None
    if walker_views is not None:
        walker = _walker(self, art, masks, family, facing, walker_views, walker_frames)
        walker.renderer.bend_figures = tuple(bent)
        walker.renderer.walk_steps = renderer.walk_steps
        walker.renderer.arm_poses = renderer.arm_poses
        if walked or armed:  # (its skeleton may have been read already, as it was built)
            walker.renderer.__dict__.pop("_fixed_rig", None)
    assets = LayerAssets(
        label, art, tuple(masks), parts, family, facing, motion, effect, place, renderer,
        drawing_sha256, self._pictures, things_for(self._things, drawing_sha256),
        card=card, card_box=card_box, design=design, views=views, plates=plates, walker=walker,
        pedalled=subject_id == "bicycle", work=work, lamps=subject_id != "train",
    )
    _LOG.info(
        "layers_prepared family=%s parts=%d rig=%s cut=%s base_place=%s",
        family, len(masks), renderer.report.rig, "local_boxes" if boxed else "model", place,
    )
    _LOG.info(
        "layers_walker views=%s frames=%s states=%s plates=%d", walker_views is not None,
        walker_frames is not None,
        ",".join(walker_frames.states) if walker_frames is not None else "", len(plates or {}),
    )
    # The keyframe shows the subject on its own, on the renderer's plain paper: it is no scene of
    # the video, so the paper under it is not reported as a missing background.
    own = renderer._backdrop
    if own is not None and own.unreported:
        renderer._backdrop = replace(own, unreported=False)
    first = next(iter(renderer.frames(LayerScene(1_000 // FPS, motion, effect, ()))))
    renderer._backdrop = own
    return assets, _png(first)


def _parts(
    self: LayersScenePreparation, region: Image.Image, frame: tuple,
    subject: Image.Image | None = None,
) -> tuple[Any, list[list[PartMask]]]:
    """What the reader says about the subject, and the cuts of its parts over ``frame``.

    When the cutter fails, the parts are cut here from the reading's boxes and the subject's
    silhouette, so a slow or cold cutter does not leave the drawing one stiff piece.
    """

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
        _LOG.warning("layers_parts_cut_locally code=%s", error.code)
        self._boxed = True
        local = [] if subject is None else _boxed_cut(reading, subject, window)
        return reading, [local] if local else []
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
