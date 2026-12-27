"""Legged-walker staging of the layers engine: legs recovered from the outline and a walker that
walks on through a cut.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from PIL import Image, ImageChops

from sketch2life.infrastructure.story_video.layers.core.art import (
    SubjectArt,
)
from sketch2life.infrastructure.story_video.layers.core.cutout import (
    pieces_of,
)
from sketch2life.infrastructure.story_video.layers.core.parts import (
    PartMask,
    binary,
)
from sketch2life.infrastructure.story_video.layers.core.setting import (
    Setting,
)
from sketch2life.infrastructure.story_video.layers.scene.staging_shared import _differ

if TYPE_CHECKING:
    from sketch2life.infrastructure.story_video.layers.scene.engine import LayerAssets


def _four_separate_legs(art: SubjectArt, masks: list[PartMask]) -> list[PartMask] | None:
    """Recover a failed or incomplete cut from four distinct, grounded leg strokes."""

    legs = [part.mask for part in masks if part.concept == "leg"]
    if len(legs) not in (1, 2, 4) or art.whole_card:
        return None
    width, height = art.image.size
    # Trace the silhouette at a bounded resolution so a large photo costs the same as a scan.
    sample = art.image.getchannel("A")
    sample.thumbnail((400, 400), Image.Resampling.LANCZOS)
    solid = binary(sample)
    w, h = solid.size
    hints = [binary(mask.resize(solid.size, Image.Resampling.NEAREST)) for mask in legs]
    hint_areas = [hint.histogram()[255] for hint in hints]
    for level in range(58, 74, 2):
        y = round(h * level / 100)
        pieces = pieces_of(solid.crop((0, y, w, h)), 0.15)
        if len(pieces) != 4:
            continue
        boxes = [box for piece in pieces if (box := piece.getbbox()) is not None]
        if len(boxes) != len(pieces) or any(
            top > 1 or bottom + y < 0.88 * h or right - left > 0.14 * w
            for left, top, right, bottom in boxes
        ):
            continue
        traced = []
        for piece in pieces:
            mask = Image.new("L", solid.size)
            mask.paste(piece, (0, y))
            traced.append(mask)
        areas = [piece.histogram()[255] for piece in traced]
        matched = [
            {
                index for index, piece in enumerate(traced)
                if hint_area and ImageChops.darker(piece, hint).histogram()[255] >= min(
                    0.4 * areas[index], 0.7 * hint_area
                )
            }
            for hint, hint_area in zip(hints, hint_areas, strict=True)
        ]
        if any(not match for match in matched) or len(set().union(*matched)) < 2:
            continue
        recovered = [
            PartMask("leg", mask.resize((width, height), Image.Resampling.NEAREST))
            for mask in traced
        ]
        return [part for part in masks if part.concept != "leg"] + recovered
    return None


def _walks_on(
    one: LayerAssets, other: LayerAssets, here: Setting | None, there: Setting | None,
) -> bool:
    """Whether a four-legged walker goes from one scene to the next in the same place and
    light: it then stays in the picture through the cut.
    """

    if here is None or there is None:
        return False
    rigs = (one.renderer._rig, other.renderer._rig)
    return (
        one.family == other.family == "legs"
        and one.facing in ("left", "right") and one.facing == other.facing
        and all(rig is not None and rig.family == "legs" for rig in rigs)
        and here.stage.place == there.stage.place and here.stage.light == there.stage.light
        and here.painted == there.painted
        and not _differ(here.backdrop.at(0.0), there.backdrop.at(0.0))
    )
