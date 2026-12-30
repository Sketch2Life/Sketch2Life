"""Teaching a part of the subject: the ring that points the eye at it and its label."""

from __future__ import annotations

import math
import re
import unicodedata
from collections.abc import Sequence
from dataclasses import replace
from typing import TYPE_CHECKING, Final

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from sketch2life.domain.drawn_part_words import LESSON_PART_WORDS
from sketch2life.domain.layer_scene import Beat, Event, LayerScene
from sketch2life.infrastructure.story_video.layers.core.bend import Bend, Source
from sketch2life.infrastructure.story_video.layers.core.render_shared import (
    _LABEL_FLOOR,
    _ORANGE,
    _TAUGHT,
    Rect,
    _ease,
    _landmark,
)
from sketch2life.infrastructure.story_video.layers.families import rig_motion
from sketch2life.infrastructure.story_video.layers.families.bird.wings import tip_circles
from sketch2life.infrastructure.story_video.layers.families.plant import rendering as renderer_plant
from sketch2life.infrastructure.story_video.layers.families.vehicle.wing_boxes import wing_boxes

if TYPE_CHECKING:
    from sketch2life.infrastructure.story_video.layers.scene.renderer import LayerRenderer

_PART_LANDMARKS: Final = ("body", "tail", "tai", "mũi")


_SWIM_WORDS = re.compile(r"\b(bơi|swims?|swimming)\b")
_FIN_WORDS = re.compile(r"\bvây\b")
_SAIL_WORDS = re.compile(r"\b(cánh buồm|buồm|sails?|sailing)\b")


def water_words(scene: LayerScene, beats: Sequence[Beat], family: str | None) -> LayerScene:
    """Give a spoken action a badge when the lesson has supplied only a name beat."""
    if family not in ("swim", "boat"):
        return scene
    pattern = _SWIM_WORDS if family == "swim" else _SAIL_WORDS
    badges = []
    for beat in beats:
        found = pattern.search(beat.text.casefold())
        if found is None or any(
            event.template != "name"
            and event.start_ms < beat.end_ms and event.end_ms > beat.start_ms
            for event in scene.events
        ):
            continue
        label = {"swims": "swim", "swimming": "swim", "sails": "sail",
                 "sailing": "sail"}.get(found[0], found[0])
        start, end = _word_window(beat, found[0], scene.duration_ms)
        if end > start:
            badges.append(Event("move", start, end, label, motion=scene.motion))
    if family == "swim":
        # A fin the words name gets its word too, though the lesson's part is another one.
        for beat in beats:
            found = _FIN_WORDS.search(unicodedata.normalize("NFC", beat.text).casefold())
            if found is None or any(event.label == "vây" for event in (*scene.events, *badges)):
                continue
            start, end = _word_window(beat, found[0], scene.duration_ms)
            if end > start:
                badges.append(Event("move", start, end, "vây", motion=scene.motion))
    return replace(scene, events=tuple(sorted((*scene.events, *badges), key=lambda e: e.start_ms)))


_WORD_LEAD_MS: Final = 150  # the word shows just before it is heard
_WORD_READ_MS: Final = 1_200  # and stays long enough to be read, within its clause


def _word_window(beat: Beat, word: str, duration_ms: int) -> tuple[int, int]:
    """When an action word is heard in its clause: read from the voice where it is known, else
    the clause's words share its time by their length. The badge shows only then, never over the
    whole clause."""

    text = unicodedata.normalize("NFC", beat.text).casefold()
    words = re.findall(r"[^\W_]+[,:.!?]*", text)
    bare = [item.rstrip(",:.!?") for item in words]
    first, last = max(0, beat.start_ms), min(duration_ms, beat.end_ms)
    if word not in bare or last <= first:
        return first, last
    number = bare.index(word)
    if len(beat.words_ms) == len(words):
        start = beat.start_ms + beat.words_ms[number][0]
        end = beat.start_ms + beat.words_ms[number][1]
    else:
        sizes = [len(item) + (4 if item[-1] in ",:" else 1) for item in words]
        start = first + (last - first) * sum(sizes[:number]) / sum(sizes)
        end = first + (last - first) * sum(sizes[:number + 1]) / sum(sizes)
    start = max(first, round(start) - _WORD_LEAD_MS)
    end = min(last, max(round(end), start + _WORD_READ_MS))
    return start, end


def _ink_anchor(
    silhouette: Image.Image, origin: tuple[int, int], part: Rect,
    point: tuple[float, float],
) -> tuple[float, float] | None:
    ox, oy = origin
    left, top = max(0, math.floor(part[0] - ox)), max(0, math.floor(part[1] - oy))
    right = min(silhouette.width, math.ceil(part[2] - ox))
    bottom = min(silhouette.height, math.ceil(part[3] - oy))
    if left >= right or top >= bottom:
        return None
    pixels = silhouette.load()
    x, y = point
    u, v = round(x) - ox, round(y) - oy
    if left <= u < right and top <= v < bottom and pixels[u, v] >= 128:
        return u + ox, v + oy
    rows, columns = np.nonzero(np.asarray(silhouette.crop((left, top, right, bottom))) >= 128)
    if not columns.size:
        return None
    xs, ys = columns + left + ox, rows + top + oy
    nearest = int(((xs - x) ** 2 + (ys - y) ** 2).argmin())
    return int(xs[nearest]), int(ys[nearest])
