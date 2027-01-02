"""Teaching overlays of the layer renderer shared by every family: part pills, labels, leader
lines, number rows and text masking.
"""

from __future__ import annotations

import math
import re
from collections.abc import Sequence
from typing import TYPE_CHECKING, Final

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

from sketch2life.domain.drawn_part_words import PART_WORDS, part_vocabulary
from sketch2life.domain.drawn_text_check import (
    DrawnText,
    TextMaskRegion,
    select_drawn_part_label,
)
from sketch2life.domain.layer_rig import (
    PART_CONCEPTS,
    concept_of_part,
)
from sketch2life.domain.layer_scene import MOVE_WORDS, Box, Event, LayerScene, stacked
from sketch2life.infrastructure.story_video.layers.core.bend import (
    Bend,
    Source,
)
from sketch2life.infrastructure.story_video.layers.core.render_shared import (
    _LABEL_FLOOR,
    _LEG_STEP_MS,
    _ORANGE,
    _TAUGHT,
    Rect,
    _landmark,
)
from sketch2life.infrastructure.story_video.layers.families import rig_motion
from sketch2life.infrastructure.story_video.layers.families.vehicle.rigging import above_hull_point
from sketch2life.infrastructure.story_video.layers.scene import label_crayon
from sketch2life.infrastructure.story_video.typography import (
    story_label_font,
)

if TYPE_CHECKING:
    from sketch2life.infrastructure.story_video.layers.scene.renderer import LayerRenderer



_ABOVE: Final = 0.45  # pieces higher than this share of the subject are numbered above it
_SIDE: Final = 0.35  # stacked pieces this near a side of the subject are numbered beside it

_SPOT_SAMPLES: Final = 60  # moments looked at when a label's places are chosen
_BESIDE: Final = (0, 1, 2, 11, 3, 4, 5)  # the places next to what a label names

_YELLOW: Final = (255, 188, 0)
_GLOW_STRENGTH: Final = 0.8  # the most a part's glow covers what is behind it
_ACTION_WORD: Final = 0.046  # of the frame's height: a word for what the whole subject does
_PART_WORD: Final = 0.052  # of the frame's height: the size of a part's word
_GROUND_PARTS: Final = ("leg", "wheel")  # what stands on the ground: its word goes beside it
# Words for what a subject wears, and the part that wears it.
_WORN_ON: Final = {"đồng phục": "body", "áo": "body", "áo khoác": "body", "quần": "leg"}
_WORN_JOINT: Final = {"body": "chest", "leg": "knee_near"}  # the fixed joint of that part
_WORN_SPOT: Final = {"body": (0.5, 0.45), "leg": (0.5, 0.78)}  # shares of a standing figure's box
_KEPT_COVER: Final = 0.02  # the most of a kept word's spot the drawing may come to cover


def told_until(
    word: str, start_ms: float, heard: Sequence[tuple[str, float, float]],
) -> float:
    """When the sentence that says ``word`` ends, of the lines ``heard`` (each with its start and
    end): a word named in it does not stay over what the next sentence shows. Endless when no
    line says it at ``start_ms`` or after."""

    for text, start, end in heard:
        if end <= start_ms or word not in text.lower():
            continue
        at = text.lower().index(word)
        stop = re.search(r"[.!?]", text[at:])
        if stop is None or not text.strip():
            return end
        return start + (end - start) * (at + stop.end()) / len(text.rstrip())
    return math.inf


def _count_label(part: str, count: int) -> str:
    """What a part's tag says: its name alone, however many of it have been counted."""

    return part


