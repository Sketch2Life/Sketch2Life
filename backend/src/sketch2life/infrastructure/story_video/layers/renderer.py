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

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

from sketch2life.application.video_pipeline.ports import VideoPipelineError
from sketch2life.domain.drawn_part_words import PART_WORDS, part_vocabulary
from sketch2life.domain.drawn_text_check import (
    DrawnText,
    ExpectedDrawnText,
    TextMaskRegion,
    select_drawn_part_label,
)
from sketch2life.domain.layer_moves import SETS_OFF, move_at
from sketch2life.domain.layer_places import grounded
from sketch2life.domain.layer_rig import (
    STEP_SECONDS,
    SWING,
    Walk,
    concept_of_part,
    plan_crossing,
    plan_walk,
)
from sketch2life.domain.layer_scene import INVITATION_TEXT, Box, Event, LayerScene, stacked
from sketch2life.infrastructure.story_video.layers.art import SubjectArt
from sketch2life.infrastructure.story_video.layers.backdrop import Backdrop
from sketch2life.infrastructure.story_video.layers.bend import (
    BIRD_WALK,
    BODY_WAVE,
    TAIL_SECONDS,
    WALKING_RIGS,
    WING_SECONDS,
    Bend,
    BendingRig,
    Source,
    bowing,
    build_bending_rig,
    undulating,
    wing_beat,
)
from sketch2life.infrastructure.story_video.layers.cutout import binary, pieces_of
from sketch2life.infrastructure.story_video.layers.parts import PartMask
from sketch2life.infrastructure.story_video.layers.rig import Rig, build_rig
from sketch2life.infrastructure.story_video.layers.setting import Setting
from sketch2life.infrastructure.story_video.layers.stage import default_background, draw_effect
from sketch2life.infrastructure.story_video.layers.verbs import PACES
from sketch2life.infrastructure.story_video.typography import (
    story_font,
    story_label_font,
)

_RAMP_MS: Final = 300
_REVEAL_MS: Final = 650
_COUNT_HOLD_MS: Final = 1_000
_COUNT_STEP_MS: Final = 220
_LEG_STEP_MS: Final = 300
_LEG_FADE_MS: Final = 250
_BADGE_FLOOR: Final = 0.862
_SETTLE_MS: Final = 750
_STAGE_STEP_SECONDS: Final = 0.75  # shorter steps in time keep a small subject moving visibly
_BIRD_STEP_SECONDS: Final = 0.60
_STAGE_BOB: Final = 24
_WALK_BOB: Final = 2.5
_SAFE: Final = 0.05  # the subject keeps this share of the frame clear at every edge
_PROP_GAP: Final = 0.03  # of the frame's width, kept clear between the subject and a thing
_SURGE_PITCH: Final = .03  # nose tilt (rise per pixel) of a car at full acceleration
_SURGE_REFERENCE: Final = 100.0  # acceleration (pixels per s^2 at 1280 wide) counted as full
_RING_MS: Final = 2_000  # a ring points the eye, then goes
_ABOVE: Final = 0.45  # pieces higher than this share of the subject are numbered above it
_SIDE: Final = 0.35  # stacked pieces this near a side of the subject are numbered beside it
_MAX_WIDTH: Final = 0.52  # the subject's largest share of the frame
_MAX_HEIGHT: Final = 0.60
_GROUND: Final = 0.80  # the feet stand above the captions
_LABEL_FLOOR: Final = 0.78  # leave room for a two-line burned-in caption
_PART_FLOOR: Final = 0.82
_CROSSING_MS: Final = 1_500
_AIR: Final = 0.07  # a flyer or swimmer rests this far over the ground line
_NEARER: Final = 0.06  # how much lower a close flyer or swimmer sits
# Effects that only decorate; a painted picture needs none.
_DECORATION: Final = ("sparkles", "stars", "clouds", "leaves")
_SPOT_SAMPLES: Final = 60  # moments looked at when a label's places are chosen
_BESIDE: Final = (0, 1, 2, 11, 3, 4, 5)  # the places next to what a label names
_HEADROOM: Final = 0.03
_BOB: Final = {"float": 56, "hop": 82, "travel": 8}  # how high a motion lifts, at 1280 wide
_PART_LANDMARKS: Final = {
    "body": (0.58, 0.56), "tail": (0.91, 0.40),
    "tai": (0.19, 0.15), "mũi": (0.06, 0.36),
}
_TAUGHT: Final = ("part", "count")
_PLANT_STAY_SWAY: Final = 0.5  # share of the full sway a standing plant keeps
_SET_OFF_AT: Final = 0.5  # share of a scene that teaches before the subject goes away
_WITH_PICTURE: Final = ("use", "change", "compare")
_YELLOW: Final = (255, 188, 0)
_GLOW_STRENGTH: Final = 0.8  # the most a part's glow covers what is behind it
_INK: Final = (35, 35, 55)
_ORANGE: Final = (214, 100, 0)

Rect = tuple[float, float, float, float]


@dataclass(frozen=True)
class _Crossing:
    start: float
    end: float
    x: float
    target: float
    feet: float
    walk: Walk | None


def _landmark(label: str) -> str:
    return "body" if label == "thân hình" else concept_of_part(label) or label


def _count_label(part: str, count: int) -> str:
    """What a part's tag says: its name alone, however many of it have been counted."""

    return part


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


