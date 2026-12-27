"""Plant traits of the layer renderer: the ring band a plant's part label keeps beside, and that
label, set at the height of the part and outside the drawn plant."""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

from PIL import Image, ImageDraw

from sketch2life.infrastructure.story_video.layers.core.render_shared import _LABEL_FLOOR, Rect

if TYPE_CHECKING:
    from sketch2life.infrastructure.story_video.layers.scene.renderer import LayerRenderer


def pill_band(
    visible_band: Image.Image | None, grown: float, band_size: tuple[int, int],
    arc: tuple[tuple[float, float, float, float], int], stroke: int, offset: tuple[int, int],
    opaque: Image.Image,
) -> Image.Image:
    """The whole ring round a plant's part, behind the drawing: the label keeps still beside it
    while the drawn arc is still growing."""

    band = visible_band if grown == 1 else None
    if band is None:
        band = Image.new("L", band_size, 0)
        ImageDraw.Draw(band).arc(*arc, 270, fill=255, width=stroke)
        band.paste(0, offset, opaque)
    return band


def _plant_part_pill(
    self: LayerRenderer, draw: ImageDraw.ImageDraw, text: str, ring: Rect, band: Image.Image,
    at: tuple[int, int], silhouette: Image.Image, origin: tuple[int, int],
    visible_band: Image.Image | None,
) -> None:
    selected = self._part_text(text)
    if selected is None:
        return
    box, w, h = self._pill(selected)
    width, height = self.size
    pad = height * 0.022
    margin = self._perch_margin
    ox, oy = origin
    ax, ay = at
    middle_x = (ring[0] + ring[2]) / 2
    middle_y = (ring[1] + ring[3]) / 2
    levels = range(max(margin, ay), min(round(height * _LABEL_FLOOR), ay + band.height))
    for y in sorted(levels, key=lambda row: abs(row - middle_y)):
        ring_row = band.crop((0, y - ay, band.width, y - ay + 1)).getbbox()
        if ring_row is None:
            continue
        top = min(max(y - h / 2, margin), height * _LABEL_FLOOR - h)
        bottom = top + h
        first_row, last_row = math.floor(top), math.ceil(bottom) + 1
        ring_at_label = band.crop((0, first_row - ay, band.width, last_row - ay)).getbbox()
        if ring_at_label is None:
            continue
        plant_at_label = silhouette.crop((
            0, first_row - oy, silhouette.width, last_row - oy,
        )).getbbox()
        plant_at_line = silhouette.crop((0, y - oy, silhouette.width, y - oy + 1)).getbbox()
        left_edge, right_edge = ax + ring_at_label[0], ax + ring_at_label[2]
        if plant_at_label is not None:
            left_edge = min(left_edge, ox + plant_at_label[0])
            right_edge = max(right_edge, ox + plant_at_label[2])
        options = []
        for side, start, end, direction in (
            (2, left_edge - pad, ax + ring_row[0], -1),
            (1, right_edge + pad, ax + ring_row[2] - 1, 1),
        ):
            left = start - w if direction < 0 else start
            if left < margin or left + w > width - margin - bool(margin):
                continue
            if (end - middle_x) * direction <= 0 or not 0 <= end < width:
                continue
            if plant_at_line is not None:
                edge = ox + plant_at_line[0 if direction < 0 else 2]
                if (end - edge) * direction < 0:
                    continue
            options.append((abs(start - end), side, left, start, end))
        if options:
            _, side, left, start, end = min(options)
            if visible_band is not None and visible_band.getpixel((end - ax, y - ay)):
                self._leader(
                    draw, ((start, y), (end, y)), max(1, height // 240), (silhouette, origin),
                )
            self.report.label_spots.append(side)
            self._draw_pill(
                draw, text, selected, (left, top, left + w, bottom), self._font, box, pad,
            )
            return

