"""Where the subject goes in a scene: its way, route and path, timed by the words."""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, Final

from sketch2life.domain.layer_moves import SETS_OFF, move_at
from sketch2life.domain.layer_scene import LayerScene
from sketch2life.infrastructure.story_video.layers.core.bend import BIRD_WALK, BendingRig
from sketch2life.infrastructure.story_video.layers.core.picture_library import current_subject
from sketch2life.infrastructure.story_video.layers.core.render_shared import (
    _SAFE,
    _SETTLE_MS,
    _TAUGHT,
    _ease,
)
from sketch2life.infrastructure.story_video.layers.families import rig_motion
from sketch2life.infrastructure.story_video.layers.families.quadruped.rendering import (
    _DONE_STANDING,
)
from sketch2life.infrastructure.story_video.layers.families.vehicle.airplane import (
    T_MARK,
    rolls_in_ms,
)
from sketch2life.infrastructure.story_video.layers.families.vehicle.gear_overlay import (
    nose_wheel_at,
)
from sketch2life.infrastructure.story_video.layers.scene.crossing import _CROSSING_MS, _LYING_ON_WAY
from sketch2life.infrastructure.story_video.layers.scene.set_pieces import kind_of
from sketch2life.infrastructure.story_video.layers.scene.verbs import PACES

if TYPE_CHECKING:
    from PIL import Image

    from sketch2life.infrastructure.story_video.layers.core.setting import Placed, Setting
    from sketch2life.infrastructure.story_video.layers.scene.renderer import LayerRenderer

# Where a person told to go to a painted-in thing stops (it looks right): an arm short of it.
_SCENERY_AT: Final = 0.69
_PICKS_AT: Final = 0.56  # ... and short of it where it picks what grows before it in the ground
_FLUTTER_ACTIONS: Final = ("enter", "cross", "go_to")
_FLUTTER_WAY: Final = 0.08  # a shorter way is a hover, which already bobs
_FLUTTER_RISE: Final = 0.07  # of the frame height, at the middle of the way
_FLUTTER_DIP: Final = 0.035
_HOME_ROOM: Final = 0.07  # of the frame's width, kept between a bird and its home
_HOME_STEP: Final = 0.14  # and this much more where it comes in
_ROUND_EDGE: Final = 0.015  # a walker that has gone round a thing ends this near the far edge
_VISIT_SHARE: Final = 0.62  # of a scene: by then a butterfly is at the thing it flies to
_VISIT_FOOT: Final = 0.45  # how far below the top of that thing its foot comes
_NOSE_GAP: Final = 0.04  # of the picture: the gap a swimmer leaves between its nose and a thing
_SWIM_SHARE: Final = 0.45  # of a scene: how long a swim to a thing takes when no words time it
_SWIM_SHARE_TOLD: Final = 0.88  # of a scene: how long a swim takes that the words tell
_SWIM_DRIFT: Final = 0.035  # of the picture: the room a resting swimmer's to and fro needs
_VISIT_SIDE: Final = 0.30  # of that thing's width: it stops at the near side, not over the middle
_PERCH_FOOT: Final = 0.18  # how far below the top of what it lands on its foot rests
_HOP_MS: Final = 900  # from beside a thing onto it: a short, slow descent
_LANDING_MS: Final = 1_400  # a flyer is down by now, while the words still say that it stops
_BOB: Final = {"float": 56, "hop": 82, "travel": 8}  # how high a motion lifts, at 1280 wide
_SET_OFF_AT: Final = 0.5  # share of a scene that teaches before the subject goes away
_ROLL_ROOM: Final = 0.07  # of the frame's width: the room a bike keeps for rolling on slowly
_PROP_GAP: Final = 0.03  # of the frame's width, kept clear between the subject and a thing
_REACHED_OVER: Final = frozenset({"cooking_pot"})  # what a person's hand works over, close by
_BLINK_MS: Final = 900.0  # a stop shorter than this, before it walks on, is none
_BLINK_STEP: Final = 40.0
_REACH_OVER: Final = 0.21  # of the person's height: from its middle to that of the thing
_FEET_IN: Final = 0.1  # of a lying thing's width: its feet stand this far along its end at most
_AIR: Final = 0.07  # a flyer or swimmer rests this far over the ground line
_NEARER: Final = 0.06  # how much lower a close flyer or swimmer sits
_HEADROOM: Final = 0.03
_STAGE_BOB: Final = 24


def _level(self: LayerRenderer) -> tuple[float, float]:
    """Where the subject of this scene rests, as a share of the height, and how much lower than
    usual a close view puts it.
    """

    setting = self._setting
    assert setting is not None
    ground = setting.backdrop.ground_y
    standing = self._on_ground
    nearer = _NEARER if not standing and setting.stage.view == "close" else 0.0
    return (ground if standing else ground - _AIR), nearer


def _way(self: LayerRenderer, scene: LayerScene, ms: float) -> tuple[float, float]:
    """The subject's horizontal position and baseline, including the room for labels."""

    if self._family == "boat":
        start = self._entry_end
        end = self._exit_start if self._exit_start is not None else self._last_ms(scene)
        ms = self._last_ms(scene) * min(max((ms - start) / max(end - start, 1), 0), 1)
    else:
        ms = self._action_time(scene, ms)
    x, base = self._route(scene, ms)
    if (self._stage_walks and self._setting is not None
            and self._setting.stage.action != "play"):
        setting = self._setting
        assert setting is not None
        direction = -1 if setting.mirrored else 1
        gone = 0.0
        for start, before, walk in self._stage_walks:
            if ms >= start:
                gone = before + walk.body((ms - start) / 1000)
        x = self._route(scene, 0)[0] + direction * gone / self.size[0]
    elif (
        self._rig is not None and self._rig.family == BIRD_WALK and self._setting is not None
        and self._setting.travel and not self._walks
        and self._setting.stage.action != "play"
    ):
        # No steps were planned (the staged way is too short, or turns back behind it): a
        # bird on its feet does not glide, it stays where it stands.
        x = self._route(scene, 0)[0]
    return x, base


