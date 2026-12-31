"""A painted place that lives, as the road of a ride does: one picture taken apart by code.

The picture of a place is read once into what lies at three distances: the sky, the land that
stands far off (hills, trees, a house, a fence) and the ground the feet stand on. The painted
clouds that stand free in the sky drift slowly over it and behind the land, the sky and the far
land shift a little against the ground as the view moves round the subject, and what is green
sways in the wind. Nothing is painted here: every pixel is the plate's own, moved, but the
plain sky left where a cloud stood. Birds going over are the only marks drawn by code.

A picture that cannot be read so (a street, a wood: no open sky over far land) still stirs:
its trees and grass lean in the wind where they stand. Water painted into a place ripples, and
in a room the light of the window goes slowly over the wall. The open sea, the open sky and
the bed of a lake belong to a ride's own world and stay as they were.
"""

from __future__ import annotations

import hashlib
import math
import random
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from typing import Final

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageOps, ImageStat

from sketch2life.infrastructure.story_video.layers.core.backdrop import Backdrop
from sketch2life.infrastructure.story_video.layers.core.day_sky import (
    SUN_ROOM,
    DaySky,
    Sun,
    day_sky,
)
from sketch2life.infrastructure.story_video.layers.core.picture_library import PictureLibrary

CLOUDS_GO: Final = 6.0  # pixels a second a painted cloud drifts, in a picture 1280 wide
DAY_GOES: Final = 0.16  # of the way to evening: how far a day no word tells of has gone at its end
_STORY: Final = 36.0  # seconds: ... a story long
FAR_SHIFT: Final = 12.0  # pixels each way the far land moves against the ground
FAR_PERIOD: Final = 38.0  # seconds
SWAY: Final = 3.2  # pixels the top of a tree leans in the wind
DEPTH_FAR: Final = 0.5  # of the camera's way along the ground, the far land goes this much
_CLOUD_PALE: Final = 0.5  # of the blue of the sky in its row: what is paler than this is cloud
_CLOUD_RIM: Final = 1 / 128  # of the width: how far round its white a cloud's outline reaches
_CLOUD_LEAST: Final = 1 / 2400  # of the picture: less white than this is paper, not a cloud
_CLOUD_WIDEST: Final = 0.5  # of the width: wider than this it is the sky itself, clouded over
_GRAIN_EVERY: Final = 1 / 20  # of the width: the crayon's grain is taken up this far along
_DEEPER: Final = 24.0  # of 255: this much darker than the sky's darkest stroke is no sky
_HILLS: Final = 0.12  # of the height: how far above the land far blue hills are looked for
_BLUER: Final = 14.0  # of 255: how much less red than the sky over them they are
_LEVEL: Final = 0.045  # of the height: their line goes up and down no more than this
_HILLS_SEEN: Final = 0.1  # of the width: hills are seen in this much of it at least
_MOSTLY: Final = 0.4  # ... and of the columns that are open down to the land
_GREENER: Final = 8  # of 255: green over blue, more than in any stroke of the sky
_NO_LAND: Final = 0.03  # of the width: a place has land above the feet nearly everywhere
_STRIP: Final = 80  # columns of sky read together
_PAPER: Final = 170  # of 255: the paper shows through paler strokes, whatever their colour
_HAZE: Final = 0.2  # how far the top of the far land is lost in the colour of the sky
GREEN: Final = frozenset({
    "garden", "garden_path", "garden_pond", "meadow", "meadow_sunset", "mountain_meadow",
    "forest", "yellow_flower", "pond", "stream", "park", "farm", "field",
})  # places where grass and bushes may stand before the subject
_MARGIN: Final = 64  # columns of far land kept beyond each edge of the frame
_FEATHER: Final = 26  # rows over which the far land gives way to the ground
_SEAM_ABOVE_FEET: Final = 0.06  # of the height: the far land ends this far above the feet
_EASED: Final = 0.14  # of the height: over so many rows above its end it comes back to the ground
_EASE: Final = 0.14  # ... a pixel aside for every seven rows, at the most
_CELL: Final = 64  # the wind bends the far land in cells of this size
RIPPLE: Final = 2.6  # pixels each way the nearest water goes
_WAVE: Final = 24.0  # rows from one ripple to the next
_BAND: Final = 520  # pixels from one band of window light to the next
_LIGHT: Final = 30  # of 255: how much lighter the wall is in a band
# Rooms: no sky and no wind in them, only the light.
ROOMS: Final = frozenset({
    "classroom", "hospital_room", "kitchen", "living_room", "bedroom", "home", "bike_shed",
})
_WET: Final = ("pond", "stream", "river", "dock", "beach")  # places with water painted in
# No land stands far off in these: water to the horizon, the open sky, under the water.
NOT_ALIVE: Final = frozenset({
    "water", "open_water", "sky", "sky_clouds", "beach", "dock", "lake_surface", "lake_bottom",
})


_AFLOAT: Final = frozenset({"open_water", "lake_surface", "dock"})


