"""The told journey of any vehicle, drawn by code over the scenes the words set.

The first scene opens on the child's drawing: it glows and the vehicle steps out of it. The last
but one scene on a road goes over a river: the road itself rises on a stone arch, the body tipped to
the slope, both wheels and the shadow on the deck. The last scene turns to sunset with the
headlights on. The brake light shows as the vehicle slows. Nothing is told by which vehicle it
is; no model is asked. Pure Pillow.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Final

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageStat

from sketch2life.infrastructure.story_video.layers.core.opening import INTRO_MS, DrawingOpening
from sketch2life.infrastructure.story_video.layers.core.setting import evening_sky

_BRIDGE_FROM: Final = 0.04  # shares of the frame's width where the road rises and lands
_BRIDGE_TO: Final = 0.96
_BRIDGE_HIGH: Final = 0.13  # of the frame's height: the far edge of the road at the crest
_NARROWER: Final = 0.07  # of the frame's height: the road loses this much of its width there
_RIVER: Final = (0.26, 0.74)  # shares of the frame's width: the banks under the road
_ROAD_GREY: Final = 60  # a row of the picture less saturated than this is road
_END_SHARE: Final = 0.2  # a lamp lies this close to either end of the vehicle
_MOST_LAMP: Final = 0.3  # a colour over more of the vehicle than this is its paint, not a lamp


def _ease(value: float) -> float:
    value = min(max(value, 0.0), 1.0)
    return value * value * (3.0 - 2.0 * value)


@dataclass
class VehicleRide(DrawingOpening):
    """What one scene of a vehicle's story adds to it; a fresh one for every scene."""

    turn_views: dict[str, Image.Image] = field(default_factory=dict)  # seen as it steps out
    bridge: bool = False
    sunset: bool = False
    base: float | None = None  # the road's level under the wheels, kept for the whole scene
    _wheel_share: float = field(default=0.2, repr=False)  # how far across the road they run
    _road: tuple[int, int] | None = field(default=None, repr=False)
    _under: Image.Image | None = field(default=None, repr=False)
    _canvas: Image.Image | None = field(default=None, repr=False)  # takes the deck shadow
    # -- the bridge ---------------------------------------------------------------------------

    def _hump(self, x: float, width: int) -> float:
        span = (x / width - _BRIDGE_FROM) / (_BRIDGE_TO - _BRIDGE_FROM)
        return math.sin(math.pi * min(max(span, 0.0), 1.0)) ** 2

    def deck(self, x: float, size: tuple[int, int]) -> float:
        """The road's height under the wheels at ``x``: level, then a hump over the water."""

        assert self.base is not None
        high = (_BRIDGE_HIGH + _NARROWER * self._wheel_share) * size[1]
        return self.base - high * self._hump(x, size[0])

    def draw_bridge(self, picture: Image.Image) -> None:
        """The bridge is the library's own plate (the car's ``bridge`` background): nothing is
        drawn over it. Only where the road lies is read, for the car's hump and shadow."""

        assert self.base is not None
        if self._road is None:
            self._road = _road_rows(picture, self.base)
        top, bottom = self._road
        self._wheel_share = min(max((self.base - top) / (bottom - top), 0.0), 1.0)
        self._canvas = picture

    def on_deck(
        self,
        layer: Image.Image,
        x: int,
        y: int,
        size: tuple[int, int],
    ) -> tuple[Image.Image, int, int]:
        """The vehicle tipped to the slope, each end's lowest point on the deck."""

        contacts = wheel_contacts(layer)
        if contacts is None:
            return layer, x, y
        (rear_x, rear_y), (front_x, front_y) = contacts
        ax, bx = x + rear_x, x + front_x
        if bx - ax < 4:
            return layer, x, y
        # Tipped, the two wheels are nearer each other along the road: find where they stand.
        tilt = math.atan2(front_y - rear_y, front_x - rear_x)
        axle = math.hypot(front_x - rear_x, front_y - rear_y)
        centre, half = (ax + bx) / 2, (bx - ax) / 2
        for _ in range(4):
            road_a = self.deck(centre - half, size)
            road_b = self.deck(centre + half, size)
            slope = math.atan2(road_a - road_b, 2 * half)
            half = axle * math.cos(slope) / 2
        angle = slope + tilt
        if self._canvas is not None:
            self._deck_shadow(centre - half, centre + half, size)
        pad = max(layer.size) // 3
        canvas = Image.new("RGBA", (layer.width + 2 * pad, layer.height + 2 * pad))
        canvas.paste(layer, (pad, pad))
        middle = (pad + (rear_x + front_x) / 2, pad + (rear_y + front_y) / 2)
        turned = canvas.rotate(math.degrees(angle), Image.Resampling.BICUBIC, center=middle)
        left = round(x + (rear_x + front_x) / 2 - middle[0])
        top = round((road_a + road_b) / 2 - middle[1])
        return turned, left, top

    def _deck_shadow(self, rear: float, front: float, size: tuple[int, int]) -> None:
        """A soft patch lying along the deck under the vehicle."""

        assert self._canvas is not None
        unit = size[1] / 720
        reach = (front - rear) * 0.4
        xs = [rear - reach + (front - rear + 2 * reach) * i / 24 for i in range(25)]
        thick = [13 * unit * math.sin(math.pi * i / 24) ** 0.5 for i in range(25)]
        upper = [(x, self.deck(x, size) - d) for x, d in zip(xs, thick, strict=True)]
        under = [(x, self.deck(x, size) + d) for x, d in zip(xs, thick, strict=True)]
        patch = Image.new("L", size, 0)
        ImageDraw.Draw(patch).polygon(upper + under[::-1], fill=70)
        self._canvas.paste((30, 40, 30), (0, 0), patch.filter(ImageFilter.GaussianBlur(3 * unit)))

    # -- light --------------------------------------------------------------------------------

    def evening(self, picture: Image.Image, ms: float) -> Image.Image:
        """The place turning to sunset over the first half of the last scene."""

        near = _ease(ms / max(1.0, self.duration_ms * 0.5))
        if near <= 0:
            return picture
        # The library's own evening: a glow toward the horizon; no sun is drawn by code.
        lit = evening_sky(picture).convert("RGB")
        return Image.blend(picture, lit, near)


