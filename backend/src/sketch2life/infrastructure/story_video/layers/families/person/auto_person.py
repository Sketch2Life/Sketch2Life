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
from dataclasses import dataclass
from typing import Final

import numpy as np
from PIL import Image

from sketch2life.infrastructure.story_video.layers.families.person import bvh, held
from sketch2life.infrastructure.story_video.layers.families.person.auto_rig import Point, fit_person

_ROOM: Final = 0.3  # margin around the picture, of its height: a raised arm needs it
_SWING: Final = math.radians(24)  # radians the legs swing to either side of straight down
_DUTY: Final = 0.62  # the share of a step cycle a foot stands on the ground
_STEP_UP: Final = 0.05  # how high a swinging foot is lifted, of its leg's length
_ARM: Final = math.radians(15)  # arm swing against the legs
# How far a bone's pull reaches (of the height) and how strongly it claims ink: the body and the
# head are broad, a leg or an arm hugs its own line, and an arm outweighs the body on that line.
_SIGMA: Final = {"tor": 0.10, "hea": 0.11, "thi": 0.045, "shi": 0.045, "upp": 0.04, "for": 0.04}
_BIAS: Final = {"upper_a": 1.6, "upper_b": 1.6, "fore_a": 1.6, "fore_b": 1.6}
# Arm poses the words tell, by the gesture: how far the upper arm lifts forward from hanging, and
# how far the forearm bends on it, in degrees.
_POSES: Final = {
    "wave": (128.0, 0.0),  # the hand over the head, beating
    "hold": (152.0, 0.0),  # the hand held up and still
    "spray": (84.0, 6.0),  # the arm out level, holding the hose on the fire
    "stir": (62.0, 30.0),  # the hand forward at the chest, going round
    "write": (80.0, 52.0),  # the hand forward, the wrist shaking
    "listen": (38.0, 92.0),  # the hand brought to the chest, the head bowed to it
    "pick": (48.0, 24.0),  # the hand reaching forward and down
    "carry": (34.0, 118.0),  # the forearm up at the chest, holding a thing before it
}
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
_JOIN: Final = 4  # a gap this narrow (pixels) between two drawn parts still joins them
_STRAY: Final = 0.0015  # a part of the drawing apart from the figure is a copy when this big
_IDLE: Final = 3.2  # seconds of one breath
# The mocap gait lays its angles on the skeleton; a runner's lean is eased for a child's drawing.
_LEAN_GAIN: Final = {"walk": 1.0, "run": 0.55}
# A real leg swings wider than a child's drawing can bend without its shoe turning flat or tearing.
_LIMB_GAIN: Final = {"thig": 0.6, "shin": 0.3, "uppe": 0.35, "fore": 0.35}
_WAVE_LIFT: Final = math.radians(42)  # the greeting's arm is lifted this much more: over the head
_HELD_OUT: Final = 0.5  # an arm drawn this far out sideways keeps its place while it walks
_FULL_CYCLES: Final = 0.9  # most step cycles a second that count as a full gait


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
    def __init__(
        self, picture: Image.Image, joints: dict[str, Point], *, gait: str = "walk",
    ) -> None:
        self.picture = picture.convert("RGBA")
        width, height = self.picture.size
        self.size = (width, height)
        self.skin = _Skin(margin=int(math.ceil(_ROOM * height)))
        self.told: dict[str, float] = {}
        self._last: tuple[float, float] | None = None
        self._walk = 0.0
        self._gesturing = False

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
        weights = np.stack([
            _BIAS.get(name, 1.0) * np.exp(-(_segment_distance(self._xs, self._ys, bone.a, bone.b)
                                             / (_SIGMA.get(name[:3], 0.05) * height)) ** 2)
            + 1e-6 / (1.0 + _segment_distance(self._xs, self._ys, bone.a, bone.b)) ** 2
            for name, bone in bones.items()
        ])
        weights /= weights.sum(0, keepdims=True)
        self._weights = self._parted_legs(weights, bones, height).astype(np.float32)
        dominant = weights.argmax(0)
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
        self._pieces: dict[bool, tuple[np.ndarray, np.ndarray, np.ndarray]] = {}
        low = (self._ys > bones["torso"].a[1] + 0.04 * height) & (body < 0.14 * height)
        for holds in (False, True):
            fo_now = np.where(tool, np.minimum(fo, reach), fo) if holds else fo
            reached = ((np.minimum(up, fo_now) <= reach) & clear & (self._ys < shoes) & ~on_legs
                       & ~(hem if holds else low))
            near = reached & (self._colour[:, 3] > 128)
            # Black crayon at the shoulder is the hair falling down the back, not the sleeve;
            # what the hand holds, at the other end, may be black and goes with it.
            hair = (self._colour[:, :3].max(1) < _INK) & (up < fo_now)
            near &= ~hair
            ids = np.nonzero(near)[0]
            # The part of that arm which stands out clear of the body: while the arm is lifted
            # away, the drawing must not keep a copy of it hanging where it was.
            ghost = np.zeros(len(self._xs), bool)
            ghost[reached & ~hair & (body > _CLEAR * height)] = True  # faint edges too
            self._pieces[holds] = (ids, (fo_now <= up)[ids], ghost)
        self._arm_ids, self._arm_fore, self._ghost = self._pieces[True]
        self._amount = 0.0
        self._hand = np.zeros(2)
        self._leg_pixels = np.isin(dominant, leg_ids)
        self._floor = (float(self._ys[self._leg_pixels].max()) if self._leg_pixels.any()
                       else float(height))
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
        self._rest = {
            name: math.atan2(float(bone.b[1] - bone.a[1]), float(bone.b[0] - bone.a[0]))
            for name, bone in bones.items()
        }
        if self._gait is not None and self._gait.cycle > 0 and self._gait.leg > 0:
            # The mocap's own stride, scaled by how high this drawing's hips stand: the planted
            # foot then goes back as fast as the ground goes by.
            hip = float(np.mean([bones[f"thigh_{tag}"].a[1] for tag in "ab"]))
            self._cycle = self._gait.cycle * max(self._floor - hip, 1.0) / self._gait.leg
            self._full = min(_FULL_CYCLES, 0.8 / self._gait.seconds)
        else:
            self._gait = None

    def _parted_legs(self, weights: np.ndarray, bones: dict[str, _Bone], height: int) -> np.ndarray:
        """The two legs of a side view overlap in the drawing, and ink between them pulled by both
        smears into a stump when they swing apart. Each leg pixel therefore follows one leg alone;
        above the knee, where the coat hangs over both, it follows the two thighs' mean."""

        index = {name: self.names.index(name) for name in self.names}
        legs = {tag: weights[[index[f"thigh_{tag}"], index[f"shin_{tag}"]]].sum(0) for tag in "ab"}
        share = legs["a"] / np.maximum(legs["a"] + legs["b"], 1e-9)
        sharp = share ** 3 / (share ** 3 + (1 - share) ** 3)  # leans to the nearer leg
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
        return parted

    # -- pose ---------------------------------------------------------------------------------
    def _angles(self, seconds: float, travel: float, walk: float, calm: float
                ) -> tuple[dict[str, float], dict[str, float]]:
        told = self.told
        angles: dict[str, float] = {}
        lifts: dict[str, float] = {}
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
        head_lean = 0.0
        self._gesturing = False
        self._amount = 0.0
        told_now = {name: told.get(name, 0.0) for name in _POSES}
        # A thing in the hand is held up before the chest while no other movement is told.
        told_now["carry"] = max((told.get(kind, 0.0) for kind in held.KINDS), default=0.0)
        if told_now["carry"] < 0.05:  # a voice raised (singing) does not wave a hand that holds
            told_now["wave"] = max(told_now["wave"], told.get("call", 0.0))
        gesture, amount = max(told_now.items(), key=lambda item: item[1])
        if amount > 0.02:
            tag = self._waver
            bone = self.bones[f"upper_{tag}"]
            vx, vy = bone.b - bone.a
            reach = abs(vx) / max(math.hypot(vx, vy), 1.0)
            lift, bend = _POSES[gesture]
            # An arm already held out lifts less; one that hangs swings forward and up.
            forward = -self._facing * (1 - walk * 0.3)
            upper = forward * math.radians(lift) * (1 - 0.85 * reach)
            fore = forward * math.radians(bend)
            beat = 2 * math.pi * seconds
            if gesture == "wave":
                fore += 0.55 * math.sin(beat * 1.6)
            elif gesture == "stir":  # the hand goes round in small circles
                fore += forward * math.radians(22) * math.sin(beat * 1.5)
                upper += forward * math.radians(6) * math.cos(beat * 1.5)
            elif gesture == "spray":  # the hose kicks a little as the water goes
                fore += forward * math.radians(4) * math.sin(beat * 2.4)
            elif gesture == "write":  # a quick small shake of the wrist
                fore += forward * math.radians(5) * math.sin(beat * 3.2)
            elif gesture == "listen":  # the hand to the chest, the head bowed to it
                head_lean = 0.1 * self._facing
            if gesture == "wave" and self._greet is not None:
                upper, fore = self._greeting(seconds, tag)
            # The arm eases from its walking swing into the gesture, and back.
            angles[f"upper_{tag}"] = amount * upper + (1 - amount) * angles[f"upper_{tag}"]
            angles[f"fore_{tag}"] = amount * fore + (1 - amount) * angles[f"fore_{tag}"]
            self._gesturing = True
            self._amount = amount
            # a waving hand holds nothing; any other takes along the thing it holds
            self._arm_ids, self._arm_fore, self._ghost = self._pieces[gesture != "wave"]
            head_lean *= amount
        if self._gait is not None and walk > 0.0:  # the mocap leans the body and turns the head
            rest = 0.006 * idle * breath
            angles["torso"] = angles.get("torso", 0.0) + rest
            angles["head"] = angles.get("head", 0.0) - 0.6 * rest + head_lean
            return angles, lifts
        bob = math.sin(2 * math.pi * travel / self._cycle * 2)
        angles["torso"] = 0.02 * walk * bob + 0.006 * idle * breath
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
            absolute[name] = self._aim(name, gain * phi[name], name in ("torso", "head"))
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
        width, height = self.size
        if self._last is not None and seconds > self._last[0] + 1e-6:
            rate = abs(distance - self._last[1]) / (seconds - self._last[0]) / self._cycle
            self._walk += (_smooth(rate / self._full) - self._walk) * 0.5
        self._last = (seconds, distance)
        walk = min(max(self._walk, 0.0), 1.0) * min(max(calm, 0.0), 1.0)
        idle = (1 - walk) * min(max(calm, 0.0), 1.0)
        breath = 0.004 * height * idle * max(0.0, math.sin(2 * math.pi * seconds / _IDLE))
        angles, lifts = self._angles(seconds, abs(distance), walk, calm)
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
        if self._leg_pixels.any():  # the lowest foot stays on the ground the picture stood on
            lower = self._floor - float(new_y[self._leg_pixels].max())
            new_y += lower
            arm_y += lower
            self._hand = self._hand + (0.0, lower)
        margin = self.skin.margin
        size = (width + 2 * margin, height + 2 * margin)
        base_x = np.floor(new_x + margin).astype(int)[self._order]
        base_y = np.floor(new_y + margin).astype(int)[self._order]
        colour = self._colour[self._order]
        if self._gesturing and self._amount > 0.5:  # the arm is off its place: no copy of it there
            keep = ~self._ghost[self._order]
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
        shown = Image.fromarray(np.clip(canvas, 0, 255).astype(np.uint8), "RGBA")
        thing = max(held.KINDS, key=lambda kind: self.told.get(kind, 0.0))
        if self._gesturing and self.told.get(thing, 0.0) > 0.05:
            self._holding(shown, thing, margin)
        return shown

    def _grip(self, worlds: dict[str, np.ndarray]) -> np.ndarray:
        """Where the waving arm's hand is, in the drawing's pixels, in the pose ``worlds``."""

        bone = self.bones[f"fore_{self._waver}"]
        along = bone.b - bone.a
        end = bone.b + along / max(float(np.hypot(*along)), 1.0) * _HELD * self.size[1]
        m = worlds[f"fore_{self._waver}"]
        return np.array([m[0, 0] * end[0] + m[0, 1] * end[1] + m[0, 2],
                         m[1, 0] * end[0] + m[1, 1] * end[1] + m[1, 2]])

    def _holding(self, shown: Image.Image, kind: str, margin: int) -> None:
        """Lay the thing the hand holds over the picture, its grip at the hand, fading in and out
        with the words."""

        thing, grip = held.picture(kind, self.size[1])
        if self._facing > 0:
            thing = thing.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            grip = (thing.width - grip[0], grip[1])
        weight = min(1.0, self.told.get(kind, 0.0) * 2)
        if weight < 1.0:
            alpha = thing.getchannel("A").point(lambda v: round(v * weight))
            thing = thing.copy()
            thing.putalpha(alpha)
        at = (round(self._hand[0] + margin - grip[0]), round(self._hand[1] + margin - grip[1]))
        if at[0] >= shown.width or at[1] >= shown.height:
            return
        shown.alpha_composite(thing, (max(at[0], 0), max(at[1], 0)),
                              (max(-at[0], 0), max(-at[1], 0)))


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
    return Image.fromarray(rgba, "RGBA")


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

    return defringed(detached(picture))


def build(
    picture: Image.Image, gait: str = "walk", facing: str | None = None,
) -> AutoPersonRig | None:
    """The skeleton read off ``picture``'s own silhouette, or ``None`` (then the old motion).
    ``gait`` is the mocap clip the legs and arms follow while it goes (``walk`` or ``run``);
    ``facing`` is the way the drawing looks when that is known ("left" or "right"): a shoe
    cannot tell it for a figure whose feet stand together."""

    picture = cleaned(picture)
    joints = fit_person(picture)
    if joints is None:
        return None
    if facing in ("left", "right"):
        joints["facing"] = (-1.0 if facing == "left" else 1.0, 0.0)
    return AutoPersonRig(picture, joints, gait=gait)
