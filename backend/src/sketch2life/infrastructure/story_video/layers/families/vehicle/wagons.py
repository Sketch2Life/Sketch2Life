"""The wagons a train drawn without them pulls, made from the engine's own drawing: a box drawn
in its crayon (its outline colour, its paper, its colouring-in strokes in its second colour) on
two copies of its own fullest wheel. They stand on the engine's wheel line, hang on a short
coupling just behind it and roll with it: their wheels turn by the same way gone.

Nothing is taken from another picture. The strokes follow a seed of their own, so they stay still
from frame to frame.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, replace
from typing import Final

import numpy as np
from PIL import Image, ImageDraw

from sketch2life.infrastructure.story_video.layers.families.vehicle import landing_gear
from sketch2life.infrastructure.story_video.layers.families.vehicle.rig_vehicle import (
    VehicleRig,
    clean_wheel,
    turning_marks,
)

COUNT: Final = 3  # at least this many wagons; one more when the picture has room
MOST: Final = 5
ROOM: Final = 0.9  # the whole train is at most this share of its picture wide
_WHEEL_OF: Final = 0.19  # a wagon wheel's radius, of the wagon's length at most
_AXLES: Final = (0.24, 0.76)  # where its two wheels are along it: clear of each other and the next
_WIDE: Final = 0.5  # a wagon's length, of the engine's
_SQUAT: Final = 0.8  # a wagon is at most this tall, of its length
IN_PICTURE: Final = 7.5  # a wagon is at most this share (1/n) of its picture's width
_TALL: Final = 0.6  # a wagon's body height, of the engine's height above its wheel line
_COATS: Final = 2  # how often its box is gone over with the crayon it is coloured in with
_TUCK: Final = 0.8  # how far the wheels reach up into the body, of their radius
_GAP: Final = 0.55  # between two cars, of a wheel's radius: room to see how they are coupled
_IRON: Final = (62, 64, 74, 255)  # the bar and the ring between two cars
_ACCENT: Final = 120.0  # RGB distance from the outline colour of a second colour


@dataclass(frozen=True)
class Consist:
    """The wagons behind an engine, in the engine's pixels (the rig's picture)."""

    wheel: Image.Image  # the engine's fullest wheel, square, centred
    radius: float
    wheel_y: float
    top: float
    length: float
    body: Image.Image  # one wagon body, its wheels left out
    rear: float  # the engine's trailing end (x)
    pad: float  # the body picture's room round its box
    count: int = 2  # how many wagons
    small: float = 0.0  # the wagons' own wheel radius (smaller than the engine's)
    reach: float = 0.0  # the whole line of wagons, from the engine's rear to the last end

    def draw(self, picture: Image.Image, corner: tuple[float, float], faces_left: bool,
             turn: float, lift: float = 0.0) -> None:
        """Both wagons on ``picture``, the engine's picture laid with its corner at ``corner``;
        ``turn`` is the engine's wheel turn (radians), ``lift`` how far its body is sprung up."""

        x0, y0 = corner
        direction = 1 if faces_left else -1
        gap = _GAP * self.radius
        hitch = x0 + self.rear
        wheel = self.wheel.rotate(math.degrees(turn), resample=Image.Resampling.BICUBIC)
        half = wheel.width / 2
        wheel_y = self.wheel_y + self.radius - self.small  # tyres on the same rails
        top_of_wheel = y0 + self.wheel_y + self.radius - 2 * self.small
        # Low on the cars, where trains are coupled: just over their floors.
        bar_y = top_of_wheel + (_TUCK - 0.45) * self.small - lift
        bar = max(3, round(0.13 * self.radius))
        draw = ImageDraw.Draw(picture)
        for index in range(self.count):
            near = hitch + direction * gap
            left = near if faces_left else near - self.length
            # The coupling: an iron bar across the gap, a little way under both cars, and the ring
            # that holds them together in the middle of it.
            reach, ring = direction * 0.2 * gap, 0.2 * gap
            # (On the engine it is hung on its very end, its own drawing is not run over.)
            draw.line([(hitch - (reach if index else 0.0), bar_y), (near + reach, bar_y)],
                      fill=_IRON, width=bar)
            middle = (hitch + near) / 2
            draw.ellipse((middle - ring, bar_y - ring, middle + ring, bar_y + ring),
                         outline=_IRON, width=max(2, round(0.7 * bar)))
            for share in _AXLES:
                cx = left + share * self.length
                picture.paste(wheel, (round(cx - half), round(y0 + wheel_y - half)), wheel)
            body_y = y0 + self.top - lift + 0.01 * index * self.radius
            picture.paste(self.body, (round(left - self.pad), round(body_y)), self.body)
            hitch = near + direction * self.length