def _spoken_share(self: LayerRenderer, ms: float) -> float:
    """How much of its way the subject has gone when the words tell when it travels: it goes
    while a travel verb is spoken, faster for a faster verb, and stands in between.
    """

    setting = self._setting
    assert setting is not None
    whole = gone = 0.0
    for start, end, pace in setting.travel:
        weight = PACES[pace][0] * (end - start)
        whole += weight
        share = min(max((ms - start) / max(end - start, 1), 0.0), 1.0)
        came, goes, _on = setting.ridden
        push = 1.0 if came else _PUSH_OFF * goes  # (it sets off with a push of the foot)
        # A ride told over two scenes has its speed at the cut between them.
        gone += weight * (
            _ease(share) + push * share * (1 - share) ** 2 - goes * share * share * (1 - share))
    return gone / whole if whole else 0.0


def _spoken_reach(self: LayerRenderer, scene: LayerScene) -> float:
    """The share of the staged way that the spoken travel covers at its pace. A way to a
    thing is gone in full.
    """

    setting = self._setting
    assert setting is not None
    if setting.stage.action != "cross":
        return 1.0
    full = abs(self._path(scene, self._last_ms(scene))[0] - self._path(scene, 0)[0])
    told = sum(PACES[pace][0] * (end - start) / 1000 for start, end, pace in setting.travel)
    return min(1.0, told / full) if full > 1e-6 else 1.0


def _spoken_time(self: LayerRenderer, scene: LayerScene, ms: float) -> float:
    """The moment of the staged way at which the subject is where the words have taken it."""

    last = self._last_ms(scene)
    first, end = self._path(scene, 0)[0], self._path(scene, last)[0]
    if abs(end - first) < 1e-6:
        return 0.0
    share = self._spoken_share(ms) * self._spoken_reach(scene)
    low, high = 0.0, last
    for _ in range(18):
        middle = (low + high) / 2
        if (self._path(scene, middle)[0] - first) / (end - first) < share:
            low = middle
        else:
            high = middle
    return (low + high) / 2


def _landing_dip(self: LayerRenderer, scene: LayerScene, ms: float) -> float:
    """How far a flyer that has landed, and what it sits on, are pressed down just now."""

    since = self._action_time(scene, ms) - self._landing_ms(scene)
    if since <= 0:
        return 0.0
    return math.sin(math.pi * since / 950) ** 2 * 16 * self.size[0] / 1280


def _landing_ms(self: LayerRenderer, scene: LayerScene) -> float:
    limit = _LANDING_MS if self._resumed() is None else _HOP_MS
    return min(self._last_ms(scene) * .45, limit)


def _action_time(self: LayerRenderer, scene: LayerScene, ms: float) -> float:
    if not self._entry_end:
        return ms
    ms = max(ms, self._entry_end)
    last = self._last_ms(scene)
    end = self._exit_start
    # The final scene catches up before its closing beat, which keeps its original timing.
    if end is None:
        end = max((self._entry_end + last) / 2, last - _SETTLE_MS)
        return ms if ms >= end else end * (ms - self._entry_end) / (end - self._entry_end)
    return last * (min(ms, end) - self._entry_end) / max(end - self._entry_end, 1.0)


_SAIL_FROM = 0.4  # of the picture's width: where a boat starts its way across the lake
_SAIL_TO = 0.8  # ... and where it is at the end of the last scene on the lake: still all in view
_MOOR_FROM = -0.13  # where a boat coming to the bank starts: its bow at the picture's edge, the way
# it came, so the bank is not seen empty while it is still far off
_MOOR_AT = 0.47  # and where it rests by the pier (facing right; mirrored when it faces left)
_MOOR_END = 0.7  # of the scene: it has stopped by then
_PARK_AT = 0.42  # of the picture's width: where a bike put away in its shed stops
_ROLL_BACK: Final = 0.05  # of the picture's width: where a plane starts its take-off run
_PUSH_OFF: Final = 0.7  # of its speed: what a bike that stood has at once when it is ridden off
_RIDDEN: Final = 0.3  # of a ride's way across the picture: gone in the first of two scenes
_ROLL_ON: Final = 0.2  # ... how far on from the middle it is by the time it is up and away
_PARK_BY: Final = 0.7  # of the last scene: a bike that is put away stands by its door
_LIFT_AT: Final = 0.3  # of the take-off scene: the wheels leave the runway at this moment
_FLY_ON: Final = 0.08  # ... how much further a plane flying across the sky goes ahead
_TOUCH_FROM: Final = 0.16  # ... how far behind its stop a plane is when it comes down
_TOUCH_END: Final = 0.75  # of the scene: it has stopped rolling by then
_ROLL_PAST: Final = 0.12  # ... how far past the middle a plane that goes on to the apron rolls
_PARK_FROM: Final = 0.5  # ... how far behind its stop mark it comes on to the apron
_ARRIVE_FROM = 0.55  # of the picture's width: how far behind its stop a train enters
_ARRIVE_END = 0.7  # of the last scene: it has stopped by then
_DRIFT = 0.05  # of the width: how far a running train goes ahead of, and behind, its place


def _sail_x(self: LayerRenderer, scene: LayerScene, ms: float, setting: Setting) -> float:
    """Where a boat is across the picture. On the lake it sails one way the whole story, from
    where it lay to the far edge (a scene's place along the way is its own, so a cut finds the
    boat where the last scene left it); the scene at the bank brings it in from the edge it
    sailed off, to rest by the pier."""

    side = -1 if setting.mirrored else 1  # the way the boat looks, so the way it sails
    share = min(max(ms / max(1.0, self._last_ms(scene)), 0.0), 1.0)
    if getattr(self, "_at_dock", False):
        run = min(share / _MOOR_END, 1.0)
        brake = 1.0 - (1.0 - run) ** 2  # fast at first, slower as it comes up to the pier
        along = _MOOR_FROM + (_MOOR_AT - _MOOR_FROM) * brake
    elif getattr(self, "_scene_count", 0) > 1:
        lake = max(self._scene_count - 1, 1)  # the scenes before the one at the bank
        way = min(max((self.text_scene - 1 + share) / lake, 0.0), 1.0)
        along = _SAIL_FROM + (_SAIL_TO - _SAIL_FROM) * way
    else:
        return 0.5
    return 0.5 + side * (along - 0.5)


_TAKEN_UP_BY: Final = 0.85  # of its flight: by then a plane is on this scene's own way


