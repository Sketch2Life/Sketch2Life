"""One character board in a single Gemini picture, cut into the sheets the pipeline already uses.

The board is four horizontal bands on plain white, top to bottom: the turnaround (five figures),
the states (three figures) and the two rows of the walk cycle (four frames each). Code cuts it by
the empty white rows between the bands, so no fixed coordinates are trusted. When the picture
does not hold exactly four bands, nothing is cut and the caller asks for the sheets one by one.
"""

from __future__ import annotations

import io
from typing import Final

import numpy as np
from PIL import Image

BOARD_ASPECT: Final = "4:3"
_WHITE: Final = 235  # a pixel this light on every channel is paper
_INK: Final = 0.004  # a row with more than this share of ink belongs to a figure
_GAP: Final = 0.012  # an empty run at least this tall (of the picture) divides two bands
_PAD: Final = 0.01  # room kept round a cut, of the picture's height
BANDS: Final = ("turnaround", "states", "motion_top", "motion_bottom")
BANDS_ALL: Final = ("model", "turnaround", "states")
# A living character has no model band: Gemini copies a figure that repeats the child's pose
# stroke for stroke, so the model is cut from the side view of the turnaround instead.
BANDS_LIVING: Final = ("turnaround", "states")
BOARD_ALL_ASPECT: Final = "1:1"
_MADE_FIGURES: Final = {"model": 1, "turnaround": 5, "states": 4}  # figures in each band
# A fifth band, asked only of a person whose story has it bend down: the three poses of bending,
# drawn as whole figures, where code could only tip the whole body over from the hip.
BEND_WORDS: Final = (
    "three figures in one row, in true side view facing left, left to right: standing "
    "upright, arms down; half bent, knees bent, hips back, the near hand reaching down; "
    "crouched low, knees fully bent, the hand near the ground. Both shoes stay flat on the "
    "ground in all three. The three are drawn at the same scale as the walk frames: a bent "
    "figure is lower, never smaller."
)
_BAND_LEAST: Final = 0.45  # of the usual band's height: a shorter one is a piece of a band


def board_words(states: str, walk: str, bend: str = "") -> str:
    """The fixed words of the board for a kind whose states and walk words are given. With
    ``bend`` (``BEND_WORDS``) the same page holds a fifth band: no other call is made for it."""

    if bend:
        return _board_text("five", states, walk + " Band 5: " + bend)
    return _board_text("four", states, walk)


def _board_text(bands: str, states: str, walk: str) -> str:
    return (
        "The picture is a character from a child's drawing. Draw its character board on one "
        "page as exactly " + bands + " horizontal bands, one under the other, with a wide "
        "empty white "
        "space between bands. Band 1: its turnaround, five figures in one row, left to right: "
        "straight from the front; three-quarter front; true side view facing left; three-quarter "
        "rear; straight from behind. Band 2: three figures in one row, left to right: "
        + states + " Band 3: the first four frames of its walk cycle in one row, in true side "
        "view facing left. Band 4: the last four frames of the walk cycle in one row. Walk "
        "frames in order: contact, down, passing, up, then contact with the other leg, down, "
        "passing, up. " + walk + " Inside a band every figure is "
        "centred in an equal cell, all drawn at the same size, feet on the same level, never "
        "touching each other. Every figure keeps the child's own drawing: the same rough "
        "wax-crayon scribbles with white gaps, wobbly outlines, proportions, leg and foot "
        "shapes, face, colours and markings. Keep every uneven stroke, scribble and wobble: do "
        "not tidy, smooth, thin out or neaten it, do not make it cuter, rounder or more "
        "cartoon-like, do not add fur detail or fine lines the child did not draw; a child must "
        "believe they drew every figure themselves. No shading. "
        "Plain pure white background, no text, no labels, no borders, no ground line, no shadow."
    )


