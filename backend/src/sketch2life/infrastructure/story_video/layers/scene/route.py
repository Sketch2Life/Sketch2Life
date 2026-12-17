"""Where the subject goes in a scene: its way, route and path, timed by the words."""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, Final

from sketch2life.domain.layer_moves import SETS_OFF, move_at
from sketch2life.domain.layer_scene import LayerScene
from sketch2life.infrastructure.story_video.layers.core.bend import BIRD_WALK, BendingRig
from sketch2life.infrastructure.story_video.layers.core.render_shared import (
    _SAFE,
    _SETTLE_MS,
    _TAUGHT,
    _ease,
)
from sketch2life.infrastructure.story_video.layers.families.quadruped.rendering import (
    _DONE_STANDING,
)
from sketch2life.infrastructure.story_video.layers.scene.crossing import _CROSSING_MS, _LYING_ON_WAY
from sketch2life.infrastructure.story_video.layers.scene.set_pieces import kind_of
from sketch2life.infrastructure.story_video.layers.scene.verbs import PACES

if TYPE_CHECKING:
    from sketch2life.infrastructure.story_video.layers.scene.renderer import LayerRenderer

_FLUTTER_ACTIONS: Final = ("enter", "cross", "go_to")
_FLUTTER_WAY: Final = 0.08  # a shorter way is a hover, which already bobs
_FLUTTER_RISE: Final = 0.07  # of the frame height, at the middle of the way
_FLUTTER_DIP: Final = 0.035
_HOME_ROOM: Final = 0.07  # of the frame's width, kept between a bird and its home
_HOME_STEP: Final = 0.14  # and this much more where it comes in
_ROUND_EDGE: Final = 0.015  # a walker that has gone round a thing ends this near the far edge
_VISIT_SHARE: Final = 0.62  # of a scene: by then a butterfly is at the thing it flies to
_VISIT_FOOT: Final = 0.45  # how far below the top of that thing its foot comes
_VISIT_SIDE: Final = 0.30  # of that thing's width: it stops at the near side, not over the middle
_PERCH_FOOT: Final = 0.18  # how far below the top of what it lands on its foot rests
_HOP_MS: Final = 900  # from beside a thing onto it: a short, slow descent
_LANDING_MS: Final = 1_400  # a flyer is down by now, while the words still say that it stops
_BOB: Final = {"float": 56, "hop": 82, "travel": 8}  # how high a motion lifts, at 1280 wide
_SET_OFF_AT: Final = 0.5  # share of a scene that teaches before the subject goes away
_PROP_GAP: Final = 0.03  # of the frame's width, kept clear between the subject and a thing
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
        gone += weight * _ease((ms - start) / max(end - start, 1))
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


def _route(self: LayerRenderer, scene: LayerScene, ms: float) -> tuple[float, float]:
    """The staged path, starting where the preceding scene left the drawing."""
    setting = self._setting
    assert setting is not None
    if self._family == "boat":
        direction = -1 if setting.mirrored else 1
        margin = self._subject.width / (2 * self.size[0]) + _SAFE
        travel = (.10 if setting.stage.action in
                  ("stay", "cross", "enter", "leave", "go_to") else 0.0)
        first = .5 - direction * travel / 2
        last = .5 + direction * travel / 2
        first, last = self._beside_things(scene, first, last, self._water_y)
        share = _ease(ms / max(self._last_ms(scene), 1))
        return min(max(first + (last - first) * share, margin), 1 - margin), self._water_y
    if self._family == "wings" and not self._bird and setting.stage.action == "land_on":
        return self._path(scene, ms)
    start_x, start_base = self._path(scene, 0)
    last_ms = self._last_ms(scene)
    if setting.travel:
        x, base = self._path(scene, self._spoken_time(scene, ms))
        end_x, _ = self._path(scene, self._spoken_time(scene, last_ms))
    else:
        x, base = self._path(scene, ms)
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
    first, last = self._beside_things(scene, first, last, start_base)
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
        if self._walking_bird and setting.travel and setting.stage.action == "cross":
            # It goes on from where it stands, as far as the words take it.
            last = min(max(first + end_x - start_x, margin), 1 - margin)
        settle: float = _CROSSING_MS
        if self._perch_margin:
            settle = min(settle, max(1, self._last_ms(scene) * .45))
        base += (previous_base - start_base) * (1 - _ease(ms / settle))
    home = next((t for t in setting.things if kind_of(t.name) == "home"), None)
    if home is not None and self._walking_bird and not self._goes_home:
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
    if (self._family == "wings" and not self._bird and abs(last - first) > _FLUTTER_WAY
            and setting.stage.action in _FLUTTER_ACTIONS):
        # A butterfly does not slide along a line: it rises over the way and dips twice,
        # and both ends stay where the scenes before and after expect them.
        over = math.sin(math.pi * share)
        swell = _FLUTTER_RISE * over + _FLUTTER_DIP * over * math.sin(math.tau * 2 * share)
        ceiling = (self._subject.height + self._bob(scene)) / self.size[1] + _HEADROOM
        base = max(min(base, ceiling), base - swell)
    return first + (last - first) * share, base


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
    feet = base * height
    head = feet - self._subject.height - self._bob(scene)
    moved = setting.shift(1.0)
    walls: list[tuple[float, float]] = []  # where the middle of the subject cannot be
    for thing in setting.things:
        bounds = thing.picture.getchannel("A").getbbox()
        if (bounds is None or thing.name == touched or thing.anchored
                or thing.eaten is not None  # food is served where it stands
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
    x, base, depth = move_at(
        setting.stage.action,
        ms / max(self._last_ms(scene), 1.0),
        grounded=self._on_ground,
        ground=setting.backdrop.ground_y,
        goal=setting.goal,
        after=self._after,
        near=setting.painted,
    )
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