def _plane_x(self: LayerRenderer, scene: LayerScene, ms: float, action: str) -> float:
    """Where a plane is across the picture: it rolls ahead down the runway before it is up,
    goes on across the sky, and comes in from behind to stop where it lands. One that was up
    in the air at the cut before goes on from where it was."""

    here = _plane_at(self, scene, ms, action)
    if self._start_at is None:
        return here
    gate: tuple[float, object, object] | None = getattr(self, "_gate", None)
    whole = max(1.0, _TAKEN_UP_BY * (self._last_ms(scene) if gate is None else gate[0]))
    left = 1.0 - _ease(min(ms / whole, 1.0))
    return here + (self._start_at[0] - _plane_at(self, scene, 0.0, action)) * left


def _plane_at(self: LayerRenderer, scene: LayerScene, ms: float, action: str) -> float:
    """``_plane_x`` for a scene that starts anew."""

    side = -1.0 if self._facing == "left" else 1.0
    gate: tuple[float, object, object] | None = getattr(self, "_gate", None)
    if gate is not None:
        # It comes down and rolls on, braking, till the scene goes on to the apron; there it
        # rolls in from behind and stops with its nose wheel on the stop mark.
        if ms < gate[0]:
            done = min(max(ms / max(1.0, gate[0]), 0.0), 1.0)
            return 0.5 + side * (-_TOUCH_FROM + (_TOUCH_FROM + _ROLL_PAST) * done * (2.0 - done))
        rolls = max(1.0, rolls_in_ms(self._last_ms(scene) - gate[0]))
        left = 1.0 - min((ms - gate[0]) / rolls, 1.0)
        return _stop_x(self) - side * _PARK_FROM * left * left
    share = min(max(ms / max(1.0, self._last_ms(scene)), 0.0), 1.0)
    if action == "rise":
        run = min(share / _LIFT_AT, 1.0)  # it speeds up along the runway, then climbs away
        ahead = -_ROLL_BACK + 0.14 * run * run + (_ROLL_ON - 0.09) * max(
            (share - _LIFT_AT) / (1 - _LIFT_AT), 0.0)
    elif action != "descend" and not scene.reveal and self._altitude(scene, ms) > 0.5:
        ahead = _ROLL_ON - 0.1 + _FLY_ON * _ease(share)
    elif action == "descend":
        left = 1.0 - min(share / _TOUCH_END, 1.0)
        ahead = -_TOUCH_FROM * left * left
    else:
        return _stop_x(self) if getattr(self, "_parked", False) else 0.5
    return 0.5 + side * ahead


def _stop_x(self: LayerRenderer) -> float:
    """Where a plane stands on the apron: its nose wheel on the picture's stop mark."""

    kept: float | None = getattr(self, "_stop_at", None)
    if kept is not None:
        return kept
    bounds = self._subject.getchannel("A").getbbox()
    figures = self.gear_figures or ()
    at = nose_wheel_at(self._subject, figures[0]) if len(figures) == 3 else None
    if at is None:
        at = 0.16 if self._facing == "left" else 0.84
    stop = T_MARK
    if bounds is not None:
        wheel = bounds[0] + at * (bounds[2] - bounds[0]) - self._subject.width / 2
        stop = T_MARK - wheel / self.size[0]
    self._stop_at = stop
    return stop


def plane_tilt(self: LayerRenderer, scene: LayerScene, ms: float, action: str) -> float:
    """The plane's lean in degrees, positive turning it anticlockwise: the nose lifts as it
    climbs, drops a little coming down, and the wings bank as it goes across the sky."""

    gate = getattr(self, "_gate", None)
    whole = gate[0] if gate is not None and action == "descend" else self._last_ms(scene)
    share = min(max(ms / max(1.0, whole), 0.0), 1.0)
    up = 1.0 if self._facing == "right" else -1.0  # the way a nose lifts
    if action == "rise":
        return up * 13 * math.sin(math.pi * min(max((share - 0.1) / 0.85, 0.0), 1.0))
    if action == "descend":
        nose_down = math.sin(math.pi * min(share / 0.5, 1.0))
        flare = math.sin(math.pi * min(max((share - 0.5) / 0.27, 0.0), 1.0))
        return up * (4 * flare - 7 * nose_down)
    return 5 * math.sin(math.tau * (1.3 * share + 0.1)) + up * 2 * math.sin(math.tau * share)


def _drift(self: LayerRenderer, scene: LayerScene, ms: float, setting: Setting) -> float:
    """How far a train that is going somewhere has gone along the picture in this scene (positive
    toward the way it faces): it starts a little behind its place and ends a little ahead of it,
    so it is seen to travel and not only the scenery behind it."""

    if not setting.travel or scene.is_last:
        return 0.0
    share = min(max(ms / max(1.0, self._last_ms(scene)), 0.0), 1.0)
    return _DRIFT * (2.0 * _ease(share) - 1.0)


# How far from a fire a person stops, in its own heights (see ``held.firehose``).
def _on_without_a_stop(self: LayerRenderer, scene: LayerScene) -> tuple[float, float]:
    """The part of its told way (from, to, as shares of its clock) a person goes when it walks
    in before it, or out of the picture after it: it goes on as it comes in, and arrives as it
    sets off again, and does not stand for a blink between two walks."""

    setting = self._setting
    leaves = self._exit_start
    if self._family != "person" or setting is None or leaves is None or (
            setting.stage.action != "go_to"):
        return 0.0, 1.0
    # Its way is told on the scene's whole clock, gone between coming in and leaving.
    last = self._last_ms(scene)
    first, end = self._path(scene, 0)[0], self._path(scene, last)[0]
    real = (leaves - (self._entry_end or 0.0)) / max(last, 1.0)
    sets = next((step * _BLINK_STEP for step in range(1, int(last / _BLINK_STEP) + 1)
                 if abs(self._path(scene, step * _BLINK_STEP)[0] - first) > 1e-3), 0.0)
    there = next((step * _BLINK_STEP for step in range(1, int(last / _BLINK_STEP) + 1)
                  if abs(self._path(scene, step * _BLINK_STEP)[0] - end) < 1e-3), last)
    return (sets / last if self._entry_end and 0 < sets * real < _BLINK_MS else 0.0,
            there / last if 0 < (last - there) * real < _BLINK_MS else 1.0)