def board_all_words(states: str, walk: str = "", *, made: bool = False) -> str:
    """The words of the model board: the model, its turnaround and its states, three bands.

    The walk cycle is not on it: the figures that change pose were redrawn smoother than the
    child's own strokes, and a walk is cut from the model itself or asked of its own sheet.
    ``walk`` is kept for the callers that still pass it. ``made`` words the board for a made
    thing (a boat, a plane): band 3 then holds the four frames of its own motion."""

    what, part, ground = (
        ("a made thing", "part", "") if made else ("a character", "body", ", feet on the same level")
    )
    band_three = (
        "four figures in one row, left to right, in true side view facing left: "
        if made else "two figures in one row, left to right: "
    )
    keep = (
        "Keep the child's own drawing: the same rough wax-crayon strokes with white gaps, the "
        "same wobbly outline, proportions, colours, windows and markings. Keep the uneven, "
        "wobbly look: do not tidy, smooth or neaten it. But do not trace or copy the "
        "picture's strokes: redraw every figure by hand with new strokes, as if the same "
        "child drew it again from memory, so the strokes fall in new places and the outline "
        "wobbles a little differently (about 45% of it differs from the picture and about 55% "
        "stays true to it); a child must believe they drew every figure themselves. Do not "
        "improve or "
        "restyle it and add nothing that is not drawn: no shading, no water, no sky, no "
        "people. "
        if made else
        "Every figure keeps the child's own drawing: the same rough wax-crayon scribbles with "
        "white gaps, wobbly outlines, proportions, leg and foot shapes, face, colours and "
        "markings. Keep the uneven, wobbly look: do not tidy, smooth or neaten it, do not "
        "make it cuter, rounder or more cartoon-like, do not add fur detail or fine lines the "
        "child did not draw. But do not trace or copy the picture's strokes: redraw every "
        "figure by hand with new strokes, as if the same child drew it again from memory, so "
        "the strokes fall in new places and the outline wobbles a little differently "
        "(about 45% of it differs from the picture and about 55% stays true to it); a child "
        "must believe they drew every figure themselves. "
    )
    if not made:
        return (
            "The picture is a character from a child's drawing. Draw its character board on "
            "one page as exactly two horizontal bands, one under the other, with a wide empty "
            "white space between them, the whole page filled evenly, none cut off. Band 1: its "
            "turnaround, five figures in one row, left to right: straight from the front; "
            "three-quarter front; true side view facing left; three-quarter rear; straight "
            "from behind. Band 2: " + band_three + states
            + " Inside a band every figure is centred in an equal cell, all drawn at the same "
            f"size{ground}, never touching each other. All figures on the page share exactly "
            "one crayon style: the same stroke texture, line weight, scribble density and "
            "colour; only the view or pose changes. Draw every figure fresh in that style, so "
            "none looks pasted from the picture and none is cleaner, lighter or smoother than "
            "another. Keep every leg and arm as thick and as solidly filled as the child's own; "
            "never thinner, and add no toes or fingers. Give each a slight natural bend at "
            "the knee or elbow. "
            + keep + f"Fill every {part}, in every view and pose, with the "
            "child's own scribble: the same loose criss-cross strokes, the same direction and "
            "spacing, the same white gaps between them, like the child's colouring of the "
            "first picture; never a smooth blend, gradient or soft shading, and no shadow on "
            "the ground. Number the figures: a small plain digit in black pencil, about one "
            "twentieth of a figure's height, written close under the feet of each figure, "
            "centred below it and clear of it: 1 to 5 under band 1 from left to right, then 6 "
            "and 7 under band 2 from left to right. Plain pure white background, no other text "
            "or labels, no borders, no ground line. Make the picture square, 1:1."
        )
    return (
        f"The picture is {what} from a child's drawing"
        + (" (ignore any paper, creases, shadows, marks or other drawings round it)" if made else "")
        + ". Draw its "
        "character board on one page as exactly three horizontal bands, one under the other, "
        "with a wide empty white space between bands, at least a tenth of the page height. "
        "Band 1: its model, one figure, whole and centred, in true side view facing left, "
        f"standing still in a NEW {'view' if made else 'pose'} of your own (not the "
        f"picture's {'view' if made else 'pose'}: change the {'tilt' if made else 'legs, arms and head'} a little), "
        "drawn fresh with new strokes, never a copy or trace of the picture, "
        f"about twice as {'large' if made else 'tall'} as the figures of the other bands and filling "
"about a third of the page height. The three bands are evenly spaced down the page, "
        "none cut off. Band 2: its turnaround, five figures in one row, left to right: "
        "straight from the front; three-quarter front; true side view facing left; "
        "three-quarter rear; straight from behind. Band 3: " + band_three + states
        + " Inside a band every figure is centred in an equal cell, all drawn at the same "
        f"size{ground}, never touching each other. All figures on the page, band 1 included, "
        "share exactly one crayon style: the same stroke texture, line weight, scribble "
        "density and colour; only the view or pose changes. Draw every figure fresh in that "
        "style, so none looks pasted from the picture and none is cleaner, lighter or smoother "
        "than another. " + keep + f"Fill every {part}, in every view and pose, with the "
        "child's own scribble: the same loose criss-cross strokes, the same direction and "
        "spacing, the same white gaps between them, like the child's colouring of the first "
        "picture; never a smooth blend, gradient or soft shading, and no shadow on the "
        "ground. "
        + (
            "Every figure in every band, the three-quarter, front and rear views included, is "
            "drawn in one and the same thick, wobbly wax-crayon style: heavy uneven strokes with "
            "white gaps, never neat, thin, even or pen-like lines, never a tidy technical "
            "drawing. Number the figures: a small plain digit in black pencil, about one "
            "twentieth of a figure's height, written close under each figure, centred below it "
            "and clear of it: 1 under band 1; 2 to 6 under band 2 from left to right; 7 to 10 "
            "under band 3 from left to right. "
            "The side views in bands 1 and 3 are the ones most likely to come out as a copy "
            "of the picture: do not reproduce the picture's side view; draw them as a fresh "
            "side view seen from a slightly different angle, with every window, wing and "
            "scribble in new places. Plain pure white background, no paper texture, no other text, "
            "no labels, no borders, no ground line."
            if made else
            "Plain pure white background, no text, no labels, no borders, no ground line."
        )
    )


