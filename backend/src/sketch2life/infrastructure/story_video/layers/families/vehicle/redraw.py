"""The clean redraw of a drawn vehicle: cut from its white background by code.

The design comes from the image model (``infrastructure.gemini.designer``). It is used only when
this cut finds one solid subject on white; otherwise the child's own cut is used as before.
"""

from __future__ import annotations

from PIL import (
    Image,
    ImageDraw,
)

from sketch2life.infrastructure.story_video.layers.core.art import (
    vehicle_subject,
    vehicle_tyres,
)
from sketch2life.infrastructure.story_video.layers.core.cutout import (
    pieces_of,
)
from sketch2life.infrastructure.story_video.layers.core.parts import (
    PartMask,
)
from sketch2life.infrastructure.story_video.layers.core.redraw_match import (
    FAITHFUL,
    _solid,
    design_mask,
    fidelity,
    fidelity_scores,
)


def design_wheels(design: Image.Image, mask: Image.Image) -> list[PartMask] | None:
    """The tyres on a redraw, over the whole picture: found as on a drawing, or else the two
    round pieces that stand apart low under the body. ``None`` without a pair.
    """

    # A bicycle's wheels are thin and wide for its length, unlike a car's.
    found = vehicle_subject(design)
    if found is not None:
        return found[1]
    # A bicycle: thin spoked rings, wide for its length, and a frame that is not dark, so no
    # body holds them together.
    pair = vehicle_tyres(design, widest=.45, eaten=11)
    if pair is not None:
        sample, _dark, tyres = pair
        across, down = design.width / sample.width, design.height / sample.height
        rings = []
        for tyre in sorted(tyres, key=lambda part: part.box[0]):
            left, top, right, bottom = tyre.box
            ring = Image.new("L", design.size)
            ImageDraw.Draw(ring).ellipse(
                (left * across, top * down, right * across, bottom * down), fill=255)
            rings.append(PartMask("wheel", ring))
        return rings
    bounds = mask.getbbox()
    if bounds is None:
        return None
    low = (bounds[1] + bounds[3]) / 2
    round_ones = []
    for part in pieces_of(_solid(mask), 0.0):
        box = part.getbbox()
        if box is None:
            continue
        wide, tall = box[2] - box[0], box[3] - box[1]
        if .75 <= wide / tall <= 1.33 and (box[1] + box[3]) / 2 > low:
            round_ones.append((wide * tall, box))
    if len(round_ones) < 2:
        return None
    wheels = []
    for _area, box in sorted(sorted(round_ones, reverse=True)[:2], key=lambda item: item[1]):
        wheel = Image.new("L", design.size)
        ImageDraw.Draw(wheel).ellipse(box, fill=255)
        wheels.append(PartMask("wheel", wheel))
    return wheels


__all__ = ["FAITHFUL", "design_mask", "design_wheels", "fidelity", "fidelity_scores"]
