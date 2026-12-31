"""Ground-fowl traits of the layer renderer: pecking, calling and wing beats in place, walking
home, and the food it eats.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from typing import TYPE_CHECKING, Final

from PIL import Image, ImageDraw, ImageFilter

from sketch2life.domain.layer_rig import (
    PART_CONCEPTS,
    STANDING_SHARE,
    SWING,
    SWING_LIMIT,
    Walk,
    plan_crossing,
)
from sketch2life.domain.layer_scene import LayerScene
from sketch2life.infrastructure.story_video.layers.core.bend import (
    WALKING_RIGS,
    BendingRig,
)
from sketch2life.infrastructure.story_video.layers.core.parts import PartMask
from sketch2life.infrastructure.story_video.layers.core.render_shared import (
    _TWITCH_DEGREES,
    _TWITCH_EVERY,
    _TWITCH_SECONDS,
)
from sketch2life.infrastructure.story_video.layers.core.rig import Rig
from sketch2life.infrastructure.story_video.layers.core.setting import Setting, seen_through
from sketch2life.infrastructure.story_video.layers.scene.gestures import (
    amount_at,
    beak_opened,
    flap_at,
    head_turned,
    leaned,
    part_turned,
    sound_at,
    strike_at,
    wing_raised,
)
from sketch2life.infrastructure.story_video.layers.scene.set_pieces import (
    _HEAD_ROOM,
    beak_tip,
    eaten_down,
    gone_home,
    home_crouch,
    home_walk,
    kind_of,
    left_at,
)

if TYPE_CHECKING:
    from sketch2life.infrastructure.story_video.layers.scene.renderer import LayerRenderer


# A bird crossing quickly takes strides no shorter than this, with each foot this share of a
# stride on the ground, so that every foot is seen to lift, swing and land (three frames or more).
_BIRD_LEAST_STEP: Final = 0.34
_BIRD_STANDING: Final = 0.5
_BIRD_RUNNING: Final = 0.35  # the same for a bird that runs ...
_BIRD_LEAST_RUN: Final = 0.2  # ... with strides no shorter than this
_SWING_FRAMES: Final = 3

# A bird on two legs, in degrees: how far its head goes down about the neck and its body tips
# forward about the hips for what the words tell (below zero: up and back), and how far its
# wing is lifted in a beat. ``_BIRD_CROUCH`` is the share of its legs it sinks as it pecks.
_BIRD_NOD: Final = {
    "look_down": 24.0, "peck": 30.0, "strike": 14.0, "look_up": -22.0, "call": -8.0,
    "crow": -16.0,
}
_BIRD_LEAN: Final = {
    "look_down": 6.0, "peck": 10.0, "strike": 8.0, "look_up": -4.0, "call": -3.0, "crow": -7.0,
}
# The head of a bird turns about the foot of its neck, which bends over this share of the head's
# size; what turns whole is the head's box across its whole width (beak, face and all of a comb
# or crest, which smears where only part of it bends) down to just under the beak, so that the
# breast and the legs stay with the body.
_BIRD_NECK: Final = 0.6
# A peck goes down until the beak is this share of the bird's height above its feet, its body
# tipping forward over its feet up to the largest of these times ``_BIRD_LEAN`` (a long-legged
# bird bends further); the head keeps its own turn, so that its comb keeps its shape.
_PECK_REACH: Final = 0.05
# A walk ends with its feet this many pixels clear of food on the ground; it stops short of the
# food unless that leaves less than this share of the walk, and then goes on past it.
_FOOD_CLEAR: Final = 10.0
_FOOD_LEAST_WALK: Final = 0.4
_HOME_CLEAR: Final = 0.1  # of the frame's width: room kept before a home, for food pecked there
# With each beat of its wings its chest comes up and its head goes back (degrees at the top of
# the beat); crowing, its wings come up this share of a beat.
_FLAP_LEAN: Final = -6.0
_FLAP_NOD: Final = -7.0
_CROW_WINGS: Final = 0.3

# Going home, it walks on after the words until this long before the scene ends, seen inside.
_HOME_HELD_MS: Final = 900.0
_HOME_BY: Final = 0.85  # of an unplanned way home across the picture: it is inside by then
# At a door lower than it stands it bends its legs by this share of their length and leans in.
_DOOR_CROUCH: Final = 0.7
_DOOR_LEAN: Final = 14.0
_PECK_GAINS: Final = (1.0, 1.5, 2.0, 2.5, 3.0, 3.5)
# Before each call the head dips to take a breath, then lifts with the open beak; no two calls in
# a row lift it the same height.
_CROW_BREATH_MS: Final = 280
_CROW_BREATH: Final = 7.0
_CROW_VARY: Final = 0.22
_BIRD_FACE: Final = 1.0
_BIRD_CROUCH: Final = 0.40
_BIRD_HIPS: Final = 0.1  # of the way from the front leg to the back one: where the body tips
_WING_LIFT: Final = 34.0
_WING_RAISE: Final = 68.0  # degrees a wing that can be lifted whole goes up over the back


def _read_call_parts(self: LayerRenderer, masks: Sequence[PartMask] | None) -> None:
    """Its beak and its wing as they lie in the subject, for a call and a wing beat, when it is
    a bird on its two legs.
    """

    if not self._walking_bird:
        return
    beak = next((part.mask for part in masks or () if part.concept == "beak"), None)
    if beak is not None:
        held = beak.convert("L").resize(self._subject.size, Image.Resampling.BILINEAR)
        held = held.point([0] * 96 + [255] * 160)
        bounds = held.getbbox()
        if bounds is not None:
            # The paper between the strokes of the beak belongs to it.
            reach = max(3, (bounds[3] - bounds[1]) // 3) | 1
            held = held.filter(ImageFilter.MaxFilter(reach)).filter(
                ImageFilter.MinFilter(reach - 2 if reach > 3 else 1)
            )
            self._beak = held
    wings = self._part_boxes.get(PART_CONCEPTS["wing"], ())
    if len(wings) == 1:
        self._wing = wings[0]
    drawn = next((part.mask for part in masks or () if part.concept == "wing"), None)
    if drawn is not None:
        self._wing_mask = drawn.convert("L").resize(
            self._subject.size, Image.Resampling.BILINEAR,
        ).point([0] * 128 + [255] * 128)


def _sheet_flap(
    self: LayerRenderer, layer: Image.Image, beat: float, left: bool, at: tuple[float, float],
) -> Image.Image:
    """The flap sheet's frame for this much of a beat (folded, half raised, raised high), in
    place of the still subject: its feet where the subject's are, as wide as the subject."""

    frame = self.cycle[min(len(self.cycle) - 1, round(beat * 2))]
    if not left:
        frame = frame.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    wide, tall = self._subject.size
    scale = wide / max(1, self.cycle[0].width)
    frame = frame.resize(
        (wide, max(1, round(frame.height * scale))), Image.Resampling.LANCZOS,
    )
    shown = Image.new("RGBA", layer.size)
    shown.alpha_composite(frame, (round(at[0]), max(0, round(at[1] + tall - frame.height))))
    return shown


