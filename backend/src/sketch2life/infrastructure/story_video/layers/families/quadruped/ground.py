"""A legged animal's cut, clear of the ground the child drew under it.

A child draws an animal standing on a line of grass, in another crayon than the animal. The
subject's cut keeps that line, and the line shuts the paper between the legs in, so the animal
would carry a strip of grass and a white sheet between its legs through every place, and its legs
could not be told apart to step. Strokes that lie low, in a colour the animal above them does not
have, and that run under much of its width are the drawn ground: they leave the cut, with the
paper they hold on to and the loose bits that only they joined to the animal. An animal drawn on
ground of its own colour keeps its cut. Nothing is told by which animal it is. Pure code, numpy
and Pillow.
"""

from __future__ import annotations

from typing import Final

import numpy as np
from PIL import Image, ImageChops, ImageFilter

from sketch2life.infrastructure.story_video.layers.core.art import _paper_colour
from sketch2life.infrastructure.story_video.layers.core.cutout import (
    _labelled,
    _measured,
    _painted,
)
from sketch2life.infrastructure.story_video.layers.core.parts import binary

_LOW: Final = 0.7  # of the subject's height: the drawn ground lies below this
_PIGMENT: Final = 40  # between a pixel's channels: a crayon colour, not grey pencil or paper
_INK: Final = 28  # how far from the paper colour a pixel is drawn
_HUES: Final = 24  # hue bins round the colour wheel
_OWN: Final = 0.01  # of the animal's drawn pixels above: a hue rarer than this is not its own
_SPAN: Final = 0.3  # of the subject's width: ground strokes run under at least this much
_HOLD: Final = 0.015  # of the subject's width: paper this near a ground stroke leaves with it
_LOOSE: Final = 0.03  # of the cut: a low piece smaller than this, left alone, is no part
_TINT: Final = 12  # between a pixel's channels: the pale edge of a crayon stroke
_SOLE: Final = 0.12  # of the subject's height: the feet stand in this much at the bottom
_FOOT: Final = 0.25  # of that band: a column drawn this much there holds a foot
_POCKETS_MOST: Final = 0.25  # of the cut: more paper than this between legs is the body
_KEEP_LEAST: Final = 0.6  # a trim that would leave less of the cut than this is not made


def _picture(where: np.ndarray) -> Image.Image:
    return Image.fromarray(np.where(where, 255, 0).astype(np.uint8), "L")


def _strange(hue: np.ndarray, own: np.ndarray, drawn_above: int) -> np.ndarray:
    """Per hue bin, whether the animal above the ground band has next to none of it."""

    count = np.bincount(hue[own], minlength=_HUES).astype(np.float64)
    count = count + np.roll(count, 1) + np.roll(count, -1)  # a crayon's hue spreads a little
    return count < _OWN * drawn_above


def _legs_over(feet: np.ndarray, lines: np.ndarray, grain: int) -> np.ndarray:
    """Where the leg over each foot is: in the columns of a foot, in every row, from the first
    of the animal's own lines to the last. A foot is often drawn wider than its leg; the paper
    over the part of it that juts out lies beside the leg, not in it, so it is no leg.
    """

    over = np.zeros_like(lines)
    edges = np.flatnonzero(np.diff(np.concatenate([[False], feet, [False]]).astype(np.int8)))
    for first, last in zip(edges[::2], edges[1::2], strict=True):
        own = lines[:, first:last]
        over[:, first:last] = (
            np.logical_or.accumulate(own, axis=1)
            & np.logical_or.accumulate(own[:, ::-1], axis=1)[:, ::-1]
        )
    # A row its lines leave thin is as wide as the rows next to it.
    wide = over.copy()
    for shift in range(1, grain + 1):
        wide[shift:] |= over[:-shift]
        wide[:-shift] |= over[shift:]
    return wide


