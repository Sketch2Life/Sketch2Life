"""Making a subject's layer assets from its drawing: the cut, its parts and its rig."""

from __future__ import annotations

import io
import logging
from collections.abc import Sequence
from dataclasses import replace
from typing import TYPE_CHECKING, Any, Final

from PIL import Image

from sketch2life.application.video_pipeline.age_profile import FPS
from sketch2life.application.video_pipeline.ports import VideoPipelineError
from sketch2life.domain.layer_places import place_for
from sketch2life.domain.layer_profiles import PROFILES, STILL, profile_for_subject
from sketch2life.domain.layer_rig import PART_CONCEPTS, antennae_among, facing_of
from sketch2life.domain.layer_scene import LayerScene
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
from sketch2life.infrastructure.story_video.layers.core.parts import (
    PartMask,
    binary,
    cropped,
    part_boxes_from_masks,
)
from sketch2life.infrastructure.story_video.layers.core.shadows import without_paper_shadows
from sketch2life.infrastructure.story_video.layers.core.strays import without_strays
from sketch2life.infrastructure.story_video.layers.core.things import things_for
from sketch2life.infrastructure.story_video.layers.families.bird.wings import wing_mask
from sketch2life.infrastructure.story_video.layers.families.person.cut import person_cut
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
    fidelity,
)
from sketch2life.infrastructure.story_video.layers.families.walker.journey import (
    WALKER_PLATE_NAMES,
)
from sketch2life.infrastructure.story_video.layers.families.walker.mover import (
    TALL,
    WIDE,
    WalkerMover,
)
from sketch2life.infrastructure.story_video.layers.families.walker.redraw import (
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
_QUADRUPEDS: Final = frozenset({
    "cat", "cow", "deer", "dog", "elephant", "goat", "horse", "pig", "rabbit", "turtle", "unicorn",
})
_SPARE: Final = 0.08  # the model's subject box is widened by this share on every side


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


def _redrawn(
    self: LayersScenePreparation, art: SubjectArt,
) -> tuple[SubjectArt, list[PartMask]] | None:
    """The clean redraw of a cut vehicle, with its wheels, when a designer is given and its
    picture passes: one subject on white with a pair of tyres, faithful to the cut. Anything
    else keeps the cut.
    """

    if self._designer is None or art.whole_card:
        return None

    def checked(found: bytes) -> tuple[SubjectArt, list[PartMask]] | None:
        try:
            with Image.open(io.BytesIO(found)) as opened:
                design = opened.convert("RGB")
        except (OSError, ValueError):
            return None
        mask = design_mask(design)
        rolling = None if mask is None else design_wheels(design, mask)
        if mask is None or rolling is None or fidelity(art.image, design, mask) < FAITHFUL:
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

    self._designer.design(on_white(art), accept=accept)
    return kept[0] if kept else None


def _redrawn_walker(
    self: LayersScenePreparation, art: SubjectArt, masks: list[PartMask],
) -> tuple[SubjectArt, list[PartMask]] | None:
    """The clean redraw of a cut person or animal, with the cut's parts laid on it, when a
    designer is given and its picture is faithful to the cut. Anything else keeps the cut.
    """

    if self._designer is None or art.whole_card:
        return None
    kept: list[tuple[SubjectArt, list[PartMask]]] = []

    def accept(found: bytes) -> bool:
        design = _picture(found)
        mask = None if design is None else living_mask(design)
        if design is None or mask is None or living_fidelity(art.image, design, mask) < FAITHFUL:
            _LOG.warning("layers_redraw_rejected")
            return False
        drawn = cut_subject(design, mask)
        if drawn.whole_card:
            return False
        kept.append((
            replace(drawn, paper=(255, 255, 255)), carried_masks(masks, art.image, drawn.image),
        ))
        return True

    self._designer.design(on_white(art), accept=accept, living=True)
    return kept[0] if kept else None


def _walker(
    self: LayersScenePreparation, art: SubjectArt, masks: list[PartMask], family: str | None,
    facing: str | None, views: dict[str, Image.Image],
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
    return WalkerMover(renderer, views)


def _picture(found: bytes) -> Image.Image | None:
    try:
        with Image.open(io.BytesIO(found)) as opened:
            return opened.convert("RGB")
    except (OSError, ValueError):
        return None


def _views(
    self: LayersScenePreparation, cut_png: bytes, *, living: bool = False,
) -> dict[str, Image.Image]:
    """The other redrawn sides of the subject, each cut from its white."""

    ask = getattr(self._designer, "views", None)
    if ask is None:
        return {}

    def accept(found: bytes) -> bool:
        picture = _picture(found)
        return picture is not None and masked(picture) is not None

    masked = living_mask if living else design_mask
    cut: dict[str, Image.Image] = {}
    asked = {"living": True} if living else {}
    for name, found in ask(cut_png, accept=accept, **asked).items():
        picture = _picture(found)
        mask = None if picture is None else masked(picture)
        if picture is not None and mask is not None:
            view = picture.convert("RGBA")
            view.putalpha(mask)
            cut[name] = view.crop(mask.getbbox())
    return cut


def _plates(self: LayersScenePreparation) -> dict[str, Image.Image] | None:
    """The painted places of the ride story; without a road there is no story."""

    if self._scenery is None:
        return None
    painted = {name: _picture(found) for name, found in self._scenery.plates().items()}
    plates = {name: picture for name, picture in painted.items() if picture is not None}
    return plates if "road" in plates else None


def _places(self: LayersScenePreparation) -> dict[str, Image.Image]:
    """The painted places a walker's story may go through. A scenery source that
    has none of them is never asked for the road plates; the story then draws a meadow."""

    ask = getattr(self._scenery, "places", None)
    if ask is None:
        return {}
    painted = {name: _picture(found) for name, found in ask(WALKER_PLATE_NAMES).items()}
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
    secondary: tuple = (),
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
    words = set(label.casefold().split())
    person = bool(words & {"girl", "boy", "person", "child", "human", "woman", "man", "người"})
    person = person or any(name in label.casefold() for name in ("bé gái", "bé trai"))
    vessel = (
        subject_id == "boat"
        or bool(words & {"boat", "ship", "sailboat", "canoe", "thuy\u1ec1n"})
        or "t\u00e0u th\u1ee7y" in label.casefold()
    )
    swimmer = named_swimmer(subject_id, words)
    plant = named_plant(subject_id, words, label)
    vehicle = subject_id in {
        "ambulance", "bicycle", "bus", "car", "carriage",
        "scooter", "tractor", "train", "truck",
    } or label.casefold().strip() in {"car", "vehicle"}
    if subject_id in _QUADRUPEDS:
        person = swimmer = plant = vehicle = False
    local_vehicle = vehicle_subject(drawing) if vehicle else None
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
    elif swimmer and family is None:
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
    if family in ("wheels", "boat") and not art.whole_card:
        # A vehicle does not carry the road or the waves the child drew under it.
        art, masks = clear_of_ground(art, masks)
    views, plates = None, None
    if family == "wheels" and not art.whole_card:
        # The cut, and only the cut, may be redrawn clean; motion stays in code.
        cut_png = None if self._designer is None else on_white(art)
        redrawn = _redrawn(self, art)
        if redrawn is not None and cut_png is not None:
            art, masks = redrawn
            design = art.image
            plates = _plates(self)
            if plates is not None:
                views = _views(self, cut_png)
    if family == "person" and not art.whole_card:
        # A person does not carry the grass drawn under the feet, nor small see-through
        # holes the cut left in pale crayon.
        art, masks = person_cut(art, masks)
    walker_views: dict[str, Image.Image] | None = None
    if family in ("legs", "person") and not (bird or vessel or art.whole_card):
        # A person or an animal may be redrawn clean as well; it is rigged and moved by code.
        cut_png = None if self._designer is None else on_white(art)
        cut_art = art
        redrawn = _redrawn_walker(self, art, masks)
        if redrawn is not None and cut_png is not None:
            art, masks = redrawn
            design = art.image
            plates = _places(self)
            walker_views = views = _views(self, cut_png, living=True)
            card = drawing
            card_box = _share_box(cut_art, crop, frame, drawing.size)
    if local_beak is not None and not any(part.concept == "beak" for part in masks):
        masks.append(local_beak)
    flyer = reading is not None and reading.family == "wings"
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
    place = place_for(effect, motion, family)
    if swimmer:
        # What else the child drew round a swimmer (a sun, waves) does not swim with it. A
        # puff, a rope or a flag that the drawing holds on to stays with what holds it.
        art, masks = without_strays(art, masks)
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
        backdrop=backdrop_for(place, self._size, drawing_sha256, self._pictures),
        size=self._size,
        fps=FPS,
        subject_scale=scale,
        plant=rooted,
    )
    walker = None
    if walker_views is not None:
        walker = _walker(self, art, masks, family, facing, walker_views)
    assets = LayerAssets(
        label, art, tuple(masks), parts, family, facing, motion, effect, place, renderer,
        drawing_sha256, self._pictures, things_for(self._things, drawing_sha256),
        card=card, card_box=card_box, design=design, views=views, plates=plates, walker=walker,
    )
    _LOG.info(
        "layers_prepared family=%s parts=%d rig=%s cut=%s base_place=%s",
        family, len(masks), renderer.report.rig, "local_boxes" if boxed else "model", place,
    )
    first = next(iter(renderer.frames(LayerScene(1_000 // FPS, motion, effect, ()))))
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