def _crow_nod(spans: Sequence[tuple[int, int]], ms: float) -> float:
    """How far a calling bird's head turns at this moment (as ``_BIRD_NOD``): a dip for the
    breath before each call, then the lift while the call is heard, a little more or less each
    time."""

    nod = 0.0
    for number, (start, end) in enumerate(spans):
        if start < ms < end:
            vary = 1 + _CROW_VARY * math.sin(2.3 * number + 1)
            nod += _BIRD_NOD["crow"] * vary * sound_at(((start, end),), ms)
        elif start - _CROW_BREATH_MS < ms <= start:
            breath = (ms - start + _CROW_BREATH_MS) / _CROW_BREATH_MS
            nod += _CROW_BREATH * math.sin(math.pi * breath)
    return nod


def _peck_gain(self: LayerRenderer, layer: Image.Image) -> float:
    """How much further than ``_BIRD_LEAN`` this bird's body tips to peck, so that its
    beak comes down to the ground before its feet (``_PECK_REACH``) whatever its neck and legs
    are like: the least of ``_PECK_GAINS`` that reaches, the most when none does.
    """

    if self._peck_reach is not None:
        return self._peck_reach

    class _Down:  # a peck held at its lowest
        gestures = ((-5_000, 5_000, "peck"), (-500, 500, "strike"))
        sounds = ()

    tall = self._subject.height
    gain = _PECK_GAINS[0]
    for gain in _PECK_GAINS:
        posed = self._bird_posed(layer, _Down(), 0.0, 1.0, 0.0, 0.0, gain=gain)  # type: ignore[arg-type]
        tip = beak_tip(posed, (0, 0), self._facing == "left")
        feet = (posed.height - tall) / 2 + tall
        if tip is None or tip[1] >= feet - _PECK_REACH * tall:
            break
    self._peck_reach = gain
    return gain