def _rolled_on(first: float, way: float, margin: float) -> float:
    """Where wheels that stand at ``first`` (0-1 across the picture) end when they roll on
    ``way`` further, kept inside the picture; ``first`` itself if that would be backwards."""

    last = min(max(first + way, margin), 1 - margin)
    return last if (last - first) * way > 0 else first


_FIRE_ROOM: Final = 0.95


def _route(self: LayerRenderer, scene: LayerScene, ms: float) -> tuple[float, float]:
    """The staged path, starting where the preceding scene left the drawing."""
    setting = self._setting
    assert setting is not None
    if setting.swim is not None:
        # One stretch of water told over several scenes: it goes on from where it was.
        moment = ms / max(1.0, self._last_ms(scene))
        self._swim_pace = setting.swim.pace(moment)
        x, middle = setting.swim.at(setting.swim.share(moment))
        return x, middle + self._subject.height / (2 * self.size[1])
    if self._tracks_subject:
        if self._family in ("boat", "swim"):
            dock = self._family == "boat" and self.boat_load[0]
            near = .07 * _ease(ms / min(1_100, max(1, self._last_ms(scene)))) if dock else 0.0
            held = _swim_hold(self, scene, ms)
            if held is not None:
                return held + _rest_glide(self, scene, ms, held), self._water_y
            if self._family == "boat":
                return _sail_x(self, scene, ms, setting) - near, self._water_y
            return .5 - near, self._water_y
        ground = setting.backdrop.ground_y
        if self.taxis:
            high = max(.49, self._subject.height / self.size[1] + .10)
            amount = self._altitude(scene, ms)
            action = "stay" if setting is None else setting.stage.action
            share = min(max(ms / max(1.0, self._last_ms(scene)), 0.0), 1.0)
            wave = .025 * math.sin(math.tau * share) if amount >= 1.0 and action != "rise" else 0.0
            return _plane_x(self, scene, ms, action), ground + (high - ground) * amount - wave
        if self.train and self.wagons:
            # The whole train (engine and its wagons) is centred in the picture, not the engine.
            consist = rig_motion.consist_of(self)
            if consist is not None:
                side = 1 if self._facing == "left" else -1
                centre = .5 - side * (consist.reach / (2 * self.size[0])
                                      + _drift(self, scene, ms, setting))
                if scene.is_last:  # it rolls in from behind and brakes to a stop where it goes
                    stop = max(1.0, _ARRIVE_END * scene.duration_ms)
                    left = 1.0 - min(max(ms / stop, 0.0), 1.0)
                    centre += side * _ARRIVE_FROM * left * left
                return centre, ground
            # Library wagons behind the engine: the engine sits a little ahead of the middle
            # and, in the last scene, rolls in and brakes to a stop all the same.
            side = 1 if self._facing == "left" else -1
            centre = .5 - side * (.12 + _drift(self, scene, ms, setting))
            if scene.is_last:
                stop = max(1.0, _ARRIVE_END * scene.duration_ms)
                left = 1.0 - min(max(ms / stop, 0.0), 1.0)
                centre += side * _ARRIVE_FROM * left * left
            return centre, ground
        return .5, ground
    if self._family == "wings" and not self._bird and setting.stage.action == "land_on":
        return self._path(scene, ms)
    if self._family == "swim" and self._swim_target() is not None:
        return self._path(scene, ms)  # beside its thing at every moment, not a blend to the end
    start_x, start_base = self._path(scene, 0)
    last_ms = self._last_ms(scene)
    if setting.travel and self._family != "swim":  # a swimmer's visit is timed by the scene
        x, base = self._path(scene, self._spoken_time(scene, ms))
        end_x, _ = self._path(scene, self._spoken_time(scene, last_ms))
    else:
        whole = self._last_ms(scene)
        begins, ends = _on_without_a_stop(self, scene)
        told_ms = whole * begins + ms * (ends - begins)
        if self._family == "wheels" and getattr(self, "_parks", 0) == 2:
            told_ms = min(ms / _PARK_BY, last_ms)  # it stands at its door well before the end
        x, base = self._path(scene, told_ms)
        end_x, _ = self._path(scene, last_ms)
    span = end_x - start_x
    share = min(max((x - start_x) / span, 0.0), 1.0) if abs(span) > 1e-6 else 0.0
    half_width = self._subject.width / (2 * self.size[0])
    margin = half_width + _SAFE
    rig = self._rig
    if isinstance(rig, BendingRig) and rig.short_legged_bird and scene.motion == "travel":
        margin += rig.waddle_side_room / self.size[0]
    first = min(max(start_x, margin), 1 - margin)
    last = min(max(end_x, margin), 1 - margin)
    if self._family != "swim":  # a swimmer is in the water, over the things on the bottom
        first, last = self._beside_things(scene, first, last, start_base)
    if self._family == "wheels" and getattr(self, "_parks", False) and (
            setting.stage.action == "cross"):
        last = _PARK_AT  # a bike that is put away stops at the door, not past it
    if setting.ridden[2]:
        last = first + _RIDDEN * (last - first)  # it has a second scene to ride through
    if setting.gone_round() is not None:
        # It does not stop before the thing: it goes on behind it and out at its far side.
        far = half_width + _ROUND_EDGE
        last = far if setting.mirrored else 1 - far
    resumed = self._resumed()
    if resumed:
        # Begin the next flight at the cut. Follow the spoken travel interval
        # instead of returning to a default starting point during a label.
        first, previous_base = resumed
        base += (previous_base - start_base) * (1 - share)
    if self._start_at is not None:
        first, previous_base = self._start_at
        if self._family == "wheels":
            # Wheels that stayed in the picture across the cut start where they stopped, but
            # never over a thing of this scene (a bush between the wheels): the cut moves them
            # to the nearest clear ground.
            first = self._beside_things(scene, first, last, start_base)[0]
            if setting.stage.action == "cross" and (last - first) * (end_x - start_x) < 0:
                # The way of this scene would end behind where they stand (they have already
                # come further than its words take them): they roll on from where they stand,
                # as far as those words take them, and never backwards. One that is being put
                # away and is already past its door stays where it is.
                onward = 0.0 if getattr(self, "_parks", 0) else end_x - start_x
                last = _rolled_on(first, onward, margin)
        if self._walking_bird and setting.travel and setting.stage.action == "cross":
            # It goes on from where it stands, as far as the words take it.
            last = min(max(first + end_x - start_x, margin), 1 - margin)
        settle: float = _CROSSING_MS
        if self._perch_margin:
            settle = min(settle, max(1, self._last_ms(scene) * .45))
        base += (previous_base - start_base) * (1 - _ease(ms / settle))
    if self._walking_bird and self._family != "swim":
        # What it has pecked at lies before it: it stands on there, it does not jump aside.
        stood = self._start_at is not None
        first = _clear_of_heaps(self, setting, first, half_width, margin, stood=stood)
        last = _clear_of_heaps(self, setting, last, half_width, margin,
                               stood=stood and setting.stage.action != "cross")
    home = next((t for t in setting.things if kind_of(t.name) == "home"), None)
    behind = home is not None and _stands_behind(self, setting, home)
    if (self._walking_bird and setting.stage.action == "cross" and self._start_at is None
            and not self._goes_home and current_subject() in rig_motion.AUTO_BIRD_SUBJECTS):
        # A ground fowl steps out into the yard: out of its home when that stands behind it, else
        # it comes in from beyond the edge it faces away from; it is not found standing there.
        if behind and home is not None and home.doorway is not None:
            first = min(max(home.doorway.foot[0] / self.size[0], margin), 1 - margin)
        else:
            first = 1.0 + half_width if setting.mirrored else -half_width
    if home is not None and self._walking_bird and not self._goes_home and not behind:
        # It keeps clear of its home, with room for its food between them; where it comes
        # in it stops a step short, so that it still has a way to go towards it.
        bounds = home.picture.getchannel("A").getbbox() or (0, 0, *home.picture.size)
        room = half_width + _HOME_ROOM + (_HOME_STEP if self._start_at is None else 0.0)
        if setting.mirrored:
            near = min((home.corner[0] + bounds[2]) / self.size[0] + room, 1 - margin)
            last = max(last, near)
        else:
            near = max((home.corner[0] + bounds[0]) / self.size[0] - room, margin)
            last = min(last, near)
    elif home is not None and behind and self._walking_bird and not self._goes_home:
        # A home behind it is not leant on: the tail keeps a clear gap from its wall.
        bounds = home.picture.getchannel("A").getbbox() or (0, 0, *home.picture.size)
        room = half_width + _HOME_ROOM
        if setting.mirrored:
            last = min(last, max((home.corner[0] + bounds[0]) / self.size[0] - room, margin))
        else:
            last = max(last, min((home.corner[0] + bounds[2]) / self.size[0] + room, 1 - margin))
    elif home is not None and any(thing.carried for thing in setting.things):
        # What it carries home it takes all the way: it stops beside its home, a clear gap
        # from it, where the home stands when the picture has gone by.
        bounds = home.picture.getchannel("A").getbbox() or (0, 0, *home.picture.size)
        there = home.corner[0] + (0 if home.anchored else setting.shift(1.0))
        room = half_width + _HOME_ROOM
        if setting.mirrored:
            last = min(max((there + bounds[2]) / self.size[0] + room, margin), 1 - margin)
        else:
            last = min(max((there + bounds[0]) / self.size[0] - room, margin), 1 - margin)
    if (self._walking_bird and setting.stage.action == "cross" and self._start_at is None
            and not self._goes_home and current_subject() in rig_motion.AUTO_BIRD_SUBJECTS):
        # The step out into the yard is a clear walk, well into the picture, not a few paces.
        last = 0.62 if setting.mirrored else 0.38
        if behind:  # it walks away from its home, well out into the yard
            last = 0.40 if setting.mirrored else 0.60
        last = _clear_of_heaps(self, setting, last, half_width, margin)
    if (self._family == "wings" and not self._bird and abs(last - first) > _FLUTTER_WAY
            and setting.stage.action in _FLUTTER_ACTIONS):
        # A butterfly does not slide along a line: it rises over the way and dips twice,
        # and both ends stay where the scenes before and after expect them.
        over = math.sin(math.pi * share)
        swell = _FLUTTER_RISE * over + _FLUTTER_DIP * over * math.sin(math.tau * 2 * share)
        ceiling = (self._subject.height + self._bob(scene)) / self.size[1] + _HEADROOM
        base = max(min(base, ceiling), base - swell)
    return first + (last - first) * share, base


