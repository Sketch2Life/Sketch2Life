"""A person (the human professions) posed from a skeleton read off its own silhouette
(``auto_rig``), the whole drawing bent softly about the bones: every pixel follows the bones near
it by smooth weights, so no piece of the picture is cut out and no seam shows. The legs step by
the distance walked (the feet do not slide), the arms swing against the legs, the body breathes
at rest, and an arm lifts and waves when the words tell (``told``).

Same surface as the other fixed-joint drivers: ``told``, ``skin.margin`` and
``frame(seconds, distance, calm)``.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from functools import cached_property
from typing import Final

import numpy as np
from PIL import Image, ImageFilter

from sketch2life.infrastructure.story_video.layers.core.picture_library import current_subject
from sketch2life.infrastructure.story_video.layers.families.person import (
    bend,
    bvh,
    held,
    listening,
    poses,
    steps,
)
from sketch2life.infrastructure.story_video.layers.families.person.auto_rig import (
    Point,
    drawn_hand,
    fit_person,
)

_ROOM: Final = 0.3  # margin around the picture, of its height: a raised arm needs it
ROOM: Final = _ROOM
SPRAY_ROOM: Final = 0.85  # ... and the water of a firehose, shot ahead of the hand onto the fire
_SWING: Final = math.radians(24)  # radians the legs swing to either side of straight down
_DUTY: Final = 0.62  # the share of a step cycle a foot stands on the ground
_STEP_UP: Final = 0.05  # how high a swinging foot is lifted, of its leg's length
_ARM: Final = math.radians(15)  # arm swing against the legs
_PICK_BEND: Final = math.radians(24)  # how far the body bends forward from the hip to pick
# How far a bone's pull reaches (of the height) and how strongly it claims ink: the body and the
# head are broad, a leg or an arm hugs its own line, and an arm outweighs the body on that line.
_SIGMA: Final = {"tor": 0.10, "hea": 0.11, "thi": 0.045, "shi": 0.045, "upp": 0.04, "for": 0.04}
_BIAS: Final = {"upper_a": 1.6, "upper_b": 1.6, "fore_a": 1.6, "fore_b": 1.6}
_EAR_UP: Final = 0.42  # of the head, from the neck up: its ear
_EAR_BACK: Final = 0.03  # of the height: how far behind the head's middle the ear is
# Arm poses the words tell, by the gesture: how far the upper arm lifts forward from hanging, and
# how far the forearm bends on it, in degrees.
_POSES: Final = {
    "wave": (128.0, 0.0),  # the hand over the head, beating
    "hold": (152.0, 0.0),  # the hand held up and still
    "spray": (84.0, 6.0),  # the arm out level, holding the hose on the fire
    "ready": (84.0, 6.0),  # ... and before the water comes
    "show": (86.0, 4.0),  # the arm out level, pointing at what the words tell of
    "touch": (140.0, 20.0),  # the hand up at the hat
    "stir": (62.0, 30.0),  # the hand forward at the chest, going round
    "write": (80.0, 52.0),  # the hand forward, the wrist shaking
    "listen": (38.0, 92.0),  # the hand brought to the chest, the head bowed to it
    "examine": (58.0, 10.0),  # the arm out to the patient's chest, the head bowed to listen
    "pick": (48.0, 24.0),  # the hand reaching forward and down
    "put": (80.0, 8.0),  # the hand out before the body, setting a thing down where it stands
    "carry": (10.0, 140.0),  # elbow tucked, forearm up at the chest: no sleeve juts from the dress
}
# An arm drawn on the body of a person seen from the side has its shoulder in the middle of the
# chest, under the face: lifted as high as an arm that hangs free, its hand would hide the face.
_POSES_ON_BODY: Final = {
    "wave": (108.0, 12.0),  # the hand out before the face, beating
    "hold": (122.0, 0.0),  # the hand held up before the face, still
    "carry": (35.0, 75.0),  # the hand out at the chest: what it holds stands clear of the face
    "examine": (33.0, 8.0),  # the hand out to the chest of a child, not up to its face
}
_TO_BRIM: Final = 22.0  # degrees higher than a waving hand: at the brim of the hat
_TAPS: Final = 4.0  # degrees the hand at the hat moves to either side
_TAP_BEATS: Final = 0.9  # ... so many times in a second
_STIRS: Final = 7.0  # degrees a stirring hand goes to either side
_OVER_POT: Final = 20.0  # degrees higher than drawn: the arm reaches over the pot's rim
_STIR_BEATS: Final = 1.1  # ... so many times in a second
_LOWERED_MOST: Final = 40.0  # degrees the arm with the listening tube is held lower than drawn
_BEAT: Final = 0.55  # how far a waving forearm beats either way (radians)
_BEAT_ON_BODY: Final = 0.3  # ... and that of an arm drawn on the body: not into the face
# Which piece of the drawing a gesture lifts: a waving hand holds nothing, a carried thing is
# drawn by code (no tool is looked for in the drawing), any other takes along what its hand holds.
_PIECE: Final = {"wave": "arm", "show": "arm", "touch": "arm", "carry": "carry"}
_RUN_IN: Final = 400  # rounds in which the colours about a lifted hand run in where it was
_HAND_LINE: Final = 3  # the line drawn round a hand is this many dots wide at most
_HAND_SPUR: Final = 6  # a thumb drawn thin reaches this many dots out of the hand found
_HAND_OWN: Final = 80.0  # ... and is this near (RGB) the hand's own colour, as its outline is
_CLEAR: Final = 0.085  # an arm's ink this far (share of height) from the torso stands out of it
_TOOL: Final = 0.2  # how far past the wrist a held tool is looked for, a share of height
_TOOL_WIDTH: Final = 0.11  # across, and how far sideways of the wrist (a share of height)
_SHOES: Final = 0.09  # the lowest share of the height: a hand's tool never takes it
_HELD: Final = 0.04  # how far past the wrist the hand's grip is taken, a share of height
_ARM_WIDTH: Final = 0.032  # of the height: how far from an arm's bones its ink is taken with it
_PAPER: Final = 200  # a dot paler than this in every colour, and nearly colourless, is paper
_PAPER_TINT: Final = 40
_INK: Final = 100  # a dot darker than this is black crayon
_AROUND: Final = 14  # how far round a pale dot the ink is looked for, in pixels
_PATCH: Final = 0.004  # the biggest enclosed pale patch that is paper, a share of height squared
_SPECK: Final = 0.0012  # smaller than this is crayon grain, not a patch of paper
_RIM: Final = 3  # how far past a cleared patch its grey outline is looked for
_RIM_PAPER: Final = 120
_RINGED: Final = 0.10  # the ink a small patch must have about it, as the edge dots need
_INKED: Final = 0.12  # the share of that square which has to be ink
_BURIED: Final = 0.25  # paper this deep in ink (all black hair about it) goes, whatever its size
_PAPER_FILL: Final = (250, 249, 245, 255)  # the white of the paper a coat is drawn on
_GAP_LOW: Final = 0.25  # a clear patch this low in the figure is the gap between its legs
_CLOTH_RING: Final = 16  # how far past a cleared patch the cloth round it is looked at
_CLOTH_OPEN: Final = 0.1  # more open air than this about a patch: it is at the figure's edge
_CLOTH_PALE: Final = 0.6  # the share of pale cloth about a patch that is a coat, not hair
_JOIN: Final = 4  # a gap this narrow (pixels) between two drawn parts still joins them
_STRAY: Final = 0.0015  # a part of the drawing apart from the figure is a copy when this big
_IDLE: Final = 3.2  # seconds of one breath
# The mocap gait lays its angles on the skeleton; a runner's lean is eased for a child's drawing.
_LEAN_GAIN: Final = {"walk": 1.0, "run": 0.55}
# A real leg swings wider than a child's drawing can bend without its shoe turning flat or tearing.
_LIMB_GAIN: Final = {"thig": 0.95, "shin": 0.65, "uppe": 0.35, "fore": 0.35}
# A runner's thigh swings further still: eased more, or the trouser column pinches at the hip.
_RUN_THIGH: Final = 0.45
_WAVE_LIFT: Final = math.radians(42)  # the greeting's arm is lifted this much more: over the head
_SHOW_LEG: Final = 0.15  # a coat with no wide rows shows this much leg or it is trousers
_CRACK: Final = 3  # ink this much thicker closes a crack in a ring (pixels)
_CRACK_AREA: Final = 0.01  # the biggest such patch, a share of height squared
_FAR_SHEAR: Final = 1.0  # how much the far leg's copy leans over to the far foot
_ONE_LEG: Final = 0.65  # a leg's width, of the one column the two legs make in a side view
_FAR_SHOE: Final = 0.05  # the far leg copy stops this share of the height above the ground
_COAT_BAND: Final = 0.04  # a coat reaches at least this share of the height under the hips
_COAT_SWING: Final = 1.1  # how far a foot under a coat goes, as a share of a whole leg's
_COAT_SWING_MAX: Final = 2.6  # the most a leg under a coat turns past the mocap's own swing
_HEM_KNEE: Final = 0.45  # the knee of a leg under a coat, as a share of the leg below the hem
_HEM_BAND: Final = 0.1  # share of the height under the hem where the legs come out
_HOLE_AREA: Final = 0.0025  # the largest shut hole of a leg to fill (share of height squared)
_APART_LEAST: Final = 4.0  # pixels the feet must be drawn apart by for the legs to keep sides
_PACE_LEAST: Final = 0.15  # the least such legs open to, toe to toe, as a share of the height
_PACE_MOST: Final = 0.8  # the furthest a leaning leg's foot goes from under its top, of its length
_PACE_UP: Final = 0.12  # how high a foot is lifted on its way, of that leg's length
_PACE_SHORT: Final = 0.5  # the shortest stride (of a full one) that still times its own steps
_COAT_KNEE: Final = 0.45  # how much of the clip's knee bend a leg under a coat keeps
_HEM_CLOTH: Final = 0.05  # share of the height under the hem where the coat's colour still hangs
_CLOTH_NEAR: Final = 70.0  # RGB distance from the coat's colour that is still the coat
_COAT_WIDE: Final = 1.35  # a row this much wider than the legs is still the coat
_FAR_LEG: Final = 0.86  # the leg behind is drawn a little darker
_FAR_PALE: Final = 0.95  # and a white one hardly at all
_BOTH_SEEN: Final = 0.5  # the far leg has this share of the near one's ink: it is drawn whole
_JOINED: Final = 0.15  # a blot of shoe with this share of it on each leg is both shoes in one
_OPEN_LINE: Final = 0.012  # of its height: an outline open by twice this still closes a coat in
_COAT_LEAST: Final = 0.002  # of its height squared: the smallest hollow taken for cloth
_HEAD_SHARE: Final = 0.3  # the head and its hair take this much of the height
_BLACK_HAIR: Final = 0.08  # of the head: with less black ink than this its hair is not black
_DRAB: Final = 36  # of 255: a line or cloth whose channels differ by no more has no colour
_DRAB_RING: Final = 0.7  # this much of the ring round a hollow coat has no colour
_BREATH: Final = 0.007  # of its height: how much a standing person rises as it breathes in
_BREATH_SECONDS: Final = 2.9
_SWAYS: Final = 0.009  # of its height: how far its head goes to a side meanwhile
_SWAY_SECONDS: Final = 4.3
_BOWL: Final = 0.04  # of its height: the middle of a ladle's bowl is this far in from its rim
_STRETCH_MOST: Final = 0.75  # of its drawn length: as much longer as an arm reaches to a patient
_GOES_OVER: Final = 0.17  # seconds from one drawing of a person to another
_SEQUENTIAL: Final = 0.25  # seconds: a later frame than this is not the next one
_NO_GROUND: Final = 1e-4  # of its height: less ground than this in a frame is none
_STILL_FRAMES: Final = 4  # frames on one spot after which a going figure stands
# When and where its last frame was, how full its stride is, how far its feet have gone, the
# spot it stands on, its pace, when it last took a step, and what it looked like just before.
_Walk = tuple[
    tuple[float, float] | None, float, float, float, float, float | None, int, bool,
    tuple[float, str, Image.Image, float, Image.Image | None] | None]
_EASE: Final = 0.25  # seconds the walk takes to die away
_EASE_IN: Final = 0.06  # ... and to come in: a first step is quick, or it slides on still feet
_CLOSE: Final = 0.12  # ... and to end where it has stopped: the feet come together in a step
_LEAP: Final = 12.0  # step cycles a second no walk reaches: its way is counted anew (a cut)
_AT_REST: Final = 0.05  # a walk amount this small is standing
_GOES_ON: Final = 0.1  # seconds: a first step counts when another came this soon before it
_STOPS: Final = 1.2  # slowing by this share of its pace a second, it is coming to a stop
_HELD_OUT: Final = 0.5  # an arm drawn this far out sideways keeps its place while it walks
_MOVING: Final = 0.02  # share of a full gait's pace above which the figure counts as moving
_CADENCE: Final = 0.5  # the least share of a full gait's pace the feet keep while it moves
_SLIP: Final = 3.0  # how much faster than the ground the feet may go to keep it
# Legs this near the body's colour are trousers, not under a coat. A white coat is only some
# 23 from the light grey legs under it, and a size up or down moves that by a few: well under.
_TROUSER_COLOUR: Final = 16.0
_SWAY: Final = 0.03  # of its height: it sways this far about a spot without taking a step
_STRIDE_LEAST: Final = 0.75  # the walk amount a moving figure has at the least
_SLOWEST: Final = 1.4  # seconds: two drawn steps never take longer, however slow the walk
_FULL_CYCLES: Final = 0.9  # most step cycles a second that count as a full gait
_ASTRIDE: Final = 0.08  # feet drawn this far apart (share of height): the figure is in mid-step
_STAND_KEEP: Final = 0.34  # the share of that stride its feet keep while it stands
# A pixel that is this much a leg's begins to follow the leg as it stands, and one that is
# ``_LEG_WHOLE`` its goes all the way with it.
_LEG_FROM: Final = 0.12
_LEG_WHOLE: Final = 0.4
_SHOE_HIGH: Final = 0.05  # of its height: how much of the foot of a leg is its shoe
_SOLE_SLOPE: Final = 0.7  # the steepest sole that is laid flat (a shoe on its toe)


@dataclass(frozen=True)
class _Bone:
    parent: str | None
    a: np.ndarray
    b: np.ndarray
    depth: int


@dataclass(frozen=True)
class _Skin:
    margin: int


def _smooth(x: float) -> float:
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


def _segment_distance(xs: np.ndarray, ys: np.ndarray, a: np.ndarray, b: np.ndarray) -> np.ndarray:
    ab = b - a
    t = np.clip(((xs - a[0]) * ab[0] + (ys - a[1]) * ab[1]) / max(float(ab @ ab), 1e-6), 0, 1)
    near: np.ndarray = np.hypot(xs - (a[0] + t * ab[0]), ys - (a[1] + t * ab[1]))
    return near


class AutoPersonRig:
    _still = 0  # frames on one spot so far, in its drawn steps
    _look = "rest"  # which drawing of it is shown
    # The frame before: its time, drawing and picture; since when, and from what, it goes over.
    _before: tuple[float, str, Image.Image, float, Image.Image | None] | None = None
    _stood = True  # it stood in the frame before: a walk sets off anew

    def __init__(
        self, picture: Image.Image, joints: dict[str, Point], *, gait: str = "walk",
        room: float = _ROOM,
    ) -> None:
        self.picture = picture.convert("RGBA")
        width, height = self.picture.size
        self.size = (width, height)
        self.skin = _Skin(margin=int(math.ceil(room * height)))
        self.told: dict[str, float] = {}
        self.spray_to: tuple[float, float] | None = None  # the fire the hose is turned on
        # The chest of the patient it listens to: how far ahead and how far up from the ground,
        # as shares of its own height (``None``: nobody is examined).
        self.patient_at: tuple[float, float] | None = None
        self.water_off = False  # the fire is out: no more water
        self._last: tuple[float, float] | None = None
        self._gone = 0.0  # the distance the feet have gone: a slow glide still steps at a pace
        self._walk = 0.0
        self._spot = 0.0  # the spot it stands on: where a sway is measured from
        self._pace = 0.0  # step cycles a second, in the frame before
        self._bowed = 0.0  # how far it bends forward at the hip, in this frame
        self._stepped: float | None = None  # when it last took a step
        self._gesturing = False
        self._gesture = ""
        self._drawn_hem = float(joints["hem"][1]) if "hem" in joints else None
        self._coat_gain = 1.0

        def pt(name: str) -> np.ndarray:
            return np.array(joints[name], float)

        bones: dict[str, _Bone] = {
            "torso": _Bone(None, pt("pelvis"), pt("neck"), 1),
            "head": _Bone("torso", pt("neck"), pt("head_top"), 3),
        }
        for tag, depth in (("a", 0), ("b", 1)):
            bones[f"thigh_{tag}"] = _Bone("torso", pt(f"hip_{tag}"), pt(f"knee_{tag}"), depth)
            bones[f"shin_{tag}"] = _Bone(f"thigh_{tag}", pt(f"knee_{tag}"), pt(f"toe_{tag}"), depth)
            bones[f"upper_{tag}"] = _Bone("torso", pt(f"shoulder_{tag}"), pt(f"elbow_{tag}"), 2)
            bones[f"fore_{tag}"] = _Bone(f"upper_{tag}", pt(f"elbow_{tag}"), pt(f"wrist_{tag}"), 2)
        self.bones = bones
        self.names = list(bones)
        self._legs = {
            tag: max(float(np.hypot(*(bones[f"shin_{tag}"].b - bones[f"thigh_{tag}"].a))), 1.0)
            for tag in "ab"
        }
        leg = sum(self._legs.values()) / 2
        self._reach = leg * math.sin(_SWING)
        # One step cycle: the ground goes by under a standing foot as fast as it goes back.
        self._cycle = 2 * self._reach / _DUTY
        # The arm that reaches farther out is the one that waves.
        spans = {
            tag: float(np.hypot(*(bones[f"fore_{tag}"].b - bones[f"upper_{tag}"].a)))
            for tag in "ab"
        }
        self._facing = joints.get("facing", (-1.0, 0.0))[0]
        self._waver = max(spans, key=lambda t: spans[t])

        alpha = np.asarray(self.picture.getchannel("A"))
        ys, xs = np.nonzero(alpha > 8)
        self._xs, self._ys = xs.astype(np.float32), ys.astype(np.float32)
        self._colour = np.asarray(self.picture)[ys, xs]
        # An arm drawn hanging on the body (a side view) ends in a hand at the hip, over the coat
        # and the tops of the legs. That hand is the arm's own: it hangs from the body, whatever
        # leg it is drawn over, and goes up with the arm whole.
        on_body = drawn_hand(self.picture) if "hand" in joints else None
        in_hand = np.zeros(len(xs), bool)
        if on_body is not None and on_body.shape == (height, width):
            in_hand = on_body[ys, xs]
        self._on_body = bool(in_hand.any())
        weights = np.stack([
            _BIAS.get(name, 1.0) * np.exp(-(_segment_distance(self._xs, self._ys, bone.a, bone.b)
                                             / (_SIGMA.get(name[:3], 0.05) * height)) ** 2)
            + 1e-6 / (1.0 + _segment_distance(self._xs, self._ys, bone.a, bone.b)) ** 2
            for name, bone in bones.items()
        ])
        weights /= weights.sum(0, keepdims=True)
        self._weights = self._parted_legs(weights, bones, height).astype(np.float32)
        if self._hem is not None:
            self._swing_from_hem(bones)
        dominant = weights.argmax(0)
        if self._on_body:
            self._weights[:, in_hand] = 0.0
            self._weights[self.names.index("torso"), in_hand] = 1.0
            dominant[in_hand] = self.names.index(f"fore_{self._waver}")  # painted over the body
        self._depth = np.array([bones[n].depth for n in self.names])[dominant]
        self._order = np.argsort(self._depth, kind="stable")
        leg_ids = [self.names.index(n) for n in self.names if n.startswith(("thigh", "shin"))]
        # The arm that swings and lifts is lifted off the body whole, as the wing of a bird is: the
        # pixels near its two bones turn as one piece over the drawing, which stays as drawn
        # beneath. Soft weights cannot part an arm that hangs over the body in a side view.
        reach = _ARM_WIDTH * height
        up = _segment_distance(self._xs, self._ys, bones[f"upper_{self._waver}"].a,
                               bones[f"upper_{self._waver}"].b)
        fore_bone = bones[f"fore_{self._waver}"]
        along = fore_bone.b - fore_bone.a
        # The hand's own end is taken a little past the wrist: what it holds goes with it.
        grip = fore_bone.b + along / max(float(np.hypot(*along)), 1.0) * _HELD * height
        fo = _segment_distance(self._xs, self._ys, fore_bone.a, grip)
        head_bone = bones["head"]
        clear = _segment_distance(self._xs, self._ys, head_bone.a, head_bone.b) > 0.09 * height
        # The body reaches down to the knees: a coat's hem and the tops of the trousers hang under
        # the pelvis and are no part of what the hand holds.
        knees = (bones["thigh_a"].b + bones["thigh_b"].b) / 2
        body = _segment_distance(self._xs, self._ys, bones["torso"].b, knees)
        # What the hand holds hangs on past the wrist (a ladle, a tube): clear of the body, it
        # goes with the hand as far as the arm is long again.
        tail = np.hypot((self._xs - fore_bone.b[0]) / _TOOL_WIDTH,
                        (self._ys - fore_bone.b[1]) / _TOOL)
        # ... and in front of the body, on the side the hand reaches to (behind is the coat's back).
        neck = bones["torso"].b
        spine = neck[0] + (knees[0] - neck[0]) * (self._ys - neck[1]) / max(knees[1] - neck[1], 1.0)
        ahead = (self._xs - spine) * self._facing > 0
        # the coat's pale hem and what is below it is no tool (a dark ladle hanging there is)
        hem = ((self._ys > bones["torso"].a[1] + 0.04 * height)
               & (self._colour[:, :3].min(1) > 185) & (body < 0.14 * height))
        # the shoes are the ground's, never a hand's: a toe lifted with the arm leaves a cut shoe
        on_legs = np.isin(dominant, leg_ids)
        floor = float(self._ys[on_legs].max()) if on_legs.any() else float(height)
        shoes = floor - _SHOES * height
        tool = ((tail <= height) & (body > _CLEAR * height) & ~np.isin(dominant, leg_ids)
                & ahead & ~hem)
        # The arm alone (a greeting holds nothing) and the arm with what its hand holds.
        self._pieces: dict[str, tuple[np.ndarray, np.ndarray, np.ndarray]] = {}
        low = (self._ys > bones["torso"].a[1] + 0.04 * height) & (body < 0.14 * height)
        # Beside and under a hand drawn on the body is the body: the arm ends in that hand.
        past = np.zeros(len(self._xs), bool)
        if self._on_body:
            past = (self._ys >= self._ys[in_hand].min()) & ~in_hand & ~tool
        for kind in ("arm", "tool", "carry"):
            holds = kind == "tool"  # "carry": the thing is drawn by code, no tool is taken
            fo_now = np.where(tool, np.minimum(fo, reach), fo) if holds else fo
            reached = ((np.minimum(up, fo_now) <= reach) & clear & (self._ys < shoes) & ~on_legs
                       & ~(low if kind == "arm" else hem) & ~past) | in_hand
            near = reached & (self._colour[:, 3] > 128)
            # Black crayon at the shoulder is the hair falling down the back, not the sleeve;
            # what the hand holds, at the other end, may be black and goes with it.
            hair = (self._colour[:, :3].max(1) < _INK) & (up < fo_now)
            near &= ~hair
            if holds:
                near = self._joined_to_arm(near, np.minimum(up, fo) <= reach)
            ids = np.nonzero(near)[0]
            # The part of that arm which stands out clear of the body: while the arm is lifted
            # away, the drawing must not keep a copy of it hanging where it was.
            ghost = np.zeros(len(self._xs), bool)
            ghost[reached & ~hair & ~in_hand & (body > _CLEAR * height)] = True  # faint edges too
            self._pieces[kind] = (ids, ((fo_now <= up) | in_hand)[ids], ghost)
        self._arm_ids, self._arm_fore, self._ghost = self._pieces["tool"]
        self._amount = 0.0
        self._hand = np.zeros(2)
        self._bend: tuple[bend.Pose, bend.Pose] | None = None  # its drawn poses of bending down
        # The frames of its drawn walk sheet, played while it goes, and how fast it goes just now
        # (0-1 of its pace, told by whoever moves it) and how much smaller than posed it is shown.
        self._walk_frames: tuple[steps.Frame, ...] = ()
        self._step_cycle = 1.0  # the ground two of its drawn steps cover
        self._head_x = 0.0
        self._as_drawn: Image.Image | None = None  # the drawn standing figure on its canvas
        self.going = 0.0
        self.shown = 1.0
        self._drawn_poses: dict[str, poses.Pose] = {}  # its drawn arm poses, by name
        self._legs_x = 0.0  # where the middle of its legs is across the drawing, in those
        self._feet_x = 0.0  # where the middle of its shoes is across the drawing, as it stands
        self._leg_pixels = np.isin(dominant, leg_ids)
        self._floor = (float(self._ys[self._leg_pixels].max()) if self._leg_pixels.any()
                       else float(height))
        self._second_leg(height)
        self._stand = self._standing(height)
        self._stand_down = self._levelled(height) if self._stand is not None else None
        self._hand_at, self._hand_fill = self._under_hand(in_hand)
        self._held_out = {}
        for tag in ("a", "b"):
            out = 0.0
            for part in ("upper", "fore"):
                bone = bones[f"{part}_{tag}"]
                vx, vy = bone.b - bone.a
                out = max(out, abs(vx) / max(math.hypot(vx, vy), 1.0))
            self._held_out[tag] = out
        self._full = _FULL_CYCLES
        self._gait = bvh.clip(gait)
        self._greet = bvh.clip("wave")
        self._lean = _LEAN_GAIN.get(gait, 1.0)
        self._thigh_gain = _RUN_THIGH if gait == "run" else _LIMB_GAIN["thig"]
        self._rest = {
            name: math.atan2(float(bone.b[1] - bone.a[1]), float(bone.b[0] - bone.a[0]))
            for name, bone in bones.items()
        }
        # Under a coat the legs are drawn apart, one behind the other. The legs never swap sides,
        # and turned about the hem such a short leg tips its shoe up on end: these walk by
        # leaning to their steps (see _paces).
        gap = float(bones["shin_a"].b[0] - bones["shin_b"].b[0]) * self._facing
        self._apart = abs(gap) > _APART_LEAST and self._hem is not None
        self._a_back = gap < 0
        self._leans: dict[str, np.ndarray] = {}  # what each pixel takes of its leg's lean
        self._below: dict[str, float] = {}  # how long each leg is below the hem it leans from
        self._reach_out = 0.0  # how far a leaning leg's foot goes before or behind (0: it turns)
        self._lands = 0.0  # where in the clip's loop the front leg's step lands
        self._paced: dict[str, tuple[float, float]] | None = None
        if self._gait is not None and self._gait.cycle > 0 and self._gait.leg > 0:
            # The mocap's own stride, scaled by how high this drawing's hips stand: the planted
            # foot then goes back as fast as the ground goes by.
            hip = float(np.mean([bones[f"thigh_{tag}"].a[1] for tag in "ab"]))
            reach = max(self._floor - hip, 1.0) * self._coat_gain  # a coat's legs turn further
            self._cycle = self._gait.cycle * reach / self._gait.leg
            self._full = min(_FULL_CYCLES, 0.8 / self._gait.seconds)
            if self._apart:
                self._paces(height)
        else:
            self._gait = None

    def _swing_from_hem(self, bones: dict[str, _Bone]) -> None:
        """Under a long coat the legs swing from where they come out, the hem: turned about the
        hidden hip, the short visible leg stays upright while only its shoe slides about."""

        assert self._hem is not None
        gains = []
        # Both legs hang from the one spot at the hem: the feet drawn apart come together as the
        # legs pass, where two pivots a foot's width apart would keep them astride (and cross).
        centre = float(np.mean([bones[f"thigh_{tag}"].a[0] for tag in "ab"]))
        for tag in "ab":
            thigh, shin = bones[f"thigh_{tag}"], bones[f"shin_{tag}"]
            ankle = shin.b
            leg = ankle - thigh.a
            if leg[1] <= 1.0 or ankle[1] - self._hem <= 1.0:
                continue
            # The short leg turns further, so the foot still goes about as far as a whole leg's.
            gains.append(_COAT_SWING * float(leg[1]) / float(ankle[1] - self._hem))
            top = np.array([centre, self._hem])
            bend = self._hem + _HEM_KNEE * (ankle[1] - self._hem)
            knee = top + (ankle - top) * ((bend - self._hem) / (ankle[1] - self._hem))
            bones[f"thigh_{tag}"] = _Bone(thigh.parent, top, knee, thigh.depth)
            bones[f"shin_{tag}"] = _Bone(shin.parent, knee, ankle, shin.depth)
        if gains:
            self._coat_gain = min(max(min(gains), 1.0), _COAT_SWING_MAX)

    def _second_leg(self, height: int) -> None:
        """A side view hides one leg behind the other. The far leg is drawn again from the near
        one, behind it, a little darker, and follows the other leg's bones: the two coincide
        while the child stands, and part into two whole legs when it walks."""

        index = {name: self.names.index(name) for name in self.names}
        side = {tag: self._weights[[index[f"thigh_{tag}"], index[f"shin_{tag}"]]].sum(0)
                for tag in "ab"}
        low = self._leg_pixels & (self._colour[:, 3] > 128)
        shoe = _SHOES if self._hem is not None else _FAR_SHOE  # the far shoe is the drawing's own
        low &= self._ys < self._floor - shoe * height
        if self._hem is not None:  # the coat stays one, over both legs
            low &= self._ys > self._hem
        near = "a" if float(side["a"][low].sum()) >= float(side["b"][low].sum()) else "b"
        pick = np.nonzero(low & (side[near] > 0.5))[0]
        far = int((low & (side["b" if near == "a" else "a"] > 0.5)).sum())
        if len(pick) == 0 or far >= _BOTH_SEEN * len(pick):
            return  # both legs are drawn whole (a figure seen from the front): no third leg
        swap = list(range(len(self.names)))
        for part in ("thigh", "shin"):
            one, two = index[f"{part}_a"], index[f"{part}_b"]
            swap[one], swap[two] = two, one
        # The far leg's copy comes down over the far foot the drawing has, not over the near one.
        far_tag = "b" if near == "a" else "a"
        hip_y = float(self.bones[f"thigh_{near}"].a[1])
        ankle_y = float(self.bones[f"shin_{near}"].b[1])
        along = np.clip((self._ys[pick] - hip_y) / max(ankle_y - hip_y, 1.0), 0.0, 1.0)
        reach = float(self.bones[f"shin_{far_tag}"].b[0] - self.bones[f"shin_{near}"].b[0])
        # Under a coat the far leg's copy is sheared to the far foot. Trousers are one column of
        # ink lines: a sheared copy shows as a row of vertical strips beside the near leg.
        shear = _FAR_SHEAR if self._hem is not None else 0.0
        shifted = self._xs[pick] + reach * along * shear
        if self._hem is not None:
            shoes = self._joined_shoes(side, near, height)
            if len(shoes):
                # Two shoes drawn as one blot go with the near leg whole, and the far leg gets
                # the blot again behind it: where it stands they cover each other.
                for part in ("thigh", "shin"):
                    ours, theirs = index[f"{part}_{near}"], index[f"{part}_{far_tag}"]
                    self._weights[ours, shoes] += self._weights[theirs, shoes]
                    self._weights[theirs, shoes] = 0.0
                pick = np.concatenate([pick, shoes])
                shifted = np.concatenate([shifted, self._xs[shoes]])
        behind = self._colour[pick].copy()
        # White trousers darkened as much as coloured ones read as a grey smear between the feet.
        paint = behind[:, :3].astype(np.float32)
        pale = np.clip((paint.mean(axis=1, keepdims=True) - 170.0) / 60.0, 0.0, 1.0)
        behind[:, :3] = (paint * (_FAR_LEG + (_FAR_PALE - _FAR_LEG) * pale)).astype(np.uint8)
        count = len(self._xs)
        self._xs = np.concatenate([self._xs, shifted.astype(np.float32)])
        self._ys = np.concatenate([self._ys, self._ys[pick]])
        self._colour = np.concatenate([self._colour, behind])
        self._weights = np.concatenate([self._weights, self._weights[:, pick][swap]], axis=1)
        self._leg_pixels = np.concatenate([self._leg_pixels, np.ones(len(pick), bool)])
        extra = np.arange(count, count + len(pick))
        self._order = np.concatenate([extra, self._order])  # drawn first, behind everything
        self._pieces = {
            kind: (ids, fore, np.concatenate([ghost, np.zeros(len(pick), bool)]))
            for kind, (ids, fore, ghost) in self._pieces.items()
        }
        self._arm_ids, self._arm_fore, self._ghost = self._pieces["tool"]

    def _standing(self, height: int) -> np.ndarray | None:
        """How far each pixel goes sideways for the figure to stand, or ``None``. One drawn in
        mid-step keeps its legs astride when it stops, as if frozen in a walk: each leg leans in
        from its top to its foot and the shoes slide in flat, so the feet stand almost together."""

        toes = {tag: self.bones[f"shin_{tag}"].b for tag in "ab"}
        if abs(float(toes["a"][0] - toes["b"][0])) < _ASTRIDE * height:
            return None
        middle = float(toes["a"][0] + toes["b"][0]) / 2
        shift = np.zeros(len(self._xs), np.float32)
        for tag in "ab":
            inward = (_STAND_KEEP - 1.0) * float(toes[tag][0] - middle)
            shift += self._leaning(tag, firm=True) * inward
        return shift

    def _levelled(self, height: int) -> np.ndarray | None:
        """How far each pixel goes down for the figure to stand, or ``None``. One drawn in
        mid-step has its back shoe on its toe, higher than the front one and tilted: brought
        together like that the two shoes lie crossed, one on the other. Each shoe is laid flat
        on the ground both stand on (its sole's own slope is taken out of it) and its leg
        reaches down to it, so the feet stand side by side."""

        shift = np.zeros(len(self._ys), np.float32)
        solid = self._colour[:, 3] > 128
        for tag in "ab":
            rows = [self.names.index(f"{part}_{tag}") for part in ("thigh", "shin")]
            leg = (self._weights[rows].sum(0) > 0.5) & solid
            if not leg.any():
                return None
            low = float(self._ys[leg].max())
            zone = low - _SHOE_HIGH * height  # the shoe: the lowest of the leg
            shoe = leg & (self._ys >= zone)
            columns = np.round(self._xs[shoe]).astype(int)
            if np.ptp(columns) < 4:
                return None
            # The sole: the lowest ink of each column of the shoe, and the line through it.
            order = np.argsort(columns, kind="stable")
            across, first = np.unique(columns[order], return_index=True)
            under = np.maximum.reduceat(self._ys[shoe][order], first)
            slope, level = np.polyfit(across.astype(float), under.astype(float), 1)
            slope = float(np.clip(slope, -_SOLE_SLOPE, _SOLE_SLOPE))
            middle = float(across.mean())
            # The whole leg comes down with its foot, and the shoe turns flat about its
            # middle: nothing above the shoe turns.
            reach = self._floor - (slope * middle + float(level))
            in_shoe = np.clip((self._ys - zone) / max(low - zone, 1.0), 0.0, 1.0)
            flat = -slope * (self._xs - middle) * in_shoe
            shift += (self._leaning(tag, firm=True) * reach
                      + self._weights[rows].sum(0) * flat).astype(np.float32)
        return shift

    def _leaning(self, tag: str, *, firm: bool = False) -> np.ndarray:
        """How much of a sideways move of leg ``tag``'s foot each pixel takes: none at the leg's
        top and all of it at the foot, so the leg leans over and its shoe stays flat. ``firm``
        is for a leg that stands: the top of a trouser leg is shared with the body above it, and
        moved by that share alone it stays behind while the shin goes, which bows the leg."""

        top = self.bones[f"thigh_{tag}"].a
        toe = self.bones[f"shin_{tag}"].b
        rows = [self.names.index(f"{part}_{tag}") for part in ("thigh", "shin")]
        along = np.clip((self._ys - float(top[1])) / max(float(toe[1] - top[1]), 1.0), 0.0, 1.0)
        share = self._weights[rows].sum(0)
        if firm:
            share = np.clip((share - _LEG_FROM) / (_LEG_WHOLE - _LEG_FROM), 0.0, 1.0)
        leaning: np.ndarray = share * along
        return leaning

    def _paces(self, height: int) -> None:
        """Legs drawn apart under a coat walk by leaning, not by turning. Turned about the hem a
        short leg tips its shoe up on end, and the two can never pass each other: the front foot
        was dragged along while the back one did all the stepping. Each leg leans from the hem to
        where its foot is and the shoe stays flat (as it stands, see _standing). The feet open
        as far as they are drawn apart and close again: the back foot stays on the ground it
        stands on while the front one steps out, then the front one stays while the back one
        comes up to it. The drawing is the widest moment of its own walk."""

        assert self._gait is not None
        tops = {tag: self.bones[f"thigh_{tag}"].a for tag in "ab"}
        toes = {tag: self.bones[f"shin_{tag}"].b for tag in "ab"}
        self._leans = {tag: self._leaning(tag).astype(np.float32) for tag in "ab"}
        self._below = {tag: max(float(np.hypot(*(toes[tag] - tops[tag]))), 1.0) for tag in "ab"}
        wide = max(abs(float(toes["a"][0] - toes["b"][0])), _PACE_LEAST * height)
        # Open widest, a foot has just landed _reach_out ahead and the other, still on the
        # ground, is 1/_DUTY - 1 of that behind.
        self._reach_out = min(wide * _DUTY, _PACE_MOST * min(self._below.values()))
        # A foot goes that far ahead and that far behind while it stands (_DUTY of a cycle),
        # and the ground goes by as far in that time.
        self._cycle = 2 * self._reach_out / _DUTY
        # Its steps keep the clip's time (the arms swing to the clip): the front leg's lands
        # where the clip has that leg furthest ahead of the other.
        front, back = ("b", "a") if self._a_back else ("a", "b")
        poses = [self._gait.at(k / 64)[0] for k in range(64)]
        self._lands = max(
            range(64), key=lambda k: poses[k][f"thigh_{front}"] - poses[k][f"thigh_{back}"]) / 64

    def _steps(self, travel: float, walk: float) -> dict[str, tuple[float, float]]:
        """How far each foot is from where it is drawn, sideways and up, ``travel`` into a walk
        of legs that lean (see _paces); ``walk`` is how much of that step it takes. Two feet
        walk half a cycle apart, each on the ground for _DUTY of it and back as fast as the
        ground goes by. The legs never pass each other: the drawn front leg has whichever foot
        is ahead, so it steps out from beside the other and stays down till the other comes."""

        toes = {tag: float(self.bones[f"shin_{tag}"].b[0]) for tag in "ab"}
        middle = (toes["a"] + toes["b"]) / 2
        front, back = ("b", "a") if self._a_back else ("a", "b")
        way = math.copysign(1.0, self._facing)
        pace = -2 * (1 - _DUTY) / _DUTY  # the ground's own pace, in the measure of a swing
        feet = []
        for half in (0.0, 0.5):
            p = (travel / self._cycle - self._lands + half) % 1.0
            if p < _DUTY:  # on the ground: back under the body as fast as the ground goes by
                ahead, up = 1 - 2 * p / _DUTY, 0.0
            else:  # in the air, leaving and landing at the ground's pace: up to the other
                # foot, down beside it (there the legs change parts), and on out to the front
                q = (p - _DUTY) / (1 - _DUTY)
                ahead = -4 * q**3 + 6 * q**2 - 1 + pace * (2 * q**3 - 3 * q**2 + q)
                up = math.sin(2 * math.pi * q) ** 2
            feet.append((ahead, up))
        feet.sort()
        steps: dict[str, tuple[float, float]] = {}
        for tag, (ahead, up) in zip((back, front), feet, strict=True):
            place = middle + way * self._reach_out * ahead
            steps[tag] = (walk * (place - toes[tag]), walk * _PACE_UP * self._below[tag] * up)
        return steps

    def _joined_shoes(self, side: dict[str, np.ndarray], near: str, height: int) -> np.ndarray:
        """The pixels of the shoes where the two are drawn as one blot (one over the other, in a
        side view). Parted between the legs down the middle, such a blot is cut through a shoe,
        and the halves come apart with straight edges when the legs swing."""

        far = "b" if near == "a" else "a"
        zone = (self._leg_pixels & (self._colour[:, 3] > 128)
                & (self._ys >= self._floor - _SHOES * height))
        ids = np.nonzero(zone)[0]
        if len(ids) == 0:
            return ids
        xs, ys = self._xs[ids].astype(int), self._ys[ids].astype(int)
        xs, ys = xs - xs.min(), ys - ys.min()
        grid = np.zeros((int(ys.max()) + 1, int(xs.max()) + 1), bool)
        grid[ys, xs] = True
        where = np.zeros(grid.shape, np.int64)
        where[ys, xs] = np.arange(len(ids))
        joined = [ids[:0]]
        for blob in _blobs(grid):
            members = ids[where.ravel()[blob]]
            ours = int((side[near][members] > 0.5).sum())
            theirs = int((side[far][members] > 0.5).sum())
            if min(ours, theirs) >= _JOINED * len(members):
                joined.append(members)
        return np.concatenate(joined)

    def _parted_legs(self, weights: np.ndarray, bones: dict[str, _Bone], height: int) -> np.ndarray:
        """The two legs of a side view overlap in the drawing, and ink between them pulled by both
        smears into a stump when they swing apart. Each leg pixel therefore follows one leg alone;
        above the knee, where the coat hangs over both, it follows the two thighs' mean."""

        index = {name: self.names.index(name) for name in self.names}
        legs = {tag: weights[[index[f"thigh_{tag}"], index[f"shin_{tag}"]]].sum(0) for tag in "ab"}
        share = legs["a"] / np.maximum(legs["a"] + legs["b"], 1e-9)
        sharp = (share > 0.5).astype(np.float64)  # each pixel follows the nearer leg alone
        ours = {"a": sharp, "b": 1 - sharp}
        hip = float(np.mean([bones[f"thigh_{tag}"].a[1] for tag in "ab"]))
        knee = float(np.mean([bones[f"thigh_{tag}"].b[1] for tag in "ab"]))
        # 1 at the hip, 0 from the knee down: how much the pixel belongs to both thighs alike.
        above = 1.0 - np.clip((self._ys - hip) / max(knee - hip, 1.0), 0.0, 1.0)
        above = above * above * (3 - 2 * above)
        parted = weights.copy()
        thighs = (weights[index["thigh_a"]] + weights[index["thigh_b"]]) / 2
        for tag in "ab":
            for part in ("thigh", "shin"):
                row = index[f"{part}_{tag}"]
                both = weights[row] + weights[index[f"{part}_{'b' if tag == 'a' else 'a'}"]]
                parted[row] = ours[tag] * both
            row = index[f"thigh_{tag}"]
            parted[row] = (1 - above) * parted[row] + above * thighs
        parted /= np.maximum(parted.sum(0, keepdims=True), 1e-9)
        # A coat or a dress hangs from the body whole: the legs come out under its hem, they do
        # not take its lower part with them.
        self._hem: float | None = self._coat_hem(weights, hip, knee, height)
        if self._hem is None:
            self._one_column(parted, index, height)
        else:
            # Just under the hem the legs still start where the coat hides them, and swing out
            # further down: no leg top pokes out beside the coat.
            out = np.clip((self._ys - self._hem) / max(_HEM_BAND * height, 1.0), 0.0, 1.0)
            out = out * out * (3 - 2 * out)
            out[self._hem_cloth(weights, hip, height)] = 0.0
            legs_rows = [index[f"{part}_{tag}"] for part in ("thigh", "shin") for tag in "ab"]
            moved = parted[legs_rows].sum(0) * (1 - out)
            parted[legs_rows] *= out
            parted[index["torso"]] += moved
        return parted

    def _one_column(self, parted: np.ndarray, index: dict[str, int], height: int) -> None:
        """Two legs seen from the side are one column of cloth down to the shoes. Split down its
        middle by the nearer leg, the halves part with a crack of paper between them when they
        swing: the whole column follows the one leg nearer the eye, and ``_second_leg`` draws the
        other leg whole behind it."""

        rows = {tag: [index[f"thigh_{tag}"], index[f"shin_{tag}"]] for tag in "ab"}
        floor = float(self._ys[self._colour[:, 3] > 128].max())
        cloth = (self._ys < floor - _SHOES * height) & (self._colour[:, 3] > 128)
        weight = {tag: parted[rows[tag]].sum(0) for tag in "ab"}
        cloth &= (weight["a"] + weight["b"]) > 0.5
        if not cloth.any():
            return
        near = "a" if float(weight["a"][cloth].sum()) >= float(weight["b"][cloth].sum()) else "b"
        far = "b" if near == "a" else "a"
        own = cloth & (weight[near] > 0.5)
        theirs = cloth & (weight[far] > 0.5)
        if theirs.sum() >= _BOTH_SEEN * max(int(own.sum()), 1):
            return  # both legs are drawn whole
        for part_row_near, part_row_far in zip(rows[near], rows[far], strict=True):
            parted[part_row_near, cloth] += parted[part_row_far, cloth]
            parted[part_row_far, cloth] = 0.0
        # One leg is thinner than the two together: each row's cloth is drawn narrower about its
        # middle, so the two legs part into two legs, not into two flaps of the same column.
        rowid = self._ys.astype(int)
        for y in np.unique(rowid[cloth]):
            pick = cloth & (rowid == y)
            xs = self._xs[pick]
            mid = float(xs.min() + xs.max()) / 2
            self._xs[pick] = mid + (xs - mid) * _ONE_LEG

    def _hem_cloth(self, weights: np.ndarray, hip: float, height: int) -> np.ndarray:
        """The pixels a little under the hem that are still the coat's own colour: a slanting
        or ragged hem hangs lower on one side, and that flap stays on the body."""

        assert self._hem is not None
        arm = np.zeros(len(self._ys), dtype=bool)
        for name in self.names:
            if name.startswith(("upper", "fore")):
                arm |= weights[self.names.index(name)] > 0.5
        rgb = self._colour[:, :3].astype(np.float64)
        body = (self._ys >= hip) & (self._ys <= self._hem) & ~arm & (self._colour[:, 3] > 128)
        if body.sum() < 20:
            return np.zeros(len(self._ys), dtype=bool)
        cloth = np.median(rgb[body], axis=0)
        near = np.sqrt(((rgb - cloth) ** 2).sum(1))
        below = (self._ys > self._hem) & (self._ys <= self._hem + _HEM_CLOTH * height)
        flap: np.ndarray = below & (near < _CLOTH_NEAR)
        return flap

    def _coat_hem(
        self, weights: np.ndarray, hip: float, knee: float, height: int,
    ) -> float | None:
        """The lowest row of a coat or dress that hangs below the hips, or ``None``: down to the
        hem the drawing (its arms left out) is clearly wider than the legs between knee and shoe.
        Where the fit saw the legs part under it too, the higher of the two: in a side view the two
        trouser legs are one column down to the shoes, which the fit takes for the hem."""

        drawn = self._drawn_hem
        measured = self._measured_hem(weights, hip, knee, height)
        shown = float(self._ys.max()) - drawn if drawn is not None else height
        if measured is None and shown < _SHOW_LEG * height:
            return None  # trousers: the fit's "hem" is only where the two feet join, not a coat
        hem = min(h for h in (drawn, measured, float(height)) if h is not None)
        if hem >= height:
            return None
        if hem - hip < _COAT_BAND * height:
            return None
        return None if self._legs_are_trousers(hem, height) else hem

    def _legs_are_trousers(self, hem: float, height: int) -> bool:
        """A coat or dress is one colour and the legs under it another; where the legs are the
        very colour of the body above, they are trouser legs and the "hem" the rows' widths gave
        is only where the trousers flare."""

        solid = self._colour[:, 3] > 128
        band = solid & (self._ys > hem + 0.03 * height) & (self._ys < hem + 0.09 * height)
        above = solid & (self._ys > hem - 0.15 * height) & (self._ys <= hem)
        if not band.any() or not above.any():
            return False
        rgb = self._colour[:, :3].astype(np.float64)
        gap = np.linalg.norm(np.median(rgb[band], axis=0) - np.median(rgb[above], axis=0))
        return bool(gap < _TROUSER_COLOUR)

    def _measured_hem(
        self, weights: np.ndarray, hip: float, knee: float, height: int,
    ) -> float | None:
        """The hem read off the widths of the rows, or ``None``."""

        arm = np.zeros(len(self._ys), dtype=bool)
        for name in self.names:
            if name.startswith(("upper", "fore")):
                arm |= weights[self.names.index(name)] > 0.5
        span = np.zeros(height)
        for y in range(height):
            xs = self._xs[(self._ys.astype(int) == y) & ~arm]
            span[y] = float(xs.max() - xs.min() + 1) if len(xs) else 0.0
        low, high = int(knee), int(float(self._ys.max()) - _SHOES * height)
        legs = float(np.median(span[low:high])) if high > low else 0.0
        if legs <= 0:
            return None
        wide = np.nonzero(span[int(hip):low] > _COAT_WIDE * legs)[0]
        if len(wide) == 0:
            return None
        return float(int(hip) + int(wide.max()))

    # -- pose ---------------------------------------------------------------------------------
    def _angles(self, seconds: float, travel: float, walk: float, calm: float
                ) -> tuple[dict[str, float], dict[str, float]]:
        told = self.told
        angles: dict[str, float] = {}
        lifts: dict[str, float] = {}
        self._paced = None
        idle = (1 - walk) * calm
        breath = math.sin(2 * math.pi * seconds / _IDLE)
        swings: dict[str, float] = {}
        for index, tag in enumerate("ab"):
            p = (travel / self._cycle + 0.5 * index) % 1.0
            length = self._legs[tag]
            if p < _DUTY:  # on the ground: the foot goes from in front of the hip to behind it
                x = self._reach * (1 - 2 * p / _DUTY)
                lift = 0.0
            else:  # in the air: forward again, eased, lifted in the middle
                q = (p - _DUTY) / (1 - _DUTY)
                x = self._reach * (-1 + 2 * _smooth(q))
                lift = math.sin(math.pi * q)
            hip = walk * math.asin(max(-0.95, min(0.95, x / length)))
            swings[tag] = hip
            angles[f"thigh_{tag}"] = hip
            angles[f"shin_{tag}"] = -0.5 * walk * lift
            lifts[f"shin_{tag}"] = _STEP_UP * length * walk * lift
        for tag in "ab":
            other = "b" if tag == "a" else "a"
            # The arm swings against the leg on its own side (the other one goes forward with it).
            sway = 0.03 * idle * math.sin(
                2 * math.pi * seconds / _IDLE + (0 if tag == "a" else math.pi))
            angles[f"upper_{tag}"] = _ARM / _SWING * 0.85 * swings[other] + sway
            elbow = 0.5 + 0.5 * math.sin(2 * math.pi * travel / self._cycle + 1.2)
            angles[f"fore_{tag}"] = 0.18 * walk * elbow
        if self._gait is not None and walk > 0.0:
            moved = self._mocap(travel / self._cycle, self._gait)
            for name, value in moved.items():
                angles[name] = walk * value + (1 - walk) * angles.get(name, 0.0)
            lifts = {name: 0.0 for name in lifts}
            if self._reach_out:  # legs that lean to their steps (see frame): they do not turn
                self._paced = self._steps(travel, walk)
                for tag in "ab":
                    angles[f"thigh_{tag}"] = -angles.get("torso", 0.0)
                    angles[f"shin_{tag}"] = 0.0
        if self._on_body:  # an arm drawn on the body is part of it until it lifts: no swing
            for tag in "ab":
                angles[f"upper_{tag}"] = angles[f"fore_{tag}"] = 0.0
        head_lean = 0.0
        hip = 0.0
        self._gesturing = False
        self._gesture = ""
        self._amount = 0.0
        told_now = {name: told.get(name, 0.0) for name in _POSES}
        # A thing in the hand is held up before the chest while no other movement is told.
        told_now["carry"] = max((told.get(kind, 0.0) for kind in held.KINDS), default=0.0)
        if told_now["carry"] < 0.05:  # a voice raised (singing) does not wave a hand that holds
            told_now["wave"] = max(told_now["wave"], told.get("call", 0.0))
        if told_now["spray"] > 0.0:  # the hose is up already: only its water is turned on
            told_now["spray"] = max(told_now["spray"], told_now["ready"])
        gesture, amount = max(told_now.items(), key=lambda item: item[1])
        if amount > 0.02:
            tag = self._waver
            bone = self.bones[f"upper_{tag}"]
            vx, vy = bone.b - bone.a
            reach = abs(vx) / max(math.hypot(vx, vy), 1.0)
            lift, bend = _POSES[gesture]
            if self._on_body:
                lift, bend = _POSES_ON_BODY.get(gesture, (lift, bend))
            # An arm already held out lifts less; one that hangs swings forward and up.
            forward = -self._facing * (1 - walk * 0.3)
            upper = forward * math.radians(lift) * (1 - 0.85 * reach)
            fore = forward * math.radians(bend)
            beat = 2 * math.pi * seconds
            if gesture == "wave":
                fore += (_BEAT_ON_BODY if self._on_body else _BEAT) * math.sin(beat * 1.6)
            elif gesture == "stir":  # the hand goes round in small circles
                fore += forward * math.radians(22) * math.sin(beat * 1.5)
                upper += forward * math.radians(6) * math.cos(beat * 1.5)
            elif gesture == "spray":  # the hose kicks a little as the water goes
                fore += forward * math.radians(4) * math.sin(beat * 2.4)
            elif gesture == "write":  # a quick small shake of the wrist
                fore += forward * math.radians(5) * math.sin(beat * 3.2)
            elif gesture in ("listen", "examine"):  # the head bowed to what the tube hears
                head_lean = 0.1 * self._facing
            elif gesture == "pick":  # it bends forward from the hip to reach down
                # Up from the hip: the sign of an arm that hangs down, reversed.
                hip = _PICK_BEND * self._facing
            if gesture == "wave" and self._greet is not None and not self._on_body:
                upper, fore = self._greeting(seconds, tag)  # over the head: a free arm only
            # The arm eases from its walking swing into the gesture, and back.
            angles[f"upper_{tag}"] = amount * upper + (1 - amount) * angles[f"upper_{tag}"]
            angles[f"fore_{tag}"] = amount * fore + (1 - amount) * angles[f"fore_{tag}"]
            self._gesturing = True
            self._gesture = gesture
            self._amount = amount
            # a waving hand holds nothing; any other takes along the thing it holds
            self._arm_ids, self._arm_fore, self._ghost = self._pieces[_PIECE.get(gesture, "tool")]
            head_lean *= amount
            hip *= amount
        self._bowed = hip
        if self._gait is not None and walk > 0.0:  # the mocap leans the body and turns the head
            rest = 0.006 * idle * breath
            angles["torso"] = angles.get("torso", 0.0) + rest + hip
            for tag in "ab":  # it bends at the hip: the legs stay under it, upright
                angles[f"thigh_{tag}"] = angles.get(f"thigh_{tag}", 0.0) - hip
            angles["head"] = angles.get("head", 0.0) - 0.6 * rest + head_lean
            return angles, lifts
        bob = math.sin(2 * math.pi * travel / self._cycle * 2)
        angles["torso"] = 0.02 * walk * bob + 0.006 * idle * breath + hip
        for tag in "ab":  # it bends at the hip: the legs stay under it, upright
            angles[f"thigh_{tag}"] -= hip
        angles["head"] = (-0.6 * angles["torso"] + head_lean
                          + 0.01 * walk * math.sin(2 * math.pi * seconds * 1.1))
        return angles, lifts

    def _delta(self, name: str, dx: float, dy: float) -> float:
        """How far bone ``name`` turns from its drawn rest to point along (``dx``, ``dy``)."""

        turn = math.atan2(dy, dx) - self._rest[name]
        return (turn + math.pi) % math.tau - math.pi

    def _aim(self, name: str, phi: float, hangs_up: bool) -> float:
        """The turn that points bone ``name`` ``phi`` radians from straight down (or up) towards
        the front the drawing faces."""

        ahead = self._facing * math.sin(phi)
        down = -math.cos(phi) if hangs_up else math.cos(phi)
        return self._delta(name, ahead, down)

    def _mocap(self, phase: float, clip: bvh.Clip) -> dict[str, float]:
        """The turns of the body's bones, each from its parent's, at ``phase`` of a gait loop."""

        phi, _ = clip.at(phase)
        absolute: dict[str, float] = {}
        for name in ("torso", "head", "thigh_a", "shin_a", "thigh_b", "shin_b",
                     "upper_a", "fore_a", "upper_b", "fore_b"):
            gain = self._lean if name in ("torso", "head") else _LIMB_GAIN.get(name[:4], 1.0)
            if name[:4] == "thig":
                gain = self._thigh_gain
            if name[:4] in ("thig", "shin"):
                gain *= self._coat_gain
            absolute[name] = self._aim(name, gain * phi[name], name in ("torso", "head"))
        if self._hem is not None:  # short legs under a coat: a knee kicked back reads as a block
            for tag in "ab":
                thigh = absolute[f"thigh_{tag}"]
                absolute[f"shin_{tag}"] = thigh + _COAT_KNEE * (absolute[f"shin_{tag}"] - thigh)
        if self._reach_out:  # legs that lean to their steps stay as drawn: the clip turns none
            for tag in "ab":
                absolute[f"thigh_{tag}"] = absolute[f"shin_{tag}"] = 0.0
        moved: dict[str, float] = {}
        for name, turn in absolute.items():
            parent = self.bones[name].parent
            gap = turn - (0.0 if parent is None else absolute[parent])
            moved[name] = (gap + math.pi) % math.tau - math.pi
            if name[:4] in ("uppe", "fore") and self._held_out[name[-1]] > _HELD_OUT:
                moved[name] = 0.0  # an arm drawn held out (a ladle) stays as drawn: no swing
        # The head hangs from the torso, the thigh and arm from it too; shin and forearm from
        # their own thigh and upper arm: the same parents the drawing's bones have.
        return moved

    def _greeting(self, seconds: float, tag: str) -> tuple[float, float]:
        """The turns of the waving arm's upper bone (from the torso) and forearm (from the upper
        arm): the clip's own beat, lifted over the head."""

        clip = self._greet
        assert clip is not None
        _, lifted = clip.at(seconds / clip.seconds)
        upper = min(lifted[f"upper_{clip.arm}"] + _WAVE_LIFT, math.radians(172))
        fore = min(lifted[f"fore_{clip.arm}"] + _WAVE_LIFT, math.radians(178))
        turn_upper = self._aim(f"upper_{tag}", upper, False)
        turn_fore = self._aim(f"fore_{tag}", fore, False)
        return turn_upper, (turn_fore - turn_upper + math.pi) % math.tau - math.pi

    def _worlds(
        self, angles: dict[str, float], lifts: dict[str, float], rise: float,
    ) -> dict[str, np.ndarray]:
        worlds: dict[str, np.ndarray] = {}
        for name, bone in self.bones.items():
            c, s = math.cos(angles.get(name, 0.0)), math.sin(angles.get(name, 0.0))
            turn = np.eye(3)
            turn[:2, :2] = [[c, -s], [s, c]]
            turn[:2, 2] = bone.a - turn[:2, :2] @ bone.a
            turn[1, 2] -= lifts.get(name, 0.0)
            if name == "torso":
                turn[1, 2] -= rise
                if self._bowed:
                    # Bent at the hip it turns about its hip joints, not about the waist above
                    # them: its legs stay where they stand and its feet do not slide back.
                    joints = (self.bones["thigh_a"].a + self.bones["thigh_b"].a) / 2 - bone.a
                    upright = angles.get(name, 0.0) - self._bowed
                    c0, s0 = math.cos(upright), math.sin(upright)
                    stood = np.array([[c0, -s0], [s0, c0]]) @ joints
                    turn[:2, 2] += stood - turn[:2, :2] @ joints
            worlds[name] = turn if bone.parent is None else worlds[bone.parent] @ turn
        return worlds

    def _arm_points(self, worlds: dict[str, np.ndarray]) -> tuple[np.ndarray, np.ndarray]:
        ids = self._arm_ids
        xs, ys = self._xs[ids], self._ys[ids]
        out_x, out_y = np.zeros_like(xs), np.zeros_like(ys)
        for fore, name in ((False, f"upper_{self._waver}"), (True, f"fore_{self._waver}")):
            pick = self._arm_fore == fore
            m = worlds[name]
            out_x[pick] = m[0, 0] * xs[pick] + m[0, 1] * ys[pick] + m[0, 2]
            out_y[pick] = m[1, 0] * xs[pick] + m[1, 1] * ys[pick] + m[1, 2]
        return out_x, out_y

    def frame(self, seconds: float, distance: float, calm: float = 1.0) -> Image.Image:
        """The figure at this moment. From one drawing of it to another (standing, a step, bent
        down) it goes over a few frames: swapped in one, it would jump."""

        self._look = "rest"
        shown = self._drawn_now(seconds, distance, calm)
        if not self._drawn_poses:
            return shown  # one drawing moved by code: there is nothing to go over between
        if self._look != "step":
            shown = _breathing(shown, seconds, self._floor + self.skin.margin)
        before = self._before
        since, under = -1.0, None
        if before is not None and 0.0 <= seconds - before[0] <= _SEQUENTIAL:
            since, under = before[3], before[4]
            if before[1] != self._look:
                since, under = before[0], before[2]
        if under is not None:
            share = (seconds - since) / _GOES_OVER
            if share < 1.0 and under.size == shown.size:
                shown = _between(under, shown, max(share, 0.0), self._floor + self.skin.margin)
            else:
                under = None
        self._before = (seconds, self._look, shown, since, under)
        return shown

    def _drawn_now(self, seconds: float, distance: float, calm: float) -> Image.Image:
        if self._walk_frames:
            stepping = self._stepping(seconds, distance)
            if stepping is not None:
                return stepping
        width, height = self.size
        if self._last is None or not 0.0 < seconds - self._last[0] <= _SEQUENTIAL:
            self._walk = 0.0  # a frame out of turn (a look ahead, a new scene) starts afresh
            self._gone = abs(distance)
            self._spot = distance
            self._pace, self._stepped = 0.0, None
        elif self._last is not None:
            lapse = seconds - self._last[0]
            moved = abs(distance - self._last[1])
            if moved / lapse / self._cycle > _LEAP:
                # Its way is counted anew (another scene begins): no stride took it there, and
                # the walk it is in goes on as it was.
                self._spot = distance
            else:
                self._stride(seconds, lapse, distance, moved)
        self._last = (seconds, distance)
        # Its feet follow the ground it covers, whatever eases its own motion at a cut
        # (``calm``): one that goes on while that is low would slide on still feet.
        walk = min(max(self._walk, 0.0), 1.0)
        idle = (1 - walk) * min(max(calm, 0.0), 1.0)
        breath = 0.004 * height * idle * max(0.0, math.sin(2 * math.pi * seconds / _IDLE))
        angles, lifts = self._angles(seconds, self._gone, walk, calm)
        bent = self._bent()
        if bent is not None:  # it bends down in its own drawn poses, not tipped over by code
            return bent
        posed = self._posing(seconds, walk)
        if posed is not None:  # its arm is drawn, not bent
            return posed
        if self._as_drawn is not None and not self._gesturing and self._bowed == 0.0:
            return self._as_drawn.copy()  # it stands as it was drawn: nothing is bent
        worlds = self._worlds(angles, lifts, breath)
        if self._gesturing:  # the gesturing arm is a rigid piece over the drawing, not skin
            still = {**angles, f"upper_{self._waver}": 0.0, f"fore_{self._waver}": 0.0}
            arm_x, arm_y = self._arm_points(worlds)
            self._hand = self._grip(worlds)
            worlds = self._worlds(still, lifts, breath)
        else:
            arm_x = arm_y = np.zeros(0)
        new_x = np.zeros_like(self._xs)
        new_y = np.zeros_like(self._ys)
        for index, name in enumerate(self.names):
            m = worlds[name]
            new_x += self._weights[index] * (m[0, 0] * self._xs + m[0, 1] * self._ys + m[0, 2])
            new_y += self._weights[index] * (m[1, 0] * self._xs + m[1, 1] * self._ys + m[1, 2])
        if self._stand is not None:  # drawn in mid-step: it stands with its feet together
            new_x += (1.0 - walk) * self._stand
            if self._stand_down is not None:  # ... and both its shoes flat on the one ground
                new_y += (1.0 - walk) * self._stand_down
        paced = self._paced
        if paced is not None:  # legs that lean to their steps: each foot goes where its step is
            for tag, (aside, _up) in paced.items():
                new_x += aside * self._leans[tag]
        if self._leg_pixels.any():  # the lowest foot stays on the ground the picture stood on
            lower = self._floor - float(new_y[self._leg_pixels].max())
            new_y += lower
            arm_y += lower
            self._hand = self._hand + (0.0, lower)
        if paced is not None:  # the foot on its way is lifted off that ground
            for tag, (_aside, up) in paced.items():
                new_y -= up * self._leans[tag]
        margin = self.skin.margin
        size = (width + 2 * margin, height + 2 * margin)
        base_x = np.floor(new_x + margin).astype(int)[self._order]
        base_y = np.floor(new_y + margin).astype(int)[self._order]
        colour = self._colour[self._order]
        if self._gesturing:
            keep = np.ones(len(colour), bool)
            if self._amount > 0.5:  # the arm is off its place: no copy of it there
                keep &= ~self._ghost[self._order]
            if len(self._hand_at):  # its drawn hand is up with the arm: none hangs at the hip too
                colour[self._hand_at] = self._hand_fill
                keep[self._hand_at] = self._hand_fill[:, 3] > 0
            base_x, base_y, colour = base_x[keep], base_y[keep], colour[keep]
        # The lifted arm goes last, over everything.
        base_x = np.concatenate([base_x, np.floor(arm_x + margin).astype(int)])
        base_y = np.concatenate([base_y, np.floor(arm_y + margin).astype(int)])
        if self._gesturing:
            colour = np.concatenate([colour, self._colour[self._arm_ids]])
        canvas = np.zeros((size[1], size[0], 4), np.float32)
        covered = np.zeros((size[1], size[0]), bool)
        for dy in (0, 1):  # each pixel lands on a 2x2 patch, so a stretched part keeps no gaps
            for dx in (0, 1):
                ix, iy = base_x + dx, base_y + dy
                ok = (ix >= 0) & (ix < size[0]) & (iy >= 0) & (iy < size[1])
                canvas[iy[ok], ix[ok]] = colour[ok]
                covered[iy[ok], ix[ok]] = True
        for _ in range(3):  # close the pinholes
            near = np.zeros_like(canvas)
            count = np.zeros(covered.shape, np.float32)
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    shifted = np.roll(np.roll(covered, dy, 0), dx, 1)
                    near += np.roll(np.roll(canvas, dy, 0), dx, 1) * shifted[..., None]
                    count += shifted
            hole = ~covered & (count >= 5)
            if not hole.any():
                break
            canvas[hole] = near[hole] / count[hole][:, None]
            covered |= hole
        for _ in range(2):  # close the thin seams a stretched, parted leg leaves: ink on both sides
            seam = np.zeros_like(covered)
            for axis in (0, 1):
                before = np.zeros_like(covered)
                after = np.zeros_like(covered)
                for step in (1, 2, 3):
                    before |= np.roll(covered, step, axis)
                    after |= np.roll(covered, -step, axis)
                seam |= before & after
            seam &= ~covered
            if not seam.any():
                break
            near = np.zeros_like(canvas)
            count = np.zeros(covered.shape, np.float32)
            for dy in (-2, -1, 0, 1, 2):
                for dx in (-2, -1, 0, 1, 2):
                    shifted = np.roll(np.roll(covered, dy, 0), dx, 1)
                    near += np.roll(np.roll(canvas, dy, 0), dx, 1) * shifted[..., None]
                    count += shifted
            seam &= count >= 4
            canvas[seam] = near[seam] / count[seam][:, None]
            covered |= seam
        if self._leg_pixels.any():
            self._fill_leg_holes(canvas, covered, new_x, new_y, margin)
        shown = Image.fromarray(np.clip(canvas, 0, 255).astype(np.uint8), "RGBA")
        thing = max(held.KINDS, key=lambda kind: self.told.get(kind, 0.0))
        if self._gesturing and self.told.get(thing, 0.0) > 0.05:
            self._holding(shown, thing, margin)
        if self._gesturing and self._gesture == "stir" and self._amount > 0.05:
            self._holding(shown, held.LADLE, margin, self._amount)  # no hand stirs a pot empty
        if self._gesturing and self._gesture == "examine" and self._amount > 0.05:
            self._listening(shown, margin, worlds)  # nor listens with none
        if self._gesturing and self._gesture in ("spray", "ready") and self._amount > 0.05:
            shown = self._hosing(shown, margin, seconds)
        return shown

    def _fill_leg_holes(
        self, canvas: np.ndarray, covered: np.ndarray, new_x: np.ndarray, new_y: np.ndarray,
        margin: int,
    ) -> None:
        """A bent or turned leg can leave a small hole in the cloth, where the floor then shows
        through as a pale patch. A hole shut in on every side, small enough to be no gap between
        the legs, is filled from the cloth around it."""

        legs = self._leg_pixels
        pad = 6
        x0 = max(int(new_x[legs].min()) + margin - pad, 0)
        x1 = min(int(new_x[legs].max()) + margin + pad, covered.shape[1])
        y0 = max(int(new_y[legs].min()) + margin - pad, 0)
        y1 = min(int(new_y[legs].max()) + margin + pad, covered.shape[0])
        if x1 - x0 < 8 or y1 - y0 < 8:
            return
        free = ~covered[y0:y1, x0:x1]
        reach = np.zeros_like(free)
        reach[0, :] = free[0, :]
        reach[-1, :] = free[-1, :]
        reach[:, 0] = free[:, 0]
        reach[:, -1] = free[:, -1]
        while True:  # the open space: what the outside reaches without crossing the figure
            grown = reach.copy()
            grown[1:, :] |= reach[:-1, :]
            grown[:-1, :] |= reach[1:, :]
            grown[:, 1:] |= reach[:, :-1]
            grown[:, :-1] |= reach[:, 1:]
            grown &= free
            if grown.sum() == reach.sum():
                break
            reach = grown
        shut = free & ~reach
        # only small holes: a hole as large as the gap between two legs is no hole
        limit = _HOLE_AREA * self.size[1] ** 2
        ys, xs = np.nonzero(shut)
        seen = np.zeros_like(shut)
        keep = np.zeros_like(shut)
        for y, x in zip(ys.tolist(), xs.tolist(), strict=True):
            if seen[y, x]:
                continue
            stack, part = [(y, x)], []
            seen[y, x] = True
            while stack:
                cy, cx = stack.pop()
                part.append((cy, cx))
                for ny, nx in ((cy + 1, cx), (cy - 1, cx), (cy, cx + 1), (cy, cx - 1)):
                    if 0 <= ny < shut.shape[0] and 0 <= nx < shut.shape[1] \
                            and shut[ny, nx] and not seen[ny, nx]:
                        seen[ny, nx] = True
                        stack.append((ny, nx))
            if len(part) <= limit:
                for cy, cx in part:
                    keep[cy, cx] = True
        if not keep.any():
            return
        crop = canvas[y0:y1, x0:x1]
        have = covered[y0:y1, x0:x1].copy()
        todo = keep.copy()
        for _ in range(12):
            near = np.zeros_like(crop)
            count = np.zeros(have.shape, np.float32)
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    shifted = np.roll(np.roll(have, dy, 0), dx, 1)
                    near += np.roll(np.roll(crop, dy, 0), dx, 1) * shifted[..., None]
                    count += shifted
            now = todo & (count > 0)
            if not now.any():
                break
            crop[now] = near[now] / count[now][:, None]
            have |= now
            todo &= ~now
        covered[y0:y1, x0:x1] |= keep

    def _under_hand(self, in_hand: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Where the dots of a hand drawn on the body come in the order the figure is painted,
        and what the drawing shows there once the arm has lifted that hand away: the colours
        about it, run in."""

        if not in_hand.any():
            return np.zeros(0, int), np.zeros((0, 4), np.uint8)
        width, height = self.size
        count = len(in_hand)  # the dots of the drawing itself, before a far leg was added
        grid = np.full((height, width), -1, int)
        grid[self._ys[:count].astype(int), self._xs[:count].astype(int)] = np.arange(count)
        hole = np.zeros((height, width), bool)
        hole[grid >= 0] = in_hand[grid[grid >= 0]]
        drawing = np.asarray(self.picture)
        colours = drawing[..., :3].astype(float)
        own = np.sqrt(((colours - np.median(colours[hole], axis=0)) ** 2).sum(2)) < _HAND_OWN
        for _ in range(_HAND_SPUR):  # a thumb too thin to be found with the hand goes with it
            hole |= _a_dot_wider(hole) & own & (grid >= 0)
        for _ in range(_HAND_LINE):  # the line drawn round the hand is painted over with it
            hole = _a_dot_wider(hole)
        hole &= grid >= 0
        ids = grid[hole]
        fill = np.zeros((len(self._xs), 4), np.uint8)
        fill[ids] = _run_in(drawing, hole)[hole]
        at = np.nonzero(np.isin(self._order, ids))[0]
        return at, fill[self._order[at]]

    def _joined_to_arm(self, near: np.ndarray, on_arm: np.ndarray) -> np.ndarray:
        """``near`` without the groups of dots that hang on the arm by nothing but ``near`` ones
        past it: a bit of the coat's front edge, taken for a held tool, would turn with the hand
        as a stray speck. What the hand holds touches the hand itself."""

        width, height = self.picture.size
        grid = np.full((height, width), -1, int)
        grid[self._ys.astype(int), self._xs.astype(int)] = np.arange(len(self._xs))
        mask = np.zeros((height, width), bool)
        mask[self._ys[near & ~on_arm].astype(int), self._xs[near & ~on_arm].astype(int)] = True
        arm = np.zeros((height, width), bool)
        arm[self._ys[near & on_arm].astype(int), self._xs[near & on_arm].astype(int)] = True
        touch = arm.copy()  # the arm, thickened a little: what rests on it is joined to it
        for dy in (-2, -1, 0, 1, 2):
            for dx in (-2, -1, 0, 1, 2):
                touch |= np.roll(np.roll(arm, dy, 0), dx, 1)
        kept = np.asarray(near & on_arm, dtype=bool)
        for group in _blobs(mask):
            if touch.ravel()[group].any():
                kept[grid.ravel()[group]] = True
        return kept

    def bends_with(self, figures: Sequence[Image.Image]) -> bool:
        """Take the drawn poses of bending down (the three figures of the board's bend band:
        standing, half bent, crouched) to show while a picking is told, in place of the lean
        from the hip. ``False`` when they cannot be stood on this figure's feet: the lean is
        kept then."""

        tall = self._floor - float(self._ys.min()) + 1.0
        shoes = (self._leg_pixels & (self._colour[:, 3] > 128)
                 & (self._ys >= self._floor - bend.SOLE * tall))
        found = bend.poses(figures, tall, self._facing > 0) if shoes.any() else None
        if found is None:
            return False
        across = self._xs[shoes] + (self._stand[shoes] if self._stand is not None else 0.0)
        self._feet_x = float(across.min() + across.max()) / 2
        self._bend = found
        return True

    def walks_with(self, sheet: steps.Steps) -> None:
        """Take the eight figures of its drawn walk sheet to show while it goes, in place of
        legs bent by code. It stands as its picture is drawn (a standing figure)."""

        top = float(self._ys.min())
        tall = self._floor - top + 1.0
        self._walk_frames = steps.fitted(sheet, tall, self._facing > 0)
        self._step_cycle = 2.0 * sheet.step * tall
        box = self.picture.getbbox() or (0, 0, *self.size)
        self._head_x = box[0] + steps.head_at(self.picture.crop(box))
        self._stand = self._stand_down = None  # its feet are drawn together already
        margin = self.skin.margin
        self._as_drawn = Image.new("RGBA", (self.size[0] + 2 * margin, self.size[1] + 2 * margin))
        self._as_drawn.paste(self.picture, (margin, margin))

    def gestures_with(self, sheet: Sequence[Image.Image]) -> None:
        """Take the drawn arm poses of its pose sheet to show while its hands do something, in
        place of an arm bent by code. It then stands as the resting one of them, so only the arm
        changes when a gesture begins."""

        top = float(self._ys.min())
        self._drawn_poses = poses.fitted(sheet, self._floor - top + 1.0, self._facing > 0)
        rest = self._drawn_poses["rest"]
        box = self.picture.getbbox() or (0, 0, *self.size)
        head = box[0] + steps.head_at(self.picture.crop(box))
        self._legs_x = head - steps.head_at(rest.picture) + rest.legs
        if self._as_drawn is not None:
            self._as_drawn = self._stood_as(rest)

    def _stood_as(self, pose: poses.Pose) -> Image.Image:
        """``pose`` on the frame's own canvas, its legs where the figure stands."""

        margin = self.skin.margin
        shown = Image.new("RGBA", (self.size[0] + 2 * margin, self.size[1] + 2 * margin))
        left = round(self._legs_x + margin - pose.legs)
        top = round(self._floor + margin + 1 - pose.picture.height)
        shown.alpha_composite(pose.picture, (max(left, 0), max(top, 0)),
                              (max(-left, 0), max(-top, 0)))
        self._hand = np.array([left + pose.hand[0] - margin, top + pose.hand[1] - margin])
        return shown

    def _posing(self, seconds: float, walk: float) -> Image.Image | None:
        """The drawn pose of the gesture told now, with what the hand holds, or ``None`` when no
        pose shows it (it goes, or it leans down to pick a thing up with no pose of bending)."""

        if not self._drawn_poses or not self._gesturing or walk > steps.GOING:
            return None
        gesture, amount = self._gesture, self._amount
        subject = current_subject()
        if gesture == "pick" and self._bend is None and not poses.picks_standing(subject):
            return None
        stopping = self.told.get("stop", 0.0)
        if gesture == "wave" and stopping > 0.02:  # a hand put up to halt somebody does not beat
            gesture, amount = "stop", max(amount, stopping)
        thing = max(held.KINDS, key=lambda kind: self.told.get(kind, 0.0))
        if gesture == "carry" and poses.DRAWN.get(subject or "") == thing:
            gesture = thing
        name = poses.shown_for(gesture, amount, subject)
        drawn = poses.DRAWN.get(subject or "") if name == "hold" else None
        if drawn == "listening_tube" and not self._tube_in_hand:
            name, drawn = "reach", None  # drawn with empty hands: one arm goes out, with a tube
        beats = name == "wave" and gesture == "wave"
        pose = (poses.waving(self._drawn_poses, seconds, amount) if beats
                else self._drawn_poses[name])
        worn: Point | None = None
        if name == "reach" and gesture == "examine" and self._tube_worn is not None:
            pose, worn = self._tube_worn  # the tube it wears is taken up into the hand
        if name == "reach" and gesture == "examine":  # as long an arm as gets to the patient
            drawn_legs = pose.legs
            pose = poses.reached(pose, self._short_of_patient(pose) * min(amount / poses.RAISED, 1))
            if worn is not None:  # (a longer arm needs room before the figure)
                worn = (worn[0] + pose.legs - drawn_legs, worn[1])
        if name != "rest":  # the arm swings up to its pose and down again, never swapped
            tilt = 0.0
            if gesture == "examine":
                tilt = self._to_patient(pose)
            elif gesture == "touch":  # up to the brim of its hat, and a tap on it
                tilt = -_TO_BRIM + _TAPS * math.sin(2 * math.pi * _TAP_BEATS * seconds)
            elif gesture == "show":  # the pointing hand is alive
                tilt = 2.0 * math.sin(2 * math.pi * 0.7 * seconds)
            elif gesture == "stir":  # round and round in the pot
                tilt = _STIRS * math.sin(2 * math.pi * _STIR_BEATS * seconds) - _OVER_POT
            before = pose
            pose = poses.swung(pose, amount, held=drawn is not None, tilt=tilt,
                               rest=self._drawn_poses["rest"])
            if worn is not None:  # (a swung arm needs room before the figure)
                worn = (worn[0] + pose.legs - before.legs, worn[1])
                if not listening.held_out(pose, before):  # the tube goes back on the coat
                    name, pose, worn = "rest", self._drawn_poses["rest"], None
        shown = self._stood_as(pose)
        self._look = "listens" if worn is not None else name
        margin = self.skin.margin
        if name == "rest":
            return shown
        if self.told.get(thing, 0.0) > 0.05 and drawn != thing:
            self._holding(shown, thing, margin)
        if gesture == "pick" and poses.picks_standing(subject):
            # The hand goes up to the stall empty and comes down with what it took.
            self._took = not self.told.get("let_go", 0.0) and (amount > poses.RAISED or (
                getattr(self, "_took", False) and amount >= poses.STARTED))
            if drawn == held.LADLE:  # what it takes lies in the bowl, not on its rim
                inward = _BOWL * self.size[1]
                self._hand = self._hand + np.array([-self._facing * inward, 0.0])
            if self._took:
                self._holding(shown, held.CARROT, margin, 1.0)
        if gesture == "stir" and drawn != held.LADLE:
            self._holding(shown, held.LADLE, margin, amount)
        elif gesture == "examine" and drawn != "listening_tube":
            self._listening(shown, margin, self._worlds(
                dict.fromkeys(self.names, 0.0), {"a": 0.0, "b": 0.0}, 0.0),
                None if worn is None else (
                    self._legs_x + margin - pose.legs + worn[0],
                    self._floor + margin + 1 - pose.picture.height + worn[1]))
        elif gesture in ("spray", "ready"):
            shown = self._hosing(shown, margin, seconds,
                                 self._hose_end(pose) if drawn == "hose" else None)
        return shown

    @cached_property
    def _tube_in_hand(self) -> bool:
        """Whether its drawn pose of holding has the listening tube in the hand."""

        return listening.in_hand(self._drawn_poses["hold"])

    @cached_property
    def _tube_worn(self) -> tuple[poses.Pose, Point] | None:
        """The pose of reaching out with the tube it wears taken up from its coat, and where that
        leaves the collar; ``None`` when none is drawn on it."""

        return listening.taken_up(self._drawn_poses["reach"])

    def _to_patient(self, pose: poses.Pose) -> float:
        """How many degrees lower than drawn the hand with the listening tube is held, so its
        round end lies on the chest of the one examined."""

        if self.patient_at is None:
            return 0.0
        tall = float(self.size[1])
        root = poses.shoulder(pose)
        ahead, up = self.patient_at
        drawn = math.atan2(pose.hand[1] - root[1], max(abs(pose.hand[0] - root[0]), 1.0))
        chest = pose.picture.height - up * tall
        reach = max(ahead * tall - abs(root[0] - pose.legs), 1.0)
        wanted = math.degrees(math.atan2(chest - root[1], reach) - drawn)
        return min(max(wanted, 0.0), _LOWERED_MOST)

    def _short_of_patient(self, pose: poses.Pose) -> float:
        """How many pixels short of the chest of the one examined the hand of ``pose`` stops."""

        if self.patient_at is None:
            return 0.0
        tall = float(self.size[1])
        root = poses.shoulder(pose)
        ahead, up = self.patient_at
        # The patient is told from the middle of the picture, the arm from where its legs stand.
        ahead += self._facing * (self.size[0] / 2 - self._legs_x) / tall
        reach = max(ahead * tall - abs(root[0] - pose.legs), 1.0)
        need = math.hypot(reach, pose.picture.height - up * tall - root[1])
        long = math.hypot(pose.hand[0] - root[0], pose.hand[1] - root[1])
        return min(max(need - long, 0.0), _STRETCH_MOST * long)

    def _hose_end(self, pose: poses.Pose) -> Point:
        """Where the piece of hose drawn in ``pose`` ends behind the person, on the frame's own
        canvas: the hindmost ink between the chest and the knees."""

        margin = self.skin.margin
        ink = np.asarray(pose.picture.getchannel("A")) > 96
        high = ink.shape[0]
        ys, xs = np.nonzero(ink[round(0.45 * high):round(0.85 * high)])
        last = xs.max() if self._facing < 0 else xs.min()
        end = ys[np.abs(xs - last) <= 3]
        inset = 0.02 * high * self._facing
        return (float(self._legs_x + margin - pose.legs + last + inset),
                float(self._floor + margin + 1 - high + round(0.45 * high) + end.mean()))

    def _stepping(self, seconds: float, distance: float) -> Image.Image | None:
        """The drawn step of a figure that goes, its head where it stands and its feet on its
        ground, or ``None`` while it stands. The steps follow the ground alone: what it covers."""

        in_turn = self._last is not None and 0.0 < seconds - self._last[0] <= _SEQUENTIAL
        moved = abs(distance - self._last[1]) / max(self.shown, 1e-3) if (
            in_turn and self._last is not None) else 0.0
        anew = moved > self._step_cycle / 2  # its way is counted anew (a cut): no stop
        if anew:
            moved = 0.0
        # A figure that covers no ground stands, whatever pace it was told: frame after frame
        # on one spot is never a stride held in the air.
        still = self._still + 1 if in_turn and moved < _NO_GROUND and not anew else 0
        self._still = still
        if (self.going <= steps.GOING or self.told.get("pick", 0.0) >= bend.HALF
                or still > _STILL_FRAMES):
            self._walk = 0.0
            self._stood = True
            return None
        if self._stood:  # it sets off with its feet passing each other
            self._gone = self._step_cycle * steps.PASSING[0] / steps.COUNT
            self._stood = False
        # A slow walk takes short steps, not the same long ones in slow motion.
        lapse = seconds - self._last[0] if in_turn and self._last is not None else 0.0
        if moved > 0.0:
            moved = max(moved, min(self.going, 1.0) * self._step_cycle * lapse / _SLOWEST)
        self._gone += moved
        self._last, self._walk = (seconds, distance), 1.0
        # While it has just stopped covering ground its feet pass each other, as when it slows.
        pace = 0.0 if still else self.going
        frame = self._walk_frames[steps.at(self._gone, self._step_cycle, pace)]
        self._look = "step"
        margin = self.skin.margin
        shown = Image.new("RGBA", (self.size[0] + 2 * margin, self.size[1] + 2 * margin))
        left = round(self._head_x + margin - frame.head)
        top = round(self._floor + margin + 1 - frame.picture.height)
        thing = max(held.KINDS, key=lambda kind: self.told.get(kind, 0.0))
        in_hands: tuple[Image.Image, int] | None = None  # its thing drawn in its hands, over the legs
        if (self.told.get(thing, 0.0) > 0.05 and self._drawn_poses
                and poses.DRAWN.get(current_subject() or "") == thing):
            pose = self._drawn_poses["hold"]
            in_hands = poses.walking_with(
                pose, frame.picture, frame.head, steps.head_at(pose.picture))
        picture, wider = (frame.picture, 0) if in_hands is None else in_hands
        shown.alpha_composite(picture, (max(left - wider, 0), max(top, 0)),
                              (max(wider - left, 0), max(-top, 0)))
        self._hand = np.array([left + frame.hand[0] - margin, top + frame.hand[1] - margin])
        if in_hands is None and self.told.get(thing, 0.0) > 0.05:
            self._holding(shown, thing, margin)
        return shown

    def _bent(self) -> Image.Image | None:
        """The drawn pose of bending down for the picking told now, on the frame's own canvas
        with its shoes where the figure stands, or ``None`` (not bending, or no such poses):
        half bent as the hand starts down and as it comes up, crouched while it is at the
        ground. The hand is then the drawn pose's own, and what it holds goes with it."""

        if self._bend is None:
            return None
        amount = self.told.get("pick", 0.0)
        if amount < bend.HALF:
            return None
        pose = self._bend[1 if amount >= bend.LOW else 0]
        self._look = "crouched" if amount >= bend.LOW else "bent"
        margin = self.skin.margin
        shown = Image.new("RGBA", (self.size[0] + 2 * margin, self.size[1] + 2 * margin))
        left = round(self._feet_x + margin - pose.feet)
        top = round(self._floor + margin + 1 - pose.picture.height)
        shown.alpha_composite(pose.picture, (max(left, 0), max(top, 0)),
                              (max(-left, 0), max(-top, 0)))
        self._hand = np.array([left + pose.hand[0] - margin, top + pose.hand[1] - margin])
        thing = max(held.KINDS, key=lambda kind: self.told.get(kind, 0.0))
        if self.told.get(thing, 0.0) > 0.05:
            self._holding(shown, thing, margin)
        return shown

    def _stride(self, seconds: float, lapse: float, distance: float, moved: float) -> None:
        """One frame on in its walk: how far its feet have gone, and how full its stride is."""

        assert self._last is not None
        floor = _CADENCE * self._full
        # Swaying a little about the spot it stands on is no walk: its feet stay together.
        # Only a way that takes it off that spot (which then comes along) is stepped, and one
        # it sets off on at a walking pace from its first frame.
        off = distance - self._spot
        band = _SWAY * self.size[1]
        step = 0.0
        if abs(off) > band or moved / lapse / self._cycle > floor:
            self._spot = distance - math.copysign(min(band, abs(off)), off)
            step = moved
        rate = step / lapse / self._cycle
        # Feet that follow a slow glide step once in many seconds and look planted: below a
        # least cadence they go a little faster than the ground, up to _SLIP times.
        boost = min(_SLIP, floor / rate) if _MOVING * self._full < rate < floor else 1.0
        self._gone += step * boost
        # A slow glide still steps: the feet follow the distance, so a figure that moves at
        # all walks with a real stride (at least _STRIDE_LEAST), never slides on planted feet.
        # One that comes to a stop is no glide: its stride ends with its way, not held wide.
        stopping = rate < floor and self._pace - rate > _STOPS * lapse * self._pace
        target = _smooth(rate / self._full)
        if rate > _MOVING * self._full and not stopping:
            target = max(target, _STRIDE_LEAST)
        self._pace = rate
        goes_on = self._stepped is not None and (
            self._stepped == self._last[0] or seconds - self._stepped <= _GOES_ON)
        if step > 0.0:
            self._stepped = seconds
            if self._walk < _AT_REST and not goes_on:
                return  # a first step is one that goes on: moved for one frame, it stands
            if self._reach_out and self._walk < _AT_REST:
                # Legs that lean set off from feet together: the back foot stays where it
                # stands and the front one steps out (the walk goes on from the next such step).
                turns = self._gone / self._cycle - self._lands - _DUTY / 2
                self._gone += (math.ceil(2 * turns) / 2 - turns) * self._cycle
        coming = _EASE_IN if target > self._walk else _EASE if step > 0.0 else _CLOSE
        self._walk += (target - self._walk) * (1.0 - math.exp(-lapse / coming))
        if self._reach_out and step > 0.0:
            # A shorter stride covers less ground, so its steps come sooner: the foot that
            # stands still goes back as fast as the ground does.
            self._gone += step * boost * (1.0 / min(max(self._walk, _PACE_SHORT), 1.0) - 1.0)

    @property
    def walk_state(self) -> _Walk:
        """How its walk stands (kept and given back round a pose looked at ahead of its time)."""

        return (self._last, self._walk, self._gone, self._spot, self._pace, self._stepped,
                self._still, self._stood, self._before)

    @walk_state.setter
    def walk_state(self, kept: _Walk) -> None:
        (self._last, self._walk, self._gone, self._spot, self._pace, self._stepped,
         self._still, self._stood, self._before) = kept

    @property
    def hand(self) -> tuple[float, float]:
        """Where the hand that gestures was in the last frame, in that frame's own pixels."""

        margin = self.skin.margin
        return float(self._hand[0]) + margin, float(self._hand[1]) + margin

    def _grip(self, worlds: dict[str, np.ndarray]) -> np.ndarray:
        """Where the waving arm's hand is, in the drawing's pixels, in the pose ``worlds``."""

        bone = self.bones[f"fore_{self._waver}"]
        along = bone.b - bone.a
        end = bone.b + along / max(float(np.hypot(*along)), 1.0) * _HELD * self.size[1]
        m = worlds[f"fore_{self._waver}"]
        return np.array([m[0, 0] * end[0] + m[0, 1] * end[1] + m[0, 2],
                         m[1, 0] * end[0] + m[1, 1] * end[1] + m[1, 2]])

    def _listening(
        self, shown: Image.Image, margin: int, worlds: dict[str, np.ndarray],
        worn: Point | None = None,
    ) -> None:
        """A doctor's listening tube in use: from the ears (or the collar where the ``worn`` one
        is) down to the collar, on to the hand and
        out to its round end, which lies on the chest of the one examined (or just past the hand
        when nobody is there). Fades in and out with the arm."""

        def at(name: str, share: float, back: float = 0.0) -> tuple[float, float]:
            bone, m = self.bones[name], worlds[name]
            x, y = bone.a + share * (bone.b - bone.a)
            x -= self._facing * back * self.size[1]
            return (float(m[0, 0] * x + m[0, 1] * y + m[0, 2]) + margin,
                    float(m[1, 0] * x + m[1, 1] * y + m[1, 2]) + margin)

        height = float(self.size[1])
        hand = (float(self._hand[0]) + margin, float(self._hand[1]) + margin)
        # The round end is in the hand, never loose: the arm is what takes it to the patient.
        end = (hand[0] + self._facing * 0.028 * height, hand[1])
        fingers = shown.copy()
        tube = held.listening_tube(
            shown.size, ear=None if worn is not None else at("head", _EAR_UP, _EAR_BACK),
            collar=worn or at("torso", 0.94, -0.04),
            hand=hand, end=end, height=height)
        weight = min(1.0, self._amount * 2) if worn is None else 1.0
        if weight < 1.0:
            tube.putalpha(tube.getchannel("A").point(lambda v: round(v * weight)))
        shown.alpha_composite(tube)
        # The fingers close over it: the hand behind its middle and under it lies on top.
        reach = 0.06 * height
        ys, xs = np.mgrid[0:shown.height, 0:shown.width]
        grip = (np.hypot(xs - hand[0], ys - hand[1]) < reach) & (
            ((xs - end[0]) * self._facing < -0.012 * height) | (ys - end[1] > 0.012 * height))
        fingers.putalpha(Image.fromarray(np.where(grip, np.asarray(fingers.getchannel("A")), 0)
                                         .astype(np.uint8), "L"))
        shown.alpha_composite(fingers)

    def _hosing(self, shown: Image.Image, margin: int, seconds: float,
                drawn: Point | None = None) -> Image.Image:
        """The person that sprays (the arm out level, the water told) holds a firehose: its nozzle
        in the fist with the water shot from it, the hose itself leaving the hand backwards, behind
        the body and away along the ground. Fades in and out with the arm. In a pose that has the
        nozzle ``drawn``, with a piece of hose that ends there, the hose goes on from that end and
        the water comes out of the drawn nozzle, all as solid as the pose."""

        torso = self.bones["torso"]
        behind, front = held.firehose(
            shown.size, grip=(self._hand[0] + margin, self._hand[1] + margin),
            body=margin + float(torso.a[0] + torso.b[0]) / 2, ground=self._floor + margin,
            forward=int(self._facing), height=float(self.size[1]), seconds=seconds,
            land=self._aimed_at(shown.size, margin),
            water=not self.water_off and self._gesture == "spray", drawn=drawn)
        weight = min(1.0, self._amount * 2) if drawn is None else 1.0
        if weight < 1.0:
            for layer in (behind, front):
                layer.putalpha(layer.getchannel("A").point(lambda v: round(v * weight)))
        behind.alpha_composite(shown)
        behind.alpha_composite(front)
        return behind

    def _aimed_at(self, size: tuple[int, int], margin: int) -> tuple[float, float] | None:
        """Where on the posed picture the water comes down: ``spray_to`` is the fire, across from
        the middle of the picture and up (negative) from the ground, in this picture's pixels.
        Only a fire ahead of the person is aimed at."""

        aim = self.spray_to
        if aim is None or aim[0] * self._facing <= 0:
            return None
        return size[0] / 2 + aim[0], self._floor + margin + aim[1]

    def _holding(
        self, shown: Image.Image, kind: str, margin: int, amount: float | None = None,
    ) -> None:
        """Lay the thing the hand holds over the picture, its grip at the hand, fading in and out
        with the words (or with ``amount``, for what is no told thing)."""

        thing, grip = held.picture(kind, self.size[1])
        if self._facing > 0:
            thing = thing.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            grip = (thing.width - grip[0], grip[1])
        weight = min(1.0, (self.told.get(kind, 0.0) if amount is None else amount) * 2)
        if weight < 1.0:
            alpha = thing.getchannel("A").point(lambda v: round(v * weight))
            thing = thing.copy()
            thing.putalpha(alpha)
        at = (round(self._hand[0] + margin - grip[0]), round(self._hand[1] + margin - grip[1]))
        if at[0] >= shown.width or at[1] >= shown.height:
            return
        shown.alpha_composite(thing, (max(at[0], 0), max(at[1], 0)),
                              (max(-at[0], 0), max(-at[1], 0)))


def _crown(figure: Image.Image) -> tuple[float, float] | None:
    """Where the top of the figure is, and the middle of what is just under it (its head): the
    figure without the thin things it holds up."""

    small = figure.getchannel("A").reduce(4)
    solid = np.asarray(small.filter(ImageFilter.MinFilter(5)).filter(ImageFilter.MaxFilter(5)))
    rows = np.flatnonzero((solid > 128).any(axis=1))
    if not len(rows):
        return None
    head = solid[rows[0]:rows[0] + max(1, round(0.2 * (rows[-1] - rows[0])))] > 128
    return 4.0 * float(rows[0]), 4.0 * float(np.nonzero(head)[1].mean())


def _breathing(figure: Image.Image, seconds: float, floor: float) -> Image.Image:
    """A person that stands breathes and sways a little over its feet, whatever its arm does."""

    rise = 1.0 + _BREATH * math.sin(2 * math.pi * seconds / _BREATH_SECONDS)
    lean = _SWAYS * math.sin(2 * math.pi * seconds / _SWAY_SECONDS)
    return figure.convert("RGBa").transform(
        figure.size, Image.Transform.AFFINE,
        (1.0, lean, -lean * floor, 0.0, 1 / rise, floor - floor / rise),
        resample=Image.Resampling.BICUBIC).convert("RGBA")


def _between(before: Image.Image, after: Image.Image, share: float, floor: float) -> Image.Image:
    """The figure on its way from one drawing to another: its head goes from where it was to where
    it will be, over the feet that stand, and half way the one drawing gives way to the other.
    Never both at once: blended, they showed two arms, two ladles and ghost legs."""

    one, two = _crown(before), _crown(after)
    if one is None or two is None or min(floor - one[0], floor - two[0]) < 1:
        return after
    top, side = (a + (b - a) * share for a, b in zip(one, two, strict=True))

    def to(figure: Image.Image, crown: tuple[float, float]) -> Image.Image:
        tall = (floor - crown[0]) / (floor - top)
        lean = (side - crown[1]) / (floor - top)
        # A row at height h over the floor comes from h * tall, shifted by its lean.
        return figure.convert("RGBa").transform(
            figure.size, Image.Transform.AFFINE,
            (1.0, lean, -lean * floor, 0.0, tall, floor - floor * tall),
            resample=Image.Resampling.BILINEAR)

    shown = to(before, one) if share < 0.5 else to(after, two)
    return shown.convert("RGBA")


def _a_dot_wider(mask: np.ndarray) -> np.ndarray:
    """``mask`` with the dots beside its own, up, down, left and right."""

    wider = mask.copy()
    wider[1:] |= mask[:-1]
    wider[:-1] |= mask[1:]
    wider[:, 1:] |= mask[:, :-1]
    wider[:, :-1] |= mask[:, 1:]
    return wider


def _run_in(picture: np.ndarray, hole: np.ndarray) -> np.ndarray:
    """``picture`` (RGBA) with the dots of ``hole`` painted over by what is drawn about them.
    Each takes the dot that lies as far past the hole's edge as it lies inside it, so the
    crayon's own strokes go on over the place and no smooth patch shows there. Where no drawing
    lies to take, it has the mean of its four neighbours, round after round, until the colours
    have run in from every side; where the hole reaches out of the figure it clears as the
    figure does."""

    done = picture.copy()
    ys, xs = np.nonzero(hole)
    if not len(ys):
        return done
    pad = 2
    top, left = int(ys.min()) - pad, int(xs.min()) - pad
    high, wide = int(ys.max()) + pad + 1 - top, int(xs.max()) + pad + 1 - left
    y0, x0 = max(top, 0), max(left, 0)
    y1, x1 = min(top + high, hole.shape[0]), min(left + wide, hole.shape[1])
    own = (slice(y0 - top, y1 - top), slice(x0 - left, x1 - left))
    value = np.zeros((high, wide, 4), np.float32)
    inside = np.zeros((high, wide), bool)
    part = picture[y0:y1, x0:x1].astype(np.float32)
    part[..., :3] *= part[..., 3:] / 255.0  # a colour weighs as much as it is solid
    value[own] = part
    inside[own] = hole[y0:y1, x0:x1]
    core = inside[1:-1, 1:-1]
    rim = np.zeros_like(inside)
    rim[1:-1, 1:-1] = ~core & (inside[:-2, 1:-1] | inside[2:, 1:-1]
                               | inside[1:-1, :-2] | inside[1:-1, 2:])
    value[inside] = value[rim].mean(0) if rim.any() else 0.0
    for _ in range(_RUN_IN):
        mean = (value[:-2, 1:-1] + value[2:, 1:-1] + value[1:-1, :-2] + value[1:-1, 2:]) / 4.0
        value[1:-1, 1:-1][core] = mean[core]
    solid = value[..., 3:]
    value[..., :3] = np.where(solid > 1.0, value[..., :3] * 255.0 / np.maximum(solid, 1.0), 0.0)
    value[..., 3:] = np.where(solid >= 128.0, solid, 0.0)
    crop = done[y0:y1, x0:x1]
    crop[inside[own]] = np.clip(value[own][inside[own]], 0.0, 255.0).astype(np.uint8)
    drawn = (picture[..., 3] >= 128) & ~hole
    edge_y, edge_x = np.nonzero(_a_dot_wider(hole) & drawn)
    if not len(edge_y):
        return done
    nearest = ((ys[:, None] - edge_y[None]) ** 2 + (xs[:, None] - edge_x[None]) ** 2).argmin(1)
    from_y, from_x = 2 * edge_y[nearest] - ys, 2 * edge_x[nearest] - xs
    there = (from_y >= 0) & (from_y < hole.shape[0]) & (from_x >= 0) & (from_x < hole.shape[1])
    there[there] = drawn[from_y[there], from_x[there]]
    there &= done[ys, xs, 3] > 0
    done[ys[there], xs[there], :3] = picture[from_y[there], from_x[there], :3]
    return done


def _blobs(mask: np.ndarray) -> list[np.ndarray]:
    """The 4-connected groups of ``True`` in ``mask``, each as an array of flat indices."""

    height, width = mask.shape
    flat = mask.ravel().copy()
    groups: list[np.ndarray] = []
    for start in np.flatnonzero(flat):
        if not flat[start]:
            continue
        flat[start] = False
        found = [int(start)]
        todo = [int(start)]
        while todo:
            at = todo.pop()
            row, col = divmod(at, width)
            for near, ok in ((at - width, row > 0), (at + width, row < height - 1),
                             (at - 1, col > 0), (at + 1, col < width - 1)):
                if ok and flat[near]:
                    flat[near] = False
                    found.append(near)
                    todo.append(near)
        groups.append(np.array(found))
    return groups


def defringed(picture: Image.Image, rounds: int = 40) -> Image.Image:
    """``picture`` without the white paper that shows between dark strands of its outline.

    A pale, colourless dot goes where the ink around it is dark (a lock of black hair with paper
    between the strands): the dots at the edge round after round, and a small pale patch the
    hair encloses whole. A white coat or hat has no black ink about its edge and is big: it is
    left as it is."""

    rgba = np.array(picture.convert("RGBA"))
    colour = rgba[..., :3].astype(int)
    height = rgba.shape[0]
    pale = (colour.min(2) >= _PAPER) & (colour.max(2) - colour.min(2) <= _PAPER_TINT)
    dark = ((colour.max(2) < _INK) & (rgba[..., 3] > 8)).astype(np.float32)
    box = np.pad(dark, ((_AROUND + 1, _AROUND), (_AROUND + 1, _AROUND))).cumsum(0).cumsum(1)
    span = 2 * _AROUND + 1
    nearby = (box[span:, span:] - box[:-span, span:] - box[span:, :-span]
              + box[:-span, :-span]) / span**2  # the share of ink in the square round a dot
    inked = nearby >= _INKED
    solid = rgba[..., 3] > 8
    alpha = rgba[..., 3].copy()
    loose = pale & solid
    pale = loose & inked
    for _ in range(rounds):
        outside = rgba[..., 3] <= 8
        edge = np.zeros_like(outside)
        edge[1:] |= outside[:-1]
        edge[:-1] |= outside[1:]
        edge[:, 1:] |= outside[:, :-1]
        edge[:, :-1] |= outside[:, 1:]
        peel = pale & edge & ~outside
        if not peel.any():
            break
        rgba[peel, 3] = 0
    gone = np.zeros(rgba.shape[:2], dtype=bool)
    patch, least = _PATCH * height * height, _SPECK * height * height
    width = rgba.shape[1]
    nearby_flat = nearby.ravel()
    for group in _blobs(loose):
        # A small patch of paper in the hair, ringed by ink.
        if least <= len(group) <= patch and nearby_flat[group].mean() >= _RINGED:
            gone[group // width, group % width] = True
    # The grey rim round a cleared patch is paper too: take the light, colourless dots beside it.
    rim = gone.copy()
    for _ in range(_RIM):
        grown = rim.copy()
        grown[1:] |= rim[:-1]
        grown[:-1] |= rim[1:]
        grown[:, 1:] |= rim[:, :-1]
        grown[:, :-1] |= rim[:, 1:]
        rim = grown
    greyish = (colour.min(2) >= _RIM_PAPER) & (colour.max(2) - colour.min(2) <= _PAPER_TINT)
    gone |= rim & greyish & solid
    gone |= loose & (nearby >= _BURIED)
    rgba[gone, 3] = 0
    cloth = _cloth_patches((rgba[..., 3] <= 8) & solid, colour, solid)
    rgba[cloth, 3] = alpha[cloth]
    return Image.fromarray(rgba, "RGBA")


def _cloth_patches(cleared: np.ndarray, colour: np.ndarray, solid: np.ndarray) -> np.ndarray:
    """The cleared dots that are a white coat inside a loop of ink (a stethoscope on the chest),
    not paper in the hair: round such a patch, past its ink, the picture goes on pale and whole."""

    keep = np.zeros_like(cleared)
    width = cleared.shape[1]
    pale = (colour.min(2) >= _PAPER) & (colour.max(2) - colour.min(2) <= _PAPER_TINT)
    dark = colour.max(2) < _INK
    for group in _blobs(cleared):
        rows, cols = group // width, group % width
        inner = np.zeros_like(cleared)
        inner[rows, cols] = True
        band = inner.copy()
        for step in range(_CLOTH_RING):
            grown = band.copy()
            grown[1:] |= band[:-1]
            grown[:-1] |= band[1:]
            grown[:, 1:] |= band[:, :-1]
            grown[:, :-1] |= band[:, 1:]
            band = grown
            if step == _CLOTH_RING // 2:
                near = band.copy()
        ring = band & ~near
        if not ring.any() or (~solid[ring]).mean() > _CLOTH_OPEN:
            continue  # it opens onto the outside: paper at the edge of the hair
        body = ring & solid & ~dark & ~cleared
        if body.sum() >= _CLOTH_OPEN * ring.sum() and pale[body].mean() >= _CLOTH_PALE:
            keep |= inner
    return keep


def detached(picture: Image.Image) -> Image.Image:
    """``picture`` without a part drawn apart from the figure, beside it: the far arm and the
    tool in its hand, cut off from the body, would hang in the air as a second copy of it."""

    rgba = np.array(picture.convert("RGBA"))
    solid = rgba[..., 3] > 8
    near = solid.copy()
    for _ in range(_JOIN):  # a gap of a few pixels does not part two pieces
        grown = near.copy()
        grown[1:] |= near[:-1]
        grown[:-1] |= near[1:]
        grown[:, 1:] |= near[:, :-1]
        grown[:, :-1] |= near[:, 1:]
        near = grown
    parts = sorted(_blobs(near), key=len, reverse=True)
    if len(parts) < 2:
        return picture
    width = rgba.shape[1]
    main = parts[0]
    left, right = (int(edge) for edge in np.percentile(main % width, (2, 98)))
    least = _STRAY * rgba.shape[0] ** 2
    for part in parts[1:]:
        columns = part % width
        beside = float(columns.mean()) > right or float(columns.mean()) < left
        if beside and len(part) >= least:
            rgba[part // width, columns, 3] = 0
    return Image.fromarray(rgba, "RGBA")


def cleaned(picture: Image.Image) -> Image.Image:
    """``picture`` as it is shown: no stray copy of a tool, no paper between the hair."""

    return defringed(detached(filled(picture)))


def coated(picture: Image.Image) -> Image.Image:
    """``picture`` with a white coat put back that the cut-out took whole, its outline open by a
    few dots: the outline is thickened step by step until it closes the coat in. Only a patch
    ringed by colourless lines and cloth is taken, never air between a coloured arm and body."""

    rgba = np.array(picture.convert("RGBA"))
    height, width = rgba.shape[:2]
    rows = np.nonzero((rgba[..., 3] > 8).any(1))[0]
    if not len(rows):
        return picture
    top, bottom = int(rows[0]), int(rows[-1])
    colour = rgba[..., :3].astype(int)
    drab = colour.max(2) - colour.min(2) <= _DRAB

    def grown(mask: np.ndarray, reach: int) -> np.ndarray:
        wide = Image.fromarray(mask.astype(np.uint8) * 255).filter(
            ImageFilter.MaxFilter(2 * reach + 1))
        return np.asarray(wide) > 0

    changed = False
    for reach in range(1, max(2, round(_OPEN_LINE * (bottom - top))) + 1):
        solid = rgba[..., 3] > 8
        for group in _blobs(~grown(solid, reach)):
            ys, xs = group // width, group % width
            if (ys.min() <= reach or xs.min() <= reach or ys.max() >= height - 1 - reach
                    or xs.max() >= width - 1 - reach):
                continue  # the open air round the figure
            if (len(group) < _COAT_LEAST * (bottom - top) ** 2
                    or ys.min() >= bottom - _GAP_LOW * (bottom - top)):
                continue
            patch = np.zeros(solid.shape, dtype=bool)
            patch[ys, xs] = True
            patch = grown(patch, reach + 1) & ~solid
            ring = grown(patch, 3) & solid
            if ring.any() and drab[ring].mean() >= _DRAB_RING:
                rgba[patch] = _PAPER_FILL
                changed = True
    return Image.fromarray(rgba, "RGBA") if changed else picture


def black_haired(picture: Image.Image) -> bool:
    """Whether the head is drawn in black strands: only there does paper show between them."""

    rgba = np.asarray(picture.convert("RGBA"))
    rows = np.nonzero((rgba[..., 3] > 8).any(1))[0]
    if not len(rows):
        return False
    head = rgba[rows[0] : rows[0] + max(1, round(_HEAD_SHARE * (rows[-1] - rows[0])))]
    solid = head[..., 3] > 8
    return bool((solid & (head[..., :3].max(2) < _INK)).sum() >= _BLACK_HAIR * solid.sum())


def filled(picture: Image.Image) -> Image.Image:
    """``picture`` with the paper inside its outline put back: the cut-out takes the white of a
    coat drawn on white paper with the background, and leaves the coat a hollow ring of lines.
    A clear patch closed in on every side is cloth; one low between the feet is a gap."""

    rgba = np.array(picture.convert("RGBA"))
    clear = rgba[..., 3] <= 8
    height, width = clear.shape
    rows = np.nonzero(~clear.all(1))[0]
    if not len(rows):
        return picture
    top, bottom = int(rows[0]), int(rows[-1])
    changed = False
    for group in _blobs(clear):
        ys, xs = group // width, group % width
        if ys.min() == 0 or xs.min() == 0 or ys.max() == height - 1 or xs.max() == width - 1:
            continue  # the open air round the figure
        if ys.min() >= bottom - _GAP_LOW * (bottom - top):
            continue
        rgba[ys, xs] = _PAPER_FILL
        changed = True
    # A patch that a thin crack lets out (the triangle between a collar and a stethoscope) is
    # enclosed once the ink is thickened a little: it is cloth too, when it is small and high.
    solid = ~clear
    thick = solid.copy()
    for dy in range(-_CRACK, _CRACK + 1):
        for dx in range(-_CRACK, _CRACK + 1):
            thick |= np.roll(np.roll(solid, dy, 0), dx, 1)
    for group in _blobs(~thick):
        ys, xs = group // width, group % width
        if ys.min() <= _CRACK or xs.min() <= _CRACK or ys.max() >= height - 1 - _CRACK \
                or xs.max() >= width - 1 - _CRACK:
            continue
        if len(group) > _CRACK_AREA * (bottom - top) ** 2:
            continue
        if ys.max() >= bottom - _GAP_LOW * (bottom - top):
            continue
        # the ring round the patch is cloth, not skin or air: only pale cloth is taken
        open_air = rgba[ys, xs, 3] <= 8
        rgba[ys[open_air], xs[open_air]] = _PAPER_FILL
        changed = True
    return Image.fromarray(rgba, "RGBA") if changed else picture


def build(
    picture: Image.Image, gait: str = "walk", facing: str | None = None, room: float = _ROOM,
) -> AutoPersonRig | None:
    """The skeleton read off ``picture``'s own silhouette, or ``None`` (then the old motion).
    ``gait`` is the mocap clip the legs and arms follow while it goes (``walk`` or ``run``);
    ``facing`` is the way the drawing looks when that is known ("left" or "right"): a shoe
    cannot tell it for a figure whose feet stand together. ``room`` is the margin round the
    picture, of its height: a person who sprays needs more than one who only waves."""

    picture = cleaned(picture)
    joints = fit_person(picture)
    if joints is None:
        return None
    if facing in ("left", "right"):
        joints["facing"] = (-1.0 if facing == "left" else 1.0, 0.0)
    return AutoPersonRig(picture, joints, gait=gait, room=room)