def _bird_posed(
    self: LayerRenderer, layer: Image.Image, setting: Setting, ms: float, still: float, idle: float,
    seconds: float, *, gain: float | None = None,
) -> Image.Image:
    """A bird on its two legs doing what the words tell where it stands: its beak opens
    with a call, its wing beats, its head goes down or up about the neck and its body tips
    about the hips over its planted feet, down to the ground for every peck.
    """

    rig = self._rig
    if not isinstance(rig, BendingRig) or self._facing not in ("left", "right"):
        return layer
    told = setting.gestures
    shown = {
        name: amount_at(told, ms, name) * still
        for name in ("look_down", "peck", "look_up", "call")
    }
    # Its feet cannot kick one by one: it looks down at the ground it scratches.
    shown["look_down"] = max(shown["look_down"], amount_at(told, ms, "scratch") * still)
    shown["strike"] = strike_at(told, ms) * still
    shown["crow"] = sound_at(setting.sounds, ms) * still
    if gain is None and (shown["peck"] or shown["strike"]):
        gain = self._peck_gain(layer)
    down = 1.0 if gain is None else gain
    left = self._facing == "left"
    wide, tall = self._subject.size

    def corner() -> tuple[float, float]:
        return (layer.width - wide) / 2, (layer.height - tall) / 2

    if shown["crow"] > 0.02 and self._beak is not None:
        x, y = corner()
        layer = beak_opened(
            layer, self._beak, (round(x), round(y)), self._facing, shown["crow"],
        )
    beat = flap_at(told, ms) * still
    flapping = max(beat, 0.0)
    if beat >= 0:
        # Crowing, it half lifts its wings with each call, as it stretches up.
        beat = max(beat, _CROW_WINGS * shown["crow"])
    if abs(beat) > 0.01 and self._wing is not None:
        x, y = corner()
        x0, y0, x1, y1 = self._wing
        box = (x + x0 * wide, y + y0 * tall, x + x1 * wide, y + y1 * tall)
        span, drop = box[2] - box[0], box[3] - box[1]
        lift = _WING_LIFT * beat
        if self._wing_mask is not None and beat > 0:
            # Up, the wing stands out over the back, turned about the shoulder at its top
            # front corner; down it only presses against the body.
            shoulder = (
                box[0] + 0.12 * span if left else box[2] - 0.12 * span, box[1] + 0.3 * drop,
            )
            layer = wing_raised(
                layer, self._wing_mask, (round(x), round(y)), shoulder,
                _WING_RAISE * beat if left else -_WING_RAISE * beat,
            )
        else:
            # The shoulder is at the front end of the wing; its tip is lifted.
            shoulder = (
                box[0] + 0.1 * span if left else box[2] - 0.1 * span, box[1] + 0.4 * drop,
            )
            layer = part_turned(
                layer, box, shoulder, -lift if left else lift, 0.22 * min(span, drop),
            )
    elif beat > 0.01 and self.cycle:
        layer = _sheet_flap(self, layer, beat, left, corner())
    legs = sorted(
        (piece for piece in rig.pieces if piece.kind == "leg"),
        key=lambda piece: piece.pivot[0], reverse=not left,
    )
    head = self._face_box(layer)
    if head is not None:
        since = seconds % _TWITCH_EVERY
        twitch = 0.0
        if since < _TWITCH_SECONDS:
            twitch = _TWITCH_DEGREES * math.sin(math.pi * since / _TWITCH_SECONDS) ** 2
        nod = sum(
            _BIRD_NOD[name] * amount for name, amount in shown.items() if name != "crow"
        ) + twitch * idle + _crow_nod(setting.sounds, ms) * still + _FLAP_NOD * flapping
        x, y = corner()
        floor = y + min(piece.pivot[1] for piece in legs) if legs else None
        # A positive turn lifts the left side of the head.
        layer = head_turned(
            layer, head, -nod if left else nod, floor=floor, swing=True, neck=_BIRD_NECK,
        )
    crouched = self._door_crouch * still
    lean = sum(
        _BIRD_LEAN[name] * amount * (down if name in ("peck", "strike") else 1.0)
        for name, amount in shown.items()
    ) + _DOOR_LEAN * crouched + _FLAP_LEAN * flapping
    if len(legs) != 2 or (abs(lean) < 0.05 and crouched < 0.01):
        return layer
    x, y = corner()
    front, back = legs
    hips = (
        x + front.pivot[0] + _BIRD_HIPS * (back.pivot[0] - front.pivot[0]),
        y + (front.pivot[1] + back.pivot[1]) / 2,
    )
    length = min(front.length, back.length)
    collar = hips[1] + min(3.0, 0.16 * length)
    sole = hips[1] + 0.75 * length
    return leaned(
        layer, hips, collar, sole, lean if left else -lean,
        max(_BIRD_CROUCH * length * max(shown["peck"], shown["strike"]),
            _DOOR_CROUCH * length * crouched),
        (x + front.pivot[0], x + back.pivot[0]),
    )