def _clear_of_heaps(
    self: LayerRenderer, setting: Setting, x: float, half_width: float, margin: float,
    *, stood: bool = False,
) -> float:
    """Where a bird that does not peck in this scene stands: not behind a heap of food that
    lies before it (the heap is drawn in front of the bird, and the bird would stand with its
    feet hidden). The food is served where the beak comes down, in the scene that pecks; the
    scenes around it keep the bird at the heap's side, but not one that has ``stood`` there since
    it ate of it: the rest of the heap is drawn behind it."""

    if any(told in ("peck", "strike") for _begin, _end, told in setting.gestures):
        return x
    width = self.size[0]
    for food in setting.things:
        if food.eaten is None or (stood and food.eaten[0][1] < 1.0):
            continue
        seen = food.picture.getchannel("A").getbbox() or (0, 0, *food.picture.size)
        shift = 0 if food.anchored else setting.shift(0.0)
        left = (food.corner[0] + shift + seen[0]) / width - half_width - _PROP_GAP
        right = (food.corner[0] + shift + seen[2]) / width + half_width + _PROP_GAP
        if left < x < right:
            x = min(max(right if x - left >= right - x else left, margin), 1 - margin)
    return x


def _stands_behind(self: LayerRenderer, setting: Setting, home: Placed) -> bool:
    """Does the home stand at the end the subject looks away from?"""

    box = home.picture.getchannel("A").getbbox() or (0, 0, *home.picture.size)
    middle = (home.corner[0] + (box[0] + box[2]) / 2) / self.size[0]
    return (middle > 0.5) == setting.mirrored


