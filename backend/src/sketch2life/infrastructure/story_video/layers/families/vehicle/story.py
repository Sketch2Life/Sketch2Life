"""The told journey of any vehicle, drawn by code over the scenes the words set.

The first scene opens on the child's drawing: it glows and the vehicle steps out of it. The last
but one scene on a road goes over a river: the road itself rises on a stone arch, the body tipped to
the slope, both wheels and the shadow on the deck. The last scene turns to sunset with the
headlights on. The brake light shows as the vehicle slows. Nothing is told by which vehicle it
is; no model is asked. Pure Pillow.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from typing import Final

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageStat

from sketch2life.infrastructure.story_video.layers.core.crayon import crayon, stroke
from sketch2life.infrastructure.story_video.layers.core.setting import evening_sky

INTRO_MS: Final = 3_400
_BRIDGE_FROM: Final = 0.04  # shares of the frame's width where the road rises and lands
_BRIDGE_TO: Final = 0.96
_BRIDGE_HIGH: Final = 0.13  # of the frame's height: the far edge of the road at the crest
_NARROWER: Final = 0.07  # of the frame's height: the road loses this much of its width there
_RIVER: Final = (0.26, 0.74)  # shares of the frame's width: the banks under the road
_ROAD_GREY: Final = 60  # a row of the picture less saturated than this is road
_END_SHARE: Final = 0.2  # a lamp lies this close to either end of the vehicle
_MOST_LAMP: Final = 0.3  # a colour over more of the vehicle than this is its paint, not a lamp
_PAPER: Final = (252, 250, 244)


def _ease(value: float) -> float:
    value = min(max(value, 0.0), 1.0)
    return value * value * (3.0 - 2.0 * value)


@dataclass
class VehicleRide:
    """What one scene of a vehicle's story adds to it; a fresh one for every scene."""

    duration_ms: int
    card: Image.Image | None = None  # the child's drawing, only for the opening scene
    card_box: tuple[float, float, float, float] = (0.2, 0.3, 0.8, 0.8)  # shares of the card
    bridge: bool = False
    sunset: bool = False
    base: float | None = None  # the road's level under the wheels, kept for the whole scene
    _wheel_share: float = field(default=0.2, repr=False)  # how far across the road they run
    _road: tuple[int, int] | None = field(default=None, repr=False)
    _under: Image.Image | None = field(default=None, repr=False)
    _canvas: Image.Image | None = field(default=None, repr=False)  # takes the deck shadow
    _card_plate: tuple[Image.Image, tuple[float, float, float, float]] | None = field(
        default=None,
        repr=False,
    )

    @property
    def intro_ms(self) -> float:
        return 0.0 if self.card is None else min(INTRO_MS, self.duration_ms * 0.7)

    def introducing(self, ms: float) -> bool:
        return ms < self.intro_ms

    # -- the drawing comes to life -----------------------------------------------------------

    def _plate(
        self, size: tuple[int, int]
    ) -> tuple[Image.Image, tuple[float, float, float, float]]:
        """The child's drawing on a table, and where its vehicle lies on the frame."""

        if self._card_plate is None:
            assert self.card is not None
            width, height = size
            card = self.card.convert("RGB")
            cover = max(width / card.width, height / card.height)
            table = (
                card.resize(
                    (math.ceil(card.width * cover), math.ceil(card.height * cover)),
                    Image.Resampling.BILINEAR,
                )
                .crop((0, 0, width, height))
                .filter(ImageFilter.GaussianBlur(26))
            )
            table = table.point(lambda value: round(value * 0.6))
            fit = min(width * 0.86 / card.width, height * 0.9 / card.height)
            shown = card.resize(
                (max(1, round(card.width * fit)), max(1, round(card.height * fit))),
                Image.Resampling.LANCZOS,
            )
            left, top = (width - shown.width) // 2, (height - shown.height) // 2
            table.paste(shown, (left, top))
            box = self.card_box
            self._card_plate = (
                table,
                (
                    left + box[0] * shown.width,
                    top + box[1] * shown.height,
                    left + box[2] * shown.width,
                    top + box[3] * shown.height,
                ),
            )
        return self._card_plate

    def _rubbed_out(self, size: tuple[int, int], gone: float) -> Image.Image:
        """The plate with the drawn vehicle faded to paper as it leaves."""

        plate, box = self._plate(size)
        if gone <= 0:
            return plate.copy()
        mask = Image.new("L", size, 0)
        ImageDraw.Draw(mask).rounded_rectangle(box, radius=30, fill=round(255 * gone))
        return Image.composite(
            Image.new("RGB", size, _PAPER),
            plate,
            mask.filter(ImageFilter.GaussianBlur(14)),
        )

    def intro(
        self,
        world: Image.Image,
        layer: Image.Image,
        x: int,
        y: int,
        ms: float,
    ) -> tuple[Image.Image, Image.Image, int, int]:
        """The picture and the vehicle at one moment of the opening.

        The world opens in a circle round the vehicle, so the paper never lies over the road as
        a see-through sheet.
        """

        size = world.size
        total = self.intro_ms
        share = ms / total
        _plate, box = self._plate(size)
        fly = _ease((share - 0.5) / 0.5)
        opening = _ease((share - 0.5) / 0.42)
        picture = self._rubbed_out(size, _ease((share - 0.45) / 0.15))
        solid = layer.getchannel("A").getbbox() or (0, 0, layer.width, layer.height)
        drawn = layer.crop(solid)
        home_w, home_h = box[2] - box[0], box[3] - box[1]
        start_wide = min(home_w, home_h * drawn.width / max(drawn.height, 1))
        wide = start_wide + (drawn.width - start_wide) * fly
        tall = wide * drawn.height / max(drawn.width, 1)
        start = ((box[0] + box[2]) / 2, box[3] - (start_wide * drawn.height / drawn.width) / 2)
        end = (x + (solid[0] + solid[2]) / 2, y + (solid[1] + solid[3]) / 2)
        cx = start[0] + (end[0] - start[0]) * fly
        cy = start[1] + (end[1] - start[1]) * fly - size[1] * 0.16 * math.sin(math.pi * fly)
        if opening > 0:
            radius = opening * math.hypot(*size)
            mask = Image.new("L", size, 0)
            ImageDraw.Draw(mask).ellipse(
                (cx - radius, cy - radius, cx + radius, cy + radius), fill=255
            )
            picture = Image.composite(world, picture, mask.filter(ImageFilter.GaussianBlur(4)))
            if opening < 1:
                ImageDraw.Draw(picture).ellipse(
                    (cx - radius, cy - radius, cx + radius, cy + radius),
                    outline=(255, 214, 70),
                    width=10,
                )
        moved = drawn.resize((max(1, round(wide)), max(1, round(tall))), Image.Resampling.BICUBIC)
        left, top = round(cx - moved.width / 2), round(cy - moved.height / 2)
        glow = _ease((share - 0.15) / 0.2) * (1.0 - _ease((share - 0.7) / 0.25))
        if glow > 0:
            beat = 0.8 + 0.2 * math.sin(ms / 90)
            halo = Image.new("L", size, 0)
            halo.paste(moved.getchannel("A"), (left, top))
            halo = halo.filter(ImageFilter.MaxFilter(15)).filter(ImageFilter.GaussianBlur(18))
            inside = Image.new("L", size, 0)
            inside.paste(moved.getchannel("A"), (left, top))
            # A glow round the vehicle, not over it: its colours stay seen.
            halo = ImageChops.subtract(halo, inside.point(lambda value: round(value * 0.8)))
            halo = halo.point(lambda value: min(255, round(value * 1.6 * glow * beat)))
            picture.paste((255, 214, 60), (0, 0), halo)
            _sparks(picture, (cx, cy), (moved.width, moved.height), ms, glow)
        appear = _ease((share - 0.28) / 0.2)
        moved.putalpha(moved.getchannel("A").point(lambda value: round(value * appear)))
        return picture, moved, left, top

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
        """The river across the road, and the road itself lifted over it on a stone arch."""

        assert self.base is not None
        width, height = picture.size
        if self._road is None:
            self._road = _road_rows(picture, self.base)
        top, bottom = self._road
        self._wheel_share = min(max((self.base - top) / (bottom - top), 0.0), 1.0)
        whole = picture.copy()  # the road as it lies, read before the river goes over it
        if self._under is None:
            self._under = _under_bridge(picture, top, bottom)
        picture.paste(self._under, (0, 0), self._under)

        # The same road, column by column higher and narrower: its dashes follow the hump.
        high, narrower = _BRIDGE_HIGH * height, _NARROWER * height
        xs = [float(round(width * i / 64)) for i in range(65)]
        far = [top - high * self._hump(x, width) for x in xs]
        near = [bottom - (high + narrower) * self._hump(x, width) for x in xs]
        mesh = []
        for i in range(64):
            quad: list[float] = []
            for x, row in ((i, 0), (i, height), (i + 1, height), (i + 1, 0)):
                scale = (bottom - top) / (near[x] - far[x])
                quad += (xs[x], top + (row - far[x]) * scale)
            mesh.append(((int(xs[i]), 0, int(xs[i + 1]), height), quad))
        lifted = whole.transform(
            picture.size, Image.Transform.MESH, mesh, Image.Resampling.BILINEAR
        )
        mask = Image.new("L", (width * 2, height * 2), 0)
        ImageDraw.Draw(mask).polygon(
            [(2 * x, 2 * y) for x, y in zip(xs, far, strict=True)]
            + [(2 * x, 2 * y) for x, y in zip(xs[::-1], near[::-1], strict=True)],
            fill=255,
        )
        picture.paste(lifted, (0, 0), mask.resize(picture.size, Image.Resampling.LANCZOS))
        self._face(picture, list(zip(xs, far, strict=True)), list(zip(xs, near, strict=True)))
        self._canvas = picture

    def _face(
        self,
        picture: Image.Image,
        far: list[tuple[float, float]],
        near: list[tuple[float, float]],
    ) -> None:
        """The bridge's stone side with its arch over the water, and the rail on the far side."""

        assert self._road is not None
        width, height = picture.size
        unit = height / 720
        bottom = self._road[1]
        left, right = width * _RIVER[0], width * _RIVER[1]
        span = [(x, y) for x, y in near if _BRIDGE_FROM <= x / width <= _BRIDGE_TO]
        lower = []
        for x, y in span:
            opening = math.sin(math.pi * min(max((x - left) / (right - left), 0.0), 1.0))
            foot = bottom + 6 * unit - 0.15 * height * opening**0.6
            lower.append((x, max(y + 26 * unit, foot)))
        crayon(picture, span + lower[::-1], (196, 160, 122), unit, seed=3)
        stroke(picture, lower, (146, 108, 78), 6 * unit)
        stones = ImageDraw.Draw(picture)
        for (x, y), (_, below) in zip(span[2::3], lower[2::3], strict=True):
            if below - y > 18 * unit:
                stones.line(
                    (x, y + 8 * unit, x - 5 * unit, below - 6 * unit),
                    fill=(160, 122, 90),
                    width=max(1, round(3 * unit)),
                )
        stroke(picture, near, (240, 228, 196), 9 * unit)
        rail = [(x, y - 46 * unit) for x, y in far if 0.14 <= x / width <= 0.86]
        for x, y in rail[::4]:
            stroke(picture, [(x, y), (x, y + 50 * unit)], (164, 108, 66), 9 * unit)
        stroke(picture, rail, (178, 118, 72), 10 * unit)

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
        # The library's own evening: a glow toward the horizon and a low sun.
        lit = evening_sky(picture).convert("RGB")
        _sinking_sun(lit, picture, near)
        return Image.blend(picture, lit, near)