def _road_rows(picture: Image.Image, base: float) -> tuple[int, int]:
    """The first and last row of the road the wheels stand on, found by its grey."""

    width, height = picture.size
    greys = picture.resize((64, height)).convert("HSV").getchannel("S")

    def grey(row: int) -> bool:
        return ImageStat.Stat(greys.crop((0, row, 64, row + 1))).median[0] < _ROAD_GREY

    at = min(max(round(base), 0), height - 1)
    top = bottom = at
    while top > 0 and grey(top - 1):
        top -= 1
    while bottom < height - 1 and grey(bottom + 1):
        bottom += 1
    if not 0.08 <= (bottom - top) / height <= 0.34:
        top, bottom = at - round(0.045 * height), at + round(0.17 * height)
    edge = round(height / 90)  # the pale lines along its sides are part of it
    top, bottom = max(0, top - edge), min(height - 1, bottom + edge)
    return top, max(bottom, top + 2)


def wheel_contacts(layer: Image.Image) -> tuple[tuple[float, float], tuple[float, float]] | None:
    """The lowest point of each end of the vehicle, in the layer's own pixels."""

    solid = layer.getchannel("A").point(lambda value: 255 if value > 96 else 0)
    box = solid.getbbox()
    if box is None:
        return None
    wide = box[2] - box[0]
    ends = []
    for left, right in ((box[0], box[0] + wide * 0.4), (box[2] - wide * 0.4, box[2])):
        part = solid.crop((round(left), box[1], round(right), box[3]))
        found = part.getbbox()
        if found is None:
            return None
        row = part.crop((0, found[3] - 3, part.width, found[3])).getbbox()
        if row is None:
            return None
        ends.append((round(left) + (row[0] + row[2]) / 2, float(box[1] + found[3])))
    return ends[0], ends[1]


