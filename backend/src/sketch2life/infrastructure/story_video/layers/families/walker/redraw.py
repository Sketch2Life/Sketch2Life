"""The clean redraw of a drawn person or animal: cut from its white, with the parts of the cut.

The design comes from the image model (``infrastructure.gemini.designer``) and is used only when
it is faithful to the child's cut. It is a still picture: the parts found on the cut are laid on
it by the two outlines' boxes, and all motion is drawn by code.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Final

from PIL import Image, ImageChops, ImageDraw, ImageFilter

from sketch2life.infrastructure.story_video.layers.core.parts import PartMask
from sketch2life.infrastructure.story_video.layers.core.redraw_match import (
    design_mask,
    fidelity,
    fidelity_scores,
)

_GAP: Final = 0.006  # of the longer side: a break this wide in the outline is closed
_PAPER: Final = 246  # bare paper is whiter than this; a white coat is drawn a shade under it
_WASH: Final = 190  # every channel above this, and
_TINT: Final = 24  # less than this between them: a pale colourless wash, as good as paper


def living_mask(design: Image.Image) -> Image.Image | None:
    """The mask of a living subject on white. Unlike a vehicle's flat fill, loose crayon strokes
    let the white in through the outline, so narrow breaks are closed before the outside is found.
    """

    found = design_mask(design)
    if found is None:
        return None
    red, green, blue = design.convert("RGB").split()
    low = ImageChops.darker(ImageChops.darker(red, green), blue)
    ink = low.point(lambda value: 255 if value < _PAPER else 0)
    reach = max(3, round(_GAP * max(design.size))) | 1
    framed = Image.new("L", (design.width + 2 * reach, design.height + 2 * reach))
    framed.paste(ink, (reach, reach))
    closed = framed.filter(ImageFilter.MaxFilter(reach)).filter(ImageFilter.MinFilter(reach))
    ImageDraw.floodfill(closed, (0, 0), 128)
    inside = closed.crop((reach, reach, reach + design.width, reach + design.height))
    inside = inside.point(lambda value: 0 if value == 128 else 255)
    near = found.filter(ImageFilter.MaxFilter(reach))  # no stray mark joins the subject
    return ImageChops.lighter(found, ImageChops.darker(inside, near).filter(
        ImageFilter.MinFilter(3)))


def _washless(picture: Image.Image) -> Image.Image:
    """``picture`` with its pale, colourless washes taken for paper."""

    shown = picture.convert("RGB")
    red, green, blue = shown.split()
    low = ImageChops.darker(ImageChops.darker(red, green), blue)
    high = ImageChops.lighter(ImageChops.lighter(red, green), blue)
    pale = low.point(lambda value: 255 if value > _WASH else 0)
    grey = ImageChops.subtract(high, low).point(lambda value: 255 if value < _TINT else 0)
    shown.paste((255, 255, 255), mask=ImageChops.darker(pale, grey))
    return shown


def living_fidelity(reference: Image.Image, design: Image.Image, mask: Image.Image) -> float:
    """The vehicle redraw's measure, on the crayon alone: the cut of a living subject has its
    inner paper made white, while a redraw shades that paper faintly grey. That shade is no
    change of colour, so it counts as paper on both.
    """

    cut = _washless(reference).convert("RGBA")
    cut.putalpha(reference.convert("RGBA").getchannel("A"))
    return fidelity(cut, _washless(design), mask)


def board_fidelity(reference: Image.Image, design: Image.Image, mask: Image.Image) -> float:
    """How well a character board's model keeps its cut: the mean of outline, proportions and
    colours. A board model stands in another pose than the child's (a profile for a figure drawn
    three-quarter, hands empty of what the child held), so one low part is not a reason to
    refuse it, as it is for a redraw of the same pose.
    """

    cut = _washless(reference).convert("RGBA")
    cut.putalpha(reference.convert("RGBA").getchannel("A"))
    scores = fidelity_scores(cut, _washless(design), mask)
    return (scores["silhouette"] + scores["proportions"] + scores["colours"]) / 3


def carried_masks(
    masks: Sequence[PartMask], old: Image.Image, new: Image.Image,
) -> list[PartMask]:
    """The parts of the cut ``old`` laid on the redraw ``new``: the box of the one outline is
    stretched onto the box of the other, and each part stays inside the new outline.
    """

    old_box, new_box = old.getchannel("A").getbbox(), new.getchannel("A").getbbox()
    if old_box is None or new_box is None:
        return []
    size = (new_box[2] - new_box[0], new_box[3] - new_box[1])
    solid = new.getchannel("A")

    def laid(mask: Image.Image) -> Image.Image:
        shown = Image.new("L", new.size)
        shown.paste(mask.convert("L").crop(old_box).resize(size, Image.Resampling.BILINEAR),
                    new_box[:2])
        return ImageChops.darker(shown.point(lambda v: 255 if v >= 128 else 0), solid)

    carried = [
        PartMask(part.concept, laid(part.mask),
                 None if part.hidden is None else laid(part.hidden))
        for part in masks
    ]
    return [part for part in carried if part.mask.getbbox() is not None]


__all__ = ["board_fidelity", "carried_masks", "living_fidelity", "living_mask"]
