"""A person or animal as the told journey draws it: the rig of its clean redraw, walked by code.

The steps are set by the way travelled, so feet do not slide, and they ease in and out with the
pace, so nothing snaps where it stops. Seen from another side it is that redrawn picture, stepping
as one piece.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Final

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

from sketch2life.infrastructure.story_video.layers.core.bend import BendingRig
from sketch2life.infrastructure.story_video.layers.core.picture_library import current_subject
from sketch2life.infrastructure.story_video.layers.core.ride_world import glow, paste
from sketch2life.infrastructure.story_video.layers.families import rig_motion
from sketch2life.infrastructure.story_video.layers.families.walker.jointed import (
    build_jointed,
)

if TYPE_CHECKING:
    from sketch2life.infrastructure.story_video.layers.scene.renderer import LayerRenderer

TALL: Final = 390.0  # the height it stands on the 1280 by 720 frame of the journey
WIDE: Final = 540.0  # and the most it spans
_BASE: Final = 0.6  # of its width: from the hindmost to the foremost foot
_DUTY: Final = 0.75  # the share of a stride a foot is on the ground
_REACH: Final = 0.45  # of a leg's length: how far a foot goes ahead and behind
_STEP_UP: Final = 0.16  # of a leg's length: how high a foot is picked up (held legs)
_CELL: Final = 6  # the size of a warped cell (held legs)
_PINCH: Final = 0.5  # the least and most a grid cell's width is read from
_SPREAD: Final = 1.7
_UNFOLDED: Final = 1.3  # fade width per pixel stepped
_BLEND: Final = 0.12  # of a leg's length: how far beside a leg its movement fades out
_PERSON_STRIDE: Final = 0.5  # of its height: ground covered by one left and one right step
_PERSON_CYCLE: Final = 0.85  # seconds of the rig's own clock for that stride
_PERSON_STEP: Final = 0.7  # of the rig's full step: a higher one folds a short leg
_SHADOW: Final = (30, 28, 24)
_IDLE_RATE: Final = 8  # idle frames a second
_WALKING: Final = 0.3  # how full a step is before the walk frames are played
_BEAT: Final = 1.2  # times a second a told movement is made
_FLAP: Final = 1.8  # ear flaps in a second
_LOOK: Final = 3.0  # seconds to look round and back
_FLICK: Final = (2.2, 0.4)  # seconds: how often a standing animal flicks its ears, and how long
_FACING_US: Final = ("wave", "smile")  # a person's states drawn from the front: turned to, held
# Walked by the model's own drawn walk frames.
SHEET_WALK_SUBJECTS: Final = frozenset({"elephant", "dog", "cat"})
_SWAY: Final = (1.5, 3.2)  # degrees and seconds: a walker that stands is never quite still
# An elephant that stands (to the very last frame) keeps its ears moving most of the time, slowly,
# and sways more: a flick of 0.4 s in 2.2 s left whole seconds of a still picture.
_ELEPHANT_FLICK: Final = (3.0, 2.2)  # seconds: the period, and how long of it the ears swing
_ELEPHANT_SWAY: Final = (2.6, 3.6)
# A cat's drawn walk is played by the ground it covers, not by its rig's leg length (which left the
# frames almost on one picture): one run of the sheet's frames per this share of its height.
_CAT_STRIDE: Final = 0.45
_IDLE_FLAP: Final = 0.9  # ear swings in a second while it only stands


@dataclass(frozen=True)
class _Gait:
    """Where each foot is, by the number of strides walked (the rig asks as it asks a walk)."""

    reach: float  # pixels of the drawing ahead of and behind where the foot stands
    amount: float  # 0 standing, 1 in full stride
    speed: float = 1.0
    moving_seconds: float = 1e9

    def body(self, strides: float) -> float:
        return 0.0

    def foot(self, leg: int, strides: float) -> tuple[float, float]:
        at = (strides + (leg % 2) * 0.5 + (leg // 2) * 0.25) % 1
        if at < _DUTY:  # on the ground, going back as fast as the body goes on
            offset, lift = 1 - 2 * at / _DUTY, 0.0
        else:
            share = (at - _DUTY) / (1 - _DUTY)
            offset, lift = -math.cos(math.pi * share), math.sin(math.pi * share) ** 2
        return offset * self.reach * self.amount, lift * self.amount


def _unfolded(source: np.ndarray) -> np.ndarray:
    """Where each grid corner is read from, kept running one way along a row: where two legs
    pull against each other the picture would otherwise fold over and show a part twice."""

    low, high = _CELL * _PINCH, _CELL * _SPREAD
    ahead, back = source.copy(), source.copy()
    for column in range(1, source.shape[1]):
        last = ahead[:, column - 1]
        ahead[:, column] = np.clip(source[:, column], last + low, last + high)
    for column in range(source.shape[1] - 2, -1, -1):
        last = back[:, column + 1]
        back[:, column] = np.clip(source[:, column], last - high, last - low)
    return np.asarray((ahead + back) / 2)


def _stepped(still: Image.Image, rig: BendingRig, gait: _Gait, strides: float) -> Image.Image:
    """The legs of a drawing that could not be cut into parts, stepped without cutting it: the
    picture below the hips is bent, each leg its own way, fading out beside it. Nothing comes
    apart and no paper shows where a leg was.
    """

    forward = -1.0 if rig.facing == "left" else 1.0
    legs = sorted((piece for piece in rig.pieces if piece.kind == "leg"),
                  key=lambda piece: piece.pivot[0])
    moves = []
    for position, piece in enumerate(legs):
        offset, lift = gait.foot(rig.gait[position] if rig.gait else position, strides)
        bounds = piece.image.getbbox()
        if bounds is None:
            continue
        level = max(piece.pivot[1], piece.origin[1]) + min(6.0, 0.10 * piece.length)
        moves.append((
            piece.origin[0] + bounds[0] + rig.pad, piece.origin[0] + bounds[2] + rig.pad,
            level + rig.pad, max(1.0, piece.pivot[1] + 0.9 * piece.length - level),
            forward * offset, _STEP_UP * piece.length * lift,
            # Never narrower than the step itself, or the picture folds and shows twice.
            max(1.0, _BLEND * piece.length, _UNFOLDED * abs(offset)),
        ))
    if not moves:
        return still
    across = np.arange(0, still.width + _CELL, _CELL, dtype=np.float64)
    down = np.arange(0, still.height + _CELL, _CELL, dtype=np.float64)
    x, y = np.meshgrid(across, down)
    total, dx, dy = np.zeros(x.shape), np.zeros(x.shape), np.zeros(x.shape)
    for left, right, level, tall, ahead, raised, blend in moves:
        near = np.clip(1 - np.maximum(np.maximum(left - x, x - right), 0) / blend, 0, 1)
        share = np.clip((y - level) / tall, 0, 1)
        eased = np.clip(share / 0.3, 0, 1)
        eased = eased * eased * (3 - 2 * eased)
        total += near
        dx += near * eased * share * ahead
        dy += near * share * share * raised
    x = _unfolded(x - dx / np.maximum(total, 1))
    y = y + dy / np.maximum(total, 1)
    mesh = []
    for row in range(len(down) - 1):
        for column in range(len(across) - 1):
            corners = ((row, column), (row + 1, column), (row + 1, column + 1), (row, column + 1))
            mesh.append((
                (column * _CELL, row * _CELL, (column + 1) * _CELL, (row + 1) * _CELL),
                tuple(float(v) for at in corners for v in (x[at], y[at])),
            ))
    return still.convert("RGBa").transform(
        still.size, Image.Transform.MESH, mesh, Image.Resampling.BICUBIC,
    ).convert("RGBA")


@dataclass(frozen=True)
class WalkerFrames:
    """The drawn key frames of the character sheet, facing left, all aligned at the feet: the
    walk cycle, and one picture for each state (``stand`` among them)."""

    walk: tuple[Image.Image, ...]
    states: Mapping[str, Image.Image]
    idle: tuple[Image.Image, ...] = ()  # standing with the tail swaying and a blink, on a loop

    def shows(self, moving: float, seconds: float, acts: Mapping[str, float]) -> bool:
        """Whether these frames have the picture for this moment. Without walk frames (the steps
        are worked out by code) they have only the states the words tell, and an elephant's
        idle ear flick; everything else is left to the code."""

        if self.walk or (acts.get("call") and "trunk" in self.states):
            return True
        if moving > _WALKING:
            return False
        if any(acts.get(name, 0.0) > 0.5 for name in self.states if name != "stand"):
            return True
        return (current_subject() == "elephant" and "ears" in self.states
                and seconds % _ELEPHANT_FLICK[0] < _ELEPHANT_FLICK[1])

    def picture(
        self, strides: float, moving: float, seconds: float, acts: Mapping[str, float],
    ) -> tuple[Image.Image, float]:
        """The key frame to show and the height its sheet was drawn standing at."""

        flaps = "ears" in self.states and acts.get("ears", 0.0) > 0.5
        wide = "ears" in self.states and current_subject() == "elephant"
        if wide and moving <= _WALKING and not acts.get("call") and (
                flaps or (acts.get("ears", 0.0) < 0.2
                          and seconds % _ELEPHANT_FLICK[0] < _ELEPHANT_FLICK[1])):
            # Its ears swing out and in: the drawn pictures of the standing figure and of the
            # one with its ears spread, so no ear is cut from one drawing and set on another.
            rate = _FLAP if flaps else _IDLE_FLAP
            spread = 0.5 - 0.5 * math.cos(2 * math.pi * rate * seconds) > 0.45
            return self.states["ears"] if spread else self.states["stand"], _middle(
                (self.states["stand"],))
        if wide:
            flaps = False  # on the move the sheet's own steps are shown, nothing cut on to them
        if acts.get("call") and "trunk" in self.states:  # held up for as long as it calls
            held = self.states["trunk"]
            if flaps:
                held = _flapped(held, self.states["stand"], self.states["ears"], seconds)
            return held, _middle((self.states["stand"],))

        if moving > _WALKING:
            step = self.walk[int(strides * len(self.walk)) % len(self.walk)]
            if flaps:  # it waves its ears as it goes
                step = _flapped(step, self.states["stand"], self.states["ears"], seconds)
            return step, _middle(self.walk)
        stand = self.states["stand"]
        if acts.get("drink", 0.0) > 0.5 and "drink" in self.states:  # its trunk at its mouth
            return self.states["drink"], _middle((stand,))
        name, weight = max(
            ((name, acts.get(name, 0.0)) for name in self.states if name != "stand"),
            key=lambda told: told[1], default=("stand", 0.0),
        )
        if name in _FACING_US and 0.2 < weight < 0.8:  # turning round, like a sheet of paper
            key = self.states[name] if weight > 0.5 else stand
            narrow = min(1.0, 0.6 + abs(weight - 0.5) / 0.3 * 0.4)
            size = (max(1, round(key.width * narrow)), key.height)
            return key.resize(size, Image.Resampling.BICUBIC), _middle((stand,))
        if name in _FACING_US and weight > 0.5:  # flicking between two sides reads as a jump
            return self.states[name], _middle((stand,))
        if flaps:  # a flap is quick, and wide enough to be seen
            return _flapped(stand, stand, self.states["ears"], seconds), _middle((stand,))
        # A told movement goes there and back; a still picture held for long looks frozen.
        if weight > 0.5 and math.sin(2 * math.pi * _BEAT * seconds) > -0.5:
            return self.states[name], _middle((stand,))
        if weight < 0.2 and "ears" in self.states and seconds % _FLICK[0] < _FLICK[1]:
            return _flapped(stand, stand, self.states["ears"], seconds), _middle((stand,))
        if self.idle:
            return self.idle[int(seconds * _IDLE_RATE) % len(self.idle)], _middle((stand,))
        return stand, _middle((stand,))


def _ear(stand: Image.Image, ears: Image.Image) -> tuple[int, int, int, int] | None:
    """Where the ear is: the largest patch in which the two drawings differ."""

    if stand.size != ears.size:
        return None
    small = (max(1, stand.width // 4), max(1, stand.height // 4))
    one, two = (np.asarray(Image.alpha_composite(Image.new("RGBA", p.size, (255, 255, 255, 255)),
                                                 p.convert("RGBA")).convert("L").filter(
        ImageFilter.BoxBlur(6)).resize(small), np.float32) for p in (stand, ears))
    left = np.abs(one - two) > 9
    best: list[tuple[int, int]] = []
    while left.any():
        seed = tuple(int(v) for v in np.argwhere(left)[0])
        left[seed] = False
        found, at = [seed], 0
        while at < len(found):
            row, column = found[at]
            at += 1
            for r, c in ((row + 1, column), (row - 1, column), (row, column + 1),
                         (row, column - 1)):
                if 0 <= r < left.shape[0] and 0 <= c < left.shape[1] and left[r, c]:
                    left[r, c] = False
                    found.append((r, c))
        best = max(best, found, key=len)
    if len(best) < 20:
        return None
    rows, columns = zip(*best, strict=True)
    return 4 * min(columns), 4 * min(rows), 4 * max(columns) + 4, 4 * max(rows) + 4


# Where the front ear is in the standing picture of a subject whose spread-ear figure is drawn at
# another size (so the two drawings differ everywhere): shares of the figure's own box.
_KNOWN_EARS: Final = {"elephant": (0.25, 0.0, 0.47, 0.5)}
_EAR_SHARES: dict[int, tuple[Image.Image, tuple[float, float, float, float] | None]] = {}


def _ear_share(stand: Image.Image, ears: Image.Image) -> tuple[float, float, float, float] | None:
    """Where the ear is, as shares of the standing figure's own box (found once)."""

    held = _EAR_SHARES.get(id(stand))
    if held is not None and held[0] is stand:
        return held[1]
    share = _KNOWN_EARS.get(current_subject())
    box = stand.getbbox()
    found = _ear(stand, ears) if share is None else None
    if found is not None and box is not None:
        wide, high = box[2] - box[0], box[3] - box[1]
        share = ((found[0] - box[0]) / wide, (found[1] - box[1]) / high,
                 (found[2] - box[0]) / wide, (found[3] - box[1]) / high)
    _EAR_SHARES[id(stand)] = (stand, share)
    return share