_BICYCLE_SAME: Final = (
    "The wheels, basket, handlebar, saddle and every part stay the same in all four."
)
BICYCLE_STATES: Final = (
    "1) level; 2) its front tipped up a little; 3) level; 4) its back tipped up a little "
    "(riding over a bump). " + _BICYCLE_SAME
)
# The owner's bicycle board, verbatim (Gemini web chat): call 1 draws two bands and numbers the
# figures 1 to 9, call 2 (an edit of that picture) redraws 3 and 6 to 9. Two paid calls at most.
BICYCLE_BOARD_WORDS: Final = (
    "The picture is a made thing from a child's drawing, used only as a reference. Draw its "
    "character board on one page as exactly two horizontal bands, one under the other, with "
    "a wide empty white space between bands, at least a tenth of the page height. The two "
    "bands are evenly spaced down the page, none cut off. Band 1: its turnaround, five "
    "figures in one row, left to right: straight from the front; three-quarter front; true "
    "side view facing left; three-quarter rear; straight from behind. Band 2: four figures "
    "in one row, left to right, in true side view facing left: 1) level; 2) its front tipped "
    "up a little; 3) level; 4) its back tipped up a little (riding over a bump). The wheels, "
    "basket, handlebar, saddle and every part stay the same in all four. Inside a band every "
    "figure is centred in an equal cell, all drawn at the same size, never touching each "
    "other. All figures on the page, in both bands, share exactly one crayon style: thick "
    "wobbly wax-crayon outlines, rough criss-cross scribble fill with white gaps, the same "
    "stroke texture, line weight, scribble density and colour; only the view or pose "
    "changes. No figure may be neat, thin, pen-like or smooth: the front, rear and "
    "three-quarter views in band 1 must be as rough and thick as the others. Draw every "
    "figure fresh in that style, so none looks pasted from the picture and none is cleaner, "
    "lighter or smoother than another. Keep the child's own colours, basket, wheel spokes "
    "and markings, and the uneven, wobbly look: do not tidy, smooth or neaten it. But do not "
    "trace or copy the picture's strokes: redraw every figure by hand with new strokes, as "
    "if the same child drew it again from memory, so the strokes fall in new places, the "
    "outline wobbles differently and the proportions shift (about 45% of it differs from the "
    "picture and about 55% stays true to it); a child must believe they drew every figure "
    "themselves. Do not improve or restyle it and add nothing that is not drawn: no shading, "
    "no grass, no sun, no sky, no rider, no people. Never a smooth blend, gradient or soft "
    "shading, and no shadow on the ground. Number the figures: a small plain digit in black "
    "pencil, about one twentieth of a figure's height, written close under each figure, "
    "centred below it and clear of it: 1 to 5 under band 1 from left to right, then 6 to 9 "
    "under band 2 from left to right. Plain pure white background, no other text, no labels, "
    "no borders, no ground line. Make the picture square, 1:1."
)
# Call 2: an edit of the numbered board that redraws the figures that are still a copy.
BICYCLE_REDRAW_WORDS: Final = (
    "Keep figures 1, 2, 4 and 5 exactly as they are, same places, same numbers. Redraw "
    "figures 3, 6, 7, 8 and 9 from scratch: they are too close to a copy of the child's "
    "picture. In true side view facing left, give the bicycle a clearly different frame: "
    "shorter, with a lower top tube, slightly smaller wheels, a differently curved "
    "handlebar, a basket with a different grid, a different saddle shape, the pedal and "
    "crank in a new position, spokes in new places. Same rough thick wax-crayon style and "
    "colours as figures 1, 2, 4 and 5. Figure 3 is that new bicycle in true side view. "
    "Figures 6 to 9 are that same new bicycle in four clearly different poses: 6 level on "
    "the ground; 7 front wheel lifted high off the ground (a wheelie); 8 level with the "
    "pedal at the top; 9 rear wheel lifted high off the ground, nose down. Keep the numbers "
    "1 to 9 under the figures. Plain pure white background, square 1:1."
)


