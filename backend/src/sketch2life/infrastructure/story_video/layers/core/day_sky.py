"""A painted sky that lives: its sun found and stirring, and the day going into night.

A plate is read once (``day_sky``): where its sky lies, where its painted sun stands, and the
sky as it is without that sun. After that a frame is graded for any time of day in ``0..2``
(0 day, 1 evening, 2 night) and any moment of the story: the sky turns warm and then deep
blue, the sun sinks behind the land, a moon rises and stars twinkle, and the land darkens
gently. Every amount goes smoothly with the time of day and every mark is placed between
pixels, so nothing jumps from one frame to the next. Nothing is random: the same plate, time
of day and moment give the same frame.
"""

from __future__ import annotations

import hashlib
import math
import random
from dataclasses import dataclass
from typing import Final

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

from sketch2life.infrastructure.story_video.layers.core.ride_world import (
    _DUSK_LAND,
    _DUSK_LOW,
    _DUSK_TOP,
    glow,
    smooth,
    star,
    sun_rays,
)

DAY: Final = 0.0
EVENING: Final = 1.0
NIGHT: Final = 2.0
# No sky to be seen in these, though a lit wall or blue water may look like one.
INDOORS: Final = frozenset({
    "classroom", "hospital_room", "kitchen", "living_room", "bedroom", "home", "lake_bottom",
    "under_sofa",
})
_NIGHT_TOP: Final = (18.0, 28.0, 78.0)  # the night sky overhead
_NIGHT_LOW: Final = (58.0, 80.0, 138.0)  # and where it meets the land
_NIGHT_LAND: Final = (0.50, 0.57, 0.80)  # how much of each colour the land keeps by night
_EVENING_COVER: Final = 0.86  # how far the evening's colour takes the sky
_NIGHT_COVER: Final = 0.90
_KEPT: Final = 0.55  # how much of its daylight a character keeps
_LOOK: Final = 640  # the width at which the sun is looked for
_LIGHT: Final = np.array([0.3, 0.59, 0.11], np.float32)  # how bright each colour is


@dataclass(frozen=True, slots=True)
class Sun:
    """A painted sun: its middle and the radius of its disc, in the plate's own pixels.
    ``low`` marks a sun painted in an evening sky."""

    x: float
    y: float
    radius: float
    low: bool = False


def _blobs(mask: np.ndarray) -> list[np.ndarray]:
    """The separate pieces of a mask."""

    left = Image.fromarray(mask.astype(np.uint8) * 255).copy()  # (to be filled in)
    out: list[np.ndarray] = []
    while len(out) < 60:
        lit = np.asarray(left)
        if not lit.any():
            break
        row, col = np.unravel_index(int(np.argmax(lit)), lit.shape)
        ImageDraw.floodfill(left, (int(col), int(row)), 128)
        piece = np.asarray(left) == 128
        out.append(piece)
        left = Image.fromarray(np.where(piece, 0, np.asarray(left)).astype(np.uint8)).copy()
    return out


def _by_night(tone: np.ndarray) -> bool:
    """Whether the colour overhead is a night's: dark and blue (not the dark green of leaves)."""

    return bool(tone.sum() < 270 and tone[2] > tone[1])


SUN_ROOM: Final = 2.6  # of its radius: the room over its middle a sun and its rays take


