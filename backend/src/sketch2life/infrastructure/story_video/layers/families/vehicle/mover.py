"""A vehicle as the traveller of a ride story: its clean redraw side on, with turning wheels and
lamps, and the other redrawn views it turns to. Everything moves by code. Pure Pillow and numpy.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from typing import Final

import numpy as np
from PIL import Image, ImageFilter

from sketch2life.infrastructure.story_video.layers.core.cutout import pieces_of
from sketch2life.infrastructure.story_video.layers.core.ride_world import glow, paste

_WIDE: Final = 250  # the side view's width on a 1280 wide frame
_TALL: Final = 220  # and its most height
_PEDALLED: Final = (340, 250)  # a bicycle is thin and open: it needs more room to be seen
_VIEW_WIDEN: Final = {"front": 1.3}  # a redrawn front reads too narrow as it is
_LAMP_MOST: Final = 0.04  # a colour over more of the vehicle than this is its paint


def _ground_shadow(
    frame: Image.Image, x: float, ground: float, width: float, strength: float,
) -> None:
    glow(frame, x, ground - 2, width * 0.45, max(3.0, width * 0.03), (40, 35, 30), strength, 7)


def _glazed(sprite: Image.Image) -> Image.Image:
    """White shut inside the outline reads as a hole on a sky: it is tinted as glass."""

    data = np.asarray(sprite.convert("RGBA")).copy()
    solid = data[..., 3] > 250
    inner = np.asarray(
        Image.fromarray((solid * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(9))
    ) > 0
    rows = np.arange(data.shape[0])[:, None]
    glass = inner & (data[..., :3].min(axis=2) >= 225) & (rows < 0.62 * data.shape[0])
    data[glass, :3] = (data[glass, :3] * np.array([0.82, 0.92, 1.0])).astype(np.uint8)
    return Image.fromarray(data, "RGBA")


def _lamps(
    sprite: Image.Image, colour: str, left: float, right: float,
) -> list[tuple[float, float]]:
    """The middles of the small drawn lamps of one colour between two shares of the width."""

    data = np.asarray(sprite.convert("RGBA")).astype(np.int16)
    r, g, b, a = (data[..., i] for i in range(4))
    if colour == "yellow":
        found = (r > 190) & (g > 140) & (b < 130) & (g > r * 0.68)
    else:
        found = (r > 165) & (g < 105) & (b < 110)
    found &= a > 128
    columns = np.arange(sprite.width)[None, :] / max(sprite.width, 1)
    found &= (columns >= left) & (columns <= right)
    mask = Image.fromarray((found * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(3))
    most = _LAMP_MOST * float((a > 128).sum())
    least = max(12.0, most * 0.04)
    spots = []
    for piece in pieces_of(mask, 0.0):
        area = piece.histogram()[255]
        box = piece.getbbox()
        if box is not None and least <= area <= most:
            spots.append((area, ((box[0] + box[2]) / 2, (box[1] + box[3]) / 2)))
    return [spot for _area, spot in sorted(spots, reverse=True)[:2]]


class VehicleMover:
    """Sprites facing left. ``wheels`` are (x, y, radius) in the side picture's pixels."""

    def __init__(
        self, side: Image.Image, wheels: Sequence[tuple[float, float, float]],
        views: Mapping[str, Image.Image] | None = None, *, pedalled: bool = False,
        lamps: bool = True,
    ) -> None:
        side = _glazed(side)
        box = side.getchannel("A").getbbox() or (0, 0, side.width, side.height)
        side = side.crop(box)
        wheels = [(x - box[0], y - box[1], r) for x, y, r in wheels]
        # A pedalled one has no lamps, and head on it is a line: it is only shown side on. A rail
        # engine's red window frame reads as a tail lamp, so it is given none either.
        self.lamps = lamps and not pedalled
        wide, tall = _PEDALLED if pedalled else (_WIDE, _TALL)
        views = None if pedalled else views
        self.width = min(float(wide), tall * side.width / max(side.height, 1))
        k = self.width / side.width
        self.height = side.height * k
        body = np.asarray(side).copy()
        rows, cols = np.mgrid[0 : side.height, 0 : side.width]
        turning = []
        for cx, cy, r in wheels:
            d = np.hypot(cols - cx, rows - cy)
            body[d < r + 1.5, 3] = 0
            half = int(math.ceil(r)) + 3
            square = side.crop((round(cx) - half, round(cy) - half,
                                round(cx) + half, round(cy) + half))
            yy, xx = np.mgrid[0 : 2 * half, 0 : 2 * half]
            disc = np.clip(r + 1.5 - np.hypot(xx - half, yy - half), 0, 1)
            pixels = np.asarray(square).copy()
            pixels[..., 3] = (pixels[..., 3] * disc).astype(np.uint8)
            turning.append((Image.fromarray(pixels, "RGBA"), round(cx), round(cy), half, r))
        self._body = Image.fromarray(body, "RGBA")
        self._wheels = turning
        self._k = k
        # The tyres stand on the row given as the ground, not the picture's lowest pixel.
        self._ground = max((cy + r for _x, cy, r in wheels), default=float(side.height))
        self.wheel_radius = k * (sum(r for _x, _y, r in wheels) / len(wheels) if wheels else 20.0)
        xs = sorted(x for x, _y, _r in wheels)
        self.base = k * (xs[-1] - xs[0]) if len(xs) > 1 else self.width * 0.6
        self._head = _lamps(side, "yellow", 0.0, 0.35) or [(side.width * 0.04, side.height * 0.62)]
        self._tail = _lamps(side, "red", 0.75, 1.0) or [(side.width * 0.96, side.height * 0.62)]
        self._views: dict[str, tuple[
            Image.Image, list[tuple[float, float]], list[tuple[float, float]]]] = {}
        for name, picture in (views or {}).items():
            found = picture.getchannel("A").getbbox()
            if found is None:
                continue
            shown = _glazed(picture).crop(found)
            wide, tall = shown.width, shown.height
            pair = [(wide * 0.2, tall * 0.66), (wide * 0.8, tall * 0.66)]
            heads: list[tuple[float, float]] = []
            tails: list[tuple[float, float]] = []
            if name == "rear":
                tails = _lamps(shown, "red", 0.0, 1.0) or _lamps(shown, "yellow", 0.0, 1.0) or pair
            else:
                heads = _lamps(shown, "yellow", 0.0, 1.0) or (pair if name == "front" else pair[:1])
            self._views[name] = (shown, heads, tails)

    def has_view(self, name: str) -> bool:
        return name == "side" or name in self._views

    def view_width(self, name: str, tall: float) -> float:
        if name not in self._views:
            return self.width
        sprite = self._views[name][0]
        return sprite.width * tall / sprite.height * _VIEW_WIDEN.get(name, 1.0)

    def draw(
        self, frame: Image.Image, x: float, ground: float, *, view: str = "side",
        travelled: float = 0.0, bob: float = 0.0, tall: float | None = None,
        head: float = 0.0, tail: float = 0.0, beam: bool = False, mirrored: bool = False,
    ) -> None:
        """The vehicle with its middle at ``x`` and its tyres on ``ground``."""

        if not self.lamps:
            head, tail, beam = 0.0, 0.0, False
        if view != "side" and view in self._views:
            self._draw_view(frame, x, ground, view, tall or self.height, bob, head, tail)
            return
        k = self._k * (1.0 if tall is None else tall / self.height)
        canvas = Image.new("RGBA", (self._body.width + 8, self._body.height + 16))
        body = self._body
        top = 8 + round(bob / k)
        if not self._wheels:
            body = body.resize((body.width, max(1, body.height - (top - 8))),
                               Image.Resampling.BICUBIC)
            top = 8 + self._body.height - body.height
        canvas.alpha_composite(body, (4, top))
        for wheel, cx, cy, half, radius in self._wheels:
            # The source faces left. Rotate counterclockwise before any horizontal mirror.
            angle = math.degrees(travelled / max(radius * k, 1.0))
            turned = wheel.rotate(angle, Image.Resampling.BICUBIC)
            canvas.alpha_composite(turned, (cx - half + 4, cy - half + 8))
        shown = canvas.resize(
            (max(1, round(canvas.width * k)), max(1, round(canvas.height * k))),
            Image.Resampling.LANCZOS,
        )
        if mirrored:
            shown = shown.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        left, top = x - shown.width / 2, ground - (self._ground + 8) * k
        _ground_shadow(frame, x, ground, self._body.width * k, 0.45)
        paste(frame, shown, left, top)

        def at(spot: tuple[float, float]) -> tuple[float, float]:
            px = left + (spot[0] + 4) * k
            if mirrored:
                px = 2 * x - px
            return px, top + (spot[1] + 8) * k + bob

        if head > 0:
            hx, hy = at(self._head[0])
            if beam:
                _beam(frame, hx, hy, head)
            glow(frame, hx, hy, 22, 20, (255, 252, 180), 0.95 * head, 11)
        if tail > 0:
            tx, ty = at(self._tail[0])
            glow(frame, tx + 3, ty, 17, 22, (255, 25, 15), tail, 9)

    def _draw_view(
        self, frame: Image.Image, x: float, ground: float, view: str, tall: float,
        bob: float, head: float, tail: float,
    ) -> None:
        sprite, heads, tails = self._views[view]
        k = tall / sprite.height
        shown = sprite.resize(
            (max(1, round(sprite.width * k * _VIEW_WIDEN.get(view, 1.0))),
             max(1, round(tall - bob))),
            Image.Resampling.LANCZOS,
        )
        across = k * _VIEW_WIDEN.get(view, 1.0)
        left, top = x - shown.width / 2, ground - shown.height
        vertical = shown.height / sprite.height
        _ground_shadow(frame, x, ground, shown.width, 0.45)
        paste(frame, shown, left, top)
        size = max(6.0, 0.085 * shown.height)
        lit = ((heads, head, (255, 252, 190)), (tails, tail, (255, 30, 20)))
        for spots, strength, colour in lit:
            for sx, sy in spots:
                glow(frame, left + sx * across, top + sy * vertical, size, size * 0.9, colour, strength,
                     size * 0.5)


def _beam(frame: Image.Image, x: float, y: float, strength: float) -> None:
    """The headlight's cone: dipping to the road ahead (left) and fading with distance."""

    reach, tall = 330, 120
    far = np.linspace(1, 0, reach, dtype=np.float32)[None, :]
    rows = np.arange(tall, dtype=np.float32)[:, None] - 40
    off = np.abs(rows - far * 34) / (8 + far * 46)
    cone = np.clip(1 - off, 0, 1) ** 0.5 * (1 - far) ** 0.6
    patch = Image.new("RGBA", (reach, tall), (255, 244, 150, 0))
    alpha = Image.fromarray((cone * 215 * strength).astype(np.uint8))
    patch.putalpha(alpha.filter(ImageFilter.GaussianBlur(3)))
    paste(frame, patch, x - reach, y - 40)


__all__ = ["VehicleMover"]
