"""The drawn arm poses put on their feet, each with the hands it is drawn with.

A designer asked for six standing poses may draw them mid-step. They are put right from the same
person's own sheets, never from fixed places: the legs come from its standing side view, found by
laying the two bodies over each other. The arm that hangs beside a raised one stays as it is drawn
(a person has two), and a pose drawn with both hands up gets no third from those legs: the hanging
hand is told by the colour of the face. A sheet whose body is not the same drawing is left as it
is (the caller then refuses it as before).
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Final

import numpy as np
from PIL import Image, ImageFilter

_INK: Final = 96  # alpha of a drawn pixel
_SAME_BODY: Final = 0.85  # of both bodies laid over each other: less is another drawing
_UPPER: Final = 0.55  # of the height: the rows two stances of one drawing share
_SCALES: Final = (0.88, 1.13, 0.01)  # how much smaller or bigger the standing one is drawn
_ACROSS: Final = 0.1  # of the height: how far to a side it is looked for
_EDGES: Final = 0.02  # of the height: both edges together differ by less where bodies still agree
_JOIN: Final = 0.008  # of the height: ... and by less than this where they are joined best
_LOWEST_CUT: Final = 0.9  # of the height: below this are only shoes
_NECK: Final = (0.25, 0.58)  # of the height: the neck is between these rows
_FACE: Final = (0.65, 0.92)  # of the way down to the neck: the rows of the face under any hat
_HAND: Final = (0.55, 0.84)  # ... and the rows a hand hangs in
_HAND_INK: Final = (0.0008, 0.02)  # of the height squared: how much a hand is
_HAND_WIDE: Final = 0.16  # of the height: a hand is no wider or higher than this
_SKIN: Final = 62.0  # from the colour of the face: this near is skin
_COLOURED: Final = 30.0  # between the channels of a colour: less is paper or lead
_HAS: Final = 0.55  # of the hand's place in skin: this pose has the hand
_AROUND: Final = 5  # pixels: the strokes round a hand go with it


def _solid(figure: Image.Image) -> np.ndarray:
    return np.asarray(figure.getchannel("A")) > _INK


def _grown(mask: np.ndarray, reach: int) -> np.ndarray:
    size = 2 * max(1, reach) + 1
    return np.asarray(Image.fromarray(mask.astype(np.uint8) * 255).filter(
        ImageFilter.MaxFilter(size))) > 0


def _shrunk(mask: np.ndarray, reach: int) -> np.ndarray:
    return ~_grown(~mask, reach)


def _voted(solids: Sequence[np.ndarray]) -> np.ndarray:
    return np.asarray(np.sum(solids, axis=0) > len(solids) // 2)


def _overlaid(body: np.ndarray, standing: Image.Image, scales: Sequence[float],
              acrosses: Sequence[int]) -> tuple[float, float, int]:
    """How well ``standing`` covers the upper part of ``body``, at which scale and place."""

    rows, wide = body.shape
    best = (0.0, 1.0, 0)
    for scale in scales:
        size = (max(1, round(standing.width * scale)), max(1, round(standing.height * scale)))
        solid = _solid(standing.resize(size, Image.Resampling.BILINEAR))[:rows]
        if solid.shape[0] < rows:
            continue
        ink = int(solid.sum()) + int(body.sum())
        for across in acrosses:
            left, right = max(across, 0), min(across + size[0], wide)
            if right <= left:
                continue
            shared = int((body[:, left:right] & solid[:, left - across : right - across]).sum())
            best = max(best, (shared / max(ink - shared, 1), float(scale), int(across)))
    return best


def _fit(body: np.ndarray, standing: Image.Image) -> tuple[float, int, int] | None:
    """How ``standing`` lies on ``body`` with the heads at one height: its scale, how far it is
    moved across, and the row down to which the two are one drawing."""

    high, wide = body.shape
    rows = round(_UPPER * high)
    small = 4  # looked for on small pictures first, then close by on the whole ones
    little = np.asarray(Image.fromarray(body.astype(np.uint8) * 255).resize(
        (max(1, wide // small), max(1, high // small)), Image.Resampling.BOX)) > 127
    reach = round((_ACROSS * high + abs(wide - standing.width)) / small)
    thumb = standing.resize((max(1, standing.width // small), max(1, standing.height // small)))
    _, scale, across = _overlaid(little[: rows // small], thumb, list(np.arange(*_SCALES)),
                                 range(-reach, reach + 1))
    alike, scale, across = _overlaid(
        body[:rows], standing, [scale + step / 200 for step in range(-3, 4)],
        range(small * across - 6, small * across + 7))
    if alike < _SAME_BODY:
        return None
    size = (max(1, round(standing.width * scale)), max(1, round(standing.height * scale)))
    solid = _solid(standing.resize(size, Image.Resampling.BILINEAR))
    # What it holds out before it (a ladle) is no edge of its body.
    around = _grown(body, round(_EDGES * high))
    cut, closest = rows, _EDGES * high
    for row in range(rows, min(round(_LOWEST_CUT * high), solid.shape[0])):
        inside = np.zeros(wide, bool)
        left, right = max(across, 0), min(across + size[0], wide)
        inside[left:right] = solid[row, left - across : right - across]
        one, other = np.flatnonzero(body[row]), np.flatnonzero(inside & around[row]) - across
        if not len(one) or not len(other):
            break
        apart = abs(one[0] - other[0] - across) + abs(one[-1] - other[-1] - across)
        if apart <= max(closest, _JOIN * high):
            cut, closest = row, min(closest, apart)
    return scale, across, cut


def _laid(figures: Sequence[Image.Image], feet: Sequence[float]) -> list[np.ndarray]:
    """The poses on one canvas, their legs and their soles in one place."""

    high = max(figure.height for figure in figures)
    left = max(map(round, feet))
    wide = left + max(figure.width - round(at) for figure, at in zip(figures, feet, strict=True))
    laid = []
    for figure, at in zip(figures, feet, strict=True):
        canvas = Image.new("RGBA", (wide, high))
        canvas.paste(figure, (left - round(at), high - figure.height))
        laid.append(np.asarray(canvas).copy())
    return laid


def _trimmed(picture: np.ndarray) -> Image.Image:
    figure = Image.fromarray(picture, "RGBA")
    return figure.crop(figure.getbbox() or (0, 0, 1, 1))


def _blob(mask: np.ndarray) -> np.ndarray:
    """The biggest piece of ``mask``."""

    left, best = mask.copy(), np.zeros_like(mask)
    while left.any():
        seed = np.zeros_like(left)
        seed.ravel()[int(np.argmax(left))] = True
        while True:
            wider = _grown(seed, 6) & left
            if (wider == seed).all():
                break
            seed = wider
        left &= ~seed
        if seed.sum() > best.sum():
            best = seed
    return best


def _neck(body: np.ndarray) -> int:
    """The row of the neck: between a face and a chest the front of a body, which looks left,
    is set back the most. (How wide a row is does not tell it: hair falls beside it.)"""

    high = body.shape[0]
    first, last = round(_NECK[0] * high), round(_NECK[1] * high)
    front = [int(np.argmax(row)) if row.any() else -1 for row in body[first:last]]
    return int(first + np.argmax(front))


def _skin(picture: np.ndarray, face: np.ndarray) -> np.ndarray:
    apart = np.sqrt(((picture[..., :3].astype(float) - face) ** 2).sum(axis=-1))
    # White cloth in shade is as near to a pale face as its own strokes, but has no colour.
    warm = np.ptp(picture[..., :3].astype(int), axis=-1) > 0.5 * np.ptp(face)
    return np.asarray((picture[..., 3] > _INK) & (apart < _SKIN) & warm)


def _hanging(rest: np.ndarray, body: np.ndarray) -> tuple[np.ndarray, np.ndarray] | None:
    """The hand that hangs at rest and the colour of its skin, or ``None`` (none is seen)."""

    high = body.shape[0]
    neck = _neck(body)
    rows = slice(round(_FACE[0] * neck), round(_FACE[1] * neck))
    # The middle colour of the face, its front half: hair is at the back of a head seen sideways.
    columns = np.flatnonzero(body[rows].any(axis=0))
    if not len(columns):
        return None
    half = slice(int(columns[0]), int(columns[0] + 0.5 * (columns[-1] - columns[0])) + 1)
    drawn = rest[rows, half][body[rows, half]][:, :3].astype(float)
    # A face hatched lightly is half paper: its colour is that of the strokes.
    strokes = drawn[np.ptp(drawn, axis=1) > _COLOURED]
    if len(strokes) < 0.1 * len(drawn):
        return None
    face = np.median(strokes, axis=0)
    seen = _skin(rest, face) & body
    seen[: round(_HAND[0] * high)] = False
    seen[round(_HAND[1] * high):] = False
    hand = _blob(_grown(_shrunk(seen, 1), 1))
    if not _HAND_INK[0] <= hand.sum() / high**2 <= _HAND_INK[1]:
        return None
    ys, xs = np.nonzero(hand)
    if max(np.ptp(ys), np.ptp(xs)) > _HAND_WIDE * high:
        return None  # bare legs, or a dress of the colour of skin: no hand
    return hand, face


def _with_ground(mask: np.ndarray, start: np.ndarray) -> np.ndarray:
    """The part of ``mask`` that hangs together with ``start``."""

    seed = mask & start
    while True:
        wider = _grown(seed, 4) & mask
        if bool((wider == seed).all()):
            return np.asarray(seed)
        seed = wider


def _handless(picture: np.ndarray, hand: np.ndarray, body: np.ndarray) -> np.ndarray:
    """``picture`` with its hanging ``hand`` closed by the clothes just under it."""

    ys, xs = np.nonzero(_grown(hand, 7) & body)
    down = int(ys.max() - ys.min()) + 1
    shown = picture.copy()
    for y, x in zip(ys[::-1], xs[::-1], strict=True):
        if y + down < len(picture) and body[y + down, x]:
            shown[y, x] = shown[y + down, x]
    return shown


def _own_hand(picture: np.ndarray, hand: np.ndarray, face: np.ndarray) -> np.ndarray | None:
    """The hand ``picture`` has hanging where ``hand`` hangs at rest, with the strokes round it,
    or ``None`` when its hands are elsewhere."""

    skin = _skin(picture, face) & _grown(hand, _AROUND)
    if skin.sum() < _HAS * hand.sum():
        return None
    return np.asarray(_grown(skin, _AROUND) & (picture[..., 3] > 0))


def stood_on(laid: Sequence[np.ndarray], standing: Image.Image) -> list[np.ndarray] | None:
    """The poses on the legs of ``standing``, the same person drawn standing in side view, or
    ``None`` when its body is not the same drawing. At rest it is that standing figure. A pose
    keeps the hand it is drawn with hanging at its side, and one drawn without gets none."""

    body = _voted([picture[..., 3] > _INK for picture in laid])
    top = int(np.flatnonzero(body.any(axis=1))[0])
    found = _fit(body[top:], standing)
    if found is None:
        return None
    scale, across, cut = found
    size = (max(1, round(standing.width * scale)), max(1, round(standing.height * scale)))
    # Room at the sides for what the standing one holds out, and down to its soles.
    before = max(0, -across)
    after = max(0, across + size[0] - body.shape[1])
    under = max(0, top + size[1] - body.shape[0])
    room = ((0, under), (before, after))
    drawn = _hanging(laid[0], body)
    body = np.pad(body, room)
    canvas = Image.new("RGBA", body.shape[::-1])
    canvas.paste(standing.convert("RGBA").resize(size, Image.Resampling.LANCZOS),
                 (across + before, top))
    stood = np.asarray(canvas).copy()
    solid = stood[..., 3] > _INK
    line, floor = top + cut, top + size[1]
    soles = np.zeros_like(body)
    soles[floor - max(2, round(0.04 * size[1])):floor] = True
    lower = solid.copy()
    lower[:line] = False
    lower = _grown(_with_ground(lower, soles), 2)  # no ladle that hangs beside the legs
    legs = stood
    trunk = solid & _grown(body, 3)
    hanging = _hanging(stood, trunk)
    if hanging is not None:
        legs = _handless(stood, hanging[0], trunk)
    votes = np.pad(np.sum([picture[..., 3] > _INK for picture in laid], axis=0), room)
    shown = [stood]
    for picture in laid[1:]:
        whole = np.pad(picture, (*room, (0, 0)))
        # A thing in the hand may hang lower than the cut: what this pose alone has stays.
        own = (whole[..., 3] > 0) & ~_grown(votes > len(laid) // 2, 2)
        above = own.copy()
        above[line:] = False
        own = _with_ground(own, above)
        own[:line] = False
        if drawn is not None:  # ... and so does the hand that hangs beside its raised arm
            kept = _own_hand(whole, np.pad(drawn[0], room), drawn[1])
            if kept is not None:
                own |= kept
        held = whole.copy()
        whole[line:] = 0
        whole[line:][lower[line:]] = legs[line:][lower[line:]]
        whole[own] = held[own]
        shown.append(whole)
    return shown


def mended(
    figures: Sequence[Image.Image], feet: Sequence[float],
    standing: Sequence[Image.Image] | None = None,
) -> list[Image.Image] | None:
    """The six poses (their legs at ``feet``) as they are drawn. With ``standing``, side views of
    the same person on its feet, they are put on the legs of the first of these that is the same
    drawing; ``None`` when none of them is."""

    laid = _laid(figures, feet)
    if standing is None:
        return [_trimmed(picture) for picture in laid]
    for figure in standing:
        stood = stood_on(laid, figure)
        if stood is not None:
            return [_trimmed(picture) for picture in stood]
    return None


__all__ = ["mended", "stood_on"]
