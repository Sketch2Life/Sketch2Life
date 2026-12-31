"""Crossing the cut between two scenes: when the subject goes and how it is posed."""

from __future__ import annotations

import math
from dataclasses import replace
from typing import TYPE_CHECKING, Final

from PIL import Image

from sketch2life.domain.layer_rig import plan_crossing
from sketch2life.domain.layer_scene import LayerScene
from sketch2life.infrastructure.story_video.layers.core.bend import BIRD_WALK, BendingRig
from sketch2life.infrastructure.story_video.layers.core.render_shared import (
    _COUNT_HOLD_MS,
    _FULL_COUNT_MS,
    _WING_STEP_MS,
    _Crossing,
    _ease,
)
from sketch2life.infrastructure.story_video.layers.core.setting import Setting
from sketch2life.infrastructure.story_video.layers.families import rig_motion
from sketch2life.infrastructure.story_video.layers.families.bird.wings import stroke
from sketch2life.infrastructure.story_video.layers.families.person import held
from sketch2life.infrastructure.story_video.layers.scene.gestures import amount_at
from sketch2life.infrastructure.story_video.layers.scene.transitions import overlap

if TYPE_CHECKING:
    from sketch2life.infrastructure.story_video.layers.scene.renderer import LayerRenderer

_CROSSING_CLIMB: Final = 0.12  # of the frame height, at the edge of the picture
_CROSSING_MS: Final = 1_500
_PERSON_LEG: Final = 0.3  # of a person's height, when its legs were not cut as pieces
# Of the frame's width a second: a scene's picture goes by no faster. A way told at a walk
# takes it at up to 0.65; a verb said in half a second would take it at over 1.
_PAN_FASTEST: Final = 0.7
# A person strides in full when it goes this fast along its way (of the picture's width a
# second), read over this long before and after the frame.
_STRIDES_AT: Final = 0.03
PACE_MS: Final = 60
_PAN_STEP: Final = 10  # milliseconds between two moments of a picture's way kept
_LYING_ON_WAY: Final = ("puddle", "fallen_leaves", "dry_branch")  # stepped over, never rolled over