def _best_move(
    covered: Sequence[Sequence[float]], totals: Sequence[float], group: Sequence[int]
) -> tuple[float, int, int, int]:
    """The least cover with one move between two places of ``group``: the cover, the moment of the
    move, and the places before and after it. A move never comes right at the start or the end.
    """

    moves = []
    for split in range(_SPOT_SAMPLES // 6, _SPOT_SAMPLES - _SPOT_SAMPLES // 6):
        before = {place: sum(covered[place][:split]) for place in group}
        first = min(group, key=before.__getitem__)
        second = min(group, key=lambda place: totals[place] - before[place])
        moves.append((before[first] + totals[second] - before[second], split, first, second))
    least = min(move[0] for move in moves)
    tied = [move for move in moves if move[0] <= least]
    return tied[len(tied) // 2]  # the middle of the moments that serve as well


def _ease(value: float) -> float:
    value = min(max(value, 0.0), 1.0)
    return value * value * (3 - 2 * value)


def _window(ms: float, start: int, end: int, ramp: int = _RAMP_MS) -> float:
    """0 outside a time window, 1 inside it, eased over ``ramp`` at both ends."""

    return _ease((ms - start + ramp) / ramp) * _ease((end + ramp - ms) / ramp)


def _held(low: float, high: float, least: float, most: float) -> int:
    """The shift that brings the span ``low..high`` inside ``least..most`` (centred if too long)."""

    if high - low > most - least:
        return round((least + most) / 2 - (low + high) / 2)
    return round(max(least - low, 0) + min(most - high, 0))


def _ring(part: Image.Image, pad: int, around: Image.Image | None = None) -> Image.Image:
    """A thin glow just outside a part's silhouette. Nothing is painted under the drawing itself
    (``around``: all of it that is near), not under its soft edge and not in the gaps between its
    strokes, so its colours stay its own.
    """

    reach = max(2, pad // 6)
    size = 2 * reach + 1

    def filled(alpha: Image.Image) -> Image.Image:
        solid = alpha.point(lambda value: 255 if value else 0)
        closed = solid.filter(ImageFilter.MaxFilter(size)).filter(ImageFilter.MinFilter(size))
        return ImageChops.lighter(solid, closed)

    glow = filled(part).filter(ImageFilter.MaxFilter(size)).filter(
        ImageFilter.GaussianBlur(reach / 3)
    )
    return ImageChops.multiply(glow, ImageChops.invert(filled(part if around is None else around)))


def _overlaps(a: Rect, b: Rect) -> bool:
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def sized_subject(art: SubjectArt, size: tuple[int, int], scale: float = 1.0) -> Image.Image:
    width, height = size
    scale *= min(width * _MAX_WIDTH / art.image.width, height * _MAX_HEIGHT / art.image.height)
    return art.image.resize(
        (max(1, round(art.image.width * scale)), max(1, round(art.image.height * scale))),
        Image.Resampling.LANCZOS,
    )


def _water_band(backdrop: Backdrop) -> tuple[float, float] | None:
    """Find the lowest broad blue-green band near the middle of a backdrop.

    Use the interior of the band so small waves and rocking stay clear of the shore.
    A picture with no such band falls back to its ground line: a video is never lost for it.
    """
    if backdrop.place == "beach" and len(backdrop.layers) > 1:
        # The drawn beach is constructed from sea at .43 to the shore at ground - .07.
        return .43, backdrop.ground_y - .07
    sample = backdrop.at(0).resize((80, 100), Image.Resampling.BOX)
    rows = []
    for y in range(25, 95):
        pixels = [sample.getpixel((x, y)) for x in range(25, 55)]
        rows.append(sum(b > r + 5 and b >= g - 8 for r, g, b in pixels) >= 15)
    bands = []
    start = None
    for index, is_water in enumerate([*rows, False]):
        if is_water and start is None:
            start = index + 25
        elif not is_water and start is not None:
            if index + 25 - start >= 6:
                bands.append((start, index + 25))
            start = None
    if not bands:
        return None
    top, bottom = bands[-1]
    if backdrop.place == "beach" and top < 40:
        # A blue sky can join the sea; find the darker shoreline-facing band.
        brightness = [sum(sum(sample.getpixel((x, y))) for x in range(25, 55)) / 90
                      for y in range(100)]
        candidates = range(max(top + 4, 32), min(bottom - 6, 55))
        split = max(candidates, key=lambda y: sum(brightness[y - 4:y])
                    - sum(brightness[y:y + 4]), default=top)
        drop = sum(brightness[split - 4:split]) - sum(brightness[split:split + 4])
        if split != top and drop > 40:
            top = split
    return top / 100, bottom / 100


def _water_band_level(backdrop: Backdrop) -> float | None:
    band = _water_band(backdrop)
    return None if band is None else sum(band) / 2


def _water_level(backdrop: Backdrop) -> float:
    level = _water_band_level(backdrop)
    return backdrop.ground_y if level is None else level


class LayerRenderer:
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
    ) -> None:
        self.size = size
        self.fps = fps
        width, height = size
        self._subject = sized_subject(art, size, subject_scale)
        self._backdrop = backdrop
        ground = _GROUND if backdrop is None else (
            _water_level(backdrop) if family == "boat" else backdrop.ground_y
        )
        self._home = (
            (width - self._subject.width) // 2,
            round(height * ground) - self._subject.height,
        )
        if background is None:
            self._background = default_background(size)
        else:
            self._background = _cover(background.convert("RGB"), size)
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
        self._part_boxes = parts or {}
        self._facing = facing
        self._bird = bird and family != BIRD_WALK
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
            self._rig, self._rig_status = build_bending_rig(
                self._subject, family, masks, art.paper, facing, bird=bird
            )
        self._perch_angle = self._perching_angle() if self._bird else 0.0
        self._sprung = (0.0, 0.0)  # a vehicle's body on its springs: lift, pitch
        self._rest_sole: int | None = None
        if isinstance(self._rig, BendingRig) and self._rig.family in WALKING_RIGS:
            bounds = self._rig.walking(None, 0).getbbox()
            if bounds is not None:
                self._rest_sole = bounds[3]
        if self._facing is None and self._rig is not None:
            self._facing = self._rig.facing
        self._walks: list[tuple[int, float, Walk]] = []  # start ms, walked before, walk
        self._on_ground = False
        self._lift = 0  # pixels the subject stands higher, to leave room for a row of numbers
        self._setting: Setting | None = None
        self._after = 0.0  # share of the scene before the subject sets off
        # The walks of the staged way, in order: start ms, walked before, walk.
        self._stage_walks: list[tuple[float, float, Walk]] = []
        self._start_at: tuple[float, float] | None = None
        self._entry_end = 0.0
        self._exit_start: float | None = None
        self._entry: _Crossing | None = None
        self._exit: _Crossing | None = None
        self._start_seconds = 0.0
        self.text_scene = 0
        self.expected_drawn_text: ExpectedDrawnText | None = None
        self._pushes: tuple[tuple[Image.Image, int] | None, ...] = (None, None)
        self.hide_text = False
        self.record_text_regions = False
        self._text_ms = 0.0
        self._label_event: Event | None = None
        self._selected_labels: dict[str, str | None] = {}
        self._feet_now = 0.0  # the ground under the subject in the last pose
        self.report = RenderReport(rig=self._rig_status)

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

    # ------------------------------------------------------------- movement
    def _pose(
        self, scene: LayerScene, ms: float, limit: float, *, held_in: bool = True,
        bent: list[tuple[Bend, Source]] | None = None,
    ) -> tuple[Image.Image, int, int, tuple[int, int]]:
        """The subject layer of one instant, the corner it is pasted at and the corner of the
        drawing inside it.
        """

        rig = self._rig
        setting = self._setting
        way = None if setting is None else self._way(scene, ms)
        held = max(
            (_window(ms, e.start_ms, e.end_ms)
             for e in scene.events if e.template not in ("move", "name")),
            default=0.0,
        )
        amount = 1.0 - held
        moving = next(
            (e for e in scene.events if e.template == "move" and e.start_ms <= ms < e.end_ms), None
        )
        mix = 0.0 if moving is None else (
            _ease((ms - moving.start_ms) / _RAMP_MS) * _ease((moving.end_ms - ms) / _RAMP_MS)
        )
        seconds, unit = ms / 1000, self.size[0] / 1280
        envelope = limit
        if setting is not None:
            finish = self._last_ms(scene) if self._exit_start is None else self._exit_start
            envelope *= _ease((ms - self._entry_end) / _SETTLE_MS) * _ease((finish - ms) / _SETTLE_MS)
        dx, dy, angle = self._gesture(scene.motion, seconds, unit, amount * (1 - mix) * envelope)
        dy += self._gesture("rest", seconds, unit, held * (1 - mix) * envelope)[1]
        if moving is not None:
            across, up, turn = self._gesture(moving.motion, seconds, unit, mix * envelope)
            dx, dy, angle = dx + across, dy + up, angle + turn
        motion = moving.motion if moving is not None and moving.motion == "sway" else scene.motion
        aside = max(
            (
                _window(ms, e.start_ms + _RAMP_MS, e.end_ms - _RAMP_MS)
                for e in scene.events
                if e.template in _WITH_PICTURE
            ),
            default=0.0,
        )
        dx -= 0.14 * self.size[0] * aside * envelope  # make room for the picture
        walking: tuple[Walk, float] | None = None
        gone = 0.0
        for start, before, walk in self._walks:
            if ms >= start:
                walking = walk, (ms - start) / 1000
                gone = before + walk.body((ms - start) / 1000)
        if rig is not None and rig.facing == "left":
            gone = -gone
        dx += gone
        feet: float
        if way is None:
            centre_x = self._home[0] + self._subject.width / 2 + dx
            feet = self._home[1] - self._lift + self._subject.height
            rolled = dx
        else:
            action_ms = self._action_time(scene, ms)
            for start, _before, walk in self._stage_walks:
                if action_ms >= start:
                    walking = walk, (action_ms - start) / 1000
            centre_x = way[0] * self.size[0] + dx
            feet = way[1] * self.size[1]
            rolled = (way[0] - self._route(scene, 0)[0]) * self.size[0] + dx
        stage_action = None if setting is None else setting.stage.action
        rise = 0.0
        if limit and walking is not None and isinstance(rig, BendingRig):
            rise = self._walk_rise(rig, *walking)
            # The planted legs extend by this amount. Ground alignment then lifts the torso.
            dy = 0.0 if self._on_ground else -rise
        planted = self._on_ground and (scene.motion == "travel" or stage_action == "stay")
        if planted:
            dy = 0.0
        if self._family == "wheels" and scene.motion == "travel" and stage_action != "stay":
            # The body rides on its springs; the tyres never leave the road.
            bounce = .6 * math.sin(2 * math.pi * seconds * 1.3) + .4 * math.sin(
                2 * math.pi * seconds * 2.9 + 1.0
            )
            rock = math.sin(2 * math.pi * seconds * .9)
            surge = self._surge(scene, ms, unit)
            self._sprung = (
                unit * 2.5 * envelope * (1 + bounce) - unit * 2.0 * envelope * abs(surge),
                envelope * (.008 * rock + _SURGE_PITCH * surge),
            )
        else:
            self._sprung = (0.0, 0.0)
        if stage_action == "bob":
            if planted:
                angle += 3 * envelope * math.sin(2 * math.pi * seconds / 2.5)
            else:
                dy -= _STAGE_BOB * unit * envelope * math.sin(math.pi * seconds / 2.5) ** 2
        elif stage_action == "wag" and rig is None and not planted:
            dy -= 4 * unit * envelope * math.sin(math.pi * seconds / 2.5) ** 2
        strength = (
            amount * (1 - mix) * (scene.motion == "float")
            + mix * (moving is not None and moving.motion == "float")
        )
        if self._bird:
            if stage_action == "play":
                progress = self._action_time(scene, ms) / max(self._last_ms(scene), 1)
                strength = amount * (1 - _ease((progress - .36) / .08))
            else:
                strength += (
                    amount * (1 - mix) * (scene.motion == "hop")
                    + mix * (moving is not None and moving.motion == "hop")
                )
                strength = min(strength, amount)
        if self._bird and stage_action == "stay":
            strength = 0.0
        elif self._bird and stage_action == "land_on":
            strength *= 1 - _ease(
                (self._action_time(scene, ms) / max(self._last_ms(scene), 1) - .32) / .13
            )
        settling = (planted and stage_action == "stay" and self._family != "static"
                    and (rig is None or rig.family in WALKING_RIGS))
        if settling and isinstance(rig, BendingRig) and any(
            piece.kind == "tail" for piece in rig.pieces
        ):
            layer = rig.wagging(seconds, 0.8 * envelope, bent=bent)
        else:
            layer = self._parts(
                walking if limit else None, strength, seconds, rolled, rise,
                limit if stage_action == "wag" else envelope, bent, centre_x=centre_x,
            )
            if settling:
                lean = 9 * unit * (1 - held) * envelope * math.sin(2 * math.pi * seconds / 2.2)
                layer = self._lean(layer, lean, math.ceil(9 * unit))
            if (
                self._family == "swim" and self._facing in ("left", "right")
                and stage_action != "stay"
            ):
                # The whole body swims, also when no tail could be cut.
                clock = seconds + (self._start_seconds if setting is not None else 0.0)
                layer = undulating(
                    layer, self._facing, BODY_WAVE * self._subject.height * strength * envelope,
                    2 * math.pi * clock / TAIL_SECONDS,
                )
        perched = False
        if self._bird and stage_action == "play":
            progress = self._action_time(scene, ms) / max(self._last_ms(scene), 1)
            approach = 1 - _ease((progress - .36) / .08)
            dy = -34 * unit * approach * math.sin(math.pi * progress * 5) ** 2
            peck = _window(progress * 1000, 430, 590, 80)
            angle = (1 if self._facing == "left" else -1) * 28 * peck
            dy += 10 * unit * peck
        elif self._bird and stage_action in ("stay", "land_on"):
            landing = 1.0 if stage_action == "stay" else _ease(
                (self._action_time(scene, ms) / max(self._last_ms(scene), 1) - .32) / .13
            )
            dy *= 1 - landing
            angle *= 1 - landing
            if self._perch_margin:
                angle += self._perch_angle * landing
                perched = landing == 1
        if self._family == "person" and stage_action == "stay":
            angle = 0.0
        if self._family == "swim" and stage_action == "stay":
            dy *= .18
            angle *= .18
        if self._family == "static":
            dy = 0.0
            if stage_action == "stay":
                # A plant that stays still sways a little in the air; anything else stands.
                angle = angle * _PLANT_STAY_SWAY if self._plant else 0.0
        self._part_angle = angle if self._family in ("person", "swim", "wings") else 0.0
        wide, height = self._subject.size
        base_y = feet + dy
        centre_y = base_y - height / 2
        if self._family == "static" and motion == "sway" and abs(angle) > 1e-3:
            # A plant bends from its planted foot; it does not tip over as one stiff piece.
            layer = bowing(layer, -math.tan(math.radians(angle)) * height)
            angle = 0.0
        if abs(angle) > 1e-3:
            if motion == "sway":  # turn about the foot
                radians = math.radians(angle)
                centre_x -= math.sin(radians) * height / 2
                centre_y = base_y - math.cos(radians) * height / 2
            layer = layer.rotate(angle, resample=Image.Resampling.BICUBIC, expand=True)
        corner = (round(centre_x - wide / 2), round(centre_y - height / 2))
        x, y = round(centre_x - layer.width / 2), round(centre_y - layer.height / 2)
        box = layer.getchannel("A").getbbox() or (0, 0, layer.width, layer.height)
        if self._on_ground or perched:
            sole = box[3]
            if perched:
                ink = binary(layer.getchannel("A")).getbbox()
                sole = ink[3] if ink is not None else sole
            if (
                limit and walking is not None and self._rest_sole is not None
                and abs(angle) <= 1e-3
            ):
                # A shorter leg stays at its drawn depth when the longest leg lifts.
                sole = self._rest_sole + round(rise)
            down = round(base_y) - (y + sole)
            y += down
            corner = (corner[0], corner[1] + down)
        # Keep every pose in the safe area: a margin to each edge of the picture.
        margin = self._perch_margin if way is not None else 0
        # Leave room for a beak ring outside the silhouette on either perch side.
        side = max(margin + 18 if margin else 0, math.ceil(_SAFE * self.size[0]))
        across = _held(x + box[0], x + box[2], side, self.size[0] - side)
        down = 0
        if held_in:
            edge = max(margin, math.ceil(_SAFE * self.size[1]))
            down = _held(y + box[1], y + box[3], edge, self.size[1] - edge)
            if self._on_ground and not perched:
                down = min(down, 0)  # feet stay on the ground line; only a low pose is raised
        x, y = x + across, y + down
        corner = (corner[0] + across, corner[1] + down)
        self._feet_now = feet
        return layer, x, y, corner

    @staticmethod
    def _lean(layer: Image.Image, lean: float, margin: int) -> Image.Image:
        """Ease the upper body sideways around the planted feet when no tail can bend."""
        if abs(lean) < 1e-3:
            return layer.crop((-margin, 0, layer.width + margin, layer.height))
        feet = (layer.getbbox() or (0, 0, *layer.size))[3] - 0.5
        slope = lean / max(feet, 1.0)
        return layer.transform(
            (layer.width + 2 * margin, layer.height), Image.Transform.AFFINE,
            (1, slope, -margin - lean, 0, 1, 0), Image.Resampling.BICUBIC,
        )

    def _surge(self, scene: LayerScene, ms: float, unit: float) -> float:
        """How hard the car speeds up (positive, to the right) or brakes, -1..1, from its route."""

        def road(at: float) -> float:
            across = self._gesture(scene.motion, at / 1000, unit, 1.0)[0]
            if self._setting is None:
                return across
            return self._way(scene, at)[0] * self.size[0] + across

        step = 150.0
        ahead, now, behind = road(ms + step), road(ms), road(ms - step)
        speeding = (ahead - 2 * now + behind) / (step / 1000) ** 2
        return math.tanh(speeding / (_SURGE_REFERENCE * unit))

    def _gesture(
        self, motion: str, seconds: float, unit: float, amount: float,
    ) -> tuple[float, float, float]:
        if self._family == "person" and motion in ("travel", "sway"):
            phase = 2 * math.pi * seconds / .85
            across = 5 * unit * math.sin(phase)
            if motion == "travel" and self._setting is None:
                across += 86 * unit * _ease(seconds / 3.2)
            return across * amount, 0.0, 4.5 * amount * math.sin(phase)
        if motion == "travel" and self._family == "wheels":
            direction = -1 if self._facing == "left" else 1
            across = 0.0 if self._setting else direction * 200 * unit * _ease(seconds / 3.2)
            return across * amount, 0.0, 0.0
        if motion == "travel" and self._setting is None and (
            self._rig is None or self._rig.family not in WALKING_RIGS
        ):
            return (
                120 * unit * amount * math.sin(2 * math.pi * seconds / 6),
                -8 * unit * amount * math.sin(2 * math.pi * seconds / 1.4) ** 2,
                0.0,
            )
        if motion == "float" and self._family == "swim":
            phase = 2 * math.pi * seconds / 2.15
            across = 0.0 if self._setting else 55 * unit * math.sin(phase / 2)
            wave = amount * math.sin(phase)
            return amount * across, 15 * unit * wave, 3 * wave
        if motion == "float" and self._family == "wings":
            direction = 1 if self._facing == "left" else -1
            phase = 2 * math.pi * seconds / 1.55
            travel = -direction * 75 * unit * math.sin(seconds * math.pi / 3.8)
            across = 0.0 if self._setting else travel
            # Each stroke down lifts the body a little; the beak points where the flight goes.
            beat = 2 * wing_beat(seconds / WING_SECONDS - .08) - 1
            rise = -34 * (1 - math.cos(phase)) + 3.5 * beat
            return amount * across, unit * amount * rise, (
                -direction * 6 * amount * math.sin(phase)
            )
        if motion == "float":
            across, height = (50, 24) if self._setting is None else (0, 9)
            return (
                across * unit * amount * math.sin(2 * math.pi * seconds / 7),
                -height * unit * amount * (1 - math.cos(2 * math.pi * seconds / 3.2)),
                0.0,
            )
        if motion == "hop":
            phase = min((seconds / 1.2 % 1.0) / 0.7, 1.0)
            return 0.0, -80 * unit * amount * math.sin(math.pi * phase) ** 2, 0.0
        if motion == "sway":
            return 0.0, 0.0, 4 * amount * math.sin(2 * math.pi * seconds / 2.5)
        if motion == "spin":
            return 0.0, 0.0, -60 * seconds * amount
        if motion == "rest":
            return 0.0, -2 * unit * amount * (1 - math.cos(2 * math.pi * seconds / 3)), 0.0
        return 0.0, 0.0, 0.0

    # ------------------------------------------------------------- the stage
    @property
    def _perch_margin(self) -> int:
        if self._bird and self._setting is not None and self._setting.perch is not None:
            return math.ceil(self.size[0] * .05)
        return 0

    def _perching_angle(self) -> float:
        """Level the bird's drawn toes against the landing surface."""
        alpha = binary(self._subject.getchannel("A"))
        width, height = alpha.size
        toes = []
        for left, top, right, bottom in self._bird_foot_boxes():
            x, y = round(left * width), round(top * height)
            foot = alpha.crop((x, y, round(right * width), round(bottom * height)))
            if (bounds := foot.getbbox()) is not None:
                sole = bounds[3] - 1
                row = foot.crop((0, sole, foot.width, sole + 1)).getbbox()
                if row is not None:
                    toes.append((x + (row[0] + row[2]) / 2, y + sole))
        if len(toes) != 2:
            return 0.0
        (left_x, left_y), (right_x, right_y) = toes
        return math.degrees(math.atan2(right_y - left_y, right_x - left_x))

    def _last_ms(self, scene: LayerScene) -> float:
        return max(round(scene.duration_ms * self.fps / 1000) - 1, 0) * 1000 / self.fps

    def _level(self) -> tuple[float, float]:
        """Where the subject of this scene rests, as a share of the height, and how much lower than
        usual a close view puts it.
        """

        setting = self._setting
        assert setting is not None
        ground = setting.backdrop.ground_y
        standing = self._on_ground
        nearer = _NEARER if not standing and setting.stage.view == "close" else 0.0
        return (ground if standing else ground - _AIR), nearer

    def _way(self, scene: LayerScene, ms: float) -> tuple[float, float]:
        """The subject's horizontal position and baseline, including the room for labels."""

        if self._family == "boat":
            start = self._entry_end
            end = self._exit_start if self._exit_start is not None else self._last_ms(scene)
            ms = self._last_ms(scene) * min(max((ms - start) / max(end - start, 1), 0), 1)
        else:
            ms = self._action_time(scene, ms)
        x, base = self._route(scene, ms)
        if (self._stage_walks and self._setting is not None
                and self._setting.stage.action != "play"):
            setting = self._setting
            assert setting is not None
            direction = -1 if setting.mirrored else 1
            gone = 0.0
            for start, before, walk in self._stage_walks:
                if ms >= start:
                    gone = before + walk.body((ms - start) / 1000)
            x = self._route(scene, 0)[0] + direction * gone / self.size[0]
        return x, base

    def _spoken_share(self, ms: float) -> float:
        """How much of its way the subject has gone when the words tell when it travels: it goes
        while a travel verb is spoken, faster for a faster verb, and stands in between.
        """

        setting = self._setting
        assert setting is not None
        whole = gone = 0.0
        for start, end, pace in setting.travel:
            weight = PACES[pace][0] * (end - start)
            whole += weight
            gone += weight * _ease((ms - start) / max(end - start, 1))
        return gone / whole if whole else 0.0

    def _spoken_reach(self, scene: LayerScene) -> float:
        """The share of the staged way that the spoken travel covers at its pace. A way to a
        thing is gone in full.
        """

        setting = self._setting
        assert setting is not None
        if setting.stage.action != "cross":
            return 1.0
        full = abs(self._path(scene, self._last_ms(scene))[0] - self._path(scene, 0)[0])
        told = sum(PACES[pace][0] * (end - start) / 1000 for start, end, pace in setting.travel)
        return min(1.0, told / full) if full > 1e-6 else 1.0

    def _spoken_time(self, scene: LayerScene, ms: float) -> float:
        """The moment of the staged way at which the subject is where the words have taken it."""

        last = self._last_ms(scene)
        first, end = self._path(scene, 0)[0], self._path(scene, last)[0]
        if abs(end - first) < 1e-6:
            return 0.0
        share = self._spoken_share(ms) * self._spoken_reach(scene)
        low, high = 0.0, last
        for _ in range(18):
            middle = (low + high) / 2
            if (self._path(scene, middle)[0] - first) / (end - first) < share:
                low = middle
            else:
                high = middle
        return (low + high) / 2

    def _action_time(self, scene: LayerScene, ms: float) -> float:
        if not self._entry_end:
            return ms
        ms = max(ms, self._entry_end)
        last = self._last_ms(scene)
        end = self._exit_start
        # The final scene catches up before its closing beat, which keeps its original timing.
        if end is None:
            end = max((self._entry_end + last) / 2, last - _SETTLE_MS)
            return ms if ms >= end else end * (ms - self._entry_end) / (end - self._entry_end)
        return last * (ms - self._entry_end) / max(end - self._entry_end, 1.0)

    def _route(self, scene: LayerScene, ms: float) -> tuple[float, float]:
        """The staged path, starting where the preceding scene left the drawing."""
        setting = self._setting
        assert setting is not None
        if self._family == "boat":
            direction = -1 if setting.mirrored else 1
            margin = self._subject.width / (2 * self.size[0]) + _SAFE
            travel = (.10 if setting.stage.action in
                      ("stay", "cross", "enter", "leave", "go_to") else 0.0)
            first = .5 - direction * travel / 2
            last = .5 + direction * travel / 2
            first, last = self._beside_things(scene, first, last, self._water_y)
            share = _ease(ms / max(self._last_ms(scene), 1))
            return min(max(first + (last - first) * share, margin), 1 - margin), self._water_y
        start_x, start_base = self._path(scene, 0)
        last_ms = self._last_ms(scene)
        if setting.travel:
            x, base = self._path(scene, self._spoken_time(scene, ms))
            end_x, _ = self._path(scene, self._spoken_time(scene, last_ms))
        else:
            x, base = self._path(scene, ms)
            end_x, _ = self._path(scene, last_ms)
        span = end_x - start_x
        share = min(max((x - start_x) / span, 0.0), 1.0) if abs(span) > 1e-6 else 0.0
        half_width = self._subject.width / (2 * self.size[0])
        margin = half_width + _SAFE
        rig = self._rig
        if isinstance(rig, BendingRig) and rig.short_legged_bird and scene.motion == "travel":
            margin += rig.waddle_side_room / self.size[0]
        first = min(max(start_x, margin), 1 - margin)
        last = min(max(end_x, margin), 1 - margin)
        first, last = self._beside_things(scene, first, last, start_base)
        if self._start_at is not None:
            first, previous_base = self._start_at
            settle: float = _CROSSING_MS
            if self._perch_margin:
                settle = min(settle, max(1, self._last_ms(scene) * .45))
            base += (previous_base - start_base) * (1 - _ease(ms / settle))
        return first + (last - first) * share, base

    def _beside_things(
        self, scene: LayerScene, first: float, last: float, base: float,
    ) -> tuple[float, float]:
        """The ends of the way, moved so that the subject stands beside the things of the scene
        with a clear gap and never over one. A thing it plays with or lands on is its to touch.
        """

        setting = self._setting
        assert setting is not None
        width, height = self.size
        touched = setting.stage.goal if setting.stage.action in ("play", "land_on") else None
        half = self._subject.width / (2 * width) + _PROP_GAP
        feet = base * height
        head = feet - self._subject.height - self._bob(scene)
        moved = setting.shift(1.0)
        walls: list[tuple[float, float]] = []  # where the middle of the subject cannot be
        for thing in setting.things:
            bounds = thing.picture.getchannel("A").getbbox()
            if (bounds is None or thing.name == touched or thing.anchored
                    or thing.name in ("puddle", "fallen_leaves", "dry_branch")
                    or (thing.name == "seaweed" and setting.stage.action == "go_to")):
                continue
            top, bottom = thing.corner[1] + bounds[1], thing.corner[1] + bounds[3]
            if bottom <= head or top >= feet:
                continue  # it hangs above the subject, or lies below it
            left, right = thing.corner[0] + bounds[0], thing.corner[0] + bounds[2]
            left, right = min(left, left + moved), max(right, right + moved)
            walls.append((left / width - half, right / width + half))
        if not walls:
            return first, last
        safe = self._subject.width / (2 * width) + _SAFE
        rooms: list[tuple[float, float]] = []
        low = safe
        for left, right in sorted(walls):
            if left > low:
                rooms.append((low, left))
            low = max(low, right)
        if low < 1 - safe:
            rooms.append((low, 1 - safe))
        if not rooms:
            return first, last  # the picture has no free place this wide
        ahead, behind = max(first, last), min(first, last)

        def shared(room: tuple[float, float]) -> tuple[float, float]:
            reach = min(room[1], ahead) - max(room[0], behind)
            away = max(room[0] - first, first - room[1], 0.0)
            return reach, -away

        room = max(rooms, key=shared)
        return min(max(first, room[0]), room[1]), min(max(last, room[0]), room[1])

    def _path(self, scene: LayerScene, ms: float) -> tuple[float, float]:
        setting = self._setting
        assert setting is not None
        if setting.stage.action == "play" and setting.things:
            toy = next((item for item in setting.things if item.name == setting.stage.goal), None)
            if toy is not None:
                direction = -1 if setting.mirrored else 1
                centre = toy.corner[0] + toy.picture.width / 2
                alpha = self._subject.getchannel("A")
                feet = alpha.crop(
                    (0, round(alpha.height * 0.7), alpha.width, alpha.height)
                ).getbbox()
                front = (feet[0] if setting.mirrored else feet[2]) if feet else alpha.width / 2
                foot_offset = front - alpha.width / 2
                if self._bird:
                    foot_offset = direction * alpha.width * .43
                contact = centre - direction * toy.picture.width / 2 - foot_offset + direction * 3
                start = self.size[0] * (0.60 if setting.mirrored else 0.40)
                progress = ms / max(self._last_ms(scene), 1.0)
                x = start + (contact - start) * _ease(progress / 0.45)
                if not self._bird:
                    x += direction * self.size[0] * 0.045 * _ease((progress - 0.50) / 0.38)
                return x / self.size[0], setting.backdrop.ground_y
        if self._bird and setting.stage.action == "land_on" and setting.perch is not None:
            progress = _ease(ms / max(self._last_ms(scene) * .45, 1))
            target, foot = setting.perch
            foot = max(foot, (self._subject.height + 4) / self.size[1])
            start = .80 if setting.mirrored else .20
            return start + (target - start) * progress, foot - .10 * (1 - progress)
        x, base, depth = move_at(
            setting.stage.action,
            ms / max(self._last_ms(scene), 1.0),
            grounded=self._on_ground,
            ground=setting.backdrop.ground_y,
            goal=setting.goal,
            after=self._after,
            near=setting.painted,
        )
        if self._on_ground:
            base = setting.backdrop.ground_y
        else:
            base += self._level()[1] * min(max((depth - 0.3) / 0.7, 0.0), 1.0)
        height = self.size[1]
        tall = self._subject.height + (0 if self._lift else self._bob(scene))
        lift = self._lift
        if self._on_ground and (self._entry_end or self._exit_start is not None):
            lift = 0
        base = max(base - lift / height, tall / height + _HEADROOM)
        return (1 - x if setting.mirrored else x), base

    def _bob(self, scene: LayerScene) -> float:
        """The room above the subject that its own movement uses."""

        is_bob = self._setting is not None and self._setting.stage.action == "bob"
        staged_bob = _STAGE_BOB if is_bob else 0
        return (_BOB.get(scene.motion, 4) + staged_bob) * self.size[0] / 1280

    def _taught_first(self, scene: LayerScene) -> LayerScene:
        """In a scene that takes the subject away, what is taught comes before it sets off."""

        taught = [event for event in scene.events if event.template in _TAUGHT]
        if not taught or self._setting is None or self._setting.stage.action not in SETS_OFF:
            return scene
        if self._setting.travel:
            return scene  # the words say when it goes: it sets off from afar as they are spoken
        travel_ms = min(2_000, scene.duration_ms * (1 - _SET_OFF_AT))
        latest = scene.duration_ms - travel_ms
        taught_until = max(event.end_ms for event in taught)
        set_off = min(latest, max(_SET_OFF_AT * scene.duration_ms, taught_until))
        self._after = set_off / scene.duration_ms
        return scene

    def _walk_rise(self, rig: BendingRig, walk: Walk, seconds: float) -> float:
        height = _WALK_BOB * self.size[1] / 720
        if rig.family == BIRD_WALK:
            height = min(height, 0.05 * rig.leg_length)
            if rig.short_legged_bird:
                height = min(6.0 * self.size[1] / 360, 0.30 * rig.leg_length)
        return height * walk.rise(seconds)

    def _bird_crossing_walk(
        self, rig: Rig | BendingRig, distance: float, seconds: float,
    ) -> Walk | None:
        """Fit a fixed crossing only when both feet can plant at the rendered speed."""

        if distance <= 0 or seconds <= 0:
            return None
        walk = plan_crossing(
            distance=distance, duration=seconds, legs=2, leg_length=rig.leg_length,
        )
        reach = math.tan(SWING) * rig.leg_length
        for steps in walk.steps:
            for step in steps:
                if step.end > step.start and (step.lands - step.lifts) * self.fps < 1:
                    return None
                if max(abs(step.start - walk.body(step.lifts)),
                       abs(step.end - walk.body(step.lands))) > reach:
                    return None
        return walk

    def _plan_stage_walk(self, scene: LayerScene) -> list[tuple[float, float, Walk]]:
        """Steps for the part of the scene in which a subject with legs goes across."""

        rig = self._rig
        setting = self._setting
        if rig is None or rig.family not in WALKING_RIGS or setting is None:
            return []
        first, ground = self._route(scene, 0)
        end, level = self._route(scene, self._last_ms(scene))
        direction = -1 if setting.mirrored else 1
        distance = direction * (end - first) * self.size[0]
        if setting.stage.action in ("stay", "bob", "wag") or distance <= 0:
            return []
        if setting.travel:
            return self._plan_spoken_walks(distance)
        wait = _SETTLE_MS if abs(ground - level) > 0.005 else 0
        start = max(self._action_time(scene, self._after * scene.duration_ms), wait)
        last = self._last_ms(scene)
        stop = last if self._exit_start is None else self._action_time(scene, self._exit_start)
        if setting.stage.action == "enter":
            stop = min(stop, max(3_600, 0.78 * last))
        walk = plan_walk(
            distance=distance, duration=(stop - start) / 1000,
            legs=rig.leg_count, leg_length=rig.leg_length,
            step_seconds=_BIRD_STEP_SECONDS if rig.family == BIRD_WALK else _STAGE_STEP_SECONDS,
        )
        if rig.family == BIRD_WALK:
            return [] if walk is None else [(start, 0.0, walk)]
        obstacle = any(thing.name in ("puddle", "fallen_leaves", "dry_branch", "seaweed")
                       for thing in setting.things)
        if (obstacle and (walk is None or walk.distance < distance - 1)
                and distance >= 2 and rig.leg_length > 0):
            walk = plan_crossing(
                distance=distance, duration=(stop - start) / 1000,
                legs=rig.leg_count, leg_length=rig.leg_length,
            )
        return [] if walk is None else [(start, 0.0, walk)]

    def _plan_spoken_walks(self, distance: float) -> list[tuple[float, float, Walk]]:
        """A walk for each stretch of the scene in which the words say the subject travels. Its
        steps are as long as the pace asks; a way too long for such steps is gone in quicker ones.
        """

        rig = self._rig
        setting = self._setting
        assert rig is not None and setting is not None
        whole = sum(PACES[pace][0] * (end - start) for start, end, pace in setting.travel)
        walks: list[tuple[float, float, Walk]] = []
        walked = 0.0
        for start, end, pace in setting.travel:
            way = distance * PACES[pace][0] * (end - start) / whole
            seconds = (end - start) / 1000
            walk = plan_walk(
                distance=way, duration=seconds, legs=rig.leg_count, leg_length=rig.leg_length,
                step_seconds=PACES[pace][1],
            )
            if rig.family == BIRD_WALK:
                fixed = self._bird_crossing_walk(rig, way, seconds)
                if fixed is not None:
                    walk = fixed
                elif walk is None:
                    walk = self._bird_crossing_walk(
                        rig, min(way, rig.leg_length * seconds * .6), seconds,
                    )
            elif (walk is None or walk.distance < way - 1) and way >= 2 and rig.leg_length > 0:
                walk = plan_crossing(
                    distance=way, duration=seconds, legs=rig.leg_count,
                    leg_length=rig.leg_length,
                )
            if walk is not None:
                walks.append((float(start), walked, walk))
                walked += walk.distance
        return walks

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

        rig = self._rig
        if rig is None:
            return self._subject
        if rig.family in WALKING_RIGS:
            if isinstance(rig, BendingRig):
                if (
                    not walking and self._setting is not None and self._setting.stage.action == "wag"
                ):
                    return rig.wagging(seconds, envelope, bent=bent)
                if walking:
                    walk, step_seconds = walking
                    starting = _ease(step_seconds / 0.65)
                    stopping = _ease((step_seconds - walk.moving_seconds) / 0.45)
                    wag = 0.65 * starting + 0.25 * stopping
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
            step = 0.0 if action in ("stay", "wave") else envelope
            wave = envelope if action in (None, "wave") else 0.0
            return rig.person_motion(seconds, step, wave, bent=bent)
        strength *= envelope
        if rig.family == "swim" and self._setting is not None:
            seconds += self._start_seconds
            strength = 0.45 + 0.55 * strength
        if isinstance(rig, BendingRig):
            return rig.waving(seconds, strength, bent=bent)
        return rig.waving(seconds, strength)

    def _plan_walks(self, scene: LayerScene) -> list[tuple[int, float, Walk]]:
        """A walk for each movement over the ground, as far as there is room ahead."""

        rig = self._rig
        if rig is None or rig.family not in WALKING_RIGS:
            return []
        left = self._home[0]
        room = left if rig.facing == "left" else self.size[0] - left - self._subject.width
        room -= self.size[0] * (_SAFE + 0.04)  # a stretched leg stays in the safe area too
        walks: list[tuple[int, float, Walk]] = []
        walked = 0.0
        for event in scene.events:
            if event.template != "move" or event.motion != "travel":
                continue
            walk = plan_walk(
                distance=room - walked,
                duration=(event.end_ms - event.start_ms) / 1000,
                legs=rig.leg_count,
                leg_length=rig.leg_length,
                step_seconds=_BIRD_STEP_SECONDS if rig.family == BIRD_WALK else STEP_SECONDS,
            )
            if walk is not None:
                walks.append((event.start_ms, walked, walk))
                walked += walk.distance
        return walks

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
        self._setting, self._after, self._lift = setting, 0.0, 0
        if self._family == "boat" and setting is not None:
            self._water_y = _water_level(setting.backdrop)
        self._spots: dict[tuple[int, str], tuple[int, float, int]] = {}  # a label's places
        self._on_ground = self._standing(scene)
        if setting is not None:
            scene = self._taught_first(scene)
        events = []
        for event in scene.events:
            if self._leg_count(event) and event.count and len(event.boxes) != event.count:
                event = replace(event, boxes=self._find_legs(event.count))
            if self._leg_count(event) and event.boxes:
                event = replace(event, boxes=tuple(sorted(event.boxes, key=lambda box: box[0] + box[2])))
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
        self._lift = self._room_for_numbers(scene)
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
            yield self._frame(scene, ms, self.report.motion_scale)

    def last_frame(
        self, scene: LayerScene, setting: Setting | None = None, *, start_ms: int = 0,
        enter: bool = False, leave: bool = False,
    ) -> Image.Image:
        """The picture a scene ends on, without drawing the ones before it (FEAT-101)."""

        scene, count = self._ready(scene, setting, start_ms=start_ms, enter=enter, leave=leave)
        return self._frame(scene, (count - 1) * 1000 / self.fps, self.report.motion_scale)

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
        scene = self._prepare_motion(scene, setting, start_at)
        return self._way(scene, self._last_ms(scene))

    def _crossing_window(
        self, scene: LayerScene, count: int, enter: bool, leave: bool,
    ) -> LayerScene:
        self._entry_end, self._exit_start = 0.0, None
        if not (enter or leave):
            return scene

        # Keep at least one second per visual fact when the scene has room for it.
        facts = [event for event in scene.events if event.template not in ("name", "move")]
        sides = int(enter) + int(leave)
        minimum = max(1, len(facts) * self.fps)
        if count - minimum < sides * self.fps:
            return scene
        available = (count - 1) // sides
        with_facts = (count - minimum) // sides
        budget = min(round(_CROSSING_MS * self.fps / 1000), available, max(2, with_facts))
        if budget < 1:
            return scene
        tick = 1000 / self.fps
        first = budget * 1000 / self.fps if enter else 0.0
        stop = (count - 1 - (budget if leave else 0)) * 1000 / self.fps
        self._entry_end = first
        self._exit_start = stop if leave else None

        # The still anchor at either end of the teaching interval can also show a fact.
        lower = math.ceil(first - 1e-6)
        upper = min(scene.duration_ms, math.ceil(stop + tick - 1e-6))
        hold = min(_COUNT_HOLD_MS, (upper - lower) // max(len(facts), 1))
        events = []
        for index, event in enumerate(facts):
            remaining = len(facts) - index - 1
            length = min(max(hold, event.end_ms - event.start_ms),
                         upper - lower - remaining * hold)
            start = min(max(lower, event.start_ms), upper - length - remaining * hold)
            end = start + length
            spoken = event.spoken_end_ms
            if spoken is not None and start != event.start_ms:
                spoken = min(end, max(spoken, start + length - hold))
            events.append(replace(event, start_ms=start, end_ms=end, spoken_end_ms=spoken))
            lower = end
        events.extend(event for event in scene.events if event.template in ("name", "move"))
        return replace(scene, events=tuple(events))

    def _crossing(
        self, scene: LayerScene, start: float, end: float, *, enter: bool, limit: float,
    ) -> _Crossing | None:
        seam = end if enter else start
        layer, x, _y, _corner = self._pose(scene, seam, limit)
        anchor = x + layer.width / 2
        setting = self._setting
        assert setting is not None
        facing = self._facing
        leftward = facing == "left" if facing in ("left", "right") else setting.mirrored
        direction = -1 if leftward else 1
        rig = self._rig
        edge = 0 if (direction > 0) == enter else self.size[0]
        # Measure the pose at the cut, excluding the transparent padding of the rig.
        cut_ms = start if enter else end
        cut_layer = self._parts(None, 0.0, cut_ms / 1000, 0.0, 0.0, 0.0, None)
        cut_box = cut_layer.getbbox() or (0, 0, cut_layer.width, cut_layer.height)
        left, _top, right, _bottom = cut_box
        if rig is not None and rig.family == "wheels":
            left, right = 0, cut_layer.width  # the wheels can turn past the resting silhouette
        edge_pixel = right if edge == 0 else left
        outside = edge + cut_layer.width / 2 - edge_pixel + (-1 if edge == 0 else 1)
        first, last = (outside, anchor) if enter else (anchor, outside)
        walk = None if rig is None or rig.family != "legs" else plan_crossing(
            distance=abs(last - first), duration=(end - start) / 1000,
            legs=rig.leg_count, leg_length=rig.leg_length,
        )
        if rig is not None and rig.family == BIRD_WALK:
            walk = self._bird_crossing_walk(rig, abs(last - first), (end - start) / 1000)
        return _Crossing(start, end, first, last, self._feet_now, walk)

    def _crossing_pose(
        self, crossing: _Crossing, ms: float,
    ) -> tuple[Image.Image, int, int, tuple[int, int]]:
        walk = crossing.walk
        elapsed = (ms - crossing.start) / 1000
        share = _ease((ms - crossing.start) / (crossing.end - crossing.start))
        distance = crossing.target - crossing.x
        dx = distance * share if walk is None else math.copysign(walk.body(elapsed), distance)
        centre_x = crossing.x + dx
        rig = self._rig
        rise, planted_sole = 0.0, None
        if walk is not None and isinstance(rig, BendingRig) and rig.family == BIRD_WALK:
            rise = self._walk_rise(rig, walk, elapsed)
            if self._rest_sole is not None:
                planted_sole = self._rest_sole + round(rise)
        if self._family == "person" and isinstance(self._rig, BendingRig):
            layer = self._rig.person_motion(ms / 1000, math.sin(math.pi * share), 0.0)
        else:
            airborne = min(1.0, 5 * share, 5 * (1 - share)) if self._bird else 0.0
            layer = self._parts(
                None if walk is None else (walk, elapsed),
                airborne, ms / 1000, dx, rise, float(self._bird), None, centre_x=centre_x,
            )
        if self._family == "boat":
            angle = 2 * math.sin(ms / 600) * math.sin(math.pi * share)
            layer = layer.rotate(angle, resample=Image.Resampling.BICUBIC, expand=True)
        box = layer.getbbox() or (0, 0, layer.width, layer.height)
        self._feet_now = crossing.feet
        sole = box[3] if planted_sole is None else planted_sole
        if self._family == "boat":
            y = round(crossing.feet) - box[3] + round(2 * math.sin(ms / 500))
        else:
            y = round(crossing.feet) - sole if self._on_ground else round(
                crossing.feet - (self._subject.height + layer.height) / 2
            )
        x = round(centre_x - layer.width / 2)
        return layer, x, y, (x, y)

    def _ready(
        self, scene: LayerScene, setting: Setting | None, *, start_ms: int = 0,
        enter: bool = False, leave: bool = False,
        start_at: tuple[float, float] | None = None,
    ) -> tuple[LayerScene, int]:
        self._start_seconds = start_ms / 1000
        count = round(scene.duration_ms * self.fps / 1000)
        self._entry = self._exit = None
        if setting is None or (self._bird and setting.perch is not None):
            enter = leave = False
        scene = self._crossing_window(
            scene, count, enter or self._pushes[0] is not None,
            leave or self._pushes[1] is not None,
        )
        push_ticks = max(1, round(0.45 * self.fps))
        if not enter and self._pushes[0] is not None and self._entry_end:
            self._entry_end = min(self._entry_end, push_ticks * 1000 / self.fps)
        if not leave and self._pushes[1] is not None and self._exit_start is not None:
            self._exit_start = max(self._exit_start, (count - 1 - push_ticks) * 1000 / self.fps)
        scene = self._prepare_motion(scene, setting, start_at)
        walked = sum(walk.distance for _start, _before, walk in self._walks)
        if self._stage_walks:
            walked = sum(walk.distance for _start, _before, walk in self._stage_walks)
        rotating = any(motion in ("spin", "sway") for motion in (
            scene.motion, *(event.motion for event in scene.events if event.template == "move")
        ))
        # The staged path reserves headroom and the pose clamps to the frame.
        # Rotation can exceed that envelope, so check it (and the unstaged path).
        limit = self._motion_limit(scene, count) if setting is None or rotating else 1.0
        if enter and self._entry_end:
            self._entry = self._crossing(scene, 0, self._entry_end, enter=True, limit=limit)
        if leave and self._exit_start is not None:
            self._exit = self._crossing(
                scene, self._exit_start, self._last_ms(scene), enter=False, limit=limit,
            )
        self._selected_labels = {}
        self.report = RenderReport(
            motion_scale=limit,
            rig=self._rig_status,
            walked_px=walked,
        )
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

    # ------------------------------------------------------------- numbers
    def _leg_count(self, event: Event) -> bool:
        return (
            self._on_ground and event.template == "count"
            and concept_of_part(event.label) == "leg"
        )

    def _find_legs(self, count: int) -> tuple[Box, ...]:
        """Recover distinct feet from the lower silhouette when the reader supplied no boxes."""
        if count not in self._leg_boxes:
            width, height = self._subject.size
            solid = self._subject.getchannel("A").point(lambda value: 255 if value >= 128 else 0)
            boxes: tuple[Box, ...] = ()
            levels: tuple[float, ...] = (0.62, 0.66, 0.70, 0.74, 0.78)
            if self._bird:
                levels += (0.82, 0.86, 0.90)
            max_width = (0.23 if self._bird else 0.19) * width
            for share in levels:
                y = round(share * height)
                feet = solid.crop((0, y, width, height))
                found = sorted(
                    box for part in pieces_of(feet, 0.15)
                    if (box := part.getbbox()) is not None
                    and box[1] <= 1 and box[3] + y >= 0.83 * height
                    and box[2] - box[0] < max_width
                )
                if len(found) == count:
                    boxes = tuple(
                        (left / width, y / height, right / width, (bottom + y) / height)
                        for left, _, right, bottom in found
                    )
                    break
            self._leg_boxes[count] = boxes
        return self._leg_boxes[count]

    def _bird_foot_boxes(self) -> tuple[Box, ...]:
        if isinstance(self._rig, BendingRig):
            wide, tall = self._subject.size
            boxes = tuple(
                (x / wide, y / tall, (x + piece.image.width) / wide,
                 (y + piece.image.height) / tall)
                for piece in self._rig.pieces if piece.kind == "leg" for x, y in (piece.origin,)
            )
            if len(boxes) == 2:
                return tuple(sorted(boxes))
        supplied = tuple(self._part_boxes.get("chân", ()))
        return self._find_legs(2) or (tuple(sorted(supplied)) if len(supplied) == 2 else ())

    def _leg_timing(self, event: Event) -> tuple[float, float]:
        """Time of the final badge and the end of the one-second hold."""
        start, end = event.start_ms, event.end_ms
        fade = min(_LEG_FADE_MS, max(0.0, end - start - _COUNT_HOLD_MS) / 2)
        window = end - start
        hold = (_COUNT_HOLD_MS if window >= _COUNT_HOLD_MS + _LEG_STEP_MS
                else min(window / 3, 200))
        last = min(start + (event.count - 1) * _LEG_STEP_MS, end - hold - fade)
        if event.spoken_end_ms is not None:
            last = min(last, event.spoken_end_ms - 1000 / self.fps)
        last = max(start, last)
        return last, last + hold

    def _leg_opacity(self, event: Event, ms: float) -> float:
        _last, hold_until = self._leg_timing(event)
        fade = min(_LEG_FADE_MS, event.end_ms - hold_until)
        return 1.0 if ms <= hold_until else _ease(1 - (ms - hold_until) / max(fade, 1))

    def _leg_badges(
        self, picture: Image.Image, event: Event, ms: float, shown: Rect, corner: tuple[int, int],
        bent: Sequence[tuple[Bend, Source]],
    ) -> None:
        opacity = self._leg_opacity(event, ms)
        if opacity == 0 or self.hide_text:
            return
        numbered = self._numbered(event, ms)
        overlay = Image.new("RGBA", picture.size)
        draw = ImageDraw.Draw(overlay)
        width, height = self.size
        unit = height / 720
        feet = [
            self._foot_point(box, corner, self._part_source(box, event.label, bent))
            for box in event.boxes
        ]
        spacing = min((abs(a[0] - b[0]) for a, b in zip(feet, feet[1:], strict=False)),
                      default=width)
        gap = max(2, round(4 * unit))
        radius = max(1, min(round(20 * unit), (spacing - gap) / 2,
                            (height * _BADGE_FLOOR - max(y for _, y in feet) - gap) / 2))
        self.report.number_radius = radius
        size = max(1, round(radius * 1.4))
        if size not in self._part_fonts:
            self._part_fonts[size] = story_label_font(self._font_path, size)
        side = max(1, self._perch_margin + 1)
        places = [
            (min(max(x, radius + side), width - radius - side),
             min(max(foot_y for _, foot_y in feet) + gap + radius,
                 height * _BADGE_FLOOR - radius))
            for x, y in feet
        ]
        for number, (x, y) in enumerate(places[:numbered], 1):
            self._text_ellipse(
                draw, (x - radius, y - radius, x + radius, y + radius),
                fill="white", width=max(1, round(2 * unit)),
            )
            self._draw_number(draw, (x, y), number, self._part_fonts[size], _INK)
            self.report.number_places[number] = (x, y)
            self.report.number_points[number] = feet[number - 1]
            if number not in self.report.numbers_shown:
                self.report.numbers_shown.append(number)

        size = max(10, round(32 * unit))
        if size not in self._part_fonts:
            self._part_fonts[size] = story_label_font(self._font_path, size)
        font = self._part_fonts[size]
        label = self._part_text(event.label)
        box = font.getbbox(label or event.label)
        pad = max(3, round(5 * unit))
        w, h = box[2] - box[0] + 2 * pad, box[3] - box[1] + 2 * pad
        # Leave room for the complete badge row so the tag stays put as numbers appear.
        left = min(shown[0], min(x for x, _ in places) - radius)
        right = max(shown[2], max(x for x, _ in places) + radius)
        level = min(y for _, y in feet) - h + gap
        if right + pad + w <= width:
            x = right + pad
        elif left >= pad + w:
            x = left - pad - w
        else:
            x = (left + right - w) / 2
            level = min(shown[1], min(y for _, y in places) - radius) - h - pad
        if level >= 0 and label is not None:
            free = self._inside_picture((x, level, x + w, level + h))
            self._draw_pill(draw, label, label, free, font, box, pad)
        picture.paste(overlay, (0, 0), overlay.getchannel("A").point(
            lambda value: round(value * opacity)
        ))

    def _foot_point(
        self, box: Box, corner: tuple[int, int], source: Source | None,
    ) -> tuple[float, float]:
        width, height = self._subject.size
        left, top, right, bottom = (round(value * side) for value, side in
                                    zip(box, (width, height, width, height), strict=True))
        sole = self._subject.crop((left, top, right, bottom)).getchannel("A")
        bounds = sole.point(lambda value: 255 if value >= 128 else 0).getbbox()
        if bounds:
            toe = sole.crop((0, max(0, bounds[3] - 3), sole.width, bounds[3])).getbbox()
            if toe:
                return self._part_point(
                    (left + (toe[0] + toe[2]) / 2) / width, (top + bounds[3]) / height,
                    corner, source,
                )
        return self._part_point((box[0] + box[2]) / 2, box[3], corner, source)

    def _number_sizes(self) -> tuple[float, float]:
        """The radius of a number and the gap around it."""

        radius = max(11.0, self.size[1] * 0.044)
        return radius, radius * 0.3

    def _numbers_below(self, boxes: Sequence[Box]) -> bool:
        return sum((box[1] + box[3]) / 2 for box in boxes) / len(boxes) >= _ABOVE

    def _room_for_numbers(self, scene: LayerScene) -> int:
        """How far the subject is raised so that a row of numbers fits under it all scene."""

        radius, gap = self._number_sizes()
        if self._setting is None:
            base, top = self._home[1] + self._subject.height, self._home[1]
        else:
            base = sum(self._level()) * self.size[1]
            top = math.floor(base - self._subject.height)
        wanted = 0.0
        for event in scene.events:
            if (
                event.template == "count"
                and not self._leg_count(event)
                and event.boxes
                and self._side_of(event.boxes) is None  # a column beside needs no room under
                and self._numbers_below(event.boxes)
            ):
                wanted = max(wanted, base + 2 * (radius + gap) - self.size[1] * _LABEL_FLOOR)
        return max(0, min(math.ceil(wanted), top))

    def _number_row(
        self, parts: Sequence[Rect], boxes: Sequence[Box], shown: Rect
    ) -> list[tuple[float, float]]:
        """A place for every piece's number, in one row beside the drawing, in the pieces' order."""

        width, height = self.size
        radius, gap = self._number_sizes()
        under = shown[3] + gap + radius
        over = shown[1] - gap - radius
        fits_under = under + radius <= height * _LABEL_FLOOR + 1
        margin = self._perch_margin
        fits_over = over - radius >= margin
        if self._numbers_below(boxes):
            level = under if fits_under else over if fits_over else None
        else:
            level = over if fits_over else under if fits_under else None
        if level is None:  # no room on either side: kept in the frame, over the drawing
            level = min(max(under, radius + margin), height * _LABEL_FLOOR - radius)
        step = 2 * radius + gap
        across: list[float] = []
        for left, _top, right, _bottom in parts:
            wanted = max((left + right) / 2, radius + margin)
            across.append(wanted if not across else max(wanted, across[-1] + step))
        limit = width - radius - margin - bool(margin)
        for index in range(len(across) - 1, -1, -1):  # back inside the frame, keeping the order
            across[index] = min(across[index], limit)
            limit = across[index] - step
        return [(x, level) for x in across]

    def _side_of(self, boxes: Sequence[Box]) -> str | None:
        """``left`` or ``right`` when the pieces lie one over another at that side of the drawing,
        where a row of numbers under them would put two numbers on one piece.
        """

        if not stacked(boxes):
            return None
        middle = sum(box[0] + box[2] for box in boxes) / (2 * len(boxes))
        return "left" if middle < _SIDE else "right" if middle > 1 - _SIDE else None

    def _number_column(
        self, parts: Sequence[Rect], side: str, shown: Rect
    ) -> list[tuple[float, float]] | None:
        """A place for every piece's number beside the drawing, about level with its piece;
        ``None`` when that side has no room.
        """

        width, height = self.size
        radius, gap = self._number_sizes()
        x = shown[0] - gap - radius if side == "left" else shown[2] + gap + radius
        step = 2 * radius + gap
        floor = height * _LABEL_FLOOR - radius
        margin = self._perch_margin
        top = radius + margin
        if not top <= x <= width - top - bool(margin) or top + step * (len(parts) - 1) > floor:
            return None
        order = sorted(range(len(parts)), key=lambda index: parts[index][1] + parts[index][3])
        wanted = [(parts[index][1] + parts[index][3]) / 2 for index in order]
        levels = [wanted[0]]
        for level in wanted[1:]:
            levels.append(max(level, levels[-1] + step))
        # Spread about the middle of the pieces, then kept inside the frame.
        lift = (sum(levels) - sum(wanted)) / len(levels)
        lift = max(min(lift, levels[0] - top), levels[-1] - floor)
        places = [(x, 0.0)] * len(parts)
        for index, level in zip(order, levels, strict=True):
            places[index] = (x, level - lift)
        return places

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
        family = None if self._rig is None else self._rig.family
        return grounded(scene.motion, family, place)

    def _shadow(self, picture: Image.Image, shown: Rect, opacity: float) -> None:
        """A soft patch on the ground under the subject, smaller the higher it is."""

        level = self._feet_now
        tall = max(shown[3] - shown[1], 1.0)
        near = 1 - 0.45 * min(max(level - shown[3], 0.0) / (0.4 * tall), 1.0)
        across = (shown[2] - shown[0]) * 0.56 * near
        down = max(5.0, self.size[1] * 0.022) * near
        middle = (shown[0] + shown[2]) / 2
        left, top = math.floor(middle - across) - 8, math.floor(level - down) - 8
        patch = Image.new("L", (math.ceil(2 * across) + 16, math.ceil(2 * down) + 16), 0)
        ImageDraw.Draw(patch).ellipse(
            (8, 8, patch.width - 8, patch.height - 8), fill=round(80 * near * opacity)
        )
        patch = patch.filter(ImageFilter.GaussianBlur(3))
        picture.paste((30, 40, 30), (left, top, left + patch.width, top + patch.height), patch)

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

    def _frame(self, scene: LayerScene, ms: float, limit: float) -> Image.Image:
        self._text_ms = ms
        setting = self._setting
        progress = ms / scene.duration_ms
        if setting is not None and setting.travel:
            progress = self._spoken_share(ms)  # the picture goes along only while the subject does
        if setting is not None:
            picture = setting.behind(ms / 1000, progress)
        elif self._backdrop is None:
            picture = self._background.copy()
        else:
            picture = self._backdrop.at(ms / 1000)
        push, share = self._push_at(scene, ms)
        if self._plant and push is not None and share > 0:
            # Dissolve the backdrop under the rooted subject at the scene boundary.
            picture = Image.blend(picture, push[0], share) if push is self._pushes[1] else (
                Image.blend(push[0], picture, 1 - share)
            )
        held = max((_window(ms, e.start_ms, e.end_ms) for e in scene.events), default=0.0)
        effect = "rain" if setting is not None and setting.rain else scene.effect
        if setting is None or not setting.painted or effect not in _DECORATION:
            draw_effect(ImageDraw.Draw(picture), effect, ms / 1000, self.size, 1.0 - 0.65 * held)
        crossing = self._entry if ms < self._entry_end else None
        if self._exit is not None and ms > self._exit.start:
            crossing = self._exit
        if setting is not None:
            along = setting.shift(progress)
            sky_order = {"cloud": 0, "rainbow": 1, "raindrops": 3}
            for thing in sorted(setting.things, key=lambda item: sky_order.get(item.name, 2)):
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
                    if thing.name == "flower" and setting.stage.action in ("stay", "wag", "wave"):
                        angle = 4 * math.sin(2 * math.pi * ms / 2200)
                        prop = prop.rotate(
                            angle, Image.Resampling.BICUBIC, center=(prop.width / 2, prop.height),
                        )
                    if thing.name == "cloud":
                        direction = -1 if setting.mirrored else 1
                        distance = round(direction * prop.width * min(max(progress, 0), 1))
                        at = (at[0] + distance, at[1])
                    if thing.name == "seaweed" and self._family == "boat":
                        boat, bx, by, _ = (self._pose(scene, ms, limit) if crossing is None
                                           else self._crossing_pose(crossing, ms))
                        if (at[0] < bx + boat.width and at[0] + prop.width > bx
                                and at[1] < by + boat.height and at[1] + prop.height > by):
                            continue
                    if thing.name not in ("cloud", "rainbow", "raindrops", "perch_branch"):
                        shadow = Image.new("RGBA", picture.size)
                        bottom = at[1] + prop.height
                        water_prop = thing.name == "seaweed"
                        alpha = 24 if water_prop else 48
                        radius = max(2, round(prop.height * .025))
                        ImageDraw.Draw(shadow).ellipse(
                            (at[0] + prop.width * .12, bottom - radius,
                             at[0] + prop.width * .88, bottom + radius),
                            fill=(30, 45, 48, alpha),
                        )
                        shadow = shadow.filter(ImageFilter.GaussianBlur(max(1, radius / 2)))
                        picture.paste(shadow, (0, 0), shadow)
                    picture.paste(prop, at, prop)
        active = [] if crossing else [
            event for event in scene.events if event.start_ms <= ms < event.end_ms
        ]
        draw = ImageDraw.Draw(picture)
        bent: list[tuple[Bend, Source]] = []
        layer, x, y, corner = (
            self._pose(scene, ms, limit, bent=bent if active else None)
            if crossing is None else self._crossing_pose(crossing, ms)
        )
        box = layer.getchannel("A").getbbox() or (0, 0, layer.width, layer.height)
        shown: Rect = (x + box[0], y + box[1], x + box[2], y + box[3])
        for event in active:
            self._behind(picture, event, ms, shown, corner, bent, layer, (x, y))
        opacity = _ease(ms / _REVEAL_MS) if scene.reveal else 1.0
        if opacity < 1.0:
            layer = _faded(layer, opacity)
        if self._on_ground and opacity > 0 and shown[0] < self.size[0] and shown[2] > 0:
            self._shadow(picture, shown, opacity)
        picture.paste(layer, (x, y), layer)
        if self._on_ground:
            if setting is not None:
                front = setting.front(progress)
                if front is not None:
                    strip, at = front
                    picture.paste(strip, at, strip)
            elif self._backdrop is not None and self._backdrop.front is not None:
                front_layer = self._backdrop.front
                picture.paste(front_layer, (0, 0), front_layer)
        for event in active:
            self._picture(picture, event, ms)
        # Composite the moving scene before drawing text, which stays screen-fixed.
        if push is not None and not self._plant:
            neighbour, direction = push
            entering = push is self._pushes[0]
            offset = round(direction * self.size[0] * share * (-1 if entering else 1))
            pushed = Image.new(picture.mode, self.size)
            pushed.paste(picture, (offset, 0))
            neighbour_x = offset + direction * self.size[0] * (1 if entering else -1)
            pushed.paste(neighbour, (neighbour_x, 0))
            picture = pushed
        draw = ImageDraw.Draw(picture)
        self._shown_picture = picture
        if active:
            silhouette = layer.getchannel("A")
            for event in active:
                self._label_event = event
                if self._leg_count(event) and event.boxes:
                    self._leg_badges(picture, event, ms, shown, corner, bent)
                else:
                    self._explain(
                        draw, scene, event, ms, shown, corner, bent, silhouette, (x, y),
                    )
        self._label_event = None
        if crossing is None and scene.invitation and scene.invitation[0] <= ms < scene.invitation[1]:
            self._label(draw, INVITATION_TEXT, shown, shown)
        report = self.report
        report.frames += 1
        report.subject_boxes.append(
            (round(shown[0]), round(shown[1]), round(shown[2]), round(shown[3]))
        )
        if shown[0] < 0 or shown[1] < 0 or shown[2] > self.size[0] or shown[3] > self.size[1]:
            report.outside_frame += 1
        return picture

    def _push_at(
        self, scene: LayerScene, ms: float,
    ) -> tuple[tuple[Image.Image, int] | None, float]:
        if self._pushes[0] is not None and self._entry_end and ms <= self._entry_end:
            return self._pushes[0], 1 - _ease(0.5 + 0.5 * ms / self._entry_end)
        if self._pushes[1] is not None and self._exit_start is not None and ms >= self._exit_start:
            duration = max(1, self._last_ms(scene) - self._exit_start)
            return self._pushes[1], _ease(0.5 * (ms - self._exit_start) / duration)
        return None, 0.0

    # ------------------------------------------------------------- templates
    def _part_source(
        self, box: Box, label: str, bent: Sequence[tuple[Bend, Source]],
    ) -> Source | None:
        """Find the warp of the piece corresponding to a teaching box in the original drawing."""

        posed = self._part_piece(box, label, bent)
        return None if posed is None else posed[1]

    def _near_piece(
        self, piece: Bend, source: Source, corner: tuple[int, int],
        window: tuple[int, int, int, int], pad: int,
    ) -> Image.Image | None:
        """Over ``window`` of the frame: white where the posed ``piece`` or its close surroundings
        are, black over the rest of the drawing. Read on a coarse grid through the piece's warp.
        """

        if self._part_angle:
            return None
        key = id(piece)
        if key not in self._piece_surroundings:
            alpha = piece.image.split()[-1].point(lambda value: 255 if value else 0)
            grown = Image.new("L", (alpha.width + 4 * pad, alpha.height + 4 * pad), 0)
            grown.paste(alpha, (2 * pad, 2 * pad))
            self._piece_surroundings[key] = grown.filter(ImageFilter.MaxFilter(2 * (pad // 2) + 1))
        grown = self._piece_surroundings[key]
        pixels = grown.load()
        wide, tall = window[2] - window[0], window[3] - window[1]
        if wide <= 0 or tall <= 0:
            return None
        grid = 4
        columns, rows = wide // grid + 2, tall // grid + 2
        coarse = Image.new("L", (columns, rows), 0)
        marks = coarse.load()
        left, top = piece.origin[0] - 2 * pad, piece.origin[1] - 2 * pad
        for row in range(rows):
            for column in range(columns):
                u, v = source(
                    window[0] + column * grid - corner[0], window[1] + row * grid - corner[1],
                )
                at = (round(u - left), round(v - top))
                if 0 <= at[0] < grown.width and 0 <= at[1] < grown.height and pixels[at]:
                    marks[column, row] = 255
        fine = coarse.resize((columns * grid, rows * grid), Image.Resampling.BILINEAR)
        return fine.crop((grid // 2, grid // 2, grid // 2 + wide, grid // 2 + tall))

    def _part_piece(
        self, box: Box, label: str, bent: Sequence[tuple[Bend, Source]],
    ) -> tuple[Bend, Source] | None:
        """The bent piece corresponding to a teaching box in the original drawing, and its warp."""

        concept = concept_of_part(label)
        width, height = self._subject.size
        left, top, right, bottom = (
            box[0] * width, box[1] * height, box[2] * width, box[3] * height,
        )
        for piece, source in bent:
            if piece.kind != concept:
                continue
            x, y = piece.origin
            shared = max(0.0, min(right, x + piece.image.width) - max(left, x)) * max(
                0.0, min(bottom, y + piece.image.height) - max(top, y)
            )
            if shared > 0.5 * (right - left) * (bottom - top):
                return piece, source
        return None

    def _part_point(
        self, x: float, y: float, corner: tuple[int, int], source: Source | None,
    ) -> tuple[float, float]:
        width, height = self._subject.size
        u, v = x * width, y * height
        x, y = u, v
        if source is not None:
            # The image warp maps back to the drawing. Invert at the anchor using the same warp.
            for _ in range(8):
                sx, sy = source(x, y)
                x, y = x + u - sx, y + v - sy
        if self._part_angle:
            angle = math.radians(self._part_angle)
            dx, dy = x - width / 2, y - height / 2
            x = width / 2 + math.cos(angle) * dx + math.sin(angle) * dy
            y = height / 2 - math.sin(angle) * dx + math.cos(angle) * dy
        return corner[0] + x, corner[1] + y

    def _face_landmark(self, name: str) -> tuple[float, float]:
        """Use a visible pink nose in the head, otherwise a point inside the head."""
        if name in self._face_points:
            return self._face_points[name]
        width, height = self._subject.size
        heads = self._part_boxes.get("đầu", ())
        if heads:
            left, top, right, bottom = max(heads, key=lambda b: (b[2]-b[0]) * (b[3]-b[1]))
        elif self._facing == "right":
            left, top, right, bottom = .5, 0., 1., .65
        else:
            left, top, right, bottom = 0., 0., .5 if self._facing == "left" else 1., .65
        area = (int(left * width), int(top * height), max(1, int(right * width)),
                max(1, int(bottom * height)))
        pixels = self._subject.load()
        pink = []
        opaque = []
        for y in range(area[1], min(height, area[3])):
            for x in range(area[0], min(width, area[2])):
                r, g, b, a = pixels[x, y]
                if a >= 128:
                    opaque.append((x, y))
                    if name == "mũi" and r > 130 and r > g * 1.3 and b > g * 1.2 and b > 65:
                        pink.append((x, y))
        if len(pink) >= 4:
            self._face_has_pink = True
            point = (sum(x for x, _ in pink) / len(pink) / width,
                     sum(y for _, y in pink) / len(pink) / height)
        else:
            target = ((left + right) * width / 2, (top + bottom) * height / 2)
            if not opaque:
                opaque = [(x, y) for y in range(height) for x in range(width)
                          if pixels[x, y][3] >= 128]
            x, y = min(opaque, key=lambda p: (p[0] - target[0]) ** 2 + (p[1] - target[1]) ** 2) if opaque else target
            point = x / width, y / height
        self._face_points[name] = point
        return point

    def _part_rect(self, box: Box, corner: tuple[int, int], source: Source | None) -> Rect:
        left, top, right, bottom = box
        points = [
            self._part_point(x, y, corner, source)
            for x in (left, (left + right) / 2, right)
            for y in (top, (top + bottom) / 2, bottom)
        ]
        xs, ys = zip(*points, strict=True)
        return min(xs), min(ys), max(xs), max(ys)

    def _glow(self, box: Box) -> tuple[Image.Image, int]:
        """A soft halo around the drawn pixels of one part, and its margin."""

        if box not in self._glows:
            width, height = self._subject.size
            crop = (
                round(box[0] * width),
                round(box[1] * height),
                round(box[2] * width),
                round(box[3] * height),
            )
            pad = max(8, self.size[1] // 40)
            alpha = self._subject.getchannel("A").crop(crop)
            mask = Image.new("L", (alpha.width + 2 * pad, alpha.height + 2 * pad), 0)
            if alpha.getbbox() is None:
                ImageDraw.Draw(mask).ellipse(
                    (pad, pad, pad + alpha.width, pad + alpha.height), fill=255
                )
            else:
                mask.paste(alpha, (pad, pad))
            around = Image.new("L", mask.size, 0)
            around.paste(self._subject.getchannel("A"), (pad - crop[0], pad - crop[1]))
            mask = _ring(mask, pad, around)
            halo = Image.new("RGBA", mask.size, (*_YELLOW, 0))
            halo.putalpha(mask)
            self._glows[box] = (halo, pad)
        return self._glows[box]

    def _numbered(self, event: Event, ms: float) -> int:
        """Finish the count within speech and leave the total visible."""
        if not event.count or ms < event.start_ms:
            return 0
        if self._leg_count(event) and event.boxes:
            last, _hold_until = self._leg_timing(event)
            if ms >= last:
                return event.count
            step = (last - event.start_ms) / (event.count - 1)
            return min(event.count, int((ms - event.start_ms) / step) + 1)
        tick = 1000 / self.fps
        window = event.end_ms - event.start_ms
        hold = _COUNT_HOLD_MS if window >= _COUNT_HOLD_MS else min(tick * 2, window / 3)
        full_at = min(event.end_ms - hold, event.start_ms + (event.count - 1) * _COUNT_STEP_MS)
        if event.spoken_end_ms is not None:
            full_at = min(full_at, event.spoken_end_ms - tick)
        if event.count == 1 or ms >= full_at:
            return event.count
        step = (full_at - event.start_ms) / (event.count - 1)
        return min(event.count, int((ms - event.start_ms) / step) + 1)

    def _behind(
        self, picture: Image.Image, event: Event, ms: float, shown: Rect,
        corner: tuple[int, int], bent: Sequence[tuple[Bend, Source]],
        layer: Image.Image, origin: tuple[int, int],
    ) -> None:
        if event.template in ("part", "count"):
            if self._bird and _landmark(event.label) == "leg" and event.template == "part":
                return
            if (
                self._setting is not None and event.template == "part"
                and _landmark(event.label) == "body"
            ):
                return
            boxes = event.boxes
            if event.template == "count":
                boxes = boxes[max(self._numbered(event, ms) - 1, 0) : self._numbered(event, ms)]
            # Soft, never the flat colour: a thin part must not read as painted yellow.
            strength = _GLOW_STRENGTH * (0.8 + 0.2 * math.sin(2 * math.pi * ms / 800))
            if self._leg_count(event) and event.boxes:
                last, _hold_until = self._leg_timing(event)
                if ms >= last + _LEG_STEP_MS:
                    return
                strength *= self._leg_opacity(event, ms)
            for box in boxes:
                posed = self._part_piece(box, event.label, bent)
                source = None if posed is None else posed[1]
                left, top, right, bottom = self._part_rect(box, corner, source)
                halo, pad = self._glow(box)
                if posed is not None:
                    # Trace the posed pixels. Resizing the rest halo can show a second tail.
                    x, y = origin
                    window = (
                        round(left) - pad, round(top) - pad,
                        round(right) + pad, round(bottom) + pad,
                    )
                    alpha = layer.getchannel("A").crop(
                        (window[0] - x, window[1] - y, window[2] - x, window[3] - y)
                    )
                    alpha = _ring(alpha, pad)
                    near = self._near_piece(posed[0], posed[1], corner, window, pad)
                    if near is not None:  # the glow follows the part, not the body beside it
                        alpha = ImageChops.multiply(alpha, near)
                    alpha = alpha.point(lambda value, s=strength: round(value * s))
                else:
                    alpha = halo.getchannel("A").point(lambda value, s=strength: round(value * s))
                at = (round(left) - pad, round(top) - pad)
                picture.paste(_YELLOW, (*at, at[0] + alpha.width, at[1] + alpha.height), alpha)
        elif event.template == "move":
            draw = ImageDraw.Draw(picture)
            unit = self.size[1] / 720
            mirrored = self._setting is not None and self._setting.mirrored
            for index in range(3):
                age = (ms / 600 + index / 3) % 1.0
                away = 8 * unit + 46 * unit * age
                near = shown[2] + away if mirrored else shown[0] - away
                far = near + 40 * unit if mirrored else near - 40 * unit
                level = shown[1] + (shown[3] - shown[1]) * (0.35 + 0.2 * index)
                shade = round(120 + 100 * age)
                draw.line(
                    (min(near, far), level, max(near, far), level),
                    fill=(shade, shade, shade + 20),
                    width=max(1, round(5 * unit)),
                )

    def _picture(self, picture: Image.Image, event: Event, ms: float) -> None:
        shown = self._pictures.get(event.template) if event.template in _WITH_PICTURE else None
        if shown is None:
            return
        arrived = _ease((ms - event.start_ms) / 600)
        width, height = self.size
        left = round(width - arrived * (width * 0.20 + shown.width / 2))
        picture.paste(shown, (left, round(height * 0.50 - shown.height / 2)), shown)

    def _explain(
        self,
        draw: ImageDraw.ImageDraw,
        scene: LayerScene,
        event: Event,
        ms: float,
        shown: Rect,
        corner: tuple[int, int],
        bent: Sequence[tuple[Bend, Source]],
        silhouette: Image.Image,
        origin: tuple[int, int],
    ) -> None:
        sources = [self._part_source(box, event.label, bent) for box in event.boxes]
        if (
            self._bird and event.template == "part"
            and _landmark(event.label) == "leg" and event.boxes
        ):
            feet = tuple(
                self._foot_point(box, corner, source)
                for box, source in zip(event.boxes, sources, strict=True)
            )
            middle = (sum(x for x, _ in feet) / len(feet), min(y for _, y in feet) - 4)
            self._label_landmark(
                draw, event.label, 0, middle, silhouette, origin, subject=shown, targets=feet,
            )
            marker = max(3, round(self.size[1] / 110))
            for x, y in feet:
                self._text_ellipse(
                    draw, (x - marker, y - marker, x + marker, y + marker),
                    fill="white", width=max(1, marker // 2),
                )
            return
        parts = [
            self._part_rect(box, corner, source)
            for box, source in zip(event.boxes, sources, strict=True)
        ]
        taught = shown
        stroke = max(2, self.size[1] // 120)
        if parts:
            taught = (
                min(p[0] for p in parts),
                min(p[1] for p in parts),
                max(p[2] for p in parts),
                max(p[3] for p in parts),
            )
        grown = _ease((ms - event.start_ms) / 600)
        if parts and taught[3] > self.size[1] * _PART_FLOOR + 1:
            self.report.taught_under_captions += 1
        landmark = _landmark(event.label)
        nearby = self._setting is not None and landmark in _PART_LANDMARKS
        ringing = ms - event.start_ms < _RING_MS
        ring: Rect | None = None
        at = (0, 0)
        band: Image.Image | None = None
        visible_band: Image.Image | None = None
        if event.template == "part" and parts and not nearby:
            left, top, right, bottom = taught  # one ring around all the strokes of the part
            reach_x, reach_y = max((right - left) * 0.72, 18.0), max((bottom - top) * 0.72, 18.0)
            x, y = (left + right) / 2, (top + bottom) / 2
            margin = self._perch_margin
            if margin:
                edge_x, edge_y = self.size[0] - margin - 1, self.size[1] - margin - 1
                x = min(max(x, margin + 1), edge_x - 1)
                y = min(max(y, margin + 1), edge_y - 1)
                reach_x = min(reach_x, x - margin, edge_x - x)
                reach_y = min(reach_y, y - margin, edge_y - y)
            ring = (x - reach_x, y - reach_y, x + reach_x, y + reach_y)
            if ringing or self._plant:
                # The ring goes round behind the drawing: where it meets a stroke of the child's,
                # the stroke stays as it was drawn.
                at = (math.floor(ring[0]) - stroke, math.floor(ring[1]) - stroke)
                band_size = (
                    math.ceil(ring[2]) + stroke - at[0], math.ceil(ring[3]) + stroke - at[1],
                )
                arc = (
                    (ring[0] - at[0], ring[1] - at[1], ring[2] - at[0], ring[3] - at[1]),
                    -90,
                )
                opaque = silhouette.point(lambda value: 255 if value else 0)
                offset = (origin[0] - at[0], origin[1] - at[1])
                if ringing:
                    visible_band = Image.new("L", band_size, 0)
                    ImageDraw.Draw(visible_band).arc(
                        *arc, -90 + 360 * grown, fill=255, width=stroke,
                    )
                    visible_band.paste(0, offset, opaque)
                    draw.bitmap(at, visible_band, fill=_ORANGE)
                    self.report.rings += 1
                if self._plant:
                    # Use the complete outline to keep the pill still while the arc grows.
                    band = visible_band if grown == 1 else None
                    if band is None:
                        band = Image.new("L", band_size, 0)
                        ImageDraw.Draw(band).arc(*arc, 270, fill=255, width=stroke)
                        band.paste(0, offset, opaque)
        elif event.template == "count" and parts:
            radius = self._number_sizes()[0]
            subject = shown
            side = self._side_of(event.boxes)
            places = self._number_column(parts, side, subject) if side else None
            if places is None:
                side, places = None, self._number_row(parts, event.boxes, subject)
            self.report.number_radius = radius
            for number, ((x, y), (_left, top, _right, bottom)) in enumerate(
                zip(places[: self._numbered(event, ms)], parts, strict=False), start=1
            ):
                if subject[1] - radius < y < subject[3] + radius and (
                    subject[0] - radius < x < subject[2] + radius
                ):
                    self.report.numbers_over_subject += 1
                self.report.number_places[number] = (x, y)
                if side is None:
                    edge = bottom if y > bottom else top
                    start = (x, y - radius if y > edge else y + radius)
                    box = event.boxes[number - 1]
                    end = self._part_point(
                        (box[0] + box[2]) / 2, box[3] if y > bottom else box[1],
                        corner, sources[number - 1],
                    )
                else:
                    across_at, down_at = self._tip(event.boxes[number - 1], side)
                    end = self._part_point(
                        across_at, down_at, corner,
                        sources[number - 1],
                    )
                    start = (x + radius if side == "left" else x - radius, y)
                end = (end[0], min(end[1], self.size[1] * _LABEL_FLOOR))
                self.report.number_points[number] = end
                self._leader(
                    draw, (*start, *end), max(1, self.size[1] // 240), (silhouette, origin),
                )
                self._text_ellipse(
                    draw, (x - radius, y - radius, x + radius, y + radius),
                    fill=(255, 255, 255), width=stroke,
                )
                self._draw_number(draw, (x, y), number, self._number_font, _ORANGE)
                if number not in self.report.numbers_shown:
                    self.report.numbers_shown.append(number)
            across = [x for x, _y in places]
            levels = [y for _x, y in places]
            taught = (  # the label keeps off the numbers too
                min(taught[0], min(across) - radius),
                min(taught[1], min(levels) - radius),
                max(taught[2], max(across) + radius),
                max(taught[3], max(levels) + radius),
            )
        # The spoken subject name is already captioned; keep labels for taught parts.
        if event.template == "name":
            return
        if nearby and (event.template == "part" or (event.template == "count" and not parts)):
            if landmark == "m\u0169i":
                u, v = self._face_landmark(landmark)
                if self._face_has_pink or not parts:
                    x, y = self._part_point(u, v, corner, None)
                else:
                    x, y = (taught[0] + taught[2]) / 2, (taught[1] + taught[3]) / 2
            elif parts:
                x, y = (taught[0] + taught[2]) / 2, (taught[1] + taught[3]) / 2
            else:
                u, v = self._face_landmark(landmark) if landmark == "mũi" else _PART_LANDMARKS[landmark]
                if landmark != "mũi" and self._facing == "right":
                    u = 1 - u
                elif landmark != "mũi" and self._facing not in ("left", "right") and landmark in ("body", "tai"):
                    u = 0.5
                x, y = self._part_point(u, v, corner, None)
            numbered = self._numbered(event, ms)
            for number in range(1, numbered + 1):
                if number not in self.report.numbers_shown:
                    self.report.numbers_shown.append(number)
            self._label_landmark(
                draw, event.label, numbered, (x, y), silhouette, origin,
                above=shown[1] if landmark == "tai" else None, subject=shown,
            )
            return
        unlocated = event.template in _TAUGHT and not parts
        count = event.count if unlocated else 0
        numbered = self._numbered(event, ms) if count else 0
        for number in range(1, numbered + 1):
            if number not in self.report.numbers_shown:
                self.report.numbers_shown.append(number)
        if unlocated:
            self._part_pill(
                draw, event.label, shown, corner, count, numbered, silhouette, origin,
            )
            return
        if self._plant and ring is not None and band is not None:
            self._plant_part_pill(
                draw, event.label, ring, band, at, silhouette, origin, visible_band,
            )
            return
        spot = None if self._setting is None else self._spot(scene, event, ms)
        self._label(
            draw, event.label, taught, shown,
            joined=event.template != "count", spot=spot, reserve=ring,
            drawn=(silhouette, origin),
        )

    def _plant_part_pill(
        self, draw: ImageDraw.ImageDraw, text: str, ring: Rect, band: Image.Image,
        at: tuple[int, int], silhouette: Image.Image, origin: tuple[int, int],
        visible_band: Image.Image | None,
    ) -> None:
        selected = self._part_text(text)
        if selected is None:
            return
        box, w, h = self._pill(selected)
        width, height = self.size
        pad = height * 0.022
        margin = self._perch_margin
        ox, oy = origin
        ax, ay = at
        middle_x = (ring[0] + ring[2]) / 2
        middle_y = (ring[1] + ring[3]) / 2
        levels = range(max(margin, ay), min(round(height * _LABEL_FLOOR), ay + band.height))
        for y in sorted(levels, key=lambda row: abs(row - middle_y)):
            ring_row = band.crop((0, y - ay, band.width, y - ay + 1)).getbbox()
            if ring_row is None:
                continue
            top = min(max(y - h / 2, margin), height * _LABEL_FLOOR - h)
            bottom = top + h
            first_row, last_row = math.floor(top), math.ceil(bottom) + 1
            ring_at_label = band.crop((0, first_row - ay, band.width, last_row - ay)).getbbox()
            if ring_at_label is None:
                continue
            plant_at_label = silhouette.crop((
                0, first_row - oy, silhouette.width, last_row - oy,
            )).getbbox()
            plant_at_line = silhouette.crop((0, y - oy, silhouette.width, y - oy + 1)).getbbox()
            left_edge, right_edge = ax + ring_at_label[0], ax + ring_at_label[2]
            if plant_at_label is not None:
                left_edge = min(left_edge, ox + plant_at_label[0])
                right_edge = max(right_edge, ox + plant_at_label[2])
            options = []
            for side, start, end, direction in (
                (2, left_edge - pad, ax + ring_row[0], -1),
                (1, right_edge + pad, ax + ring_row[2] - 1, 1),
            ):
                left = start - w if direction < 0 else start
                if left < margin or left + w > width - margin - bool(margin):
                    continue
                if (end - middle_x) * direction <= 0 or not 0 <= end < width:
                    continue
                if plant_at_line is not None:
                    edge = ox + plant_at_line[0 if direction < 0 else 2]
                    if (end - edge) * direction < 0:
                        continue
                options.append((abs(start - end), side, left, start, end))
            if options:
                _, side, left, start, end = min(options)
                if visible_band is not None and visible_band.getpixel((end - ax, y - ay)):
                    self._leader(
                        draw, ((start, y), (end, y)), max(1, height // 240), (silhouette, origin),
                    )
                self.report.label_spots.append(side)
                self._draw_pill(
                    draw, text, selected, (left, top, left + w, bottom), self._font, box, pad,
                )
                return

    def _leader(
        self, draw: ImageDraw.ImageDraw, xy: tuple, width: int,
        drawn: tuple[Image.Image, tuple[int, int]] | None,
    ) -> None:
        """The line from a tag to what it names. It passes behind the drawing: where it meets a
        pixel the child drew, that pixel stays as it was, so no part is ever painted over.
        """

        if self.hide_text:
            return
        if self.record_text_regions:
            flat = [
                value for item in xy for value in (item if isinstance(item, tuple) else (item,))
            ]
            x, y, end_x, end_y = flat
            count = max(1, math.ceil(max(abs(end_x - x), abs(end_y - y)) / 8))
            reach = width + 1
            for index in range(count):
                a, b = index / count, (index + 1) / count
                xa, xb = x + (end_x - x) * a, x + (end_x - x) * b
                ya, yb = y + (end_y - y) * a, y + (end_y - y) * b
                self._mask_text((
                    min(xa, xb) - reach, min(ya, yb) - reach,
                    max(xa, xb) + reach, max(ya, yb) + reach,
                ))
        picture = self._shown_picture
        if drawn is None or picture is None:
            draw.line(xy, fill=_ORANGE, width=width)
            return
        flat = [value for item in xy for value in (item if isinstance(item, tuple) else (item,))]
        reach = width + 2
        box = (
            max(math.floor(min(flat[0], flat[2])) - reach, 0),
            max(math.floor(min(flat[1], flat[3])) - reach, 0),
            min(math.ceil(max(flat[0], flat[2])) + reach, picture.width),
            min(math.ceil(max(flat[1], flat[3])) + reach, picture.height),
        )
        if box[0] >= box[2] or box[1] >= box[3]:
            draw.line(xy, fill=_ORANGE, width=width)
            return
        before = picture.crop(box)
        draw.line(xy, fill=_ORANGE, width=width)
        silhouette, origin = drawn
        kept = Image.new("L", before.size, 0)
        kept.paste(
            silhouette.point(lambda value: 255 if value else 0),
            (origin[0] - box[0], origin[1] - box[1]),
        )
        picture.paste(before, box[:2], kept)

    def _label_landmark(
        self, draw: ImageDraw.ImageDraw, text: str, numbered: int,
        point: tuple[float, float], silhouette: Image.Image, origin: tuple[int, int],
        *, above: float | None = None, subject: Rect | None = None,
        targets: Sequence[tuple[float, float]] = (),
    ) -> None:
        """Place a small tag near its landmark in the nearest clear patch of the drawing."""
        x, y = point
        unit = self.size[1] / 720
        size = max(10, round(32 * unit))
        font = self._part_fonts.get(size)
        if font is None:
            font = self._part_fonts[size] = story_label_font(self._font_path, size)
        selected = self._part_text(text)
        if selected is None:
            return
        label = _count_label(selected, numbered)
        box = font.getbbox(label)
        pad = max(3, round(7 * unit))
        w, h = box[2] - box[0] + 2 * pad, box[3] - box[1] + 2 * pad
        options = []
        for distance in range(12, max(self.size), 12):
            gap = distance * unit
            for left, top in (
                (x - w / 2, y - gap - h), (x - w / 4, y - gap - h),
                (x - 3 * w / 4, y - gap - h), (x - w / 2, y + gap),
                (x - gap - w, y - h / 2), (x + gap, y - h / 2),
            ):
                rect = self._inside_picture((left, top, left + w, top + h))
                start = (min(max(x, rect[0]), rect[2]), min(max(y, rect[1]), rect[3]))
                length = math.dist(start, point)
                if length < 0.5:
                    continue
                ox, oy = origin
                crop = (round(rect[0] - ox), round(rect[1] - oy),
                        round(rect[2] - ox), round(rect[3] - oy))
                covered = 0.0
                if (
                    crop[2] >= 0 and crop[0] < silhouette.width
                    and crop[3] >= 0 and crop[1] < silhouette.height
                ):
                    covered = sum(silhouette.crop(crop).histogram()[128:]) / (w * h)
                # A tag on the head can read as a head label even with the correct leader.
                below = above is not None and rect[3] > above + 1
                overlaps = subject is not None and (rect[0] < subject[2] and rect[2] > subject[0]
                                                    and rect[1] < subject[3] and rect[3] > subject[1])
                options.append(((overlaps, below, covered, length), rect, start))
            if any(not score[0] and not score[1] and score[2] == 0 for score, _, _ in options):
                break
        if not options:
            return
        _, free, start = min(options, key=lambda option: option[0])
        for target in targets or (point,):
            self._leader(draw, (start, target), max(1, round(2 * unit)), (silhouette, origin))
        self._draw_pill(draw, text, label, free, font, box, pad)

    def _part_pill(
        self, draw: ImageDraw.ImageDraw, text: str, subject: Rect, corner: tuple[int, int],
        count: int, numbered: int,
        silhouette: Image.Image | None = None, origin: tuple[int, int] = (0, 0),
    ) -> None:
        left, top = corner
        wide, tall = self._subject.size
        right = left + wide
        # A moving tail must not pull an estimated landmark on the head along with it.
        front = self._facing in ("left", "right")
        across, down = {"tai": (0.18, 0.05), "mũi": (0.07, 0.33)}.get(text, (0.5, 0.0))
        if not front:
            across = 0.5
        elif self._facing == "right":
            across = 1 - across
        x, y = left + across * wide, top + down * tall
        y = min(y, self.size[1] * _LABEL_FLOOR)

        size = max(14, round(self.size[1] * 0.065))
        font = self._part_fonts.get(size)
        if font is None:
            font = self._part_fonts[size] = story_label_font(self._font_path, size)
        pad = size * 0.4
        selected = self._part_text(text)
        if selected is None:
            return
        box = font.getbbox(_count_label(selected, count))
        w, h = box[2] - box[0] + 2 * pad, box[3] - box[1] + 2 * pad

        above = self._inside_picture((x - w / 2, top - h - pad, x + w / 2, top - pad))
        free, spot = above, 0
        if concept_of_part(text) == "leg":
            y = min(subject[1] + 0.81 * (subject[3] - subject[1]), self.size[1] * _LABEL_FLOOR)
            on_right = self.size[0] - subject[2] >= subject[0]
            side_x = subject[2] + pad if on_right else subject[0] - pad - w
            free = self._inside_picture((side_x, y - h / 2, side_x + w, y + h / 2))
            spot = 1 if on_right else 2
        elif text == "mũi" and front:
            side_x = left - pad - w if self._facing == "left" else right + pad
            side = self._inside_picture((side_x, y - h / 2, side_x + w, y + h / 2))
            if not _overlaps(side, subject) or _overlaps(above, subject):
                free, spot = side, 2 if self._facing == "left" else 1

        start = (min(max(x, free[0]), free[2]), min(max(y, free[1]), free[3]))
        if concept_of_part(text) != "leg":
            self._leader(
                draw, (start, (x, y)), max(1, self.size[1] // 240),
                None if silhouette is None else (silhouette, origin),
            )
        self.report.label_spots.append(spot)
        self.report.label_over_subject += _overlaps(free, subject)
        self.report.label_over_taught += free[0] < x < free[2] and free[1] < y < free[3]
        self._draw_pill(draw, text, _count_label(selected, numbered), free, font, box, pad)

    def _pill(self, text: str) -> tuple[tuple[float, float, float, float], float, float]:
        """The text's box, and the width and height of the pill around it."""

        pad = self.size[1] * 0.022
        box = self._font.getbbox(text)
        return box, box[2] - box[0] + 2 * pad, box[3] - box[1] + 2 * pad

    def _places(self, w: float, h: float, taught: Rect, subject: Rect) -> list[Rect]:
        """Where a label may stand, the nearest to what it names first."""

        width, height = self.size
        pad = height * 0.022
        middle = (taught[0] + taught[2]) / 2
        level = (taught[1] + taught[3] - h) / 2
        floor = height * _LABEL_FLOOR
        places = (
            (middle - w / 2, min(subject[1], taught[1]) - h - pad),
            (max(subject[2], taught[2]) + pad, level),
            (min(subject[0], taught[0]) - w - pad, level),
            (middle - w / 2, taught[1] - h - pad),
            (taught[2] + pad, level),
            (taught[0] - w - pad, level),
            (width / 2 - w / 2, pad),
            (pad, pad),
            (width - w - pad, pad),
            (pad, floor - h),
            (width - w - pad, floor - h),
            (middle - w / 2, max(subject[3], taught[3]) + pad),
        )
        return [(x, y, x + w, y + h) for x, y in places]

    def _inside_picture(self, rect: Rect) -> Rect:
        """``rect`` pushed into the picture, above the captions."""

        width, height = self.size
        w, h = rect[2] - rect[0], rect[3] - rect[1]
        margin = self._perch_margin
        x = min(max(rect[0], margin), width - w - margin - bool(margin))
        y = min(max(rect[1], margin), height * _LABEL_FLOOR - h)
        return (x, y, x + w, y + h)

    def _spot(self, scene: LayerScene, event: Event, ms: float) -> int:
        """Where an event's label stands at an instant: one place for the whole event when one
        stays off the subject all its way, else one move to a second place. It depends on the scene
        alone, so a single frame drawn later shows the same.
        """

        key = (event.start_ms, event.label)
        if key not in self._spots:
            self._spots[key] = self._planned_spots(scene, event)
        first, moved_at, second = self._spots[key]
        return first if ms < moved_at else second

    def _planned_spots(self, scene: LayerScene, event: Event) -> tuple[int, float, int]:
        """The first place, when the label moves, and the place it moves to. Places beside the
        subject come first, even with one move; a far corner only when none of them stays free.
        """

        covered = self._covered(scene, event)
        totals = [sum(row) for row in covered]
        anywhere = range(len(covered))

        def when(split: int) -> float:
            share = (split - 0.5) / (_SPOT_SAMPLES - 1)
            return event.start_ms + (event.end_ms - event.start_ms) * share

        for group in (_BESIDE, anywhere):
            free = next((place for place in group if totals[place] == 0), None)
            if free is not None:
                return free, when(_SPOT_SAMPLES), free
            cost, split, first, second = _best_move(covered, totals, group)
            if cost == 0:
                return first, when(split), second
        best = min(anywhere, key=totals.__getitem__)
        cost, split, first, second = _best_move(covered, totals, anywhere)
        if cost < totals[best]:
            return first, when(split), second
        return best, when(_SPOT_SAMPLES), best

    def _covered(self, scene: LayerScene, event: Event) -> list[list[float]]:
        """For every place, how much of the subject it would cover at moments along the event."""

        _box, w, h = self._pill(event.label)
        width, height = self.size
        moments: list[list[float]] = []
        for step in range(_SPOT_SAMPLES):
            share = step / (_SPOT_SAMPLES - 1)
            ms = event.start_ms + (event.end_ms - 1 - event.start_ms) * share
            x, base = self._way(scene, ms)
            half = self._subject.width / 2
            feet = base * height
            top = feet - self._subject.height - self._bob(scene)
            shown = (x * width - half, top, x * width + half, feet)
            found = []
            for place in self._places(w, h, shown, shown):
                rect = self._inside_picture(place)
                across = max(0.0, min(rect[2], shown[2]) - max(rect[0], shown[0]))
                down = max(0.0, min(rect[3], shown[3]) - max(rect[1], shown[1]))
                found.append(across * down)
            moments.append(found)
        return [list(row) for row in zip(*moments, strict=True)]

    def _label(
        self,
        draw: ImageDraw.ImageDraw,
        text: str,
        taught: Rect,
        subject: Rect,
        *,
        joined: bool = True,
        spot: int | None = None,  # the place to keep, pushed inside the picture
        reserve: Rect | None = None,  # space for the ring through the whole label
        drawn: tuple[Image.Image, tuple[int, int]] | None = None,  # the drawing: lines keep off it
    ) -> None:
        """A pill with one word or short phrase: off the drawing when there is room, never on what
        is taught.

        A short line joins it to the part it names.
        """

        width, height = self.size
        pad = height * 0.022
        selected = self._part_text(text)
        if selected is None:
            return
        box, w, h = self._pill(selected)
        middle = (taught[0] + taught[2]) / 2
        floor = height * _LABEL_FLOOR
        rects = self._places(w, h, reserve or taught, subject)
        kept = None if spot is None else self._inside_picture(rects[spot])
        if kept is not None and taught != subject and _overlaps(kept, taught):
            kept = None
        margin = self._perch_margin
        fits = [
            r for r in rects
            if r[0] >= margin and r[1] >= margin
            and r[2] <= width - margin - bool(margin) and r[3] <= floor
        ]
        free = kept or next(
            (r for r in fits if not _overlaps(r, subject) and not _overlaps(r, taught)), None
        )
        if kept is not None and _overlaps(kept, subject):
            self.report.label_over_subject += 1
            self.report.label_over_taught += _overlaps(kept, taught)
        if free is None:
            free = next((r for r in fits if not _overlaps(r, taught)), None)
            if free is None:
                fallback = (pad, pad, pad + w, pad + h)
                free = fits[0] if fits else self._inside_picture(fallback) if margin else fallback
                self.report.label_over_taught += 1
            self.report.label_over_subject += 1
        self.report.label_spots.append(
            spot if kept is not None else rects.index(free) if free in rects else -1
        )
        if joined and taught != subject:
            start = (
                min(max(middle, free[0]), free[2]),
                min(max((taught[1] + taught[3]) / 2, free[1]), free[3]),
            )
            end = (
                min(max(start[0], taught[0]), taught[2]),
                min(max(start[1], taught[1]), taught[3], floor),
            )
            self._leader(draw, (start, end), max(1, height // 240), drawn)
        self._draw_pill(draw, text, selected, free, self._font, box, pad)

    def _part_text(self, text: str) -> str | None:
        event = self._label_event
        if (self.expected_drawn_text is not None and event is not None
                and event.template in ("use", "change", "compare")
                and text != self.expected_drawn_text.subject):
            self.report.dropped_labels.add(event)
            return None
        if self.expected_drawn_text is None or event is None or event.template not in _TAUGHT:
            return text
        if text not in self._selected_labels:
            words = (
                part_vocabulary(self.expected_drawn_text.subject_part_words)
                if self._plant else PART_WORDS
            )
            self._selected_labels[text] = select_drawn_part_label(
                text, self.text_scene, self.expected_drawn_text, words,
            )
        label = self._selected_labels[text]
        if label is None:
            self.report.dropped_labels.add(event)
        return label

    def _mask_text(self, box: Rect) -> None:
        if not self.record_text_regions:
            return
        left, top, right, bottom = box
        # Pillow includes the last pixel of shapes, and clips at the picture edge.
        bounds = (
            max(0, math.floor(left)), max(0, math.floor(top)),
            min(self.size[0], math.ceil(right) + 1), min(self.size[1], math.ceil(bottom) + 1),
        )
        if bounds[0] < bounds[2] and bounds[1] < bounds[3]:
            frame = round(self._text_ms * self.fps / 1000)
            self.report.text_mask_regions.append(TextMaskRegion(
                frame * 1000 / self.fps, (frame + 1) * 1000 / self.fps, bounds,
            ))

    def _text_ellipse(
        self, draw: ImageDraw.ImageDraw, box: Rect, *, fill: str | tuple[int, int, int], width: int,
    ) -> None:
        if not self.hide_text:
            draw.ellipse(box, fill=fill, outline=_ORANGE, width=width)
            self._mask_text(box)

    def _record_text(
        self, kind: str, text: str, box: Rect, *, numeric_badge: bool = False,
    ) -> None:
        start = self._text_ms
        self.report.drawn_text.append(
            DrawnText(
                kind, text, self.text_scene, start, start + 1000 / self.fps, box, numeric_badge,
            )
        )

    def _draw_number(
        self, draw: ImageDraw.ImageDraw, point: tuple[float, float], number: int,
        font: ImageFont.FreeTypeFont, color: tuple[int, int, int],
    ) -> None:
        if self.hide_text:
            return
        text = str(number)
        draw.text(point, text, font=font, fill=color, anchor="mm")
        left, top, right, bottom = font.getbbox(text, anchor="mm")
        x, y = point
        bounds = (x + left, y + top, x + right, y + bottom)
        self._record_text("count", text, bounds, numeric_badge=True)
        self._mask_text(bounds)

    def _draw_pill(
        self, draw: ImageDraw.ImageDraw, text: str, shown_text: str, free: Rect,
        font: ImageFont.FreeTypeFont, box: tuple[float, float, float, float], pad: float,
    ) -> None:
        if self.hide_text:
            return
        draw.rounded_rectangle(
            free, radius=(free[3] - free[1]) / 3, fill=(255, 255, 255), outline=_YELLOW,
            width=max(1, self.size[1] // 240),
        )
        draw.text(
            (free[0] + pad - box[0], free[1] + pad - box[1]), shown_text, font=font, fill=_INK
        )
        event = self._label_event
        kind = "invitation" if event is None else event.template
        if kind in ("use", "change", "compare"):
            kind = "subject" if self.expected_drawn_text is not None else "name"
        self._record_text(kind, shown_text, free)
        self._mask_text(free)
        self.report.labels += 1
        self.report.texts.add(text)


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