def _beside_things(
    self: LayerRenderer, scene: LayerScene, first: float, last: float, base: float,
) -> tuple[float, float]:
    """The ends of the way, moved so that the subject stands beside the things of the scene
    with a clear gap and never over one. A thing it plays with or lands on is its to touch.
    """

    setting = self._setting
    assert setting is not None
    width, height = self.size
    if self._resumed() is not None:
        return first, last  # it goes on from where it already rests
    visiting = (self._family == "wings" and not self._bird
                and setting.stage.action == "go_to")
    touched = (setting.stage.goal
               if setting.stage.action in ("play", "land_on") or visiting else None)
    reached = next((t for t in setting.things if t.name == touched), None)
    half = self._subject.width / (2 * width) + _PROP_GAP
    if self._family == "wheels" and setting.stage.action == "go_to":
        half += _ROLL_ROOM  # it rolls on slowly after it has stopped: the thing comes up to it
    feet = base * height
    head = feet - self._subject.height - self._bob(scene)
    moved = setting.shift(1.0)
    walls: list[tuple[float, float]] = []  # where the middle of the subject cannot be
    pecks = any(told in ("peck", "strike") for _begin, _end, told in setting.gestures)
    for thing in setting.things:
        bounds = thing.picture.getchannel("A").getbbox()
        if (bounds is None or thing.name == touched or thing.anchored
                # food is served where the beak comes down; in a scene without a peck it is
                # only there, and the bird stands beside it, never behind the heap
                or (thing.eaten is not None and pecks)
                or (self._goes_home and thing.doorway is not None)  # its way goes in
                # One that walks goes onto or past a thing lying on the ground; wheels stop at
                # it, and so does a person going to it ("tới bên vũng nước") and one that goes
                # to do something at it standing (drink at the water).
                or (thing.name in _LYING_ON_WAY and self._family != "wheels"
                    and not (setting.stage.action == "go_to"
                             and thing.name == setting.stage.goal
                             and setting.gone_round() is not thing
                             and (self._family == "person" or any(
                                 span[2] in _DONE_STANDING for span in self._limb_spans))))
                or (thing.name == "seaweed" and setting.stage.action == "go_to")):
            continue
        middle = thing.corner[0] + thing.picture.width / 2
        if reached is not None and (
            reached.corner[0] <= middle <= reached.corner[0] + reached.picture.width
        ):
            continue  # it grows in the thing the subject goes to
        top, bottom = thing.corner[1] + bounds[1], thing.corner[1] + bounds[3]
        if bottom <= head or top >= feet:
            continue  # it hangs above the subject, or lies below it
        left, right = thing.corner[0] + bounds[0], thing.corner[0] + bounds[2]
        left, right = min(left, left + moved), max(right, right + moved)
        if (thing.name in _LYING_ON_WAY and self._family == "legs"
                and thing.name == setting.stage.goal
                and any(span[2] in _DONE_STANDING for span in self._limb_spans)):
            # It goes to a thing lying on the ground to do something at it standing (drink at
            # the water): what it holds out before its feet (a head, a trunk) reaches well over
            # the thing, and its feet come no further than the thing's end, where it stands on
            # the far bank (``_round_lying``).
            lain = right - left
            over = min(_VISIT_SIDE * lain, half * width - self._feet_reach() + _FEET_IN * lain)
            near = max(half - max(over, 0.0) / width, 0.0)
            walls.append((left / width - near, right / width + near))
            continue
        if thing.name in _REACHED_OVER and self._family == "person":
            # It stands right at the thing its hand works over (a cook at the pot): the ladle
            # it holds out comes down in the middle of the pot, not in the air beside it.
            near = _REACH_OVER * self._subject.height
            walls.append(((min(middle, middle + moved) - near) / width,
                          (max(middle, middle + moved) + near) / width))
            continue
        walls.append((left / width - half, right / width + half))
    if not walls:
        return first, last
    safe = self._subject.width / (2 * width) + _SAFE
    rooms: list[tuple[float, float]] = []
    low = safe
    for left, right in sorted(walls):
        if left > low:
            rooms.append((low, left))
        low = max(low, right)
    if low < 1 - safe:
        rooms.append((low, 1 - safe))
    if not rooms:
        return first, last  # the picture has no free place this wide
    ahead, behind = max(first, last), min(first, last)

    def shared(room: tuple[float, float]) -> tuple[float, float]:
        reach = min(room[1], ahead) - max(room[0], behind)
        away = max(room[0] - first, first - room[1], 0.0)
        return reach, -away

    room = max(rooms, key=shared)
    return min(max(first, room[0]), room[1]), min(max(last, room[0]), room[1])


