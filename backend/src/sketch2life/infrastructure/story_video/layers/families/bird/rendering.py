"""Flying-bird traits of the layer renderer: perching, the feet of a flyer, and counting wing
lobes.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

from PIL import Image, ImageChops, ImageDraw, ImageFilter

from sketch2life.domain.layer_scene import Box, Event
from sketch2life.infrastructure.story_video.layers.core.bend import (
    BendingRig,
)
from sketch2life.infrastructure.story_video.layers.core.cutout import binary
from sketch2life.infrastructure.story_video.layers.core.render_shared import (
    _FULL_COUNT_MS,
    _LABEL_FLOOR,
    _ORANGE,
    _TAUGHT,
    _WING_STEP_MS,
    Rect,
    _landmark,
)

if TYPE_CHECKING:
    from sketch2life.infrastructure.story_video.layers.scene.renderer import LayerRenderer


def perch_breath(layer: Image.Image, strength: float, seconds: float) -> Image.Image:
    """Move the chest slightly while the perched silhouette and toes stay in place."""
    bounds = layer.getchannel("A").getbbox()
    if bounds is None or strength <= 1e-3:
        return layer
    left, top, right, bottom = bounds
    inset_x, inset_y = (right - left) // 8, (bottom - top) // 8
    if min(inset_x, inset_y) < 2:
        return layer
    chest = (left + inset_x, top + inset_y, right - inset_x, bottom - inset_y)
    patch = layer.crop(chest)
    width, height = patch.size
    middle = height // 2
    rise = height * 0.035 * strength * math.sin(math.tau * seconds / 1.8)
    joint = middle + rise
    mesh = [
        ((0, 0, width, middle), (0, 0, 0, joint, width, joint, width, 0)),
        ((0, middle, width, height), (0, joint, 0, height, width, height, width, joint)),
    ]
    breathed = layer.copy()
    breathed.paste(patch.transform(patch.size, Image.Transform.MESH, mesh,
                                   Image.Resampling.BICUBIC), chest[:2])
    return breathed


def _perching_angle(self: LayerRenderer) -> float:
    """Level the bird's drawn toes against the landing surface."""
    alpha = binary(self._subject.getchannel("A"))
    width, height = alpha.size
    toes = []
    for left, top, right, bottom in self._bird_foot_boxes():
        x, y = round(left * width), round(top * height)
        foot = alpha.crop((x, y, round(right * width), round(bottom * height)))
        if (bounds := foot.getbbox()) is not None:
            sole = bounds[3] - 1
            row = foot.crop((0, sole, foot.width, sole + 1)).getbbox()
            if row is not None:
                toes.append((x + (row[0] + row[2]) / 2, y + sole))
    if len(toes) != 2:
        return 0.0
    (left_x, left_y), (right_x, right_y) = toes
    return math.degrees(math.atan2(right_y - left_y, right_x - left_x))


def _bird_foot_boxes(self: LayerRenderer) -> tuple[Box, ...]:
    if isinstance(self._rig, BendingRig):
        wide, tall = self._subject.size
        boxes = tuple(
            (x / wide, y / tall, (x + piece.image.width) / wide,
             (y + piece.image.height) / tall)
            for piece in self._rig.pieces if piece.kind == "leg" for x, y in (piece.origin,)
        )
        if len(boxes) == 2:
            return tuple(sorted(boxes))
    supplied = tuple(self._part_boxes.get("chân", ()))
    return self._find_legs(2) or (tuple(sorted(supplied)) if len(supplied) == 2 else ())


def _wing_part(self: LayerRenderer, event: Event) -> Image.Image | None:
    if self._wings is None or event.template not in _TAUGHT or event.boxes:
        return None
    name = "antenna" if event.label == "râu" else _landmark(event.label)
    return self._wing_masks.get(name)


def _counted_lobes(self: LayerRenderer, event: Event) -> list[Image.Image] | None:
    """The separate pieces of a wing or feeler count, only when they match the number."""

    mask = self._wing_part(event)
    if mask is None or self._wings is None or event.template != "count":
        return None
    if event.count == 4 and event.label != "râu":
        return self._wings.lobes(mask)
    if event.count != 2:
        return None
    middle = (self._wings.left + self._wings.right) // 2
    halves = []
    for start, end in ((0, middle), (middle, mask.width)):
        half = Image.new("L", mask.size)
        half.paste(mask.crop((start, 0, end, mask.height)), (start, 0))
        if not half.getbbox():
            return None
        halves.append(half)
    return halves