def _sinking_sun(lit: Image.Image, day: Image.Image, near: float) -> None:
    """An orange sun going down, seen only where the day's picture is open blue sky."""

    width, height = day.size
    red, _green, blue = day.convert("RGB").split()
    sky = ImageChops.subtract(blue, red).point(lambda value: 255 if value > 45 else 0)
    sun = Image.new("L", day.size, 0)
    cx, cy, radius = width * 0.74, height * (0.24 + 0.22 * near), height * 0.085
    ImageDraw.Draw(sun).ellipse((cx - radius, cy - radius, cx + radius, cy + radius), fill=255)
    soft = sun.filter(ImageFilter.GaussianBlur(height * 0.006))
    halo = sun.filter(ImageFilter.GaussianBlur(height * 0.07)).point(lambda value: value * 2)
    lit.paste((255, 196, 96), (0, 0), ImageChops.multiply(halo, sky))
    lit.paste((255, 150, 48), (0, 0), ImageChops.multiply(soft, sky))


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


def _under_bridge(picture: Image.Image, top: int, bottom: int) -> Image.Image:
    """What shows once the road is lifted: grass where it lay, and the river coming through."""

    width, height = picture.size
    unit = height / 720
    plate = Image.new("RGBA", picture.size)
    band = picture.crop((0, max(0, top - round(34 * unit)), width, max(1, top - round(6 * unit))))
    green = tuple(round(value) for value in ImageStat.Stat(band.convert("RGB")).median)
    start, end = width * _BRIDGE_FROM, width * _BRIDGE_TO
    ground: list[tuple[float, float]] = [
        (start, float(top)), (end, float(top)), (end, float(bottom)), (start, float(bottom)),
    ]
    crayon(plate, ground, (green[0], green[1], green[2]), unit, seed=1)

    far = max(0, top - round(0.23 * height))
    banks = []
    for side in (-1, 1):
        points = []
        for i in range(17):
            row = far + (height - far) * i / 16
            down = (row - far) / max(height - far, 1)
            half = (_RIVER[1] - _RIVER[0]) / 2 * (0.02 + 1.18 * down**0.9)
            sway = 0.035 * math.sin(down * 7.0)
            points.append((width * (0.5 + sway + side * half), row))
        banks.append(points)
    water = banks[0] + banks[1][::-1]
    crayon(plate, water, (112, 188, 236), unit, seed=2)
    chance = random.Random(7)
    for _ in range(46):
        row = chance.uniform(far + 14 * unit, height)
        near = min(int((row - far) / max(height - far, 1) * 16), 15)
        lo, hi = banks[0][near][0] + 20 * unit, banks[1][near][0] - 60 * unit
        if hi > lo:
            x = chance.uniform(lo, hi)
            stroke(plate, [(x, row), (x + 18 * unit, row - 4 * unit), (x + 38 * unit, row)],
                    (226, 244, 255), 4 * unit)
    for points in banks:
        stroke(plate, points, (226, 204, 140), 13 * unit)
        stroke(plate, points, (80, 156, 208), 4 * unit)
    return plate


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
        part = mask.crop((round(left), box[1], round(right), box[3]))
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


def _sparks(
    picture: Image.Image,
    centre: tuple[float, float],
    size: tuple[int, int],
    ms: float,
    strength: float,
) -> None:
    draw = ImageDraw.Draw(picture)
    for index in range(14):
        life = (ms / 1400 + index / 14) % 1.0
        angle = index * 2.4
        x = centre[0] + math.cos(angle) * (size[0] * 0.55 + life * 90)
        y = centre[1] + math.sin(angle) * (size[1] * 0.6 + life * 70)
        radius = 11 * (1.0 - life) * strength + 2
        points = []
        for point in range(10):
            turn = -math.pi / 2 + point * math.pi / 5
            reach = radius if point % 2 == 0 else radius * 0.42
            points.append((x + reach * math.cos(turn), y + reach * math.sin(turn)))
        draw.polygon(points, fill=(255, 214, 70))


__all__ = ["INTRO_MS", "VehicleRide", "draw_lamps", "lamp_at", "wheel_contacts"]