def _crayons(picture: Image.Image) -> list[tuple[int, int, int]]:
    """The drawing's crayons, most used first: the medians of its coloured marks split by hue
    (grey and black marks, its tyres and pencil, are not crayons)."""

    pixels = np.asarray(picture.convert("RGBA")).astype(np.float32)
    rgb = pixels[..., :3]
    marks = (pixels[..., 3] > 150) & (rgb.max(axis=2) - rgb.min(axis=2) > 50)
    if marks.sum() < 0.01 * max(int((pixels[..., 3] > 150).sum()), 1):
        return []
    hue = np.asarray(Image.fromarray(rgb.astype(np.uint8)).convert("HSV"))[..., 0][marks]
    colours = rgb[marks]
    counts = np.bincount(hue // 16, minlength=16)
    found: list[tuple[int, int, int]] = []
    for band in np.argsort(counts)[::-1][:4]:
        if counts[band] < 0.08 * len(colours):
            break
        tone = np.median(colours[hue // 16 == band], axis=0)
        if all(np.abs(tone - np.array(c)).sum() > _ACCENT for c in found):
            found.append((int(tone[0]), int(tone[1]), int(tone[2])))
    return found


def _along(corners: list[tuple[float, float]], pieces: int) -> list[tuple[float, float]]:
    """The closed outline through ``corners`` with ``pieces`` points along each side, so a
    crayon going round it wavers as a hand does, not only at the corners."""

    points: list[tuple[float, float]] = []
    for (ax, ay), (bx, by) in zip(corners, [*corners[1:], corners[0]], strict=True):
        points += [(ax + (bx - ax) * k / pieces, ay + (by - ay) * k / pieces)
                   for k in range(pieces)]
    return points


def _body(style: landing_gear.GearStyle, accent: tuple[int, int, int] | None,
          size: tuple[int, int]) -> Image.Image:
    """A wagon's box drawn as the engine was: its paper coloured in with loose back-and-forth
    crayon scribbles, a crayon outline gone over a few times, a window."""

    width, height = size
    pad = math.ceil(2 * style.width)
    layer = Image.new("RGBA", (width + 2 * pad, height + 2 * pad))
    chance = random.Random(style.seed + 7)
    box: list[tuple[float, float]] = [
        (pad, pad), (pad + width, pad), (pad + width, pad + height), (pad, pad + height)]
    ImageDraw.Draw(layer).polygon(box, fill=(*style.fill, 255))
    if style.hatch or accent is not None:
        mask = Image.new("L", layer.size)
        ImageDraw.Draw(mask).polygon(box, fill=255)
        strokes = Image.new("RGBA", layer.size)
        for crayon in (accent or style.outline,) * _COATS:
            x = pad - 0.3 * height
            while x < pad + width:
                # A zigzag that slants up and to the right.
                points: list[tuple[float, float]] = []
                for turn in range(chance.randint(3, 6)):
                    lean = 0.55 * height * chance.uniform(0.7, 1.3)
                    across = x + turn * chance.uniform(2.0, 4.0) * style.width
                    low = pad + height * chance.uniform(0.75, 1.05)
                    points += [(across, low), (across + lean, low - height * chance.uniform(
                        0.75, 1.05))]
                landing_gear._pencil(strokes, points, crayon, 0.7 * style.width, chance,
                                     passes=1, wobble=0.9)
                x += chance.uniform(2.5, 5.0) * style.width
        strokes.putalpha(Image.fromarray(np.minimum(
            np.asarray(strokes.getchannel("A")), np.asarray(mask))))
        layer.alpha_composite(strokes)
    landing_gear._pencil(layer, _along(box, 6), style.outline, style.width, chance,
                         closed=True, passes=3, wobble=max(style.wobble, 0.6))
    pane = (pad + 0.3 * width, pad + 0.2 * height, pad + 0.7 * width, pad + 0.55 * height)
    ImageDraw.Draw(layer).rectangle(pane, fill=(*style.fill, 255))
    corners = [(pane[0], pane[1]), (pane[2], pane[1]), (pane[2], pane[3]), (pane[0], pane[3])]
    landing_gear._pencil(layer, corners, style.outline, 0.7 * style.width, chance, closed=True,
                         passes=2, wobble=max(style.wobble, 0.6))
    grained = landing_gear._grained(layer, style.seed)
    # The crayon skips on the paper, but the paper of the box is whole: nothing shows through.
    solid = Image.new("RGBA", layer.size)
    ImageDraw.Draw(solid).polygon(box, fill=(*style.fill, 255))
    solid.alpha_composite(grained)
    return solid


def _inked(wheel: Image.Image) -> Image.Image:
    """A small wheel thins the engine wheel's black ink as it shrinks: darken the ink that is
    left, so the wagons' wheels look like the engine's, not paler ones."""

    data = np.asarray(wheel.convert("RGBA")).astype(np.float32)
    grey = data[..., :3].mean(axis=2, keepdims=True)
    data[..., :3] = np.where(grey < 150, data[..., :3] * 0.45, data[..., :3])
    return Image.fromarray(np.clip(data, 0, 255).astype(np.uint8), "RGBA")


def build(
    rig: VehicleRig, picture: Image.Image, name: str = "", longest: float = float("inf"),
    room: float = float("inf"),
) -> Consist | None:
    """The wagons behind ``rig``'s engine drawn as ``picture``, each at most ``longest`` long (so
    the train stays in its picture), or ``None`` when its crayon cannot be read."""

    style = landing_gear.style_of(picture, name)
    if style is None or not rig.radii:
        return None
    margin = rig.skin.margin
    wheels = [(rig.centres.get(n, rig.skin.bones[n].a), r) for n, r in rig.radii.items()]
    pixels = np.asarray(picture.convert("RGBA"))
    ys, xs = np.mgrid[0:picture.height, 0:picture.width]

    def filled(centre: tuple[float, float], radius: float) -> float:
        disc = np.hypot(xs - centre[0], ys - centre[1]) <= 0.8 * radius
        return float((pixels[..., 3][disc] > 150).mean()) if disc.any() else 0.0

    centre, radius = max(wheels, key=lambda w: filled(*w))
    side = math.ceil(1.08 * radius)
    crop = picture.crop((round(centre[0]) - side, round(centre[1]) - side,
                         round(centre[0]) + side, round(centre[1]) + side)).convert("RGBA")
    ring = Image.new("L", crop.size)
    ImageDraw.Draw(ring).ellipse((side - 1.06 * radius, side - 1.06 * radius,
                                  side + 1.06 * radius, side + 1.06 * radius), fill=255)
    paper = Image.new("RGBA", crop.size, (*style.fill, 255))
    inner = Image.new("L", crop.size)
    ImageDraw.Draw(inner).ellipse((side - 0.85 * radius, side - 0.85 * radius,
                                   side + 0.85 * radius, side + 0.85 * radius), fill=255)
    paper.putalpha(inner)
    wheel = Image.alpha_composite(paper, crop)
    wheel.putalpha(Image.fromarray(np.minimum(np.asarray(wheel.getchannel("A")),
                                              np.asarray(ring))))
    if rig.marked:  # its wheels are seen to turn as the engine's are
        wheel = turning_marks(wheel, (side, side), radius, always=True) or wheel
    alpha = pixels[..., 3] > 40
    rows = np.nonzero(alpha.any(axis=1))[0]
    cols = np.nonzero(alpha.any(axis=0))[0]
    if not len(rows):
        return None
    wheel_y = (rig.rail or float(np.mean([c[1] + radius for c, _ in wheels]))) - radius
    engine_top = float(rows.min())
    engine_width = float(cols.max() - cols.min())
    length = max(4.0, min(_WIDE * engine_width, longest))
    gap = _GAP * radius
    # Four wagons at least ("many"): shorter ones where the picture has no room for more.
    length = max(4.0, min(length, (ROOM * room - engine_width) / COUNT - gap))
    count = MOST if engine_width + MOST * (length + gap) <= ROOM * room else COUNT
    small = min(radius, _WHEEL_OF * length)
    # The wagons' tyres stand on the engine's wheel line: their body sits on those small wheels.
    bottom = wheel_y + radius - 2 * small + _TUCK * small
    tall = max(4.0, _TALL * (bottom - engine_top))
    tall = min(tall, _SQUAT * length)  # a short wagon is a low one too
    crayons = _crayons(picture)
    if crayons:  # coloured in with the crayon used most, edged with its second, as the engine is
        style = replace(style, outline=crayons[min(1, len(crayons) - 1)], hatch=True,
                        width=max(style.width, 0.012 * picture.height),
                        wobble=max(style.wobble, 0.35))
    accent = crayons[0] if len(crayons) > 1 else None
    body = _body(style, accent, (round(length), round(tall)))
    pad = (body.width - round(length)) / 2
    faces_left = rig.at["front"][0] < rig.at["rear"][0]
    # Its trailing end where the wagons hang on: at their height, not a roof that overhangs.
    band = alpha[max(0, round(bottom - tall)):max(1, round(bottom))]
    ends = np.nonzero(band.any(axis=0))[0]
    ends = ends if len(ends) else cols
    rear = float(ends.max() if faces_left else ends.min())
    if rig.pins:  # an engine with clean spoked wheels: the wagons roll on the same ones
        small_wheel = clean_wheel(small)
    else:
        small_wheel = _inked(wheel.resize((max(2, round(wheel.width * small / radius)),) * 2,
                                          Image.Resampling.LANCZOS))
    return Consist(
        wheel=small_wheel,
        radius=radius, wheel_y=wheel_y + margin, top=bottom - tall - pad + margin,
        length=length, body=body, rear=rear + margin, pad=pad, count=count, small=small,
        reach=count * (length + gap),
    )
