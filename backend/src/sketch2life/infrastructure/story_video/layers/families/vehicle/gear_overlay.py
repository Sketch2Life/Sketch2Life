"""A plane's wheels and struts, cut out of the gear figure and laid under the plane's own body.

The body is never swapped for the figure's: two different drawings of one plane faded into each
other show a ghost. The body stays the plane's own picture and only the gear changes: it is down
on the runway and draws up into the body, behind it, as the plane climbs.
"""

from __future__ import annotations

import math
from typing import Final

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

_DARK: Final = 110  # a wheel's tyre is darker than this
_GREY: Final = 215  # a strut is a grey darker than this ...
_PALE: Final = 0.10  # ... and hardly coloured: the plane's crayon is a saturated blue
_REACH: Final = 1.1  # of a wheel's width: how far above it a strut is looked for
_SIDE: Final = 0.25  # of a wheel's width: kept beside it
_TUCK: Final = 0.02  # of the plane's width: the struts reach this far into the body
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


def _belly(layer: Image.Image, x: float, band: int) -> int | None:
    """The lowest row of the plane's own body over column ``x`` (in the layer's pixels)."""

    alpha = np.asarray(layer.getchannel("A"))[:, max(0, round(x) - band):round(x) + band + 1]
    rows = np.flatnonzero((alpha > 60).any(1))
    return int(rows.max()) if rows.size else None


def with_gear(
    layer: Image.Image, model: Image.Image, figure: Image.Image, ground: float,
    rolled: float = 0.0,
) -> Image.Image:
    """The plane's pose with its gear: ``ground`` 1 is down on the runway, 0 drawn up and gone.

    Each wheel hangs from the plane's own belly where it stands (a strut is drawn between them),
    and all rest on one line, so the wheels never float off a body of another shape than the
    figure's."""

    if ground <= 0:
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
    ground = min(ground, 1.0)
    tuck = round(_TUCK * width)
    margin = 2 * fitted.height + tuck
    size = (layer.width + 2 * margin, layer.height + 2 * margin)
    plain = Image.new("RGBA", size)
    plain.paste(layer, (margin, margin))
    left = (layer.width - model.width) // 2 + bounds[0] + round(off_x * factor)
    top = (layer.height - model.height) // 2 + bounds[1] + round(off_y * factor)
    wheels = _wheels(fitted)
    hangs = []
    for at, row, piece, strut in wheels:
        belly = _belly(layer, left + at + strut, max(2, piece.width // 8))
        hangs.append(top + row if belly is None else belly - tuck)
    # A wing hangs lower than the belly: its wheel is tucked up into the wing, not given a leg as
    # long as the wing is deep.
    if hangs:
        cap = min(hangs) + round(0.5 * max(piece.height for _, _, piece, _ in wheels))
        hangs = [min(hang, cap) for hang in hangs]
    # Every wheel's foot is on one line: the lowest one a wheel reaches from its belly.
    floor = max((hang + piece.height for hang, (_, _, piece, _) in zip(hangs, wheels,
                                                                       strict=True)), default=0)
    page = Image.new("RGBA", size)
    ink = ImageDraw.Draw(page)
    for hang, (at, _, piece, strut) in zip(hangs, wheels, strict=True):
        foot = floor - piece.height
        post = max(2, round(0.09 * piece.width))
        centre = margin + left + at + strut
        reach = foot + round(0.3 * piece.height)
        if reach > hang:  # the strut that carries it from the belly down to the wheel
            ink.rectangle((centre - post, margin + hang, centre + post, margin + reach),
                          fill=(120, 124, 134, 255), outline=(50, 60, 90, 255))
        if rolled:
            piece = _spun(piece, rolled / max(1.0, piece.width / 2))
        page.alpha_composite(piece, (margin + left + at, margin + foot))
    up = round((1.0 - ground) * (floor - min(hangs, default=0) + tuck))
    if up:
        page = ImageChops.offset(page, 0, -up)
    fade = min(1.0, ground / 0.7)
    if fade < 1.0:
        page.putalpha(page.getchannel("A").point(lambda value: round(value * fade)))
    return Image.alpha_composite(page, plain)
