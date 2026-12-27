"""Cuts the moving parts out of the child's subject and poses them (FEAT-099 S7).

Parts are only turned, leaned or folded about the point where they join; nothing is repainted.
A part that fails its check stays still, and the whole drawing is then moved as before.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Final

from PIL import Image, ImageChops, ImageDraw, ImageFilter

from sketch2life.domain.layer_rig import (
    SWING_LIMIT,
    Walk,
    body_boxes,
    crossing_boxes,
    facing_of,
    part_boxes,
)
from sketch2life.domain.layer_scene import Box

_SMALLEST: Final = 0.0015  # a part holds at least this share of the drawn pixels
_LARGEST: Final = 0.5  # and at most this share
_OUTSIDE_BODY: Final = 0.4  # at least this much of what a part's box holds lies off the body
_GROUND_SLACK: Final = 0.12  # feet end this close to the lowest foot (share of the height)
_ROUND: Final = (0.7, 1.4)  # a wheel box: width over height
_TURN_STABLE: Final = 0.75  # edges still in place after the wheel turns
_TURNS: Final = (45, 90)  # degrees
_EDGE: Final = 40  # a step in colour this large between neighbours is a drawn edge
_INNER: Final = 0.8  # the part of a wheel inside its tyre
_LOOSE_EDGES: Final = 0.6  # inner edges out of place, as a share of the wheel's width
_OTHERS: Final = 0.08  # a part holding this much of another drawn thing stays still
_STUB: Final = 0.2  # the joint stays on the body this far from it (share of the part)
_HOLE: Final = 12  # more pixels than this missing at a joint is a gap
_LIFT: Final = 0.09  # how much a stepping leg shortens
_TAIL_DEGREES: Final = 10.0
_TAIL_SECONDS: Final = 1.1
_WING_DEGREES: Final = 15.0
_WING_FOLD: Final = 0.3
_WING_SECONDS: Final = 0.7

Affine = tuple[float, float, float, float, float, float]  # x' = ax + by + c, y' = dx + ey + f
Pixels = tuple[int, int, int, int]
_IDENTITY: Final[Affine] = (1.0, 0.0, 0.0, 0.0, 1.0, 0.0)


@dataclass(frozen=True, slots=True)
class Piece:
    image: Image.Image  # premultiplied, cropped from the subject
    origin: tuple[int, int]
    pivot: tuple[float, float]
    length: float = 0.0  # legs: hip to foot
    radii: tuple[float, float] = (0.0, 0.0)  # wheels
    side: int = 0  # wings: left (-1) or right (1) of the body; 0 turns instead of folding
    keep: Image.Image | None = None  # wheels: the disc the piece never leaves, size of the image


@dataclass(frozen=True)
class Rig:
    family: str
    size: tuple[int, int]  # the subject
    trunk: Image.Image  # what stays together
    pieces: tuple[Piece, ...]
    facing: str | None
    pad: int  # room around the subject for parts that swing out

    @property
    def leg_count(self) -> int:
        return len(self.pieces)

    @property
    def leg_length(self) -> float:
        return min((piece.length for piece in self.pieces), default=0.0)

    def walking(self, walk: Walk | None, seconds: float) -> Image.Image:
        forward = -1.0 if self.facing == "left" else 1.0
        poses: list[Affine] = []
        for index, piece in enumerate(self.pieces):
            if walk is None:
                poses.append(_IDENTITY)
                continue
            offset, lift = walk.foot(index, seconds)
            poses.append(
                _leaning(piece, forward * (offset - walk.body(seconds)) / piece.length, lift)
            )
        return self._compose(poses)

    def rolling(self, distance: float) -> Image.Image:
        """Wheels turned by the way travelled: rolling, never slipping (positive: to the right)."""

        poses: list[Affine] = []
        for piece in self.pieces:
            across, down = piece.radii
            angle = distance / ((across + down) / 2)
            if abs(angle) < 1e-6:
                poses.append(_IDENTITY)
                continue
            cos, sin, squash = math.cos(angle), math.sin(angle), down / across
            poses.append(_about(piece.pivot, (cos, -sin / squash, sin * squash, cos)))
        return self._compose(poses)

    def waving(self, seconds: float, amount: float) -> Image.Image:
        """Tail and fins beating, or wings flapping. ``amount`` 0 is the drawing as it is."""

        poses: list[Affine] = []
        for index, piece in enumerate(self.pieces):
            if self.family == "wings" and piece.side:
                beat = 0.5 - 0.5 * math.cos(2 * math.pi * seconds / _WING_SECONDS)
                poses.append(_folding(piece, 1 - _WING_FOLD * amount * beat))
                continue
            degrees, period = (
                (_WING_DEGREES, _WING_SECONDS)
                if self.family == "wings"
                else (_TAIL_DEGREES, _TAIL_SECONDS)
            )
            swing = math.sin(2 * math.pi * seconds / period + index * math.pi / 3 * (seconds > 0))
            poses.append(_turning(piece, math.radians(degrees * amount) * swing))
        return self._compose(poses)

    def _compose(self, poses: Sequence[Affine]) -> Image.Image:
        width, height = self.size
        canvas = Image.new("RGBA", (width + 2 * self.pad, height + 2 * self.pad), (0, 0, 0, 0))
        on_top = self.family == "wheels"  # other parts join the body from behind
        if on_top:
            canvas.alpha_composite(self.trunk, (self.pad, self.pad))
        for piece, pose in zip(self.pieces, poses, strict=True):
            _place(canvas, piece, pose, self.pad)
        if not on_top:
            canvas.alpha_composite(self.trunk, (self.pad, self.pad))
        return canvas


def _about(pivot: tuple[float, float], matrix: tuple[float, float, float, float]) -> Affine:
    a, b, d, e = matrix
    x, y = pivot
    return a, b, x - a * x - b * y, d, e, y - d * x - e * y


def _leaning(piece: Piece, lean: float, lift: float) -> Affine:
    """A leg leaning about its hip; its foot moves along the ground, up a little when lifted."""

    if abs(lean) < 1e-6 and lift == 0.0:
        return _IDENTITY
    short = 1 - _LIFT * lift
    level = piece.pivot[1]
    return 1.0, lean, -lean * level, 0.0, short, level * (1 - short)


def _turning(piece: Piece, angle: float) -> Affine:
    if abs(angle) < 1e-4:
        return _IDENTITY
    cos, sin = math.cos(angle), math.sin(angle)
    return _about(piece.pivot, (cos, -sin, sin, cos))


def _folding(piece: Piece, width: float) -> Affine:
    if abs(width - 1) < 1e-4:
        return _IDENTITY
    return _about(piece.pivot, (width, 0.0, 0.0, 1.0))


def _furthest(family: str, piece: Piece) -> tuple[Affine, ...]:
    """The poses furthest from the drawing that a part is ever put in."""

    if family == "legs":
        lean = math.tan(SWING_LIMIT * 0.6)
        return tuple(_leaning(piece, side * lean, lift) for side in (-1, 1) for lift in (0.0, 1.0))
    if family == "wings" and piece.side:
        return (_folding(piece, 1 - _WING_FOLD),)
    angle = math.radians(_WING_DEGREES if family == "wings" else _TAIL_DEGREES)
    return _turning(piece, angle), _turning(piece, -angle)


def _padding(pieces: Sequence[Piece]) -> int:
    return max(8, math.ceil(0.35 * max(max(piece.image.size) for piece in pieces)))


def _opens_a_gap(
    family: str,
    subject: Image.Image,
    piece: Piece,
    trunk_alpha: Image.Image,
    joint: Image.Image,
) -> bool:
    """Is anything drawn beside the joint missing when the part is at its furthest?"""

    trunk = subject.copy()
    trunk.putalpha(trunk_alpha)
    alone = Rig(family, subject.size, trunk, (piece,), None, _padding((piece,)))
    width, height = subject.size
    for pose in _furthest(family, piece):
        posed = alone._compose((pose,)).crop(
            (alone.pad, alone.pad, alone.pad + width, alone.pad + height)
        )
        there = posed.getchannel("A").point(lambda value: 255 if value > 96 else 0)
        covered = there.filter(ImageFilter.MaxFilter(3))
        missing = ImageChops.darker(joint, ImageChops.invert(covered))
        if _count(missing) > _HOLE:
            return True
    return False


def _place(canvas: Image.Image, piece: Piece, pose: Affine, pad: int) -> None:
    ox, oy = piece.origin
    if pose == _IDENTITY:
        canvas.alpha_composite(piece.image.convert("RGBA"), (ox + pad, oy + pad))
        return
    a, b, c, d, e, f = pose
    corners = [
        (a * x + b * y + c + pad, d * x + e * y + f + pad)
        for x in (ox, ox + piece.image.width)
        for y in (oy, oy + piece.image.height)
    ]
    if piece.keep is not None:  # a disc turns within itself
        corners = [
            (ox + pad + 1, oy + pad + 1),
            (ox + pad + piece.image.width - 1, oy + pad + piece.image.height - 1),
        ]
    left = max(0, math.floor(min(x for x, _y in corners)) - 1)
    top = max(0, math.floor(min(y for _x, y in corners)) - 1)
    right = min(canvas.width, math.ceil(max(x for x, _y in corners)) + 1)
    bottom = min(canvas.height, math.ceil(max(y for _x, y in corners)) + 1)
    if right <= left or bottom <= top:
        return
    scale = a * e - b * d
    ia, ib, id_, ie = e / scale, -b / scale, -d / scale, a / scale
    # from a pixel of the target region back to a pixel of the piece
    shift_x, shift_y = left - pad - c, top - pad - f
    data = (
        ia,
        ib,
        ia * shift_x + ib * shift_y - ox,
        id_,
        ie,
        id_ * shift_x + ie * shift_y - oy,
    )
    turned = piece.image.transform(
        (right - left, bottom - top), Image.Transform.AFFINE, data, Image.Resampling.BILINEAR
    )
    turned = turned.convert("RGBA")
    if piece.keep is not None:
        disc = Image.new("L", turned.size, 0)
        disc.paste(piece.keep, (ox + pad - left, oy + pad - top))
        turned.putalpha(ImageChops.darker(turned.getchannel("A"), disc))
    canvas.alpha_composite(turned, (left, top))


# ----------------------------------------------------------------- cutting
def _count(mask: Image.Image) -> int:
    return sum(mask.histogram()[128:])


def _pixels(box: Box, size: tuple[int, int], grow: int = 0) -> Pixels:
    width, height = size
    return (
        max(0, math.floor(box[0] * width) - grow),
        max(0, math.floor(box[1] * height) - grow),
        min(width, math.ceil(box[2] * width) + grow),
        min(height, math.ceil(box[3] * height) + grow),
    )


def _rectangle(size: tuple[int, int], pixels: Pixels) -> Image.Image:
    mask = Image.new("L", size, 0)
    mask.paste(255, pixels)
    return mask


def _grown(mask: Image.Image, reach: int, window: Pixels) -> Image.Image:
    """``mask`` widened by ``reach`` pixels, worked out inside ``window`` only (empty elsewhere)."""

    wide = (
        max(0, window[0] - reach),
        max(0, window[1] - reach),
        min(mask.width, window[2] + reach),
        min(mask.height, window[3] + reach),
    )
    part = mask.crop(wide)
    for _ in range(reach):  # many small steps cost far less than one large filter
        part = part.filter(ImageFilter.MaxFilter(3))
    grown = Image.new("L", mask.size, 0)
    grown.paste(part, wide[:2])
    return ImageChops.darker(grown, _rectangle(mask.size, window))


def _piece(subject: Image.Image, mask: Image.Image, **values: object) -> Piece:
    """The subject's pixels under ``mask`` as a piece of their own."""

    box = mask.getbbox() or (0, 0, 1, 1)
    cut = subject.copy()
    cut.putalpha(ImageChops.darker(subject.getchannel("A"), mask))
    return Piece(cut.crop(box).convert("RGBa"), (box[0], box[1]), **values)  # type: ignore[arg-type]


