"""A walker moved as jointed pieces: stiff legs that swing from the hip, never a bent picture.

A person's legs have a knee, their arms swing from the shoulder and their head tilts on the neck.
An animal's four legs are straight columns stepping one after another; its ear, trunk, tail and
head move softly. Legs are drawn behind the body, so a moved leg opens no hole.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Final

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from sketch2life.infrastructure.story_video.layers.core.bend import Bend, BendingRig

_DUTY: Final = 0.62  # the share of a stride a foot stands on the ground
_FOUR_BEAT: Final = (0.0, 0.5, 0.75, 0.25)  # legs from left to right: one foot moves at a time
_REACH: Final = {"person": 0.34, "animal": 0.52}  # of a leg: a step before and behind the hip
_LIFT: Final = {"person": 0.11, "animal": 0.16}  # of a leg: how high a stepping foot comes
_ARM_SWING: Final = 15.0  # degrees
_KNEE: Final = 52.0  # degrees at its most bent
_FAR: Final = 0.78  # the light on a person's far leg, so the two never read as one
_HAIL: Final = 112.0  # degrees from hanging: a waving hand is out, clear of head and cap
_CELL: Final = 6


@dataclass(frozen=True)
class _Leg:
    picture: Image.Image
    origin: tuple[int, int]
    hip: tuple[float, float]
    length: float  # hip to sole
    phase: float


def _step(cycle: float) -> tuple[float, float]:
    """Where a foot is (1 before the hip, -1 behind) and how high (0 to 1)."""

    at = cycle % 1.0
    if at < _DUTY:
        return 1 - 2 * at / _DUTY, 0.0
    share = (at - _DUTY) / (1 - _DUTY)
    return -math.cos(math.pi * share), math.sin(math.pi * share)


def _turned(
    canvas: Image.Image, picture: Image.Image, at: tuple[float, float],
    pivot: tuple[float, float], degrees: float, shift: tuple[float, float] = (0.0, 0.0),
) -> None:
    """``picture`` placed at ``at`` on ``canvas``, turned about ``pivot`` (canvas pixels) by
    ``degrees`` (positive: a part hanging below the pivot swings to the right) and moved."""

    layer = Image.new("RGBa", canvas.size)
    layer.paste(picture.convert("RGBa"), (round(at[0]), round(at[1])))
    if abs(degrees) > 0.05 or abs(shift[0]) > 0.05 or abs(shift[1]) > 0.05:
        layer = layer.rotate(
            degrees, Image.Resampling.BICUBIC, center=pivot,
            translate=(round(shift[0]), round(shift[1])),
        )
    canvas.alpha_composite(layer.convert("RGBA"))


Field = Callable[[np.ndarray, np.ndarray], tuple[np.ndarray, np.ndarray]]


def _faced(head: Image.Image, neck: float, facing: float) -> Image.Image:
    """The head as wide as it looks while it turns about the neck: -1 is the other side."""

    if facing > 0.999:
        return head
    if abs(facing) < 0.8:  # a flat drawing turning slowly would show a sliver of a head
        facing = math.copysign(0.8, facing)
    return head.transform(
        head.size, Image.Transform.AFFINE, (1 / facing, 0, neck - neck / facing, 0, 1, 0),
        Image.Resampling.BICUBIC,
    )


def _grinning(head: Image.Image, share: float) -> Image.Image:
    """The drawn mouth opened wider and the cheek coloured, as far as ``share`` of the smile."""

    if share < 0.05:
        return head
    red, green, blue, alpha = (np.asarray(head.getchannel(c), dtype=np.int16) for c in "RGBA")
    # Red, not the orange of a face's outline: green and blue stay level and low.
    mouth = (alpha > 120) & (red - green > 110) & (abs(green - blue) < 40)
    rows, columns = np.nonzero(mouth)
    if rows.size < 8:
        return head
    left, top, right, bottom = columns.min(), rows.min(), columns.max() + 1, rows.max() + 1
    wide, high = int(right - left), int(bottom - top)
    if wide > head.width / 3 or high > head.height / 4:  # not a mouth: red hair, a red hat
        return head
    grown = 1 + 0.45 * share
    # Only the mouth's own strokes are drawn larger: the skin round them stays as it is.
    lips = np.asarray(head.convert("RGBA")).copy()
    lips[..., 3] = np.where(mouth, lips[..., 3], 0)
    patch = Image.fromarray(lips).crop(
        (int(left) - 3, int(top) - 3, int(right) + 3, int(bottom) + 3),
    )
    size = (round(patch.width * grown), round(patch.height * (1 + 1.3 * share)))
    patch = patch.resize(size, Image.Resampling.BICUBIC)
    drawn = head.copy()
    cheek = Image.new("RGBA", head.size)
    radius = 0.45 * wide
    x, y = right + 0.25 * wide, top - 0.1 * wide
    ImageDraw.Draw(cheek).ellipse(
        (x - radius, y - 0.7 * radius, x + radius, y + 0.7 * radius),
        fill=(238, 110, 120, round(150 * share)),
    )
    drawn.alpha_composite(cheek.filter(ImageFilter.GaussianBlur(radius / 3)))
    # It grows from the end by the face's outline into the face, and from its top downward.
    outline = head.getbbox() or (0, 0, head.width, head.height)
    at_left = left - outline[0] < outline[2] - right
    start = int(left) - 3 if at_left else int(right) + 3 - size[0]
    lips_layer = Image.new("RGBA", head.size)
    lips_layer.alpha_composite(patch, (max(start, 0), max(int(top) - 3, 0)))
    inside = np.minimum(np.asarray(lips_layer.getchannel("A")), alpha.astype(np.uint8))
    lips_layer.putalpha(Image.fromarray(inside))
    drawn.alpha_composite(lips_layer)
    return drawn


def _hanging(arm: Bend) -> float:
    """Degrees from straight down at which the arm is drawn (positive: out to the right)."""

    rows, columns = np.nonzero(np.asarray(arm.image.convert("RGBA").getchannel("A")) > 90)
    if not rows.size:
        return 0.0
    across = columns + arm.origin[0] - arm.pivot[0]
    down = rows + arm.origin[1] - arm.pivot[1]
    far = np.hypot(across, down)
    hand = far >= np.quantile(far, 0.85)
    return math.degrees(math.atan2(float(across[hand].mean()), float(down[hand].mean())))


def _kneed(picture: Image.Image, knee: int) -> Image.Image:
    """The thigh, rounded off at the knee so a bent leg shows no gap."""

    pixels = np.asarray(picture.convert("RGBA")).copy()
    row = pixels[min(max(knee, 0), picture.height - 1), :, 3]
    drawn = np.flatnonzero(row > 90)
    if not drawn.size:
        return picture.crop((0, 0, picture.width, knee + 9))
    middle, radius = (drawn[0] + drawn[-1]) / 2, (drawn[-1] - drawn[0]) / 2
    y, x = np.mgrid[0:picture.height, 0:picture.width]
    pixels[..., 3][(y > knee) & (np.hypot(x - middle, y - knee) > radius)] = 0
    return Image.fromarray(pixels)


def _swung(
    x: np.ndarray, y: np.ndarray, pivot: tuple[float, float], degrees: float, weight: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    """How far each pixel moves when what ``weight`` covers turns about ``pivot``."""

    angle = math.radians(degrees) * weight
    u, v = x - pivot[0], y - pivot[1]
    return (
        u * np.cos(angle) - v * np.sin(angle) - u,
        u * np.sin(angle) + v * np.cos(angle) - v,
    )


def _smooth(low: float, high: float, value: np.ndarray) -> np.ndarray:
    share = np.clip((value - low) / (high - low), 0, 1)
    return np.asarray(share * share * (3 - 2 * share))


def _warped(picture: Image.Image, fields: list[Field]) -> Image.Image:
    """The picture with its soft parts moved: each output pixel is read from where the fields
    say it came from. The movements are small and smooth, so nothing folds."""

    if not fields:
        return picture
    across = np.arange(0, picture.width + _CELL, _CELL, dtype=np.float64)
    down = np.arange(0, picture.height + _CELL, _CELL, dtype=np.float64)
    x, y = np.meshgrid(across, down)
    from_x, from_y = x.copy(), y.copy()
    for field in fields:
        dx, dy = field(x, y)
        from_x -= dx
        from_y -= dy
    mesh = []
    for row in range(len(down) - 1):
        for column in range(len(across) - 1):
            corners = ((row, column), (row + 1, column), (row + 1, column + 1), (row, column + 1))
            mesh.append((
                (column * _CELL, row * _CELL, (column + 1) * _CELL, (row + 1) * _CELL),
                tuple(float(v) for at in corners for v in (from_x[at], from_y[at])),
            ))
    return picture.convert("RGBa").transform(
        picture.size, Image.Transform.MESH, mesh, Image.Resampling.BICUBIC,
    ).convert("RGBA")


def _runs(row: np.ndarray, gap: int = 5) -> list[tuple[int, int]]:
    """The stretches of drawn pixels of a row, small breaks in the crayon closed."""

    found: list[tuple[int, int]] = []
    for at in np.flatnonzero(row):
        if found and at - found[-1][1] <= gap:
            found[-1] = (found[-1][0], int(at))
        else:
            found.append((int(at), int(at)))
    return [(left, right) for left, right in found if right - left >= 8]


class Jointed:
    """A walker's pieces, ready to be posed."""

    def __init__(
        self, size: tuple[int, int], body: Image.Image, legs: list[_Leg], *,
        kind: str, arms: tuple[Bend, ...] = (), head: Image.Image | None = None,
        neck: tuple[float, float] = (0.0, 0.0), tail: Bend | None = None,
    ) -> None:
        self.size, self.body, self.legs, self.kind = size, body, legs, kind
        self.arms, self.head, self.neck, self.tail = arms, head, neck, tail
        self.leg_length = sum(leg.length for leg in legs) / len(legs)
        self.pad = round(max(size) * 0.3)

    @property
    def stride(self) -> float:
        """Ground covered by one stride of every leg, in pixels of the subject."""

        return max(2 * _REACH[self.kind] * self.leg_length / _DUTY, 1.0)

    def pose(
        self, strides: float, moving: float, seconds: float,
        gestures: Mapping[str, float] | None = None,
    ) -> Image.Image:
        """``moving`` (0 to 1) is how full its step is; ``gestures`` how far into each of
        ``wave``, ``ears``, ``trunk``, ``nod``, ``look``, ``around`` and ``smile`` it is. The
        soles stay level, but for the small hops of a smile."""

        acts = gestures or {}
        width, height = self.size
        pad = self.pad
        canvas = Image.new("RGBA", (width + 2 * pad, height + 2 * pad))
        bob = -moving * abs(math.sin(2 * math.pi * strides)) * 0.012 * height
        bob += (1 - moving) * math.sin(2 * math.pi * seconds / 3.0) * 0.006 * height
        bob -= acts.get("smile", 0.0) * abs(math.sin(2 * math.pi * seconds * 1.2)) * 0.035 * height
        for leg in self.legs:
            self._leg(canvas, leg, strides + leg.phase, moving, bob)
        if self.kind == "person":
            self._person(canvas, strides, moving, seconds, acts, bob)
        else:
            self._animal(canvas, strides, moving, seconds, acts, bob)
        return canvas

    def _leg(
        self, canvas: Image.Image, leg: _Leg, cycle: float, moving: float, bob: float,
    ) -> None:
        pad = self.pad
        offset, lift = _step(cycle)
        offset, lift = offset * moving, lift * moving
        if self.kind != "person":
            self._column(canvas, leg, offset, lift)
            return
        swing = math.degrees(math.asin(_REACH[self.kind] * offset))
        hip = (leg.hip[0] + pad, leg.hip[1] + pad + min(bob, 0.0))
        # A straight leg's sole rises as it swings out; a standing foot stays on the ground.
        down = leg.length * (1 - math.cos(math.radians(swing)) - _LIFT[self.kind] * lift)
        at = (leg.origin[0] + pad, leg.origin[1] + pad + down)
        knee = round(leg.hip[1] - leg.origin[1] + 0.5 * leg.length)
        bend = _KNEE * lift
        whole = Image.new("RGBA", canvas.size)
        thigh = _kneed(leg.picture, knee)
        shin = leg.picture.crop((0, knee - 7, leg.picture.width, leg.picture.height))
        _turned(whole, thigh, at, (hip[0], hip[1] + down), -swing)
        angle = math.radians(swing)
        reach = 0.5 * leg.length
        joint = (hip[0] - reach * math.sin(angle), hip[1] + down + reach * math.cos(angle))
        rest = (hip[0], hip[1] + down + reach)
        moved = (joint[0] - rest[0], joint[1] - rest[1])
        shin_at = (at[0] + moved[0], at[1] + knee - 7 + moved[1])
        _turned(whole, shin, shin_at, joint, -swing + bend)
        canvas.alpha_composite(whole)

    def _column(
        self, canvas: Image.Image, leg: _Leg, offset: float, lift: float,
    ) -> None:
        """A column leg leans from the hip and shortens to lift its foot. Nothing moves at the
        hip, so it stays in one piece with the body."""

        hip = leg.hip[1] - leg.origin[1]
        room = round(_REACH[self.kind] * leg.length) + _CELL
        wide = Image.new("RGBA", (leg.picture.width + 2 * room, leg.picture.height))
        wide.paste(leg.picture, (room, 0))

        def step(x: np.ndarray, y: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
            down = np.clip((y - hip) / leg.length, 0, 1)
            # The walker faces left: a foot before the hip is to the left of it.
            return (
                -offset * _REACH[self.kind] * leg.length * down,
                -lift * _LIFT[self.kind] * leg.length * down,
            )

        canvas.alpha_composite(
            _warped(wide, [step]),
            (round(leg.origin[0] - room) + self.pad, round(leg.origin[1]) + self.pad),
        )

    def _person(
        self, canvas: Image.Image, strides: float, moving: float, seconds: float,
        acts: Mapping[str, float], bob: float,
    ) -> None:
        pad = self.pad
        lifted = (0.0, bob)
        _turned(canvas, self.body, (pad, pad), (pad, pad), 0.0, lifted)
        if self.head is not None:
            tilt = (
                1.5 * math.sin(2 * math.pi * seconds / 3.4)
                + 10.0 * acts.get("nod", 0.0) * math.sin(2 * math.pi * seconds * 1.3)
                + 12.0 * acts.get("look", 0.0) * math.sin(2 * math.pi * seconds / 2.6)
                - 9.0 * acts.get("smile", 0.0)
            )
            # Looking about, the head turns to the other side and back.
            facing = min(max(3 * math.sin(2 * math.pi * seconds / 2.4), -1.0), 1.0)
            facing = 1 - acts.get("around", 0.0) * (1 - facing)
            _turned(
                canvas, _faced(
                    _grinning(self.head, acts.get("smile", 0.0)), self.neck[0], facing,
                ), (pad, pad),
                (self.neck[0] + pad, self.neck[1] + pad), tilt, lifted,
            )
        middle = self.size[0] / 2
        hailing = max(self.arms, key=lambda arm: arm.pivot[0], default=None)
        swing = _ARM_SWING * moving * math.sin(2 * math.pi * strides)
        idle = 3.0 * math.sin(2 * math.pi * seconds / 3.0)
        for arm in self.arms:
            side = -1.0 if arm.pivot[0] < middle else 1.0
            turn = swing + (1 - moving) * side * idle
            wave = acts.get("wave", 0.0)
            if arm is hailing and wave > 0:
                raised = side * (_HAIL + 14.0 * math.sin(2 * math.pi * seconds * 2.2))
                raised -= _hanging(arm)
                turn = turn * (1 - wave) + raised * wave
            _turned(
                canvas, arm.image, (arm.origin[0] + pad, arm.origin[1] + pad),
                (arm.pivot[0] + pad, arm.pivot[1] + pad), turn, lifted,
            )

    def _animal(
        self, canvas: Image.Image, strides: float, moving: float, seconds: float,
        acts: Mapping[str, float], bob: float,
    ) -> None:
        wide, high = self.size
        fields: list[Field] = []
        nod = -30.0 * acts.get("nod", 0.0) * (0.5 - 0.5 * math.cos(2 * math.pi * seconds * 1.4))
        nod += 1.5 * moving * math.sin(4 * math.pi * strides)
        if abs(nod) > 0.05:
            fields.append(lambda x, y: _swung(
                x, y, (0.48 * wide, 0.45 * high), nod, 1 - _smooth(0.3 * wide, 0.52 * wide, x),
            ))
        trunk = (7.0 + 9.0 * moving) * math.sin(2 * math.pi * seconds / 2.7 + 2 * math.pi * strides)
        trunk += 38.0 * acts.get("trunk", 0.0) * (0.6 + 0.4 * math.sin(2 * math.pi * seconds))
        fields.append(lambda x, y: _swung(
            x, y, (0.15 * wide, 0.45 * high), trunk,
            _smooth(0.45 * high, 0.75 * high, y) * (1 - _smooth(0.17 * wide, 0.24 * wide, x)),
        ))
        flap = acts.get("ears", 0.0)
        beat = 0.5 - 0.5 * math.cos(2 * math.pi * seconds * 1.6)
        opened = flap * 0.55 * beat + (1 - flap) * 0.02 * math.sin(2 * math.pi * seconds / 2.2)

        def ear(x: np.ndarray, y: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
            centre, root = 0.37 * wide, 0.28 * wide
            far = np.hypot((x - centre) / (0.14 * wide), (y - 0.26 * high) / (0.34 * high))
            weight = 1 - _smooth(0.75, 1.25, far)
            # The ear opens away from its front edge, lifting a little at the back.
            dx = opened * (x - root) * weight
            dy = -0.4 * opened * np.maximum(x - root, 0) * weight
            return dx, dy

        fields.append(ear)
        if self.tail is not None:
            pivot = self.tail.pivot
            box = (
                self.tail.origin[0], self.tail.origin[1],
                self.tail.origin[0] + self.tail.image.width,
                self.tail.origin[1] + self.tail.image.height,
            )
            sway = (20.0 + 8.0 * moving) * math.sin(2 * math.pi * seconds / 1.4)
            fields.append(lambda x, y: _swung(
                x, y, pivot, sway,
                _smooth(pivot[0] - 2, pivot[0] + 0.6 * (box[2] - pivot[0]), x)
                * (1 - _smooth(box[3], box[3] + 16, y)),
            ))
        pad = self.pad
        body = Image.new("RGBA", canvas.size)
        body.paste(self.body, (pad, pad))

        def shifted(field: Field) -> Field:
            return lambda x, y: field(x - pad, y - pad)

        body = _warped(body, [shifted(field) for field in fields])
        _turned(canvas, body, (0, 0), (0, 0), 0.0, (0.0, bob))


def _upright(piece: Bend) -> tuple[Image.Image, tuple[int, int]]:
    """A leg drawn mid-stride, turned about its hip until its foot is under it: the pose a
    standing person holds, and the middle of every step."""

    margin = round(0.5 * piece.image.height)
    wide = Image.new("RGBA", (piece.image.width + 2 * margin, piece.image.height + margin))
    wide.paste(piece.image.convert("RGBA"), (margin, 0))
    origin = (piece.origin[0] - margin, piece.origin[1])
    solid = np.asarray(wide.getchannel("A")) > 90
    rows = np.flatnonzero(solid.any(axis=1))
    if not rows.size:
        return wide, origin
    sole = int(rows[-1])
    foot = np.flatnonzero(solid[max(sole - 12, 0):sole + 1].any(axis=0))
    pivot = (piece.pivot[0] - origin[0], piece.pivot[1] - origin[1])
    lean = math.degrees(math.atan2(float(foot.mean()) - pivot[0], max(sole - pivot[1], 1.0)))
    turned = wide.convert("RGBa").rotate(-0.65 * lean, Image.Resampling.BICUBIC, center=pivot)
    return turned.convert("RGBA"), origin


def _raised(picture: Image.Image, top: int, more: int) -> tuple[Image.Image, int]:
    """The leg with its topmost rows drawn on upward by ``more`` pixels, to tuck under the body."""

    taller = Image.new("RGBA", (picture.width, picture.height + more))
    band = picture.crop((0, top + 1, picture.width, top + 8))
    taller.alpha_composite(band.resize((picture.width, more + 8)), (0, top))
    taller.alpha_composite(picture, (0, more))
    return taller, more


def _swept(picture: Image.Image, smallest: int = 120) -> None:
    """Crumbs a cut left behind, touching nothing, are wiped from the picture."""

    drawn = np.asarray(picture.getchannel("A")) > 40
    high, wide = drawn.shape
    seen = ~drawn
    pixels = picture.load()
    assert pixels is not None
    for start in zip(*np.nonzero(drawn), strict=True):
        if seen[start]:
            continue
        seen[start] = True
        found = [(int(start[0]), int(start[1]))]
        for row, column in found:  # grows as it is walked
            for y in range(max(row - 1, 0), min(row + 2, high)):
                for x in range(max(column - 1, 0), min(column + 2, wide)):
                    if not seen[y, x]:
                        seen[y, x] = True
                        found.append((y, x))
        if len(found) < smallest:
            for row, column in found:
                pixels[column, row] = (0, 0, 0, 0)


def _animal(subject: Image.Image, rig: BendingRig) -> Jointed | None:
    """Four column legs found by the outline: below the belly the drawing is four stretches."""

    legs = [piece for piece in rig.pieces if piece.kind == "leg"]
    if len(legs) < 3:
        return None
    solid = np.asarray(subject.getchannel("A")) > 90
    wide, high = subject.size
    low = max(min(piece.origin[0] for piece in legs) - 12, 0)
    top = min(max(piece.origin[0] + piece.image.width for piece in legs) + 12, wide)
    for share in (0.86, 0.83, 0.89, 0.80, 0.92):
        level = int(share * high)
        found = [run for run in _runs(solid[level]) if low <= (run[0] + run[1]) / 2 <= top]
        if len(found) == 4:
            break
    else:
        return None
    hips = []
    for left, right in found:
        width, at, span = right - left, level, (left, right)
        while at > 0.55 * high:
            above = [
                run for run in _runs(solid[at - 1]) if run[0] <= span[1] and run[1] >= span[0]
            ]
            if not above or above[-1][1] - above[0][0] > 1.45 * width + 8:
                break
            span, at = (above[0][0], above[-1][1]), at - 1
        hips.append(at + 7)
    edges = [max(found[0][0] - 16, 0)]
    edges += [(found[at][1] + found[at + 1][0]) // 2 for at in range(3)]
    edges.append(min(found[3][1] + 16, wide))
    body = subject.copy()
    cut: list[_Leg] = []
    for at, hip in enumerate(hips):
        left = max(edges[at], found[at][0] - 16)
        right = min(edges[at + 1], found[at][1] + 16)
        over = round(0.3 * (high - hip))
        picture = subject.crop((left, hip - over, right, high))
        # Above the hip only the leg's own middle goes along, never the belly's outline.
        inner, outer = found[at][0] + 5 - left, found[at][1] - 4 - left
        tuck = max(over - 12, 0)  # the rows just above the hip keep the leg's whole width
        picture.paste((0, 0, 0, 0), (0, tuck, max(inner - 7, 0), over))
        picture.paste((0, 0, 0, 0), (min(outer + 6, right - left), tuck, right - left, over))
        picture.paste((0, 0, 0, 0), (0, 0, max(inner, 0), tuck))
        picture.paste((0, 0, 0, 0), (min(outer, right - left), 0, right - left, tuck))
        body.paste((0, 0, 0, 0), (left, hip + 5, right, high))
        middle = (found[at][0] + found[at][1]) / 2
        cut.append(_Leg(picture, (left, hip - over), (middle, hip), high - hip, _FOUR_BEAT[at]))
    tail = next((piece for piece in rig.pieces if piece.kind == "tail"), None)
    return Jointed(subject.size, body, cut, kind="animal", tail=tail)


def _person(subject: Image.Image, rig: BendingRig) -> Jointed | None:
    """The parts the cut already has: two legs, the arms, and the head above the neck."""

    legs = sorted((p for p in rig.pieces if p.kind == "leg"), key=lambda p: p.pivot[0])
    if len(legs) != 2:
        return None
    cut: list[_Leg] = []
    for piece, phase in zip(legs, (0.0, 0.5), strict=True):
        picture, origin = _upright(piece)
        box = picture.getbbox()
        if box is None:
            return None
        length = origin[1] + box[3] - piece.pivot[1]
        if length < 12:
            return None
        picture, over = _raised(picture, box[1], round(0.22 * length))
        if not cut:  # drawn first, so it is the far one
            dim = picture.convert("RGBA")
            picture = Image.merge("RGBA", (
                *dim.convert("RGB").point(lambda v: round(v * _FAR)).split(), dim.getchannel("A"),
            ))
        cut.append(_Leg(picture, (origin[0], origin[1] - over), piece.pivot, length, phase))
    solid = np.asarray(rig.base.getchannel("A")) > 90
    high = subject.height
    rows = range(int(0.3 * high), int(0.55 * high))
    counts = {row: int(solid[row].sum()) for row in rows if solid[row].any()}
    head, neck = None, (0.0, 0.0)
    body = rig.base.copy()
    # Below the hips the cut leaves only crumbs of the legs.
    body.paste((0, 0, 0, 0), (0, round(max(leg.hip[1] for leg in cut)) + 9, body.width, high))
    if counts:
        row = min(counts, key=lambda at: counts[at])
        columns = np.flatnonzero(solid[row])
        neck = (float(columns.mean()), float(row))
        head = body.crop((0, 0, body.width, row + 5))
        body.paste((0, 0, 0, 0), (0, 0, body.width, row))
    _swept(body)
    if head is not None:
        _swept(head)
    arms = tuple(piece for piece in rig.pieces if piece.kind == "arm")
    return Jointed(subject.size, body, cut, kind="person", arms=arms, head=head, neck=neck)


def build_jointed(subject: Image.Image, rig: object) -> Jointed | None:
    """The jointed pieces of a rigged person or four-legged animal, ``None`` for anything else."""

    if not isinstance(rig, BendingRig) or rig.size != subject.size:
        return None
    if rig.family == "person":
        return _person(subject.convert("RGBA"), rig)
    if rig.family == "legs":
        return _animal(subject.convert("RGBA"), rig)
    return None


__all__ = ["Jointed", "build_jointed"]
