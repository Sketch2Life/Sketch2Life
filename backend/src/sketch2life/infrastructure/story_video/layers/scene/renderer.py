"""Draws a planned scene: background, effects, the child's subject, then what explains the fact.

The subject is only placed, scaled, turned and revealed, and the parts that pass their check are
turned where they join; nothing repaints it. Highlights go behind it and labels beside what is
taught. With a scene's setting, the camera's distance, the light, the things named and the way the
subject goes come from it. The same input gives the same frames.
"""

from __future__ import annotations

import math
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Final

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageStat

from sketch2life.application.video_pipeline.ports import VideoPipelineError
from sketch2life.domain.drawn_part_words import LESSON_PART_WORDS
from sketch2life.domain.drawn_text_check import (
    DrawnText,
    ExpectedDrawnText,
    TextMaskRegion,
)
from sketch2life.domain.layer_places import grounded
from sketch2life.domain.layer_rig import (
    PART_CONCEPTS,
    Walk,
)
from sketch2life.domain.layer_scene import INVITATION_TEXT, Box, Event, LayerScene
from sketch2life.infrastructure.story_video.layers.core import crowd
from sketch2life.infrastructure.story_video.layers.core.art import SubjectArt
from sketch2life.infrastructure.story_video.layers.core.backdrop import (
    Backdrop,
    drawn_backdrop,
    painted_backdrop,
    report_missing_place,
)
from sketch2life.infrastructure.story_video.layers.core.bend import (
    BIRD_WALK,
    WALKING_RIGS,
    Bend,
    BendingRig,
    Source,
    build_bending_rig,
)
from sketch2life.infrastructure.story_video.layers.core.daylight import (
    Daylight,
    daylit,
    daylit_strip,
)
from sketch2life.infrastructure.story_video.layers.core.living import (
    ROOMS,
    LivingBackdrop,
    in_the_sky,
)
from sketch2life.infrastructure.story_video.layers.core.mouth import find_mouth
from sketch2life.infrastructure.story_video.layers.core.parts import PartMask
from sketch2life.infrastructure.story_video.layers.core.picture_library import (
    PictureLibrary,
    current_subject,
)
from sketch2life.infrastructure.story_video.layers.core.render_shared import (
    _SAFE,
    _TAUGHT,
    Rect,
    _Crossing,
    _ease,
    _landmark,
)
from sketch2life.infrastructure.story_video.layers.core.rig import Rig, build_rig
from sketch2life.infrastructure.story_video.layers.core.setting import (
    VIEW_SIZE,
    Placed,
    Setting,
    is_toy,
    seen_through,
)
from sketch2life.infrastructure.story_video.layers.core.sky_world import SkyWorld, sky_world
from sketch2life.infrastructure.story_video.layers.core.stage import default_background, draw_effect
from sketch2life.infrastructure.story_video.layers.core.things import stirred
from sketch2life.infrastructure.story_video.layers.core.water import (
    UNDER_WATER,
    _water_level,
    _water_span,
)
from sketch2life.infrastructure.story_video.layers.core.water import (
    _water_band as _water_band,
)
from sketch2life.infrastructure.story_video.layers.core.water import (
    _water_band_level as _water_band_level,
)
from sketch2life.infrastructure.story_video.layers.families import rig_motion
from sketch2life.infrastructure.story_video.layers.families.bird import rendering as renderer_bird
from sketch2life.infrastructure.story_video.layers.families.bird.wings import (
    split_wings,
    stroke,
)
from sketch2life.infrastructure.story_video.layers.families.person import (
    rendering as renderer_person,
)
from sketch2life.infrastructure.story_video.layers.families.person import steps
from sketch2life.infrastructure.story_video.layers.families.person.profile import (
    drawn_profile,
    own_profile,
)
from sketch2life.infrastructure.story_video.layers.families.plant import rendering as renderer_plant
from sketch2life.infrastructure.story_video.layers.families.poultry import (
    rendering as renderer_poultry,
)
from sketch2life.infrastructure.story_video.layers.families.quadruped import (
    rendering as renderer_quadruped,
)
from sketch2life.infrastructure.story_video.layers.families.quadruped.trunk import (
    LimbOnRig,
    head_limb_relabelled,
    limb_on_rig,
)
from sketch2life.infrastructure.story_video.layers.families.swimmer import (
    rendering as renderer_swimmer,
)
from sketch2life.infrastructure.story_video.layers.families.vehicle import (
    bell,
)
from sketch2life.infrastructure.story_video.layers.families.vehicle import (
    rendering as renderer_vehicle,
)
from sketch2life.infrastructure.story_video.layers.families.vehicle.airplane import (
    STEPS_MS,
    altitude,
    rolls_in_ms,
)
from sketch2life.infrastructure.story_video.layers.families.vehicle.sheet_smoke import (
    Smoke,
    sheet_plume,
)
from sketch2life.infrastructure.story_video.layers.families.vehicle.story import (
    VehicleRide,
    draw_lamps,
)
from sketch2life.infrastructure.story_video.layers.families.vehicle.tracks import (
    draw_tracks,
    draw_wagons,
    rail_glow,
)
from sketch2life.infrastructure.story_video.layers.families.vehicle.vessel import (
    boarding_party,
    dock_at,
    funnel_mouth,
    on_deck,
    plume,
    smoke,
    steam,
    wind_in_sail,
)
from sketch2life.infrastructure.story_video.layers.families.walker.company import hose_run
from sketch2life.infrastructure.story_video.layers.scene import crossing as renderer_crossing
from sketch2life.infrastructure.story_video.layers.scene import labels as renderer_labels
from sketch2life.infrastructure.story_video.layers.scene import posing as renderer_posing
from sketch2life.infrastructure.story_video.layers.scene import route as renderer_route
from sketch2life.infrastructure.story_video.layers.scene import stagecraft, turns
from sketch2life.infrastructure.story_video.layers.scene import teaching as renderer_teaching
from sketch2life.infrastructure.story_video.layers.scene.gestures import (
    amount_at,
    fire_left,
    reach_over,
)
from sketch2life.infrastructure.story_video.layers.scene.labels import _YELLOW as _YELLOW
from sketch2life.infrastructure.story_video.layers.scene.posing import _WITH_PICTURE
from sketch2life.infrastructure.story_video.layers.scene.set_pieces import (
    eaten_down,
    ground_contacts,
    kind_of,
    left_at,
)
from sketch2life.infrastructure.story_video.layers.scene.subject_look import (
    _BACKING_PAD,
    _body_of,
    _body_tint,
    _gaps_closed,
    _hue_alike,
    _pale_backing,
    _rim,
    _window,
    sized_subject,
)
from sketch2life.infrastructure.story_video.layers.scene.told_story import ToldStory
from sketch2life.infrastructure.story_video.layers.scene.transitions import (
    _PAN_BAND,
    SceneEdge,
    overlap,
    passing,
    slid,
)
from sketch2life.infrastructure.story_video.layers.scene.weather import RAIN_GROWS_MS
from sketch2life.infrastructure.story_video.typography import (
    story_font,
    story_label_font,
)

_REVEAL_MS: Final = 650
_PAN_MS: Final = 380  # the picture slides to the next place over this long on each side of a cut
_TAG_MS: Final = 1_200  # a word tag stays on screen this long
_CLOSING_FADE_MS: Final = 900  # the last picture of a story goes dark over this long
_FLOWER_SWAY: Final = 4.0  # degrees to either side
_CAMERA_MS: Final = 1_100  # the camera takes this long to come near, and to go back
_CAMERA_WAIT_MS: Final = 250
_SUN_SHOWN: Final = 1.6  # of its radius: what of a sun and its rays a near view keeps
_IDLE_WAG: Final = 0.4
_ROLL_ON_MS: Final = 2_400.0  # a bike still rolling at the cut brakes to a stop in this long
_RIDER_BELOW: Final = 0.07  # and the ground under the wheels
_PLANT_MS: Final = 900.0  # a rider that has stopped puts a foot down in this long
_PARK_SMALLER: Final = 0.30  # of its size: a bike at the shed's door is smaller than on the road
_PARK_IN: Final = 0.6  # of the last scene: by then the bike stands in its shed
_PARK_DEEPER: Final = 0.18  # ... smaller again as it goes in
_PARK_RISE: Final = 0.13  # ... and higher in the picture, as a thing farther off is
_DOCK_BOAT: Final = 0.8  # of its size: a boat moored at a pier is not bigger than the pier
_BANK_FEET: Final = 0.07  # of the picture's height below the water's edge: on the pier's planks
_TOES: Final = 0.12  # of its height: how far over its ground line a bird's drawn toes may end
_ASHORE_FROM: Final = 0.7  # of the scene: from here on they go over the plank to the pier
_QUAY: Final = 0.68  # ... where the planks begin in a picture whose water is not found
_DOCK_SWELL: Final = 0.004  # ... how far the water lifts it there, and in what time
_DOCK_SWELL_MS: Final = 2_600.0
_DOCK_CLEAR: Final = 0.012  # ... above that edge: the lowest a hull lies in the water
_BOAT_LEAST: Final = 0.35  # the share of its rolling a boat keeps when the frame is tight
_GROUND: Final = 0.80  # the feet stand above the captions
_FLIGHT_MS: Final = 1_000  # a traveller leaves by one edge, or comes in by the other
_CUT_SHARE: Final = 0.25  # the end of that time, the picture empty while the place changes


def _flight_sky(size: tuple[int, int]) -> Image.Image:
    """The sky a plane climbs into: the library's sky plate (never drawn in code)."""

    plate = PictureLibrary(subject=current_subject()).background("sky_clouds", "day")
    if plate is None:
        return drawn_backdrop("sky", size).at(0)  # reported missing
    return painted_backdrop(plate, 0.9, size, "sky").at(0)


_PLACE_BLEND: Final = 0.22  # of a crossing's time next to the cut, when two places blend
# A walker steps round a flat thing on its way (``_stepped_round``): how far before the middle
# of the walker its feet reach (of its width), and how far in front of the thing its feet pass
# (of the picture's height). Which things lie flat is the plan's to say (``SceneEdge.ahead``).
_FOOT_REACH: Final = 0.2
_ROUND_CLEAR: Final = 0.03
# A four-legged walker goes round behind a thing lying on the ground (``_round_lying``): how
# steeply its way goes up the picture and down again beside the thing (pixels up for each
# across), how much of its height from the bottom holds its soles, and over how much of the
# picture's width the thing's ragged upper outline (twigs, ripples) is evened out.
_ROUND_SLOPE: Final = 0.45
_AT_EDGE: Final = 0.006  # of the picture's height: its feet from the edge of a thing it came to
_SOLES: Final = 0.06
_OUTLINE_EVEN: Final = 0.02
# The strip of ground laid over the soles is left out when the soles are not at it: this far
# (of the picture's height) above or below the strip it would show as a line of its own.
_STRIP_NEAR: Final = 0.01
# Effects that only decorate; a painted picture needs none.
_DECORATION: Final = ("sparkles", "stars", "clouds", "leaves")


@dataclass
class RenderReport:
    frames: int = 0
    outside_frame: int = 0
    subject_boxes: list[tuple[int, int, int, int]] = field(default_factory=list)
    labels: int = 0
    label_over_taught: int = 0
    label_over_subject: int = 0
    taught_under_captions: int = 0  # frames where the explained part reached the caption area
    rings: int = 0  # rings drawn, one per frame and ringed event
    numbers_shown: list[int] = field(default_factory=list)
    number_places: dict[int, tuple[float, float]] = field(default_factory=dict)  # on screen, last
    number_points: dict[int, tuple[float, float]] = field(default_factory=dict)  # last anchors
    number_radius: float = 0.0
    leg_word_gap: float | None = None  # between the word for the legs and the nearest leg, last
    numbers_over_subject: int = 0  # numbers that had to be drawn over the drawing
    zoom: float = 1.0  # the nearest the camera came
    cut_by_camera: int = 0  # frames where moving in left part of the subject outside
    texts: set[str] = field(default_factory=set)
    drawn_text: list[DrawnText] = field(default_factory=list)
    text_mask_regions: list[TextMaskRegion] = field(default_factory=list)
    dropped_labels: set[Event] = field(default_factory=set)
    label_spots: list[int] = field(default_factory=list)  # which place each drawn label took
    motion_scale: float = 1.0  # below 1: movement was made smaller to keep the subject in the frame
    rig: str = "NO_FAMILY"  # "ok" when parts move on their own, else why they stay still
    walked_px: float = 0.0


def swayed(
    picture: Image.Image, angle: float, most: float,
) -> tuple[Image.Image, tuple[int, int]]:
    """A standing thing turned about the middle of its foot, and how far its corner moved.

    A picture cut close to its ink has no room to lean: turning it inside its own canvas cuts
    a flat edge off whatever swings past the side. The canvas is widened first by the furthest
    the top can swing at ``most`` degrees, the same for every angle, so the thing never jumps.
    """

    reach = math.radians(abs(most))
    lean = picture.height * math.sin(reach) + picture.width * (1 - math.cos(reach)) / 2
    side = math.ceil(lean) + 2
    top = math.ceil(picture.width / 2 * math.sin(reach)) + 2
    roomy = Image.new("RGBA", (picture.width + 2 * side, picture.height + top))
    roomy.paste(picture, (side, top))
    turned = roomy.rotate(
        angle, Image.Resampling.BICUBIC, center=(roomy.width / 2, roomy.height),
    )
    return turned, (side, top)


def _upper_outline(prop: Image.Image, wide: int) -> np.ndarray | None:
    """The topmost drawn row of a thing lying on the ground at each of its columns (-1 where it
    has none), evened out over a short way so that a twig or a ripple is no step.
    """

    solid = np.asarray(prop.getchannel("A")) > 64
    drawn = solid.any(axis=0)
    if not drawn.any():
        return None
    tops = np.where(drawn, solid.argmax(axis=0), prop.height).astype(np.float64)
    even = max(1, round(_OUTLINE_EVEN * wide))
    padded = np.concatenate([np.full(even, prop.height), tops, np.full(even, prop.height)])
    lowest = np.min(
        np.stack([padded[shift:shift + tops.size] for shift in range(2 * even + 1)]), axis=0,
    )
    return np.where(drawn, lowest, -1.0)


_BRAKE_END_MS: Final = 1_400  # the brake light shows as the last scene ends


_TRAIN_ROLL: Final = 0.06  # of the picture's width, each second: its wheels roll by this
_TRAIN_VIEW: Final = 1.55  # the backdrop enlarged by at most this: the country goes by in one pass
_BRAKE_FROM: Final = 0.25  # of the last scene: the train brakes from here
_BRAKE_SPAN: Final = 0.45  # of the last scene: and has stopped after this long


def scenery_goes_right(facing: str | None) -> bool:
    """Which way the country goes by a vehicle that rides with the camera: opposite to the way
    it travels, and it travels the way it faces. A left-facing vehicle goes left, so the
    scenery goes right; a right-facing one has it going left."""

    return facing == "left"


def _rolled(
    picture: Image.Image, share: float, *, to_right: bool, ground: float = 1.0,
    view: float = _TRAIN_VIEW,
) -> Image.Image:
    """The backdrop going by a train, ``share`` (0-1) of the way through its scene: a window
    sliding across the picture enlarged by ``_TRAIN_VIEW``. One painting, never tiled or
    mirrored, so no seam and no thing doubled; the cut to the next scene starts a new pass.
    ``ground`` (of the height) is the line that stays where it was: the rails under the wheels."""

    width, height = picture.size
    wide, tall = round(width * view), round(height * view)
    big = picture.resize((wide, tall), Image.Resampling.BICUBIC)
    share = min(max(share, 0.0), 1.0)
    left = round((wide - width) * (1.0 - share if to_right else share))
    top = round(ground * height * (view - 1))  # its ground line (the rails) stays put
    return big.crop((left, top, left + width, top + height))


