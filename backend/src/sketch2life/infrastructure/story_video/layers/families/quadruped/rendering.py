"""Legged-walker traits of the layer renderer: walk planning, crossings, leg counting badges, feet
and snout landmarks.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Final

from PIL import Image, ImageChops, ImageDraw, ImageFilter

from sketch2life.domain.layer_rig import (
    STEP_SECONDS,
    Walk,
    concept_of_part,
    plan_crossing,
    plan_walk,
)
from sketch2life.domain.layer_scene import Box, Event, LayerScene
from sketch2life.infrastructure.story_video.layers.core.bend import (
    BIRD_WALK,
    WALKING_RIGS,
    Bend,
    BendingRig,
    Source,
)
from sketch2life.infrastructure.story_video.layers.core.cutout import pieces_of
from sketch2life.infrastructure.story_video.layers.core.render_shared import (
    _COUNT_HOLD_MS,
    _INK,
    _LEG_STEP_MS,
    _SAFE,
    _SETTLE_MS,
    Rect,
    _Crossing,
    _ease,
)
from sketch2life.infrastructure.story_video.layers.core.setting import is_toy
from sketch2life.infrastructure.story_video.layers.scene.set_pieces import (
    ground_contacts,
)
from sketch2life.infrastructure.story_video.layers.scene.verbs import PACES
from sketch2life.infrastructure.story_video.typography import (
    story_label_font,
)

if TYPE_CHECKING:
    from sketch2life.infrastructure.story_video.layers.scene.renderer import LayerRenderer



_COUNT_STEP_MS: Final = 220

_LEG_FADE_MS: Final = 250
_BADGE_FLOOR: Final = 0.862

_STAGE_STEP_SECONDS: Final = 0.75  # shorter steps in time keep a small subject moving visibly
_BIRD_STEP_SECONDS: Final = 0.60

_WALK_BOB: Final = 2.5
_LEGS_BOB: Final = 4.5  # a four-legged walker rises this much (pixels at 720 lines) with each step

_FOOT_SHADOW: Final = 90
_FOOT_SHADOW_LIFT: Final = 14.0

_PERSON_SEEN: Final = 0.5  # of a person's width still in the picture at the cut
_WHEELS_SEEN: Final = 0.3  # of a vehicle's width: still in the picture at the cut


def _leg_length(self: LayerRenderer) -> float:
    """The length of the drawn legs, in pixels of the subject as it is shown."""

    rig = self._rig
    if isinstance(rig, BendingRig):
        lengths = [piece.length for piece in rig.pieces if piece.kind == "leg"]
        if lengths:
            return max(lengths)
    return 0.3 * self._subject.height


def _walk_rise(self: LayerRenderer, rig: BendingRig, walk: Walk, seconds: float) -> float:
    height = (_LEGS_BOB if rig.family == "legs" else _WALK_BOB) * self.size[1] / 720
    if rig.family == BIRD_WALK:
        height = min(height, 0.05 * rig.leg_length)
        if rig.short_legged_bird:
            height = min(6.0 * self.size[1] / 360, 0.30 * rig.leg_length)
    return height * walk.rise(seconds)

# What a limb on the head does standing where the walker has gone to, how far into the telling
# of it the walker is there at the latest, and the quicker steps it may take to be.
_DONE_STANDING: Final = frozenset({"drink", "mouth", "spray"})
_THERE_BY: Final = 0.3
_BRISKER_STEPS: Final = (0.6, 0.5, 0.4)


def _plan_stage_walk(self: LayerRenderer, scene: LayerScene) -> list[tuple[float, float, Walk]]:
    """Steps for the part of the scene in which a subject with legs goes across."""

    rig = self._rig
    setting = self._setting
    if rig is None or rig.family not in WALKING_RIGS or setting is None:
        return []
    first, ground = self._route(scene, 0)
    end, level = self._route(scene, self._last_ms(scene))
    direction = -1 if setting.mirrored else 1
    distance = direction * (end - first) * self.size[0]
    if setting.stage.action in ("stay", "bob", "wag") or distance <= 0:
        return []
    distance = self._clear_of_food(first * self.size[0], direction, distance)
    if setting.travel:
        return self._plan_spoken_walks(distance)
    wait = _SETTLE_MS if abs(ground - level) > 0.005 else 0
    start = max(self._action_time(scene, self._after * scene.duration_ms), wait)
    last = self._last_ms(scene)
    stop = last if self._exit_start is None else self._action_time(scene, self._exit_start)
    if setting.stage.action == "enter":
        stop = min(stop, max(3_600, 0.78 * last))
    walk = plan_walk(
        distance=distance, duration=(stop - start) / 1000,
        legs=rig.leg_count, leg_length=rig.leg_length,
        step_seconds=_BIRD_STEP_SECONDS if rig.family == BIRD_WALK else _STAGE_STEP_SECONDS,
    )
    if rig.family == BIRD_WALK:
        return [] if walk is None else [(start, 0.0, walk)]
    told = [span for span in self._limb_spans if span[2] in _DONE_STANDING]
    if walk is not None and told and setting.stage.action == "go_to":
        # What the words tell its limb to do there it does standing (it drinks at the water):
        # it steps out, as briskly as it must and no more, to be there while that is told.
        due = (told[0][0] + _THERE_BY * (told[0][1] - told[0][0]) - start) / 1000
        for step in _BRISKER_STEPS:
            if walk.moving_seconds <= due:
                break
            brisk = plan_walk(
                distance=distance, duration=(stop - start) / 1000,
                legs=rig.leg_count, leg_length=rig.leg_length, step_seconds=step,
            )
            if brisk is not None and brisk.distance >= walk.distance - 1:
                walk = brisk
    obstacle = any(thing.name in ("puddle", "fallen_leaves", "dry_branch", "seaweed")
                   for thing in setting.things)
    if (obstacle and (walk is None or walk.distance < distance - 1)
            and distance >= 2 and rig.leg_length > 0):
        walk = plan_crossing(
            distance=distance, duration=(stop - start) / 1000,
            legs=rig.leg_count, leg_length=rig.leg_length,
        )
    return [] if walk is None else [(start, 0.0, walk)]


def _plan_spoken_walks(
    self: LayerRenderer, distance: float, *, whole: bool = False, until: float | None = None,
) -> list[tuple[float, float, Walk]]:
    """A walk for each stretch of the scene in which the words say the subject travels. Its
    steps are as long as the pace asks; a way too long for such steps is gone in quicker ones.
    ``until`` lets the last stretch go on to then: a way home is walked at a walk.
    """

    rig = self._rig
    setting = self._setting
    assert rig is not None and setting is not None
    travel = list(setting.travel)
    if until is not None and travel and until > travel[-1][1]:
        travel[-1] = (travel[-1][0], round(until), travel[-1][2])
    weight = sum(PACES[pace][0] * (end - start) for start, end, pace in travel)
    walks: list[tuple[float, float, Walk]] = []
    walked = 0.0
    for start, end, pace in travel:
        way = distance * PACES[pace][0] * (end - start) / weight
        seconds = (end - start) / 1000
        walk = plan_walk(
            distance=way, duration=seconds, legs=rig.leg_count, leg_length=rig.leg_length,
            step_seconds=PACES[pace][1],
        )
        if rig.family == BIRD_WALK:
            fixed = self._bird_crossing_walk(rig, way, seconds, whole=True)
            if fixed is not None:
                walk = fixed
            elif walk is None:
                walk = self._bird_crossing_walk(
                    rig, min(way, rig.leg_length * seconds * .6), seconds,
                )
        elif (walk is None or walk.distance < way - 1) and way >= 2 and rig.leg_length > 0:
            walk = plan_crossing(
                distance=way, duration=seconds, legs=rig.leg_count,
                leg_length=rig.leg_length,
            )
        if walk is not None:
            walks.append((float(start), walked, walk))
            walked += walk.distance
    return walks


def _plan_walks(self: LayerRenderer, scene: LayerScene) -> list[tuple[int, float, Walk]]:
    """A walk for each movement over the ground, as far as there is room ahead."""

    rig = self._rig
    if rig is None or rig.family not in WALKING_RIGS:
        return []
    left = self._home[0]
    room = left if rig.facing == "left" else self.size[0] - left - self._subject.width
    room -= self.size[0] * (_SAFE + 0.04)  # a stretched leg stays in the safe area too
    walks: list[tuple[int, float, Walk]] = []
    walked = 0.0
    for event in scene.events:
        if event.template != "move" or event.motion != "travel":
            continue
        walk = plan_walk(
            distance=room - walked,
            duration=(event.end_ms - event.start_ms) / 1000,
            legs=rig.leg_count,
            leg_length=rig.leg_length,
            step_seconds=_BIRD_STEP_SECONDS if rig.family == BIRD_WALK else STEP_SECONDS,
        )
        if walk is not None:
            walks.append((event.start_ms, walked, walk))
            walked += walk.distance
    return walks


def _crossing(
    self: LayerRenderer, scene: LayerScene, start: float, end: float, *, enter: bool, limit: float,
) -> _Crossing | None:
    seam = end if enter else start
    layer, x, _y, _corner = self._pose(scene, seam, limit)
    anchor = x + layer.width / 2
    setting = self._setting
    assert setting is not None
    facing = self._facing
    leftward = facing == "left" if facing in ("left", "right") else setting.mirrored
    direction = -1 if leftward else 1
    rig = self._rig
    edge = 0 if (direction > 0) == enter else self.size[0]
    # Measure the pose at the cut, excluding the transparent padding of the rig.
    cut_ms = start if enter else end
    cut_layer = self._parts(None, 0.0, cut_ms / 1000, 0.0, 0.0, 0.0, None)
    cut_box = cut_layer.getbbox() or (0, 0, cut_layer.width, cut_layer.height)
    left, _top, right, _bottom = cut_box
    if rig is not None and rig.family == "wheels":
        left, right = 0, cut_layer.width  # the wheels can turn past the resting silhouette
    edge_pixel = right if edge == 0 else left
    outside = edge + cut_layer.width / 2 - edge_pixel + (-1 if edge == 0 else 1)
    if self._family == "wheels":
        # A vehicle too is still partly in the picture at the cut: an empty road reads as a
        # picture with nobody in it.
        seen = _WHEELS_SEEN * (right - left)
        outside += seen if edge == 0 else -seen
    if self._family == "person":
        # A person is still seen at the cut, half in at the edge it leaves by and half in at the
        # edge it comes by: the picture is never left empty between two scenes.
        seen = _PERSON_SEEN * (right - left)
        outside += seen if edge == 0 else -seen
    push = self._pushes[0 if enter else 1]
    if push is not None and push.ground and rig is not None and rig.family == "legs":
        # It walks on and the picture goes by: one walk through the cut, from where this
        # scene has it to where the next one does, over a full picture of ground.
        tick = 1000 / self.fps
        before, after = push.span
        first, last = (push.centre[0], anchor) if enter else (anchor, push.centre[0])
        walk = plan_crossing(
            distance=max(self.size[0] + direction * (last - first), 1.0),
            duration=(before + tick + after) / 1000,
            legs=rig.leg_count, leg_length=rig.leg_length,
        )
        return _Crossing(
            start, end, first, last, self._feet_now, walk, way=direction,
            offset=(before + tick) / 1000 if enter else 0.0,
        )
    if not enter and scene.is_last and rig is not None and rig.family == "legs":
        # The story ends as it goes: it stops by the side of the picture, whole, head and all,
        # so the picture is not left empty.
        gap = _SAFE * self.size[0]
        outside = (
            min(anchor, gap - left + cut_layer.width / 2) if edge == 0
            else max(anchor, edge - gap - right + cut_layer.width / 2)
        )
        # A toy that lies ahead is where it ends: it stops before it, never over it.
        for thing in setting.things:
            bounds = thing.picture.getchannel("A").getbbox()
            if bounds is None or not is_toy(thing.name):
                continue
            if edge == 0 and thing.corner[0] + bounds[0] < anchor:
                stop = thing.corner[0] + bounds[2] + gap / 2 - left + cut_layer.width / 2
                outside = min(anchor, max(outside, stop))
            elif edge != 0 and thing.corner[0] + bounds[2] > anchor:
                stop = thing.corner[0] + bounds[0] - gap / 2 - right + cut_layer.width / 2
                outside = max(anchor, min(outside, stop))
    first, last = (outside, anchor) if enter else (anchor, outside)
    walk = None if rig is None or rig.family != "legs" else plan_crossing(
        distance=abs(last - first), duration=(end - start) / 1000,
        legs=rig.leg_count, leg_length=rig.leg_length,
    )
    if rig is not None and rig.family == BIRD_WALK:
        walk = self._bird_crossing_walk(rig, abs(last - first), (end - start) / 1000)
    return _Crossing(start, end, first, last, self._feet_now, walk)


# ------------------------------------------------------------- numbers
def _leg_count(self: LayerRenderer, event: Event) -> bool:
    return (
        self._on_ground and event.template == "count"
        and concept_of_part(event.label) == "leg"
    )


def _find_legs(self: LayerRenderer, count: int) -> tuple[Box, ...]:
    """Recover distinct feet from the lower silhouette when the reader supplied no boxes."""
    if count not in self._leg_boxes:
        width, height = self._subject.size
        solid = self._subject.getchannel("A").point(lambda value: 255 if value >= 128 else 0)
        boxes: tuple[Box, ...] = ()
        levels: tuple[float, ...] = (0.62, 0.66, 0.70, 0.74, 0.78)
        if self._bird:
            levels += (0.82, 0.86, 0.90)
        max_width = (0.23 if self._bird else 0.19) * width
        for share in levels:
            y = round(share * height)
            feet = solid.crop((0, y, width, height))
            found = sorted(
                box for part in pieces_of(feet, 0.15)
                if (box := part.getbbox()) is not None
                and box[1] <= 1 and box[3] + y >= 0.83 * height
                and box[2] - box[0] < max_width
            )
            if len(found) == count:
                boxes = tuple(
                    (left / width, y / height, right / width, (bottom + y) / height)
                    for left, _, right, bottom in found
                )
                break
        self._leg_boxes[count] = boxes
    return self._leg_boxes[count]


def _leg_timing(self: LayerRenderer, event: Event) -> tuple[float, float]:
    """Time of the final badge and the end of the one-second hold."""
    start, end = event.start_ms, event.end_ms
    fade = min(_LEG_FADE_MS, max(0.0, end - start - _COUNT_HOLD_MS) / 2)
    window = end - start
    hold = (_COUNT_HOLD_MS if window >= _COUNT_HOLD_MS + _LEG_STEP_MS
            else min(window / 3, 200))
    last = min(start + (event.count - 1) * _LEG_STEP_MS, end - hold - fade)
    if event.spoken_end_ms is not None:
        last = min(last, event.spoken_end_ms - 1000 / self.fps)
    last = max(start, last)
    return last, last + hold


def _leg_opacity(self: LayerRenderer, event: Event, ms: float) -> float:
    _last, hold_until = self._leg_timing(event)
    fade = min(_LEG_FADE_MS, event.end_ms - hold_until)
    return 1.0 if ms <= hold_until else _ease(1 - (ms - hold_until) / max(fade, 1))


def _leg_badges(
    self: LayerRenderer,
    picture: Image.Image, event: Event, ms: float, shown: Rect, corner: tuple[int, int],
    bent: Sequence[tuple[Bend, Source]],
) -> None:
    opacity = self._leg_opacity(event, ms)
    if opacity == 0 or self.hide_text:
        return
    numbered = self._numbered(event, ms)
    overlay = Image.new("RGBA", picture.size)
    draw = ImageDraw.Draw(overlay)
    width, height = self.size
    unit = height / 720
    feet = [
        self._foot_point(box, corner, self._part_source(box, event.label, bent))
        for box in event.boxes
    ]
    spacing = min((abs(a[0] - b[0]) for a, b in zip(feet, feet[1:], strict=False)),
                  default=width)
    gap = max(2, round(4 * unit))
    radius = max(1, min(round(20 * unit), (spacing - gap) / 2,
                        (height * _BADGE_FLOOR - max(y for _, y in feet) - gap) / 2))
    self.report.number_radius = radius
    size = max(1, round(radius * 1.4))
    if size not in self._part_fonts:
        self._part_fonts[size] = story_label_font(self._font_path, size)
    side = max(1, self._perch_margin + 1)
    places = [
        (min(max(x, radius + side), width - radius - side),
         min(max(foot_y for _, foot_y in feet) + gap + radius,
             height * _BADGE_FLOOR - radius))
        for x, y in feet
    ]
    for number, (x, y) in enumerate(places[:numbered], 1):
        foot_x, foot_y = feet[number - 1]
        if y - radius > foot_y:
            line_end = (foot_x, foot_y)
            self._leader(ImageDraw.Draw(picture), ((x, y - radius), line_end),
                         max(1, round(unit)), None)
        self._text_ellipse(
            draw, (x - radius, y - radius, x + radius, y + radius),
            fill="white", width=max(1, round(2 * unit)),
        )
        self._draw_number(draw, (x, y), number, self._part_fonts[size], _INK)
        self.report.number_places[number] = (x, y)
        self.report.number_points[number] = feet[number - 1]
        if number not in self.report.numbers_shown:
            self.report.numbers_shown.append(number)

    size = max(10, round(32 * unit))
    if size not in self._part_fonts:
        self._part_fonts[size] = story_label_font(self._font_path, size)
    font = self._part_fonts[size]
    label = self._part_text(event.label)
    box = font.getbbox(label or event.label)
    pad = max(3, round(5 * unit))
    w, h = box[2] - box[0] + 2 * pad, box[3] - box[1] + 2 * pad
    # Leave room for the complete badge row so the tag stays put as numbers appear.
    # The word stands beside the legs themselves: a tail or a head that reaches further out
    # than the legs must not push it away from them.
    legs = [
        self._part_rect(box, corner, self._part_source(box, event.label, bent))
        for box in event.boxes
    ]
    beside = (
        max(shown[0], min(leg[0] for leg in legs)), min(shown[2], max(leg[2] for leg in legs)),
    ) if legs else (shown[0], shown[2])
    left = min(beside[0], min(x for x, _ in places) - radius)
    right = max(beside[1], max(x for x, _ in places) + radius)
    level = min(y for _, y in feet) - h + gap
    if right + pad + w <= width:
        x = right + pad
    elif left >= pad + w:
        x = left - pad - w
    else:
        x = (left + right - w) / 2
        level = min(shown[1], min(y for _, y in places) - radius) - h - pad
    if level >= 0 and label is not None:
        free = self._inside_picture((x, level, x + w, level + h))
        self._draw_pill(draw, label, label, free, font, box, pad)
        self.report.leg_word_gap = max(free[0] - beside[1], beside[0] - free[2], 0.0)
    picture.paste(overlay, (0, 0), overlay.getchannel("A").point(
        lambda value: round(value * opacity)
    ))


def _foot_point(
    self: LayerRenderer, box: Box, corner: tuple[int, int], source: Source | None,
) -> tuple[float, float]:
    width, height = self._subject.size
    left, top, right, bottom = (round(value * side) for value, side in
                                zip(box, (width, height, width, height), strict=True))
    sole = self._subject.crop((left, top, right, bottom)).getchannel("A")
    bounds = sole.point(lambda value: 255 if value >= 128 else 0).getbbox()
    if bounds:
        toe = sole.crop((0, max(0, bounds[3] - 3), sole.width, bounds[3])).getbbox()
        if toe:
            return self._part_point(
                (left + (toe[0] + toe[2]) / 2) / width, (top + bounds[3]) / height,
                corner, source,
            )
    return self._part_point((box[0] + box[2]) / 2, box[3], corner, source)


def _face_landmark(self: LayerRenderer, name: str) -> tuple[float, float]:
    """Use a visible pink nose in the head, otherwise a point inside the head."""
    if name in self._face_points:
        return self._face_points[name]
    width, height = self._subject.size
    heads = self._part_boxes.get("đầu", ())
    if heads:
        left, top, right, bottom = max(heads, key=lambda b: (b[2]-b[0]) * (b[3]-b[1]))
    elif self._facing == "right":
        left, top, right, bottom = .5, 0., 1., .65
    else:
        left, top, right, bottom = 0., 0., .5 if self._facing == "left" else 1., .65
    area = (int(left * width), int(top * height), max(1, int(right * width)),
            max(1, int(bottom * height)))
    pixels = self._subject.load()
    pink = []
    opaque = []
    for y in range(area[1], min(height, area[3])):
        for x in range(area[0], min(width, area[2])):
            r, g, b, a = pixels[x, y]
            if a >= 128:
                opaque.append((x, y))
                if name == "mũi" and r > 130 and r > g * 1.3 and b > g * 1.2 and b > 65:
                    pink.append((x, y))
    snout = None
    if name == "mũi" and len(pink) < 4 and heads and self._facing in ("left", "right"):
        snout = self._snout(area)
    if len(pink) >= 4:
        self._face_has_pink = True
        point = (sum(x for x, _ in pink) / len(pink) / width,
                 sum(y for _, y in pink) / len(pink) / height)
    elif snout is not None:
        point = snout[0] / width, snout[1] / height
    else:
        target = ((left + right) * width / 2, (top + bottom) * height / 2)
        if not opaque:
            opaque = [(x, y) for y in range(height) for x in range(width)
                      if pixels[x, y][3] >= 128]
        x, y = (
            min(opaque, key=lambda p: (p[0] - target[0]) ** 2 + (p[1] - target[1]) ** 2)
            if opaque else target
        )
        point = x / width, y / height
    self._face_points[name] = point
    return point


def _snout(self: LayerRenderer, area: tuple[int, int, int, int]) -> tuple[float, float] | None:
    """The nose of a head seen from the side, in pixels of the subject: the dark spot that
    is filled in nearest the front of the head, else the front end of the head itself.
    """

    head = self._subject.crop(area)
    wide, tall = head.size
    if wide < 8 or tall < 8:
        return None
    if self._facing == "right":
        head = head.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    solid = head.getchannel("A").point(lambda value: 255 if value >= 128 else 0)
    dark = ImageChops.darker(
        head.convert("L").point(lambda value: 255 if value < 90 else 0), solid,
    )
    # A drawn line is thin and wears away; a nose that was filled in is left.
    worn = dark.filter(ImageFilter.MinFilter(max(5, round(wide * 0.045) | 1)))
    front = worn.crop((0, 0, max(1, round(wide * 0.5)), tall)).getbbox()
    if front is not None:
        near = worn.crop((front[0], 0, min(wide, front[0] + max(3, round(wide * 0.12))), tall))
        spot = near.getbbox()
        assert spot is not None
        x, y = front[0] + (spot[0] + spot[2]) / 2, (spot[1] + spot[3]) / 2
    else:
        tip = solid.getbbox()
        if tip is None:
            return None
        end = solid.crop((tip[0], 0, min(wide, tip[0] + max(3, round(wide * 0.08))), tall))
        spot = end.getbbox()
        assert spot is not None
        x, y = tip[0] + (spot[0] + spot[2]) / 2 + wide * 0.03, (spot[1] + spot[3]) / 2
    if self._facing == "right":
        x = wide - x
    return area[0] + x, area[1] + y


def _numbered(self: LayerRenderer, event: Event, ms: float) -> int:
    """Finish the count within speech and leave the total visible."""
    if not event.count or ms < event.start_ms:
        return 0
    if self._leg_count(event) and event.boxes:
        last, _hold_until = self._leg_timing(event)
        if ms >= last:
            return event.count
        step = (last - event.start_ms) / (event.count - 1)
        return min(event.count, int((ms - event.start_ms) / step) + 1)
    tick = 1000 / self.fps
    window = event.end_ms - event.start_ms
    hold = _COUNT_HOLD_MS if window >= _COUNT_HOLD_MS else min(tick * 2, window / 3)
    full_at = min(event.end_ms - hold, event.start_ms + (event.count - 1) * _COUNT_STEP_MS)
    if event.spoken_end_ms is not None:
        full_at = min(full_at, event.spoken_end_ms - tick)
    if event.count == 1 or ms >= full_at:
        return event.count
    step = (full_at - event.start_ms) / (event.count - 1)
    return min(event.count, int((ms - event.start_ms) / step) + 1)


def _foot_shadows(
    self: LayerRenderer,
    picture: Image.Image, layer: Image.Image, at: tuple[int, int], opacity: float,
) -> None:
    """A small dark spot where each foot meets the ground, fainter as the foot is lifted:
    the soft patch of ``_shadow`` is under the body, this is under the toes.
    """

    if opacity <= 0:
        return
    level = self._feet_now
    size = max(2.0, 0.012 * self.size[1])
    spots = Image.new("L", picture.size, 0)
    draw = ImageDraw.Draw(spots)
    for left, right, bottom in ground_contacts(layer):
        lifted = level - (at[1] + bottom)
        if lifted > _FOOT_SHADOW_LIFT:
            continue
        strength = 1.0 - max(lifted, 0.0) / _FOOT_SHADOW_LIFT
        half = (right - left) / 2 + size
        middle = at[0] + (left + right) / 2
        draw.ellipse(
            (middle - half, level - size, middle + half, level + 0.6 * size),
            fill=round(_FOOT_SHADOW * strength * opacity),
        )
    if spots.getbbox() is None:
        return
    spots = spots.filter(ImageFilter.GaussianBlur(max(1.0, 0.6 * size)))
    picture.paste((30, 40, 30), (0, 0), spots)
    if self._walking_bird:  # the strip of ground laid over the feet shows them too
        self._shadow_patches.append((spots, (0, 0)))