def _colour_mask(layer: Image.Image, lamp: str) -> Image.Image:
    red, green, blue = layer.convert("RGB").split()
    high = red.point(lambda value: 255 if value > 190 else 0)
    if lamp == "head":
        warm = green.point(lambda value: 255 if value > 150 else 0)
        cold = blue.point(lambda value: 255 if value < 130 else 0)
    else:
        warm = green.point(lambda value: 255 if value < 110 else 0)
        cold = blue.point(lambda value: 255 if value < 120 else 0)
    seen = layer.getchannel("A").point(lambda value: 255 if value > 128 else 0)
    mask = ImageChops.darker(ImageChops.darker(high, warm), ImageChops.darker(cold, seen))
    return mask.filter(ImageFilter.MinFilter(3))


def _lamps_only(part: Image.Image, side: int) -> Image.Image:
    """The end's lamp colour without what runs on inward along the vehicle: a painted frame
    tube crosses into the end, a lamp sits there on its own."""

    inner = part.width - 1 if side < 0 else 0
    part = part.copy()
    for row in range(part.height):
        if part.getpixel((inner, row)) == 255:
            ImageDraw.floodfill(part, (inner, row), 0)
    return part


def lamp_at(layer: Image.Image, lamp: str) -> tuple[float, float, int] | None:
    """Where the drawn headlight (yellow) or tail light (red) is: its middle in the layer's
    pixels and the end it is on (-1 left, 1 right). ``None`` when none was drawn.
    """

    box = layer.getchannel("A").getbbox()
    if box is None:
        return None
    mask = _colour_mask(layer, lamp)
    area = layer.getchannel("A").histogram()[255]
    if not area or mask.histogram()[255] > _MOST_LAMP * area:
        return None
    wide = box[2] - box[0]
    best: tuple[int, float, float, int] | None = None
    for side, left, right in (
        (-1, box[0], box[0] + wide * _END_SHARE),
        (1, box[2] - wide * _END_SHARE, box[2]),
    ):
        part = _lamps_only(mask.crop((round(left), box[1], round(right), box[3])), side)
        found = part.getbbox()
        count = part.histogram()[255]
        if found is None or count < max(6, area // 1500):
            continue
        if best is None or count > best[0]:
            best = (
                count,
                round(left) + (found[0] + found[2]) / 2,
                box[1] + (found[1] + found[3]) / 2,
                side,
            )
    return None if best is None else (best[1], best[2], best[3])


def draw_lamps(
    picture: Image.Image,
    layer: Image.Image,
    at: tuple[int, int],
    *,
    head: float,
    brake: float,
) -> None:
    """The headlight beam and the brake light over the vehicle, as strong as told (0..1)."""

    unit = picture.size[1] / 720
    for lamp, strength, colour in (("head", head, (255, 250, 180)), ("tail", brake, (255, 40, 30))):
        if strength <= 0.02:
            continue
        found = lamp_at(layer, lamp)
        if found is None:
            continue
        cx, cy, side = at[0] + found[0], at[1] + found[1], found[2]
        glow = Image.new("L", picture.size, 0)
        draw = ImageDraw.Draw(glow)
        if lamp == "head":
            far = cx + side * 320 * unit
            draw.polygon(
                [
                    (cx, cy - 10 * unit),
                    (far, cy - 60 * unit),
                    (far, cy + 90 * unit),
                    (cx, cy + 10 * unit),
                ],
                fill=round(110 * strength),
            )
        radius = (34 if lamp == "head" else 40) * unit
        draw.ellipse(
            (cx - radius, cy - radius, cx + radius, cy + radius), fill=round(230 * strength)
        )
        picture.paste(colour, (0, 0), glow.filter(ImageFilter.GaussianBlur(12 * unit)))


__all__ = ["INTRO_MS", "VehicleRide", "draw_lamps", "lamp_at", "wheel_contacts"]