def _face_box(self: LayerRenderer, layer: Image.Image) -> tuple[float, float, float, float] | None:
    """What of a bird's head turns whole when it nods (``_BIRD_FACE``): the front of the
    head's box, down to a little under the beak.
    """

    head = self._head_box(layer)
    if head is None:
        return None
    left, top, right, bottom = head
    reach = _BIRD_FACE * (right - left)
    if self._facing == "left":
        right = left + reach
    else:
        left = right - reach
    beak = None if self._beak is None else self._beak.getbbox()
    if beak is not None:
        tall = self._subject.height
        y = (layer.height - tall) / 2
        bottom = min(bottom, y + beak[3] + 0.5 * (beak[3] - beak[1]) + 0.04 * tall)
    return left, top, right, bottom


def _bird_crossing_walk(
    self: LayerRenderer,
    rig: Rig | BendingRig, distance: float, seconds: float, *, whole: bool = False,
) -> Walk | None:
    """Fit a fixed crossing only when both feet can plant at the rendered speed. ``whole``:
    the way has to be gone in full (into a home): failing that, it is run, its legs leaning
    further than they comfortably would.
    """

    if distance <= 0 or seconds <= 0:
        return None
    # Strides long enough to be seen first; a run (its feet longer in the air than on the
    # ground) where the way is too long for a walk; the quick short steps only where neither
    # keeps the feet under the body.
    for standing, least, frames, swing in (
        (_BIRD_STANDING, _BIRD_LEAST_STEP, _SWING_FRAMES, SWING_LIMIT),
        (_BIRD_RUNNING, _BIRD_LEAST_RUN, _SWING_FRAMES, SWING_LIMIT),
        (STANDING_SHARE, 0.10, 1, SWING),
    ):
        walk = plan_crossing(
            distance=distance, duration=seconds, legs=2, leg_length=rig.leg_length,
            standing=standing, least_step=least,
        )
        reach = math.tan(swing) * rig.leg_length
        if all(
            not (step.end > step.start and (step.lands - step.lifts) * self.fps < frames)
            and max(abs(step.start - walk.body(step.lifts)),
                    abs(step.end - walk.body(step.lands))) <= reach
            for steps in walk.steps for step in steps
        ):
            return walk
    if whole:
        return plan_crossing(
            distance=distance, duration=seconds, legs=2, leg_length=rig.leg_length,
            standing=_BIRD_RUNNING, least_step=_BIRD_LEAST_RUN,
        )
    return None