def _filled(patch: Image.Image) -> Image.Image:
    """``patch`` with the small holes of its drawing closed in the paper's grey."""

    alpha = patch.getchannel("A")
    closed = alpha.filter(ImageFilter.MaxFilter(13)).filter(ImageFilter.MinFilter(13))
    gained = ImageChops.subtract(closed, alpha).point(lambda value: 255 if value > 40 else 0)
    paper = Image.new("RGBA", patch.size, (230, 230, 228, 255))
    out = patch.copy()
    out.paste(paper, mask=gained)
    return out


def _flapped(
    under: Image.Image, stand: Image.Image, ears: Image.Image, seconds: float,
) -> Image.Image:
    """``under`` with its own ear swung out from the front edge and back: the ear is the
    figure's own drawing (any pose), so no other drawing's ear shows."""

    share = _ear_share(stand, ears)
    box = under.getbbox()
    if share is None or box is None:
        return under
    open_ = 0.5 - 0.5 * math.cos(2 * math.pi * _FLAP * seconds)
    wide, high = box[2] - box[0], box[3] - box[1]
    left, top = round(box[0] + share[0] * wide), round(box[1] + share[1] * high)
    right, bottom = round(box[0] + share[2] * wide), round(box[1] + share[3] * high)
    if right - left < 8 or bottom - top < 8:
        return under
    ear = under.convert("RGBA").crop((left, top, right, bottom))
    ear = _filled(ear)  # no speck of the meadow shows through the swung-out ear
    round_ = Image.new("L", ear.size)
    ImageDraw.Draw(round_).ellipse((0, 0, ear.width - 1, ear.height - 1), fill=255)
    ear.putalpha(ImageChops.multiply(ear.getchannel("A"), round_.filter(ImageFilter.GaussianBlur(2))))
    ear = ear.resize((round(ear.width * (1 + 0.4 * open_)), round(ear.height * (1 + 0.06 * open_))),
                     Image.Resampling.BICUBIC)
    flapped = under.convert("RGBA").copy()
    flapped.alpha_composite(ear, (left, max(0, top - (ear.height - (bottom - top)) // 2)))
    return flapped


def _looking(seconds: float) -> int:
    """Where a walker that looks round is looking: ahead (1), to us (0) or behind (-1)."""

    side = math.sin(2 * math.pi * seconds / _LOOK)
    return 0 if abs(side) < 0.6 else (1 if side > 0 else -1)


def _standing(acts: Mapping[str, float], seconds: float) -> tuple[float, bool, float]:
    """How a standing walker leans, whether it has looked round, and how narrow it is while it
    turns."""

    if acts.get("around", 0.0) > 0.5:  # looks one way, to us, then the other
        return 0.0, _looking(seconds) < 0, 1.0
    if acts.get("wave", 0.0) > 0.5:
        return 3.0 * math.sin(2 * math.pi * 1.6 * seconds), False, 1.0
    if acts.get("nod", 0.0) > 0.5:  # bows forward and comes up again
        return 4.0 * max(0.0, math.sin(2 * math.pi * _BEAT * seconds)), False, 1.0
    degrees, period = _ELEPHANT_SWAY if current_subject() == "elephant" else _SWAY
    return degrees * math.sin(2 * math.pi * seconds / period), False, 1.0


def _middle(pictures: tuple[Image.Image, ...]) -> float:
    return float(np.median([picture.getbbox()[3] - picture.getbbox()[1]  # type: ignore[index]
                            for picture in pictures]))


class WalkerMover:
    """``renderer`` holds the redraw facing left (or to the front), built for the journey's
    frame; ``views`` are its other redrawn sides, facing left. With ``frames`` the drawn key
    frames are played and nothing of the drawing is bent."""

    walks = True
    # Where the nose is on the frame last drawn, for its label; only a pet's rig knows it.
    nose_spot: tuple[float, float] | None = None
    going = 0.0  # how full its stride is on the frame now drawn

    def __init__(
        self, renderer: LayerRenderer, views: Mapping[str, Image.Image] | None = None,
        frames: WalkerFrames | None = None,
    ) -> None:
        self.frames = frames
        # A drawn sheet may stand another way than the child drew it (turned to its side).
        self.redrawn_pose = frames is not None
        self.renderer = renderer
        self.views = dict(views or {})
        self.subject = renderer._subject
        # A skeleton read off the subject's own silhouette bends the whole drawing: the cut-out
        # jointed pieces, whose seams show, are not used for it.
        self.jointed = (None if rig_motion.skeleton_posed(renderer)
                        else build_jointed(self.subject, renderer._rig))
        self.height = float(self.subject.height)
        self.width = float(self.subject.width)
        self.base = self.width * _BASE
        # Where the soles are under the middle of the subject, as it stands.
        rest = self._posed(0.0, 0.0, 0.0, 0.0)
        bounds = rest.getbbox()
        bottom = rest.height if bounds is None else bounds[3]
        self._sole = bottom - (rest.height - self.subject.height) / 2

    def has_view(self, name: str) -> bool:
        # An animal's three-quarter redraw spreads both ears beside its body and reads as a
        # second head, so it turns straight from its side to its front.
        rig = self.renderer._rig
        if name == "three_quarter_front" and rig is not None and rig.family == "legs" and (
            current_subject() not in ("dog", "cat")):
            return False
        return name == "side" or name in self.views

    def view_width(self, name: str, tall: float) -> float:
        picture = self.views.get(name)
        if picture is None:
            return self.width * tall / self.height
        return picture.width * tall / picture.height

    def _stride(self) -> float:
        """Ground covered by one stride, in pixels of the subject."""

        rig = self.renderer._rig
        if self.jointed is not None:
            return self.jointed.stride
        if rig is not None and rig.family == "legs":
            return max(2 * _REACH * rig.leg_length / _DUTY, 1.0)
        return _PERSON_STRIDE * self.height

    def _own_joints(self) -> bool:
        """Whether the subject has fixed joints of a walking animal kept for it that pose its
        picture (its skeleton, never the cut-out pieces of the old rig, whose seams show)."""

        if rig_motion.skeleton_posed(self.renderer):
            return True
        kept = self.renderer.rig
        return (bool(kept) and kept.get("class") == "quadruped"
                and rig_motion._driver(self.renderer) is not None)

    def _posed(self, strides: float, amount: float, act: float, seconds: float) -> Image.Image:
        rig = self.renderer._rig
        if rig is None:
            return self.subject
        if rig.family == "person" and isinstance(rig, BendingRig):
            clock = strides * _PERSON_CYCLE if amount else seconds
            return rig.person_motion(clock, amount * _PERSON_STEP, act)
        if rig.family != "legs":
            return self.subject
        gait: Any = None if amount <= 1e-3 else _Gait(_REACH * rig.leg_length, amount)
        if isinstance(rig, BendingRig) and rig.held:
            still = rig.walking(None, strides, tail_seconds=seconds, tail_amount=0.5 * amount)
            return still if gait is None else _stepped(still, rig, gait, strides)
        if isinstance(rig, BendingRig):
            return rig.walking(gait, strides, tail_seconds=seconds, tail_amount=0.5 * amount)
        return rig.walking(gait, strides)

    def draw(
        self, frame: Image.Image, x: float, ground: float, *, view: str = "side",
        travelled: float = 0.0, bob: float = 0.0, tall: float | None = None,
        head: float = 0.0, tail: float = 0.0, beam: bool = False, mirrored: bool = False,
        moving: float = 0.0, act: float = 0.0, seconds: float = 0.0,
        gestures: Mapping[str, float] | None = None,
    ) -> None:
        """``moving`` (0 to 1) is how full its stride is and ``act`` how far it greets. It has
        no lamps and no engine, so ``head``, ``tail``, ``beam`` and ``bob`` are not for it."""

        tall = self.height if tall is None else tall
        self.going = moving
        scale = tall / self.height
        strides = travelled / (self._stride() * scale)
        picture = self.views.get(view) if view != "side" else None
        hop = moving * abs(math.sin(2 * math.pi * strides)) * 0.025 * tall
        lean = 0.0
        fixed = None
        frames = self.frames
        if frames is not None and not frames.shows(
                moving, seconds, gestures if gestures is not None else {"wave": act}):
            frames = None
        if picture is None and frames is not None:
            acts = gestures if gestures is not None else {"wave": act}
            if (moving > _WALKING and all(weight <= 0.2 for weight in acts.values())
                    and "stand" in self.frames.states
                    and current_subject() not in SHEET_WALK_SUBJECTS):
                # Walking: its fixed joints move the standing picture.
                stand = self.frames.states["stand"]
                high = self.height / _middle((stand,))
                fixed = rig_motion.walker_pose(
                    self, stand, travelled / max(scale * high, 1e-6), seconds,
                )
        elif (picture is None and frames is None and self.jointed is None
              and self._own_joints()):
            # No drawn frames and no cut-out rig: the joints kept for this subject, laid on its
            # picture, pose it standing (ears, trunk, tail) and walking (legs).
            stand = self.subject
            high = self.height / _middle((stand,))
            fixed = rig_motion.walker_pose(
                self, stand, travelled / max(scale * high, 1e-6), seconds,
                gestures if gestures is not None else {"wave": act}, own_rig=True,
            )
        if fixed is not None:
            posed_stand, sole = fixed
            layer = posed_stand.resize(
                (max(1, round(posed_stand.width * high)), max(1, round(posed_stand.height * high))),
                Image.Resampling.LANCZOS,
            )
            sole, hop = sole * high, 0.0
        elif picture is None and frames is not None:
            acts = gestures if gestures is not None else {"wave": act}
            held = self.__dict__.get("_fixed_rig")
            cycle = float(getattr(held[1], "cycle_length", 0.0) or 0.0) if held else 0.0
            if cycle > 0 and "stand" in self.frames.states:
                # The drawn steps keep the same pace as the rig's: one cycle per its stride,
                # so the feet do not slide over the ground.
                per = self.height / _middle((self.frames.states["stand"],))
                strides = travelled / max(scale * per, 1e-6) / cycle
            if current_subject() == "cat":
                strides = travelled / max(_CAT_STRIDE * tall, 1.0)
            key, standing = self.frames.picture(strides, moving, seconds, acts)
            high = self.height / standing
            layer = key.resize(
                (max(1, round(key.width * high)), max(1, round(key.height * high))),
                Image.Resampling.LANCZOS,
            )
            sole, hop = float(layer.height), 0.0
            if moving <= _WALKING:
                lean, turned, narrow = _standing(acts, seconds)
                mirrored = mirrored != turned
                if narrow < 1.0:
                    size = (max(1, round(layer.width * narrow)), layer.height)
                    layer = layer.resize(size, Image.Resampling.BICUBIC)
        elif picture is None and self.jointed is not None:
            acts = gestures if gestures is not None else {"wave": act}
            layer = self.jointed.pose(strides, moving, seconds, acts)
            hop = 0.0
            sole = self._sole + (layer.height - self.subject.height) / 2
        elif picture is None:
            layer = self._posed(strides, moving, act, seconds)
            if self.renderer._rig is None or self.renderer._rig.family not in ("legs", "person"):
                lean = 3.0 * moving * math.sin(2 * math.pi * strides)
            else:
                hop = 0.0  # its own legs lift it
            # The rig's picture has spare room round the subject, the same above and below.
            sole = self._sole + (layer.height - self.subject.height) / 2
        else:
            high = self.height * (0.95 if current_subject() == "police_officer" else 1.0)
            layer = picture.resize(
                (max(1, round(picture.width * high / picture.height)), round(high)),
                Image.Resampling.LANCZOS,
            )
            sole = float(layer.height)
            lean = 2.0 * moving * math.sin(math.pi * seconds * 3)
            hop = moving * abs(math.sin(math.pi * seconds * 3)) * 0.02 * tall
        # Apply subpixel breathing before reducing the picture to its size in the place.
        breath = 0.018 * (1 - moving) * (1 - math.cos(math.tau * seconds / 1.9)) / 2
        if breath > 1e-4:
            stretch = 1 / (1 - breath)
            layer = layer.transform(
                layer.size, Image.Transform.AFFINE, (1, 0, 0, 0, stretch, sole * (1 - stretch)),
                Image.Resampling.BICUBIC,
            )
        middle = layer.width / 2
        if abs(scale - 1) > 1e-3:
            layer = layer.resize(
                (max(1, round(layer.width * scale)), max(1, round(layer.height * scale))),
                Image.Resampling.BICUBIC,
            )
            sole, middle = sole * scale, middle * scale
        if abs(lean) > 0.05:
            if moving <= _WALKING:
                # Shift the upper body over the feet without tipping either foot up.
                slope = math.tan(math.radians(lean))
                pad = math.ceil(abs(slope) * layer.height)
                layer = layer.transform(
                    (layer.width + 2 * pad, layer.height), Image.Transform.AFFINE,
                    (1, slope, -pad - slope * sole, 0, 1, 0), Image.Resampling.BICUBIC,
                )
                middle += pad
            else:
                layer = layer.rotate(lean, Image.Resampling.BICUBIC, center=(middle, sole))
        if mirrored:
            layer = layer.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            middle = layer.width - middle
        width = self.view_width(view, tall)
        glow(frame, x, ground - 2, width * 0.42, max(6.0, tall * 0.035), _SHADOW, 0.34, 6)
        paste(frame, layer, x - middle, ground - sole - hop)


__all__ = ["TALL", "WIDE", "WalkerFrames", "WalkerMover"]
