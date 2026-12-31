"""A plane's wheels and struts, cut out of the gear figure and laid under the plane's own body.

The body is never swapped for the figure's: two different drawings of one plane faded into each
other show a ghost. The body stays the plane's own picture and only the gear changes: it is down
on the runway and draws up into the body, behind it, as the plane climbs.
"""

from __future__ import annotations

import math
import random
import zlib
from typing import Final

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

from sketch2life.infrastructure.story_video.layers.families.vehicle.landing_gear import _pencil

_DARK: Final = 110  # a wheel's tyre is darker than this
_GREY: Final = 215  # a strut is a grey darker than this ...
_PALE: Final = 0.10  # ... and hardly coloured: the plane's crayon is a saturated blue
_REACH: Final = 1.1  # of a wheel's width: how far above it a strut is looked for
_SIDE: Final = 0.25  # of a wheel's width: kept beside it
_SMALL: Final = 0.9  # the wheels are drawn this much smaller than the sheet's
_DROP: Final = 0.75  # of a wheel's height: the runway lies this far below where the belly leaves
# the wheels; the rest of a leg's length is this and the wheel's smaller size
_WING_SHOW: Final = 0.9  # of a wheel's height: a main wheel shows this much below a wing's edge
_TUCK: Final = 0.02  # of the plane's width: the struts reach this far into the body
_FOLDED: Final = 0.65  # the gear is all inside the body once ``ground`` is down to this: it folds
# away just after the wheels leave the runway, not while the plane is high in the air
_SMALLEST: Final = 0.35  # of its size: a wheel going into the body shrinks no further than this
_cuts: dict[int, tuple[Image.Image, tuple[Image.Image, int, int] | None]] = {}


def _runs(flags: np.ndarray, gap: int) -> list[tuple[int, int]]:
    """The stretches of consecutive true flags, close ones joined."""

    runs: list[list[int]] = []
    for index in np.flatnonzero(flags):
        if runs and index - runs[-1][1] <= gap:
            runs[-1][1] = int(index)
        else:
            runs.append([int(index), int(index)])
    return [(start, end) for start, end in runs]