def _projected_part(self: LayerRenderer, mask: Image.Image, silhouette: Image.Image) -> Image.Image:
    """A part's mask where the drawing shows it at this moment."""

    assert self._wings is not None
    # Repeat the subject's projection, including rotation and final scene scaling.
    part = self._wings.flap(mask, self._wing_fold)
    if abs(self._part_angle) > 1e-3:
        part = part.rotate(self._part_angle, Image.Resampling.BICUBIC, expand=True)
    if part.size != silhouette.size:
        part = part.resize(silhouette.size, Image.Resampling.LANCZOS)
    return binary(ImageChops.darker(part, silhouette))


def _count_lobes(
    self: LayerRenderer,
    draw: ImageDraw.ImageDraw, event: Event, ms: float, lobes: list[Image.Image],
    shown: Rect, silhouette: Image.Image, origin: tuple[int, int],
) -> None:
    """Outline one piece after another and leave its number beside it."""

    width, height = self.size
    total = len(lobes)
    window = event.end_ms - event.start_ms
    # The numbers come one by one, then all of them stay to be read; a window too short
    # for both keeps the one-by-one count.
    room = window - _FULL_COUNT_MS
    if room < (total - 1) * 120:
        room = window - 500
    step = min(_WING_STEP_MS, max(0, room) / (total - 1))
    numbered = total if step <= 0 else min(total, int((ms - event.start_ms) / step) + 1)
    parts = [self._projected_part(lobe, silhouette) for lobe in lobes]
    pad = max(2, height // 120)
    radius = max(11.0, height * 0.033)
    ox, oy = origin
    whole = silhouette.getbbox()
    if not whole:
        return
    middle_x, middle_y = (whole[0] + whole[2]) / 2, (whole[1] + whole[3]) / 2
    opaque = silhouette.point(lambda v: 255 if v else 0)
    counting = ms < event.start_ms + total * step
    places: list[Rect] = []
    # Every place is found from the start, so the name's tag does not move as numbers appear.
    for number, part in enumerate(parts, start=1):
        bounds = part.getbbox()
        if not bounds:
            continue
        if number == numbered or (not counting and number < numbered):
            area = (bounds[0] - 2 * pad, bounds[1] - 2 * pad,
                    bounds[2] + 2 * pad, bounds[3] + 2 * pad)
            reach = pad if counting else max(1, pad // 2)
            band = part.crop(area).filter(ImageFilter.MaxFilter(2 * reach + 1))
            band.paste(0, mask=opaque.crop(area))
            draw.bitmap((ox + area[0], oy + area[1]), band, fill=_ORANGE)
        # Outward from the drawing's centre, at the first place clear of the child's strokes.
        x, y = (bounds[0] + bounds[2]) / 2, (bounds[1] + bounds[3]) / 2
        away = math.atan2(y - middle_y, x - middle_x)
        dx, dy = math.cos(away), math.sin(away)
        for _ in range(max(silhouette.size)):
            near = opaque.crop((round(x - radius), round(y - radius),
                                round(x + radius), round(y + radius)))
            if not near.getbbox():
                break
            x, y = x + 2 * dx, y + 2 * dy
        x = min(max(x + ox, radius + 1), width - radius - 2)
        y = min(max(y + oy, radius + 1), height * _LABEL_FLOOR - radius)
        circle = (x - radius, y - radius, x + radius, y + radius)
        places.append(circle)
        if number > numbered:
            continue
        self._text_ellipse(draw, circle, fill=(255, 255, 255), width=max(2, pad // 2))
        self._draw_number(draw, (x, y), number, self._number_font, _ORANGE)
        self.report.number_places[number] = (x, y)
        if number not in self.report.numbers_shown:
            self.report.numbers_shown.append(number)
    self.report.rings += 1
    # Two feelers share a name tag between them. Wings meet at the head, where a tag would
    # point at the feelers instead: the tag of a larger count stands on the first piece.
    named = parts[0] if total > 2 else binary(ImageChops.lighter(parts[0], parts[1]))
    bounds = named.getbbox()
    if bounds:
        point = (ox + (bounds[0] + bounds[2]) / 2, oy + bounds[1])
        self._label_landmark(
            draw, event.label, total, point, silhouette, origin, subject=shown,
            reserved=places,
        )
