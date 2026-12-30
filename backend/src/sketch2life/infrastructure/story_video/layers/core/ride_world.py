"""A rolling world built from one painted side-on road picture: sky, land, road, a humped bridge.

Positions along the road are ``p`` and grow ahead of the traveller, who is drawn at the middle
and faces left: a thing at ``p`` shows at ``X_TRAVELLER - (p - s)`` when the traveller has gone
``s``. Layers move at their own share of ``s``. Long layers are made by joining the picture to
itself along the seam that shows least, so nothing is mirrored, stretched or faded double.
Everything drawn here is code; the only model pictures are the plates handed in. Pure Pillow.
"""

from __future__ import annotations

import math
import random
from collections.abc import Mapping
from typing import Final

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

W: Final = 1280
H: Final = 720
X_TRAVELLER: Final = 640.0
GROUND: Final = 606  # where the wheels or feet stand: above the captions at the bottom
ROAD_TOP: Final = 515
ROAD_BOTTOM: Final = 630
_RAIL_TALL: Final = 38  # rows of the far rail over the road; higher up is the river's bank
_ARCH_PRESS: Final = 0.84  # the bridge's underside keeps this much of its height
_ROAD_GREY: Final = (134, 132, 136)
HUMP: Final = 58
BRIDGE_HALF: Final = 330
_OVERLAP: Final = 240  # columns over which a join is looked for
_SKY_ROWS: Final = 250
_SUN_SINKS: Final = 215  # rows the sun goes down by the evening
_DUSK_TOP: Final = (238.0, 126.0, 100.0)  # the evening sky overhead
_DUSK_LOW: Final = (255.0, 204.0, 132.0)  # and where it meets the land
_DUSK_LAND: Final = (0.97, 0.86, 0.76)  # how much of each colour the land keeps
_GAP: Final = 24  # rows of dashes or paper a road may hold inside it
_HILLS: Final = 0.32
_VERGE: Final = 0.62
_REST_CLEAR: Final = 185  # no roadside thing stands this near behind a standing traveller


def smooth(a: float, b: float, x: float) -> float:
    t = min(max((x - a) / (b - a), 0.0), 1.0)
    return t * t * (3.0 - 2.0 * t)


def paste(frame: Image.Image, sprite: Image.Image, x: float, y: float) -> None:
    """Alpha-composite ``sprite`` with its top-left at (x, y), clipped to the frame."""

    ix, iy = math.floor(x), math.floor(y)
    left, top = max(0, -ix), max(0, -iy)
    if left < sprite.width and top < sprite.height and ix < frame.width and iy < frame.height:
        frame.alpha_composite(sprite, (ix + left, iy + top), (left, top))


def glow(
    frame: Image.Image, cx: float, cy: float, rx: float, ry: float,
    colour: tuple[int, int, int], strength: float, blur: float,
) -> None:
    """A soft patch of one colour: shadows, lamps, smoke and dust."""

    if strength <= 0 or rx < 1 or ry < 1:
        return
    pad = int(blur * 3) + 2
    mask = Image.new("L", (int(2 * rx) + 2 * pad, int(2 * ry) + 2 * pad))
    ImageDraw.Draw(mask).ellipse(
        (pad, pad, pad + 2 * rx, pad + 2 * ry), fill=round(255 * min(strength, 1.0))
    )
    patch = Image.new("RGBA", mask.size, (*colour, 0))
    patch.putalpha(mask.filter(ImageFilter.GaussianBlur(blur)))
    paste(frame, patch, cx - rx - pad, cy - ry - pad)


def star(frame: Image.Image, x: float, y: float, r: float, alpha: float) -> None:
    if alpha <= 0 or r < 1:
        return
    size = int(r * 2) + 4
    patch = Image.new("RGBA", (size, size))
    points = [
        (size / 2 + (r if i % 2 == 0 else r * 0.42) * math.cos(i * math.pi / 5 - math.pi / 2),
         size / 2 + (r if i % 2 == 0 else r * 0.42) * math.sin(i * math.pi / 5 - math.pi / 2))
        for i in range(10)
    ]
    ImageDraw.Draw(patch).polygon(points, fill=(255, 210, 60, round(255 * alpha)))
    paste(frame, patch, x - size / 2, y - size / 2)