def _pockets(
    kept: np.ndarray, lines: np.ndarray, gone: np.ndarray, box: tuple[int, int, int, int],
) -> np.ndarray:
    """The bare paper between two legs that the drawn ground had shut in.

    It opens down on to where the ground was, and no leg stands in it: the paper inside a leg
    lies between that leg's own lines over its foot and stays (``_legs_over``), also where a
    faint line lets it run into the gap beside it. A find that would take a body's worth of
    the cut is no gap between legs.
    """

    left, top, right, bottom = box
    wide, tall = right - left, bottom - top
    grain = max(3, round(max(wide, tall) / 300) | 1)
    soles = max(top, bottom - round(_SOLE * tall))
    feet = lines[soles:bottom].sum(axis=0) >= _FOOT * (bottom - soles)
    feet = np.convolve(feet, np.ones(2 * grain + 1), "same") > 0
    bare = kept & ~lines
    legs = _legs_over(feet, lines, grain)
    opened = _picture(bare & ~legs).filter(ImageFilter.MinFilter(grain)).filter(
        ImageFilter.MaxFilter(grain)
    )
    seed = _picture(gone).filter(ImageFilter.MaxFilter(2 * grain + 1))
    found = Image.new("L", opened.size)
    for runs in _labelled(opened, corners=False):
        piece = _painted(opened.size, runs)
        if ImageChops.darker(piece, seed).getbbox() is not None:
            found = ImageChops.lighter(found, piece)
    room = _picture(bare & ~legs)
    for _ in range(grain + 2):  # out to the lines around it, over what the opening left out
        found = ImageChops.darker(found.filter(ImageFilter.MaxFilter(3)), room)
    pockets = np.asarray(found) > 0
    if pockets.sum() > _POCKETS_MOST * max(1, int(kept.sum())):
        return np.zeros_like(kept)
    return pockets


def without_drawn_ground(drawing: Image.Image, mask: Image.Image) -> Image.Image:
    """``mask`` (255 on the subject, over ``drawing``) without the ground drawn under the animal
    in a colour that is not the animal's; ``mask`` itself when there is none.
    """

    solid = np.asarray(binary(mask)) > 0
    box = binary(mask).getbbox()
    if box is None:
        return mask
    left, top, right, bottom = box
    wide, tall = right - left, bottom - top
    colours = np.asarray(drawing.convert("RGB")).astype(np.int16)
    paper = np.array(_paper_colour(drawing), dtype=np.int16)
    drawn = solid & (np.abs(colours - paper).max(axis=2) >= _INK)
    spread = colours.max(axis=2) - colours.min(axis=2)
    coloured = drawn & (spread >= _PIGMENT)
    tinted = solid & (spread >= _TINT)
    hue = np.asarray(drawing.convert("HSV").getchannel("H")).astype(np.int32) * _HUES // 256
    low = np.zeros_like(solid)
    low[top + round(_LOW * tall):, :] = True
    above = max(1, int((drawn & ~low).sum()))
    ground = coloured & low & _strange(hue, coloured & ~low, above)[hue]
    if not ground.any():
        return mask
    if np.flatnonzero(ground.any(axis=0)).size < _SPAN * wide:
        return mask
    # A blade's pale edge is the ground's too; the animal's own lines are what is left.
    pale = tinted & low & _strange(hue, tinted & ~low, above)[hue]
    lines = drawn & ~ground & ~pale
    # The paper the ground strokes hold on to (between the blades, under the line) goes with
    # them; the animal's own lines stop it, so the paper inside a leg stays.
    free = _picture(solid & low & ~lines)
    taken = _picture(ground).filter(ImageFilter.MaxFilter(3))
    for _ in range(max(2, round(_HOLD * wide))):
        taken = Image.composite(taken.filter(ImageFilter.MaxFilter(3)), taken, free)
    gone = (np.asarray(Image.composite(taken, Image.new("L", mask.size), free)) > 0) | (pale & low)
    # What only the ground joined to the animal (a smudge of the paper beside a foot).
    rest = _picture(solid & ~gone)
    total = rest.histogram()[255]
    for runs in _labelled(rest):
        part = _measured(runs)
        if part.area < _LOOSE * total and part.box[1] >= top + round(_LOW * tall):
            rest = ImageChops.subtract(rest, _painted(rest.size, runs))
    stands = rest.getbbox()
    if stands is None:
        return mask
    kept = np.asarray(rest) > 0
    rest = _picture(kept & ~_pockets(kept, lines, gone, stands))
    if rest.histogram()[255] < _KEEP_LEAST * int(solid.sum()):
        return mask
    return rest


__all__ = ["without_drawn_ground"]