def find_sun(plate: Image.Image) -> Sun | None:
    """The painted sun of an outdoor plate, or ``None``.

    A sun is a round, bright yellow disc high in the picture with open sky all round it: a
    flower stands among leaves, a lamp or a window in a wall or before the land.
    """

    scale = plate.width / _LOOK
    small = plate.convert("RGB").resize(
        (_LOOK, max(1, round(plate.height / scale))), Image.Resampling.BILINEAR)
    rgb = np.asarray(small).astype(np.int16)
    high = rgb.shape[0]
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    top = np.median(rgb[: high // 12].reshape(-1, 3), axis=0)
    evening = bool(top[0] > top[2] + 30 and top[0] > top[1] + 40)
    if _by_night(top):
        return None
    warm = (r > 225) & (g > 140) & (b < 150) & (r - b > 90)
    # In an evening sky the disc is paler than the sky round it, by how much differs from
    # picture to picture: several shades are tried, and the best round piece is taken.
    shades = [warm & (g > gmin) & (b < bmax)
              for gmin in (232, 222, 212, 200, 188) for bmax in (150, 100)
              ] if evening else [warm]
    grain = max(3, round(high * 0.025)) | 1  # thin rays and petals are taken off
    cores: list[np.ndarray] = []
    for shade in shades:
        core = Image.fromarray(shade.astype(np.uint8) * 255)
        core = core.filter(ImageFilter.MinFilter(grain)).filter(ImageFilter.MaxFilter(grain))
        core_mask = np.asarray(core) > 0
        core_mask[round(high * (0.62 if evening else 0.5)):] = False
        cores.extend(_blobs(core_mask))
    pale = (rgb.min(axis=2) > 195) & (rgb.max(axis=2) - rgb.min(axis=2) < 70)
    ys, xs = np.mgrid[0:high, 0:_LOOK]
    best: tuple[float, Sun] | None = None
    for piece in cores:
        rows, cols = np.nonzero(piece)
        wide = int(cols.max() - cols.min()) + 1
        tall = int(rows.max() - rows.min()) + 1
        if not (0.05 * high <= wide <= 0.3 * high and 0.04 * high <= tall <= 0.24 * high):
            continue
        squat = wide / tall  # a low sun may be half behind the hills
        if not 0.75 <= squat <= (2.4 if evening else 1.35):
            continue
        filled = len(rows) / (wide * tall)
        if not 0.62 <= filled <= 0.92:  # a square of wall or window is fuller than a disc
            continue
        cx = (cols.max() + cols.min()) / 2
        cy = (rows.max() + rows.min()) / 2
        radius = wide / 2
        if cy > (0.52 if evening else 0.4) * high:
            continue
        away = np.hypot(xs - cx, ys - cy)
        ring = (away > 1.35 * radius) & (away < 2.3 * radius)
        if evening:
            ring &= ys < cy  # the land may stand right under it
        if ring.sum() < 20:
            continue
        if evening:
            sky = (r > 190) & (r >= g)
            share = float(sky[ring].mean())
            brighter = float(np.median(g[piece]) - np.median(g[ring]))
            apart = float((g[ring] < np.median(g[piece]) - 20).mean())  # it stands out
            if share < 0.8 or brighter < 20 or apart < 0.85:
                continue
        else:
            rays = (r > b + 25) & (r > 190) & (g > 140)  # its own rays and halo
            seen = ring & ~rays
            if seen.sum() < 0.4 * ring.sum():
                continue
            sky = ((b > r + 20) & (b >= g - 8)) | (pale & (b >= r - 25))
            share = float(sky[seen].mean())
            if share < 0.75 or float((b > r + 20)[seen].mean()) < 0.25:
                continue
        score = share * radius * (1 - 2 * abs(filled - 0.78))
        if best is None or score > best[0]:
            best = (score, Sun(float((cx + 0.5) * scale), float((cy + 0.5) * scale),
                               float(radius * scale), evening))
    return None if best is None else best[1]


def sun_spin(frame: Image.Image, at: tuple[float, float], radius: float,
             seconds: float) -> Image.Image:
    """``frame`` with the sun painted at ``at`` turning its own rays and breathing: a round
    patch about it is turned, its rim soft so that the sky around does not show the turn."""

    half = max(8, int(radius * 2.2))
    left, top = math.floor(at[0]) - half, math.floor(at[1]) - half
    size = 2 * half
    if left + size <= 0 or left >= frame.width or top + size <= 0 or top >= frame.height:
        return frame
    out = frame.convert("RGBA")
    patch = out.crop((left, top, left + size, top + size))  # past the edge: nothing
    grow = 1.0 + 0.05 * math.sin(seconds * 2.4)
    turned = patch.rotate(-18.0 * seconds, Image.Resampling.BICUBIC,
                          center=(at[0] - left, at[1] - top))
    wide = round(size * grow)
    turned = turned.resize((wide, wide), Image.Resampling.BICUBIC)
    off = (wide - size) // 2
    turned = turned.crop((off, off, off + size, off + size))
    soft = Image.new("L", (size, size))
    edge = max(3, half // 8)
    ImageDraw.Draw(soft).ellipse((edge, edge, size - edge, size - edge), fill=255)
    soft = soft.filter(ImageFilter.GaussianBlur(edge / 2))
    turned.putalpha(ImageChops.multiply(turned.getchannel("A"), soft))
    out.alpha_composite(turned, (max(left, 0), max(top, 0)), (max(-left, 0), max(-top, 0)))
    return out.convert(frame.mode)


def sun_alive(frame: Image.Image, sun: Sun, seconds: float, strength: float = 1.0,
              at: tuple[float, float] | None = None) -> Image.Image:
    """``frame`` with a soft glow that pulses and rays that turn slowly round the sun (at
    ``at`` when it has moved from where it was painted)."""

    if strength <= 0:
        return frame
    x, y = at or (sun.x, sun.y)
    half = int(sun.radius * 2.3) + 50
    if x + half <= 0 or x - half >= frame.width or y + half <= 0 or y - half >= frame.height:
        return frame
    left, top = math.floor(x) - half, math.floor(y) - half
    # Drawn at twice the size and made small: the rays turn without stepping.
    big = Image.new("RGBA", (4 * half, 4 * half))
    sun_rays(big, (2 * (x - left), 2 * (y - top)), 2 * sun.radius, seconds, disc=False)
    patch = big.resize((2 * half, 2 * half), Image.Resampling.BOX)
    share = 0.75 * min(strength, 1.0)
    patch.putalpha(patch.getchannel("A").point(lambda v: round(v * share)))
    out = frame.convert("RGBA")
    out.alpha_composite(patch, (max(left, 0), max(top, 0)), (max(-left, 0), max(-top, 0)))
    return out.convert(frame.mode)


def _sky_mask(plate: Image.Image, level: int, sun: Sun | None) -> np.ndarray:
    """Where the plate is open sky, 0..1: above the line of the land, and whatever else of the
    sky's own colour is joined to it (under the crown of a tree, over a roof)."""

    from sketch2life.infrastructure.story_video.layers.core import living  # it may import us

    rgb = np.asarray(plate.convert("RGB"))
    high, wide = rgb.shape[:2]
    r, g, b = (rgb[..., i].astype(np.int16) for i in range(3))
    top = np.median(rgb[: max(1, high // 12)].reshape(-1, 3), axis=0)
    rows = np.arange(high)[:, None]
    column = np.zeros((high, wide), bool)
    fade: np.ndarray | float = 1.0
    haze = np.zeros((high, wide), bool)  # the pale sky that lies low, behind the far hills
    if top[0] > top[2] + 30 and top[0] > top[1] + 30:  # an evening sky: red, orange, yellow
        same = (r > 185) & (r > g - 5) & ((g > 55) | (b > 120))
        # Far hills and haystacks are of the same colours: the sky gives way to the land
        # softly round the sun's middle.
        low, soft = (sun.y, sun.radius) if sun else (0.3 * high, 0.08 * high)
        deep = round(low + soft)
        fade = np.clip((low + soft - rows) / (1.6 * soft), 0, 1).astype(np.float32)
    else:
        same = (b > r + 20) & (b >= g - 8) & ~living._deeper(rgb, level)
        same |= (rgb.min(axis=2) > 200) & (b >= r - 18)  # clouds
        first = living.skyline(plate, level)
        deep = round(level * 0.7)
        if first is not None:
            column = rows < first[None, :]
            land = first[first > 0.04 * high]
            deep = int(np.percentile(land, 60))
            pale = (rgb.min(axis=2) > 170) & (b >= r - 8) & (b >= g - 8)
            haze = pale & (rows < int(np.percentile(land, 98)))
    open_ = (same & (rows < deep)) | haze | column
    small = Image.fromarray(open_.astype(np.uint8) * 255).resize(
        (wide // 2, high // 2), Image.Resampling.NEAREST).copy()
    for x in range(0, small.width, 8):
        if small.getpixel((x, 1)) == 255:
            ImageDraw.floodfill(small, (x, 1), 128)
    joined = small.point(lambda v: 255 if v == 128 else 0).filter(ImageFilter.MaxFilter(3))
    mask = np.asarray(joined.resize((wide, high), Image.Resampling.BILINEAR)) > 127
    mask = (mask & open_) | column
    soft = Image.fromarray(mask.astype(np.uint8) * 255).filter(ImageFilter.MaxFilter(3))
    return np.asarray(soft.filter(ImageFilter.GaussianBlur(1.5)), np.float32) / 255 * fade


def _moved(sprite: Image.Image, x: float, y: float) -> tuple[Image.Image, tuple[int, int]]:
    """``sprite`` set down with its middle at (x, y), between pixels, and where to paste it."""

    left, top = x - sprite.width / 2, y - sprite.height / 2
    whole = (math.floor(left), math.floor(top))
    glide = sprite.transform(
        (sprite.width + 1, sprite.height + 1), Image.Transform.AFFINE,
        (1, 0, -(left - whole[0]), 0, 1, -(top - whole[1])), Image.Resampling.BILINEAR,
    )
    return glide, whole


def _evened(band: np.ndarray) -> np.ndarray:
    """The usual colour of each row of a band of sky, smoothed from row to row."""

    sky = band[..., 2] > band[..., 0]
    rows = np.full((len(band), 3), np.nan, np.float32)
    for y in range(len(band)):
        if sky[y].any():
            tones = band[y][sky[y]]
            light = tones @ _LIGHT
            mid = (light >= np.percentile(light, 8)) & (light <= np.percentile(light, 88))
            # The paper between the strokes counts, a cloud does not.
            rows[y] = tones[mid if mid.any() else slice(None)].mean(axis=0)
    seen = ~np.isnan(rows[:, 0])
    if not seen.any():
        return np.asarray(np.median(band, axis=1), np.float32)
    at = np.arange(len(band))
    for i in range(3):
        rows[:, i] = np.interp(at, at[seen], rows[seen, i])
    span = 15
    padded = np.pad(rows, ((span // 2, span // 2), (0, 0)), mode="edge")
    return np.stack(
        [np.convolve(padded[:, i], np.ones(span) / span, mode="valid") for i in range(3)], axis=1,
    ).astype(np.float32)


def _cut_sun(plate: Image.Image, sun: Sun) -> tuple[Image.Image, Image.Image]:
    """The painted sun as a sprite of its own, and the plate with sky where it stood."""

    rgb = plate.convert("RGB")
    reach = round(sun.radius * 3.2)
    cx, cy = round(sun.x), round(sun.y)
    box = (cx - reach, cy - reach, cx + reach, cy + reach)
    part = np.asarray(rgb.crop(box)).astype(np.int16)
    ys, xs = np.mgrid[0:2 * reach, 0:2 * reach]
    away = np.hypot(xs - reach, ys - reach)
    disc = np.clip(sun.radius * 1.06 - away, 0, 3) / 3
    r, g, b = part[..., 0], part[..., 1], part[..., 2]
    # The disc and whatever of its rays and halo is warmer than the sky.
    rays = np.clip((r - b - 10) / 70, 0, 1) * (away < reach) * (g > 120) * (r >= g - 6)
    shape = np.maximum(disc, rays)
    inside = (xs - reach + cx >= 0) & (xs - reach + cx < rgb.width) & (
        ys - reach + cy >= 0) & (ys - reach + cy < rgb.height)
    sprite = Image.fromarray(part.astype(np.uint8)).convert("RGBA")
    sprite.putalpha(Image.fromarray((shape * inside * 255).astype(np.uint8)))

    # Sky where it stood: each row goes from the sky left of it to the sky right of it, read
    # from blue pixels only (no ray's end) and evened over some rows, so no streak shows.
    wide_box = (box[0] - 32, box[1], box[2] + 32, box[3])
    around = np.asarray(rgb.crop(wide_box), np.float32)
    left, right = (_evened(around[:, part]) for part in (slice(0, 32), slice(-32, None)))
    if box[0] - 32 < 0:
        left = right
    if box[2] + 32 > rgb.width:
        right = left
    share = np.linspace(0, 1, 2 * reach, dtype=np.float32)[None, :, None]
    fill = left[:, None] * (1 - share) + right[:, None] * share
    # ... with the grain of the crayon beside it, from the side with the calmer sky.
    sides = [
        rgb.crop((beside, box[1], beside + 2 * reach, box[3]))
        for beside in (box[0] - 2 * reach, box[2]) if 0 <= beside <= rgb.width - 2 * reach
    ] or [rgb.crop(box)]
    grains = [
        np.asarray(side, np.float32) - np.asarray(
            side.filter(ImageFilter.GaussianBlur(5)), np.float32)
        for side in sides
    ]
    grain = min(grains, key=lambda one: float(np.abs(one).mean()))
    grain = np.clip(grain, -30, 30)  # strokes only: no outline of a cloud that stands there
    fill = np.clip(fill + grain, 0, 255).astype(np.uint8)
    # the disc with its halo, and farther out only the rays: a cloud near by stays
    thick = Image.fromarray(((shape > 0.05) * 255).astype(np.uint8))
    thick = thick.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(2))
    gone = np.maximum(np.clip((sun.radius * 2.1 - away) / (sun.radius * 0.35), 0, 1),
                      np.asarray(thick, np.float32) / 255)
    over = Image.fromarray((gone * 255).astype(np.uint8))
    cleared = rgb.copy()
    cleared.paste(Image.fromarray(fill), box[:2], over)
    return sprite, cleared


def _moon(radius: float) -> Image.Image:
    size = int(radius * 2) + 6
    big = Image.new("RGBA", (size * 4, size * 4))
    draw = ImageDraw.Draw(big)
    mid, r = size * 2, radius * 4
    draw.ellipse((mid - r, mid - r, mid + r, mid + r), fill=(255, 244, 196, 255))
    for dx, dy, k in ((-0.35, -0.2, 0.2), (0.3, 0.25, 0.26), (0.15, -0.45, 0.12)):
        x, y = mid + dx * r, mid + dy * r
        draw.ellipse((x - k * r, y - k * r, x + k * r, y + k * r), fill=(238, 222, 170, 255))
    return big.resize((size, size), Image.Resampling.BOX)


class DaySky:
    """One plate, read once, shown at any time of day. Make it with :func:`day_sky`."""

    def __init__(self, plate: Image.Image, place: str | None, ground_y: float) -> None:
        self.size = plate.size
        wide, high = plate.size
        rgb = plate.convert("RGB")
        top = np.asarray(rgb.crop((0, 0, wide, max(1, high // 12))), np.float32)
        tone = np.median(top.reshape(-1, 3), axis=0)
        self.painted_night = _by_night(tone)
        outdoors = place not in INDOORS
        self.sun = find_sun(rgb) if outdoors and not self.painted_night else None
        self.sky = np.zeros((high, wide), np.float32)
        if outdoors and not self.painted_night:
            self.sky = _sky_mask(rgb, round(ground_y * high), self.sun)
            if self.sun is None and self.sky[: high // 12].mean() < 0.25:  # no open sky overhead
                self.sky[:] = 0.0
        self.outdoors = bool(self.sky.any())
        self.bare = rgb  # the plate without its sun, for a sky that drifts
        self.sprite: Image.Image | None = None
        self._erase: Image.Image | None = None
        self.cut_above = 0.0  # rows of the plate the view leaves out at its top (a near camera)
        self._erased_at = (0, 0)
        self.horizon = round(high * 0.45)
        if self.outdoors:
            columns = (self.sky > 0.5).sum(axis=0)
            self.horizon = int(np.percentile(columns[columns > 0], 60))
        if self.sun is not None and not self.sun.low:  # a low one stays as painted
            self.sprite, cleared = _cut_sun(rgb, self.sun)
            self.bare = cleared
            changed = ImageChops.difference(rgb, cleared).getbbox()
            if changed:
                self._erase = cleared.crop(changed)
                self._erased_at = changed[:2]
            reach = round(self.sun.radius * 2.2)
            yy, xx = np.mgrid[0:high, 0:wide]
            near = np.hypot(xx - self.sun.x, yy - self.sun.y) < reach
            self.sky[near & (yy < max(self.horizon, self.sun.y))] = 1.0
        self._middle = 0.0  # the usual brightness of its sky
        if self.outdoors:
            light = np.asarray(self.bare, np.float32) @ _LIGHT
            self._middle = float(np.median(light[self.sky > 0.5]))
        self._near_sky: Image.Image | None = None
        self._rows = np.clip(
            np.arange(high, dtype=np.float32) / max(self.horizon, 1), 0, 1)[:, None, None]
        self._down = int(np.flatnonzero(self.sky.max(axis=1) > 0.01).max()) + 1 \
            if self.outdoors else 0
        spots = random.Random(f"stars:{wide}x{high}:{place}")  # noqa: S311 (where stars stand)
        self._stars = [
            (spots.uniform(0.02, 0.98) * wide, spots.uniform(0.03, 0.8) * self.horizon,
             spots.uniform(0.005, 0.011) * high, spots.uniform(0, math.tau),
             spots.uniform(1.3, 3.0), spots.uniform(0.0, 0.35))
            for _ in range(38)
        ]
        self._moon = _moon(0.05 * high)
        # The moon rises where most sky is open, on the side the sun was not if it can.
        east = self.sun is not None and self.sun.x < wide / 2
        sides = (0.8, 0.65, 0.5, 0.2, 0.35) if east else (0.2, 0.35, 0.5, 0.8, 0.65)
        span, row = round(0.06 * high), round(0.17 * high)
        self._moon_x = wide * max(sides, key=lambda side: round(float(self.sky[
            max(row - span, 0):row + span, round(side * wide) - span:round(side * wide) + span
        ].mean()), 1))

    def sun_at(self, tod: float) -> tuple[float, float] | None:
        """Where the sun's middle stands at ``tod``: it goes down until the land hides it."""

        if self.sun is None:
            return None
        if self.sun.low:
            return self.sun.x, self.sun.y
        k = smooth(0.0, 1.3, tod)
        end = self.horizon + 2.6 * self.sun.radius
        column = self.sky[:, min(max(round(self.sun.x), 0), self.size[0] - 1)] > 0.5
        if column.any():
            end = int(np.flatnonzero(column).max()) + 2.6 * self.sun.radius
        return self.sun.x, self.sun.y + (max(end, self.sun.y) - self.sun.y) * k

    def apply(
        self, frame: Image.Image, tod: float, seconds: float, *,
        land: Image.Image | None = None, shift: int = 0, keep: Image.Image | None = None,
        painted_sun: bool = True,
    ) -> Image.Image:
        """``frame`` (the plate's size) at time of day ``tod`` (0 day, 1 evening, 2 night) at
        ``seconds``.

        ``shift`` is how many columns the plate's sky and land lie to the right of where they
        were painted, and ``land`` the far land (RGBA, wider by a margin each side) as it has
        been laid over the sky. ``keep`` (L) marks the characters already drawn: no sky is
        painted over them and they keep much of their light. ``painted_sun`` is False where
        the frame's sky was laid from :attr:`bare`, without the plate's sun.
        """

        tod = min(max(tod, 0.0), NIGHT)
        if self.painted_night or (tod <= 0 and self.sun is None):
            return frame
        base = frame.convert("RGB")
        if base.size != self.size:
            raise ValueError(f"frame {base.size} is not the plate's size {self.size}")
        open_sky: np.ndarray = self.sky
        if land is not None:
            open_sky = np.asarray(uncovered(self, land, shift), np.float32) / 255
        elif shift:
            open_sky = np.asarray(self._shifted(shift), np.float32) / 255
        down = self._down if land is None else min(self.size[1], self._down + 20)
        held = None if keep is None else np.asarray(keep, np.float32) / 255
        if held is not None:
            open_sky = open_sky * (1 - held)
        evening, night = smooth(0.0, 1.0, tod), smooth(1.0, 2.0, tod)

        day = base.copy()
        # A view that leaves out the top of the plate would cut its sun in half: the sun then
        # stands lower in the sky, whole in the picture.
        lowered = 0.0
        if self.sun is not None and not self.sun.low and self.sprite is not None:
            lowered = max(0.0, self.cut_above + SUN_ROOM * self.sun.radius - self.sun.y)
        if self.sun is not None and painted_sun and self._erase is not None:
            # The painted sun goes as the moving one takes over: no copy stays behind.
            gone = 1.0 if lowered else smooth(0.0, 0.04, tod)
            if gone > 0:
                left, top = self._erased_at[0] + shift, self._erased_at[1]
                part = day.crop((left, top, left + self._erase.width, top + self._erase.height))
                day.paste(Image.blend(part, self._erase, gone), (left, top))
        out = np.asarray(day, np.float32)
        if tod > 0:
            kept = np.array(
                [1 - (1 - v) * evening for v in _DUSK_LAND], np.float32) * (1 - night)
            kept += np.array(_NIGHT_LAND, np.float32) * night
            graded = out * kept
            if held is not None:
                graded += (out - graded) * (_KEPT * held)[..., None]
            if down:
                rows = self._rows[:down]
                dusk = np.array(_DUSK_TOP, np.float32) * (1 - rows) + np.array(
                    _DUSK_LOW, np.float32) * rows
                dark = np.array(_NIGHT_TOP, np.float32) * (1 - rows) + np.array(
                    _NIGHT_LOW, np.float32) * rows
                colour = dusk * (1 - night) + dark * night
                # The crayon strokes and clouds show through the new colour.
                strokes = (out[:down] @ _LIGHT - self._middle) / 255
                colour = colour + (strokes * (150 - 70 * night))[..., None]
                cover = _EVENING_COVER * evening + (_NIGHT_COVER - _EVENING_COVER) * night
                lit = out[:down] * (1 - cover) + colour * cover
                share = open_sky[:down][..., None]
                graded[:down] += (lit - graded[:down]) * share
            out = graded
        picture = Image.fromarray(np.clip(out + 0.5, 0, 255).astype(np.uint8), "RGB")
        if not down:
            return picture if frame.mode == "RGB" else picture.convert(frame.mode)

        above = picture.convert("RGBA")
        self._night_things(above, tod, seconds)
        stands = self.sun_at(tod)
        if self.sun is not None and stands is not None:
            place = (stands[0] + shift, stands[1] + lowered * (1 - smooth(0.0, 1.0, tod)))
            moving = painted_sun and tod <= 0 and not lowered
            sinking = smooth(0.0, 1.0, tod)
            fade = 1 - smooth(1.15, 1.45, tod)
            if self.sprite is not None and fade > 0 and not moving:
                red, green, blue, alpha = self.sprite.split()
                low = Image.merge("RGBA", (
                    red, green.point(lambda v: round(v * (1 - 0.3 * sinking))),
                    blue.point(lambda v: round(v * (1 - 0.55 * sinking))),
                    alpha.point(lambda v: round(v * fade)),
                ))
                glide, at = _moved(low, *place)
                above.paste(glide, at, glide)
            if tod < 1.0:  # by day: a day that goes on a little by itself still turns it
                above = sun_spin(above, place, self.sun.radius, seconds)
            above = sun_alive(above, self.sun, seconds, fade * (1 - 0.35 * sinking), place)
        # Everything in the sky shows only where the sky does: the land hides it.
        shown = Image.fromarray((np.clip(open_sky, 0, 1) * 255).astype(np.uint8))
        picture = Image.composite(above.convert("RGB"), picture, shown)
        return picture if frame.mode == "RGB" else picture.convert(frame.mode)

    def _shifted(self, shift: int) -> Image.Image:
        moved = Image.new("L", self.size)
        moved.paste(Image.fromarray((self.sky * 255).astype(np.uint8)), (shift, 0))
        return moved

    def _night_things(self, above: Image.Image, tod: float, seconds: float) -> None:
        risen = smooth(1.1, 2.0, tod)
        if risen > 0:
            high = self.size[1]
            x = self._moon_x
            start = self.horizon + self._moon.height
            y = start + (0.17 * high - start) * risen
            bright = smooth(1.1, 1.5, tod)
            glow(above, x, y, 0.09 * high, 0.09 * high, (214, 226, 255),
                 bright * (0.22 + 0.03 * math.sin(1.3 * seconds)), 0.03 * high)
            moon, at = _moved(self._moon, x, y)
            moon.putalpha(moon.getchannel("A").point(lambda v: round(v * bright)))
            above.paste(moon, at, moon)
        for x, y, r, phase, speed, late in self._stars:
            alpha = smooth(1.2 + late, 1.55 + late, tod)
            if alpha > 0:
                twinkle = 0.7 + 0.3 * math.sin(speed * seconds + phase)
                star(above, x, y, r, alpha * twinkle)


_MADE: dict[tuple[str, str | None, int], DaySky] = {}


def day_sky(plate: Image.Image, place: str | None = None, ground_y: float = 0.84) -> DaySky:
    """The sky of ``plate``, read once and kept. ``ground_y`` is the row of the feet as a
    share of the height; ``place`` keeps a room or a lake's bed from being given a sky."""

    key = (hashlib.sha1(plate.tobytes()).hexdigest(), place,  # noqa: S324 (a cache key)
           round(ground_y * plate.height))
    if key not in _MADE:
        if len(_MADE) > 12:
            _MADE.clear()
        _MADE[key] = DaySky(plate, place, ground_y)
    return _MADE[key]


def uncovered(sky: DaySky, land: Image.Image, shift: int) -> Image.Image:
    """The sky mask of a frame whose far land (RGBA or L alpha, ``land``, wider than the frame
    by a margin each side) lies ``shift`` columns to the right of where it was painted."""

    laid = Image.new("L", sky.size)
    if not sky.outdoors:
        return laid
    alpha = land.getchannel("A") if land.mode == "RGBA" else land
    laid.paste(alpha, (shift - (land.width - sky.size[0]) // 2, 0))
    # Only near where the plate has sky: the ground, where the far land ends, is none.
    if sky._near_sky is None:
        shape = Image.fromarray((sky.sky * 255).astype(np.uint8))
        small = shape.resize((shape.width // 4, shape.height // 4), Image.Resampling.BOX)
        small = small.filter(ImageFilter.MaxFilter(9))  # about 16 pixels each way
        sky._near_sky = small.resize(shape.size, Image.Resampling.BILINEAR)
    bare = ImageChops.multiply(ImageChops.invert(laid), sky._near_sky)
    # Sky seen under the crown of a tree goes with the far land, as it was painted.
    return ImageChops.lighter(bare, sky._shifted(shift))


__all__ = [
    "DAY", "EVENING", "INDOORS", "NIGHT", "DaySky", "Sun", "day_sky", "find_sun", "sun_alive",
    "uncovered",
]