def cut_on_white(picture: Image.Image, width: int) -> Image.Image | None:
    """A prop painted on white, cut out: what the white round the edge does not reach."""

    rgb = picture.convert("RGB")
    low = np.asarray(rgb).min(axis=2)
    white = Image.fromarray(np.where(low >= 232, 255, 0).astype(np.uint8))
    framed = Image.new("L", (rgb.width + 2, rgb.height + 2), 255)
    framed.paste(white, (1, 1))
    ImageDraw.floodfill(framed, (0, 0), 128)
    solid = framed.crop((1, 1, rgb.width + 1, rgb.height + 1)).point(
        lambda value: 0 if value == 128 else 255
    )
    solid = solid.filter(ImageFilter.MinFilter(3))
    sprite = rgb.convert("RGBA")
    sprite.putalpha(solid)
    box = solid.getbbox()
    if box is None or box == (0, 0, rgb.width, rgb.height):
        return None
    sprite = sprite.crop(box)
    tall = max(1, round(sprite.height * width / sprite.width))
    return sprite.resize((width, tall), Image.Resampling.LANCZOS)


def _road_rows(rgb: np.ndarray) -> tuple[int, int]:
    """The road of a side-on picture: the widest run of grey rows in its lower half."""

    spread = rgb.max(axis=2).astype(np.int16) - rgb.min(axis=2)
    grey = np.median(((spread < 40) & (rgb.max(axis=2) < 200)).astype(np.float32), axis=1) > 0.5
    runs: list[list[int]] = []
    for row in np.flatnonzero(grey[H // 2 :]) + H // 2:
        if runs and row - runs[-1][1] <= _GAP:  # the dashed line does not end the road
            runs[-1][1] = int(row) + 1
        else:
            runs.append([int(row), int(row) + 1])
    wide = max(runs, key=lambda run: run[1] - run[0], default=[0, 0])
    best = (wide[0], wide[1])
    if best[1] - best[0] < 30:
        return int(H * 0.75), int(H * 0.88)
    return best


def _bared(road: np.ndarray) -> None:
    """Take the verge's grass off this piece of road, in place: none grows on a bridge. Every
    blade is covered with the road beside it, row by row, so its edge lines run on."""

    red, green, blue = (road[..., i].astype(np.int16) for i in range(3))
    blades = ((green > red + 8) & (green > blue + 8)).astype(np.uint8) * 255
    grass = np.asarray(Image.fromarray(blades).filter(ImageFilter.MaxFilter(7))) > 0
    for row in np.flatnonzero(grass.any(axis=1)):
        clean = np.flatnonzero(~grass[row])
        if clean.size:
            grown = np.flatnonzero(grass[row])
            # Mirrored about the edge of the blade, so the crayon grain is not smeared.
            after = np.minimum(np.searchsorted(clean, grown), clean.size - 1)
            mirrored = np.clip(2 * clean[after] - grown, 0, road.shape[1] - 1)
            source = np.where(grass[row][mirrored], clean[after], mirrored)
            road[row, grown] = road[row, source]


def fitted_road(plate: Image.Image) -> np.ndarray:
    """The road picture with its road moved to where this world's road lies."""

    rgb = np.asarray(plate.convert("RGB").resize((W, H), Image.Resampling.LANCZOS))
    top, bottom = _road_rows(rgb)
    rows = np.interp(
        np.arange(H), [0, ROAD_TOP, ROAD_BOTTOM, H - 1], [0, top, bottom, H - 1]
    )
    fitted: np.ndarray = rgb[np.clip(np.round(rows).astype(int), 0, H - 1)]
    return fitted


def _looped(tile: np.ndarray, length: int, feather: int = 0) -> np.ndarray:
    """``tile`` joined to itself, end to start, until ``length``: each join follows the seam of
    least difference inside the overlap, so it shows no line and no doubled thing. With ``feather``
    the two sides also go over into each other that many columns each way of the seam, for a
    picture whose ends differ so much in tone that any cut would show."""

    over = min(_OVERLAP, tile.shape[1] // 3)
    head, tail = tile[:, :over].astype(np.float32), tile[:, -over:].astype(np.float32)
    cost = ((head - tail) ** 2).sum(axis=2)
    total = cost.copy()
    for row in range(1, len(total)):
        above = total[row - 1]
        total[row] += np.minimum(
            above, np.minimum(np.roll(above, 1), np.roll(above, -1))
        )
    seam = np.zeros(len(total), int)
    seam[-1] = int(np.argmin(total[-1]))
    for row in range(len(total) - 2, -1, -1):
        low = max(0, seam[row + 1] - 1)
        seam[row] = low + int(np.argmin(total[row, low : seam[row + 1] + 2]))
    keep = np.arange(over)[None, :] < seam[:, None]  # left of the seam: the picture before
    join = np.where(keep[..., None], tile[:, -over:], tile[:, :over])
    if feather:
        cols = np.arange(over, dtype=np.float32)[None, :]
        share = np.clip((seam[:, None] - cols) / (2 * feather) + 0.5, 0, 1)
        # Whole at both ends, where the join meets the picture on either side.
        share = np.minimum(np.maximum(share, 1 - cols / feather), (over - 1 - cols) / feather)
        share = np.clip(share, 0, 1)[..., None]
        join = (tile[:, -over:] * share + tile[:, :over] * (1 - share)).round().astype(tile.dtype)
    parts = [tile[:, :-over]]
    wide = parts[0].shape[1]
    while wide < length:
        parts += [join, tile[:, over:-over]]
        wide += tile.shape[1] - over
    return np.concatenate(parts, axis=1)[:, :length]


def _land_alpha(rgb: np.ndarray) -> np.ndarray:
    """1 below the line where the land meets the sky, column by column."""

    r, g, b = (rgb[..., i].astype(np.int16) for i in range(3))
    sun = (r > 200) & (g > 170) & (b < 150)
    land = ((g > b + 10) | ((r > b + 25) & (g > 60))) & ~sun
    land &= rgb.max(axis=2).astype(np.int16) - rgb.min(axis=2) > 40  # not the cream paper
    land[:200] = False
    # Crayon leaves paper between its strokes: the gaps are closed before the skyline is read.
    closed = Image.fromarray(land.astype(np.uint8) * 255)
    closed = closed.filter(ImageFilter.MaxFilter(15)).filter(ImageFilter.MinFilter(15))
    land = np.asarray(closed) > 0
    land &= np.roll(land, -8, 0) & np.roll(land, -16, 0)
    first = np.where(land.any(axis=0), np.argmax(land, axis=0), H)
    around = np.stack([np.roll(first, step) for step in range(-12, 13)])
    first = np.minimum(first, np.median(around, axis=0)).astype(int)
    alpha = np.where(np.arange(H)[:, None] >= first[None, :], 255, 0).astype(np.uint8)
    return np.asarray(Image.fromarray(alpha).filter(ImageFilter.GaussianBlur(1.2)))


def _painted_bridge(plate: Image.Image) -> tuple[np.ndarray, np.ndarray] | None:
    """The bridge of a painted picture, moved so its road lies on this world's road: what goes
    into the road layer, and where the water is. Its near rail is left out: standing on this
    world's road it ran across the road and over the wheels. Both are ``(H, width, ...)`` with
    the bridge's middle at the middle column."""

    rgb = np.asarray(plate.convert("RGB").resize((W, H), Image.Resampling.LANCZOS))
    top, bottom = _road_rows(rgb)
    shift = ROAD_TOP - top
    if not 0 <= shift < H // 2:
        return None
    left, width = W // 2 - 415, 830
    seg = np.zeros((H, width, 3), np.uint8)
    seg[shift : bottom + shift] = rgb[:bottom, left : left + width]
    # What stands under the road (the arches) is pressed only a little into the rows left:
    # the arches stay whole and round, only the far water at the very bottom is left out.
    room = H - bottom - shift
    under_rows = min(H - bottom, round(room / _ARCH_PRESS))
    below = Image.fromarray(
        np.ascontiguousarray(rgb[bottom : bottom + under_rows, left : left + width])
    )
    seg[bottom + shift :] = np.asarray(
        below.resize((width, H - bottom - shift), Image.Resampling.LANCZOS)
    )
    r, g, b = (seg[..., i].astype(np.int16) for i in range(3))
    rows = np.arange(H)[:, None]
    wood = (r - b > 40) & (r > 80) & (g < r)
    water = (b > r + 30) & (b > 120)
    over = (rows >= ROAD_TOP - 52) & (rows < ROAD_TOP)  # the far rail and the river behind it
    under = rows >= ROAD_BOTTOM
    edge = np.clip(np.minimum(np.arange(width), width - 1 - np.arange(width)) / 110, 0, 1)
    far = over & np.asarray(
        Image.fromarray((wood & over).astype(np.uint8) * 255).filter(ImageFilter.MaxFilter(5))
    ).astype(bool) & (wood | (seg.max(axis=2) < 110))  # the rail alone, no river behind it
    rail_top = ROAD_TOP - _RAIL_TALL
    far[:rail_top] = False
    # Between the posts nothing is left but the hand rail: the river's banks are brown as well.
    posts = far[ROAD_TOP - 26 : ROAD_TOP - 4].mean(axis=0) > 0.7
    posts &= far[ROAD_TOP - 5 : ROAD_TOP].mean(axis=0) > 0.7  # and it stands on the road
    far[ROAD_TOP - 26 :] &= np.convolve(posts, np.ones(5), "same")[None, :] > 0
    alpha = np.where(under | far, 1.0, 0.0) * edge[None, :]
    deck = np.dstack([seg, (alpha * 255).astype(np.uint8)])
    return deck, water & under & (edge[None, :] > 0.5)


class Strip:
    """A long layer: its column ``j`` shows the layer position ``q_max - j``."""

    def __init__(self, picture: np.ndarray, factor: float, total: float) -> None:
        self.factor = factor
        length = int(factor * total + W + 200)
        self.data = _looped(picture, length)
        self.q_max = X_TRAVELLER + factor * total + 60

    def start(self, s: float) -> int:
        return int(round(self.q_max - X_TRAVELLER - self.factor * s))

    def window(self, s: float) -> np.ndarray:
        j = min(max(self.start(s), 0), self.data.shape[1] - W)
        return self.data[:, j : j + W]


class RideWorld:
    """The road world of one story: ``total`` road units long, a bridge crest at ``bridge``."""

    def __init__(
        self, plates: Mapping[str, Image.Image], total: float, bridge: float | None,
        rests: tuple[tuple[float, float], ...] = (),
    ) -> None:
        """``rests`` are where the traveller stands for a while, each with the room kept clear
        ahead of it: nothing of the roadside stands right behind it there."""

        self.total, self.bridge = total, bridge
        road = fitted_road(plates["road"])
        r, g, b = (road[:260, :, i].astype(np.int16) for i in range(3))
        blue = (b > r + 25) & (b >= g - 10)
        upper = road[:60][blue[:60]]
        lower = road[150:260][blue[150:]]
        top = np.median(upper, axis=0) if len(upper) else np.array((142, 202, 240))
        low = np.median(lower, axis=0) if len(lower) else np.array((201, 232, 250))
        share = np.linspace(0.0, 1.0, H)[:, None]
        grain = np.random.default_rng(3).normal(0.0, 3.0, (H, W, 1))
        top = top * np.array((0.8, 0.9, 1.0))  # a deeper blue overhead, as crayon pressed hard
        sky = (top * (1 - share) + low * share)[:, None, :] + grain
        ys, xs = np.mgrid[0:H, 0:W].astype(np.float32)
        slant = np.sin((xs + 1.8 * ys) / 2.9) * np.sin((xs + 1.8 * ys) / 23.0 + ys / 61.0)
        sky = sky + (9.0 * slant)[..., None]  # slanted crayon strokes over the paper
        self._sky = Image.fromarray(np.clip(sky, 0, 255).astype(np.uint8)).convert("RGBA")
        # The same crayon strokes in the colours of the evening, for when the sun goes down.
        strokes = (sky - sky.mean(axis=(1, 2), keepdims=True)).mean(axis=2, keepdims=True)
        dusk = (np.array(_DUSK_TOP) * (1 - share) + np.array(_DUSK_LOW) * share)[:, None, :]
        self._dusk_sky = Image.fromarray(
            np.clip(dusk + 1.3 * strokes, 0, 255).astype(np.uint8)
        ).convert("RGBA")
        inner = slice(26, -26)  # painted pictures have a pale paper edge: not joined
        land = np.dstack([road, _land_alpha(road) * (np.arange(H) < ROAD_TOP + 8)[:, None]])
        self._hills = Strip(land[:, inner].astype(np.uint8), _HILLS, total)
        rows = np.arange(H)[:, None]
        near = np.clip((rows - (ROAD_TOP - 14)) / 12, 0, 1) * 255 * np.ones((1, W))
        self._road = Strip(
            np.dstack([road, near]).astype(np.uint8)[:, inner], 1.0, total
        )
        data = self._road.data
        data[ROAD_TOP:ROAD_BOTTOM, :, 3] = 255  # the plate's own road, not one drawn by code
        self._water: np.ndarray | None = None
        painted = plates.get("bridge")
        built = None if bridge is None or painted is None else _painted_bridge(painted)
        if built is not None and bridge is not None:
            deck, water = built
            j = self._road.start(bridge)  # column drawn at the left edge when at the crest
            j += int(X_TRAVELLER) - deck.shape[1] // 2
            wide = deck.shape[1]
            if j >= 0 and j + wide <= data.shape[1]:
                _bared(data[ROAD_TOP:ROAD_BOTTOM, j : j + wide, :3])
                share = deck[..., 3:].astype(np.float32) / 255
                under = data[:, j : j + wide].astype(np.float32)
                under[..., :3] = under[..., :3] * (1 - share) + deck[..., :3] * share
                under[..., 3] = np.maximum(under[..., 3], deck[..., 3])
                data[:, j : j + wide] = under.astype(np.uint8)
                self._water = np.zeros(data.shape[:2], bool)
                self._water[:, j : j + wide] = water
        chance = random.Random(5)
        tree = plates.get("tree")
        cloud = plates.get("cloud")
        self._tree = None if tree is None else cut_on_white(tree, 130)
        self._cloud = None if cloud is None else cut_on_white(cloud, 190)
        house = plates.get("house")
        cut = None if house is None else cut_on_white(house, 215)
        self._house = cut  # no picture of a house: none stands by the road
        self._near: list[tuple[float, str, float]] = []
        q = 80.0
        while q < _VERGE * total + W + 400:
            kind = "house" if len(self._near) % 7 == 1 else "tree"  # a house now and then
            self._near.append((q, kind, chance.uniform(0, 6.28)))
            q += chance.uniform(240, 390)
        if bridge is not None:  # nothing stands in the river
            self._near = [n for n in self._near if abs(n[0] - _VERGE * bridge) > 560]
        self._clouds = [
            (float(x), chance.uniform(40, 150), chance.uniform(0.55, 1.0))
            for x in range(-200, int(0.1 * total) + W + 400, 420)
        ]
        self._clouds = [(x + chance.uniform(-120, 120), y, k) for x, y, k in self._clouds]
        for rest, room in rests:
            self._near = [
                n for n in self._near
                if not -_REST_CLEAR < n[0] - _VERGE * rest < _REST_CLEAR + room
            ]

    # -- the road's shape --------------------------------------------------------------------

    def rise(self, p: float | np.ndarray) -> np.ndarray:
        """How far the road is lifted at ``p``: flat, then a hump over the water."""

        if self.bridge is None:
            return np.zeros_like(np.asarray(p, np.float64))
        u = np.clip((np.asarray(p, np.float64) - (self.bridge - BRIDGE_HALF))
                    / (2 * BRIDGE_HALF), 0, 1)
        return HUMP * np.sin(np.pi * u) ** 2

    def screen(self, p: float, s: float) -> float:
        return X_TRAVELLER - (p - s)

    # -- drawing -----------------------------------------------------------------------------

    def behind(self, s: float, t: float, dusk: float = 0.0) -> Image.Image:
        """Everything behind the traveller when it has gone ``s`` at the story's time ``t``;
        ``dusk`` lets the sun sink behind the hills and warms the whole picture."""

        frame = self._sky.copy()
        if dusk > 0:
            frame = Image.blend(frame, self._dusk_sky, min(dusk, 1.0))
        self._sky_things(frame, s, t, dusk)
        frame.alpha_composite(Image.fromarray(self._hills.window(s), "RGBA"))
        self._near_things(frame, s, t)
        window = self._lifted(self._road.window(s), s)
        frame.alpha_composite(Image.fromarray(window, "RGBA"))
        if self._water is not None:
            j = min(max(self._road.start(s), 0), self._water.shape[1] - W)
            _water_shimmer(frame, self._lifted(self._water[:, j : j + W], s), t)
        if dusk > 0:  # the land warms and dims a little under the evening sky
            warm = [1 - (1 - v) * min(dusk, 1.0) for v in _DUSK_LAND]
            red, green, blue, alpha = frame.split()
            frame = Image.merge("RGBA", (
                red.point(lambda v: round(v * warm[0])),
                green.point(lambda v: round(v * warm[1])),
                blue.point(lambda v: round(v * warm[2])), alpha,
            ))
        return frame

    def _lifted(self, window: np.ndarray, s: float) -> np.ndarray:
        """A window of the road layer lifted where the road rises; below, the river goes on."""

        lift = np.round(self.rise(s + X_TRAVELLER - np.arange(W))).astype(int)
        if not lift.any():
            return window
        rows = np.arange(H)[:, None] + lift[None, :]
        rows = np.where(rows > H - 1, 2 * (H - 1) - rows, rows)
        lifted: np.ndarray = window[rows, np.arange(W)[None, :]]
        return lifted

    def over(self, frame: Image.Image, s: float) -> None:
        """What of the world stands in front of the traveller: nothing on a road."""

    def _sky_things(self, frame: Image.Image, s: float, t: float, dusk: float = 0.0) -> None:
        if self._cloud is not None:
            for q, y, scale in self._clouds:
                x = self.screen(q, 0.1 * s) + 9 * t
                if -250 < x < W + 250:
                    cloud = self._cloud.resize(
                        (round(self._cloud.width * scale), round(self._cloud.height * scale * 0.85
                                                                   ** (round(q) % 3))),
                        Image.Resampling.BILINEAR,
                    )
                    if round(q) % 2:  # no two clouds alike
                        cloud = cloud.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
                    # A cloud at the edge of the picture is faint, never cut in half.
                    inside = min(x + cloud.width / 2, W - x + cloud.width / 2) / cloud.width
                    if inside < 1:
                        faint = [round(v * smooth(0.0, 1.0, inside)) for v in range(256)]
                        cloud.putalpha(cloud.getchannel("A").point(faint))
                    paste(frame, cloud, x - cloud.width / 2, y)
        sun_rays(frame, (1015 + 0.02 * s - 70 * dusk, 108 + _SUN_SINKS * dusk), 52, t)

    def _near_things(self, frame: Image.Image, s: float, t: float) -> None:
        foot = ROAD_TOP - 4
        for q, kind, phase in self._near:
            x = self.screen(q, _VERGE * s)
            if not -200 < x < W + 200:
                continue
            if kind == "house":
                if self._house is None:
                    continue
                left, top = x - self._house.width / 2, foot - self._house.height
                for i in range(5):  # smoke from the chimney
                    u = (t * 0.45 + i / 5 + phase) % 1
                    chimney = left + (0.28 if round(q) % 2 else 0.72) * self._house.width
                    glow(frame, chimney + 30 * u + 6 * math.sin(t * 2 + i), top + 14 - 70 * u,
                         5 + 10 * u, 4 + 8 * u, (236, 236, 236), 0.75 * (1 - u), 2)
                house = self._house
                if round(q) % 2:
                    house = house.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
                paste(frame, house, left, top)
            elif self._tree is not None:
                tree = self._tree.rotate(
                    1.6 * math.sin(t * 1.7 + phase), Image.Resampling.BICUBIC, expand=True,
                    center=(self._tree.width / 2, self._tree.height),
                )
                paste(frame, tree, x - tree.width / 2, foot - tree.height + 6)


def sun_rays(
    frame: Image.Image, at: tuple[float, float], radius: float, t: float,
    *, disc: bool = True,
) -> None:
    """One sun whose rays turn slowly."""

    x, y = at
    glow(frame, x, y, radius * 1.8, radius * 1.8, (255, 236, 150),
         0.25 + 0.08 * math.sin(t * 2), 30)
    draw = ImageDraw.Draw(frame)
    for i in range(12):
        a = i * math.pi / 6 + t * 0.35
        r0 = radius * 1.4 + 4 * math.sin(t * 3 + i)
        r1 = radius * 1.95 + 8 * math.sin(t * 2.2 + i)
        draw.line((x + r0 * math.cos(a), y + r0 * math.sin(a),
                   x + r1 * math.cos(a), y + r1 * math.sin(a)), fill=(250, 214, 70), width=5)
    if disc:
        draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=(255, 208, 60),
                     outline=(232, 160, 40), width=4)


def _shimmer(frame: Image.Image, x: float, t: float) -> None:
    draw = ImageDraw.Draw(frame)
    for i in range(14):
        row = 688 + 8 * (i % 4)
        at = x - 230 + (i * 137) % 460 + 18 * math.sin(t * 2.4 + i)
        draw.line((at, row, at + 26, row - 3), fill=(226, 244, 255), width=3)


def _water_shimmer(frame: Image.Image, water: np.ndarray, t: float) -> None:
    if not water.any():
        return
    layer = Image.new("L", (W, H))
    draw = ImageDraw.Draw(layer)
    ys, xs = np.nonzero(water[::18, ::40])
    for y, x in zip(ys * 18, xs * 40, strict=True):
        at = x + 18 * math.sin(t * 2.4 + x * 0.05 + y * 0.3)
        draw.line((at, y, at + 26, y - 3), fill=200, width=3)
    white = Image.new("RGBA", (W, H), (226, 244, 255, 0))
    white.putalpha(Image.fromarray((np.asarray(layer) * water).astype(np.uint8)))
    frame.alpha_composite(white)


def evening_grade(frame: Image.Image, k: float) -> Image.Image:
    """Warm the whole picture toward evening, more toward the top of the sky."""

    if k <= 0:
        return frame
    rgb = np.asarray(frame.convert("RGB"), np.float32)
    warm = rgb * np.array([1.0, 0.86, 0.72], np.float32)
    rows = (np.linspace(1, 0, frame.height, dtype=np.float32) ** 1.5)[:, None, None]
    lit = warm * (1 - 0.45 * rows) + np.array([255, 150, 90], np.float32) * 0.45 * rows
    out = rgb + (lit - rgb) * min(k, 1.0)
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8)).convert("RGBA")


__all__ = [
    "BRIDGE_HALF", "GROUND", "H", "HUMP", "ROAD_BOTTOM", "ROAD_TOP", "W", "X_TRAVELLER",
    "RideWorld", "cut_on_white", "evening_grade", "fitted_road", "glow", "paste", "smooth", "star",
    "sun_rays",
]
