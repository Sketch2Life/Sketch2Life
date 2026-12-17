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
from PIL import Image

from sketch2life.infrastructure.story_video.layers.core.bend import BendingRig
from sketch2life.infrastructure.story_video.layers.core.ride_world import glow, paste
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


class WalkerMover:
    """``renderer`` holds the redraw facing left (or to the front), built for the journey's
    frame; ``views`` are its other redrawn sides, facing left."""

    walks = True

    def __init__(
        self, renderer: LayerRenderer, views: Mapping[str, Image.Image] | None = None,
    ) -> None:
        self.renderer = renderer
        self.views = dict(views or {})
        self.subject = renderer._subject
        self.jointed = build_jointed(self.subject, renderer._rig)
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
        if name == "three_quarter_front" and rig is not None and rig.family == "legs":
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
        scale = tall / self.height
        strides = travelled / (self._stride() * scale)
        picture = self.views.get(view) if view != "side" else None
        hop = moving * abs(math.sin(2 * math.pi * strides)) * 0.025 * tall
        lean = 0.0
        if picture is None and self.jointed is not None:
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
            high = self.height
            layer = picture.resize(
                (max(1, round(picture.width * high / picture.height)), round(high)),
                Image.Resampling.LANCZOS,
            )
            sole = float(layer.height)
            lean = 2.0 * moving * math.sin(math.pi * seconds * 3)
            hop = moving * abs(math.sin(math.pi * seconds * 3)) * 0.02 * tall
        breathe = 1 + (0.008 * math.sin(2 * math.pi * seconds / 2.8) if moving <= 1e-3 else 0.0)
        middle = layer.width / 2
        if abs(scale - 1) > 1e-3 or abs(breathe - 1) > 1e-4:
            layer = layer.resize(
                (max(1, round(layer.width * scale)), max(1, round(layer.height * scale * breathe))),
                Image.Resampling.BICUBIC,
            )
            sole, middle = sole * scale * breathe, middle * scale
        if abs(lean) > 0.05:
            layer = layer.rotate(lean, Image.Resampling.BICUBIC, center=(middle, sole))
        if mirrored:
            layer = layer.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            middle = layer.width - middle
        width = self.view_width(view, tall)
        glow(frame, x, ground - 2, width * 0.42, max(6.0, tall * 0.035), _SHADOW, 0.34, 6)
        paste(frame, layer, x - middle, ground - sole - hop)


__all__ = ["TALL", "WIDE", "WalkerMover"]
