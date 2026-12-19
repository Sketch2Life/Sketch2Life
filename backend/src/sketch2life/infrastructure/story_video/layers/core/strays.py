"""A subject's cut keeps nothing else the child drew on the page.

The cut of a photographed drawing takes every mark it can join to the subject: a round mark in a
corner of the page that one crayon stroke joins to it, lines drawn under it, a strip of the table at
the page's edge. Once the part cut holds most of the subject, what holds none of its parts is
told apart by its shape alone, and is left out of the picture: a broad blob that hangs on only by a
thin neck, with the bits that hung on it, and a piece of some size that lies clearly apart. Small
specks and everything that touches a part stay as they are. Nothing is told by what the subject or
the other drawing is. Pure code and Pillow.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Final

from PIL import Image, ImageChops, ImageFilter

from sketch2life.infrastructure.story_video.layers.core.art import SubjectArt
from sketch2life.infrastructure.story_video.layers.core.cutout import _labelled, _painted, pieces_of
from sketch2life.infrastructure.story_video.layers.core.parts import PartMask, binary

_HELD_MOST: Final = 0.6  # of the subject: the parts hold this much, so they tell what it is
_NECK: Final = 0.02  # of the shorter side: a blob held on by a thinner neck is a piece of its own
_BLOB: Final = 0.02  # of the subject: a blob that big that holds no part is something else drawn
_APART: Final = 0.03  # of the shorter side: a piece this far from the subject lies apart from it
_PIECE: Final = 0.003  # of the subject: a piece apart this big is drawn; a smaller one is a speck
_HUNG: Final = 2  # pixels: what touches a dropped blob this closely hung on it


def _count(mask: Image.Image) -> int:
    return mask.histogram()[255]


def _grown(piece: Image.Image, reach: int) -> Image.Image:
    """``piece`` grown by ``reach`` pixels every way, worked out round its own box only."""

    box = piece.getbbox()
    if box is None or reach <= 0:
        return piece
    width, height = piece.size
    area = (
        max(0, box[0] - reach - 1),
        max(0, box[1] - reach - 1),
        min(width, box[2] + reach + 1),
        min(height, box[3] + reach + 1),
    )
    grown = Image.new("L", piece.size)
    grown.paste(piece.crop(area).filter(ImageFilter.MaxFilter(2 * reach + 1)), area[:2])
    return grown


def _touches(one: Image.Image, other: Image.Image) -> bool:
    return ImageChops.darker(one, other).getbbox() is not None


def _strays(alpha: Image.Image, held: Image.Image, total: int) -> Image.Image:
    """The pixels of ``alpha`` that are something else drawn on the page, as a mask."""

    size = alpha.size
    neck = max(3, round(min(size) * _NECK)) | 1
    dropped = Image.new("L", size)
    for runs in _labelled(alpha.filter(ImageFilter.MinFilter(neck))):
        core = _painted(size, runs)
        if _touches(core, held):
            continue
        blob = ImageChops.subtract(ImageChops.darker(_grown(core, neck // 2 + 1), alpha), held)
        if _count(blob) >= _BLOB * total:
            dropped = ImageChops.lighter(dropped, blob)
    rest = ImageChops.subtract(alpha, dropped)
    pieces = [_painted(size, runs) for runs in _labelled(rest)]
    subject = Image.new("L", size)
    for piece in pieces:
        if _touches(piece, held):
            subject = ImageChops.lighter(subject, piece)
    near_dropped = _grown(dropped, _HUNG) if dropped.getbbox() is not None else None
    outline = _grown(subject, _HUNG)
    apart = max(3, round(min(size) * _APART)) | 1
    for piece in pieces:
        if _touches(piece, held):
            continue
        # What touches the subject's own outline is its own drawing, whatever hangs near it.
        hung = (near_dropped is not None and _touches(piece, near_dropped)
                and not _touches(piece, outline))
        lies_apart = _count(piece) >= _PIECE * total and not _touches(_grown(piece, apart), subject)
        if hung or lies_apart:
            dropped = ImageChops.lighter(dropped, piece)
    return dropped


def without_strays(
    art: SubjectArt,
    masks: list[PartMask],
) -> tuple[SubjectArt, list[PartMask]]:
    """``art`` and ``masks`` without what the child drew beside the subject, cropped again to the
    subject. Unchanged (the very same objects) when nothing is left out."""

    if art.whole_card or not masks or art.image.mode != "RGBA":
        return art, masks
    alpha = binary(art.image.getchannel("A"))
    size = alpha.size
    total = _count(alpha)
    held = Image.new("L", size)
    for part in masks:
        if part.mask.size == size:
            held = ImageChops.lighter(held, binary(part.mask))
    held = ImageChops.darker(held, alpha)
    if not total or _count(held) < _HELD_MOST * total:
        return art, masks
    return _trim(art, masks, _strays(alpha, held, total))


def without_flecks(art: SubjectArt, masks: list[PartMask]) -> tuple[SubjectArt, list[PartMask]]:
    """Drop detached flecks so a mark outside the subject cannot set the crop's bounds."""
    if art.whole_card:
        return art, masks
    alpha = art.image.getchannel("A")
    keep = Image.new("L", alpha.size)
    for piece in pieces_of(alpha.point([0] + [255] * 255), _PIECE):
        keep = ImageChops.lighter(keep, piece)
    return _trim(art, masks, ImageChops.invert(keep))


def _trim(
    art: SubjectArt, masks: list[PartMask], dropped: Image.Image,
) -> tuple[SubjectArt, list[PartMask]]:
    alpha = art.image.getchannel("A")
    size = alpha.size
    dropped = ImageChops.darker(dropped, alpha.point([0] + [255] * 255))
    if dropped.getbbox() is None:
        return art, masks
    image = art.image.copy()
    image.putalpha(ImageChops.subtract(image.getchannel("A"), dropped))
    box = image.getchannel("A").getbbox()
    if box is None:
        return art, masks

    def cropped(mask: Image.Image | None) -> Image.Image | None:
        return mask if mask is None or mask.size != size else mask.crop(box)

    kept = [
        replace(part, mask=part.mask.crop(box), hidden=cropped(part.hidden))
        if part.mask.size == size
        else part
        for part in masks
    ]
    return replace(art, image=image.crop(box)), kept


__all__ = ["without_flecks", "without_strays"]
