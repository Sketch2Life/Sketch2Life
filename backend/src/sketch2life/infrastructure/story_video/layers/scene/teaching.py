"""Teaching a part of the subject: the ring that points the eye at it and its label."""

from __future__ import annotations

import math
from collections.abc import Sequence
from typing import TYPE_CHECKING, Final

from PIL import Image, ImageDraw, ImageFilter

from sketch2life.domain.layer_scene import Event, LayerScene
from sketch2life.infrastructure.story_video.layers.core.bend import Bend, Source
from sketch2life.infrastructure.story_video.layers.core.render_shared import (
    _LABEL_FLOOR,
    _ORANGE,
    _TAUGHT,
    Rect,
    _ease,
    _landmark,
)
from sketch2life.infrastructure.story_video.layers.families.bird.wings import tip_circles
from sketch2life.infrastructure.story_video.layers.families.plant import rendering as renderer_plant

if TYPE_CHECKING:
    from sketch2life.infrastructure.story_video.layers.scene.renderer import LayerRenderer

_PART_LANDMARKS: Final = {
    "body": (0.58, 0.56), "tail": (0.91, 0.40),
    "tai": (0.19, 0.15), "mũi": (0.06, 0.36),
}
_RING_MS: Final = 2_000  # a ring points the eye, then goes
_PART_FLOOR: Final = 0.82