def _aim(
    prop: Image.Image, at: tuple[int, int], centre: float, feet: float,
) -> tuple[float, float]:
    """Where a hose is turned on a fire drawn at ``at``: the foot of its flames, as how far
    across from the middle of the one that sprays and how far up (negative) from its feet."""

    return at[0] + prop.width / 2 - centre, at[1] + 0.72 * prop.height - feet


def _blown_out(
    prop: Image.Image, left: int, width: int, blown: tuple[int, int], ms: float,
) -> int:
    """Where a cloud is while the wind takes it out of the picture past its nearer side."""

    gone = _ease((ms - blown[0]) / max(blown[1] - blown[0], 1))
    out = -prop.width - 4 if left + prop.width / 2 < width / 2 else width + 4
    return round(left + (out - left) * gone)


def _dying(
    prop: Image.Image, at: tuple[int, int], left: float, seconds: float = 0.0,
) -> tuple[Image.Image, tuple[int, int]]:
    """A fire as it dies down: lower, and fainter only at the end, its foot where it was. Its
    flames leap and sink all the time, and more once the water is on them."""

    hit = min(4.0 * (1.0 - left), 1.0)  # 1 as soon as the water has begun to tell
    leap = (0.03 + 0.07 * hit) * (0.6 * math.sin(2 * math.pi * 2.3 * seconds)
                                  + 0.4 * math.sin(2 * math.pi * 3.7 * seconds + 1.0))
    height = max(2, round(prop.height * (0.22 + 0.78 * left) * (1.0 + leap)))
    width = max(2, round(prop.width * (0.45 + 0.55 * left) * (1.0 - 0.5 * leap)))
    small = prop.resize((width, height), Image.Resampling.BICUBIC)
    seen = min(left / 0.4, 1.0)
    alpha = small.getchannel("A").point(lambda value: round(value * seen))
    small.putalpha(alpha)
    return small, (at[0] + (prop.width - width) // 2, at[1] + prop.height - height)


class LayerRenderer:
    # Set by scene.posing._pose before a bird's wings are drawn.
    _wing_fold: float

    def __init__(
        self,
        art: SubjectArt,
        *,
        background: Image.Image | None = None,
        backdrop: Backdrop | None = None,
        pictures: Mapping[str, Image.Image] | None = None,
        family: str | None = None,
        bird: bool = False,
        parts: Mapping[str, Sequence[Box]] | None = None,
        masks: Sequence[PartMask] | None = None,
        facing: str | None = None,
        size: tuple[int, int] = (1280, 720),
        fps: int = 24,
        font_path: str | None = None,
        subject_scale: float = 1.0,
        plant: bool = False,
        loose_limb: bool = True,
    ) -> None:
        self.size = size
        self.fps = fps
        width, height = size
        self._subject = sized_subject(art, size, subject_scale)
        self._subject = rig_motion.cleaned_person(self._subject)
        if family == "legs" and not bird:  # an ear, a tail or a leg drawn close to the body
            self._subject = _gaps_closed(self._subject, width)
        self._backdrop = backdrop
        ground = _GROUND if backdrop is None else (
            _water_level(backdrop) if family == "boat" else backdrop.ground_y
        )
        self._home = (
            (width - self._subject.width) // 2,
            round(height * ground) - self._subject.height,
        )
        # No picture given: plain paper, made (and reported missing) only when a frame shows it.
        self._background = (
            None if background is None else _cover(background.convert("RGB"), size)
        )
        self._pictures = {}
        for role, picture in (pictures or {}).items():
            shown = picture.convert("RGBA")
            shown.thumbnail((round(width * 0.24), round(height * 0.36)), Image.Resampling.LANCZOS)
            self._pictures[role] = shown
        path = font_path or story_font()
        if font_path is None and not Path(path).is_file():
            raise VideoPipelineError("LAYER_FONT_UNAVAILABLE")
        self._font_path = path
        self._font = story_label_font(path, max(14, round(height * 0.052)))
        self._number_font = story_label_font(path, max(14, round(height * 0.056)))
        self._part_fonts = {self._font.size: self._font}
        self._kept_words: dict[str, tuple[float, float]] = {}  # where a part's word stands
        self._part_boxes = parts or {}
        self._facing = facing
        heads = self._part_boxes.get(PART_CONCEPTS["head"], ())
        # A bird that walks on its two legs stands on the ground like any walker; it has a beak
        # and no drawn mouth line.
        self._walking_bird = bird and family == "legs"
        self._shadow_patches: list[tuple[Image.Image, tuple[int, int]]] = []
        self._mouth = (find_mouth(self._subject, heads[0])
                       if family == "legs" and not bird and len(heads) == 1 else None)
        # The head as it is drawn, so that it can be lowered as one piece and leave the body.
        self._head_shape: Image.Image | None = None
        shape = next(
            (part.mask for part in masks or () if part.concept in ("head", PART_CONCEPTS["head"])),
            None,
        )
        if shape is not None and family == "legs" and not bird:
            self._head_shape = shape.convert("L").resize(
                self._subject.size, Image.Resampling.BILINEAR,
            ).point([0] * 128 + [255] * 128)
        self._bird = bird and family not in (BIRD_WALK, "legs")
        # Its beak and its wing as they lie in the subject, for a call and a wing beat.
        self._beak: Image.Image | None = None
        self._wing: Box | None = None
        self._wing_mask: Image.Image | None = None
        renderer_poultry._read_call_parts(self, masks)
        self._plant = plant and family == "static"
        self._family = family
        self._part_angle = 0.0
        self._face_points: dict[str, tuple[float, float]] = {}
        self._face_has_pink = False
        self._leg_boxes: dict[int, tuple[Box, ...]] = {}
        self._glows: dict[Box, tuple[Image.Image, int]] = {}
        self._piece_surroundings: dict[int, Image.Image] = {}
        self._shown_picture: Image.Image | None = None  # the frame being drawn on
        # Found masks (over the subject's own box) bend; boxes alone turn rigid pieces.
        self._rig: Rig | BendingRig | None
        if masks is None:
            self._rig, self._rig_status = build_rig(self._subject, family, parts or {})
        else:
            # A long limb on the head (a trunk) is part of the head for the walking rig.
            rig_masks = head_limb_relabelled(self._subject, masks) if family == "legs" else masks
            self._rig, self._rig_status = build_bending_rig(
                self._subject, BIRD_WALK if self._walking_bird else family, rig_masks, art.paper,
                facing, bird=bird,
            )
        # That limb then moves on its own: cut out of the rig, posed in every frame.
        self._limb: LimbOnRig | None = None
        rigged = masks is not None and family == "legs" and isinstance(self._rig, BendingRig)
        if loose_limb and rigged:
            self._limb = limb_on_rig(self._subject, masks, self._rig)
            if self._limb is not None:
                self._rig = self._limb.rig
        self._limb_spans: tuple[tuple[int, int, str], ...] = ()
        self._wings = (
            split_wings(self._subject.getchannel("A"))
            if family == "wings" and not art.whole_card and self._rig is None else None
        )
        if self._wings is not None:
            self._rig_status = "paired_wings"
            self._wing_masks = self._wings.teaching_masks(self._subject.getchannel("A"))
        self._perch_angle = self._perching_angle() if self._bird else 0.0
        self._sprung = (0.0, 0.0)  # a vehicle's body on its springs: lift, pitch
        self._striding_now = 1.0  # how much a person strides now: none where it stands
        self._rest_sole: int | None = None
        self._rest_height = 0
        if isinstance(self._rig, BendingRig) and self._rig.family in WALKING_RIGS:
            bounds = self._rig.walking(None, 0).getbbox()
            if bounds is not None:
                self._rest_sole = bounds[3]
                self._rest_height = self._rig.walking(None, 0).height
        if self._facing is None and self._rig is not None:
            self._facing = self._rig.facing
        # A person drawn from the side: the way the face looks. The story sends such a person
        # that way, so a walk never goes backwards.
        self.profile: str | None = None
        if family == "person":
            head_masks = [part.mask for part in masks or () if part.concept == "head"]
            if len(head_masks) == 1:
                self.profile = drawn_profile(art.image, head_masks[0])
            if self.profile is None:  # no head marked, or one marked beside it: the figure's own
                self.profile = own_profile(art.image)
        self._walks: list[tuple[int, float, Walk]] = []  # start ms, walked before, walk
        self._on_ground = False
        self.lamps = True  # a train has no head and tail lamps to light
        self.sailboat = False
        self.boat_load = (False, False, False)
        self.fish_swims = False
        self.rig: dict | None = None  # the fixed joints of a drawing (0-1000), when it fits one
        self._rolled = 0.0  # how far the subject has gone, so a plane's wheels turn by it
        self._ground_now: float | None = None  # a plane's gear, 1 down on the runway, 0 drawn up
        self.big_ears = False  # an elephant's ears: its "tai" points at the middle of the ear
        # The frames of a character sheet's motion, facing left and aligned; played only where
        # code has nothing to move (a bird's wing beat with no wing cut).
        self.cycle: tuple[Image.Image, ...] = ()
        self.gear_figures: tuple[Image.Image, ...] = ()
        # A person's drawn poses of bending down (standing, half bent, crouched), facing left:
        # shown while it picks something up, when its character sheet has them.
        self.bend_figures: tuple[Image.Image, ...] = ()
        self.arm_poses: tuple[Image.Image, ...] = ()  # a profession's drawn arm poses
        self.walk_steps: steps.Steps | None = None  # a profession's drawn walk sheet
        self.rails_told = False  # the words point at the rails: they glow
        self.boarding = False  # a plane at the gate: steps and people climbing them
        self._parked = False  # a plane that stands on the apron, its nose wheel at the stop mark
        # A plane that lands and is then parked: when the scene goes on to the apron, the
        # setting there and the one of the runway it came down on.
        self._gate: tuple[float, Setting, Setting] | None = None
        self._stop_at: float | None = None  # where it stands there, once worked out
        self._bell_spans: tuple[tuple[int, int], ...] = ()  # when the words ring a bicycle's bell
        self.taxis = False  # an aeroplane: on its wheels until it takes off
        self.train = False
        self.smoke_sheet: Smoke | None = None  # a train's smoke as its sheet drew it
        self.train_kind: str | None = None
        self.wagon_art: Image.Image | None = None
        self.wagons = False
        self._lift = 0  # pixels the subject stands higher, to leave room for a row of numbers
        self._setting: Setting | None = None
        self._after = 0.0  # share of the scene before the subject sets off
        # The walks of the staged way, in order: start ms, walked before, walk.
        self._stage_walks: list[tuple[float, float, Walk]] = []
        self._start_at: tuple[float, float] | None = None
        # Where the scene before left the subject, when this one goes on in the same picture.
        self._begins_at: tuple[float, float] | None = None
        self._entry_end = 0.0
        self._exit_start: float | None = None
        self._entry: _Crossing | None = None
        self._exit: _Crossing | None = None
        self._start_seconds = 0.0
        self.text_scene = 0
        self.expected_drawn_text: ExpectedDrawnText | None = None
        self._pushes: tuple[SceneEdge | None, ...] = (None, None)
        # While the picture goes by: at which moment, and how much of each dot is this scene's.
        self._own_share: tuple[float, Image.Image | None] = (-1.0, None)
        self._backing: float | None = None
        self._rim = 0.0  # a clear pale edge round a drawing coloured like its place
        self._tint: tuple[int, int, int] | None = None  # the pale under its body, of its crayon
        self.hide_text = False
        self.record_text_regions = False
        # The staging every topic shares (camera, air, sparkles, sweep): the engine turns it on.
        self.stagecraft = False
        self._fresh: frozenset[str] = frozenset()  # things this scene shows that the last did not
        self._light_right: bool | None = None
        self._seen = stagecraft.View()
        self._text_ms = 0.0
        self._label_event: Event | None = None
        self._selected_labels: dict[str, str | None] = {}
        self._goes_home = False  # this scene ends with the subject going into its home
        self._rolls_kept: tuple[Setting, bool, float, float, float] | None = None
        self._parks = 0  # a bicycle: 1 as it comes to its shed, 2 once it is put away there
        self._scene_count = 0  # a boat: how many scenes its way over the lake has
        self._held: dict[str, Image.Image] = {}  # what it carries, at the size it is carried
        self._gestures_now: dict[str, float] = {}  # what the words tell it to do in this frame
        # Where the things a person's hand comes to stand in a scene, and the scene it is.
        self._stood_for: Setting | None = None
        self._stood: dict[str, tuple[float, float, float, float]] = {}
        self._taken: set[str] = set()  # what it has picked up by the frame being drawn
        # Its way there: where its middle is as it sets off and as its walk ends (pixels).
        self._home_run: tuple[float, float] | None = None
        self._home_shadow = 1.0  # how much of its shadow is on the ground at this moment
        self._feet_now = 0.0  # the ground under the subject in the last pose
        self._lying_tops: dict[tuple[str, tuple[int, int]], np.ndarray | None] = {}
        # The ground on the far side of a cut it walks through (``_crossing``), by ``enter``.
        self._far_feet: dict[bool, float | None] = {}
        # Things left out of the scenery just drawn: each one's picture and where it lies.
        self._aside: dict[str, tuple[Image.Image, tuple[int, int]]] = {}
        # Flat things in the scenery just drawn that a walker steps round on its way out
        # (``SceneEdge.ahead``): each one's picture and where it lies.
        self._lying: dict[str, tuple[Image.Image, tuple[int, int]]] = {}
        # Every thing lying on the ground in the scenery just drawn (``_round_lying``).
        self._flat: dict[str, tuple[Image.Image, tuple[int, int]]] = {}
        self._pan_table: (
            tuple[Setting, int, tuple[float, float, tuple[float, ...]] | None] | None
        ) = None
        self._centre_now = size[0] / 2  # and the middle of the subject, across
        # The fire a hose is turned on: across from the subject's middle, up from its feet.
        self._spray_to: tuple[float, float] | None = None
        self._fire_out = False  # the fire of the scene has been put out
        self._pose_scale = 1.0  # how much smaller the posed subject was last shown
        # Where the subject was drawn in the frame before: its middle across, its soles.
        self._drawn_at: tuple[float, float] | None = None
        self._walked_centre = self._centre_now  # the same, before it is kept in the picture
        self._peck_reach: float | None = None  # how far this bird's pecks turn (``_peck_gain``)
        self._door_crouch = 0.0  # how low it holds its body going in at a door (``home_crouch``)
        self.daylight: Daylight | None = None  # the time of day its words tell (``daylit``)
        self._props_cover: Image.Image | None = None  # what the things on the ground cover
        # The feet of each picture of a thing (``ground_contacts``), kept while the scene lasts.
        self._contacts: dict[tuple[int, tuple[int, int]], list[tuple[int, int, int]]] = {}
        self._headings: dict[int, int] = {}  # which way it went in each step of the scene
        self.report = RenderReport(rig=self._rig_status)
        # A vehicle's journey over this scene: additions to it, or the whole told picture.
        self.ride: VehicleRide | ToldStory | None = None
        self._turn_views: dict[str, Image.Image] = {}  # a redrawn road vehicle's other views

    @property
    def _stage_walk(self) -> tuple[float, Walk] | None:
        """Start ms and the walk of the staged way (its first, when the words tell several)."""

        if not self._stage_walks:
            return None
        start, _before, walk = self._stage_walks[0]
        return start, walk

    def rest_layer(self) -> tuple[Image.Image, tuple[int, int]]:
        """The subject as it stands when nothing moves it, and where."""

        return self._subject, self._home

    _pose = renderer_posing._pose

    _turned = renderer_posing._turned

    _peck_gain = renderer_poultry._peck_gain

    _bird_posed = renderer_poultry._bird_posed

    _head_box = renderer_posing._head_box

    _face_box = renderer_poultry._face_box

    _leg_length = renderer_quadruped._leg_length

    _afloat = renderer_vehicle._afloat

    _wake = renderer_vehicle._wake
    _in_water = renderer_vehicle._in_water

    _breathing = staticmethod(renderer_posing._breathing)

    _lean = staticmethod(renderer_posing._lean)

    _surge = renderer_vehicle._surge
    _wind_in_sail = staticmethod(wind_in_sail)
    _swum = renderer_swimmer._swum
    _swim_float = renderer_swimmer._swim_float
    _fin_beat = renderer_swimmer._fin_beat

    _gesture = renderer_posing._gesture

    # ------------------------------------------------------------- the stage
    @property
    def _perch_margin(self) -> int:
        if self._bird and self._setting is not None and self._setting.perch is not None:
            return math.ceil(self.size[0] * .05)
        return 0

    _perching_angle = renderer_bird._perching_angle

    def _quay(self) -> float:
        """Where the water of the pier's picture ends and its planks begin (of the height)."""

        return self._water_bounds[1] if self._water_bounds else _QUAY

    def _last_ms(self, scene: LayerScene) -> float:
        return max(round(scene.duration_ms * self.fps / 1000) - 1, 0) * 1000 / self.fps

    _level = renderer_route._level

    _way = renderer_route._way

    _spoken_share = renderer_route._spoken_share

    _spoken_reach = renderer_route._spoken_reach

    _spoken_time = renderer_route._spoken_time

    _landing_dip = renderer_route._landing_dip

    _landing_ms = renderer_route._landing_ms

    _action_time = renderer_route._action_time

    _route = renderer_route._route

    _beside_things = renderer_route._beside_things

    _path = renderer_route._path
    _swim_target = renderer_route._swim_target

    _resumed = renderer_route._resumed

    _bob = renderer_route._bob

    _taught_first = renderer_route._taught_first

    _walk_rise = renderer_quadruped._walk_rise

    _bird_crossing_walk = renderer_poultry._bird_crossing_walk

    _plan_stage_walk = renderer_quadruped._plan_stage_walk

    _clear_of_food = renderer_poultry._clear_of_food

    _plan_spoken_walks = renderer_quadruped._plan_spoken_walks

    def _parts(
        self,
        walking: tuple[Walk, float] | None,
        strength: float,
        seconds: float,
        dx: float,
        rise: float,
        envelope: float,
        bent: list[tuple[Bend, Source]] | None,
        *,
        centre_x: float = 0.0,
    ) -> Image.Image:
        """The subject with its moving parts as they are at this instant."""

        self._rolled = dx
        fixed = rig_motion.posed(self, walking, seconds, dx, envelope, ground=self._ground_now)
        if fixed is not None:
            return fixed  # posed by the fixed joints of its drawing (RIG_SPEC)
        rig = self._rig
        if self.taxis and (rig is None or rig.family != "wheels"):
            return self._subject
        if self._family == "wheels" and not isinstance(rig, BendingRig):
            layer = self._subject if rig is None else rig.rolling(dx)
            lift, _pitch = self._sprung
            return self._breathing(layer, lift / max(1, self.size[0] / 320), seconds)
        if rig is None:
            return self._subject
        if rig.family in WALKING_RIGS:
            if isinstance(rig, BendingRig):
                if (
                    not walking and self._setting is not None
                    and self._setting.stage.action == "wag"
                ):
                    return rig.wagging(seconds, envelope, bent=bent)
                tailed = rig.family == "legs" and any(p.kind == "tail" for p in rig.pieces)
                idle = _IDLE_WAG if tailed and self._setting is not None else 0.0
                if not walking and idle:
                    return rig.wagging(seconds, idle * envelope, bent=bent)
                if walking:
                    walk, step_seconds = walking
                    starting = _ease(step_seconds / 0.65)
                    stopping = _ease((step_seconds - walk.moving_seconds) / 0.45)
                    wag = idle + (0.65 - idle) * starting + 0.25 * stopping
                    return rig.walking(
                        walk, step_seconds, rise=rise, tail_seconds=seconds,
                        tail_amount=wag * envelope, bent=bent, centre_x=centre_x,
                    )
            return rig.walking(*(walking or (None, 0.0)))
        if rig.family == "wheels":
            if isinstance(rig, BendingRig):
                lift, pitch = self._sprung
                return rig.rolling(dx, lift=lift, pitch=pitch)
            return rig.rolling(dx)
        if rig.family == "person" and isinstance(rig, BendingRig):
            action = None if self._setting is None else self._setting.stage.action
            # It strides while it goes over the ground, not while it stands where it is.
            step = 0.0 if action in ("stay", "wave") else envelope * self._striding_now
            wave = envelope if action in (None, "wave") else 0.0
            return rig.person_motion(seconds, step, wave, bent=bent)
        strength *= envelope
        if rig.family == "swim":
            seconds, strength = self._fin_beat(seconds, strength)
        if isinstance(rig, BendingRig):
            return rig.waving(seconds, strength, bent=bent)
        return rig.waving(seconds, strength)

    _plan_walks = renderer_quadruped._plan_walks

    def _inside(
        self, layer: Image.Image, x: int, y: int, _corner: tuple[int, int] | None = None
    ) -> bool:
        box = layer.getchannel("A").getbbox() or (0, 0, 0, 0)
        return (
            x + box[0] >= 0
            and y + box[1] >= 0
            and x + box[2] <= self.size[0]
            and y + box[3] <= self.size[1]
        )

    def _motion_limit(self, scene: LayerScene, count: int) -> float:
        """The largest share of the planned movement that keeps the subject in the frame at every
        instant.
        """

        for limit in (1.0, 0.5, 0.25):
            if all(
                self._inside(*self._pose(scene, index * 1000 / self.fps, limit, held_in=False))
                for index in range(0, count, 2)
                if self._entry_end <= index * 1000 / self.fps
                and (self._exit_start is None or index * 1000 / self.fps <= self._exit_start)
            ):
                return limit
        return 0.0

    # ------------------------------------------------------------- frames
    def _stage(self, scene: LayerScene, setting: Setting | None) -> LayerScene:
        """Make ready for a scene, with its setting or as a plain one; the scene as it is drawn."""

        if setting is not None and setting.stage.action == "play" and any(
            event.template in _TAUGHT for event in scene.events
        ):
            setting = replace(setting, stage=replace(setting.stage, action="stay", goal=None))
        if (
            setting is not None and self._family == "swim" and setting.pan[0] != setting.pan[1]
            and setting.stage.action in ("go_to", "cross")
        ):
            # A swimmer goes to a thing laid out in the picture: the camera does not carry the
            # thing away from it, so it is reached and stays beside it.
            setting = replace(setting, pan=(setting.pan[0], setting.pan[0]))
        self._setting, self._after, self._lift = setting, 0.0, 0
        self._water_bounds = None
        self._swim_pace = 0.0
        self._water_span = (0.0, 1.0)
        if self._family in ("boat", "swim"):
            backdrop = self._backdrop if setting is None else setting.backdrop
            if backdrop is not None:
                under = self._family == "swim" and backdrop.place == "water"
                band = UNDER_WATER if under else _water_band(backdrop)
                if band is not None:
                    zoom = 1.0 if setting is None else setting.zoom
                    ground = backdrop.ground_y
                    top, bottom = (ground + (edge - ground) * zoom for edge in band)
                    self._water_bounds = (max(_SAFE, top), min(1 - _SAFE, bottom))
                    self._water_span = (0.0, 1.0) if under else _water_span(backdrop, band)
                    self._water_y = sum(self._water_bounds) / 2
                else:
                    self._water_y = backdrop.ground_y
        self._spots: dict[tuple[int, str], tuple[int, float, int]] = {}  # a label's places
        self._on_ground = self._standing(scene)
        self._walker_height = None
        if setting is not None and self._family in ("person", "legs") and not self._walking_bird:
            houses = [
                thing for thing in setting.things
                if {"house", "building"} & set(thing.name.casefold().replace(" ", "_").split("_"))
            ]
            if houses:
                house = max(houses, key=lambda thing: thing.picture.height)
                height = (house.doorway.door[3] - house.doorway.door[1] if house.doorway
                          else renderer_posing.house_door_height(house.picture))
                person = self._family == "person"
                # A house drawn far off must not shrink who the story is about to a speck.
                self._walker_height = max(
                    height * (0.95 if person else 0.75), self.size[1] * (0.4 if person else 0.22),
                )
        if setting is not None and self._family in ("person", "legs") and not self._walking_bird:
            # A plate drawn at a wider world scale than the subject's own (a dog at the big front
            # gate) shows it smaller, by the one world scale table.
            shrunk = setting.subject_size / VIEW_SIZE[setting.stage.view]
            if shrunk < 0.999:
                target = self._subject.height * shrunk
                self._walker_height = (target if self._walker_height is None
                                       else min(self._walker_height, target))
        if setting is not None:
            scene = self._taught_first(scene)
        events = []
        for event in scene.events:
            if self._leg_count(event) and event.count and len(event.boxes) != event.count:
                event = replace(event, boxes=self._find_legs(event.count))
            if self._leg_count(event) and event.boxes:
                event = replace(
                    event, boxes=tuple(sorted(event.boxes, key=lambda box: box[0] + box[2]))
                )
            landmark = _landmark(event.label)
            if self._bird and event.template in _TAUGHT and landmark == "leg":
                feet = self._bird_foot_boxes()
                if not feet and len(event.boxes) == 2:
                    feet = event.boxes
                boxes = feet if event.template == "part" or len(feet) == event.count else ()
                events.append(replace(event, boxes=boxes))
                continue
            local_parts = ("body", "tail")
            if self._bird:
                local_parts += ("wing", "beak")
            elif self._family == "person":
                local_parts += ("arm", "leg")
            if event.template == "part" and not event.boxes and landmark in local_parts:
                boxes = next(
                    (boxes for name, boxes in self._part_boxes.items()
                     if _landmark(name) == landmark and boxes),
                    (),
                )
                event = replace(event, boxes=tuple(boxes))
            events.append(event)
        scene = replace(scene, events=tuple(events))
        self._lift = 0 if self.taxis or self.train else self._room_for_numbers(scene)
        return scene

    def frames(
        self,
        scene: LayerScene,
        setting: Setting | None = None,
        *,
        enter: bool = False,
        leave: bool = False,
        start_ms: int = 0,
        start_at: tuple[float, float] | None = None,
    ) -> Iterator[Image.Image]:
        """Draw a scene on its existing clock, with edge crossings at shared cuts."""

        scene, count = self._ready(
            scene, setting, start_ms=start_ms, enter=enter, leave=leave, start_at=start_at,
        )
        for index in range(count):
            ms = index * 1000 / self.fps
            yield self._staged_look(
                self._through_camera(self._frame(scene, ms, self.report.motion_scale), scene, ms),
                scene, ms,
            )

    def last_frame(
        self, scene: LayerScene, setting: Setting | None = None, *, start_ms: int = 0,
        enter: bool = False, leave: bool = False,
    ) -> Image.Image:
        """The picture a scene ends on, without drawing the ones before it (FEAT-101)."""

        scene, count = self._ready(scene, setting, start_ms=start_ms, enter=enter, leave=leave)
        ms = (count - 1) * 1000 / self.fps
        return self._staged_look(
            self._through_camera(self._frame(scene, ms, self.report.motion_scale), scene, ms),
            scene, ms,
        )

    def _stage_view(self, scene: LayerScene, ms: float) -> stagecraft.View:
        """Where the shared camera is now. A told journey has its own rolling world and keeps
        it; a render that records where its text lies is not moved at all."""

        ride = self.ride
        if (not self.stagecraft or self._setting is None or self.record_text_regions
                or self.hide_text or isinstance(ride, ToldStory)):
            return stagecraft.View()
        if self._setting.swim is not None or self._swim_target() is not None:
            return stagecraft.View()  # the thing it swims to stays in view beside it
        return stagecraft.view(
            scene, self.text_scene, self._start_seconds + ms / 1000, ms,
            intro_ms=ride.intro_ms if ride is not None else 0.0, width=self.size[0],
        )

    def _staged_look(self, picture: Image.Image, scene: LayerScene, ms: float) -> Image.Image:
        """The finished frame as it is shown: sparkles on the scene's beats, the camera, and
        the air of the place before it."""

        setting, ride = self._setting, self.ride
        if (not self.stagecraft or setting is None or self.record_text_regions or self.hide_text
                or isinstance(ride, ToldStory)):
            return picture  # a told journey keeps the look of its own rolling world
        intro = ride.intro_ms if ride is not None else 0.0
        if ms < intro:
            return picture
        tall, wide = self._subject.height, self._subject.width
        box = (self._centre_now - wide / 2, self._feet_now - tall,
               self._centre_now + wide / 2, self._feet_now)
        beats = stagecraft.beats_of(scene, setting.things, intro_ms=intro, fresh=self._fresh)
        picture = stagecraft.sparkled(picture, beats, ms, subject=box)
        self._clouds_before(scene, ms, picture)
        if setting.swim is not None:
            setting.water_world().before(
                picture, setting.swim.along(self._scenery_progress(scene, ms)))
        picture = stagecraft.through(
            picture, self._seen, self._centre_now, self._feet_now, tall,
            rig_motion.rider_top(self) if self._family == "wheels" else 0.0,
        )
        picture = stagecraft.fronted(
            picture, setting.near, self._seen, self._start_seconds + ms / 1000,
            room=self.size[1] - self._feet_now - 0.035 * self.size[1], way=setting.near_way,
        )
        strength = _ease((ms - intro) / 1200) if intro else 1.0
        before, after = self._pushes
        if setting.rain or scene.effect == "rain":
            strength = 0.0
        elif setting.rain_ends is not None:
            strength *= _ease((ms - setting.rain_ends) / 2400)
        else:
            if before is not None and before.rain:
                strength *= _ease(ms / 1500)
            if after is not None and after.rain:
                strength *= _ease((self._last_ms(scene) - ms) / 1200)
        # The air of the room seen, whatever place the scene was staged for: no petals in it.
        inside = setting.backdrop.place in ROOMS
        if self.taxis and self._altitude(scene, ms) > 0.0:
            return picture  # no petals blow up in the clouds
        kind = stagecraft.air_kind(
            "room" if inside else setting.stage.place, setting.stage.light,
            under_water=self._family == "swim",
        )
        if self._light_right is None:
            self._light_right = stagecraft.sun_on_right(setting.backdrop.at(0.0))
        return stagecraft.air(
            picture, kind, self._start_seconds + ms / 1000, strength,
            light_from_right=self._light_right,
        )

    def _told(self, story: ToldStory, scene: LayerScene, ms: float) -> Image.Image:
        """A frame of a ride story: it paints its whole picture."""

        picture = story.frame(ms)
        box = story.box
        if picture.size != self.size:
            sx, sy = self.size[0] / picture.width, self.size[1] / picture.height
            picture = picture.resize(self.size, Image.Resampling.BICUBIC)
            box = (round(box[0] * sx), round(box[1] * sy), round(box[2] * sx), round(box[3] * sy))
        report = self.report
        report.frames += 1
        report.subject_boxes.append(box)
        if box[0] < 0 or box[1] < 0 or box[2] > self.size[0] or box[3] > self.size[1]:
            report.outside_frame += 1
        self._story_words(picture, box, story.facing_right, scene, ms,
                          nose=getattr(story, "nose_share", None),
                          heard=getattr(story, "heard", ()))
        return picture

    def _story_words(
        self, picture: Image.Image, box: tuple[int, int, int, int], facing_right: bool,
        scene: LayerScene, ms: float, nose: tuple[float, float] | None = None,
        heard: Sequence[tuple[str, float, float]] = (),
    ) -> None:
        """A lesson's own part word over a frame a story painted, beside who carries it.
        ``nose``: where the story says the nose is, as shares of ``box`` when it looks left.
        ``heard`` are the lines told and when: a word goes with the sentence that says it."""

        active = [
            event for event in scene.events
            if event.template == "part" and event.label in LESSON_PART_WORDS
            and event.start_ms <= ms < min(event.end_ms, renderer_labels.told_until(
                event.label, event.start_ms, heard))
        ]
        wide, tall = box[2] - box[0], box[3] - box[1]
        if not active or wide <= 0 or tall <= 0:
            return
        draw = ImageDraw.Draw(picture)
        self._shown_picture = picture
        # Only the box of what a story painted is known, not its outline: the line to the part
        # is drawn whole (over the drawing too) and ends on its dot.
        silhouette = Image.new("L", (wide, tall), 0)
        for event in active:
            if renderer_labels._guessed_face_part(
                    self, event.label, nose_told=nose is not None):
                self.report.dropped_labels.add(event)
                continue
            across, down = (nose if nose is not None and event.label == "m\u0169i"
                            else renderer_labels._word_spot(self, event.label))
            if facing_right:
                across = 1 - across
            self._label_event = event
            self._label_landmark(
                draw, event.label, 0, (box[0] + across * wide, box[1] + down * tall),
                silhouette, (box[0], box[1]), subject=box,
                size=max(14, round(self.size[1] * renderer_labels._PART_WORD)),
            )
        self._label_event = None

    def _camera_zoom(self, scene: LayerScene, ms: float) -> float:
        """How far the picture is enlarged at this moment. The camera moves in after the scene
        has begun and is back before the subject walks out, so a shared cut stays seamless; a
        scene that shows a label or a count is never enlarged, its text stays where it was put.
        """

        setting = self._setting
        if setting is None or setting.camera <= 1.0 or self.record_text_regions or self.ride:
            return 1.0
        if self._family == "wings" and (not self._bird or setting.stage.action == "leave"):
            return 1.0
        if setting.swim is not None or self._swim_target() is not None:
            return 1.0  # the thing it swims to stays where it is laid out, in view beside it
        if scene.reveal or scene.invitation or any(e.template != "move" for e in scene.events):
            return 1.0
        near = _ease((ms - self._entry_end - _CAMERA_WAIT_MS) / _CAMERA_MS)
        if self._exit_start is not None:
            near *= _ease((self._exit_start - ms) / _CAMERA_MS)
        # Back to the whole view before the cut: the next scene begins wide, so a camera that
        # held its zoom to the last frame would jump out at the cut.
        near *= _ease((self._last_ms(scene) - ms) / _CAMERA_MS)
        nearest = setting.camera
        if self._family == "wheels" and (over := rig_motion.rider_top(self)) > 0.0:
            # Never so near that the head of its rider leaves the picture.
            high = self._subject.height + over + stagecraft.HEAD_ROOM * self.size[1]
            below = _RIDER_BELOW * self.size[1]
            nearest = max(1.0, min(nearest, self.size[1] / (high + below)))
        return 1.0 + (nearest - 1.0) * near

    def _through_camera(self, picture: Image.Image, scene: LayerScene, ms: float) -> Image.Image:
        zoom = self._camera_zoom(scene, ms)
        width, height = self.size
        setting = self._setting
        sun = None if setting is None else setting.sun_seen(self._scenery_progress(scene, ms))
        crown = 0.0  # the top of the sun: the camera never comes so near that it is cut
        if sun is not None:
            x, y, radius = sun
            crown = max(y - _SUN_SHOWN * radius, 0.0)
            floor = min(self._feet_now + 0.07 * height, height)
            if floor > crown:
                zoom = max(1.0, min(zoom, height / (floor - crown)))
        if zoom <= 1.0005:
            return picture
        wide, tall = width / zoom, height / zoom
        left = min(max(self._centre_now - wide / 2, 0.0), width - wide)
        # The subject in the middle, its feet and the ground under them always in the picture.
        top = self._feet_now - 0.5 * self._subject.height - tall / 2
        if self._family == "wheels" and (over := rig_motion.rider_top(self)) > 0.0:
            head = self._subject.height + over + stagecraft.HEAD_ROOM * height
            top = min(top, self._feet_now - head)
        top = max(top, self._feet_now + 0.07 * height - tall)
        if sun is not None:
            top = min(top, crown)
            half = _SUN_SHOWN * radius
            left = max(min(left, x - half), x + half - wide)
            left = min(max(left, 0.0), width - wide)
        top = min(max(top, 0.0), height - tall)
        return picture.resize(
            self.size, Image.Resampling.BICUBIC, box=(left, top, left + wide, top + tall)
        )

    def _prepare_motion(
        self, scene: LayerScene, setting: Setting | None, start_at: tuple[float, float] | None,
    ) -> LayerScene:
        self._start_at = start_at
        scene = self._stage(scene, setting)
        if setting is None:
            self._walks, self._stage_walks = self._plan_walks(scene), []
        else:
            self._walks, self._stage_walks = [], self._plan_stage_walk(scene)
        return scene

    def end_position(
        self, scene: LayerScene, setting: Setting, start_at: tuple[float, float] | None = None,
    ) -> tuple[float, float]:
        """The closing anchor of a scene without crossings."""
        self._entry_end, self._exit_start = 0.0, None
        scene = self._prepare_motion(
            scene, setting, self._begins_at if start_at is None else start_at,
        )
        return self._way(scene, self._last_ms(scene))

    def flies_at(self, scene: LayerScene, setting: Setting, *, end: bool) -> bool:
        """Whether a plane is up in the air as the scene begins, or as it ends."""

        self._entry_end, self._exit_start = 0.0, None
        scene = self._prepare_motion(scene, setting, self._begins_at)
        return self._altitude(scene, self._last_ms(scene) if end else 0.0) > 0.5

    _crossing_window = renderer_crossing._crossing_window

    _edge_crossing = renderer_quadruped._crossing

    _crossing = renderer_crossing._crossing

    _crossing_pose = renderer_crossing._crossing_pose

    _pan_share = staticmethod(renderer_crossing._pan_share)

    _blocked_ahead = renderer_crossing._blocked_ahead

    _picture_share = renderer_crossing._picture_share

    _pan_shares = renderer_crossing._pan_shares

    def _ready(
        self, scene: LayerScene, setting: Setting | None, *, start_ms: int = 0,
        enter: bool = False, leave: bool = False,
        start_at: tuple[float, float] | None = None,
    ) -> tuple[LayerScene, int]:
        self._start_seconds = start_ms / 1000
        self._spray_to = None  # no fire seen yet in this scene
        self._fire_out = False
        self._drawn_at = None
        self._pose_scale = 1.0
        self._headings = {}
        # Poses looked at while a scene is made ready are no frames of a person's walk: it goes
        # through the cut with the stride it had.
        walker = rig_motion.person_driver(self) if self._family == "person" else None
        stride = None if walker is None else walker.walk_state
        count = round(scene.duration_ms * self.fps / 1000)
        self._entry = self._exit = None
        self._backing, self._rim = None, 0.0
        if setting is None or (self._bird and setting.perch is not None):
            enter = leave = False
        before, after = self._pushes
        blocked = setting is not None and self._blocked_ahead(setting)
        scene = self._crossing_window(
            scene, count, enter or (before is not None and not before.joined),
            # Wheels that wait at a thing lying ahead do not drive out (no crossing below),
            # but the pictures still blend at the cut: that needs its window.
            leave or (after is not None and not after.joined),
        )
        if not enter and before is not None and self._entry_end:
            ticks = max(1, round((_FLIGHT_MS if before.direction else 450) * self.fps / 1000))
            self._entry_end = min(self._entry_end, ticks * 1000 / self.fps)
        if not leave and after is not None and self._exit_start is not None:
            ticks = max(1, round((_FLIGHT_MS if after.direction else 450) * self.fps / 1000))
            self._exit_start = max(self._exit_start, (count - 1 - ticks) * 1000 / self.fps)
        if (setting is not None and setting.gone_round() is not None and setting.travel
                and self._exit_start is not None):
            # While the words send it round the thing the picture stands still: it walks on to
            # the next place only when they are said.
            tick = 1000 / self.fps
            told = math.ceil(max(end for _start, end, _pace in setting.travel) / tick) * tick
            self._exit_start = min(max(self._exit_start, told), (count - 5) * tick)
        if self._family == "person" and setting is not None and self._exit_start is not None:
            # One who has bent down to a thing is up again before it walks on.
            up = reach_over(setting.gestures, self._exit_start)
            if up is not None:
                tick = 1000 / self.fps
                self._exit_start = max(
                    self._exit_start, min(math.ceil(up / tick) * tick, (count - 5) * tick))
        scene = self._prepare_motion(
            scene, setting, self._begins_at if start_at is None else start_at,
        )
        self._door_crouch = 0.0
        self._contacts.clear()
        self._home_run = self._way_home(scene) if self._goes_home else None
        walked = sum(walk.distance for _start, _before, walk in self._walks)
        if self._stage_walks:
            walked = sum(walk.distance for _start, _before, walk in self._stage_walks)
        rotating = any(motion in ("spin", "sway") for motion in (
            scene.motion, *(event.motion for event in scene.events if event.template == "move")
        ))
        # The staged path reserves headroom and the pose clamps to the frame.
        # Rotation can exceed that envelope, so check it (and the unstaged path).
        limit = self._motion_limit(scene, count) if setting is None or rotating else 1.0
        if self._family == "boat" and setting is not None:
            # A tall sail near the top edge rolls less, never not at all; the pose keeps it inside.
            limit = max(limit, _BOAT_LEAST)
        if enter and self._entry_end:
            self._entry = self._crossing(scene, 0, self._entry_end, enter=True, limit=limit)
        if leave and self._exit_start is not None and not blocked:
            self._exit = self._crossing(
                scene, self._exit_start, self._last_ms(scene), enter=False, limit=limit,
            )
        self._selected_labels = {}
        self.report = RenderReport(
            motion_scale=limit,
            rig=self._rig_status,
            walked_px=walked,
        )
        walker = rig_motion.person_driver(self) if stride is not None else None
        if walker is not None and stride is not None:
            walker.walk_state = stride
        return scene, count

    def still(
        self, scene: LayerScene, ms: float, setting: Setting | None = None
    ) -> Image.Image:
        """One instant of a scene with its picture and labels, the subject not moving by itself."""

        self._walks, self._stage_walks = [], []
        self._entry_end, self._exit_start = 0.0, None
        self._entry = self._exit = None
        self._start_at = None
        scene = self._stage(scene, setting)
        self.report = RenderReport(rig=self._rig_status)
        return self._frame(scene, ms, 0.0)

    _leg_count = renderer_quadruped._leg_count

    _find_legs = renderer_quadruped._find_legs

    _bird_foot_boxes = renderer_bird._bird_foot_boxes

    _leg_timing = renderer_quadruped._leg_timing

    _leg_opacity = renderer_quadruped._leg_opacity

    _leg_badges = renderer_quadruped._leg_badges

    _foot_point = renderer_quadruped._foot_point

    _number_sizes = renderer_labels._number_sizes

    _numbers_below = renderer_labels._numbers_below

    _room_for_numbers = renderer_labels._room_for_numbers

    _number_row = renderer_labels._number_row

    _side_of = renderer_labels._side_of

    _number_column = renderer_labels._number_column

    def _tip(self, box: Box, side: str) -> tuple[float, float]:
        """The drawn point of a piece furthest to ``side``, as shares of the subject."""

        width, height = self._subject.size
        left, top = round(box[0] * width), round(box[1] * height)
        crop = self._subject.getchannel("A").crop(
            (left, top, round(box[2] * width), round(box[3] * height))
        )
        drawn = crop.point(lambda value: 255 if value >= 128 else 0)
        found = drawn.getbbox()
        if found is None:
            return box[0] if side == "left" else box[2], (box[1] + box[3]) / 2
        x = found[0] if side == "left" else found[2] - 1
        column = drawn.crop((x, 0, x + 1, drawn.height)).getbbox()
        return (left + x + 0.5) / width, (top + (column[1] + column[3]) / 2) / height

    @property
    def _tracks_subject(self) -> bool:
        if self._family == "swim" and (self._swim_target() is not None or (
                self._setting is not None and self._setting.swim is not None)):
            return False  # it swims across the picture to the thing it is told to reach
        return self.train or self.taxis or self._family in ("boat", "swim")

    def _standing(self, scene: LayerScene) -> bool:
        """Does the subject of this scene stand on the backdrop's ground?"""

        if self._setting is not None:
            place = self._setting.stage.place
        elif self._backdrop is not None:
            place = self._backdrop.place
        else:
            return False
        if self._bird:
            return self._setting is not None and self._setting.stage.action == "play"
        if self._family in ("swim", "boat"):
            return False
        if self.train:
            return True
        if self.taxis:
            if self._setting is None:
                return place != "sky" and scene.motion != "float"
            return place in ("airport", "road")
        family = self._family if self._rig is None else self._rig.family
        return grounded(scene.motion, family, place)

    def _sky_world(self) -> SkyWorld | None:
        """The open sky a plane flies through, on the clock of the whole story."""

        if not self.taxis or self._setting is None or not self.stagecraft:
            return None
        return sky_world(current_subject(), self.size, self._setting.stage.light,
                         to_right=scenery_goes_right(self._facing))

    def _clouds_before(self, scene: LayerScene, ms: float, picture: Image.Image) -> None:
        """The clouds a plane in the air has before it: the one the words name, which it flies
        through while they are said, and the tops of those below the camera."""

        setting, world = self._setting, self._sky_world()
        if setting is None or world is None:
            return
        if setting.stage.place == "sky":
            high = 1.0
        elif setting.stage.place == "airport":
            high = _ease(self._altitude(scene, ms))
        else:
            return
        if setting.stage.place == "sky" and any(t.name == "cloud" for t in setting.things):
            begin, end = next(
                ((float(start), float(stop)) for start, stop, _ in setting.travel),
                (0.0, 0.5 * scene.duration_ms),
            )
            tall = self._subject.height
            world.through(picture, (ms - begin) / max(end - begin, 1.0),
                          (self._centre_now, self._feet_now - 0.5 * tall))
        world.before(picture, self._start_seconds + ms / 1000, high)

    def _altitude(self, scene: LayerScene, ms: float) -> float:
        setting = self._setting
        if not self.taxis or setting is None:
            return 0.0
        if self._gate is not None:  # it is down before the scene goes on to the apron
            at, _, runway = self._gate
            if ms >= at:
                return 0.0
            return altitude(runway.stage.place, runway.stage.action, ms, at)
        return altitude(setting.stage.place, setting.stage.action, ms, self._last_ms(scene))

    def _feet_box(self) -> Box:
        """Where the feet are drawn on the subject at rest, as shares of its picture."""

        solid = self._subject.getchannel("A")
        box = solid.getbbox() or (0, 0, *solid.size)
        low = box[3] - max(1, round(0.12 * (box[3] - box[1])))
        feet = solid.crop((0, low, solid.width, box[3])).getbbox() or (0, 0, solid.width, 0)
        return (feet[0] / solid.width, low / solid.height,
                feet[2] / solid.width, box[3] / solid.height)

    def _shadow(self, picture: Image.Image, shown: Rect, opacity: float,
                sole: float | None = None) -> None:
        """A soft patch on the ground under the subject, smaller the higher it is. ``sole`` is
        where the drawn feet end, when that is not quite the line it stands on: the patch lies
        about the toes, not a finger's breadth below them."""

        level = self._feet_now
        if sole is not None and 0 < level - sole < _TOES * (shown[3] - shown[1]):
            level = sole
        tall = max(shown[3] - shown[1], 1.0)
        near = 1 - 0.45 * min(max(level - shown[3], 0.0) / (0.4 * tall), 1.0)
        across = (shown[2] - shown[0]) * 0.56 * near
        down = max(5.0, self.size[1] * 0.022) * near
        middle = (shown[0] + shown[2]) / 2
        # A person stands tall on two small feet: its patch is fainter and fades out wide, so
        # no flat dark line lies under it.
        tall_one = self._family == "person"
        soft = max(3, round(0.6 * down)) if tall_one else 3
        pad = 8 if soft == 3 else 3 * soft
        left, top = math.floor(middle - across) - pad, math.floor(level - down) - pad
        patch = Image.new(
            "L", (math.ceil(2 * across) + 2 * pad, math.ceil(2 * down) + 2 * pad), 0,
        )
        ImageDraw.Draw(patch).ellipse(
            (pad, pad, patch.width - pad, patch.height - pad),
            fill=round((60 if tall_one else 80) * near * opacity),
        )
        patch = patch.filter(ImageFilter.GaussianBlur(soft))
        picture.paste((30, 40, 30), (left, top, left + patch.width, top + patch.height), patch)
        if tall_one or self._walking_bird or self.taxis:
            self._shadow_patches.append((patch, (left, top)))

    def _shadow_on(self, picture: Image.Image, strip: Image.Image, at: tuple[int, int]) -> None:
        """The same patches on the strip of ground laid over the feet, where the strip hides it:
        otherwise the strip's upper edge shows as a line across the patch.
        """

        for patch, (left, top) in self._shadow_patches:
            over = Image.new("L", patch.size, 0)
            over.paste(strip.getchannel("A"), (at[0] - left, at[1] - top))
            picture.paste(
                (30, 40, 30), (left, top, left + patch.width, top + patch.height),
                ImageChops.multiply(patch, over),
            )

    def _play_prop(self, thing, scene: LayerScene, ms: float) -> tuple[float, int, float]:
        setting = self._setting
        assert setting is not None
        direction = -1 if setting.mirrored else 1
        progress = self._action_time(scene, ms) / max(self._last_ms(scene), 1.0)
        distance = self.size[0] * (0.09 if setting.pan[0] < 0.5 else 0.12)
        start, duration = (.53, .22) if self._bird else (.45, .35)
        distance *= .35 if self._bird else 1
        travel = direction * distance * _ease((progress - start) / duration)
        x = thing.corner[0] + thing.picture.width / 2 + travel
        radius = thing.picture.width / 2
        margin = math.hypot(thing.picture.width, thing.picture.height) / 2 + 2
        x = min(max(x, margin), self.size[0] - margin)
        return x, round(setting.backdrop.ground_y * self.size[1]), travel / max(radius, 1)

    def scene_edge(
        self, scene: LayerScene, setting: Setting, *, end: bool, dry: bool = False,
        without: frozenset[str] = frozenset(), start_ms: int = 0,
    ) -> SceneEdge:
        """The picture and the subject's place where a scene ends or begins. ``dry``: with no
        rain in it, for a blend to a scene where it does not rain.
        """

        scene, _ = self._ready(scene, setting, start_ms=start_ms)
        ms = self._last_ms(scene) if end else 0.0
        limit = self.report.motion_scale
        layer, x, y, _ = self._pose(scene, ms, limit)
        scenery = self._scenery(scene, ms, limit, None, ended=end, dry=dry, without=without)
        return SceneEdge(
            scenery, (x + layer.width / 2, y + layer.height / 2), layer.size,
            feet=self._feet_now, rain=not dry and (setting.rain or scene.effect == "rain"),
            spots=dict(self._aside),
        )

    def _carried_over(
        self, ms: float, picture: Image.Image, crossing: _Crossing | None,
    ) -> Image.Image:
        """The things that are not in either picture while a walker goes on through a cut
        (``SceneEdge.kept``), drawn over the two as they go by: a thing both show goes evenly
        from its place and its size in the one to its place and its size in the other, so it
        is one thing, is never seen twice and never jumps. Every other thing stays in its own
        picture, whole, and goes with it.
        """

        if crossing is None or not crossing.way:
            return picture
        leaving = crossing is self._exit
        edge = self._pushes[1 if leaving else 0]
        if edge is None:
            return picture
        share = self._pan_share(crossing, ms)
        for name, (prop, at) in self._aside.items():
            far = edge.spots.get(name)
            if name in edge.kept and far is not None:
                one, other = (at, far[1]) if leaving else (far[1], at)
                where = (round(one[0] + (other[0] - one[0]) * share),
                         round(one[1] + (other[1] - one[1]) * share))
                first, last = (prop.size, far[0].size) if leaving else (far[0].size, prop.size)
                size = (max(round(first[0] + (last[0] - first[0]) * share), 1),
                        max(round(first[1] + (last[1] - first[1]) * share), 1))
                if size != prop.size:
                    prop = prop.resize(size, Image.Resampling.LANCZOS)
                picture.paste(prop, where, prop)
        return picture

    def _stepped_round(
        self, ms: float, crossing: _Crossing | None, layer: Image.Image, x: int,
    ) -> float:
        """How far below its line a walker's feet are now, while it goes on through a cut past
        the flat things of the picture that is left that lie on its way (``SceneEdge.ahead``).
        Each thing stays where it lies and goes with its picture. The walker comes down to
        just in front of it as it nears, passes it there and goes back up to its line: it
        steps round the thing, so nothing lies under its feet, nothing moves by itself and
        nothing is lost. It is on its line again when the pictures have gone by, whatever lay
        there. ``layer``, ``x``: the walker as posed now, on its line.
        """

        if crossing is None or not crossing.way:
            return 0.0
        leaving = crossing is self._exit
        edge = self._pushes[1 if leaving else 0]
        if edge is None or not edge.ahead:
            return 0.0
        way = crossing.way
        reach = self.size[0] - overlap(self.size[0], edge.soft)
        gone = self._pan_share(crossing, ms)
        moved = round(way * gone * reach)
        box = layer.getchannel("A").getbbox() or (0, 0, layer.width, layer.height)
        now = x + (box[0] + box[2]) / 2
        stood = crossing.x if leaving else edge.centre[0]
        foot = _FOOT_REACH * (box[2] - box[0])
        clear = round(_ROUND_CLEAR * self.size[1])
        down = 0.0
        for name in sorted(edge.ahead):
            lying = (self._lying if leaving else edge.spots).get(name)
            if lying is None:
                continue
            prop, at = lying
            left, _, right, bottom = prop.getchannel("A").getbbox() or (0, 0, *prop.size)
            near, far = (left, right) if way > 0 else (right, left)
            # From where it stood, the way to the thing; now, the way still to go before its
            # feet reach it, and the way gone since they left it behind.
            first = way * (at[0] + near - stood) - foot
            before = way * (at[0] + near - moved - now) - foot
            after = way * (now - (at[0] + far - moved)) - foot
            # It comes down over the last of the way there, never at once, and goes back up
            # over as long a way.
            ramp = max(min(max(first, foot), float(box[2] - box[0])), 1.0)
            share = _ease(min(max((min(first, ramp) - before) / ramp, 0.0), 1.0))
            if after > 0:
                share = min(share, _ease(min(max(1 - after / ramp, 0.0), 1.0)))
            share = min(share, _ease(min((1 - gone) * reach / ramp, 1.0)))
            front = min(at[1] + bottom + clear, self.size[1] - 2)
            down = max(down, max(front - self._feet_now, 0.0) * share)
        return down

    def _feet_reach(self) -> float:
        """How far from its middle the feet of the subject stand, to either side (pixels): what
        reaches out beyond them (a head, a trunk, a tail) treads on nothing.
        """

        kept = getattr(self, "_feet_half", None)
        if kept is None:
            alpha = self._subject.getchannel("A")
            low = alpha.height - max(1, round(_SOLES * alpha.height))
            soles = alpha.crop((0, low, alpha.width, alpha.height)).getbbox()
            middle = alpha.width / 2
            kept = alpha.width / 2 if soles is None else max(middle - soles[0], soles[2] - middle)
            self._feet_half = kept
        return float(kept)

    def _round_lying(self, layer: Image.Image, x: int) -> float:
        """How far its feet are moved off its line now (pixels down; never down: it goes up the
        picture), for the things lying on the ground of a four-legged walker's picture. It has
        no step that goes over one, so it never stands or walks on it, and in front of it its
        legs would hide the thing as if it trod on it: it goes round behind it. Its feet keep
        above the thing's upper outline, a clear gap away, and come up to there and down again
        along a gentle slope on either side, so beside the end of a pond it already stands a
        little up its far bank. Only the feet count: a head or a trunk may reach over the
        thing. ``layer``, ``x``: the walker as posed now, on its line.
        """

        middle = x + layer.width / 2
        half = self._feet_reach()
        clear = round(_ROUND_CLEAR * self.size[1])
        # The thing it has come to it stands right at: at the water's edge, not back from it.
        edge = max(2, round(_AT_EDGE * self.size[1]))
        setting = self._setting
        goal = setting.stage.goal if setting is not None else None
        rounded = None if setting is None else setting.gone_round()
        # Only what the words send it round, or to do something at it standing (drink at the
        # water), it goes behind; a thing it only comes to or passes it walks by on its line.
        behind = {rounded.name} if rounded is not None else set()
        if setting is not None:
            behind |= setting.in_the_way
        if goal is not None and any(
            span[2] in renderer_quadruped._DONE_STANDING for span in self._limb_spans
        ):
            behind.add(goal)
        up = 0.0
        for name in sorted(self._flat):
            if name not in behind:
                continue
            prop, at = self._flat[name]
            key = (name, prop.size)
            tops = self._lying_tops.get(key)
            if tops is None:
                tops = self._lying_tops[key] = _upper_outline(prop, self.size[0])
            if tops is None:
                continue
            gap = edge if name == goal else clear
            need = np.where(tops >= 0, self._feet_now - (at[1] + tops) + gap, 0.0)
            need = np.maximum(need, 0.0)
            reach = math.ceil(float(need.max()) / _ROUND_SLOPE) + 1
            padded = np.concatenate([np.zeros(reach), need, np.zeros(reach)])
            ramp = _ROUND_SLOPE * np.arange(padded.size)
            sloped = np.maximum(
                np.maximum.accumulate(padded + ramp) - ramp,
                (np.maximum.accumulate((padded - ramp)[::-1]))[::-1] + ramp,
            )
            first = math.floor(middle - half) - (at[0] - reach)
            last = math.ceil(middle + half) - (at[0] - reach)
            under = sloped[max(first, 0):max(last + 1, 0)]
            if under.size:
                up = max(up, float(under.max()))
        return -up

    def _rain_left(self, scene: LayerScene, ms: float) -> float:
        """How much of the rain still falls: it thins out to nothing while the picture blends
        into a scene where it does not rain, so no rain is seen over the dry place.
        """

        after = self._pushes[1]
        if (after is None or after.joined or after.rain or self._exit_start is None
                or ms < self._exit_start):
            return 1.0
        return 1.0 - min((ms - self._exit_start)
                         / max(1.0, self._last_ms(scene) - self._exit_start), 1.0)

    def _rain_now(self, ms: float) -> float | None:
        """How hard it rains by the scene's own words where the picture does not blend at the cut
        before it: it grows from the first drops, and it falls on until the words that end it.
        Nothing when the scene has no such change of its own.
        """

        setting = self._setting
        if setting is None or self._pushes[0] is not None:
            return None
        if setting.rain:
            return _ease(ms / RAIN_GROWS_MS) if setting.rain_begins else None
        if setting.rain_ends is None:
            return None
        return 1.0 - _ease((ms - setting.rain_ends) / (2 * RAIN_GROWS_MS))

    def _scenery(
        self, scene: LayerScene, ms: float, limit: float, crossing: _Crossing | None,
        *, ended: bool = False, dry: bool = False, without: frozenset[str] | None = None,
    ) -> Image.Image:
        setting = self._setting
        progress = self._scenery_progress(scene, ms)
        ahead: frozenset[str] = frozenset()
        if without is None:
            # While a walker goes on through a cut, some things are drawn over the two
            # pictures going by, not in this one (``_carried_over``). A flat thing ahead of it
            # stays in this picture; where it lies is noted (``_stepped_round``).
            before, after = self._pushes
            without = frozenset()
            if crossing is not None and crossing is self._exit and after is not None:
                without, ahead = after.kept, after.ahead
            elif crossing is not None and crossing is self._entry and before is not None:
                without = before.kept
        self._aside = {}
        self._lying = {}
        self._flat = {}
        # What the things on the ground cover in this picture (the ground strip leaves it be).
        self._props_cover = Image.new("L", self.size, 0) if setting is not None else None
        if setting is not None:
            # A living place keeps the clock of the whole story: its sky never jumps at a cut.
            whole = self._tracks_subject or isinstance(setting.backdrop, LivingBackdrop)
            seconds = ms / 1000 + (self._start_seconds if whole else 0)
            deep = getattr(setting.backdrop, "deep", False)
            seen = self._stage_view(scene, ms) if deep else stagecraft.View()
            look = seen.pan
            if getattr(setting.backdrop, "tracks", False) and not seen.still:
                # A place in layers is seen by the camera that moves in on the subject: where
                # its window stands (the subject as it stood in the frame before; the camera
                # eases in and out, so nothing steps).
                box = stagecraft.window(
                    self.size, seen, self._centre_now, self._feet_now,
                    float(self._subject.height),
                    rig_motion.rider_top(self) if self._family == "wheels" else 0.0,
                )
                look = (box[0] + box[2] - self.size[0]) / 2
            open_sky = self._sky_world() if setting.stage.place == "sky" else None
            if open_sky is not None:
                seconds = ms / 1000 + self._start_seconds
                picture = open_sky.behind(seconds)
            else:
                picture = setting.behind(seconds, progress, look)
            if self.train:  # the camera rides with it, so the country goes by
                begun = self._train_clock(scene, 0.0)
                gone = self._train_clock(scene, ms) - begun
                far = max(1e-6, self._train_clock(scene, float(scene.duration_ms)) - begun)
                picture = _rolled(picture, gone / far,
                                  to_right=scenery_goes_right(self._facing),
                                  ground=setting.backdrop.ground_y,
                                  view=1.0 + self._train_speed(scene) * far)
        elif self._backdrop is None:
            if self._background is None:
                self._background = default_background(self.size)
            picture = self._background.copy()
        else:
            if self._backdrop.unreported:
                report_missing_place(self._backdrop.place)
                self._backdrop = replace(self._backdrop, unreported=False)
            picture = self._backdrop.at(ms / 1000)
        held = max((_window(ms, e.start_ms, e.end_ms) for e in scene.events), default=0.0)
        falling = self._rain_now(ms)
        effect = ("rain" if setting is not None and (setting.rain or falling)
                  else scene.effect)
        # Over a painted place nothing is drawn in code but rain: no stray marks on the picture.
        if setting is None or not setting.painted or effect == "rain":
            strength = 1.0 - 0.65 * held
            if effect == "rain":
                strength = 0.0 if dry else strength * self._rain_left(scene, ms) * (
                    1.0 if falling is None else falling)
            if effect == "rain" and setting is not None and setting.painted and self.stagecraft:
                # The painted sun and blue sky go dull under the rain cloud.
                # (as grey while a word is shown, when only the drops are held back)
                # The sky clears only as the last drops fall.
                picture = stagecraft.overcast(
                    picture, min(1.0, 2.5 * strength / (1.0 - 0.65 * held)),
                )
            draw_effect(ImageDraw.Draw(picture), effect, ms / 1000, self.size, strength)
        if setting is not None:
            along = setting.shift(progress)
            sky_order = {"cloud": 0, "rainbow": 1, "raindrops": 3}
            for thing in sorted(setting.things, key=lambda item: sky_order.get(item.name, 2)):
                helping = thing.eaten is not None and renderer_poultry.feeds_here(setting)
                if open_sky is not None and thing.name == "cloud":
                    continue  # it goes by before the plane (``_clouds_before``)
                if helping or thing.carried:
                    continue  # a helping lies in front of the subject (``_helpings``)
                if thing.picked and (ended or (crossing is not None and crossing is self._exit)):
                    # By the end of its scene it has it: the next scene carries it.
                    self._taken.add(thing.name)
                    continue
                if thing.picked:
                    layer, x, y, _ = (self._pose(scene, ms, limit) if crossing is None
                                      else self._crossing_pose(crossing, ms))
                    # It lies at the size it is carried at, so it does not shrink when taken.
                    thing = self._lying_as_held(thing, layer)
                    # Where it lies in this frame (after rolling out from under a cover).
                    lying = (thing.corner[0] + (0 if thing.anchored else along), thing.corner[1])
                    shown = thing.picture
                    if thing.emerges is not None:
                        shown, lying = self._emerging(thing, lying, ms)
                    if self._picked_up(thing, lying[0] + shown.width / 2, layer, (x, y)):
                        continue  # it goes along in the mouth (``_carried``)
                if "raindrop" in thing.name.casefold().replace("_", " ") and effect == "rain":
                    continue
                if setting.stage.action == "play" and thing.name == setting.stage.goal:
                    centre, ground, angle = self._play_prop(thing, scene, ms)
                    toy = thing.picture.rotate(
                        -math.degrees(angle), Image.Resampling.BICUBIC, expand=True
                    )
                    bounds = toy.getchannel("A").getbbox() or (0, 0, toy.width, toy.height)
                    left = round(centre - (bounds[0] + bounds[2]) / 2)
                    top = ground - bounds[3]
                    shadow = Image.new("RGBA", picture.size)
                    ImageDraw.Draw(shadow).ellipse(
                        (centre - thing.picture.width * .45, ground - 3,
                         centre + thing.picture.width * .45, ground + 3),
                        fill=(30, 40, 30, 75),
                    )
                    picture.paste(shadow, (0, 0), shadow)
                    picture.paste(toy, (left, top), toy)
                else:
                    at = (thing.corner[0] + (0 if thing.anchored else along), thing.corner[1])
                    prop = thing.picture
                    if thing.eaten is not None:  # not pecked at here: what is left of it lies there
                        rest = eaten_down(prop, at, left_at(thing.eaten, ms), setting.mirrored)
                        if rest is None:
                            continue
                        prop, at = rest
                    if thing.emerges is not None:
                        prop, at = self._emerging(thing, at, ms)
                    if "fire" in thing.name:
                        # A fire the hose is turned on dies down and is out: it does not burn on.
                        burning = fire_left(setting.gestures, ms, self._entry_end)
                        self._spray_to = (None if self._drawn_at is None
                                          else _aim(prop, at, *self._drawn_at))
                        self._fire_out = burning <= 0.12  # the water is turned off then
                        if burning <= 0.02:
                            continue
                        prop, at = _dying(
                            prop, at, burning, self._start_seconds + ms / 1000)
                    if thing.name == "pupils":  # a class that listens is not a picture on a wall
                        prop, moved = crowd.alive(prop, self._start_seconds + ms / 1000)
                        at = (at[0] - moved[0], at[1] - moved[1])
                    if not thing.anchored and thing.name not in ("flower", setting.stage.goal):
                        prop, at = stirred(prop, at, thing.name, self._start_seconds + ms / 1000)
                    if thing.name == "flower" and setting.stage.action in ("stay", "wag", "wave"):
                        angle = _FLOWER_SWAY * math.sin(2 * math.pi * ms / 2200)
                        prop, moved = swayed(prop, angle, _FLOWER_SWAY)
                        at = (at[0] - moved[0], at[1] - moved[1])
                    if (
                        thing.front and crossing is None and self._wings is not None
                        and not self._bird and setting.stage.action == "land_on"
                        and thing.name == setting.stage.goal
                        and (self._exit_start is None or ms < self._exit_start)
                    ):
                        # It gives under the flyer: shorter by the dip, its foot where it was.
                        down = round(self._landing_dip(scene, ms))
                        prop = prop.resize(
                            (prop.width, prop.height - down), Image.Resampling.BICUBIC,
                        )
                        at = (at[0], at[1] + down)
                    if thing.name == "cloud":
                        if isinstance(setting.backdrop, LivingBackdrop):
                            prop = in_the_sky(prop)  # one of the painted sky's clouds
                        direction = -1 if setting.mirrored else 1
                        begun, done = thing.drift
                        drifted = begun + (done - begun) * min(max(progress, 0), 1)
                        distance = round(direction * prop.width * drifted)
                        at = (at[0] + distance, at[1])
                        if setting.blown is not None:
                            at = (_blown_out(prop, at[0], self.size[0], setting.blown, ms), at[1])
                    if thing.comes is not None or thing.goes is not None:
                        prop = seen_through(prop, thing, ms)
                    if thing.name == "seaweed" and self._family == "boat":
                        boat, bx, by, _ = (self._pose(scene, ms, limit) if crossing is None
                                           else self._crossing_pose(crossing, ms))
                        if (at[0] < bx + boat.width and at[0] + prop.width > bx
                                and at[1] < by + boat.height and at[1] + prop.height > by):
                            continue
                    if thing.name in ahead:
                        self._lying[thing.name] = (prop, at)
                    elif thing.name in renderer_crossing._LYING_ON_WAY:
                        self._flat[thing.name] = (prop, at)
                    if thing.name in without:
                        self._aside[thing.name] = (prop, at)
                        continue
                    set_piece = thing.origin is not None and kind_of(thing.name) is not None
                    if set_piece:
                        # A home or food of the story: a soft shadow under each of its feet.
                        self._contact_shadow(picture, prop, at, 120)
                    elif not thing.hung and thing.name not in (
                            "cloud", "rainbow", "raindrops", "perch_branch"):
                        shadow = Image.new("RGBA", picture.size)
                        bottom = at[1] + prop.height
                        water_prop = thing.name == "seaweed"
                        alpha = 24 if water_prop else 48
                        radius = max(2, round(prop.height * .025))
                        inner = .12
                        if thing.front:
                            # A firm contact shadow under the visible foot: it stands on the ground.
                            drawn = prop.getchannel("A").getbbox()
                            bottom = at[1] + (drawn[3] if drawn else prop.height)
                            alpha, inner = 90, .22
                            if is_toy(thing.name):
                                radius, inner = max(3, round(prop.height * .09)), .05
                        ImageDraw.Draw(shadow).ellipse(
                            (at[0] + prop.width * inner, bottom - radius,
                             at[0] + prop.width * (1 - inner), bottom + radius),
                            fill=(30, 45, 48, alpha),
                        )
                        shadow = shadow.filter(ImageFilter.GaussianBlur(max(1, radius / 2)))
                        picture.paste(shadow, (0, 0), shadow)
                    picture.paste(prop, at, prop)
                    if self._props_cover is not None and set_piece:
                        self._props_cover.paste(prop.getchannel("A"), at, prop.getchannel("A"))
        return daylit(picture, self.daylight, ms, self._last_ms(scene))

    def _emerging(
        self, thing: Placed, at: tuple[int, int], ms: float,
    ) -> tuple[Image.Image, tuple[int, int]]:
        """A thing coming out from under what hid it: it rolls from there to where it ends."""

        assert thing.emerges is not None
        start, end, across, down = thing.emerges
        left = 1.0 - _ease((ms - start) / max(end - start, 1.0))
        if left <= 0:
            return thing.picture, at
        radius = max(thing.picture.width / 2, 1.0)
        rolled = -across * (1.0 - left) / radius  # rolling its way, it turns as far as it goes
        prop = thing.picture.rotate(
            math.degrees(rolled), Image.Resampling.BICUBIC, expand=True,
        )
        grown = ((prop.width - thing.picture.width) / 2, (prop.height - thing.picture.height) / 2)
        return prop, (
            round(at[0] + across * left - grown[0]), round(at[1] + down * left - grown[1]),
        )

    _mouth_at = renderer_person._mouth_at

    _held_of = renderer_person._held_of

    _lying_as_held = renderer_person._lying_as_held

    _picked_up = renderer_person._picked_up

    _carried = renderer_person._carried
    _stood_anchor = renderer_person._stood_anchor
    _stood_drawn = renderer_person._stood_drawn
    _let_go = renderer_person._let_go
    _put_in = renderer_person._put_in
    _falls_in = renderer_person._falls_in

    _foot_shadows = renderer_quadruped._foot_shadows

    def _contact_shadow(
        self, picture: Image.Image, prop: Image.Image, at: tuple[int, int], alpha: int,
    ) -> None:
        """A soft shadow under each foot of a thing on the ground (``ground_contacts``), at the
        row where that foot ends, wider than the foot and fading to nothing on every side; the
        thing itself is pasted over it.
        """

        key = (id(prop), prop.size)
        feet = self._contacts.get(key)
        if feet is None:
            feet = self._contacts[key] = ground_contacts(prop)
        if not feet:
            return
        flat = max(2.0, min(6.0, 0.02 * prop.height))
        shadow = Image.new("L", picture.size, 0)
        draw = ImageDraw.Draw(shadow)
        for left, right, bottom in feet:
            half = (right - left) / 2 * 1.25 + 2 * flat
            middle, row = at[0] + (left + right) / 2, at[1] + bottom - 0.5 * flat
            draw.ellipse((middle - half, row - flat, middle + half, row + flat), fill=alpha)
        shadow = shadow.filter(ImageFilter.GaussianBlur(max(1.5, 0.8 * flat)))
        picture.paste((30, 45, 48), (0, 0), shadow)

    def _train_clock(self, scene: LayerScene, ms: float) -> float:
        """How long the train has run (seconds at full pace): it runs on through the story and
        brakes to a stop in the last scene, where it has come to where it goes."""

        now = self._start_seconds + ms / 1000
        if not scene.is_last:
            return now
        length = scene.duration_ms / 1000
        brake = self._start_seconds + _BRAKE_FROM * length
        span = max(0.5, _BRAKE_SPAN * length)
        gone = min(max(now - brake, 0.0), span)
        return min(now, brake) + gone - gone * gone / (2 * span)

    def _train_way(self, scene: LayerScene, ms: float) -> float:
        """How far (pixels) the train has gone: as far as the country has rolled by."""

        begun = self._train_clock(scene, 0.0)
        return self.size[0] * (
            _TRAIN_ROLL * begun + self._train_speed(scene) * (self._train_clock(scene, ms) - begun)
        )

    def _train_speed(self, scene: LayerScene) -> float:
        """How fast the train goes in this scene (of the picture's width a second): the pace of
        its wheels is the pace of the country, so a long scene goes by slower rather than
        run out of picture."""

        begun = self._train_clock(scene, 0.0)
        whole = max(1e-6, self._train_clock(scene, float(scene.duration_ms)) - begun)
        return min(_TRAIN_ROLL, (_TRAIN_VIEW - 1.0) / whole)

    def _foot_down(self, scene: LayerScene, ms: float) -> float:
        """How far (0-1) the rider of a pedalled vehicle has put a foot on the ground: only while
        the vehicle stands. It is up again before it rolls off, and never down while it rolls."""

        setting = self._setting
        if self._family != "wheels" or setting is None or not rig_motion.rider_on(self):
            return 0.0
        kept = self._rolls_kept
        if kept is None or kept[0] is not setting:
            last = self._last_ms(scene)
            steps = [min(at * 100.0, last) for at in range(int(last // 100) + 2)]
            gone = [self._way(scene, at)[0] * self.size[0]
                    - setting.shift(self._scenery_progress(scene, at)) for at in steps]
            rolling = [at for at, before, after in zip(steps[1:], gone, gone[1:], strict=False)
                       if abs(after - before) > 1.0]
            stood = self._start_seconds > 0 and not setting.rides_in and not setting.ridden[0]
            kept = (setting, stood, rolling[0] if rolling else math.inf,
                    rolling[-1] if rolling else -math.inf, last)
            self._rolls_kept = kept
        _setting, stood, first, stop, last = kept
        if first == math.inf:
            return 1.0 if stood else _ease(min(ms / _PLANT_MS, 1.0))
        lifted = max(first, _PLANT_MS / 2)
        up = 1.0 - _ease(min(max(ms / lifted, 0.0), 1.0)) if stood else 0.0
        if last - stop < _PLANT_MS / 2:
            return up  # it rolls to the cut
        return max(up, _ease(min(max((ms - stop) / _PLANT_MS, 0.0), 1.0)))

    def _scenery_progress(self, scene: LayerScene, ms: float) -> float:
        setting = self._setting
        if setting is not None and setting.swim is not None:
            return setting.swim.share(ms / max(1.0, self._last_ms(scene)))
        if setting is not None and setting.rides_in:
            left = 1.0 - min(ms / _ROLL_ON_MS, 1.0)  # it brakes evenly to a stop
            return 1.0 - left * left
        if setting is not None and self._tracks_subject:
            direction = -1 if setting.mirrored else 1
            return .5 + direction * .5 * math.tanh((self._start_seconds + ms / 1000 - 12) / 12)
        if setting is not None and self._family in ("legs", "person"):
            start, end = setting.pan
            if start != end:
                first = self._way(scene, 0)[0]
                last = self._way(scene, self._last_ms(scene))[0]
                if abs(last - first) < 1e-6:
                    return 0.0
                share = min(max((self._way(scene, ms)[0] - first) / (last - first), 0.0), 1.0)
                edge = 0.5 / setting.zoom + setting.horizontal_inset
                near = min(max(start, edge), 1 - edge)
                far = min(max(end, edge), 1 - edge)
                return (near + share * (far - near) - start) / (end - start)
        if setting is not None and setting.travel:
            return self._picture_share(scene, ms)
        return ms / scene.duration_ms

    def _frame(self, scene: LayerScene, ms: float, limit: float) -> Image.Image:
        self._text_ms = ms
        if isinstance(self.ride, ToldStory):
            return self._told(self.ride, scene, ms)
        if self._gate is not None:  # the runway while it comes down, then the apron
            self._setting = self._gate[1] if ms >= self._gate[0] else self._gate[2]
        setting = self._setting
        progress = self._scenery_progress(scene, ms)
        crossing = self._entry if ms < self._entry_end else None
        if self._exit is not None and ms > self._exit.start:
            crossing = self._exit
        picture = self._scenery(scene, ms, limit, crossing)
        if self.taxis and setting is not None and setting.stage.place == "airport":
            high = self._altitude(scene, ms)
            world = self._sky_world()
            if high and world is not None:
                picture = world.left_below(
                    picture, self._start_seconds + ms / 1000, _ease(high))
            elif high:
                sky = setting._kept.get("flight_sky")
                if sky is None:
                    sky = setting._kept["flight_sky"] = _flight_sky(self.size)
                picture = Image.blend(picture, sky, _ease(high))
        scenery_light = picture.convert("L").resize((32, 18)) if self._backing is None else None
        scenery_colour = picture.resize((32, 18)) if self._backing is None else None
        push, share = self._push_at(scene, ms)
        if push is not None and share:
            if (self.stagecraft and push.wipe and not self.record_text_regions
                    and not self.hide_text):
                # Another place: a front of light sweeps over, the new place behind it.
                picture = (
                    stagecraft.wiped(picture, push.scenery, share) if push is self._pushes[1]
                    else stagecraft.wiped(push.scenery, picture, 1 - share)
                )
            else:
                picture = Image.blend(picture, push.scenery, share)
        self._seen = self._stage_view(scene, ms)
        if (setting is not None and self._on_ground and self._family != "wings"
                and not self._seen.still
                and not isinstance(setting.backdrop, LivingBackdrop)):  # (it has real depths)
            picture = stagecraft.sheared(picture, setting.backdrop.ground_y, self._seen)
        picture = self._carried_over(ms, self._panned(scene, ms, picture), crossing)
        ride = self.ride
        dock, people, boxes = self.boat_load
        if dock and setting is not None:
            bank = self._water_bounds[0] if self._water_bounds else .46
            dock_at(picture, bank, setting.shift(progress), people=people, boxes=boxes,
                    seconds=self._start_seconds + ms / 1000)
        if self.train:
            ground = setting.backdrop.ground_y if setting else (
                self._backdrop.ground_y if self._backdrop else _GROUND
            )
            # The sleepers go by at the pace of the wheels (and of the country behind).
            runs = round(self._train_way(scene, ms)) if setting else 0
            draw_tracks(picture, round(ground * self.size[1] - self._lift),
                        -runs if scenery_goes_right(self._facing) else runs,
                        (setting.plate or setting.stage.place) if setting else None)
            if self.rails_told and setting is not None:
                rail_glow(picture, round(ground * self.size[1] - self._lift),
                          self._start_seconds + ms / 1000)
        if ride is not None and ride.sunset:
            picture = ride.evening(picture, ms)
        introducing = ride is not None and ride.introducing(ms)
        active = [] if crossing or introducing else [
            event for event in scene.events if event.start_ms <= ms < event.end_ms
        ]
        bent: list[tuple[Bend, Source]] = []
        self._part_pose_known = True
        self._stood_anchor(
            scene, limit, rig_motion.person_driver(self) if self._family == "person" else None,
        )
        layer, x, y, corner = (
            self._pose(scene, ms, limit, bent=bent if active else None)
            if crossing is None else self._crossing_pose(crossing, ms)
        )
        if (self._turn_views and crossing is None and not introducing and setting is not None
                and setting.stage.action == "stay"
                and not any(event.template == "part" for event in scene.events)):
            # It waits: it turns to show its other sides (a part label needs the side view).
            layer, spare = turns.turned(
                layer, self._turn_views, ms, scene.duration_ms,
                faces_right=self._facing == "right")
            x, corner = x - spare, (corner[0] - spare, corner[1])
        off_line = False
        if crossing is not None:
            # A walker steps round a flat thing that lies on its way through the cut.
            lower = round(self._stepped_round(ms, crossing, layer, x))
            y, corner = y + lower, (corner[0], corner[1] + lower)
            self._feet_now += lower
        if self._family in ("legs", "person") and self._on_ground and self._flat:
            lower = round(self._round_lying(layer, x))
            y, corner = y + lower, (corner[0], corner[1] + lower)
            self._feet_now += lower
            off_line = lower < 0  # gone up the picture, round behind a thing
        self._home_shadow = 1.0
        if self._home_run is not None and crossing is None:
            layer, x, y, corner = self._homeward(layer, x, y, corner)
        side, gone = (0, 0.0) if crossing is not None else self._flight_at(scene, ms)
        rest: Rect | None = None
        if side:
            # It goes out by one edge and comes in by the other; the place changes while it is
            # out of the picture, so nothing is cut at a seam and nothing jumps.
            box = layer.getchannel("A").getbbox() or (0, 0, layer.width, layer.height)
            rest = (x + box[0], y + box[1], x + box[2], y + box[3])
            out = self.size[0] - rest[0] + 2 if side > 0 else -(rest[2] + 2)
            dy = 0.0
            if self._wings is not None and gone:
                cx, cy = x + layer.width / 2, y + layer.height / 2
                scale = layer.height / max(self._subject.height, 1)
                fold = stroke(ms / 1000, None)[0] * min(1.0, 4 * gone)
                layer = self._wings.flap(self._subject, fold)
                if scale < .999:
                    layer = layer.resize(
                        (max(1, round(layer.width * scale)), max(1, round(layer.height * scale))),
                        Image.Resampling.LANCZOS,
                    )
                if self._turned(scene, ms):
                    layer = layer.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
                x, y = round(cx - layer.width / 2), round(cy - layer.height / 2)
                if not self._bird:
                    dy = -0.10 * self.size[1] * gone
            if gone >= 1:
                out += math.copysign(layer.width, out)  # also clear with the wings spread
            x, y = x + round(out * gone), y + round(dy)
            corner = (corner[0] + round(out * gone), corner[1] + round(dy))
        elif push is not None and share and crossing is None:
            # Both scenes meet halfway. Composite the drawing just once, above the dissolve.
            cx, cy = x + layer.width / 2, y + layer.height / 2
            dx, dy = (push.centre[0] - cx) * share, (push.centre[1] - cy) * share
            x, y = round(cx + dx - layer.width / 2), round(cy + dy - layer.height / 2)
            corner = (round(corner[0] + dx), round(corner[1] + dy))
            self._centre_now += dx
            self._feet_now += dy
        if ride is not None and ride.bridge:
            if ride.base is None:
                solid = layer.getchannel("A").getbbox()
                ride.base = float(y + (solid[3] if solid else layer.height))
            ride.draw_bridge(picture)
            layer, x, y = ride.on_deck(layer, x, y, self.size)
        if self.wagons and not rig_motion.draw_consist(self, picture, (x, y),
                                                       self._facing == "left"):
            solid = layer.getbbox() or (0, 0, layer.width, layer.height)
            engine = (x + solid[0], y + solid[1], x + solid[2], y + solid[3])
            draw_wagons(picture, engine, self._facing == "left", kind=self.train_kind or "train",
                        art=self.wagon_art, ran=self._train_way(scene, ms) if self.train else 0.0)
        self._planted = self._foot_down(scene, ms)
        self._rider_seconds, self._bell_rung = ms / 1000, bell.ringing(self._bell_spans, ms)
        layer, x, y = rig_motion.with_rider(self, layer, x, y)
        if introducing:
            assert ride is not None
            picture, layer, x, y = ride.intro(
                picture, layer, x, y, ms, grounded=self.train,
                turn=lambda drawn, phase: turns.spun(
                    drawn, ride.turn_views, phase, faces_right=self._facing == "right",
                    seconds=0.58 * ride.intro_ms / 1000,
                    rear=not (self.train or self.wagons)))
        box = layer.getchannel("A").getbbox() or (0, 0, layer.width, layer.height)
        # Teaching masks use the original rig coordinates throughout the scene.
        if self._walker_height is not None and not any(e.template in _TAUGHT for e in scene.events):
            scale = self._walker_height / max(1, self._subject.height)
            self._pose_scale = min(scale, 1.0)
            if scale < 1:
                centre, sole = x + layer.width / 2, y + box[3]
                layer = layer.resize(
                    (max(1, round(layer.width * scale)), max(1, round(layer.height * scale))),
                    Image.Resampling.LANCZOS,
                )
                box = layer.getchannel("A").getbbox() or (0, 0, layer.width, layer.height)
                x, y = round(centre - layer.width / 2), sole - box[3]
        parks = getattr(self, "_parks", 0) if self._family == "wheels" else 0
        if parks:
            # Riding in to the shed it grows smaller, as a thing going away from us does: by the
            # door it fits under the roof.
            # One that has stopped on its way there keeps its size while it stands.
            stopped = setting is not None and setting.rides_in
            near = (0.0 if stopped else _ease(min(ms / max(1.0, self._last_ms(scene)), 1.0))
                    ) if parks == 1 else 1.0
            shrink = 1.0 - _PARK_SMALLER * near
            centre, sole = x + layer.width / 2, y + box[3]
            if parks == 2:
                # Put away, it goes on in under the shed's roof, up to where the racks stand.
                gone = _ease(min(ms / max(1.0, _PARK_IN * self._last_ms(scene)), 1.0))
                shrink *= 1.0 - _PARK_DEEPER * gone
                sole -= round(_PARK_RISE * gone * self.size[1])
            layer = layer.resize((max(1, round(layer.width * shrink)),
                                  max(1, round(layer.height * shrink))), Image.Resampling.LANCZOS)
            box = layer.getchannel("A").getbbox() or (0, 0, layer.width, layer.height)
            x, y = round(centre - layer.width / 2), sole - box[3]
        if self._family == "boat" and getattr(self, "_at_dock", False):
            # By the pier it is no bigger than the pier, and lies in the water, not on the bank.
            centre = x + layer.width / 2
            layer = layer.resize((max(1, round(layer.width * _DOCK_BOAT)),
                                  max(1, round(layer.height * _DOCK_BOAT))),
                                 Image.Resampling.LANCZOS)
            box = layer.getchannel("A").getbbox() or (0, 0, layer.width, layer.height)
            x = round(centre - layer.width / 2)
            swell = _DOCK_SWELL * math.sin(math.tau * ms / _DOCK_SWELL_MS)
            y = round((self._quay() - _DOCK_CLEAR + swell) * self.size[1]) - box[3]
        shown: Rect = (x + box[0], y + box[1], x + box[2], y + box[3])
        self._drawn_at = (x + layer.width / 2, float(y + box[3]))
        if self._part_pose_known:
            for event in active:
                self._behind(picture, event, ms, shown, corner, bent, layer, (x, y))
        # A subject that walks into the first picture is not faded in as well.
        opacity = (
            _ease(ms / _REVEAL_MS)
            if scene.reveal and self._entry is None and ride is None
            else 1.0
        )
        if opacity < 1.0:
            layer = _faded(layer, opacity)
        if self._backing is None:
            # Thin strokes are lost on a dark or strongly coloured place: the drawing then gets a
            # soft pale backing, the child's own pixels untouched.
            assert scenery_light is not None
            lightness = ImageStat.Stat(scenery_light).mean[0]
            painted = setting is not None and setting.painted
            self._backing = .7 * min(max((190 - lightness) / 40, 0.0), 1.0) if painted else 0.0
            if painted:
                # A drawing coloured like the place it is in (a pale blue plane in a pale blue
                # sky) sinks into it: it gets the backing too.
                assert scenery_colour is not None
                self._rim = _hue_alike(self._subject, ImageStat.Stat(scenery_colour).mean)
        if self._rim > .02 and opacity > 0:
            rim = _rim(layer.getchannel("A"), self._rim * opacity, self.size[0] / 960)
            picture.paste((255, 250, 236), (x - _BACKING_PAD, y - _BACKING_PAD), rim)
            if self._tint is None:
                self._tint = _body_tint(self._subject)
            body = _body_of(rim, layer.getchannel("A"), self.size[0] / 960)
            picture.paste(self._tint, (x - _BACKING_PAD, y - _BACKING_PAD), body)
        if self._backing > .02 and opacity > 0:
            glow = _pale_backing(layer.getchannel("A"), self._backing, self.size[0] / 960)
            if opacity < 1:
                glow = glow.point(lambda value: round(value * opacity))
            picture.paste((255, 250, 236), (x - _BACKING_PAD, y - _BACKING_PAD), glow)
        self._shadow_patches = []
        # On the bridge the deck carries it: no second flat shadow under it.
        grounded_now = (self._on_ground and self._altitude(scene, ms) == 0 and not introducing
                        and not (ride is not None and ride.bridge))
        if grounded_now and opacity > 0 and shown[0] < self.size[0] and shown[2] > 0:
            footing = shown
            if self._family == "legs":
                # Under its feet, not under the middle of head and tail.
                low = max(box[1], box[3] - max(1, round(0.12 * (box[3] - box[1]))))
                feet = layer.getchannel("A").crop((0, low, layer.width, box[3])).getbbox()
                if feet:
                    footing = (x + feet[0], shown[1], x + feet[2], shown[3])
                if self._walking_bird and rig_motion.poses_bird(self):
                    # A beak that is down at the ground is not one of its feet.
                    left, _top, right, _bottom = self._part_rect(
                        self._feet_box(), corner, None)
                    if self._turned(scene, ms):  # the pose is drawn the other way round
                        span = 2 * corner[0] + self._subject.width
                        left, right = span - right, span - left
                    footing = (left, shown[1], right, shown[3])
            toes: float | None = None
            if self._walking_bird:
                drawn = layer.getchannel("A").point(lambda v: 255 if v > 120 else 0).getbbox()
                toes = None if drawn is None else y + drawn[3] - 0.012 * layer.height
            road = self._feet_now
            if parks == 2:  # in its shed it stands higher: the shadow goes with it
                self._feet_now = float(y + box[3])
            self._shadow(picture, footing, opacity * self._home_shadow, toes)
            self._feet_now = road
            if self._walking_bird:  # on two thin legs: the toes touch apart from the body
                self._foot_shadows(picture, layer, (x, y), opacity * self._home_shadow)
        if self._family == "boat" and setting is not None and limit and not introducing:
            self._wake(picture, shown, ms, opacity)
        if self._family == "boat" and setting is not None and limit and not introducing:
            self._in_water(picture, layer, (x, y), ms, opacity)
        else:
            self._stood_drawn(picture, ms)
            if setting is not None and any(
                    name in ("spray", "ready") and start <= ms <= end
                    for start, end, name in setting.gestures):
                hose_run(picture, layer, (x, y))
            picture.paste(layer, (x, y), layer)
            self._stood_drawn(picture, ms, before=True)
        rolling = self._train_clock(scene, ms) - self._train_clock(scene, ms - 100) > 0.02
        if (self.train_kind == "train" and not introducing and rolling
                and not rig_motion.drawn_smoke(self)):  # none once it has stopped
            top = rig_motion.chimney(self)
            if top is not None:  # out of the drawn chimney's top
                puff_at = funnel_mouth(layer, (x, y), top)
            else:
                funnel = shown[0] + (.24 if self._facing == "left" else .76) * (
                    shown[2] - shown[0])
                puff_at = (funnel, shown[1] + .25 * (shown[3] - shown[1]))
            if self.smoke_sheet is not None:
                sheet_plume(picture, puff_at, self._train_clock(scene, ms),
                            self._facing == "left", self.smoke_sheet, shown[2] - shown[0])
            else:
                plume(picture, puff_at, self._train_clock(scene, ms), self._facing == "left")
        called = amount_at(setting.gestures, ms, "call") if setting is not None else 0.0
        if self.train_kind == "train" and not introducing and called > 0.05:
            top = rig_motion.chimney(self)
            whistle_at = funnel_mouth(layer, (x, y), top) if top is not None else (
                shown[0] + (.24 if self._facing == "left" else .76) * (shown[2] - shown[0]),
                shown[1] + .25 * (shown[3] - shown[1]))
            blown = max((start for start, end, name in (setting.gestures if setting else ())
                         if name == "call" and start <= ms <= end), default=ms)
            steam(picture, whistle_at, called, self._facing == "left", (ms - blown) / 1000)
        if (self.taxis and self.boarding and not introducing
                and self._altitude(scene, ms) == 0):
            last = max(1.0, self._last_ms(scene))
            # The steps come once it stands: at its stop mark, or soon after the scene begins.
            stands = 0.08 * last if self._gate is None else (
                self._gate[0] + rolls_in_ms(last - self._gate[0]))
            if ms >= stands:
                climbs = stands + STEPS_MS
                boarding_party(
                    picture, shown, left=self._facing == "left",
                    stairs=min((ms - stands) / STEPS_MS, 1.0),
                    walk=min(max((ms - climbs) / max(last - climbs - 150.0, 1.0), 0.0), 1.0),
                    seconds=self._start_seconds + ms / 1000, body=layer, corner=(x, y),
                    ground=self._feet_now,
                )
        if self._family == "boat" and not introducing:
            if not self.sailboat:
                smoke(picture, ((shown[0] + shown[2]) / 2, shown[1]),
                      self._start_seconds + ms / 1000, self._facing == "left")
            if not dock and (people or boxes):
                gone = ms / max(1.0, self._last_ms(scene))
                walk = min(max((gone - _ASHORE_FROM) / (0.97 - _ASHORE_FROM), 0.0), 1.0)
                pushed = _ease(min(max((gone - _ASHORE_FROM) / 0.05 + 1.0, 0.0), 1.0))
                on_deck(picture, shown, people=people, boxes=boxes, left=self._facing == "left",
                        walk=walk if getattr(self, "_at_dock", False) else 0.0, plank=pushed,
                        ground=(self._quay() + _BANK_FEET) * self.size[1]
                        if getattr(self, "_at_dock", False) else None,
                        seconds=self._start_seconds + ms / 1000, body=layer, corner=(x, y))
        if setting is not None and any(
            thing.carried or (thing.picked and thing.name in self._taken)
            for thing in setting.things
        ):
            self._carried(picture, layer, (x, y))
        bridged = ride is not None and ride.bridge
        if self._on_ground and not self.train and not introducing and not bridged:
            if setting is not None:
                front = setting.front(progress)
                # While the picture goes by, the ground under the feet is two places faded into
                # each other: a strip of one of them over it would show as a band.
                if front is not None and not (crossing is not None and crossing.way):
                    strip, at = front
                    near = _STRIP_NEAR * self.size[1]
                    if off_line and not (
                        at[1] - near <= self._feet_now <= at[1] + strip.height + near
                    ):
                        # It stands up the picture from the ground line, round a thing lying
                        # there: the strip would cross its legs or its shadow.
                        front = None
                if front is not None and not (crossing is not None and crossing.way):
                    cover = self._props_cover
                    if cover is not None and cover.getbbox() is not None:
                        # The ground over the feet does not lie over the things standing on it.
                        box = (at[0], at[1], at[0] + strip.width, at[1] + strip.height)
                        kept = ImageChops.subtract(strip.getchannel("A"), cover.crop(box))
                        strip = strip.copy()
                        strip.putalpha(kept)
                    gone = _ease(self._altitude(scene, ms)) if self.taxis else 0.0
                    if gone > 0:
                        # A plane in the air has left the runway: its strip fades with the
                        # runway, else its upper edge shows as a line across the sky.
                        strip = strip.copy()
                        strip.putalpha(strip.getchannel("A").point(
                            lambda value, keep=1.0 - gone: round(value * keep)))
                    if gone < 0.999:
                        strip = daylit_strip(
                            strip, at, self.size, self.daylight, ms, self._last_ms(scene))
                        picture.paste(strip, at, strip)
                        self._shadow_on(picture, strip, at)
            elif self._backdrop is not None and self._backdrop.front is not None:
                front_layer = self._backdrop.front
                picture.paste(front_layer, (0, 0), front_layer)
        if setting is not None and not introducing:
            self._helpings(picture, ms)
            self._over_subject(picture, ms)
        for event in active:
            self._picture(picture, event, ms)
        draw = ImageDraw.Draw(picture)
        self._shown_picture = picture
        if active:
            silhouette = layer.getchannel("A")
            for event in active:
                self._label_event = event
                if not self._part_pose_known and event.template in _TAUGHT:
                    continue
                if self._leg_count(event) and event.boxes:
                    self._leg_badges(picture, event, ms, shown, corner, bent)
                else:
                    # A word tag for a part or an action is read, then leaves the picture.
                    self._tag_gone = (
                        event.template in ("part", "move") and not event.count
                        and ms - event.start_ms >= _TAG_MS
                    )
                    self._explain(
                        draw, scene, event, ms, shown, corner, bent, silhouette, (x, y),
                    )
                    self._tag_gone = False
        self._label_event = None
        if ride is not None:
            last = scene.is_last
            braking = 0.0
            if setting is not None and setting.travel:
                braking = min(1.0, max(0.0, -2.0 * self._surge(scene, ms, self.size[0] / 1280)))
            if last and ms > scene.duration_ms - _BRAKE_END_MS:
                braking = 1.0
            head = min(1.0, ms / (scene.duration_ms * 0.4)) if ride.sunset else 0.0
            if (not introducing and self.lamps and not self._tracks_subject
                    and self._family == "wheels"):
                draw_lamps(picture, layer, (x, y), head=head, brake=braking)
        if (crossing is None and not introducing and scene.invitation
                and scene.invitation[0] <= ms < scene.invitation[1]):
            self._label(draw, INVITATION_TEXT, rest or shown, rest or shown)
        report = self.report
        report.frames += 1
        report.subject_boxes.append(
            (round(shown[0]), round(shown[1]), round(shown[2]), round(shown[3]))
        )
        if shown[0] < 0 or shown[1] < 0 or shown[2] > self.size[0] or shown[3] > self.size[1]:
            report.outside_frame += 1
        if (scene.is_last and setting and setting.stage.action == "leave"
                and self._wings and not self._bird):
            fade = _ease(
                1 - (self._last_ms(scene) - ms) / min(_CLOSING_FADE_MS, scene.duration_ms * .2)
            )
            if fade:
                return Image.blend(picture, Image.new("RGB", picture.size, (39, 32, 54)), fade)
        return picture

    _way_home = renderer_poultry._way_home

    @property
    def subject_size(self) -> tuple[int, int]:
        """The subject's size as it is shown, in pixels."""

        return self._subject.size

    def crouch_share(self) -> float:
        """The share of its height the subject lowers itself by to go in at a low door."""

        return self._crouch_share()

    _crouch_share = renderer_poultry._crouch_share

    _homeward = renderer_poultry._homeward

    _helpings = renderer_poultry._helpings

    def _over_subject(self, picture: Image.Image, ms: float) -> None:
        """Draw again, over the subject, the things it passes behind. While the picture goes by
        to or from another place they go with their own picture and fade with it at the seam.
        """

        setting = self._setting
        assert setting is not None
        things = [thing for thing in setting.things if thing.over]
        if not things:
            return
        width = self.size[0]
        before, after = self._pushes
        entry, leaving = self._entry, self._exit
        shift, seam, right = 0, 0, False  # ``right``: this scene's picture is right of the seam
        if before is not None and entry is not None and entry.way and ms < entry.end:
            moved = round(self._pan_share(entry, ms) * width)
            seam = width - moved if entry.way > 0 else moved
            shift, right = (seam if entry.way > 0 else seam - width), entry.way > 0
        elif after is not None and leaving is not None and leaving.way and ms > leaving.start:
            moved = round(self._pan_share(leaving, ms) * width)
            seam = width - moved if leaving.way > 0 else moved
            shift, right = (-moved if leaving.way > 0 else moved), leaving.way < 0
        if not shift:
            for thing in things:
                picture.paste(thing.picture, thing.corner, thing.picture)
            return
        # They show where their own picture shows, cut along the same line.
        own = self._own_share[1] if self._own_share[0] == ms else None
        if own is None or own.size != self.size:
            band = max(2, round(width * _PAN_BAND))
            ramp = Image.new("L", (width, 1))
            ramp.putdata([
                round(255 * (share if right else 1 - share))
                for share in (_ease((x - seam + band) / (2 * band)) for x in range(width))
            ])
            own = ramp.resize(self.size)
        layer = Image.new("RGBA", self.size)
        for thing in things:
            layer.paste(thing.picture, (thing.corner[0] + shift, thing.corner[1]), thing.picture)
        layer.putalpha(ImageChops.multiply(layer.getchannel("A"), own))
        picture.paste(layer, (0, 0), layer)

    def _push_at(
        self, scene: LayerScene, ms: float,
    ) -> tuple[SceneEdge | None, float]:
        before, after = self._pushes
        # The same place in the same light: there is nothing to blend, only the subject moves.
        before = None if before is not None and before.joined else before
        after = None if after is not None and after.joined else after
        if before is not None and self._entry_end and ms <= self._entry_end:
            share = ms / self._entry_end
            if before.direction and self._entry is None:
                share = min(share / _CUT_SHARE, 1.0)
            # The two places are seen through each other only close to the cut (no long ghost).
            share = min(share / _PLACE_BLEND, 1.0)
            return before, 1 - _ease(0.5 + 0.5 * share)
        if after is not None and self._exit_start is not None and ms >= self._exit_start:
            share = (ms - self._exit_start) / max(1, self._last_ms(scene) - self._exit_start)
            if after.direction and self._exit is None:
                share = max(0.0, 1 - (1 - share) / _CUT_SHARE)
            share = max(0.0, 1 - (1 - share) / _PLACE_BLEND)
            return after, _ease(0.5 * share)
        return None, 0.0

    def _panned(self, scene: LayerScene, ms: float, picture: Image.Image) -> Image.Image:
        """The scenery while it slides over to the next place, or in from the one before: the
        flyer flies on in the picture and the place goes by under it. Half of the way is gone at
        the cut, at the same speed on both sides of it.
        """

        before, after = self._pushes
        entry, leaving = self._entry, self._exit
        if before is not None and entry is not None and entry.way and ms < entry.end:
            shown, own = passing(
                before.scenery, picture, entry.way, self._pan_share(entry, ms), keep="new",
                steady=self._family == "person", soft=before.soft,
            )
            self._own_share = (ms, own)
            return shown
        if after is not None and leaving is not None and leaving.way and ms > leaving.start:
            shown, own = passing(
                picture, after.scenery, leaving.way, self._pan_share(leaving, ms), keep="old",
                steady=self._family == "person", soft=after.soft,
            )
            self._own_share = (ms, own)
            return shown
        last = self._last_ms(scene)
        long = min(_PAN_MS, 0.3 * scene.duration_ms)
        if before is not None and before.pan and ms < long:
            share = _ease(0.5 + 0.5 * (ms + 1000 / self.fps) / long)
            return slid(before.scenery, picture, before.pan, share)
        if after is not None and after.pan and ms > last - long:
            share = _ease(0.5 * (ms - (last - long)) / long)
            return slid(picture, after.scenery, after.pan, share)
        return picture

    def _flight_at(self, scene: LayerScene, ms: float) -> tuple[int, float]:
        """The edge a traveller is beyond at a scene change (-1 left, 1 right, 0 neither) and how
        far it has gone: 1 is wholly out of the picture, which it is while the place changes.
        """

        before, after = self._pushes
        flying = 1 - _CUT_SHARE
        if (before is not None and before.direction and self._entry is None
                and self._entry_end and ms < self._entry_end):
            left = 1 - min(max((ms / self._entry_end - _CUT_SHARE) / flying, 0.0), 1.0)
            return -before.direction, left * left
        if (after is not None and after.direction and self._exit is None
                and self._exit_start is not None and ms > self._exit_start):
            share = (ms - self._exit_start) / max(1, self._last_ms(scene) - self._exit_start)
            share = min(share / flying, 1.0)
            return after.direction, share * share
        return 0, 0.0

    _part_source = renderer_labels._part_source

    _near_piece = renderer_labels._near_piece

    _part_piece = renderer_labels._part_piece

    _part_point = renderer_labels._part_point

    _face_landmark = renderer_quadruped._face_landmark

    _snout = renderer_quadruped._snout

    _part_rect = renderer_labels._part_rect

    _glow = renderer_labels._glow

    _numbered = renderer_quadruped._numbered

    _behind = renderer_labels._behind

    def _picture(self, picture: Image.Image, event: Event, ms: float) -> None:
        shown = self._pictures.get(event.template) if event.template in _WITH_PICTURE else None
        if shown is None:
            return
        arrived = _ease((ms - event.start_ms) / 600)
        width, height = self.size
        left = round(width - arrived * (width * 0.20 + shown.width / 2))
        picture.paste(shown, (left, round(height * 0.50 - shown.height / 2)), shown)

    _wing_part = renderer_bird._wing_part

    _counted_lobes = renderer_bird._counted_lobes

    _projected_part = renderer_bird._projected_part

    _count_lobes = renderer_bird._count_lobes

    _explain = renderer_teaching._explain

    _plant_part_pill = renderer_plant._plant_part_pill

    _leader = renderer_labels._leader

    _label_landmark = renderer_labels._label_landmark

    _part_pill = renderer_labels._part_pill

    _pill = renderer_labels._pill

    _places = renderer_labels._places

    _inside_picture = renderer_labels._inside_picture

    _spot = renderer_labels._spot

    _planned_spots = renderer_labels._planned_spots

    _covered = renderer_labels._covered

    _label = renderer_labels._label

    _part_text = renderer_labels._part_text

    _mask_text = renderer_labels._mask_text

    _text_ellipse = renderer_labels._text_ellipse

    _record_text = renderer_labels._record_text

    _draw_number = renderer_labels._draw_number

    _draw_pill = renderer_labels._draw_pill


def _faded(layer: Image.Image, opacity: float) -> Image.Image:
    """Fade every pixel of the assembled drawing together."""
    result = layer.copy()
    result.putalpha(layer.getchannel("A").point(lambda value: round(value * opacity)))
    return result


def _cover(picture: Image.Image, size: tuple[int, int]) -> Image.Image:
    """Scaled and centre-cropped to fill the frame."""

    scale = max(size[0] / picture.width, size[1] / picture.height)
    scaled = picture.resize(
        (max(size[0], round(picture.width * scale)), max(size[1], round(picture.height * scale))),
        Image.Resampling.LANCZOS,
    )
    left, top = (scaled.width - size[0]) // 2, (scaled.height - size[1]) // 2
    return scaled.crop((left, top, left + size[0], top + size[1]))


__all__ = ["LayerRenderer", "RenderReport"]