def _hinge(
    family: str,
    moving: Image.Image,
    contact: Image.Image,
    middle: tuple[float, float],
) -> dict[str, object]:
    """Where a part turns, and what else its movement needs to know."""

    left, top, right, bottom = moving.getbbox() or (0, 0, 1, 1)
    joined = contact.getbbox()
    if family == "legs":
        band = moving.crop((left, top, right, top + max(3, (bottom - top) * 15 // 100)))
        hip = band.getbbox() or (0, 0, right - left, 1)
        # strokes of one leg may meet the body at different heights: hinge between them
        level = (joined[1] + joined[3]) / 2 if joined else float(top)
        return {"pivot": (left + (hip[0] + hip[2]) / 2, level), "length": float(bottom - level)}
    if joined:
        pivot = ((joined[0] + joined[2]) / 2, (joined[1] + joined[3]) / 2)
    else:
        pivot = (min(max(middle[0], left), right), min(max(middle[1], top), bottom))
    away = (left + right) / 2 - middle[0]
    side = 0
    if family == "wings" and abs(away) > 0.25 * (right - left):
        side = 1 if away > 0 else -1
    return {"pivot": pivot, "side": side}


def _hanging(
    subject: Image.Image,
    family: str,
    boxes: Sequence[Box],
    body: Sequence[Box],
    parts: Mapping[str, Sequence[Box]],
) -> tuple[list[Piece], Image.Image, list[str]]:
    """Legs, tails, fins and wings: what sticks out of the body, joined to it from behind."""

    size = subject.size
    alpha = subject.getchannel("A")
    solid = alpha.point(lambda value: 255 if value > 127 else 0)
    margin = max(3, round(0.012 * max(size)))
    core = Image.new("L", size, 0)
    for box in body:
        ImageDraw.Draw(core).ellipse(_pixels(box, size, margin), fill=255)
    outside = ImageChops.invert(core)
    middle = (
        (min(b[0] for b in body) + max(b[2] for b in body)) / 2 * size[0],
        (min(b[1] for b in body) + max(b[3] for b in body)) / 2 * size[1],
    )
    swinging = Image.new("L", size, 0)  # everything off the body that may move
    for box in boxes:
        swinging.paste(255, _pixels(box, size, 2))
    still = ImageChops.darker(solid, ImageChops.invert(ImageChops.darker(swinging, outside)))
    drawn = _count(solid)
    trunk_alpha = alpha.copy()
    pieces: list[Piece] = []
    failures: list[str] = []
    for box in boxes:
        rect = _pixels(box, size, 2)
        area = _rectangle(size, rect)
        inside = ImageChops.darker(solid, area)
        moving = ImageChops.darker(inside, outside)
        bounds = moving.getbbox()
        least = max(20, _SMALLEST * drawn, _OUTSIDE_BODY * _count(inside))
        if bounds is None or _count(moving) < least:
            failures.append("PART_INSIDE_BODY")
            continue
        if _count(moving) > _LARGEST * drawn:
            failures.append("PART_TOO_BIG")
            continue
        others = Image.new("L", size, 0)
        for other in crossing_boxes(family, parts, box):
            others.paste(255, _pixels(other, size))
        if _count(ImageChops.darker(moving, others)) >= max(1.0, _OTHERS * _count(moving)):
            failures.append("PART_HOLDS_OTHER_LINES")
            continue
        left, top, right, bottom = bounds
        reach = min(15, max(3, round(0.1 * max(right - left, bottom - top))))
        # a little of the body goes along behind it, so the part stays rooted
        root = ImageChops.darker(_grown(moving, reach, _pixels(box, size, reach)), core)
        # where the part touches what stays still; another moving part beside it is no joint
        contact = ImageChops.darker(moving, _grown(still, 3, rect))
        if family == "legs":  # a leg joins the body at its upper end only
            upper = (0, 0, size[0], top + max(4, (bottom - top) // 4))
            contact = ImageChops.darker(contact, _rectangle(size, upper))
        values = _hinge(family, moving, contact, middle)
        free = ImageChops.darker(area, outside)
        piece = _piece(subject, ImageChops.lighter(free, root), **values)
        # the joint stays on the body too, so that nothing opens when the part turns
        beside = _grown(contact, 4, rect)
        stub = ImageChops.darker(moving, beside)
        if family != "legs":  # only near the pivot: a part joined at two far ends is not hinged
            x, y = piece.pivot
            hold = max(2 * reach, _STUB * max(right - left, bottom - top))
            circle = Image.new("L", size, 0)
            ImageDraw.Draw(circle).ellipse((x - hold, y - hold, x + hold, y + hold), fill=255)
            near = ImageChops.lighter(_grown(still, reach, rect), beside)
            stub = ImageChops.darker(ImageChops.darker(moving, near), circle)
        removed = ImageChops.darker(free, ImageChops.invert(stub))
        without = ImageChops.darker(alpha, ImageChops.invert(removed))
        if _opens_a_gap(family, subject, piece, without, ImageChops.darker(solid, beside)):
            failures.append("PART_COMES_OFF")
            continue
        pieces.append(piece)
        trunk_alpha = ImageChops.darker(trunk_alpha, ImageChops.invert(removed))
    trunk = subject.copy()
    trunk.putalpha(trunk_alpha)
    return pieces, trunk, failures


def _turns_in_place(subject: Image.Image, pixels: Pixels) -> bool:
    """Do the edges inside the disc stay where they are when it turns? A hub does; the edge of
    the body or a frame showing through the wheel does not.
    """

    side = min(160, max(pixels[2] - pixels[0], pixels[3] - pixels[1]))
    flat = Image.new("RGBA", subject.size, (255, 255, 255, 255))
    flat.alpha_composite(subject)
    square = flat.crop(pixels).convert("RGB").resize((side, side), Image.Resampling.BILINEAR)
    disc = Image.new("L", square.size, 0)
    ImageDraw.Draw(disc).ellipse((0, 0, side - 1, side - 1), fill=255)
    red, green, blue = (
        ImageChops.difference(
            band.filter(ImageFilter.MaxFilter(3)), band.filter(ImageFilter.MinFilter(3))
        )
        for band in square.split()
    )
    steps = ImageChops.lighter(ImageChops.lighter(red, green), blue)
    edges = ImageChops.darker(steps.point(lambda value: 255 if value > _EDGE else 0), disc)
    inner = Image.new("L", square.size, 0)
    gap = side * (1 - _INNER) / 2
    ImageDraw.Draw(inner).ellipse((gap, gap, side - 1 - gap, side - 1 - gap), fill=255)

    for degrees in _TURNS:
        turned = edges.rotate(degrees, resample=Image.Resampling.NEAREST)
        for region in (disc, inner):
            before = ImageChops.darker(edges, region)
            after = ImageChops.darker(turned, region)
            total = _count(before) + _count(after)
            matched = _count(
                ImageChops.darker(before, after.filter(ImageFilter.MaxFilter(5)))
            ) + _count(ImageChops.darker(after, before.filter(ImageFilter.MaxFilter(5))))
            if region is disc and total and matched / total < _TURN_STABLE:
                return False
            if region is inner and (total - matched) / 2 > _LOOSE_EDGES * side:
                return False
    return True


def _wheels(
    subject: Image.Image, boxes: Sequence[Box]
) -> tuple[list[Piece], Image.Image, list[str]]:
    size = subject.size
    trunk_alpha = subject.getchannel("A")
    pieces: list[Piece] = []
    failures: list[str] = []
    for box in boxes:
        pixels = _pixels(box, size)
        width, height = pixels[2] - pixels[0], pixels[3] - pixels[1]
        if min(width, height) < 12 or not _ROUND[0] <= width / height <= _ROUND[1]:
            failures.append("WHEEL_NOT_ROUND")
            continue
        if not _turns_in_place(subject, pixels):
            failures.append("WHEEL_HOLDS_OTHER_LINES")
            continue
        disc = Image.new("L", size, 0)
        ImageDraw.Draw(disc).ellipse((pixels[0], pixels[1], pixels[2] - 1, pixels[3] - 1), fill=255)
        pivot = ((pixels[0] + pixels[2]) / 2, (pixels[1] + pixels[3]) / 2)
        radii = (width / 2, height / 2)
        piece = _piece(subject, disc, pivot=pivot, radii=radii, keep=disc.crop(disc.getbbox()))
        pieces.append(piece)
        trunk_alpha = ImageChops.darker(trunk_alpha, ImageChops.invert(disc))
    trunk = subject.copy()
    trunk.putalpha(trunk_alpha)
    return pieces, trunk, failures


def build_rig(
    subject: Image.Image, family: str | None, parts: Mapping[str, Sequence[Box]]
) -> tuple[Rig | None, str]:
    """``(rig, "ok")``, or ``(None, why the parts stay still)``.

    ``subject`` is the RGBA layer at the size it is drawn; ``parts`` are the located parts by name.
    Legs move all together or not at all, because one still leg would be dragged along the ground;
    so do wings, because one wing flapping alone looks broken.
    """

    if family not in ("legs", "wheels", "swim", "wings"):
        return None, "NO_FAMILY"
    boxes = part_boxes(family, parts)
    if not boxes:
        return None, "NO_PARTS"
    body = body_boxes(parts)
    facing = facing_of(parts)
    subject = subject.convert("RGBA")
    if family == "wheels":
        pieces, trunk, failures = _wheels(subject, boxes)
    else:
        if not body:
            return None, "NO_BODY"
        if family == "legs":
            if facing is None:
                return None, "NO_FACING"
            if len(boxes) not in (2, 4):
                return None, "LEG_COUNT"
            ground = max(box[3] for box in boxes)
            if any(box[3] < ground - _GROUND_SLACK for box in boxes):
                return None, "LEG_OFF_GROUND"
        pieces, trunk, failures = _hanging(subject, family, boxes, body, parts)
    if not pieces or (family in ("legs", "wings") and failures):
        return None, failures[0]
    return Rig(family, subject.size, trunk, tuple(pieces), facing, _padding(pieces)), "ok"


__all__ = ["Piece", "Rig", "build_rig"]