def _explain(
    self: LayerRenderer,
    draw: ImageDraw.ImageDraw,
    scene: LayerScene,
    event: Event,
    ms: float,
    shown: Rect,
    corner: tuple[int, int],
    bent: Sequence[tuple[Bend, Source]],
    silhouette: Image.Image,
    origin: tuple[int, int],
) -> None:
    mask = self._wing_part(event)
    if mask is not None and self._wings is not None:
        lobes = self._counted_lobes(event)
        if lobes is not None:
            self._count_lobes(draw, event, ms, lobes, shown, silhouette, origin)
            return
        part = self._projected_part(mask, silhouette)
        bounds = part.getbbox()
        if bounds:
            left, top, right, bottom = bounds
            ox, oy = origin
            pad = max(2, self.size[1] // 120)
            circles = tip_circles(mask, self._subject, part, origin, self.size)
            if ms - event.start_ms < _RING_MS:
                area = (left - pad, top - pad, right + pad, bottom + pad)
                band = part.crop(area).filter(ImageFilter.MaxFilter(2 * pad + 1))
                band.paste(0, mask=silhouette.crop(area).point(lambda v: 255 if v else 0))
                draw.bitmap((ox + area[0], oy + area[1]), band, fill=_ORANGE)
                elapsed = ms - event.start_ms
                sweep = 360 * _ease(elapsed / min(420, (event.end_ms - event.start_ms) / 2))
                for x, y, right_edge, base in circles:
                    size = right_edge - x + 1
                    arc = Image.new("L", (size * 3, size * 3))
                    ImageDraw.Draw(arc).arc(
                        (0, 0, arc.width - 1, arc.height - 1), -90, sweep - 90,
                        fill=255, width=3 * pad,
                    )
                    arc = arc.resize((size, size), Image.Resampling.LANCZOS)
                    ink = silhouette.crop((x - ox, y - oy, right_edge + 1 - ox, base + 1 - oy))
                    arc.paste(0, mask=ink.point(lambda v: 255 if v else 0))
                    draw.bitmap((x, y), arc, fill=_ORANGE)
                self.report.rings += 1
            if _landmark(event.label) == "wing":
                point = (ox + right, oy + (top + bottom) / 2)
            else:
                point = (ox + (left + right) / 2, oy + top)
            self._label_landmark(
                draw, event.label, 0, point, silhouette, origin, subject=shown,
                reserved=circles,
            )
            return
    sources = [self._part_source(box, event.label, bent) for box in event.boxes]
    if (
        self._bird and event.template == "part"
        and _landmark(event.label) == "leg" and event.boxes
    ):
        feet = tuple(
            self._foot_point(box, corner, source)
            for box, source in zip(event.boxes, sources, strict=True)
        )
        middle = (sum(x for x, _ in feet) / len(feet), min(y for _, y in feet) - 4)
        self._label_landmark(
            draw, event.label, 0, middle, silhouette, origin, subject=shown, targets=feet,
        )
        marker = max(3, round(self.size[1] / 110))
        for x, y in feet:
            self._text_ellipse(
                draw, (x - marker, y - marker, x + marker, y + marker),
                fill="white", width=max(1, marker // 2),
            )
        return
    parts = [
        self._part_rect(box, corner, source)
        for box, source in zip(event.boxes, sources, strict=True)
    ]
    taught = shown
    stroke = max(2, self.size[1] // 120)
    if parts:
        taught = (
            min(p[0] for p in parts),
            min(p[1] for p in parts),
            max(p[2] for p in parts),
            max(p[3] for p in parts),
        )
    grown = _ease((ms - event.start_ms) / 600)
    if parts and taught[3] > self.size[1] * _PART_FLOOR + 1:
        self.report.taught_under_captions += 1
    landmark = _landmark(event.label)
    nearby = self._setting is not None and landmark in _PART_LANDMARKS
    ringing = ms - event.start_ms < _RING_MS
    ring: Rect | None = None
    at = (0, 0)
    band: Image.Image | None = None
    visible_band: Image.Image | None = None
    if event.template == "part" and parts and not nearby:
        left, top, right, bottom = taught  # one ring around all the strokes of the part
        reach_x, reach_y = max((right - left) * 0.72, 18.0), max((bottom - top) * 0.72, 18.0)
        x, y = (left + right) / 2, (top + bottom) / 2
        margin = self._perch_margin
        if margin:
            edge_x, edge_y = self.size[0] - margin - 1, self.size[1] - margin - 1
            x = min(max(x, margin + 1), edge_x - 1)
            y = min(max(y, margin + 1), edge_y - 1)
            reach_x = min(reach_x, x - margin, edge_x - x)
            reach_y = min(reach_y, y - margin, edge_y - y)
        ring = (x - reach_x, y - reach_y, x + reach_x, y + reach_y)
        if ringing or self._plant:
            # The ring goes round behind the drawing: where it meets a stroke of the child's,
            # the stroke stays as it was drawn.
            at = (math.floor(ring[0]) - stroke, math.floor(ring[1]) - stroke)
            band_size = (
                math.ceil(ring[2]) + stroke - at[0], math.ceil(ring[3]) + stroke - at[1],
            )
            arc = (
                (ring[0] - at[0], ring[1] - at[1], ring[2] - at[0], ring[3] - at[1]),
                -90,
            )
            opaque = silhouette.point(lambda value: 255 if value else 0)
            offset = (origin[0] - at[0], origin[1] - at[1])
            if ringing:
                visible_band = Image.new("L", band_size, 0)
                ImageDraw.Draw(visible_band).arc(
                    *arc, -90 + 360 * grown, fill=255, width=stroke,
                )
                visible_band.paste(0, offset, opaque)
                draw.bitmap(at, visible_band, fill=_ORANGE)
                self.report.rings += 1
            if self._plant:
                # Use the complete outline to keep the pill still while the arc grows.
                band = renderer_plant.pill_band(
                    visible_band, grown, band_size, arc, stroke, offset, opaque,
                )
    elif event.template == "count" and parts:
        radius = self._number_sizes()[0]
        subject = shown
        side = self._side_of(event.boxes)
        places = self._number_column(parts, side, subject) if side else None
        if places is None:
            side, places = None, self._number_row(parts, event.boxes, subject)
        self.report.number_radius = radius
        for number, ((x, y), (_left, top, _right, bottom)) in enumerate(
            zip(places[: self._numbered(event, ms)], parts, strict=False), start=1
        ):
            if subject[1] - radius < y < subject[3] + radius and (
                subject[0] - radius < x < subject[2] + radius
            ):
                self.report.numbers_over_subject += 1
            self.report.number_places[number] = (x, y)
            if side is None:
                edge = bottom if y > bottom else top
                start = (x, y - radius if y > edge else y + radius)
                box = event.boxes[number - 1]
                end = self._part_point(
                    (box[0] + box[2]) / 2, box[3] if y > bottom else box[1],
                    corner, sources[number - 1],
                )
            else:
                across_at, down_at = self._tip(event.boxes[number - 1], side)
                end = self._part_point(
                    across_at, down_at, corner,
                    sources[number - 1],
                )
                start = (x + radius if side == "left" else x - radius, y)
            end = (end[0], min(end[1], self.size[1] * _LABEL_FLOOR))
            self.report.number_points[number] = end
            self._leader(
                draw, (*start, *end), max(1, self.size[1] // 240), (silhouette, origin),
            )
            self._text_ellipse(
                draw, (x - radius, y - radius, x + radius, y + radius),
                fill=(255, 255, 255), width=stroke,
            )
            self._draw_number(draw, (x, y), number, self._number_font, _ORANGE)
            if number not in self.report.numbers_shown:
                self.report.numbers_shown.append(number)
        across = [x for x, _y in places]
        levels = [y for _x, y in places]
        taught = (  # the label keeps off the numbers too
            min(taught[0], min(across) - radius),
            min(taught[1], min(levels) - radius),
            max(taught[2], max(across) + radius),
            max(taught[3], max(levels) + radius),
        )
    # The spoken subject name is already captioned; keep labels for taught parts.
    if event.template == "name":
        return
    if nearby and (event.template == "part" or (event.template == "count" and not parts)):
        if landmark == "m\u0169i":
            u, v = self._face_landmark(landmark)
            if self._face_has_pink or not parts:
                x, y = self._part_point(u, v, corner, None)
            else:
                x, y = (taught[0] + taught[2]) / 2, (taught[1] + taught[3]) / 2
        elif parts:
            x, y = (taught[0] + taught[2]) / 2, (taught[1] + taught[3]) / 2
        else:
            u, v = (
                self._face_landmark(landmark)
                if landmark == "mũi" else _PART_LANDMARKS[landmark]
            )
            if landmark != "mũi" and self._facing == "right":
                u = 1 - u
            elif (landmark != "mũi" and self._facing not in ("left", "right")
                  and landmark in ("body", "tai")):
                u = 0.5
            x, y = self._part_point(u, v, corner, None)
        numbered = self._numbered(event, ms)
        for number in range(1, numbered + 1):
            if number not in self.report.numbers_shown:
                self.report.numbers_shown.append(number)
        self._label_landmark(
            draw, event.label, numbered, (x, y), silhouette, origin,
            above=shown[1] if landmark == "tai" else None, subject=shown,
        )
        return
    unlocated = event.template in _TAUGHT and not parts
    count = event.count if unlocated else 0
    numbered = self._numbered(event, ms) if count else 0
    for number in range(1, numbered + 1):
        if number not in self.report.numbers_shown:
            self.report.numbers_shown.append(number)
    if unlocated:
        self._part_pill(
            draw, event.label, shown, corner, count, numbered, silhouette, origin,
        )
        return
    if self._plant and ring is not None and band is not None:
        self._plant_part_pill(
            draw, event.label, ring, band, at, silhouette, origin, visible_band,
        )
        return
    spot = None if self._setting is None else self._spot(scene, event, ms)
    self._label(
        draw, event.label, taught, shown,
        joined=event.template != "count", spot=spot, reserve=ring,
        drawn=(silhouette, origin),
    )