def _cut(figure: Image.Image) -> tuple[Image.Image, int, int] | None:
    """The gear of a figure, drawn alone, and the corner (from the top left of the drawing)."""

    bounds = figure.getchannel("A").getbbox()
    if bounds is None:
        return None
    rgba = np.asarray(figure.convert("RGBA")).astype(int)
    colour = rgba[..., :3]
    peak, low = colour.max(2), colour.min(2)
    saturation = (peak - low) / np.maximum(peak, 1)
    luma = colour.mean(2)
    solid = rgba[..., 3] > 40
    dark = solid & (luma < _DARK) & (saturation < 0.6)
    if not dark.any():
        return None
    # A tyre is a dark blob: where dark pixels pile up in a column band, with a row band.
    columns = _runs(dark.sum(0) > 3, 6)
    keep = np.zeros(dark.shape, bool)
    paint = solid & (((saturation < _PALE) & (luma < _GREY)) | (luma < _DARK))
    for left, right in columns:
        rows = np.flatnonzero(dark[:, left:right + 1].any(1))
        width = right - left + 1
        if width < 0.02 * (bounds[2] - bounds[0]) or rows.size == 0:
            continue
        top = max(0, int(rows.min() - _REACH * width))
        side = int(_SIDE * width)
        keep[top:rows.max() + 3, max(0, left - side):right + side + 1] = True
    mask = paint & keep
    if not mask.any():
        return None
    # Specks of crayon go with one erosion; what is left grows back, a little wider.
    clean = Image.fromarray((mask * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(5))
    grown = clean.filter(ImageFilter.MaxFilter(9))
    alpha = np.asarray(grown).astype(int) * (rgba[..., 3] > 40)
    out = np.dstack([colour, np.minimum(alpha, 255)]).astype(np.uint8)
    cut = Image.fromarray(out, "RGBA")
    box = cut.getchannel("A").getbbox()
    if box is None:
        return None
    return cut.crop(box), box[0] - bounds[0], box[1] - bounds[1]


def gear_of(figure: Image.Image) -> tuple[Image.Image, int, int] | None:
    kept = _cuts.get(id(figure))
    if kept is None or kept[0] is not figure:
        if len(_cuts) > 8:
            _cuts.clear()
        kept = _cuts[id(figure)] = (figure, _cut(figure))
    return kept[1]


def _wheels(gear: Image.Image) -> list[tuple[int, int, Image.Image, int]]:
    """The wheels of a gear cut-out, each alone: (left, top, picture, strut x in the picture)."""

    solid = np.asarray(gear.getchannel("A")) > 0
    found = []
    for start, end in _runs(solid.any(0), 3):
        piece = gear.crop((start, 0, end + 1, gear.height))
        box = piece.getchannel("A").getbbox()
        if box is None:
            continue
        piece = piece.crop(box)
        low = np.asarray(piece.getchannel("A"))[int(0.45 * piece.height):] > 0
        xs = np.flatnonzero(low.any(0))
        strut = int(xs.mean()) if xs.size else piece.width // 2
        found.append((start + box[0], box[1], piece, strut))
    return found


_SPOKE: Final = (206, 211, 224, 255)  # a pale spoke on the dark tyre


def _spun(piece: Image.Image, angle: float) -> Image.Image:
    """A wheel with spokes drawn on its hub at ``angle`` (radians): the tyre is round and
    plain, so only a mark that turns with the wheel shows that it rolls."""

    out = piece.copy()
    radius = piece.width / 2
    centre = (radius, piece.height - radius)
    ink = ImageDraw.Draw(out)
    for k in range(3):
        turn = angle + k * math.pi / 3
        dx, dy = math.cos(turn) * .62 * radius, math.sin(turn) * .62 * radius
        ink.line((centre[0] - dx, centre[1] - dy, centre[0] + dx, centre[1] + dy),
                 fill=_SPOKE, width=max(2, round(.09 * piece.width)))
    ink.ellipse((centre[0] - .2 * radius, centre[1] - .2 * radius,
                 centre[0] + .2 * radius, centre[1] + .2 * radius), fill=(60, 70, 100, 255))
    # keep the tyre's own outline: nothing is drawn outside the wheel
    out.putalpha(ImageChops.multiply(out.getchannel("A"), piece.getchannel("A")))
    return out


def _tyre_top(piece: Image.Image) -> int:
    """The row where a wheel's tyre starts: above it only the cut-out strut shows (0: none)."""

    solid = np.asarray(piece.getchannel("A")) > 40
    wide = solid.sum(1) >= 0.7 * piece.width
    return int(np.argmax(wide)) if wide.any() else 0


def _filled(strut: Image.Image) -> Image.Image:
    """``strut`` with its two pencil lines firm and the metal between them pale and solid: a
    hollow one lets the runway through, and the wheel seems to hang free of the plane."""

    rgba = np.array(strut.convert("RGBA"))
    alpha = rgba[..., 3]
    for row in range(rgba.shape[0]):
        drawn = np.flatnonzero(alpha[row] > 40)
        if len(drawn) < 2:
            continue
        inside = np.zeros(rgba.shape[1], dtype=bool)
        inside[drawn[0] : drawn[-1] + 1] = True
        rgba[row, inside & (alpha[row] <= 40)] = _PISTON  # seen against a pale runway
        rgba[row, drawn, 3] = 255
    return Image.fromarray(rgba, "RGBA")


def _legged(piece: Image.Image, top: int, length: int, angle: float | None) -> Image.Image:
    """A wheel with the strut of its own sheet above it, drawn ``length`` pixels long: the
    sheet's strut is stretched (or trimmed at its top, which hides in the belly) to reach the
    belly, so the gear stays in the sheet's own crayon, not drawn by code."""

    tyre = piece.crop((0, top, piece.width, piece.height))
    if angle is not None:  # the sheet's own wheel turns; nothing is drawn on it
        tyre = tyre.rotate(-math.degrees(angle), Image.Resampling.BICUBIC)
    strut = _filled(piece.crop((0, 0, piece.width, max(1, top))))
    out = Image.new("RGBA", (piece.width, length + tyre.height))
    if length > 0:
        # the axle: under both, so no crack shows between the sheet's fork and its tyre
        drawn = np.flatnonzero((np.asarray(strut.getchannel("A")) > 40).any(0))
        x = float(drawn.mean()) if drawn.size else piece.width / 2
        ImageDraw.Draw(out).line(
            (x, max(0.0, length - 0.3 * tyre.height), x, length + 0.4 * tyre.height),
            fill=(*_LEG, 255), width=max(2, round(0.2 * piece.width)))
        if strut.height >= length:
            strut = strut.crop((0, strut.height - length, strut.width, strut.height))
        else:
            strut = strut.resize((strut.width, length), Image.Resampling.BICUBIC)
        out.alpha_composite(strut, (0, 0))
    out.alpha_composite(tyre, (0, max(length, 0)))
    return out


_LEG: Final = (50, 60, 90)  # the strut's crayon outline: the tyre's navy
_LEG_FILL: Final = (212, 218, 230, 255)
_PISTON: Final = (150, 158, 176, 255)


def _under_wing(layer: Image.Image, x: int, radius: float) -> bool:
    """Does a main wheel in column ``x`` stand under the wing: is the plane's lowest edge there
    the wing's, deeper than the belly along most of its length?"""

    low = np.asarray(layer.getchannel("A")) > 60
    rows = np.where(low.any(0), low.shape[0] - 1 - low[::-1].argmax(0), -1)
    if not 0 <= x < rows.size or rows[x] < 0:
        return False
    return bool(rows[x] > float(np.median(rows[rows >= 0])) + 0.35 * radius)


def nose_wheel_at(model: Image.Image, figure: Image.Image) -> float | None:
    """How far along the plane (0 its left end, 1 its right) its nose wheel stands: the wheel
    furthest from its middle. ``None`` when the sheet shows no gear."""

    box = figure.getchannel("A").getbbox()
    found = gear_of(figure)
    if model.getchannel("A").getbbox() is None or box is None or found is None:
        return None
    gear, off_x, _ = found
    wide = max(1, box[2] - box[0])
    shares = [(off_x + at + strut) / wide for at, _, _, strut in _wheels(gear)]
    return max(shares, key=lambda share: abs(share - 0.5)) if shares else None


def _leg(page: Image.Image, centre: float, top: float, hub: float, radius: float,
         chance: random.Random, brace: bool) -> None:
    """A landing gear's leg in crayon: a hinge plate on the belly, a wide upper leg, a narrow
    piston below it, a collar between them, a brace aslant for a main leg, and the axle cap."""

    ink = ImageDraw.Draw(page)
    half, thin = 0.44 * radius, 0.26 * radius
    mid = top + 0.52 * (hub - top)
    if brace:
        back = [(centre + 0.1 * radius, mid), (centre + 2.1 * radius, top + 0.15 * radius)]
        _pencil(page, back, _LEG, max(2.0, 0.2 * radius), chance, passes=2)
    r = radius
    plate = [(centre - 0.85 * r, top - 0.1 * r), (centre + 0.85 * r, top - 0.1 * r),
             (centre + 0.6 * r, top + 0.28 * r), (centre - 0.6 * r, top + 0.28 * r)]
    ink.polygon(plate, fill=_PISTON)
    _pencil(page, plate, _LEG, max(2.0, 0.13 * radius), chance, closed=True)
    upper = [(centre - half, top), (centre + half, top), (centre + half, mid), (centre - half, mid)]
    ink.polygon(upper, fill=_LEG_FILL)
    for k in range(1, 4):  # a few crayon strokes colouring the leg in
        y = top + (mid - top) * k / 4
        stroke = [(centre - half * .8, y + .25 * radius), (centre + half * .8, y - .25 * radius)]
        _pencil(page, stroke, (120, 130, 160), max(1.5, 0.06 * radius), chance, passes=1)
    _pencil(page, upper, _LEG, max(2.0, 0.14 * radius), chance, closed=True)
    piston = [(centre - thin, mid), (centre + thin, mid),
              (centre + thin, hub), (centre - thin, hub)]
    ink.polygon(piston, fill=_PISTON)
    _pencil(page, piston, _LEG, max(2.0, 0.12 * radius), chance, closed=True)
    a, b = mid - 0.06 * radius, mid + 0.16 * radius
    collar = [(centre - 0.5 * radius, a), (centre + 0.5 * radius, a),
              (centre + 0.5 * radius, b), (centre - 0.5 * radius, b)]
    ink.polygon(collar, fill=(96, 106, 134, 255))
    _pencil(page, collar, _LEG, max(2.0, 0.1 * radius), chance, closed=True)
    cap = 0.3 * radius
    ink.ellipse((centre - cap, hub - cap, centre + cap, hub + cap), fill=(88, 98, 128, 255))
    ring = [(centre + cap * math.cos(math.tau * i / 16), hub + cap * math.sin(math.tau * i / 16))
            for i in range(16)]
    _pencil(page, ring, _LEG, max(2.0, 0.1 * radius), chance, closed=True)


def _belly(layer: Image.Image, x: float, band: int) -> int | None:
    """The lowest row of the plane's own body over column ``x`` (in the layer's pixels)."""

    alpha = np.asarray(layer.getchannel("A"))[:, max(0, round(x) - band):round(x) + band + 1]
    rows = np.flatnonzero((alpha > 60).any(1))
    return int(rows.max()) if rows.size else None


def with_gear(
    layer: Image.Image, model: Image.Image, figure: Image.Image, ground: float,
    rolled: float = 0.0,
) -> Image.Image:
    """The plane's pose with its gear: ``ground`` 1 is down on the runway; by ``_FOLDED`` it has
    folded up into the body and is gone. A leg never leaves the belly it hangs from: it shortens,
    and takes its wheel up with it.

    Each wheel hangs from the plane's own belly where it stands (a strut is drawn between them),
    and all rest on one line, so the wheels never float off a body of another shape than the
    figure's."""

    down = min(max((ground - _FOLDED) / (1.0 - _FOLDED), 0.0), 1.0)
    if down <= 0:
        return layer
    bounds = model.getchannel("A").getbbox()
    box = figure.getchannel("A").getbbox()
    found = gear_of(figure)
    if bounds is None or box is None or found is None:
        return layer
    gear, off_x, off_y = found
    width = bounds[2] - bounds[0]
    factor = width / max(1, box[2] - box[0])
    fitted = gear.resize(
        (max(1, round(gear.width * factor)), max(1, round(gear.height * factor))),
        Image.Resampling.LANCZOS,
    )
    tuck = round(_TUCK * width)
    margin = 2 * fitted.height + tuck
    size = (layer.width + 2 * margin, layer.height + 2 * margin)
    plain = Image.new("RGBA", size)
    plain.paste(layer, (margin, margin))
    left = (layer.width - model.width) // 2 + bounds[0] + round(off_x * factor)
    top = (layer.height - model.height) // 2 + bounds[1] + round(off_y * factor)
    wheels = [
        (at, row, piece.resize((max(1, round(piece.width * _SMALL)),
                                max(1, round(piece.height * _SMALL))), Image.Resampling.LANCZOS),
         strut)
        for at, row, piece, strut in _wheels(fitted)
    ]
    # Each wheel stands in its sheet's own column: the nose wheel under the nose, the main
    # wheels at the wing's root (under the plane's weight, never bunched at the front).
    columns = [left + at + strut for at, _, _, strut in wheels]
    hangs, winged = [], []
    for index, (x, (_, row, piece, _)) in enumerate(zip(columns, wheels, strict=True)):
        band = max(2, piece.width // 8)
        belly = _belly(layer, x, band)
        if belly is None:
            # A plane with its nose up has no body over the wheel's own column: the wheel hangs
            # from the nearest belly there is, it is never left standing apart from the plane.
            for away in range(band, 3 * piece.width, band):
                near = next((x + side * away for side in (1, -1)
                             if _belly(layer, x + side * away, band) is not None), None)
                if near is not None:
                    x = columns[index] = near
                    belly = _belly(layer, x, band)
                    break
        hangs.append(top + row if belly is None else belly - tuck)
        winged.append(bool(index) and _under_wing(layer, x, piece.width / 2))
    # Every wheel's foot is on one line: the lowest one a wheel reaches from where it hangs. A
    # main wheel under the wing shows below the wing's edge, the rest of it behind the wing.
    tops = [_tyre_top(piece) for _, _, piece, _ in wheels]
    tyres = [piece.height - top for (_, _, piece, _), top in zip(wheels, tops, strict=True)]
    floor = max(
        (hang + (round(_WING_SHOW * tyre) if wing else max(top, round(_DROP * tyre)) + tyre)
         for hang, top, tyre, wing in zip(hangs, tops, tyres, winged, strict=True)),
        default=0,
    )
    page = Image.new("RGBA", size)
    chance = random.Random(zlib.crc32(b"gear"))
    stand = zip(hangs, columns, wheels, tops, tyres, strict=True)
    for index, (hang, x, (_, _, piece, _), top, tyre) in enumerate(stand):
        foot_line = floor
        if down < 1.0:  # folding: the leg shortens and the wheel goes up into the body with it
            shrink = _SMALLEST + (1.0 - _SMALLEST) * down
            foot_line = hang + round(down * (floor - hang))
            piece = piece.resize((max(1, round(piece.width * shrink)),
                                  max(1, round(piece.height * shrink))), Image.Resampling.LANCZOS)
            top = _tyre_top(piece)
            tyre = piece.height - top
        radius = piece.width / 2
        angle = rolled / max(1.0, radius) if rolled else None
        if top >= 0.15 * piece.height:  # the sheet's own strut: stretched down from the belly
            length = foot_line - tyre - hang + 2
            if length < 2:  # the tyre itself reaches up behind the wing: no leg shows
                tyre_only = piece.crop((0, top, piece.width, piece.height))
                if angle is not None:
                    tyre_only = _spun(tyre_only, angle)
                page.alpha_composite(
                    tyre_only, (margin + x - round(radius), margin + foot_line - tyre))
                continue
            shown = _legged(piece, top, length, angle)
            page.alpha_composite(shown, (margin + x - round(radius), margin + hang))
            continue
        # a sheet without a strut cut out: the strut is drawn in crayon
        foot = foot_line - piece.height
        hub = margin + foot + piece.height - radius
        if angle is not None:
            piece = _spun(piece, angle)
        page.alpha_composite(piece, (margin + x - round(radius), margin + foot))
        if hub - radius * 0.4 > margin + hang:
            _leg(page, margin + x, margin + hang, hub, radius, chance, brace=bool(index))
    return Image.alpha_composite(page, plain)