def _path(self: LayerRenderer, scene: LayerScene, ms: float) -> tuple[float, float]:
    setting = self._setting
    assert setting is not None
    if setting.stage.action == "play" and setting.things:
        toy = next((item for item in setting.things if item.name == setting.stage.goal), None)
        if toy is not None:
            direction = -1 if setting.mirrored else 1
            centre = toy.corner[0] + toy.picture.width / 2
            alpha = self._subject.getchannel("A")
            feet = alpha.crop(
                (0, round(alpha.height * 0.7), alpha.width, alpha.height)
            ).getbbox()
            front = (feet[0] if setting.mirrored else feet[2]) if feet else alpha.width / 2
            foot_offset = front - alpha.width / 2
            if self._bird:
                foot_offset = direction * alpha.width * .43
            contact = centre - direction * toy.picture.width / 2 - foot_offset + direction * 3
            start = self.size[0] * (0.60 if setting.mirrored else 0.40)
            progress = ms / max(self._last_ms(scene), 1.0)
            x = start + (contact - start) * _ease(progress / 0.45)
            if not self._bird:
                x += direction * self.size[0] * 0.045 * _ease((progress - 0.50) / 0.38)
            return x / self.size[0], setting.backdrop.ground_y
    resumed = self._resumed()
    if resumed is not None and setting.stage.action in ("stay", "wag", "wave", "bob"):
        return resumed
    if self._family == "wings" and setting.stage.action == "leave":
        return resumed or (.5, self._level()[0])
    if self._family == "wings" and not self._bird and setting.stage.action == "land_on":
        prop = next((t for t in setting.things if t.name == setting.stage.goal), None)
        if prop is not None:
            progress = 1 - max(0, 1 - ms / max(self._landing_ms(scene), 1)) ** 2
            # Snap the contact once. The wing mesh adds varying integer padding
            # and rounding a half-pixel after that would jiggle the body.
            x = (prop.corner[0] + prop.picture.width // 2) / self.size[0]
            depth = .5 if prop.anchored else _PERCH_FOOT
            foot = (prop.corner[1] + round(depth * prop.picture.height)) / self.size[1]
            start, top = resumed or (.68 if x < .5 else .32, min(.54, foot - .1))
            base = top + (foot - top) * progress
            return start + (x - start) * progress, base
    if self._family == "wings" and not self._bird and setting.stage.action == "go_to":
        prop = next((t for t in setting.things if t.name == setting.stage.goal), None)
        if prop is not None:
            # It flies to the thing the words name and comes down to it: it does not pass
            # above it and on out of the picture.
            share = _ease(ms / max(self._last_ms(scene) * _VISIT_SHARE, 1))
            x = (prop.corner[0] + prop.picture.width / 2) / self.size[0]
            tall = (self._subject.height + self._bob(scene)) / self.size[1] + _HEADROOM
            level = max(self._level()[0], tall)
            foot = max((prop.corner[1] + _VISIT_FOOT * prop.picture.height) / self.size[1],
                       tall)
            bloom = next((t for t in setting.things if t.anchored and t.name == "flower"), None)
            if bloom:
                # Hover above the bloom, leaving room for a downward approach.
                centre = bloom.corner[1] + bloom.picture.height / 2
                foot = max(tall, centre / self.size[1] - .12)
            start = .25 if x >= .5 else .75
            # It stops at the near side of the thing, where what grows in it is still seen.
            x -= math.copysign(_VISIT_SIDE * prop.picture.width / self.size[0], x - start)
            return start + (x - start) * share, level + (foot - level) * share
    if self._bird and setting.stage.action == "land_on" and setting.perch is not None:
        progress = _ease(ms / max(self._last_ms(scene) * .45, 1))
        target, foot = setting.perch
        foot = max(foot, (self._subject.height + 4) / self.size[1])
        start = .80 if setting.mirrored else .20
        return start + (target - start) * progress, foot - .10 * (1 - progress)
    if self._family == "swim":
        visit = _swim_visit(self, scene, ms)
        if visit is not None:
            return visit
    goal = setting.goal
    if (goal is None and self._family == "person" and setting.stage.action == "go_to"
            and current_subject() in rig_motion.PROFESSIONS):
        # What a person goes to is often painted into the picture itself (a flower in the meadow),
        # not a prop with a place: it walks on towards the far side it faces, and stops there.
        picks = any(name == "flower_grows" for _start, _end, name in setting.gestures)
        goal = (_PICKS_AT if picks else _SCENERY_AT, setting.backdrop.ground_y)
    x, base, depth = move_at(
        setting.stage.action,
        ms / max(self._last_ms(scene), 1.0),
        grounded=self._on_ground,
        ground=setting.backdrop.ground_y,
        goal=goal,
        after=self._after,
        near=setting.painted,
    )
    if (self._family == "person" and goal is not None and setting.stage.action == "go_to"
            and "fire" in (setting.stage.goal or "")):
        # Nobody walks up to a fire: it stops a hose's length off, the water's way to it.
        x = min(x, goal[0] - _FIRE_ROOM * self._subject.height / self.size[0])
    if self._family == "swim" and self._water_bounds is not None:
        base = self._water_y + self._subject.height / (2 * self.size[1])
        return (1 - x if setting.mirrored else x), base
    if self._on_ground:
        base = setting.backdrop.ground_y
    else:
        base += self._level()[1] * min(max((depth - 0.3) / 0.7, 0.0), 1.0)
    height = self.size[1]
    tall = self._subject.height + (0 if self._lift else self._bob(scene))
    lift = self._lift
    if self._on_ground and (self._entry_end or self._exit_start is not None):
        lift = 0
    base = max(base - lift / height, tall / height + _HEADROOM)
    return (1 - x if setting.mirrored else x), base


def _swim_target(self: LayerRenderer):
    """The thing a swimmer is told to swim to in this scene (weed, pebble), if any."""

    setting = self._setting
    if self._family != "swim" or setting is None or self._water_bounds is None:
        return None
    if setting.stage.action not in ("go_to", "cross"):
        return None
    prop = next((t for t in setting.things if t.name == setting.stage.goal), None)
    if prop is None:
        prop = next((t for t in setting.things if not t.anchored), None) or next(
            iter(setting.things), None)
    return prop


def _ink(picture: Image.Image) -> tuple[int, int, int, int]:
    """Where the drawing itself lies in a picture, without its clear margin."""

    return picture.getchannel("A").point(lambda v: 255 if v > 40 else 0).getbbox() or (
        0, 0, picture.width, picture.height)


def _swim_visit(self: LayerRenderer, scene: LayerScene, ms: float) -> tuple[float, float] | None:
    """A swimmer told to swim to a thing swims from the far side to the thing and stops beside
    it: its nose just short of the thing's near edge, never over it. The thing is followed as the
    camera carries it, so the swimmer stays beside it to the end of the scene.

    It goes while the words say so (``Setting.travel``), else over the first part of the scene,
    and gently: it gathers way and slows down, never a jump. A way told over several scenes
    (``Setting.leg``) is shared between them, each going on where the one before stopped.
    """

    setting = self._setting
    assert setting is not None
    prop = self._swim_target()
    if prop is None:
        return None
    width = self.size[0]
    last = max(self._last_ms(scene), 1.0)
    progress = ms / last
    # Where the thing is drawn in this frame (the renderer pastes it at its corner plus the
    # camera's shift), and where its drawing lies inside its picture.
    moved = 0 if prop.anchored else setting.shift(progress)
    ink = _ink(prop.picture)
    centre = (prop.corner[0] + moved + (ink[0] + ink[2]) / 2) / width
    way = -1 if centre < .5 else 1  # the way it swims across the picture
    # The swimmer's nose is the end of its drawing in the way it swims.
    target, low, high = _beside_x(self, prop, progress)
    # The far side, whole in the picture: where it also keeps its place while it rests
    # (``_swim_hold``), so a swim that follows a rest starts where the rest left it.
    start = high - _SWIM_DRIFT if way < 0 else low + _SWIM_DRIFT
    target = min(target, start) if way < 0 else max(target, start)
    # The words time the swim only as far as they say that it swims: the way is spread over the
    # whole scene (it is at the thing shortly before the scene ends), so that it never hangs in
    # the water through the words that do not say where it goes, nor reaches the thing only as
    # the video stops.
    own = _SWIM_SHARE_TOLD if setting.travel else _SWIM_SHARE
    reach = min(max(ms / (last * own), 0.0), 1.0)
    share = _ease(reach)
    part, parts = setting.leg
    begins = start + (target - start) * (part - 1) / parts
    stops = start + (target - start) * part / parts
    x = begins + (stops - begins) * share
    # How fast it goes now (0 where it rests, 1 at full speed): the tail beats with it.
    self._swim_pace = 4 * reach * (1 - reach)
    level = self._water_y
    if part == parts:
        # A thing that lies on the bottom (a stone) is reached, not passed by overhead: on
        # the last of the way the swimmer comes down to it.
        level += (_beside_level(self, prop, ink) - level) * share
    base = level + self._subject.height / (2 * self.size[1])
    return x, base  # the things are already laid out the way the scene faces


def _beside_level(
    self: LayerRenderer, prop: Placed, ink: tuple[int, int, int, int],
) -> float:
    """How deep a swimmer's middle is beside ``prop`` (a share of the height): level with the
    thing's own middle, never higher than the open water it swims in and never so deep that its
    belly is under the thing's foot."""

    height = self.size[1]
    middle = (prop.corner[1] + (ink[1] + ink[3]) / 2) / height
    foot = (prop.corner[1] + ink[3]) / height
    deepest = foot - self._subject.height / (2 * height)
    return float(max(self._water_y, min(middle, deepest)))


def _beside_x(self: LayerRenderer, prop, progress: float) -> tuple[float, float, float]:
    """Where a swimmer's middle is when its nose stands just short of ``prop``'s near edge,
    and the room it has between the picture's sides (all as shares of the width)."""

    setting = self._setting
    assert setting is not None
    width = self.size[0]
    moved = 0 if prop.anchored else setting.shift(progress)
    ink = _ink(prop.picture)
    centre = (prop.corner[0] + moved + (ink[0] + ink[2]) / 2) / width
    half = (ink[2] - ink[0]) / (2 * width)
    way = -1 if centre < .5 else 1
    body = _ink(self._subject)
    front = ((body[2] if way > 0 else body[0]) - self._subject.width / 2) / width
    target = centre - way * half - front - way * _NOSE_GAP
    low, high = _subject_room(self, body, width)
    return min(max(target, low), high), low, high


def _rest_glide(self: LayerRenderer, scene: LayerScene, ms: float, held: float) -> float:
    """A resting swimmer glides a little towards the middle and back, so it never hangs still
    for the whole scene; it is back where it rests at the cut, where a swim goes on from it."""

    if self._family != "swim" or getattr(self._setting, "beside", None) is not None:
        return 0.0
    share = min(max(ms / max(1.0, self._last_ms(scene)), 0.0), 1.0)
    way = 1.0 if held < 0.5 else -1.0
    return way * 1.6 * _SWIM_DRIFT * math.sin(math.pi * share)


def _swim_hold(
    self: LayerRenderer, scene: LayerScene | None = None, ms: float = 0.0,
) -> float | None:
    """Where a swimmer keeps its place while a thing of the story stands in the picture and no
    words send it there: at the far side from the thing, whole in the picture, with the thing
    ahead of it. A swim to the thing in the next scene starts from the same place.
    """

    setting = self._setting
    if self._family != "swim" or setting is None or self._water_bounds is None:
        return None
    if setting.beside is not None and scene is not None:
        # The scene before sent it to this thing: it stays beside it.
        near = next((t for t in setting.things if t.name == setting.beside), None)
        if near is not None:
            return _beside_x(self, near, ms / max(self._last_ms(scene), 1.0))[0]
    prop = next((t for t in setting.things if not t.anchored and t.kept_clear), None)
    if prop is None:
        return None
    width = self.size[0]
    ink = _ink(prop.picture)
    ahead = (prop.corner[0] + (ink[0] + ink[2]) / 2) / width < .5
    low, high = _subject_room(self, _ink(self._subject), width)
    return high - _SWIM_DRIFT if ahead else low + _SWIM_DRIFT


def _subject_room(
    self: LayerRenderer, body: tuple[int, int, int, int], width: int,
) -> tuple[float, float]:
    """The middle positions that keep the whole swimmer inside the picture."""

    half = self._subject.width / 2
    return (half - body[0]) / width + .005, 1 - (body[2] - half) / width - .005


def _resumed(self: LayerRenderer) -> tuple[float, float] | None:
    """Where a butterfly rested when the place before blended into this one: the middle of
    its way across and its foot, as shares of the picture. It goes on from there.
    """

    before = self._pushes[0]
    if before is None or not before.resting or self._family != "wings" or self._bird:
        return None
    width, height = self.size
    return before.centre[0] / width, (before.centre[1] + self._subject.height / 2) / height


def _bob(self: LayerRenderer, scene: LayerScene) -> float:
    """The room above the subject that its own movement uses."""

    is_bob = self._setting is not None and self._setting.stage.action == "bob"
    staged_bob = _STAGE_BOB if is_bob else 0
    return (_BOB.get(scene.motion, 4) + staged_bob) * self.size[0] / 1280


def _taught_first(self: LayerRenderer, scene: LayerScene) -> LayerScene:
    """In a scene that takes the subject away, what is taught comes before it sets off."""

    taught = [event for event in scene.events if event.template in _TAUGHT]
    if not taught or self._setting is None or self._setting.stage.action not in SETS_OFF:
        return scene
    if self._setting.travel:
        return scene  # the words say when it goes: it sets off from afar as they are spoken
    travel_ms = min(2_000, scene.duration_ms * (1 - _SET_OFF_AT))
    latest = scene.duration_ms - travel_ms
    taught_until = max(event.end_ms for event in taught)
    set_off = min(latest, max(_SET_OFF_AT * scene.duration_ms, taught_until))
    self._after = set_off / scene.duration_ms
    return scene