def _clear_of_food(self: LayerRenderer, start: float, direction: int, distance: float) -> float:
    """How far a walk from ``start`` (the subject's middle, pixels) goes so that it does not
    end with food lying on the ground between or under its feet, nor with its body in front
    of a home it is not going into (it would stand over the wall and the ramp, its feet on
    neither): it stops short of the thing or, when that is too near to be a walk, goes on
    past it. A home keeps room for food before it, where the subject pecks.
    """

    setting = self._setting
    if setting is None:
        return distance
    solid = self._subject.getchannel("A")
    box = solid.getbbox()
    if box is None:
        return distance
    low = box[3] - max(1, round(0.12 * (box[3] - box[1])))
    feet = solid.crop((0, low, solid.width, box[3])).getbbox()
    if feet is None:
        return distance
    middle = solid.width / 2
    reach = max(abs(feet[0] - middle), abs(feet[2] - middle))  # the feet from its middle
    body = max(middle - box[0], box[2] - middle)
    here = direction * start  # along the way it goes
    spans: list[tuple[float, float, float]] = []  # near, far, how far the subject keeps
    for thing in setting.things:
        eaten = thing.eaten
        if eaten is not None and len(eaten) == 1 and eaten[0][1] >= 1.0:
            continue  # a helping not pecked at yet: it is served where it is then pecked
        kind = kind_of(thing.name)
        if kind == "food" and thing.front:
            near, far = thing.corner[0], thing.corner[0] + thing.picture.width
            keep = reach + _FOOD_CLEAR
        elif kind == "home" and thing.origin is not None:
            drawn = thing.picture.getchannel("A").getbbox() or (0, 0, thing.picture.width, 0)
            near, far = thing.corner[0] + drawn[0], thing.corner[0] + drawn[2]
            keep = body + _HOME_CLEAR * self.size[0]
        else:
            continue
        spans.append((near, far, keep) if direction > 0 else (-far, -near, keep))

    def clear(ends: float) -> bool:
        return all(ends + keep <= near or ends - keep >= far for near, far, keep in spans)

    if clear(here + distance):
        return distance
    # The nearest place to where it was going that is clear of all of it: short of a thing,
    # or past it; never a walk shorter than ``_FOOD_LEAST_WALK`` of the way.
    places = [near - keep for near, _far, keep in spans]
    places += [far + keep for _near, far, keep in spans]
    fits = [
        place - here for place in places
        if place - here >= _FOOD_LEAST_WALK * distance and clear(place)
    ]
    if not fits:
        # No walk long enough ends clear: the clear place nearest to where it was going.
        fits = [place - here for place in places if clear(place)]
    if not fits:
        return distance
    return min(fits, key=lambda walked: abs(walked - distance))


def _way_home(self: LayerRenderer, scene: LayerScene) -> tuple[float, float] | None:
    """The walk that takes the subject home in this scene: where its middle is when the
    words send it off and where its walk ends, in pixels; nothing when it does not go, or
    its home's picture does not say where the door is.
    """

    setting = self._setting
    if setting is None or not any(thing.doorway is not None for thing in setting.things):
        return None
    last = self._last_ms(scene)
    off = min((start for start, _end, _pace in setting.travel), default=0.5 * last)
    width = self.size[0]
    start, end = self._way(scene, off)[0] * width, self._way(scene, last)[0] * width
    if abs(end - start) < 0.04 * width:
        return None
    home = next(thing for thing in setting.things if thing.doorway is not None)
    assert home.doorway is not None
    # Its legs step the whole way, at its size where it is: that walk is planned anew.
    feet = self._way(scene, off)[1] * self.size[1]
    walked = home_walk((start, feet), home.doorway, self._subject.size, self._crouch_share())
    rig = self._rig
    if setting.travel and rig is not None and rig.family in WALKING_RIGS:
        self._stage_walks = self._plan_spoken_walks(
            walked, whole=True, until=last - _HOME_HELD_MS,
        )
        walked = sum(walk.distance for _start, _before, walk in self._stage_walks) or walked
    # A walk no steps were planned for goes the whole way home all the same: as its way across
    # the picture goes on, so does its way up the ramp and in (``_homeward``).
    self._home_across = None if self._stage_walks else end - start
    return start, start + math.copysign(walked, end - start)


def _crouch_share(self: LayerRenderer) -> float:
    """The share of its height a subject lowers its body by when it crouches, as the way home
    plans its size at the door with it: only a bird on two legs it can bend (``_DOOR_CROUCH``
    of their length).

    The plan lets the top ``1 - _HEAD_ROOM`` of a subject's height pass over the lintel, as a
    head that ducks would. A bird goes in head first and its back and raised tail are its
    highest part as it passes under: all of its crouched height has to go under, so the share
    given is the one that leaves just that much under the lintel.
    """

    if not self._walking_bird or not self._subject.height:
        return 0.0
    crouched = 1.0 - _DOOR_CROUCH * self._leg_length() / self._subject.height
    return max(0.0, 1.0 - crouched / _HEAD_ROOM)