_RING_MS: Final = 2_000  # a ring points the eye, then goes
_PART_FLOOR: Final = 0.82
_ALONG_WING: Final = 0.5  # how far out from its root a line to a plane's near wing ends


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
                halo = part.crop(area).filter(ImageFilter.MaxFilter(2 * pad + 1))
                halo.paste(0, mask=silhouette.crop(area).point(lambda v: 255 if v else 0))
                draw.bitmap((ox + area[0], oy + area[1]), halo, fill=_ORANGE)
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
    landmark = _landmark(event.label)
    near_wing: tuple[float, float] | None = None
    if event.template == "part" and landmark == "mũi":
        u, v = self._face_landmark(landmark)
        if self._face_has_pink:
            x, y = self._part_point(u, v, corner, None)
            reach = max(2, self.size[1] * .006)
            anchor = _ink_anchor(
                silhouette, origin, (x - reach, y - reach, x + reach, y + reach), (x, y),
            )
            if anchor is not None:
                self._label_landmark(draw, event.label, 0, anchor, silhouette, origin, subject=shown)
                return
    if self._family == "swim" and landmark in (
        "tail", "\u0111u\u00f4i", "swim", "b\u01a1i", "fin", "v\u00e2y",
    ):
        left, top, right, bottom = shown
        width = max(right - left, 1)
        fin = landmark in ("fin", "v\u00e2y")
        tail_left = self._facing != "left"
        tail = (left, top, left + width * .25, bottom) if tail_left else (
            right - width * .25, top, right, bottom,
        )
        point = (left + width * (.12 if tail_left else .88), (top + bottom) / 2)
        # What the whole fish does ('bơi') points at what does it, the tail: never into the
        # middle of the body.
        rig = None if fin else self.rig
        if fin:
            # The fin on the back: the drawing's own ink nearest the top of the body's middle.
            tail = (left + width * .25, top, left + width * .75, top + (bottom - top) * .45)
            point = ((left + right) / 2, top)
        if rig and "tail_base" in rig and "tail_top" in rig and "tail_bottom" in rig:
            # The fixed joints say where: the tail is the middle of its fin, the body its middle.
            lobes = ((rig["tail_top"][0] + rig["tail_bottom"][0]) / 2,
                     (rig["tail_top"][1] + rig["tail_bottom"][1]) / 2)
            spot = [(rig["tail_base"][0] + lobes[0]) / 2, (rig["tail_base"][1] + lobes[1]) / 2]
            across = spot[0] / 1000 if self._facing != "right" else 1 - spot[0] / 1000
            point = (left + width * across, top + (bottom - top) * spot[1] / 1000)
            tail = (point[0] - width * .06, point[1] - (bottom - top) * .1,
                    point[0] + width * .06, point[1] + (bottom - top) * .1)
        anchor = _ink_anchor(silhouette, origin, tail, point)
        if anchor is None and rig:
            anchor = point  # the joint is the answer even where the drawing is open
        if anchor is not None:
            self._label_landmark(
                draw, event.label, 0, anchor, silhouette, origin, subject=shown,
                size=max(10, round(self.size[1] * .042)),
            )
        return
    if self._family == "boat" and landmark in ("sail", "bu\u1ed3m", "c\u00e1nh bu\u1ed3m"):
        self._part_pill(draw, event.label, shown, corner, 0, 0, silhouette, origin)
        return
    if event.template == "part" and event.label in LESSON_PART_WORDS and not event.boxes:
        # Nothing was cut out for this word: it is shown where that thing is on such a subject.
        self._part_pill(draw, event.label, shown, corner, 0, 0, silhouette, origin)
        return
    if self.taxis and event.template in ("part", "count") and landmark == "wing":
        # The wings of the plane shown, not of the child's picture.
        joints = rig_motion.aircraft_points(self)
        found = wing_boxes(self._subject, joints)
        if found and joints is not None:
            # The near wing runs from its root on the body out to its tip: a line to it ends
            # well out along it, on the wing itself, never on the body over its root.
            root, tip = joints["wing_root"], joints["wing_tip"]
            near_wing = (
                (root[0] + _ALONG_WING * (tip[0] - root[0])) / self._subject.width,
                (root[1] + _ALONG_WING * (tip[1] - root[1])) / self._subject.height,
            )
            if event.template == "count" and len(found) >= event.count:
                event = replace(event, boxes=found[: event.count])
            else:
                event = replace(event, template="part", boxes=found[:1], count=0)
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
    if event.template in ("part", "count") and not parts:
        self.report.dropped_labels.add(event)
        return
    targets = [
        _ink_anchor(silhouette, origin, part, ((part[0] + part[2]) / 2, (part[1] + part[3]) / 2))
        for part in parts
    ]
    if parts and not all(targets):
        self.report.dropped_labels.add(event)
        return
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
            if near_wing is not None and len(places) > 1:
                # The near wing hangs below the body and the far one stands over it: its number
                # is behind it, under the tail, so that no line runs across the body.
                wing = parts[0]
                behind = (wing[2] + 2.2 * radius if self._facing == "left"
                          else wing[0] - 2.2 * radius)
                level = min(wing[3] - radius, self.size[1] * _LABEL_FLOOR - radius)
                places = [(behind, level), *places[1:]]
        self.report.number_radius = radius
        for number, ((x, y), (_left, top, _right, bottom)) in enumerate(
            zip(places[: self._numbered(event, ms)], parts, strict=False), start=1
        ):
            if subject[1] - radius < y < subject[3] + radius and (
                subject[0] - radius < x < subject[2] + radius
            ):
                self.report.numbers_over_subject += 1
            self.report.number_places[number] = (x, y)
            whole = False
            if side is None:
                edge = bottom if y > bottom else top
                start: tuple[float, float] = (x, y - radius if y > edge else y + radius)
                box = event.boxes[number - 1]
                end = self._part_point(
                    (box[0] + box[2]) / 2, box[3] if y > bottom else box[1],
                    corner, sources[number - 1],
                )
                if number == 1 and near_wing is not None:
                    end = self._part_point(*near_wing, corner, sources[0])
                    whole = True
                    start = (x - math.copysign(radius, x - end[0]), y)
            else:
                across_at, down_at = self._tip(event.boxes[number - 1], side)
                end = self._part_point(
                    across_at, down_at, corner,
                    sources[number - 1],
                )
                start = (x + radius if side == "left" else x - radius, y)
            # The near wing of a plane is below its body: a line that passed behind the drawing
            # would stop on the body, so this one is drawn whole and ends on a dot on the wing.
            hit = end if whole else _ink_anchor(silhouette, origin, parts[number - 1], end)
            if hit is None:
                continue
            end = hit
            self.report.number_points[number] = end
            self._leader(
                draw, (*start, *end), max(1, self.size[1] // 240),
                None if whole else (silhouette, origin),
            )
            if whole and not self.hide_text:
                dot = max(3, self.size[1] // 150)
                draw.ellipse(
                    (end[0] - dot, end[1] - dot, end[0] + dot, end[1] + dot),
                    fill=_ORANGE, outline=(255, 255, 255), width=max(1, dot // 3),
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
    if event.template == "move" and self.taxis:
        return  # a plane's "fly" word points at no part: a tag left floating by the tail
    if nearby and event.template == "part" and parts:
        x, y = (taught[0] + taught[2]) / 2, (taught[1] + taught[3]) / 2
        if self.big_ears and landmark == "tai" and self._facing in ("left", "right"):
            # An elephant's ear is its big flap on the side of the head: the word points into it.
            from sketch2life.infrastructure.story_video.layers.scene.labels import _word_spot

            across, down = _word_spot(self, "tai")
            if self._facing == "right":
                across = 1 - across
            x = shown[0] + across * (shown[2] - shown[0])
            y = shown[1] + down * (shown[3] - shown[1])
            taught = (x - 6, y - 6, x + 6, y + 6)
        rig = self.rig
        if (self._family == "swim" and rig and landmark in ("tail", "\u0111u\u00f4i")
                and "tail_base" in rig and "tail_top" in rig and "tail_bottom" in rig
                and self._facing in ("left", "right")):
            # The tail word points at the middle of the tail fin, by the fixed joints.
            lobes = ((rig["tail_top"][0] + rig["tail_bottom"][0]) / 2,
                     (rig["tail_top"][1] + rig["tail_bottom"][1]) / 2)
            spot = ((rig["tail_base"][0] + lobes[0]) / 2, (rig["tail_base"][1] + lobes[1]) / 2)
            across = spot[0] / 1000 if self._facing != "right" else 1 - spot[0] / 1000
            x = shown[0] + across * (shown[2] - shown[0])
            y = shown[1] + spot[1] / 1000 * (shown[3] - shown[1])
            hit = _ink_anchor(silhouette, origin, (x - 6, y - 6, x + 6, y + 6), (x, y)) or (x, y)
            if hit is not None:
                self._label_landmark(
                    draw, event.label, 0, hit, silhouette, origin, subject=shown,
                    size=max(10, round(self.size[1] * .042)),
                )
                return
        hit = _ink_anchor(silhouette, origin, taught, (x, y))
        if hit is None:
            return
        x, y = hit
        numbered = self._numbered(event, ms)
        for number in range(1, numbered + 1):
            if number not in self.report.numbers_shown:
                self.report.numbers_shown.append(number)
        self._label_landmark(
            draw, event.label, numbered, (x, y), silhouette, origin,
            above=shown[1] if landmark == "tai" else None, subject=shown,
        )
        return
    if event.template in _TAUGHT and not parts:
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
        drawn=(silhouette, origin), target=targets[0] if targets else None,
    )