def _bands(pixels: np.ndarray, want: int | None = None) -> list[tuple[int, int]]:
    """The ink bands, one under the other. With ``want``, a narrower gap is tried when the
    picture's bands run closer together than the prompt asked, until exactly ``want`` show."""

    found = _bands_at(pixels, _GAP)
    if want is None or len(found) == want:
        return found
    for gap in (0.009, 0.007, 0.005, 0.004, 0.003):
        narrower = _bands_at(pixels, gap)
        if len(narrower) == want:
            return narrower
    return found


def _bands_at(pixels: np.ndarray, gap: float) -> list[tuple[int, int]]:
    ink = (pixels[..., :3].min(axis=2) < _WHITE) & (
        pixels[..., 3] > 40 if pixels.shape[2] == 4 else True)
    rows = ink.mean(axis=1) > _INK
    height = len(rows)
    least = max(2, round(gap * height))
    found: list[tuple[int, int]] = []
    start: int | None = None
    quiet = 0
    for y in range(height):
        if rows[y]:
            if start is None:
                start = y
            quiet = 0
        elif start is not None:
            quiet += 1
            if quiet >= least:
                found.append((start, y - quiet + 1))
                start, quiet = None, 0
    if start is not None:
        found.append((start, height - quiet))
    return [b for b in found if b[1] - b[0] >= 0.04 * height]