def _best_move(
    covered: Sequence[Sequence[float]], totals: Sequence[float], group: Sequence[int]
) -> tuple[float, int, int, int]:
    """The least cover with one move between two places of ``group``: the cover, the moment of the
    move, and the places before and after it. A move never comes right at the start or the end.
    """

    moves = []
    for split in range(_SPOT_SAMPLES // 6, _SPOT_SAMPLES - _SPOT_SAMPLES // 6):
        before = {place: sum(covered[place][:split]) for place in group}
        first = min(group, key=before.__getitem__)
        second = min(group, key=lambda place: totals[place] - before[place])
        moves.append((before[first] + totals[second] - before[second], split, first, second))
    least = min(move[0] for move in moves)
    tied = [move for move in moves if move[0] <= least]
    return tied[len(tied) // 2]  # the middle of the moments that serve as well


def _ring(part: Image.Image, pad: int, around: Image.Image | None = None) -> Image.Image:
    """A thin glow just outside a part's silhouette. Nothing is painted under the drawing itself
    (``around``: all of it that is near), not under its soft edge and not in the gaps between its
    strokes, so its colours stay its own.
    """

    reach = max(2, pad // 6)
    size = 2 * reach + 1

    def filled(alpha: Image.Image) -> Image.Image:
        solid = alpha.point(lambda value: 255 if value else 0)
        closed = solid.filter(ImageFilter.MaxFilter(size)).filter(ImageFilter.MinFilter(size))
        return ImageChops.lighter(solid, closed)

    glow = filled(part).filter(ImageFilter.MaxFilter(size)).filter(
        ImageFilter.GaussianBlur(reach / 3)
    )
    return ImageChops.multiply(glow, ImageChops.invert(filled(part if around is None else around)))


def _overlaps(a: Rect, b: Rect) -> bool:
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def _glow(self: LayerRenderer, box: Box) -> tuple[Image.Image, int]:
    """A soft halo around the drawn pixels of one part, and its margin."""

    if box not in self._glows:
        width, height = self._subject.size
        crop = (
            round(box[0] * width),
            round(box[1] * height),
            round(box[2] * width),
            round(box[3] * height),
        )
        pad = max(8, self.size[1] // 40)
        alpha = self._subject.getchannel("A").crop(crop)
        mask = Image.new("L", (alpha.width + 2 * pad, alpha.height + 2 * pad), 0)
        if alpha.getbbox() is None:
            ImageDraw.Draw(mask).ellipse(
                (pad, pad, pad + alpha.width, pad + alpha.height), fill=255
            )
        else:
            mask.paste(alpha, (pad, pad))
        around = Image.new("L", mask.size, 0)
        around.paste(self._subject.getchannel("A"), (pad - crop[0], pad - crop[1]))
        mask = _ring(mask, pad, around)
        halo = Image.new("RGBA", mask.size, (*_YELLOW, 0))
        halo.putalpha(mask)
        self._glows[box] = (halo, pad)
    return self._glows[box]


def _behind(
    self: LayerRenderer, picture: Image.Image, event: Event, ms: float, shown: Rect,
    corner: tuple[int, int], bent: Sequence[tuple[Bend, Source]],
    layer: Image.Image, origin: tuple[int, int],
) -> None:
    if event.template in ("part", "count"):
        if self._bird and _landmark(event.label) == "leg" and event.template == "part":
            return
        if self._walking_bird and rig_motion.poses_bird(self):
            return  # the glow has the shape of the part at rest: a second leg beside the moved one
        if self._family == "swim" and self.rig is not None:
            return  # the word points by the fixed joints; a glow cut from the sheet lags the tail
        if (
            self._setting is not None and event.template == "part"
            and _landmark(event.label) == "body"
        ):
            return
        boxes = event.boxes
        if event.template == "count":
            boxes = boxes[max(self._numbered(event, ms) - 1, 0) : self._numbered(event, ms)]
        # Soft, never the flat colour: a thin part must not read as painted yellow.
        strength = _GLOW_STRENGTH * (0.8 + 0.2 * math.sin(2 * math.pi * ms / 800))
        if self._leg_count(event) and event.boxes:
            last, _hold_until = self._leg_timing(event)
            if ms >= last + _LEG_STEP_MS:
                return
            strength *= self._leg_opacity(event, ms)
        for box in boxes:
            posed = self._part_piece(box, event.label, bent)
            source = None if posed is None else posed[1]
            left, top, right, bottom = self._part_rect(box, corner, source)
            halo, pad = self._glow(box)
            if posed is not None:
                # Trace the posed pixels. Resizing the rest halo can show a second tail.
                x, y = origin
                window = (
                    round(left) - pad, round(top) - pad,
                    round(right) + pad, round(bottom) + pad,
                )
                alpha = layer.getchannel("A").crop(
                    (window[0] - x, window[1] - y, window[2] - x, window[3] - y)
                )
                alpha = _ring(alpha, pad)
                near = self._near_piece(posed[0], posed[1], corner, window, pad)
                if near is not None:  # the glow follows the part, not the body beside it
                    alpha = ImageChops.multiply(alpha, near)
                alpha = alpha.point(lambda value, s=strength: round(value * s))
            else:
                alpha = halo.getchannel("A").point(lambda value, s=strength: round(value * s))
            at = (round(left) - pad, round(top) - pad)
            picture.paste(_YELLOW, (*at, at[0] + alpha.width, at[1] + alpha.height), alpha)
    elif event.template == "move" and not (self._setting is not None and self._setting.painted):
        # Speed marks are drawn in code: only on a place that is not a painted one.
        draw = ImageDraw.Draw(picture)
        unit = self.size[1] / 720
        mirrored = self._setting is not None and self._setting.mirrored
        for index in range(3):
            age = (ms / 600 + index / 3) % 1.0
            away = 8 * unit + 46 * unit * age
            near = shown[2] + away if mirrored else shown[0] - away
            far = near + 40 * unit if mirrored else near - 40 * unit
            level = shown[1] + (shown[3] - shown[1]) * (0.35 + 0.2 * index)
            shade = round(120 + 100 * age)
            draw.line(
                (min(near, far), level, max(near, far), level),
                fill=(shade, shade, shade + 20),
                width=max(1, round(5 * unit)),
            )


_DARK: Final = (45, 30, 20)


def _leader(
    self: LayerRenderer, draw: ImageDraw.ImageDraw, xy: tuple, width: int,
    drawn: tuple[Image.Image, tuple[int, int]] | None,
) -> None:
    """The line from a tag to what it names. It passes behind the drawing: where it meets a
    pixel the child drew, that pixel stays as it was, so no part is ever painted over.
    """

    if self.hide_text:
        return
    if self.record_text_regions:
        flat = [
            value for item in xy for value in (item if isinstance(item, tuple) else (item,))
        ]
        x, y, end_x, end_y = flat
        count = max(1, math.ceil(max(abs(end_x - x), abs(end_y - y)) / 8))
        reach = 3 * width + 3  # the crayon line bends a little and ends in a dot
        for index in range(count):
            a, b = index / count, (index + 1) / count
            xa, xb = x + (end_x - x) * a, x + (end_x - x) * b
            ya, yb = y + (end_y - y) * a, y + (end_y - y) * b
            self._mask_text((
                min(xa, xb) - reach, min(ya, yb) - reach,
                max(xa, xb) + reach, max(ya, yb) + reach,
            ))
    picture = self._shown_picture
    flat = [value for item in xy for value in (item if isinstance(item, tuple) else (item,))]
    ends = (flat[0], flat[1]), (flat[2], flat[3])
    mark = "leader"  # one hand draws every line: its bend does not flicker from frame to frame
    if self._family == "swim":
        # On orange crayon an orange line is lost: dark crayon on a pale halo, over the drawing.
        draw.line(flat, fill=label_crayon.PAPER, width=width + 4)
        label_crayon.line(draw, *ends, width, label_crayon.CRAYON, mark)
        return
    if drawn is None or picture is None:
        label_crayon.line(draw, *ends, width, _ORANGE, mark)
        return
    reach = width + 2
    box = (
        max(math.floor(min(flat[0], flat[2])) - reach, 0),
        max(math.floor(min(flat[1], flat[3])) - reach, 0),
        min(math.ceil(max(flat[0], flat[2])) + reach, picture.width),
        min(math.ceil(max(flat[1], flat[3])) + reach, picture.height),
    )
    if box[0] >= box[2] or box[1] >= box[3]:
        label_crayon.line(draw, *ends, width, _ORANGE, mark)
        return
    before = picture.crop(box)
    label_crayon.line(draw, *ends, width, _ORANGE, mark)
    silhouette, origin = drawn
    kept = Image.new("L", before.size, 0)
    kept.paste(
        silhouette.point(lambda value: 255 if value else 0),
        (origin[0] - box[0], origin[1] - box[1]),
    )
    picture.paste(before, box[:2], kept)


def _label_landmark(
    self: LayerRenderer, draw: ImageDraw.ImageDraw, text: str, numbered: int,
    point: tuple[float, float], silhouette: Image.Image, origin: tuple[int, int],
    *, above: float | None = None, subject: Rect | None = None,
    targets: Sequence[tuple[float, float]] = (),
    reserved: Sequence[Rect] = (),
    size: int | None = None,
) -> None:
    """Place a small tag near its landmark in the nearest clear patch of the drawing; with
    ``size`` it is a part's word of that size instead (a vessel's sail)."""
    if getattr(self, "_tag_gone", False):
        return  # read already: the tag has left the picture
    x, y = point
    unit = self.size[1] / 720
    tag = size is None
    size = max(10, round(32 * unit)) if size is None else size
    font = self._part_fonts.get(size)
    if font is None:
        font = self._part_fonts[size] = story_label_font(self._font_path, size)
    selected = self._part_text(text)
    if selected is None:
        return
    label = _count_label(selected, numbered)
    box = font.getbbox(label)
    pad = max(3, round(7 * unit)) if tag else size * 0.4
    w, h = box[2] - box[0] + 2 * pad, box[3] - box[1] + 2 * pad
    options: list[tuple[tuple[bool, bool, float, float], Rect, tuple[float, float],
                        tuple[float, float]]] = []

    def judge(left: float, top: float) -> None:
        rect = self._inside_picture((left, top, left + w, top + h))
        if any(_overlaps(rect, area) for area in reserved):
            return
        start = (min(max(x, rect[0]), rect[2]), min(max(y, rect[1]), rect[3]))
        length = math.dist(start, point)
        if length < 0.5:
            return
        ox, oy = origin
        crop = (round(rect[0] - ox), round(rect[1] - oy),
                round(rect[2] - ox), round(rect[3] - oy))
        covered = 0.0
        if (
            crop[2] >= 0 and crop[0] < silhouette.width
            and crop[3] >= 0 and crop[1] < silhouette.height
        ):
            covered = sum(silhouette.crop(crop).histogram()[128:]) / (w * h)
        # A tag on the head can read as a head label even with the correct leader.
        below = above is not None and rect[3] > above + 1
        overlaps = subject is not None and (
            rect[0] < subject[2] and rect[2] > subject[0]
            and rect[1] < subject[3] and rect[3] > subject[1]
        )
        busy = 0
        shown = self._shown_picture
        if not tag and shown is not None:
            # A part's word keeps off dark pencil work in the scene (a pole, a lamp) when it can.
            patch = shown.crop(tuple(round(v) for v in rect)).convert("L")
            busy = round(10 * sum(patch.histogram()[:100]) / max(1, patch.width * patch.height))
        # What is worn is named on the right of the wearer when that is as clear as the left.
        lean = int(text in _WORN_ON and (rect[0] + rect[2]) / 2 < x)
        options.append(
            ((overlaps, below, covered, busy, lean, length), rect, start, (left - x, top - y))
        )

    # A part's word stays in its spot while the drawing there stays clear of it: a rocking vessel
    # must not make it hop from one side to the other.
    kept = None if tag else self._kept_words.get(text)
    if kept is not None:
        judge(x + kept[0], y + kept[1])
        if options and (options[0][0][1] or options[0][0][2] > _KEPT_COVER):
            options.clear()
    if not options:
        for distance in range(12, max(self.size), 12):
            gap = distance * unit
            for left, top in (
                (x - w / 2, y - gap - h), (x - w / 4, y - gap - h),
                (x - 3 * w / 4, y - gap - h), (x - w / 2, y + gap),
                (x - gap - w, y - h / 2), (x + gap, y - h / 2),
            ):
                judge(left, top)
            if any(not score[0] and not score[1] and score[2] == 0 for score, *_ in options):
                break
    if not options:
        return
    _, free, start, offset = min(options, key=lambda option: option[0])
    if not tag:
        self._kept_words[text] = offset
    for target in targets or (point,):
        self._leader(draw, (start, target), max(1, round(2 * unit)), (silhouette, origin))
        if not tag and not self.hide_text:
            # A part's word ends on a dot on the part, so it is seen what it names.
            dot = max(3, round(5 * unit))
            draw.ellipse(
                (target[0] - dot, target[1] - dot, target[0] + dot, target[1] + dot),
                fill=_DARK if self._family == "swim" else _ORANGE,
                outline=(255, 255, 255), width=max(1, round(unit)),
            )
    self._draw_pill(draw, text, label, free, font, box, pad)


# Where a word with nothing cut out for it points, as a share of the subject's box (facing left).
LESSON_WORD_SPOTS = {
    "tai": (0.18, 0.05), "mũi": (0.07, 0.33), "bánh": (0.2, 0.85),
    "mũ": (0.5, 0.06), "ống nghe": (0.5, 0.45), "đồng phục": (0.5, 0.5), "áo": (0.5, 0.45),
    # A book is held out ahead of the body, at the hand: outside the box of who holds it.
    "sách": (-0.06, 0.44),
    # The wagons are drawn behind the engine, outside the drawing's own box.
    "toa": (1.51, 0.7),  # the second one: clear of what stands behind the first
}


# What a hand holds out is beside the body whichever way the figure is said to face: its word
# must not be moved to the middle of the figure, where the head and the chest are.
_HELD_OUT: Final = frozenset({"sách"})
_BIG_EAR_SPOT: Final = (0.36, 0.21)  # an elephant's ear, as shares of its box (facing left)


def _word_spot(self: LayerRenderer, text: str) -> tuple[float, float]:
    if text == "tai" and self.big_ears:
        return _BIG_EAR_SPOT
    if text == "mũi":
        nose = rig_motion.nose_spot(self)
        if nose is not None:
            return nose
    return LESSON_WORD_SPOTS.get(text, (0.5, 0.0))


def _guessed_face_part(self: LayerRenderer, text: str, nose_told: bool = False) -> bool:
    """Whether an ear or a nose of an animal or a person was found nowhere, so that its word
    could only be put at a guessed spot: such a word is not shown.
    """

    if self._family in ("boat", "wheels", "wings"):
        return False  # a vessel's or a plane's "mũi" is its front
    if text == "tai":
        return not self.big_ears  # an elephant's ear is the flap on the side of its head
    return text == "m\u0169i" and not nose_told and rig_motion.nose_spot(self) is None


def _part_pill(
    self: LayerRenderer,
    draw: ImageDraw.ImageDraw, text: str, subject: Rect, corner: tuple[int, int],
    count: int, numbered: int,
    silhouette: Image.Image | None = None, origin: tuple[int, int] = (0, 0),
) -> None:
    if getattr(self, "_tag_gone", False):
        return  # read already: the tag has left the picture
    if not count and _guessed_face_part(self, text):
        if self._label_event is not None:
            self.report.dropped_labels.add(self._label_event)
        return
    left, top = corner
    wide, tall = self._subject.size
    right = left + wide
    # A moving tail must not pull an estimated landmark on the head along with it.
    front = self._facing in ("left", "right")
    across, down = _word_spot(self, text)
    if not front and text not in _HELD_OUT:
        across = 0.5
    elif self._facing == "right":
        across = 1 - across
    x, y = left + across * wide, top + down * tall
    if (self._family == "boat" and silhouette is not None and concept_of_part(text) is None
            and text not in ("tai", "m\u0169i")):
        # What a vessel carries above its hull (a sail) is no found part: its broad mass is.
        carried = above_hull_point(silhouette)
        if carried is not None:
            point = (origin[0] + carried[0] * silhouette.width,
                     min(origin[1] + carried[1] * silhouette.height, self.size[1] * _LABEL_FLOOR))
            self.report.label_spots.append(-1)
            # Beside the sail, not above the mast: the drawing's own box is not kept off.
            self._label_landmark(
                draw, text, numbered, point, silhouette, origin,
                size=max(10, round(self.size[1] * _PART_WORD)),
            )
        return
    y = min(y, self.size[1] * _LABEL_FLOOR)
    worn = self._part_boxes.get(PART_CONCEPTS[_WORN_ON[text]], ()) if text in _WORN_ON else ()
    if worn:
        # What is worn is no part of its own: its word points at the part that wears it.
        x = left + sum((box[0] + box[2]) / 2 for box in worn) / len(worn) * wide
        y = min(top + sum((box[1] + box[3]) / 2 for box in worn) / len(worn) * tall,
                self.size[1] * _LABEL_FLOOR)
    elif text in _WORN_ON:
        # Nothing was cut out for the part that wears it: the fixed joints say where the
        # torso (or the leg) is, else its usual place on a standing figure; never the head.
        joint = (getattr(self, "rig", None) or {}).get(_WORN_JOINT[_WORN_ON[text]])
        spot = (joint[0] / 1000, joint[1] / 1000) if joint else _WORN_SPOT[_WORN_ON[text]]
        across = spot[0] if self._facing != "right" else 1 - spot[0]
        x = left + across * wide
        y = min(top + spot[1] * tall, self.size[1] * _LABEL_FLOOR)
        worn = ((spot[0], spot[1], spot[0], spot[1]),)

    size = max(10, round(self.size[1] * _PART_WORD))
    font = self._part_fonts.get(size)
    if font is None:
        font = self._part_fonts[size] = story_label_font(self._font_path, size)
    pad = size * 0.4
    selected = self._part_text(text)
    if selected is None:
        return
    box = font.getbbox(_count_label(selected, count))
    w, h = box[2] - box[0] + 2 * pad, box[3] - box[1] + 2 * pad

    above = self._inside_picture((x - w / 2, top - h - pad, x + w / 2, top - pad))
    if text == "toa":  # low behind the engine: its word stands right over it
        low = y - 0.22 * tall
        above = self._inside_picture((x - w / 2, low - h, x + w / 2, low))
    free, spot = above, 0
    ground_part = concept_of_part(text) in _GROUND_PARTS
    if ground_part:
        y = min(subject[1] + 0.81 * (subject[3] - subject[1]), self.size[1] * _LABEL_FLOOR)
        # Beside the legs (or wheels) themselves: a tail or a head that reaches further out
        # than them must not push the word away from them.
        legs = self._part_boxes.get(PART_CONCEPTS[concept_of_part(text) or "leg"], ())
        low = min((left + box[0] * wide for box in legs), default=subject[0])
        high = max((left + box[2] * wide for box in legs), default=subject[2])
        low, high = max(low, subject[0]), min(high, subject[2])
        on_right = self.size[0] - high >= low
        side_x = high + pad if on_right else low - pad - w
        free = self._inside_picture((side_x, y - h / 2, side_x + w, y + h / 2))
        spot = 1 if on_right else 2
    elif worn:
        # Beside the subject at the height of that part, on the side with more room.
        on_right = self.size[0] - subject[2] >= subject[0]
        # A worn thing's word stands close by the part that wears it, not out at the box's edge.
        reach = 0.16 * (subject[3] - subject[1])
        if self.size[0] - (x + reach + pad) >= w:  # the right of the dot is free: use it
            on_right = True
        side_x = x + reach + pad if on_right else x - reach - pad - w
        free = self._inside_picture((side_x, y - h / 2, side_x + w, y + h / 2))
        spot = 1 if on_right else 2
    elif text == "mũi" and front:
        side_x = left - pad - w if self._facing == "left" else right + pad
        side = self._inside_picture((side_x, y - h / 2, side_x + w, y + h / 2))
        if not _overlaps(side, subject) or _overlaps(above, subject):
            free, spot = side, 2 if self._facing == "left" else 1

    start = (min(max(x, free[0]), free[2]), min(max(y, free[1]), free[3]))
    if not ground_part:
        self._leader(
            draw, (start, (x, y)), max(1, self.size[1] // 240),
            None if silhouette is None else (silhouette, origin),
        )
    self.report.label_spots.append(spot)
    self.report.label_over_subject += _overlaps(free, subject)
    self.report.label_over_taught += free[0] < x < free[2] and free[1] < y < free[3]
    self._draw_pill(draw, text, _count_label(selected, numbered), free, font, box, pad)


def _pill(self: LayerRenderer, text: str) -> tuple[tuple[float, float, float, float], float, float]:
    """The text's box, and the width and height of the pill around it."""

    pad = self.size[1] * 0.015
    box = self._font.getbbox(text)
    return box, box[2] - box[0] + 2 * pad, box[3] - box[1] + 2 * pad


def _places(self: LayerRenderer, w: float, h: float, taught: Rect, subject: Rect) -> list[Rect]:
    """Where a label may stand, the nearest to what it names first."""

    width, height = self.size
    pad = height * 0.022
    middle = (taught[0] + taught[2]) / 2
    level = (taught[1] + taught[3] - h) / 2
    floor = height * _LABEL_FLOOR
    places = (
        (middle - w / 2, min(subject[1], taught[1]) - h - pad),
        (max(subject[2], taught[2]) + pad, level),
        (min(subject[0], taught[0]) - w - pad, level),
        (middle - w / 2, taught[1] - h - pad),
        (taught[2] + pad, level),
        (taught[0] - w - pad, level),
        (width / 2 - w / 2, pad),
        (pad, pad),
        (width - w - pad, pad),
        (pad, floor - h),
        (width - w - pad, floor - h),
        (middle - w / 2, max(subject[3], taught[3]) + pad),
    )
    return [(x, y, x + w, y + h) for x, y in places]


def _inside_picture(self: LayerRenderer, rect: Rect) -> Rect:
    """``rect`` pushed into the picture, above the captions."""

    width, height = self.size
    w, h = rect[2] - rect[0], rect[3] - rect[1]
    margin = self._perch_margin
    x = min(max(rect[0], margin), width - w - margin - bool(margin))
    y = min(max(rect[1], margin), height * _LABEL_FLOOR - h)
    return (x, y, x + w, y + h)


def _spot(self: LayerRenderer, scene: LayerScene, event: Event, ms: float) -> int:
    """Where an event's label stands at an instant: one place for the whole event when one
    stays off the subject all its way, else one move to a second place. It depends on the scene
    alone, so a single frame drawn later shows the same.
    """

    key = (event.start_ms, event.label)
    if key not in self._spots:
        self._spots[key] = self._planned_spots(scene, event)
    first, moved_at, second = self._spots[key]
    return first if ms < moved_at else second


def _planned_spots(self: LayerRenderer, scene: LayerScene, event: Event) -> tuple[int, float, int]:
    """The first place, when the label moves, and the place it moves to. Places beside the
    subject come first, even with one move; a far corner only when none of them stays free.
    """

    covered = self._covered(scene, event)
    totals = [sum(row) for row in covered]
    anywhere = range(len(covered))

    def when(split: int) -> float:
        share = (split - 0.5) / (_SPOT_SAMPLES - 1)
        return event.start_ms + (event.end_ms - event.start_ms) * share

    for group in (_BESIDE, anywhere):
        free = next((place for place in group if totals[place] == 0), None)
        if free is not None:
            return free, when(_SPOT_SAMPLES), free
        cost, split, first, second = _best_move(covered, totals, group)
        if cost == 0:
            return first, when(split), second
    best = min(anywhere, key=totals.__getitem__)
    cost, split, first, second = _best_move(covered, totals, anywhere)
    if cost < totals[best]:
        return first, when(split), second
    return best, when(_SPOT_SAMPLES), best


def _covered(self: LayerRenderer, scene: LayerScene, event: Event) -> list[list[float]]:
    """For every place, how much of the subject it would cover at moments along the event."""

    _box, w, h = self._pill(event.label)
    width, height = self.size
    moments: list[list[float]] = []
    for step in range(_SPOT_SAMPLES):
        share = step / (_SPOT_SAMPLES - 1)
        ms = event.start_ms + (event.end_ms - 1 - event.start_ms) * share
        x, base = self._way(scene, ms)
        half = self._subject.width / 2
        feet = base * height
        top = feet - self._subject.height - self._bob(scene)
        shown = (x * width - half, top, x * width + half, feet)
        found = []
        for place in self._places(w, h, shown, shown):
            rect = self._inside_picture(place)
            across = max(0.0, min(rect[2], shown[2]) - max(rect[0], shown[0]))
            down = max(0.0, min(rect[3], shown[3]) - max(rect[1], shown[1]))
            found.append(across * down)
        moments.append(found)
    return [list(row) for row in zip(*moments, strict=True)]


def _label(
    self: LayerRenderer,
    draw: ImageDraw.ImageDraw,
    text: str,
    taught: Rect,
    subject: Rect,
    *,
    joined: bool = True,
    spot: int | None = None,  # the place to keep, pushed inside the picture
    reserve: Rect | None = None,  # space for the ring through the whole label
    drawn: tuple[Image.Image, tuple[int, int]] | None = None,  # the drawing: lines keep off it
    target: tuple[float, float] | None = None,
) -> None:
    """A pill with one word or short phrase: off the drawing when there is room, never on what
    is taught.

    A short line joins it to the part it names.
    """
    if getattr(self, "_tag_gone", False):
        return  # read already: the tag has left the picture

    width, height = self.size
    pad = height * 0.015
    selected = self._part_text(text)
    if selected is None:
        return
    box, w, h = self._pill(selected)
    font = self._font
    said = self._label_event
    about_subject = joined and drawn is not None and (
        taught == subject or (said is not None and said.template in ("use", "change", "compare", "move"))
    )
    if about_subject:
        # What the whole subject does ("bơi"): a bigger word, joined to the body by a line.
        size = max(10, round(height * _ACTION_WORD))
        font = self._part_fonts.get(size)
        if font is None:
            font = self._part_fonts[size] = story_label_font(self._font_path, size)
        box = font.getbbox(selected)
        w, h = box[2] - box[0] + 2 * pad, box[3] - box[1] + 2 * pad
    middle = (taught[0] + taught[2]) / 2
    floor = height * _LABEL_FLOOR
    rects = self._places(w, h, reserve or taught, subject)
    concept = concept_of_part(text)
    if concept == "wheel" or (concept == "leg" and self._walking_bird):
        # Wheels run on the ground: their word stands beside them, at their height, not over the
        # roof of what rolls on them. So does the word for a bird's legs: from above its body the
        # line to them would be lost behind it.
        rects = rects[1:3] + rects[:1] + rects[3:]
        spot = None
    kept = None if spot is None else self._inside_picture(rects[spot])
    if kept is not None and taught != subject and _overlaps(kept, taught):
        kept = None
    margin = self._perch_margin
    fits = [
        r for r in rects
        if r[0] >= margin and r[1] >= margin
        and r[2] <= width - margin - bool(margin) and r[3] <= floor
    ]
    free = kept or next(
        (r for r in fits if not _overlaps(r, subject) and not _overlaps(r, taught)), None
    )
    if kept is not None and _overlaps(kept, subject):
        self.report.label_over_subject += 1
        self.report.label_over_taught += _overlaps(kept, taught)
    if free is None:
        free = next((r for r in fits if not _overlaps(r, taught)), None)
        if free is None:
            fallback = (pad, pad, pad + w, pad + h)
            free = fits[0] if fits else self._inside_picture(fallback) if margin else fallback
            self.report.label_over_taught += 1
        self.report.label_over_subject += 1
    self.report.label_spots.append(
        spot if kept is not None else rects.index(free) if free in rects else -1
    )
    if joined and taught != subject and not about_subject:
        start = (
            min(max(middle, free[0]), free[2]),
            min(max((taught[1] + taught[3]) / 2, free[1]), free[3]),
        )
        end = target or (
            min(max(start[0], taught[0]), taught[2]),
            min(max(start[1], taught[1]), taught[3], floor),
        )
        self._leader(draw, (start, end), max(1, height // 240), drawn)
    if about_subject:
        centre = ((subject[0] + subject[2]) / 2, (subject[1] + subject[3]) / 2)
        start = (min(max(centre[0], free[0]), free[2]), min(max(centre[1], free[1]), free[3]))
        # Point at the body's near edge (a little inside), not at the middle of the body.
        inset_x = 0.08 * (subject[2] - subject[0])
        inset_y = 0.08 * (subject[3] - subject[1])
        edge = (
            min(max(start[0], subject[0] + inset_x), subject[2] - inset_x),
            min(max(start[1], subject[1] + inset_y), subject[3] - inset_y),
        )
        self._leader(draw, (start, edge), max(1, height // 240), drawn)
    self._draw_pill(draw, text, selected, free, font, box, pad)


def _names_part(event: Event) -> bool:
    """Whether ``event``'s tag names a part of the drawing. A move badge that says no movement
    (the sail of a boat, the fin of a fish) names one."""

    return event.template in _TAUGHT or (
        event.template == "move" and event.label not in MOVE_WORDS
    )


def _part_text(self: LayerRenderer, text: str) -> str | None:
    event = self._label_event
    if (self.expected_drawn_text is not None and event is not None
            and event.template in ("use", "change", "compare")
            and text != self.expected_drawn_text.subject):
        self.report.dropped_labels.add(event)
        return None
    if self.expected_drawn_text is None or event is None or not _names_part(event):
        return text
    if text not in self._selected_labels:
        words = (
            part_vocabulary(self.expected_drawn_text.subject_part_words)
            if self._plant else PART_WORDS
        )
        self._selected_labels[text] = select_drawn_part_label(
            text, self.text_scene, self.expected_drawn_text, words,
        )
    label = self._selected_labels[text]
    if label is None:
        self.report.dropped_labels.add(event)
    return label


def _mask_text(self: LayerRenderer, box: Rect) -> None:
    if not self.record_text_regions:
        return
    left, top, right, bottom = box
    # Pillow includes the last pixel of shapes, and clips at the picture edge.
    bounds = (
        max(0, math.floor(left)), max(0, math.floor(top)),
        min(self.size[0], math.ceil(right) + 1), min(self.size[1], math.ceil(bottom) + 1),
    )
    if bounds[0] < bounds[2] and bounds[1] < bounds[3]:
        frame = round(self._text_ms * self.fps / 1000)
        self.report.text_mask_regions.append(TextMaskRegion(
            frame * 1000 / self.fps, (frame + 1) * 1000 / self.fps, bounds,
        ))


def _text_ellipse(
    self: LayerRenderer,
    draw: ImageDraw.ImageDraw, box: Rect, *, fill: str | tuple[int, int, int], width: int,
) -> None:
    if not self.hide_text:
        draw.ellipse(box, fill=fill, outline=_ORANGE, width=width)
        self._mask_text(box)


def _record_text(
    self: LayerRenderer, kind: str, text: str, box: Rect, *, numeric_badge: bool = False,
) -> None:
    start = self._text_ms
    self.report.drawn_text.append(
        DrawnText(
            kind, text, self.text_scene, start, start + 1000 / self.fps, box, numeric_badge,
        )
    )


def _draw_number(
    self: LayerRenderer, draw: ImageDraw.ImageDraw, point: tuple[float, float], number: int,
    font: ImageFont.FreeTypeFont, color: tuple[int, int, int],
) -> None:
    if self.hide_text:
        return
    text = str(number)
    draw.text(point, text, font=font, fill=color, anchor="mm")
    left, top, right, bottom = font.getbbox(text, anchor="mm")
    x, y = point
    bounds = (x + left, y + top, x + right, y + bottom)
    self._record_text("count", text, bounds, numeric_badge=True)
    self._mask_text(bounds)


def _draw_pill(
    self: LayerRenderer, draw: ImageDraw.ImageDraw, text: str, shown_text: str, free: Rect,
    font: ImageFont.FreeTypeFont, box: tuple[float, float, float, float], pad: float,
) -> None:
    if self.hide_text:
        return
    # A paper tag with a wobbly crayon rim and the word in dark crayon: hand-made, like the
    # picture it lies on. The tag reaches a little past its box, as a hand overshoots a line.
    unit = max(1.0, self.size[1] / 240)
    grow = round(2 * unit)
    left, top = round(free[0]) - grow, round(free[1]) - grow
    size = (
        max(8, round(free[2] - free[0]) + 2 * grow), max(8, round(free[3] - free[1]) + 2 * grow),
    )
    paper, shape = label_crayon.tag(shown_text, size, unit)
    draw.bitmap((left, top), shape, fill=label_crayon.PAPER)
    picture = self._shown_picture
    if picture is not None and getattr(draw, "im", None) is picture.im:
        picture.paste(paper, (left, top), shape)
    at = (free[0] + pad - box[0], free[1] + pad - box[1])
    draw.text(at, shown_text, font=font, fill=label_crayon.CRAYON)
    event = self._label_event
    kind = "invitation" if event is None else event.template
    if kind in ("use", "change", "compare"):
        kind = "subject" if self.expected_drawn_text is not None else "name"
    elif event is not None and kind == "move" and _names_part(event):
        kind = "part"
    self._record_text(kind, shown_text, free)
    self._mask_text((left, top, left + size[0], top + size[1]))
    self.report.labels += 1
    self.report.texts.add(text)


def _number_sizes(self: LayerRenderer) -> tuple[float, float]:
    """The radius of a number and the gap around it."""

    radius = max(11.0, self.size[1] * 0.044)
    return radius, radius * 0.3


def _numbers_below(self: LayerRenderer, boxes: Sequence[Box]) -> bool:
    return sum((box[1] + box[3]) / 2 for box in boxes) / len(boxes) >= _ABOVE


def _room_for_numbers(self: LayerRenderer, scene: LayerScene) -> int:
    """How far the subject is raised so that a row of numbers fits under it all scene."""

    radius, gap = self._number_sizes()
    if self._setting is None:
        base, top = self._home[1] + self._subject.height, self._home[1]
    else:
        base = sum(self._level()) * self.size[1]
        top = math.floor(base - self._subject.height)
    wanted = 0.0
    for event in scene.events:
        if (
            event.template == "count"
            and not self._leg_count(event)
            and event.boxes
            and self._side_of(event.boxes) is None  # a column beside needs no room under
            and self._numbers_below(event.boxes)
        ):
            wanted = max(wanted, base + 2 * (radius + gap) - self.size[1] * _LABEL_FLOOR)
    return max(0, min(math.ceil(wanted), top))


def _number_row(
    self: LayerRenderer, parts: Sequence[Rect], boxes: Sequence[Box], shown: Rect
) -> list[tuple[float, float]]:
    """A place for every piece's number, in one row beside the drawing, in the pieces' order."""

    width, height = self.size
    radius, gap = self._number_sizes()
    under = shown[3] + gap + radius
    over = shown[1] - gap - radius
    fits_under = under + radius <= height * _LABEL_FLOOR + 1
    margin = self._perch_margin
    fits_over = over - radius >= margin
    if self._numbers_below(boxes):
        level = under if fits_under else over if fits_over else None
    else:
        level = over if fits_over else under if fits_under else None
    if level is None:  # no room on either side: kept in the frame, over the drawing
        level = min(max(under, radius + margin), height * _LABEL_FLOOR - radius)
    step = 2 * radius + gap
    across: list[float] = []
    for left, _top, right, _bottom in parts:
        wanted = max((left + right) / 2, radius + margin)
        across.append(wanted if not across else max(wanted, across[-1] + step))
    limit = width - radius - margin - bool(margin)
    for index in range(len(across) - 1, -1, -1):  # back inside the frame, keeping the order
        across[index] = min(across[index], limit)
        limit = across[index] - step
    return [(x, level) for x in across]


def _side_of(self: LayerRenderer, boxes: Sequence[Box]) -> str | None:
    """``left`` or ``right`` when the pieces lie one over another at that side of the drawing,
    where a row of numbers under them would put two numbers on one piece.
    """

    if not stacked(boxes):
        return None
    middle = sum(box[0] + box[2] for box in boxes) / (2 * len(boxes))
    return "left" if middle < _SIDE else "right" if middle > 1 - _SIDE else None


def _number_column(
    self: LayerRenderer, parts: Sequence[Rect], side: str, shown: Rect
) -> list[tuple[float, float]] | None:
    """A place for every piece's number beside the drawing, about level with its piece;
    ``None`` when that side has no room.
    """

    width, height = self.size
    radius, gap = self._number_sizes()
    x = shown[0] - gap - radius if side == "left" else shown[2] + gap + radius
    step = 2 * radius + gap
    floor = height * _LABEL_FLOOR - radius
    margin = self._perch_margin
    top = radius + margin
    if not top <= x <= width - top - bool(margin) or top + step * (len(parts) - 1) > floor:
        return None
    order = sorted(range(len(parts)), key=lambda index: parts[index][1] + parts[index][3])
    wanted = [(parts[index][1] + parts[index][3]) / 2 for index in order]
    levels = [wanted[0]]
    for level in wanted[1:]:
        levels.append(max(level, levels[-1] + step))
    # Spread about the middle of the pieces, then kept inside the frame.
    lift = (sum(levels) - sum(wanted)) / len(levels)
    lift = max(min(lift, levels[0] - top), levels[-1] - floor)
    places = [(x, 0.0)] * len(parts)
    for index, level in zip(order, levels, strict=True):
        places[index] = (x, level - lift)
    return places


# ------------------------------------------------------------- templates
def _part_source(
    self: LayerRenderer, box: Box, label: str, bent: Sequence[tuple[Bend, Source]],
) -> Source | None:
    """Find the warp of the piece corresponding to a teaching box in the original drawing."""

    posed = self._part_piece(box, label, bent)
    return None if posed is None else posed[1]


def _near_piece(
    self: LayerRenderer, piece: Bend, source: Source, corner: tuple[int, int],
    window: tuple[int, int, int, int], pad: int,
) -> Image.Image | None:
    """Over ``window`` of the frame: white where the posed ``piece`` or its close surroundings
    are, black over the rest of the drawing. Read on a coarse grid through the piece's warp.
    """

    if self._part_angle:
        return None
    key = id(piece)
    if key not in self._piece_surroundings:
        alpha = piece.image.split()[-1].point(lambda value: 255 if value else 0)
        grown = Image.new("L", (alpha.width + 4 * pad, alpha.height + 4 * pad), 0)
        grown.paste(alpha, (2 * pad, 2 * pad))
        self._piece_surroundings[key] = grown.filter(ImageFilter.MaxFilter(2 * (pad // 2) + 1))
    grown = self._piece_surroundings[key]
    pixels = grown.load()
    wide, tall = window[2] - window[0], window[3] - window[1]
    if wide <= 0 or tall <= 0:
        return None
    grid = 4
    columns, rows = wide // grid + 2, tall // grid + 2
    coarse = Image.new("L", (columns, rows), 0)
    marks = coarse.load()
    left, top = piece.origin[0] - 2 * pad, piece.origin[1] - 2 * pad
    for row in range(rows):
        for column in range(columns):
            u, v = source(
                window[0] + column * grid - corner[0], window[1] + row * grid - corner[1],
            )
            at = (round(u - left), round(v - top))
            if 0 <= at[0] < grown.width and 0 <= at[1] < grown.height and pixels[at]:
                marks[column, row] = 255
    fine = coarse.resize((columns * grid, rows * grid), Image.Resampling.BILINEAR)
    return fine.crop((grid // 2, grid // 2, grid // 2 + wide, grid // 2 + tall))


def _part_piece(
    self: LayerRenderer, box: Box, label: str, bent: Sequence[tuple[Bend, Source]],
) -> tuple[Bend, Source] | None:
    """The bent piece corresponding to a teaching box in the original drawing, and its warp."""

    concept = concept_of_part(label)
    width, height = self._subject.size
    left, top, right, bottom = (
        box[0] * width, box[1] * height, box[2] * width, box[3] * height,
    )
    for piece, source in bent:
        if piece.kind != concept:
            continue
        x, y = piece.origin
        shared = max(0.0, min(right, x + piece.image.width) - max(left, x)) * max(
            0.0, min(bottom, y + piece.image.height) - max(top, y)
        )
        if shared > 0.5 * (right - left) * (bottom - top):
            return piece, source
    return None


def _part_point(
    self: LayerRenderer, x: float, y: float, corner: tuple[int, int], source: Source | None,
) -> tuple[float, float]:
    width, height = self._subject.size
    u, v = x * width, y * height
    x, y = u, v
    if source is not None:
        # The image warp maps back to the drawing. Invert at the anchor using the same warp.
        for _ in range(8):
            sx, sy = source(x, y)
            x, y = x + u - sx, y + v - sy
    if self._part_angle:
        angle = math.radians(self._part_angle)
        dx, dy = x - width / 2, y - height / 2
        x = width / 2 + math.cos(angle) * dx + math.sin(angle) * dy
        y = height / 2 - math.sin(angle) * dx + math.cos(angle) * dy
    return corner[0] + x, corner[1] + y


def _part_rect(
    self: LayerRenderer, box: Box, corner: tuple[int, int], source: Source | None,
) -> Rect:
    left, top, right, bottom = rig_motion.part_now(self, box)
    points = [
        self._part_point(x, y, corner, source)
        for x in (left, (left + right) / 2, right)
        for y in (top, (top + bottom) / 2, bottom)
    ]
    xs, ys = zip(*points, strict=True)
    return min(xs), min(ys), max(xs), max(ys)