def _crossing_window(
    self: LayerRenderer, scene: LayerScene, count: int, enter: bool, leave: bool,
) -> LayerScene:
    self._entry_end, self._exit_start = 0.0, None
    if not (enter or leave):
        return scene

    # Keep at least one second per visual fact when the scene has room for it.
    facts = [event for event in scene.events if event.template not in ("name", "move")]
    sides = int(enter) + int(leave)
    minimum = max(1, len(facts) * self.fps)
    if count - minimum < sides * self.fps:
        return scene
    available = (count - 1) // sides
    with_facts = (count - minimum) // sides
    budget = min(round(_CROSSING_MS * self.fps / 1000), available, max(2, with_facts))
    if budget < 1:
        return scene
    tick = 1000 / self.fps
    first = budget * 1000 / self.fps if enter else 0.0
    stop = (count - 1 - (budget if leave else 0)) * 1000 / self.fps
    self._entry_end = first
    self._exit_start = stop if leave else None

    # The still anchor at either end of the teaching interval can also show a fact.
    lower = math.ceil(first - 1e-6)
    upper = min(scene.duration_ms, math.ceil(stop + tick - 1e-6))
    hold = min(_COUNT_HOLD_MS, (upper - lower) // max(len(facts), 1))
    # Wings counted one by one need time for every number and a moment to read the total.
    holds = [
        max(hold, min(_FULL_COUNT_MS + (event.count - 1) * _WING_STEP_MS,
                      upper - lower - (len(facts) - 1) * hold))
        if self._counted_lobes(event) else hold
        for event in facts
    ]
    events = []
    for index, event in enumerate(facts):
        later = sum(holds[index + 1:])
        length = min(max(holds[index], event.end_ms - event.start_ms),
                     upper - lower - later)
        if holds != [hold] * len(facts):
            # The others give up their tail, not their place in the narration.
            spare = upper - later - max(lower, event.start_ms)
            length = min(length, max(holds[index], spare))
        start = min(max(lower, event.start_ms), upper - length - later)
        end = start + length
        spoken = event.spoken_end_ms
        if spoken is not None and start != event.start_ms:
            spoken = min(end, max(spoken, start + length - hold))
        events.append(replace(event, start_ms=start, end_ms=end, spoken_end_ms=spoken))
        lower = end
    events.extend(event for event in scene.events if event.template in ("name", "move"))
    return replace(scene, events=tuple(events))


def _crossing(
    self: LayerRenderer, scene: LayerScene, start: float, end: float, *, enter: bool, limit: float,
) -> _Crossing | None:
    """How the subject goes over the cut at this end of the scene. A person walks on while the
    picture goes by to the next one (``SceneEdge.ground``), as a four-legged walker does: on
    its two legs, from where this scene has it to where the next one does. Anything else goes
    by the edge of the picture (``_edge_crossing``).
    """

    push = self._pushes[0 if enter else 1]
    rig = self._rig
    self._far_feet[enter] = None
    if not (push is not None and push.ground and rig is not None and self._family == "person"):
        return self._edge_crossing(scene, start, end, enter=enter, limit=limit)
    layer, x, _y, _corner = self._pose(scene, end if enter else start, limit)
    anchor = x + layer.width / 2
    setting = self._setting
    assert setting is not None
    direction = -1 if setting.mirrored else 1
    tick = 1000 / self.fps
    before, after = push.span
    first, last = (push.centre[0], anchor) if enter else (anchor, push.centre[0])
    walk = plan_crossing(
        distance=max(
            self.size[0] - overlap(self.size[0], push.soft) + direction * (last - first), 1.0,
        ),
        duration=(before + tick + after) / 1000,
        legs=2, leg_length=rig.leg_length or _PERSON_LEG * self._subject.height,
    )
    self._far_feet[enter] = push.feet
    return _Crossing(
        start, end, first, last, self._feet_now, walk, way=direction,
        offset=(before + tick) / 1000 if enter else 0.0,
    )


def stride_share(gone: float) -> float:
    """How much (0-1) a person strides that covers ``gone`` of the picture's width in the time
    from ``PACE_MS`` before an instant to ``PACE_MS`` after it."""

    return _ease(min(gone / (2 * PACE_MS / 1000) / _STRIDES_AT, 1.0))


def _crossing_pose(
    self: LayerRenderer, crossing: _Crossing, ms: float,
) -> tuple[Image.Image, int, int, tuple[int, int]]:
    walk = crossing.walk
    if self._family == "person" and self._setting is not None:
        # What is in its hand goes through the cut with it (a flower picked is carried on).
        self._gestures_now = {
            kind: amount_at(self._setting.gestures, ms, kind) for kind in held.KINDS}
    elapsed = (ms - crossing.start) / 1000
    share = _ease((ms - crossing.start) / (crossing.end - crossing.start))
    distance = crossing.target - crossing.x
    dx = distance * share if walk is None else math.copysign(walk.body(elapsed), distance)
    centre_x = crossing.x + dx
    if crossing.way and walk is not None:
        elapsed += crossing.offset
        centre_x = crossing.x + distance * self._pan_share(crossing, ms)
        dx = crossing.way * walk.body(elapsed)
    rig = self._rig
    rise, planted_sole = 0.0, None
    if walk is not None and isinstance(rig, BendingRig) and rig.family == BIRD_WALK:
        rise = self._walk_rise(rig, walk, elapsed)
        if self._rest_sole is not None:
            planted_sole = self._rest_sole + round(rise)
    if self._wings is not None:
        fold, _ = stroke(elapsed, None)
        strength = min(1.0, 5 * share, 5 * (1 - share))
        layer = self._wings.flap(self._subject, fold * strength)
    elif (self._family == "person" and isinstance(self._rig, BendingRig)
          and rig_motion.person_driver(self) is None):
        # One walk through the cut: the steps do not die down where the two scenes meet.
        gone = self._pan_share(crossing, ms) if crossing.way and walk is not None else share
        layer = self._rig.person_motion(ms / 1000, math.sin(math.pi * gone), 0.0)
    else:
        # A person posed by its own joints walks through the cut as it walks in the scene: the
        # same legs, and its hand with what it holds.
        own_joints = self._family == "person" and rig_motion.person_driver(self) is not None
        if own_joints:
            # It strides as fast as it goes over the ground here too.
            around = PACE_MS / 1000
            if walk is not None:
                gone = walk.body(elapsed + around) - walk.body(elapsed - around)
            else:
                length = (crossing.end - crossing.start) / 1000
                now = (ms - crossing.start) / 1000
                gone = distance * (_ease((now + around) / length) - _ease((now - around) / length))
            self._striding_now = stride_share(abs(gone) / self.size[0])
        airborne = min(1.0, 5 * share, 5 * (1 - share)) if self._bird else 0.0
        layer = self._parts(
            None if walk is None else (walk, elapsed),
            airborne, ms / 1000, dx, rise, float(self._bird or own_joints), None,
            centre_x=centre_x,
        )
    if self._family == "boat":
        # The same rolling about the keel as in the scene, so nothing jumps where they meet.
        rock, bob = self._afloat(ms)
        tall = self._subject.height
        centre_x -= math.sin(math.radians(rock)) * tall / 2
        centre_y = crossing.feet + bob - math.cos(math.radians(rock)) * tall / 2
        layer = layer.rotate(rock, resample=Image.Resampling.BICUBIC, expand=True)
    box = layer.getbbox() or (0, 0, layer.width, layer.height)
    feet = crossing.feet
    far = self._far_feet.get(crossing is self._entry)
    if far is not None and crossing.way and walk is not None:
        # The next place has its ground a little higher or lower: it gets there as it walks.
        gone = self._pan_share(crossing, ms)
        feet += (far - feet) * ((1 - gone) if crossing is self._entry else gone)
    self._feet_now = feet
    # The camera looks where the scene itself has it, so it does not jump as the walk meets it.
    self._centre_now = crossing.target if crossing is self._entry else crossing.x
    sole = box[3] if planted_sole is None else planted_sole
    if self._family == "boat":
        y = round(centre_y - layer.height / 2)
    else:
        y = round(feet) - sole if self._on_ground else round(
            crossing.feet - (self._subject.height + layer.height) / 2
        )
    if self._family == "wings" and not self._bird:
        # A butterfly comes down into the picture and climbs out of it; where it meets the
        # scene it is exactly on the scene's own path.
        middle = self.size[0] / 2
        leaving = abs(crossing.target - middle) > abs(crossing.x - middle)
        away = share if leaving else 1 - share
        y = max(2, y - round(_CROSSING_CLIMB * self.size[1] * away * away))
    x = round(centre_x - layer.width / 2)
    return layer, x, y, (x, y)


def _pan_share(crossing: _Crossing, ms: float) -> float:
    """How much of the way to the next picture is gone while a walker walks on."""

    walk = crossing.walk
    assert walk is not None
    gone = walk.body((ms - crossing.start) / 1000 + crossing.offset)
    return min(max(gone / max(walk.distance, 1.0), 0.0), 1.0)


def _picture_share(self: LayerRenderer, scene: LayerScene, ms: float) -> float:
    """How much of its way the picture behind has gone when the words tell when the subject
    travels (``_spoken_share``). A travel verb may be said in half a second, and the picture's
    edges hold it for a part of that: it then takes the time its way needs at an unhurried speed,
    around those words, and never jumps.
    """

    table = self._pan_shares(scene)
    if table is None:
        return self._spoken_share(ms)
    first, last, shares = table
    at = min(max(ms / _PAN_STEP, 0.0), len(shares) - 1.0)
    low = int(at)
    high = min(low + 1, len(shares) - 1)
    share = shares[low] + (shares[high] - shares[low]) * (at - low)
    # Before the picture sets out and after it has come, the words are told as they are.
    if share <= 0.0:
        return min(self._spoken_share(ms), first)
    if share >= 1.0:
        return max(self._spoken_share(ms), last)
    return first + (last - first) * share


def _pan_shares(
    self: LayerRenderer, scene: LayerScene,
) -> tuple[float, float, tuple[float, ...]] | None:
    """Between which shares of the told way the picture moves, and how much of that it has
    gone at every step of a scene's clock, when the words would take it faster than a picture
    may go by; None when they never do.
    """

    setting = self._setting
    assert setting is not None
    kept = self._pan_table
    if kept is not None and kept[0] is setting and kept[1] == scene.duration_ms:
        return kept[2]
    table: tuple[float, float, tuple[float, ...]] | None = None
    far = setting.shift(1.0)
    if far and setting.travel:
        # The picture moves only between two shares of the way: its edges hold it outside.
        first, last = _bound(setting, 0), _bound(setting, far)
        count = scene.duration_ms // _PAN_STEP + 2
        told = [
            min(max((self._spoken_share(step * _PAN_STEP) - first) / max(last - first, 1e-6),
                    0.0), 1.0)
            for step in range(count)
        ]
        most = _PAN_FASTEST * self.size[0] / abs(far) * _PAN_STEP / 1000
        late, early = list(told), list(told)
        for step in range(1, count):
            late[step] = min(told[step], late[step - 1] + most)
        for step in range(count - 2, -1, -1):
            early[step] = max(told[step], early[step + 1] - most)
        if late[-1] < told[-1] - 1e-6 <= early[-1]:
            slow = early  # no time is left after the words: it sets out before them
        else:
            slow = [(a + b) / 2 for a, b in zip(late, early, strict=True)]
        if max(abs(a - b) for a, b in zip(slow, told, strict=True)) * abs(far) > 1.0:
            table = (first, last, tuple(slow))
    self._pan_table = (setting, scene.duration_ms, table)
    return table


def _bound(setting: Setting, reached: int) -> float:
    """The share of the way at which the picture leaves its start (0) or comes to its end."""

    low, high = 0.0, 1.0
    for _ in range(16):
        middle = (low + high) / 2
        if (setting.shift(middle) == reached) == (reached == 0):
            low = middle
        else:
            high = middle
    return low if reached == 0 else high


def _blocked_ahead(self: LayerRenderer, setting: Setting) -> bool:
    """Wheels do not drive out over a thing lying across the way ahead: they wait at it."""

    if self._family != "wheels":
        return False
    direction = -1 if setting.mirrored else 1
    return any(
        thing.name in _LYING_ON_WAY
        and direction * (thing.corner[0] + thing.picture.width / 2 - self.size[0] / 2) > 0
        for thing in setting.things
    )