def split_all(board_png: bytes, *, made: bool = False) -> dict[str, bytes] | None:
    """The sheets cut from a board, or ``None`` when it does not hold the bands asked.

    A made thing has three bands (``model`` padded to a square, ``turnaround``, ``states``).
    A living character has two (``turnaround``, ``states``): its ``model`` is the side view
    cut from the turnaround, a view the picture never showed and so always drawn fresh."""

    names = BANDS_ALL if made else BANDS_LIVING
    picture = Image.open(io.BytesIO(board_png))
    picture.load()
    bands = _bands(np.asarray(picture.convert("RGBA")), len(names))
    if len(bands) != len(names):
        return None
    pad = round(_PAD * picture.height)
    rgb = picture.convert("RGB")
    sheets: dict[str, bytes] = {}
    for name, (top, bottom) in zip(names, bands):
        crop = rgb.crop((0, max(0, top - pad), picture.width, min(picture.height, bottom + pad)))
        if made:  # the digits written under the figures are no part of a sheet
            crop = _erase_numbers(crop, _MADE_FIGURES[name])
        if name == "model":
            side = max(crop.size)
            square = Image.new("RGB", (side, side), "white")
            square.paste(crop, ((side - crop.width) // 2, (side - crop.height) // 2))
            crop = square
        out = io.BytesIO()
        crop.save(out, format="PNG")
        sheets[name] = out.getvalue()
    if not made:
        turnaround = _erase_numbers(Image.open(io.BytesIO(sheets["turnaround"])), 5)
        sheets["model"] = _side_view(turnaround)
        sheets["states"] = _three_states(
            turnaround, _erase_numbers(Image.open(io.BytesIO(sheets["states"])), 2))
        out = io.BytesIO()
        turnaround.save(out, format="PNG")
        sheets["turnaround"] = out.getvalue()
    return sheets


BANDS_BICYCLE: Final = ("turnaround", "states")  # figures 1 to 5, then 6 to 9
# The owner's fish board, verbatim (Gemini web chat), a swimmer's own words, not the animal
# template: call 1 draws two numbered bands (five views, then two poses, figures 1 to 7).
FISH_BOARD_WORDS: Final = (
    "The picture is a character from a child's drawing. Draw its character board on one page "
    "as exactly two horizontal bands, one under the other, with a wide empty white space "
    "between them, the whole page filled evenly, none cut off. Band 1: its turnaround, five "
    "figures in one row, left to right: straight from the front; three-quarter front; true "
    "side view facing left; three-quarter rear; straight from behind. Band 2: two figures in "
    "one row, left to right: 1) mouth wide open and fins spread wide; 2) tail fin swept "
    "strongly to one side as if turning. Both in true side view facing left, drawn at exactly"
    " the same size, the same simple wobbly crayon style and the same plain body as the side "
    "view in figure 3 (not bigger, not more detailed, not more realistic, no extra fine lines"
    " or scales the child did not draw): body AND head both in true profile (one eye "
    "showing), never a face turned toward the viewer. Inside a band every figure is centred "
    "in an equal cell, all drawn at the same size, centred on the same level, never touching "
    "each other. All figures on the page share exactly one crayon style: the same stroke "
    "texture, line weight, scribble density and colour; only the view or pose changes. Draw "
    "every figure fresh in that style, so none looks pasted from the picture and none is "
    "cleaner, lighter or smoother than another. Keep every fin and the tail as thick and as "
    "solidly filled as the child's own; never thinner. In every view the fish keeps the "
    "child's own plain dot eye and friendly smiling mouth: always smiling, never a frown, "
    "never a sad, worried or scary face, never big round cartoon eyes. Straight from the "
    "front: both dot eyes and the smile, the body an upright round oval, the two side fins "
    "out to the sides, the dorsal fin on top. Three-quarter front: the head turned toward us,"
    " still smiling. Three-quarter rear: seen from behind and a little to the side, mostly "
    "the tail fin and the back of the body, no face showing. Straight from behind: the tail "
    "fin spread wide in the middle with the narrow body in front of it and the side fins out "
    "to the sides, never a view from above. Every figure keeps the child's own drawing: the "
    "same rough wax-crayon scribbles with white gaps, wobbly outlines, proportions, fin and "
    "tail shapes, face, colours and markings. Keep the uneven, wobbly look: do not tidy, "
    "smooth or neaten it, do not make it cuter, rounder or more cartoon-like, do not add fur "
    "detail or fine lines the child did not draw. But do not trace or copy the picture's "
    "strokes: redraw every figure by hand with new strokes, as if the same child drew it "
    "again from memory, so the strokes fall in new places and the outline wobbles a little "
    "differently (about 45% of it differs from the picture and about 55% stays true to it); a"
    " child must believe they drew every figure themselves. Fill every body, in every view "
    "and pose, with the child's own scribble: the same loose criss-cross strokes, the same "
    "direction and spacing, the same white gaps between them, like the child's colouring of "
    "the first picture; never a smooth blend, gradient or soft shading, and no shadow on the "
    "ground. Number the figures: a small plain digit in black pencil, about one twentieth of "
    "a figure's height, written close under each figure, centred below it and clear of it: 1 "
    "to 5 under band 1 from left to right, then 6 and 7 under band 2 from left to right. "
    "Plain pure white background, no other text or labels, no borders, no ground line. Make "
    "the picture square, 1:1."
)
# Call 2: an edit of that board that redraws figure 3 only. Two paid calls at most.
FISH_REDRAW_WORDS: Final = (
    "Keep figures 1, 2, 4, 5, 6 and 7 exactly as they are, same places, same numbers. Redraw "
    "figure 3 from scratch: it is too close to a copy of the child's picture, much denser and"
    " darker than the other figures, and its eye and smile cannot be seen. In true side view "
    "facing left, give the fish the same plain build, the same light wobbly crayon strokes, "
    "the same scribble density and the same scale arcs as figures 2 and 4: a round body, one "
    "clear dot eye, a clear friendly smile, one gill line, and the dorsal fin, tail fin and "
    "side fin all clearly visible. Same size and same place as before, keep the number 3. "
    "Plain pure white background, square 1:1."
)

_BICYCLE_FIGURES: Final = {"turnaround": 5, "states": 4}


def split_bicycle(board_png: bytes) -> dict[str, bytes] | None:
    """The sheets cut from the owner's two-band bicycle board, or ``None`` when it does not hold
    the two bands. ``turnaround`` is band 1 (five figures), ``states`` band 2 (four figures in
    four poses), ``model`` the true side view (figure 3 of band 1) trimmed and padded square.
    The digits written under the figures are erased from every sheet."""

    picture = Image.open(io.BytesIO(board_png))
    picture.load()
    bands = _bands(np.asarray(picture.convert("RGBA")), len(BANDS_BICYCLE))
    if len(bands) != len(BANDS_BICYCLE):
        return None
    pad = round(_PAD * picture.height)
    rgb = picture.convert("RGB")
    crops: dict[str, Image.Image] = {}
    for name, (top, bottom) in zip(BANDS_BICYCLE, bands, strict=True):
        crop = rgb.crop((0, max(0, top - pad), picture.width, min(picture.height, bottom + pad)))
        crops[name] = _erase_numbers(crop, _BICYCLE_FIGURES[name])
    sheets = {"model": _side_view(crops["turnaround"])}
    for name, crop in crops.items():
        out = io.BytesIO()
        crop.save(out, format="PNG")
        sheets[name] = out.getvalue()
    return sheets


def _number_row(gray: np.ndarray) -> int | None:
    """The first row of the small number written under a figure (``gray`` is the per-pixel
    darkest channel of the figure's cell), or ``None``. The number is ink below a clear empty
    gap and much shorter than the figure; faint paper specks do not count as ink."""

    strong = (gray < _WHITE - 45).sum(axis=1) > 1
    rows = np.flatnonzero(strong)
    if len(rows) < 2:
        return None
    top, bottom = int(rows[0]), int(rows[-1])
    height = bottom - top + 1
    gap = max(3, round(height * 0.01))
    last = bottom
    for y in rows[::-1][1:]:
        if last - y > gap:
            return last if (bottom - last) < 0.2 * height else None
        last = int(y)
    return None


def _without_number(ink: np.ndarray) -> np.ndarray:
    """``ink`` (a figure's cell) with the small number under the figure removed."""

    cut = _number_row(np.where(ink, 0, 255))
    if cut is None:
        return ink
    kept = ink.copy()
    kept[cut:, :] = False
    return kept


def _erase_numbers(band: Image.Image, count: int) -> Image.Image:
    """``band`` with the number under each of its ``count`` figures painted out."""

    pixels = np.asarray(band.convert("RGB")).copy()
    for left, right in _spans(band, count):
        cell = pixels[:, left:right]
        cut = _number_row(cell.min(axis=2))
        if cut is not None:
            cell[cut:, :] = 255
    return Image.fromarray(pixels)


def _figures(row: Image.Image, count: int) -> list[Image.Image]:
    """The ``count`` figures of a row, each trimmed to its ink on a pure white ground."""

    row = row.convert("RGB")
    out = []
    for left, right in _spans(row, count):
        crop = row.crop((left, 0, right, row.height))
        pixels = np.asarray(crop)
        ink = _without_number(pixels.min(axis=2) < _WHITE)
        rows, cols = np.where(ink)
        pixels = np.where(ink[..., None], pixels, 255).astype(np.uint8)
        crop = Image.fromarray(pixels)
        if len(rows):
            crop = crop.crop((cols.min(), rows.min(), cols.max() + 1, rows.max() + 1))
        out.append(crop)
    return out


def _three_states(turnaround: Image.Image, band: Image.Image) -> bytes:
    """The states row of three figures: the standing side view (third turnaround figure, so
    it is not drawn twice) and the two poses of the board's second band, feet on one line."""

    stand = _figures(turnaround, 5)[2]
    figures = [stand, *_figures(band, 2)]
    cell = round(max(f.width for f in figures) * 1.15)
    height = round(max(f.height for f in figures) * 1.2)
    sheet = Image.new("RGB", (cell * 3, height), "white")
    for i, fig in enumerate(figures):
        sheet.paste(fig, (i * cell + (cell - fig.width) // 2, height - fig.height - height // 12))
    out = io.BytesIO()
    sheet.save(out, format="PNG")
    return out.getvalue()


def _spans(row: Image.Image, count: int) -> list[tuple[int, int]]:
    """Left and right edge of each of ``count`` figures in a row. The figures are not always on
    equal cells and may nearly touch (a trunk, a tail), so each cut is the emptiest column near
    the equal-cell boundary."""

    ink = (np.asarray(row.convert("RGB")).min(axis=2) < _WHITE).sum(axis=0)
    cell = row.width / count
    reach = round(cell * 0.3)
    cuts = [0]
    for i in range(1, count):
        mid = round(i * cell)
        lo, hi = max(cuts[-1] + 1, mid - reach), min(row.width - 1, mid + reach)
        window = ink[lo:hi + 1]
        best = np.flatnonzero(window == window.min())
        cuts.append(int(lo + best[len(best) // 2]))
    cuts.append(row.width)
    return [(cuts[i], cuts[i + 1]) for i in range(count)]


def _figure_span(row: Image.Image, index: int, count: int = 5) -> tuple[int, int]:
    return _spans(row, count)[index]


def figure_png(sheet_png: bytes, index: int, count: int, *, margin: float = 0.12) -> bytes:
    """Figure ``index`` of a one-row sheet of ``count`` figures, its number rubbed out, trimmed
    to its ink and set on a white page with ``margin`` of room round it: the picture the next
    board is drawn from."""

    row = _erase_numbers(Image.open(io.BytesIO(sheet_png)), count)
    figure = _figures(row, count)[index]
    room = round(margin * max(figure.size))
    page = Image.new("RGB", (figure.width + 2 * room, figure.height + 2 * room), "white")
    page.paste(figure, (room, room))
    out = io.BytesIO()
    page.save(out, format="PNG")
    return out.getvalue()


def split_side(board_png: bytes) -> dict[str, bytes] | None:
    """The two bands of a side-view board: ``model``, the one figure of band 1 padded to a
    square, and ``smoke``, the two figures of band 2 on one sheet (1 x 2), numbers rubbed out.
    ``None`` when the picture does not hold exactly two bands."""

    picture = Image.open(io.BytesIO(board_png))
    picture.load()
    bands = _bands(np.asarray(picture.convert("RGBA")), 2)
    if len(bands) != 2:
        return None
    pad = round(_PAD * picture.height)
    rgb = picture.convert("RGB")
    rows = [
        _erase_numbers(
            rgb.crop((0, max(0, top - pad), picture.width, min(picture.height, bottom + pad))),
            count)
        for (top, bottom), count in zip(bands, (1, 2), strict=True)
    ]
    single = _figures(rows[0], 1)[0]
    margin = round(_PAD * max(single.size) * 4)
    side = max(single.size) + 2 * margin
    square = Image.new("RGB", (side, side), "white")
    square.paste(single, ((side - single.width) // 2, (side - single.height) // 2))
    if side < 512:
        square = square.resize((512, 512), Image.LANCZOS)
    pair = _figures(rows[1], 2)
    cell = round(max(f.width for f in pair) * 1.15)
    height = round(max(f.height for f in pair) * 1.2)
    sheet = Image.new("RGB", (cell * 2, height), "white")
    for i, fig in enumerate(pair):
        sheet.paste(fig, (i * cell + (cell - fig.width) // 2, height - fig.height - height // 12))
    found: dict[str, bytes] = {}
    for name, image in (("model", square), ("smoke", sheet)):
        out = io.BytesIO()
        image.save(out, format="PNG")
        found[name] = out.getvalue()
    return found


def _side_view(turnaround: Image.Image) -> bytes:
    """The third of the five turnaround figures (true side view), trimmed and padded square."""

    left, right = _figure_span(turnaround, 2)
    crop = turnaround.crop((left, 0, right, turnaround.height))
    ink = _without_number(np.asarray(crop).min(axis=2) < _WHITE)
    rows, cols = np.where(ink)
    if len(rows):
        crop = crop.crop((cols.min(), rows.min(), cols.max() + 1, rows.max() + 1))
    margin = round(_PAD * max(crop.size) * 4)
    side = max(crop.size) + 2 * margin
    square = Image.new("RGB", (side, side), "white")
    square.paste(crop, ((side - crop.width) // 2, (side - crop.height) // 2))
    if side < 512:  # a small cell is enlarged so later calls get a usable reference
        square = square.resize((512, 512), Image.LANCZOS)
    out = io.BytesIO()
    square.save(out, format="PNG")
    return out.getvalue()


def split(board_png: bytes, *, bend: bool = False) -> dict[str, bytes] | None:
    """The ``turnaround``, ``states`` and ``motion`` sheets cut from ``board_png``, or ``None``
    when the picture does not hold exactly the four bands. With ``bend`` the board was asked
    for a fifth band: it is cut as the ``bend`` sheet when it is there, and a board of four
    bands is still a whole board (the bending is then done by code)."""

    picture = Image.open(io.BytesIO(board_png))
    picture.load()
    pixels = np.asarray(picture.convert("RGBA"))
    if bend:
        five = _bands(pixels, len(BANDS) + 1)
        tall = sorted(bottom - top for top, bottom in five)
        if len(five) == len(BANDS) + 1 and tall[0] >= _BAND_LEAST * tall[len(tall) // 2]:
            sheets = split_bands(picture, five[: len(BANDS)])
            sheets["bend"] = _band_png(picture, five[-1])
            return sheets
    bands = _bands(pixels, len(BANDS))
    if len(bands) != len(BANDS):
        return None
    return split_bands(picture, bands)


def _band_png(picture: Image.Image, band: tuple[int, int]) -> bytes:
    pad = round(_PAD * picture.height)
    crop = picture.convert("RGB").crop(
        (0, max(0, band[0] - pad), picture.width, min(picture.height, band[1] + pad)))
    out = io.BytesIO()
    crop.save(out, format="PNG")
    return out.getvalue()


def split_bands(picture: Image.Image, bands: list[tuple[int, int]]) -> dict[str, bytes]:
    """Cut four bands into the turnaround, states and motion sheets."""

    cuts = {
        "turnaround": bands[0],
        "states": bands[1],
        "motion": (bands[2][0], bands[3][1]),  # both rows, as the 2 x 4 grid they were
    }
    return {name: _band_png(picture, band) for name, band in cuts.items()}


_TRACED: Final = 0.52  # a figure this alike to the child's cut, pixel for pixel, is a trace


def _ink_grid(image: Image.Image, size: int = 128) -> np.ndarray | None:
    """``image`` trimmed to its ink, squeezed to ``size`` squares, as zero-mean unit-variance ink."""

    rgb = image.convert("RGB")
    ink = np.asarray(rgb).min(axis=2) < 200
    rows, cols = np.where(ink)
    if not len(rows):
        return None
    crop = rgb.convert("L").crop((cols.min(), rows.min(), cols.max() + 1, rows.max() + 1))
    grid = 255.0 - np.asarray(crop.resize((size, size), Image.BILINEAR), dtype=float)
    return (grid - grid.mean()) / (grid.std() + 1e-6)


def traced_figures(board_png: bytes, child_png: bytes, *, count: tuple[int, ...] = (5, 2)) -> list[int]:
    """Numbers (1 to 7, left to right, band by band) of the board's figures that still carry the
    child's own strokes: drawn over the cut itself rather than fresh. Gemini draws such a figure
    when its pose matches the child's, so the caller asks the board again."""

    child = _ink_grid(Image.open(io.BytesIO(child_png)))
    board = Image.open(io.BytesIO(board_png)).convert("RGB")
    bands = _bands(np.asarray(board.convert("RGBA")), len(count))
    if child is None or len(bands) != len(count):
        return []
    found: list[int] = []
    number = 0
    for (top, bottom), figures in zip(bands, count):
        band = _erase_numbers(board.crop((0, top, board.width, bottom)), figures)
        for figure in _figures(band, figures):
            number += 1
            grid = _ink_grid(figure)
            if grid is not None and max(
                (child * side).mean() for side in (grid, grid[:, ::-1])
            ) > _TRACED:
                found.append(number)
    return found