def _homeward(
    self: LayerRenderer, layer: Image.Image, x: int, y: int, corner: tuple[int, int],
) -> tuple[Image.Image, int, int, tuple[int, int]]:
    """The pose of this moment taken along the way home (``gone_home``)."""

    setting = self._setting
    assert setting is not None and self._home_run is not None
    start, end = self._home_run
    walked = (self._walked_centre - start) * math.copysign(1.0, end - start)
    across: float | None = getattr(self, "_home_across", None)
    if across:
        share = (self._walked_centre - start) / across
        walked = max(walked, abs(end - start) * min(max(share / _HOME_BY, 0.0), 1.0))
    home = next((thing for thing in setting.things if thing.doorway is not None), None)
    if walked <= 0 or home is None or home.doorway is None:
        return layer, x, y, corner
    anchor = (self._centre_now - x, self._feet_now - y)
    landings = [
        before + step.end
        for _start, before, walk in self._stage_walks for steps in walk.steps for step in steps
    ]
    crouch = self._crouch_share()
    shown, at, self._home_shadow = gone_home(
        layer, anchor, (start, self._feet_now), home.doorway, walked, self._subject.size,
        landings, crouch,
    )
    shown = _below_sill_seen(shown, layer, at, home.doorway.door, home.doorway.top[0] < start)
    # Where the opening is lower than it stands, it bends its legs and goes in low: the pose
    # of the next moment (``_bird_posed``) takes it.
    self._door_crouch = home_crouch(
        (start, self._feet_now), home.doorway, walked, self._subject.size, crouch,
    )
    scale = shown.width / max(layer.width, 1)
    corner = (
        round(at[0] + (corner[0] - x) * scale), round(at[1] + (corner[1] - y) * scale),
    )
    self._centre_now = at[0] + anchor[0] * scale
    self._feet_now = at[1] + anchor[1] * scale
    return shown, at[0], at[1], corner


def _below_sill_seen(
    shown: Image.Image, layer: Image.Image, corner: tuple[int, int],
    door: tuple[float, float, float, float], leftward: bool,
) -> Image.Image:
    """What of the subject is below the door's sill is in front of the wall still (on the ramp,
    or its toes on the sill): it shows there, across the opening and on the side it came from,
    where ``gone_home`` shows only what is in the opening once it has passed the near jamb.
    Without it, a subject climbing the ramp has its breast cut off along the sill as its head
    goes in at the door.
    """

    x0, _y0, x1, y1 = door
    row = max(round(y1) - corner[1], 0)
    if row >= shown.height:
        return shown
    left, right = (round(x0) - corner[0], shown.width) if leftward else (0, round(x1) - corner[0])
    left, right = max(left, 0), min(right, shown.width)
    if right <= left:
        return shown
    whole = layer if shown.size == layer.size else layer.convert("RGBa").resize(
        shown.size, Image.Resampling.LANCZOS,
    ).convert("RGBA")
    box = (left, row, right, shown.height)
    alpha = shown.getchannel("A")
    alpha.paste(whole.getchannel("A").crop(box), box[:2])
    seen = shown.copy()
    seen.putalpha(alpha)
    return seen


def feeds_here(setting: Setting) -> bool:
    """Whether the bird of this scene pecks: only then does it stand over the food, which is
    drawn in front of it. In the scenes around, the heap lies behind a bird that walks by."""

    return any(told in ("peck", "strike") for _begin, _end, told in setting.gestures)


def _helpings(self: LayerRenderer, picture: Image.Image, ms: float) -> None:
    """Draw the food the subject eats, in front of it: what is left of each helping."""

    setting = self._setting
    assert setting is not None
    if not feeds_here(setting):
        return  # the scene does not eat it: the heap lies behind the bird that walks by
    for thing in setting.things:
        if thing.eaten is None:
            continue
        left = eaten_down(
            thing.picture, thing.corner, left_at(thing.eaten, ms), setting.mirrored,
        )
        if left is None:
            continue
        art, at = left
        art = seen_through(art, thing, ms)
        bottom, radius = at[1] + art.height, max(2, round(art.height * 0.07))
        shadow = Image.new("RGBA", picture.size)
        ImageDraw.Draw(shadow).ellipse(
            (at[0] + art.width * 0.06, bottom - radius,
             at[0] + art.width * 0.94, bottom + radius),
            fill=(30, 45, 48, 80),
        )
        shadow = shadow.filter(ImageFilter.GaussianBlur(max(1, radius / 2)))
        picture.paste(shadow, (0, 0), shadow)
        picture.paste(art, at, art)