def _sky_like(rgb: np.ndarray) -> np.ndarray:
    """Where a pixel may be sky: its blue, a cloud or the pale paper, an evening's glow."""

    r, g, b = (rgb[..., i].astype(np.int16) for i in range(3))
    low, high = rgb.min(axis=2).astype(np.int16), rgb.max(axis=2).astype(np.int16)
    blue = (b > r + 8) & (b >= g - 12)
    pale = (low > 188) & (high - low < 62) & (b >= r - 18)  # (a cream wall is no cloud)
    top = np.median(rgb[: max(4, len(rgb) // 16)].reshape(-1, 3), axis=0)
    if top[0] > top[2] + 30:  # an evening sky: orange overhead, yellow where it meets the land
        blue |= (r > 205) & (g > 110) & (high - low > 30) & (g > b)
    return blue | pale


def _deeper(rgb: np.ndarray, level: int) -> np.ndarray:
    """Where a pixel is darker or greener than any stroke of the sky overhead: the outline and
    the paint of a thing that stands there, though it be blue too (a sign, a hangar, a roof)."""

    light = rgb.astype(np.float32) @ np.array([0.3, 0.59, 0.11], np.float32)
    green = rgb[..., 1].astype(np.int16) - rgb[..., 2]
    top = max(level // 4, 4)
    over = _sky_like(rgb[:top])
    if not over.any():
        return np.zeros(light.shape, bool)
    # Read strip by strip: a dark flag or a tower overhead is in few of them.
    strips = [light[:top, x:x + _STRIP][over[:, x:x + _STRIP]]
              for x in range(0, light.shape[1], _STRIP)]
    darkest = float(np.median([np.percentile(one, 1) for one in strips if len(one)]))
    deeper = light < min(darkest, 200.0) - _DEEPER
    drawn = over & (rgb[:top].min(axis=2) < _PAPER)
    if drawn.any() and np.median(rgb[:top][over], axis=0).argmax() == 2:  # a blue sky, by day
        greenest = float(np.percentile(green[:top][drawn], 97))
        deeper |= (green > greenest + _GREENER) & (rgb.min(axis=2) < _PAPER)
    return np.asarray(deeper)


def _far_hills(rgb: np.ndarray, first: np.ndarray) -> np.ndarray:
    """``first`` taken up to the top of the hills that lie blue with distance behind the land:
    under a sky paler than they are. Nothing changes where no such hills are seen."""

    high, wide = rgb.shape[:2]
    soft = np.asarray(Image.fromarray(rgb[..., 0]).filter(ImageFilter.GaussianBlur(7)), np.float32)
    reach = round(_HILLS * high)
    tops = np.full(wide, np.nan)
    # Where a tree or a house stands up into the sky there is no telling what is behind it.
    open_to = np.flatnonzero(first > np.percentile(first, 70) - _LEVEL * high)
    for x in open_to:
        foot = int(first[x]) - 8  # clear of the blur of the land itself
        head = max(foot - reach, 0)
        if foot - head < 12:
            continue
        run = soft[head:foot, x]
        sky = int(np.argmax(run))
        drop = float(run[sky] - run[sky:].min())
        # Bluest right down at the land: under a cloud the sky is blue and pales again below.
        if drop > _BLUER and run[-1] < run[sky:].min() + _BLUER / 2:
            under = run[sky:] < run[sky] - drop / 2
            if under[-4:].all():  # bluer all the way down to the land
                tops[x] = head + sky + int(np.argmax(under))
    seen = ~np.isnan(tops)
    if seen.any():  # the foot of a cloud is no hill: it lies higher than their line
        seen &= np.abs(np.nan_to_num(tops) - np.nanpercentile(tops, 65)) < _LEVEL * high
    if seen.mean() < _HILLS_SEEN or seen.sum() < _MOSTLY * len(open_to):
        return first
    line = np.interp(np.arange(wide), np.flatnonzero(seen), tops[seen])
    around = np.stack([np.roll(line, step) for step in range(-24, 25)])
    line = np.median(around, axis=0) - 6
    # Its line goes on behind what stands before it, and between two pieces of it.
    return np.asarray(np.minimum(first, line).astype(int))


def skyline(plate: Image.Image, level: int) -> np.ndarray | None:
    """The row at which the land begins in each column, or ``None`` when no sky over land is
    seen above ``level``, the row of the feet."""

    rgb = np.asarray(plate.convert("RGB"))
    high, wide = rgb.shape[:2]
    land = ~_sky_like(rgb) | _deeper(rgb, level)
    # Crayon leaves paper between its strokes: the gaps are closed before the line is read.
    closed = Image.fromarray(land.astype(np.uint8) * 255)
    closed = closed.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.MinFilter(9))
    land = np.asarray(closed) > 0
    # Land stands on the ground; a sun, a moon, a bird or a kite in the sky does not.
    land[level:] = True
    # (Widened first, or a flag held by its outline alone would come loose in the small one.)
    small = Image.fromarray(land.astype(np.uint8) * 255).filter(ImageFilter.MaxFilter(5)).resize(
        (wide // 4, high // 4), Image.Resampling.NEAREST)
    ImageDraw.floodfill(small, (0, min(level // 4, small.height - 1)), 128)
    standing = small.point(lambda v: 255 if v == 128 else 0).resize((wide, high))
    land &= np.asarray(standing) > 0
    first = np.argmax(land, axis=0)
    around = np.stack([np.roll(first, step) for step in range(-10, 11)])
    first = np.minimum(first, np.median(around, axis=0)).astype(int)
    first = _far_hills(rgb, first)
    if (first >= level).mean() > _NO_LAND:  # one thing on bare paper, not a place
        return None
    open_sky = first > 0.04 * high
    if open_sky.mean() < 0.6 or not 0.1 * high < np.median(first) < level - 0.05 * high:
        return None
    return first


@dataclass(frozen=True)
class Cloud:
    """A painted cloud lifted from its sky: its cut-out, where it was painted, and its pace."""

    art: Image.Image  # RGBA
    x: int
    y: int
    pace: float  # pixels a second


def _summed(values: np.ndarray, down: int, along: int) -> np.ndarray:
    """Each pixel's sum over the ``down`` rows and ``along`` columns each way round it."""

    out = values.astype(np.float64)
    for axis, reach in ((0, down), (1, along)):
        count = out.shape[axis]
        total = np.cumsum(out, axis=axis)
        total = np.concatenate([np.zeros_like(total.take([0], axis=axis)), total], axis=axis)
        last = np.minimum(np.arange(count) + reach + 1, count)
        first = np.maximum(np.arange(count) - reach, 0)
        out = total.take(last, axis=axis) - total.take(first, axis=axis)
    return out


def _carried_on(grain: np.ndarray, plain: np.ndarray, every: int) -> np.ndarray:
    """The grain of the plain sky, carried on over what is not plain sky: each such pixel
    takes the grain ``every`` columns beside it, or as many times that as it needs to reach
    plain sky, from the nearer side. (Carried on, not turned over: the strokes keep their
    slant.) Where a row has none, there is no grain."""

    wide = plain.shape[1]
    out = np.where(plain[..., None], grain, 0.0).astype(np.float32)
    have = plain.copy()
    cols = np.arange(wide)
    for step in range(1, wide // every + 1):
        for side in (-1, 1):
            source = cols + side * step * every
            inside = (source >= 0) & (source < wide)
            source = source.clip(0, wide - 1)
            take = ~have & plain[:, source] & inside[None, :]
            out[take] = grain[:, source][take]
            have |= take
        if have.all():
            break
    return out


def _wider(mask: np.ndarray, by: int) -> np.ndarray:
    grown = Image.fromarray(mask.astype(np.uint8) * 255).filter(ImageFilter.MaxFilter(2 * by + 1))
    return np.asarray(grown) > 0


def _pieces(mask: np.ndarray, most: int = 40) -> list[np.ndarray]:
    """The separate pieces of a mask, read at a quarter of its size."""

    rows, wide = mask.shape
    left = Image.fromarray(mask.astype(np.uint8) * 255).resize(
        (max(1, wide // 4), max(1, rows // 4)), Image.Resampling.BOX,
    ).point(lambda v: 255 if v else 0).copy()
    out: list[np.ndarray] = []
    while len(out) < most:
        lit = np.asarray(left) == 255
        if not lit.any():
            break
        row, col = np.unravel_index(int(np.argmax(lit)), lit.shape)
        ImageDraw.floodfill(left, (int(col), int(row)), 128)
        piece = Image.fromarray((np.asarray(left) == 128).astype(np.uint8) * 255)
        left = left.point(lambda v: 0 if v == 128 else v).copy()
        whole = np.asarray(piece.resize((wide, rows), Image.Resampling.NEAREST)) > 0
        out.append(_wider(whole, 4) & mask)
    return out


def lifted(
    sky: np.ndarray, first: np.ndarray, mended: np.ndarray | None = None,
) -> tuple[np.ndarray, tuple[Cloud, ...]]:
    """The clouds painted free in ``sky`` (its rows down to the lowest line of the land,
    ``first``), each as a cut-out of its own, and the sky with plain sky where they stood.
    ``mended`` marks what of this sky is not as painted (where its sun was taken out): like
    a sun, it is no plain sky, and no cloud beside it is lifted.

    Only a cloud that is seen whole is lifted: one that a tree, a roof, a sun or the edge of
    the picture hides in part stays painted where it is. So no sky is made up behind the
    land. Under a lifted cloud the sky takes its own colour from the plain sky round it, with
    the grain of the crayon carried on from beside it; a cloud with too little plain sky
    round it for that stays painted too.
    """

    rows, wide = sky.shape[:2]
    ys = np.arange(rows)[:, None]
    clear = ys < (first - 4)[None, :]
    if rows < 24 or not clear.any():
        return sky, ()
    grain_of = max(2.0, wide / 320)
    whole = Image.fromarray(sky, "RGB")
    even = np.asarray(whole.filter(ImageFilter.GaussianBlur(grain_of)), np.int16)
    blue = even[..., 2] - even[..., 0]
    # How blue the plain sky is, row by row: most of an open row is plain sky.
    usual = np.full(rows, np.nan)
    for row in range(rows):
        if clear[row].sum() > 0.15 * wide:
            usual[row] = np.percentile(blue[row][clear[row]], 70)
    seen = ~np.isnan(usual)
    if not seen.any():
        return sky, ()
    at = np.arange(rows)
    usual = np.interp(at, at[seen], usual[seen])
    if np.median(usual) < 30:  # an evening, a night, a grey day: no cloud is told from it
        return sky, ()
    raw = sky.astype(np.int16)
    # (A sun is yellow; the cream of a cloud is not half as warm.)
    sun = clear & (raw[..., 0] > raw[..., 2] + 80)
    if mended is not None:
        sun = sun | mended
    sun = _wider(sun, max(6, round(wide / 90)))
    pale = clear & (blue < _CLOUD_PALE * usual[:, None]) & (blue > -60) & (even.min(axis=2) > 150)
    rim = max(3, round(_CLOUD_RIM * wide))
    clouds = _wider(pale & ~sun, rim)
    plain = clear & ~clouds & ~sun
    kept = sky.astype(np.float32)
    grain = kept - np.asarray(whole.filter(ImageFilter.GaussianBlur(1.6 * grain_of)), np.float32)
    grain = _carried_on(grain, plain, max(16, round(_GRAIN_EVERY * wide)))
    weight = plain.astype(np.float64)
    out = kept.copy()
    found: list[Cloud] = []
    for piece in _pieces(clouds):
        cols, lines = np.flatnonzero(piece.any(axis=0)), np.flatnonzero(piece.any(axis=1))
        if not len(cols) or (pale & piece).sum() < _CLOUD_LEAST * wide * wide:
            continue
        left, right, top, bottom = cols[0], cols[-1] + 1, lines[0], lines[-1] + 1
        if left < 3 or right > wide - 3 or right - left > _CLOUD_WIDEST * wide:
            continue
        hole = _wider(piece, 4)
        if (hole & (~clear | sun)).any():
            continue
        pad = rim + 6
        box = (max(left - pad, 0), max(top - pad, 0), min(right + pad, wide),
               min(bottom + pad, rows))
        here = np.s_[box[1]:box[3], box[0]:box[2]]
        # The sky's own colour there: the plain sky round it, from near by if there is enough.
        fill = None
        for along in (wide // 24, wide // 8, wide // 3, wide):
            share = _summed(weight, 5, along)[here]
            if share[hole[here]].min() >= 0.1 * 11 * min(2 * along + 1, wide):
                tone = np.dstack([_summed(kept[..., i] * weight, 5, along)[here] for i in range(3)])
                fill = tone / share[..., None]
                break
        if fill is None:
            continue
        fill = np.clip(fill + grain[here], 0, 255)
        cover = np.asarray(Image.fromarray(hole[here].astype(np.uint8) * 255).filter(
            ImageFilter.GaussianBlur(2.5)), np.float32)[..., None] / 255
        cover = np.maximum(cover, piece[here][..., None])
        art = np.dstack([sky[here], np.asarray(Image.fromarray(
            piece[here].astype(np.uint8) * 255).filter(ImageFilter.GaussianBlur(1.5)))])
        out[here] = out[here] * (1 - cover) + fill * cover
        # (The higher a cloud is painted, the nearer it is, and the faster it goes.)
        pace = CLOUDS_GO * wide / 1280 * (1.15 - 0.3 * (top + bottom) / (2 * rows))
        found.append(Cloud(Image.fromarray(art, "RGBA"), int(box[0]), int(box[1]), pace))
    if not found:
        return sky, ()
    return out.astype(np.uint8), tuple(found)


def _greenery(rgb: np.ndarray) -> np.ndarray:
    """How much of each pixel is leaf or grass, 0..1: what the wind moves."""

    r, g, b = (rgb[..., i].astype(np.int16) for i in range(3))
    green = ((g > r + 12) & (g > b + 12)).astype(np.uint8) * 255
    soft = Image.fromarray(green).filter(ImageFilter.GaussianBlur(14))
    return np.asarray(soft, np.float32) / 255


def untold(seconds: float) -> float:
    """The time of day (0 day, 1 evening, 2 night) of a story that tells none: its sun goes a
    little way down the sky from the story's beginning to its end, and no further."""

    return DAY_GOES * min(max(seconds / _STORY, 0.0), 1.0)


@dataclass(frozen=True)
class LivingBackdrop(Backdrop):
    """A painted place in three depths, moved by the clock of the whole story."""

    # The rows of sky as painted, without the clouds that drift, wider by the margin.
    sky: np.ndarray | None = field(default=None, compare=False)
    clouds: tuple[Cloud, ...] = field(default=(), compare=False)
    far: Image.Image | None = field(default=None, compare=False)  # RGBA, wider by the margin
    bend: np.ndarray | None = field(default=None, compare=False)  # the wind at each mesh corner
    seam: int = 0  # the row at which the ground begins
    birds: bool = False
    shift: float = FAR_SHIFT  # 0 where the land was not cut from the ground
    water: Image.Image | None = field(default=None, compare=False)  # L: where water is
    light: Image.Image | None = field(default=None, compare=False)  # L: bands of window light
    # The plate's sky read for any time of day: its sun, and the light of evening and night.
    day: DaySky | None = field(default=None, compare=False)

    @property
    def moves(self) -> bool:
        return True

    @property
    def deep(self) -> bool:
        """Whether its sky and far land lie apart from its ground, to go by at their own pace
        under a camera."""

        return self.sky is not None and self.far is not None and self.shift > 0

    def at(self, seconds: float, look: float = 0.0, tod: float | None = None) -> Image.Image:
        """The place at ``seconds``, seen by a camera ``look`` pixels to the right of its
        middle: the far land and its sky go less of that way than the ground does. ``tod`` is
        the time of day the story tells (0 day, 1 evening, 2 night); with none told the day
        goes on a little by itself (:func:`untold`)."""

        picture = self.layers[0].image.convert("RGB")
        apart = self.sky is not None and self.far is not None
        aside = 0
        if apart:
            aside = self._depths(picture, seconds, look)
        elif self.far is not None:  # nothing cut apart: the greenery leans where it stands
            _lean(picture, self.far, self.bend, seconds)
        if self.day is not None:
            # Its sun lives and goes down the sky; evening and night come over sky and land.
            picture = self.day.apply(
                picture, untold(seconds) if tod is None else tod, seconds,
                land=self.far if apart else None, shift=aside, painted_sun=not apart,
            )
        if self.water is not None:
            _rippled(picture, self.water, seconds)
        if self.light is not None:
            start = round(seconds * 16.0) % _BAND
            band = self.light.crop((start, 0, start + picture.width, picture.height))
            picture.paste((255, 247, 214), (0, 0), band)
        return picture

    def _depths(self, picture: Image.Image, seconds: float, look: float = 0.0) -> int:
        """The sky and the far land laid over the ground; how many pixels aside they lie."""

        assert self.sky is not None and self.far is not None
        wide = self.size[0]
        shift = self.shift * math.sin(2 * math.pi * seconds / FAR_PERIOD)
        if self.shift > 0:
            shift = min(max(shift + (1 - DEPTH_FAR) * look, 1.0 - _MARGIN), _MARGIN - 1.0)
        # The sky goes with the land that stands before it: nothing shows behind the land
        # that the plate did not paint there.
        aside = round(shift)
        above = Image.fromarray(self.sky, "RGB")
        for cloud in self.clouds:
            # Over the sky and round again, between two pixels so that it never steps.
            way = wide + 2 * _MARGIN + cloud.art.width
            x = (cloud.x + _MARGIN + cloud.art.width + cloud.pace * max(seconds, 0.0)) % way
            x -= cloud.art.width
            whole = math.floor(x)
            glide = cloud.art.transform(
                (cloud.art.width + 1, cloud.art.height), Image.Transform.AFFINE,
                (1, 0, -(x - whole), 0, 1, 0), Image.Resampling.BILINEAR,
            )
            above.paste(glide, (whole, cloud.y), glide)
        self._laid(picture, above, aside)
        if self.birds:
            _birds(picture, seconds, len(self.sky))
        far = self.far.copy()
        _lean(far, self.far, self.bend, seconds)
        self._laid(picture, far, aside)
        if self.birds and self.place in GREEN:
            _butterfly(picture, seconds, self.seam)
        return aside

    def _laid(self, picture: Image.Image, layer: Image.Image, aside: int) -> None:
        """``layer`` (wider than the frame by the margin) laid ``aside`` pixels from where it
        was painted, and brought back to its painted place row by row as it comes down to
        the ground, a pixel at a time: so a fence, a road's line or a trunk that goes from
        the far land on into the ground is not broken where the two meet."""

        foot = self.seam - _FEATHER
        top = max(foot - round(_EASED * self.size[1]), 0)
        give = max(-round(_EASE * (foot - top)), min(round(_EASE * (foot - top)), aside))
        steps = abs(give)
        ends = [top + round(step * (foot - top) / (steps + 1)) for step in range(1, steps + 1)]
        mask = layer.mode == "RGBA"
        for step, (first, last) in enumerate(zip([0, *ends], [*ends, layer.height], strict=True)):
            last = min(last, layer.height)
            if first >= last:
                continue
            part = layer if (first, last) == (0, layer.height) else layer.crop(
                (0, first, layer.width, last))
            at = aside - (step if give > 0 else -step) - _MARGIN
            picture.paste(part, (at, first), part if mask else None)


def _lean(onto: Image.Image, land: Image.Image, bend: np.ndarray | None, seconds: float) -> None:
    """``land``'s greenery laid on ``onto`` leaning in the wind, fixed where it meets the
    ground: only the cells of the mesh the wind reaches are drawn again."""

    if bend is None:
        return
    ys, xs = bend.shape
    lean = bend * SWAY * np.sin(
        1.7 * seconds + np.arange(xs)[None, :] * 0.55 + np.arange(ys)[:, None] * 0.2,
    )
    # The sides of the picture hold still: a leaf there has nothing beside it to lean out of,
    # and what is not painted would come in as a dark line down the edge.
    last = -(-land.width // _CELL)
    lean[:, 0] = 0.0
    lean[:, last - 1 if last * _CELL > land.width else last :] = 0.0
    mesh = []
    for j in range(ys - 1):
        for i in range(xs - 1):
            if not (lean[j, i] or lean[j, i + 1] or lean[j + 1, i] or lean[j + 1, i + 1]):
                continue
            left, top = i * _CELL, j * _CELL
            right, bottom = left + _CELL, top + _CELL
            mesh.append(((left, top, right, bottom), (
                left - lean[j, i], top, left - lean[j + 1, i], bottom,
                right - lean[j + 1, i + 1], bottom, right - lean[j, i + 1], top,
            )))
    if not mesh:
        return
    moved = land.transform(land.size, Image.Transform.MESH, mesh, Image.Resampling.BILINEAR)
    for box, _quad in mesh:
        onto.paste(moved.crop(box), box[:2])


def _rippled(picture: Image.Image, water: Image.Image, seconds: float) -> None:
    """The water of the picture going in small waves: each of its rows a little to one side
    and back, the nearer the further."""

    box = water.getbbox()
    if box is None:
        return
    left, top, right, bottom = box
    part = np.asarray(picture.crop(box))
    rows, cols = part.shape[:2]
    ys = np.arange(rows)
    near = 0.45 + 0.55 * ys / max(rows - 1, 1)
    move = RIPPLE * near * np.sin(2 * math.pi * ys / _WAVE - 1.9 * seconds)
    whole = np.floor(move).astype(int)
    share = (move - whole)[:, None, None]
    xs = np.arange(cols)[None, :]
    here = part[ys[:, None], np.clip(xs + whole[:, None], 0, cols - 1)].astype(np.float32)
    next_ = part[ys[:, None], np.clip(xs + whole[:, None] + 1, 0, cols - 1)].astype(np.float32)
    waved = Image.fromarray((here * (1 - share) + next_ * share).astype(np.uint8), "RGB")
    picture.paste(waved, (left, top), water.crop(box))


def _water(rgb: np.ndarray, first: np.ndarray | None) -> Image.Image | None:
    """Where the picture is water: its blue below the line of the land, in one large piece."""

    high, wide = rgb.shape[:2]
    r, g, b = (rgb[..., i].astype(np.int16) for i in range(3))
    blue = (b > r + 25) & (b >= g - 10)
    ys = np.arange(high)[:, None]
    if first is not None:
        blue &= ys > first[None, :] + 8
    else:  # the sea under the sky: it begins where the blue of the rows changes most
        seen = blue.sum(axis=1) > 0.3 * wide
        tone = np.array([rgb[y][blue[y]].mean() if seen[y] else np.nan for y in range(high)])
        step = np.abs(tone[6:] - tone[:-6])
        step[: round(0.12 * high)] = np.nan
        step[round(0.7 * high):] = np.nan
        if np.all(np.isnan(step)) or np.nanmax(step) < 8:
            return None
        blue &= ys > int(np.nanargmax(step)) + 6
    mask = Image.fromarray(blue.astype(np.uint8) * 255)
    mask = mask.filter(ImageFilter.MaxFilter(7)).filter(ImageFilter.MinFilter(15))
    if np.asarray(mask).mean() < 0.012 * 255:
        return None
    return mask.filter(ImageFilter.GaussianBlur(4))


def _window_light(size: tuple[int, int]) -> Image.Image:
    """Slanted bands of light, one ``_BAND`` longer than the frame so that they can go by."""

    wide, high = size
    ys, xs = np.mgrid[0:high, 0:wide + _BAND].astype(np.float32)
    band = np.clip(np.sin(2 * math.pi * (xs + 0.55 * ys) / _BAND), 0, 1) ** 2
    return Image.fromarray((band * _LIGHT).astype(np.uint8))


def cells(row: Image.Image) -> tuple[Image.Image, ...]:
    """The pictures of a row of poses painted side by side on one sheet, left to right."""

    filled = np.asarray(row.getchannel("A")).max(axis=0) > 24
    edges = np.flatnonzero(np.diff(np.concatenate(([False], filled, [False])).astype(np.int8)))
    runs = [(int(a), int(b)) for a, b in zip(edges[::2], edges[1::2], strict=True)]
    joined: list[tuple[int, int]] = []
    for a, b in runs:  # (a wing tip a few columns from its bird is the same bird)
        if joined and a - joined[-1][1] < 0.02 * row.width:
            joined[-1] = (joined[-1][0], b)
        else:
            joined.append((a, b))
    usual = float(np.median([b - a for a, b in joined])) if joined else 0.0
    weight = np.asarray(row.getchannel("A"), dtype=np.float32).sum(axis=0)
    for a, b in list(joined):  # two poses whose wings reach over each other: parted between
        if b - a > 1.7 * usual:
            third = (b - a) // 3
            cut = a + third + int(np.argmin(weight[a + third:b - third]))
            at = joined.index((a, b))
            joined[at:at + 1] = [(a, cut), (cut, b)]
    out = []
    for a, b in joined:
        cell = row.crop((a, 0, b, row.height))
        out.append(cell.crop(cell.getchannel("A").getbbox()))
    return tuple(out) or (row,)


_flyers: dict[str, tuple[Image.Image, ...]] = {}


def flyer(tag: str, tall: int) -> tuple[Image.Image, ...]:
    """The poses of a thing that flies, from the shared library, ``tall`` rows high; none when
    the library has no such picture."""

    key = f"{tag}:{tall}"
    if key not in _flyers:
        row = PictureLibrary().prop(tag)
        poses = () if row is None else cells(row)
        scale = tall / max((pose.height for pose in poses), default=1)  # one size for all
        _flyers[key] = tuple(
            pose.resize(
                (max(1, round(pose.width * scale)), max(1, round(pose.height * scale))),
                Image.Resampling.LANCZOS,
            ) for pose in poses
        )
    return _flyers[key]


def _butterfly(picture: Image.Image, seconds: float, seam: int) -> None:
    """A butterfly over the flowers, from the library's poses (nothing when it has none)."""

    poses = flyer("butterfly", max(14, round(0.036 * picture.height)))
    if not poses:
        return
    x = picture.width * (0.5 + 0.34 * math.sin(seconds / 6.5 + 1.0))
    y = seam - 0.05 * picture.height + 0.035 * picture.height * math.sin(1.3 * seconds)
    pose = poses[int(seconds * 9) % len(poses)]
    if math.cos(seconds / 6.5 + 1.0) < 0:  # it flies the way it faces
        pose = ImageOps.mirror(pose)
    picture.paste(pose, (round(x - pose.width / 2), round(y - pose.height / 2)), pose)


def _birds(picture: Image.Image, seconds: float, sky_rows: int) -> None:
    """Three birds far off, going over: the library's poses, else two strokes each, as a child
    draws them."""

    draw = ImageDraw.Draw(picture)
    wide = picture.width
    for k in range(3):
        x = (seconds * (34 + 6 * k) + 300 + 47 * k) % (wide + 400) - 200 + 38 * k
        y = min(0.42 * sky_rows, 86 + 22 * k) + 7 * math.sin(0.9 * seconds + 2 * k)
        poses = flyer("flying_bird", max(10, round((0.034 - 0.004 * k) * picture.height)))
        if poses:
            pose = poses[int(seconds * 8 + 1.7 * k) % len(poses)]
            picture.paste(pose, (round(x - pose.width / 2), round(y - pose.height / 2)), pose)
            continue
        flap = 5 + 4 * math.sin(7.5 * seconds + 2.1 * k)
        span = 11 - k
        for side in (-1, 1):
            draw.line(
                (x, y, x + side * span * 0.5, y - flap, x + side * span, y - flap * 0.35),
                fill=(84, 88, 104), width=2, joint="curve",
            )


_MADE: dict[tuple[str, int, bool], Backdrop] = {}
_GROUNDS: dict[tuple[str, int, bool], Image.Image] = {}
_FLAT: Final = 6.0  # the most a patch of ground may vary in brightness and still be bare
_TUFTS: Final = 36  # spots tried for a tuft of grass
_NEAR_SHADE: Final = 0.07  # how much darker the ground is at the foot of the frame


def grounded(plate: Image.Image, seam: int, level: int, place: str) -> Image.Image:
    """The plate with the library's tufts of grass standing on its bare ground, small far off
    and larger close by, and the ground a little darker towards the camera. They are part of
    the ground: they move with it, and the subject and the words are drawn over them. Ground
    that is painted full already is left as it is."""

    tuft = PictureLibrary().foreground("green")
    wide, high = plate.size
    top = max(seam, 0) + round(0.03 * high)
    if high - top < 0.1 * high:
        return plate
    rows = np.linspace(0.0, 1.0, high - top, dtype=np.float32)[:, None, None]
    shaded = np.asarray(plate.convert("RGB")).copy()
    ground = shaded[top:].astype(np.float32) * (1.0 - _NEAR_SHADE * rows * rows)
    shaded[top:] = np.clip(ground, 0, 255).astype(np.uint8)
    out = Image.fromarray(shaded)
    if tuft is None:
        return _as(out, plate)
    piece = tuft.crop(tuft.getchannel("A").getbbox() or (0, 0, *tuft.size))
    # Read without the grain of the crayon: a field of plain grass is bare ground too.
    grey = np.asarray(
        plate.convert("L").filter(ImageFilter.GaussianBlur(0.006 * high)), dtype=np.float32,
    )
    spots = random.Random(f"{place}:{wide}x{high}")  # noqa: S311 (where grass grows)
    places = sorted(
        (spots.uniform(0.0, 1.0) ** 0.8, spots.uniform(0.02, 0.98), spots.random() < 0.5)
        for _ in range(_TUFTS)
    )
    taken: list[tuple[int, int, int, int]] = []
    for depth, across, turned in places:  # the far ones first: a near one stands before them
        foot = top + round(0.02 * high) + round(depth * (high - top - 0.02 * high))
        if abs(foot - level) < 0.035 * high:
            continue  # the row of the feet is kept clear
        tall = max(8, round(high * (0.03 + 0.085 * depth)))
        broad = max(8, round(piece.width * tall / piece.height * 0.6))
        left = round(across * wide - broad / 2)
        box = (max(left, 0), max(foot - tall, top), min(left + broad, wide), min(foot, high))
        if box[2] - box[0] < 6 or box[3] - box[1] < 6:
            continue
        if float(grey[box[1]:box[3], box[0]:box[2]].std()) > _FLAT:
            continue
        if any(box[0] < r and x < box[2] and box[1] < b and y < box[3] for x, y, r, b in taken):
            continue
        taken.append(box)
        small = piece.resize((broad, tall), Image.Resampling.LANCZOS)
        if turned:
            small = ImageOps.mirror(small)
        under = ImageStat.Stat(out.crop(box)).mean
        if under[1] <= under[0]:
            continue  # sand, a road, a yard: a tuft on it reads as a pale ghost of one
        tone = Image.new("RGB", small.size, tuple(round(v) for v in under))
        look = Image.blend(small.convert("RGB"), tone, 0.22 + 0.2 * (1.0 - depth))
        out.paste(look, (left, foot - tall), small.getchannel("A"))
    return _as(out, plate)


_RICH: Final = 0.34  # how full the colours of a painted place are, at the least
_PALE_MEANT: Final = 0.14  # below this a place is pale on purpose: snow, a grey street
_RICHER: Final = 1.4  # the most its colours are deepened


def graded(plate: Image.Image) -> Image.Image:
    """A pale plate with its colours deepened and its strokes a little firmer, so that every
    place is as full as the best painted ones. A plate that is full already comes back as it
    is, and so does one that is pale on purpose."""

    rgb = plate.convert("RGB")
    small = np.asarray(rgb.resize((160, 90)).convert("HSV"))
    full = float(small[..., 1].mean()) / 255.0
    if full >= _RICH or full < _PALE_MEANT:
        return plate
    more = min(_RICHER, _RICH / full)
    out = ImageEnhance.Color(rgb).enhance(more)
    out = ImageEnhance.Contrast(out).enhance(1.0 + 0.3 * (more - 1.0))
    return _as(out, plate)


def _as(picture: Image.Image, plate: Image.Image) -> Image.Image:
    if plate.mode != "RGBA":
        return picture.convert(plate.mode)
    out = picture.convert("RGBA")
    out.putalpha(plate.getchannel("A"))
    return out


def in_the_sky(cloud: Image.Image) -> Image.Image:
    """A cloud cut-out as one of a painted sky: pale, with no hard rim round it."""

    shape = cloud.getchannel("A")
    soft = shape.filter(ImageFilter.MinFilter(5)).filter(ImageFilter.GaussianBlur(3.5))
    pale = Image.blend(
        cloud.convert("RGB").filter(ImageFilter.GaussianBlur(1.2)),
        Image.new("RGB", cloud.size, (255, 255, 255)), 0.55,
    ).convert("RGBA")
    pale.putalpha(soft.point(lambda v: round(v * 0.9)))
    return pale


def alive(backdrop: Backdrop, *, birds: bool = False) -> Backdrop:
    """The same painted place, living; the backdrop itself where it cannot be read as one."""

    if backdrop.place in _AFLOAT and not isinstance(backdrop, LivingBackdrop):
        return _sunlit_water(backdrop)
    if (isinstance(backdrop, LivingBackdrop) or backdrop.place in NOT_ALIVE
            or len(backdrop.layers) != 1 or backdrop.layers[0].drift):
        return backdrop
    plate = backdrop.layers[0].image
    if plate.size != backdrop.size:
        return backdrop
    level = round(backdrop.ground_y * backdrop.size[1])
    key = (hashlib.sha1(plate.tobytes()).hexdigest(), level, birds)  # noqa: S324 (a cache key)
    if key not in _MADE:
        if len(_MADE) > 12:
            _MADE.clear()
        _MADE[key] = _taken_apart(backdrop, plate, level, birds)
    made = _MADE[key]
    if not isinstance(made, LivingBackdrop):
        return backdrop
    if key not in _GROUNDS:
        if len(_GROUNDS) > 12:
            _GROUNDS.clear()
        full = graded(plate)
        if backdrop.place in GREEN:  # its bare ground has grass standing on it
            full = grounded(full, made.seam, level, backdrop.place)
        _GROUNDS[key] = full
    layers = backdrop.layers
    if _GROUNDS[key] is not plate:
        layers = (replace(layers[0], image=_GROUNDS[key]),)
    return LivingBackdrop(
        backdrop.place, backdrop.ground_y, backdrop.size, layers, backdrop.front,
        backdrop.unreported, sky=made.sky, clouds=made.clouds, far=made.far, bend=made.bend,
        seam=made.seam,
        birds=birds and made.sky is not None, shift=made.shift, water=made.water,
        light=made.light, day=made.day,
    )


def _sunlit_water(backdrop: Backdrop) -> Backdrop:
    """A water a vessel goes on, or its landing: nothing is cut apart, its painted sun turns
    (and stands whole under a near camera) and its water ripples."""

    if len(backdrop.layers) != 1 or backdrop.layers[0].image.size != backdrop.size:
        return backdrop
    plate = backdrop.layers[0].image
    read = day_sky(plate.convert("RGB"), backdrop.place, backdrop.ground_y)
    if not read.outdoors or read.painted_night:
        return backdrop
    level = round(backdrop.ground_y * backdrop.size[1])
    water = _water(np.asarray(plate.convert("RGB")), skyline(plate, level))
    return LivingBackdrop(
        backdrop.place, backdrop.ground_y, backdrop.size, backdrop.layers, backdrop.front,
        backdrop.unreported, shift=0.0, water=water, day=read,
    )


def _taken_apart(backdrop: Backdrop, plate: Image.Image, level: int, birds: bool) -> Backdrop:
    wide, high = backdrop.size
    made = (backdrop.place, backdrop.ground_y, backdrop.size, backdrop.layers, backdrop.front,
            backdrop.unreported)
    if backdrop.place in ROOMS:
        return LivingBackdrop(*made, light=_window_light(backdrop.size))
    first = skyline(plate, level)
    rgb = np.asarray(plate.convert("RGB"))
    seam = level - round(_SEAM_ABOVE_FEET * high)
    # The same plate at any time of day, where it has open sky painted by day.
    read = day_sky(plate.convert("RGB"), backdrop.place, backdrop.ground_y)
    hours = read if read.outdoors and not read.painted_night else None
    water = _water(rgb, first) if any(word in backdrop.place for word in _WET) else None
    if first is None or seam - _FEATHER < np.percentile(first, 90):
        # No far land to cut from the ground: what is green leans where it stands.
        ys = np.arange(high)[:, None]
        weight = _greenery(rgb) * np.clip((seam - _FEATHER - ys) / (0.3 * high), 0, 1)
        gy = np.arange(0, high + _CELL, _CELL).clip(max=high - 1)
        gx = np.arange(0, wide + _CELL, _CELL).clip(max=wide - 1)
        bend = weight[np.ix_(gy, gx)]
        bend[bend < 0.08] = 0.0
        if not bend.any() and water is None:
            return backdrop
        return LivingBackdrop(
            *made, far=plate.convert("RGB") if bend.any() else None,
            bend=bend.astype(np.float32), seam=seam, shift=0.0, water=water, day=hours,
        )
    rows = min(high, int(first.max()) + 6)
    # The sky without its painted sun: the sun is drawn where the hour has it, and only once.
    above = rgb if hours is None else np.asarray(hours.bare.convert("RGB"))
    mended = np.abs(above[:rows].astype(np.int16) - rgb[:rows]).max(axis=2) > 8
    sky, clouds = lifted(
        np.ascontiguousarray(above[:rows]), first, mended if mended.any() else None)
    sky = np.pad(sky, ((0, 0), (_MARGIN, _MARGIN), (0, 0)), mode="reflect")
    ys = np.arange(high)[:, None]
    cover = np.clip((ys - first[None, :] + 1.5) / 3.0, 0, 1)  # soft at the line of the land
    cover = cover * np.clip((seam - ys) / _FEATHER, 0, 1)  # ... and gone where the ground is
    # What is far is paler: the land takes the colour of the sky above it, most at its top.
    top = float(np.percentile(first, 10))
    tone = rgb[max(int(top) - 24, 0):max(int(top), 1)].reshape(-1, 3).mean(axis=0)
    haze = (_HAZE * np.clip((seam - ys) / max(seam - top, 1.0), 0, 1) ** 1.5)[..., None]
    hazed = (rgb * (1 - haze) + tone * haze).astype(np.uint8)
    land = np.dstack([hazed, (cover * 255).astype(np.uint8)])
    land = np.pad(land, ((0, 0), (_MARGIN, _MARGIN), (0, 0)), mode="reflect")
    far = Image.fromarray(land, "RGBA")
    # The wind: nothing at the ground, more the higher a leaf stands above it.
    leaf = np.pad(_greenery(rgb), ((0, 0), (_MARGIN, _MARGIN)), mode="edge")
    up = np.clip((seam - _FEATHER - ys) / (0.3 * high), 0, 1)
    weight = leaf * up
    gy = np.arange(0, high + _CELL, _CELL).clip(max=high - 1)
    gx = np.arange(0, wide + 2 * _MARGIN + _CELL, _CELL).clip(max=wide + 2 * _MARGIN - 1)
    bend = weight[np.ix_(gy, gx)]
    bend[bend < 0.08] = 0.0
    return LivingBackdrop(
        backdrop.place, backdrop.ground_y, backdrop.size, backdrop.layers, backdrop.front,
        backdrop.unreported, sky=sky, clouds=clouds, far=far, bend=bend.astype(np.float32),
        seam=seam, birds=birds, water=water, day=hours,
    )


# -- a place built of layers ---------------------------------------------------------------
_FAR_GOES: Final = 0.12  # of the near edge's way: how much the far land goes by
_SKY_GOES: Final = 0.05  # of that way: the sky is farther than any land
_CLOUDS_DRIFT: Final = 7.0  # pixels a second: the clouds' own slow way over the sky
_NEAR_GOES: Final = 1.3  # and the strip of grass before everything
_GROUND_ABOVE_FEET: Final = 0.16  # of the height: the ground begins this far above the feet
_NEAR_TALL: Final = 0.15  # of the height: the strip of grass at the foot of the frame


def _looped(picture: Image.Image, share: float = 0.12) -> Image.Image:
    """The picture as a strip that comes round: its end fades into its beginning."""

    wide, tall = picture.size
    fade = max(2, round(share * wide))
    turn = Image.linear_gradient("L").rotate(90, expand=True).resize((fade, tall))
    end = picture.crop((wide - fade, 0, wide, tall))
    end.paste(picture.crop((0, 0, fade, tall)), (0, 0), turn)
    strip = picture.crop((fade, 0, wide, tall))
    strip.paste(end, (strip.width - fade, 0))
    return strip


class _Band:
    """A strip that goes by without end and is read between its pixels, so a slow one glides."""

    def __init__(self, strip: Image.Image, wide: int) -> None:
        self.turn = strip.width
        times = -(-(strip.width + wide + 2) // strip.width)
        self._long = Image.new(strip.mode, (times * strip.width, strip.height))
        for n in range(times):
            self._long.paste(strip, (n * strip.width, 0))
        self._wide = wide

    def at(self, gone: float) -> Image.Image:
        """The part seen when the strip has gone ``gone`` pixels to the right."""

        left = (-gone) % self.turn
        return self._long.resize(
            (self._wide, self._long.height), Image.Resampling.BILINEAR,
            box=(left, 0, left + self._wide, self._long.height),
        )


def _sun_piece(plate: Image.Image, sun: Sun, half: int) -> Image.Image:
    """The painted sun with its rays, cut round with a soft rim so that it can turn."""

    x, y = round(sun.x), round(sun.y)
    piece = plate.crop((x - half, y - half, x + half, y + half)).convert("RGB")
    # Only what is warm and bright is the sun: the blue round it stays behind.
    red, _, blue = piece.split()
    warm = ImageChops.subtract(red, blue).point(lambda v: min(255, max(0, (v - 40) * 5)))
    round_ = Image.new("L", piece.size)
    ImageDraw.Draw(round_).ellipse((2, 2, 2 * half - 3, 2 * half - 3), fill=255)
    piece.putalpha(ImageChops.multiply(warm.filter(ImageFilter.GaussianBlur(0.7)), round_))
    return piece


def _unsunned(plate: Image.Image, sun: Sun, half: int) -> Image.Image:
    """The plate with plain sky of the same rows laid where the sun and its rays were."""

    x, y = round(sun.x), round(sun.y)
    box = (x - half, y - half, x + half, y + half)
    plain = []
    for away in (-4, -3, -2, 2, 3, 4):
        left = box[0] + away * half
        if left >= 0 and left + 2 * half <= plate.width:
            patch = plate.crop((left, box[1], left + 2 * half, box[3]))
            # Cloud and sun are bright in red, open sky is not.
            plain.append((ImageStat.Stat(patch.getchannel("R")).mean[0], left, patch))
    if not plain:
        return plate
    soft = Image.new("L", (2 * half, 2 * half))
    ImageDraw.Draw(soft).ellipse((3, 3, 2 * half - 4, 2 * half - 4), fill=255)
    soft = soft.filter(ImageFilter.GaussianBlur(half / 14))
    out = plate.copy()
    out.paste(min(plain, key=lambda one: one[0])[2], box[:2], soft)
    return out


def _turning(frame: Image.Image, disc: Image.Image, at: tuple[float, float],
             seconds: float) -> None:
    """Draw the sun ``disc`` at ``at``, its rays going round and the whole of it breathing."""

    wide = max(2, round(disc.width * (1.0 + 0.06 * math.sin(2.4 * seconds))))
    turned = disc.rotate(-24.0 * seconds, Image.Resampling.BICUBIC).resize(
        (wide, wide), Image.Resampling.BICUBIC)
    left, top = round(at[0] - wide / 2), round(at[1] - wide / 2)
    if left < frame.width and left + wide > 0:
        frame.paste(turned, (left, top), turned)


class LayeredPlace:
    """A place as the road of a ride is: far land, things standing at their own distances, the
    ground and a near strip of grass, each going by at its own speed as the view travels with
    the walker. The ground goes by as far as the walker strides, so no foot slides on it."""

    def __init__(
        self, size: tuple[int, int], feet: float, far: Image.Image, ground: Image.Image,
        near: Image.Image | None, things: list[tuple[Image.Image, float, float, float]],
        length: float,
    ) -> None:
        wide, high = size
        self.size = size
        self._top = round(feet - _GROUND_ABOVE_FEET * high)
        self.ground_top = self._top  # the row at which its ground begins
        tall = self._top + round(0.08 * high)
        trim = round(0.02 * far.width)  # the pale rim of the paper is left off
        far = far.crop((trim, 0, far.width - trim, far.height))
        once = far.convert("RGB").resize(
            (max(wide, round(far.width * tall / far.height)), tall), Image.Resampling.LANCZOS,
        )
        self._sky: _Band | None = None
        self._sun: Sun | None = None
        self._disc: Image.Image | None = None
        self.cut_above = 0.0  # rows a near view leaves out at its top: the sun stands under them
        read = day_sky(once, None, feet / high)
        if read.sun is not None:
            self._sun = read.sun
            half = int(2.6 * self._sun.radius)
            self._disc = _sun_piece(once, self._sun, half)
            once = _unsunned(once, self._sun, half)
        first = skyline(once, tall)
        if first is not None:
            # The sky lies apart from the land: its clouds drift on while the land stands.
            # The two meet in the pale air over the highest hill, where no line shows.
            line = int(np.percentile(first, 3)) - 3
            fade = max(4, round(0.03 * tall))
            self._sky = _Band(_looped(once.crop((0, 0, once.width, line))), wide)
            down_far = np.arange(tall, dtype=np.float32)[:, None]
            shown = np.clip((down_far - (line - fade)) / (fade - 2.0), 0.0, 1.0)
            shown = np.repeat(shown, once.width, axis=1)
            once = once.convert("RGBA")
            once.putalpha(Image.fromarray((shown * 255).astype(np.uint8)))
        self._far = _Band(_looped(once), wide)
        deep = high - self._top
        band = _looped(ground.convert("RGB").resize(
            (max(wide, round(ground.width * deep / ground.height)), deep),
            Image.Resampling.LANCZOS,
        )).convert("RGBA")
        # Its far edge is drawn by hand, not ruled: it rises and falls along the way, and
        # comes round with the strip.
        along = np.arange(band.width, dtype=np.float32) * (2 * math.pi / band.width)
        rim = 9.0 + 5.0 * np.sin(4 * along) + 3.0 * np.sin(13 * along + 1.3) + (
            2.0 * np.sin(41 * along + 0.4))
        down = np.arange(deep, dtype=np.float32)[:, None]
        shape = np.clip((down - rim[None, :]) / 3.0, 0.0, 1.0)
        band.putalpha(Image.fromarray((shape * 255).astype(np.uint8)))
        self._ground = _Band(band, wide)
        sky = ImageStat.Stat(once.crop((0, 0, once.width, max(1, tall // 4)))).mean
        self._length = max(round(length * wide), wide + 400)
        self._things: list[tuple[Image.Image, float, float, int]] = []
        for art, at, share, depth in sorted(things, key=lambda thing: thing[3]):
            height = max(8, round(share * high))
            piece = art.resize(
                (max(8, round(art.width * height / art.height)), height),
                Image.Resampling.LANCZOS,
            )
            if depth < 1.0:  # the air between: what is farther is a little paler
                pale = Image.blend(
                    piece.convert("RGB"), Image.new("RGB", piece.size, tuple(map(round, sky))),
                    min(_HAZE, 1.2 * (1.0 - depth)),
                ).convert("RGBA")
                pale.putalpha(piece.getchannel("A"))
                piece = pale
            foot = self._top + round(max(0.012, 0.16 * (depth - 0.72)) * high)
            self._things.append((piece, at * wide, depth, foot))
        self._near: _Band | None = None
        if near is not None:
            height = round(_NEAR_TALL * high)
            self._near = _Band(near.resize(
                (max(wide, round(near.width * height / near.height)), height),
                Image.Resampling.LANCZOS,
            ), wide)

    def at(self, travel: float, seconds: float) -> Image.Image:
        """The place when its ground has gone ``travel`` pixels back past the walker (to the
        right: the walker is drawn heading left)."""

        return self._drawn(lambda goes: goes * travel, seconds)

    def seen(self, look: float, seconds: float) -> Image.Image:
        """The place standing still, under a camera ``look`` pixels to the right of its middle:
        the ground stays where it lies, and what is farther goes with the camera, the more the
        farther it is, so it travels less across the frame than the ground does."""

        return self._drawn(lambda goes: (1.0 - goes) * look, seconds)

    def _drawn(self, gone: Callable[[float], float], seconds: float) -> Image.Image:
        """Every layer where it is when one that goes ``goes`` of the ground's way has gone
        ``gone(goes)`` pixels to the right."""

        wide, high = self.size
        frame = Image.new("RGBA", self.size)
        far = self._far.at(gone(_FAR_GOES))
        if self._sky is not None:
            frame.paste(self._sky.at(gone(_SKY_GOES) + _CLOUDS_DRIFT * seconds), (0, 0))
            frame.paste(far, (0, 0), far)
        else:
            frame.paste(far, (0, 0))
        if self._sun is not None and self._disc is not None:
            down = max(self._sun.y, self.cut_above + SUN_ROOM * self._sun.radius)
            _turning(frame, self._disc, (self._sun.x + gone(_FAR_GOES), down), seconds)
        for piece, at, depth, foot in self._things:
            sway = 1.5 * math.sin(seconds * 1.1 + at) if piece.height > 0.3 * high else 0.0
            x = (at + gone(depth)) % self._length - piece.width + sway
            if x >= wide:
                continue
            whole = math.floor(x)
            # Between two pixels: the thing is drawn a part of a pixel on, so it never steps.
            glide = piece.transform(
                (piece.width + 1, piece.height), Image.Transform.AFFINE,
                (1, 0, -(x - whole), 0, 1, 0), Image.Resampling.BILINEAR,
            )
            frame.paste(glide, (whole, foot - piece.height), glide)
        ground = self._ground.at(gone(1.0))
        frame.paste(ground, (0, self._top), ground)
        if self._near is not None:
            strip = self._near.at(gone(_NEAR_GOES))
            frame.paste(strip, (0, high - strip.height), strip)
        return frame


_LAID: dict[tuple[str, tuple[int, int], int], LayeredPlace | None] = {}


def layered(place: str, size: tuple[int, int], feet: float) -> LayeredPlace | None:
    """The place built of layers, where the library keeps such a place under this name."""

    key = (place, size, round(feet))
    if key not in _LAID:
        library = PictureLibrary()
        noted = library.layouts()
        layout = noted.get("layouts", {}).get(noted.get("places", {}).get(place, ""))
        made: LayeredPlace | None = None
        if layout is not None:
            far = library.layer("layer.far", layout["far"])
            ground = library.layer("layer.ground", layout["ground"])
            things = [
                (art, float(at), float(tall), float(depth))
                for code, at, tall, depth in layout["things"]
                if (art := library.layer("mid", code)) is not None
            ]
            if far is not None and ground is not None and things:
                made = LayeredPlace(
                    size, feet, far, ground, library.layer("layer.near", layout.get("near", "")),
                    things, float(layout.get("length", 3.0)),
                )
        if len(_LAID) > 8:
            _LAID.clear()
        _LAID[key] = made
    return _LAID[key]


@dataclass(frozen=True)
class LaidBackdrop(LivingBackdrop):
    """A place a subject stays in, built of the library's layers and not of one painted
    picture: its clouds drift, its trees sway, and under a camera that moves its far land, the
    things standing in it and its ground each go their own way across the frame."""

    laid: LayeredPlace | None = field(default=None, compare=False)
    tracks: bool = True  # its camera is the one that follows the subject, not only the drift

    @property
    def deep(self) -> bool:
        return True

    def at(self, seconds: float, look: float = 0.0, tod: float | None = None) -> Image.Image:
        assert self.laid is not None
        picture = self.laid.seen(look, seconds).convert("RGB")
        if self.birds:
            _birds(picture, seconds, self.seam)
            if self.place in GREEN:
                _butterfly(picture, seconds, self.seam)
        # Its sky is a strip that goes by, so the hour is laid as one light over all of it.
        return lit(picture, tod) if tod else picture  # only for an hour the story tells


def lit(picture: Image.Image, tod: float) -> Image.Image:
    """``picture`` in the light of ``tod``: warm at evening (1), dim and blue at night (2)."""

    evening, night = min(tod, 1.0), min(max(tod - 1.0, 0.0), 1.0)
    bands = []
    for band, dusk, dark in zip(picture.split(), (1.0, 0.82, 0.68), (0.36, 0.45, 0.68),
                                strict=True):
        kept = (1.0 - (1.0 - dusk) * evening) * (1.0 - night) + dark * night
        bands.append(band.point(lambda value, kept=kept: round(value * kept)))
    return Image.merge("RGB", bands)


def standing(backdrop: Backdrop, place: str | None = None, *, birds: bool = False) -> Backdrop:
    """The place in layers, where the library keeps ``place`` so for a subject that stays in
    it (``standing`` in the layers' note); the backdrop itself everywhere else."""

    if isinstance(backdrop, LivingBackdrop) or len(backdrop.layers) != 1:
        return backdrop
    name = place or backdrop.place
    if name not in PictureLibrary().layouts().get("standing", ()):
        return backdrop
    wide, high = backdrop.size
    laid = layered(name, backdrop.size, backdrop.ground_y * high)
    if laid is None:
        return backdrop
    front = backdrop.front
    if front is not None:
        # The ground drawn once more over the soles is this ground, which no camera moves.
        own = laid.seen(0.0, 0.0)
        own.putalpha(front.getchannel("A"))
        front = own
    return LaidBackdrop(
        backdrop.place, backdrop.ground_y, backdrop.size, backdrop.layers, front,
        backdrop.unreported, seam=laid.ground_top, birds=birds, shift=0.0, laid=laid,
    )


_FRONT_TALL: Final = 0.26  # of the frame's height: how tall what stands in front is drawn
_FRONT_WIDE: Final = 0.42  # of the frame's width, at the most
_FRONT_SEEN: Final = 0.55  # of its own height stands above the foot of the frame, at the most
_FRONT_LEAST: Final = 26  # rows: with less room below the feet nothing is stood in front
_FRONT_PAD: Final = 120  # columns the strip is wider than the frame at each side, at 1280
_FRONT_LONG: Final = 2.6  # a cut-out this many times wider than tall is a table's edge
_rows: dict[tuple[int, tuple[int, int], int, int], tuple[Image.Image, int]] = {}


def _front_row(
    cut: Image.Image, size: tuple[int, int], seen: int, way: int,
) -> tuple[Image.Image, int]:
    """The cut-out stood in the lower corners of a strip wider than the frame, ``seen`` rows
    of it above the foot of the frame, soft as what is close to a camera is; and how much
    wider the strip is at each side. ``way`` picks one of three ways of standing it: at the
    left, at the right, or at both with the second one smaller. A long cut-out, the edge of a
    table or of a desk, lies along the whole foot of the frame instead."""

    key = (id(cut), size, seen, way % 3)
    if key not in _rows:
        width, height = size
        pad = round(_FRONT_PAD * width / 1280)
        piece = cut.crop(cut.getchannel("A").getbbox() or (0, 0, *cut.size))
        scale = min(_FRONT_TALL * height / piece.height, _FRONT_WIDE * width / piece.width)
        piece = piece.resize(
            (max(1, round(piece.width * scale)), max(1, round(piece.height * scale))),
            Image.Resampling.LANCZOS,
        )
        soft = piece  # as crisp as it was painted
        row = Image.new("RGBA", (width + 2 * pad, height), (0, 0, 0, 0))
        filled = ImageStat.Stat(piece.getchannel("A")).mean[0] / 255.0
        if piece.width > _FRONT_LONG * piece.height and filled > 0.75:  # a board, not grass
            long = soft.resize(
                (row.width, max(1, round(soft.height * row.width / soft.width))),
                Image.Resampling.LANCZOS,
            )
            row.alpha_composite(long, (0, height - min(seen, round(0.5 * long.height))))
        else:
            top = height - min(seen, round(_FRONT_SEEN * soft.height))
            other = ImageOps.mirror(soft)
            if way % 3 == 2:
                other = other.resize(
                    (round(0.68 * other.width), round(0.68 * other.height)),
                    Image.Resampling.LANCZOS,
                )
            if way % 3 != 1:
                row.alpha_composite(soft, (pad - round(0.3 * soft.width), top))
            if way % 3 != 0:
                row.alpha_composite(other, (
                    pad + width - round(0.7 * other.width),
                    height - min(seen, round(_FRONT_SEEN * other.height)),
                ))
        if len(_rows) > 12:
            _rows.clear()
        _rows[key] = (row, pad)
    return _rows[key]


def fronted(
    picture: Image.Image, cut: Image.Image | None, gone: float, seconds: float,
    room: float | None = None, way: int = 0,
) -> Image.Image:
    """The frame with what stands before the subject drawn over its lower corners, ``gone``
    pixels further along than the ground. ``room`` is how many rows lie below the subject's
    feet: nothing is drawn higher than that, and nothing at all where there is no room.
    ``way`` picks where it stands, so that scenes in a row do not look alike."""

    if cut is None:
        return picture
    seen = picture.height if room is None else int(room)
    if seen < _FRONT_LEAST * picture.height / 720:
        return picture
    row, pad = _front_row(cut, picture.size, seen, way)
    sway = 2.0 * math.sin(2 * math.pi * seconds / 5.3)
    left = pad + round(min(max(gone + sway, 2.0 - pad), pad - 2.0))
    out = picture.convert("RGBA")
    out.alpha_composite(row.crop((left, 0, left + picture.width, picture.height)))
    return out.convert(picture.mode)


__all__ = [
    "CLOUDS_GO", "DAY_GOES", "DEPTH_FAR", "FAR_SHIFT", "GREEN", "NOT_ALIVE", "RIPPLE", "ROOMS",
    "Cloud", "LaidBackdrop", "LayeredPlace", "LivingBackdrop", "alive", "cells", "flyer",
    "fronted", "graded", "grounded", "in_the_sky", "layered", "lifted", "skyline", "standing",
    "untold",
]
