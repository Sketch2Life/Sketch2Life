"""The subject's pose at each moment: bending, turning, breathing, leaning, gestures."""

from __future__ import annotations

import math
from dataclasses import replace
from typing import TYPE_CHECKING, Final

from PIL import Image

from sketch2life.domain.layer_rig import PART_CONCEPTS, Walk
from sketch2life.domain.layer_scene import LayerScene
from sketch2life.infrastructure.story_video.layers.core.bend import (
    WALKING_RIGS,
    WING_SECONDS,
    Bend,
    BendingRig,
    Source,
    wing_beat,
)
from sketch2life.infrastructure.story_video.layers.core.cutout import binary
from sketch2life.infrastructure.story_video.layers.core.doorway import way_in_seen
from sketch2life.infrastructure.story_video.layers.core.mouth import open_mouth
from sketch2life.infrastructure.story_video.layers.core.render_shared import (
    _SAFE,
    _SETTLE_MS,
    _TAUGHT,
    _TWITCH_DEGREES,
    _TWITCH_EVERY,
    _TWITCH_SECONDS,
    _ease,
    _landmark,
)
from sketch2life.infrastructure.story_video.layers.families import rig_motion
from sketch2life.infrastructure.story_video.layers.families.bird.rendering import perch_breath
from sketch2life.infrastructure.story_video.layers.families.bird.wings import stroke
from sketch2life.infrastructure.story_video.layers.families.person.held import KINDS as HELD_KINDS
from sketch2life.infrastructure.story_video.layers.families.plant.sway import STAY_SWAY, bowing
from sketch2life.infrastructure.story_video.layers.families.swimmer.rendering import STAY_CALM
from sketch2life.infrastructure.story_video.layers.families.vehicle.gear_overlay import with_gear
from sketch2life.infrastructure.story_video.layers.scene.crossing import PACE_MS, stride_share
from sketch2life.infrastructure.story_video.layers.scene.gestures import (
    BIRD_LEANS,
    NOSE_DOWN_DEGREES,
    amount_at,
    drops_at,
    head_lowest,
    head_turned,
    look_at,
    lying_at,
    nod_at,
    posed,
    sound_at,
    strike_at,
    turned_at,
    turned_round,
)
from sketch2life.infrastructure.story_video.layers.scene.route import _STAGE_BOB, plane_tilt
from sketch2life.infrastructure.story_video.layers.scene.subject_look import (
    _RAMP_MS,
    _held,
    _window,
)

if TYPE_CHECKING:
    from sketch2life.infrastructure.story_video.layers.scene.renderer import LayerRenderer

_SWIM_IDLE: Final = 0.45  # how much a fish swims on the spot while it stays
_TOLD_WAG: Final = 1.5  # a wag the words tell swings this much further than an idle one
_WALK_LEAN: Final = 6.0  # pixels (at 1280 wide) the shoulders go ahead of the feet at full pace
_SURGE_PITCH: Final = .03  # nose tilt (rise per pixel) of a car at full acceleration
_TURN_STEP_MS: Final = 160
_TURN_LEAST: Final = 0.004  # of the picture's width in one step: less is standing
_BREATH: Final = 0.014  # share of its height a standing subject sinks and rises as it breathes
_BREATH_SECONDS: Final = 1.9
_WITH_PICTURE: Final = ("use", "change", "compare")
_SETTLES: Final = 0.3  # of a plane's climb: lower than this it steadies for its wheels
_HANDS_MS: Final = 520  # a person's hands come up over this long once it stands, and go down


def _plane_sheet(layer: Image.Image, model: Image.Image, figures: tuple[Image.Image, ...],
                 ground: float, rolled: float = 0.0) -> Image.Image:
    """Lay the sheet's wheels under the plane's own body: the body is never swapped."""
    if len(figures) != 3:
        return layer
    return with_gear(layer, model, figures[0], ground, rolled)


def house_door_height(house: Image.Image) -> float:
    """Use the drawn opening when readable, or the usual door-to-house proportion."""
    opening = way_in_seen(house)
    if opening is not None:
        return house.height * (opening.door[3] - opening.door[1])
    bounds = house.getchannel("A").getbbox()
    return 0.34 * (house.height if bounds is None else bounds[3] - bounds[1])


# ------------------------------------------------------------- movement
def _pose(
    self: LayerRenderer, scene: LayerScene, ms: float, limit: float, *, held_in: bool = True,
    bent: list[tuple[Bend, Source]] | None = None,
) -> tuple[Image.Image, int, int, tuple[int, int]]:
    """The subject layer of one instant, the corner it is pasted at and the corner of the
    drawing inside it.
    """

    rig = self._rig
    setting = self._setting
    way = None if setting is None else self._way(scene, ms)
    self._striding_now = float(scene.motion == "travel" or any(
        event.template == "move" and event.motion == "travel"
        and event.start_ms <= ms < event.end_ms for event in scene.events
    ))
    if way is not None and self._family == "person":
        # How fast it goes along its way just now: a person strides as it goes and stands
        # when it has come to where it is going.
        gone = abs(self._way(scene, ms + PACE_MS)[0] - self._way(scene, ms - PACE_MS)[0])
        self._striding_now = stride_share(gone)
    if getattr(self.ride, "introducing", lambda _ms: False)(ms):
        self._striding_now = 0.0  # it is held up on its paper: it goes nowhere yet
    held = max(
        (_window(ms, e.start_ms, e.end_ms)
         for e in scene.events if e.template not in ("move", "name")),
        default=0.0,
    )
    amount = 1.0 - held
    moving = next(
        (e for e in scene.events if e.template == "move" and e.start_ms <= ms < e.end_ms), None
    )
    mix = 0.0 if moving is None else (
        _ease((ms - moving.start_ms) / _RAMP_MS) * _ease((moving.end_ms - ms) / _RAMP_MS)
    )
    seconds, unit = ms / 1000, self.size[0] / 1280
    envelope = limit
    if setting is not None:
        finish = self._last_ms(scene) if self._exit_start is None else self._exit_start
        envelope *= (
            _ease((ms - self._entry_end) / _SETTLE_MS) * _ease((finish - ms) / _SETTLE_MS)
        )
    dx, dy, angle = self._gesture(scene.motion, seconds, unit, amount * (1 - mix) * envelope)
    dy += self._gesture("rest", seconds, unit, held * (1 - mix) * envelope)[1]
    if moving is not None:
        across, up, turn = self._gesture(moving.motion, seconds, unit, mix * envelope)
        dx, dy, angle = dx + across, dy + up, angle + turn
    motion = moving.motion if moving is not None and moving.motion == "sway" else scene.motion
    if self._family == "person" and rig_motion.person_driver(self) is not None:
        dx = 0.0  # a person on its own joints stands on its feet: it is not slid from side to side
    aside = max(
        (
            _window(ms, e.start_ms + _RAMP_MS, e.end_ms - _RAMP_MS)
            for e in scene.events
            if e.template in _WITH_PICTURE
        ),
        default=0.0,
    )
    dx -= 0.14 * self.size[0] * aside * envelope  # make room for the picture
    walking: tuple[Walk, float] | None = None
    gone = 0.0
    for start, before, walk in self._walks:
        if ms >= start:
            walking = walk, (ms - start) / 1000
            gone = before + walk.body((ms - start) / 1000)
    if rig is not None and rig.facing == "left":
        gone = -gone
    dx += gone
    feet: float
    if way is None:
        centre_x = self._home[0] + self._subject.width / 2 + dx
        feet = self._home[1] - self._lift + self._subject.height
        rolled = dx
    else:
        action_ms = self._action_time(scene, ms)
        for start, _before, walk in self._stage_walks:
            if action_ms >= start:
                walking = walk, (action_ms - start) / 1000
        centre_x = way[0] * self.size[0] + dx
        feet = way[1] * self.size[1]
        rolled = (way[0] - self._route(scene, 0)[0]) * self.size[0] + dx
    if self.train:  # its wheels go round as the country goes by, and stop when it stops
        rolled = self._train_way(scene, ms)
    elif setting is not None and self.taxis:
        rolled = -setting.shift(self._scenery_progress(scene, ms))
        if way is not None and getattr(self, "_gate", None) is not None:
            rolled += (way[0] - 0.5) * self.size[0]  # its own way along the ground turns them
    elif setting is not None and self._family == "wheels" and rig_motion.rider_on(self):
        # The road that goes by under a pedalled one is ground it has covered: its wheels and
        # its pedals turn by that too, never a rider with still legs on a moving road.
        rolled -= setting.shift(self._scenery_progress(scene, ms))
    stage_action = None if setting is None else setting.stage.action
    if self._limb is not None:
        lain = 0.0 if setting is None else lying_at(setting.gestures, ms)
        self._rig = rig = self._limb.at(
            self._limb_spans, ms, seconds=seconds, walking=walking if limit else None,
            calm=envelope * (1 - held), lain=lain,
        )
    rise = 0.0
    if limit and walking is not None and isinstance(rig, BendingRig):
        rise = self._walk_rise(rig, *walking)
        # The planted legs extend by this amount. Ground alignment then lifts the torso.
        dy = 0.0 if self._on_ground else -rise
    teaches_part = any(event.template in _TAUGHT for event in scene.events)
    planted = self._on_ground and (
        scene.motion == "travel" or stage_action == "stay"
        or (scene.motion == "rest" and self._family in ("person", "legs", "wheels"))
    )
    if planted:
        dy = 0.0
    if self._family == "wheels":
        driving = scene.motion == "travel" and stage_action != "stay"
        clock = seconds + self._start_seconds
        idle_lift = 0.0 if teaches_part else (
            unit * 1.4 * limit * (1 - .5 * held) * (1 - math.cos(math.tau * clock / 1.6))
        )
        # The body rides on its springs; the tyres never leave the road.
        bounce = .6 * math.sin(2 * math.pi * seconds * 1.3) + .4 * math.sin(
            2 * math.pi * seconds * 2.9 + 1.0
        )
        rock = math.sin(2 * math.pi * seconds * .9)
        surge = self._surge(scene, ms, unit) if driving else 0.0
        motion_lift = unit * envelope * (2.5 * (1 + bounce) - 2 * abs(surge))
        self._sprung = (
            motion_lift if driving else idle_lift,
            envelope * (.008 * rock + _SURGE_PITCH * surge) if driving else 0.0,
        )
    else:
        self._sprung = (0.0, 0.0)
    if stage_action == "bob":
        if planted:
            angle += 3 * envelope * math.sin(2 * math.pi * seconds / 2.5)
        else:
            dy -= _STAGE_BOB * unit * envelope * math.sin(math.pi * seconds / 2.5) ** 2
    elif stage_action == "wag" and rig is None and not planted:
        dy -= 4 * unit * envelope * math.sin(math.pi * seconds / 2.5) ** 2
    strength = (
        amount * (1 - mix) * (scene.motion == "float")
        + mix * (moving is not None and moving.motion == "float")
    )
    if self._bird:
        if stage_action == "play":
            progress = self._action_time(scene, ms) / max(self._last_ms(scene), 1)
            strength = amount * (1 - _ease((progress - .36) / .08))
        else:
            strength += (
                amount * (1 - mix) * (scene.motion == "hop")
                + mix * (moving is not None and moving.motion == "hop")
            )
            strength = min(strength, amount)
    if self._bird and stage_action == "stay":
        strength = 0.0
    elif self._bird and stage_action == "land_on":
        strength *= 1 - _ease(
            (self._action_time(scene, ms) / max(self._last_ms(scene), 1) - .32) / .13
        )
    if self._family == "swim" and stage_action == "stay" and not teaches_part:
        # A fish is never still in the water: it keeps a slow swim where it is.
        strength = _SWIM_IDLE
    settling = (planted and stage_action == "stay" and self._family != "static"
                and (rig is None or rig.family in WALKING_RIGS))
    # A plane's gear is down on the runway and draws up as it climbs; none while the drawing
    # is lifted off its paper, which is drawn without one.
    lifting = scene.reveal and bool(getattr(self.ride, "introducing", lambda _ms: True)(ms))
    self._ground_now = (1.0 - self._altitude(scene, ms)) if self.taxis and not lifting else None
    # What the words tell the subject to do now, for the fixed joints' drivers: a wag, a flap,
    # a call is shown wide by the part that does it (rig_motion passes it on).
    # A person's hands are at its body while it walks in or out of the picture: told a gesture
    # all that while, they come up once it stands and are down again before it leaves, and are
    # not there at full in one frame. What it holds, it holds on the way too.
    hands = 1.0
    if self._family == "person":
        if self._entry_end:
            hands = _ease((ms - self._entry_end) / _HANDS_MS)
        if self._exit_start is not None:
            hands *= _ease((self._exit_start - ms) / _HANDS_MS)
    self._gestures_now = {} if setting is None else {
        name: amount_at(setting.gestures, ms, name) * (1.0 if name in HELD_KINDS else hands)
        for name in ("wag", "flap", "call", "listen", "peck", "wave", "ears", "trunk", "graze",
                     "nose_down", "creep", "look", "stir", "write", "hold", "pick", "put", "spray",
                     "examine", "has_book", "has_flower", "has_vase", "look_up", "look_down",
                     "scratch", "touch", "show", "ready")
    }
    if self._family == "person" and setting is not None:
        self._gestures_now["let_go"] = self._let_go(ms)
    if self._walking_bird and setting is not None:
        # Each peck and each note of the call, for the skeleton that shows them.
        self._gestures_now["strike"] = strike_at(setting.gestures, ms)
        self._gestures_now["call"] = max(
            self._gestures_now["call"], sound_at(setting.sounds, ms))
    if settling and isinstance(rig, BendingRig) and not rig_motion.drives(self) and any(
        piece.kind == "tail" for piece in rig.pieces
    ):
        # A wag the words tell is a wide one, seen from across the room.
        told = 0.0 if setting is None else amount_at(setting.gestures, ms, "wag")
        layer = rig.wagging(
            seconds, (0.8 + _TOLD_WAG * told * (1 - held)) * envelope, bent=bent,
        )
    else:
        layer = self._parts(
            walking if limit else None, strength, seconds, rolled, rise,
            limit if stage_action == "wag" else envelope, bent, centre_x=centre_x,
        )
        if settling:
            lean = 9 * unit * (1 - held) * envelope * math.sin(2 * math.pi * seconds / 2.2)
            layer = self._lean(layer, lean, math.ceil(9 * unit))
        if self._family == "swim" and not rig_motion.skeleton_posed(self):
            tail = any(e.start_ms <= ms < e.end_ms and _landmark(e.label) in ("tail", "đuôi")
                       for e in scene.events)
            swimming = self.fish_swims or stage_action not in ("stay", "wave") or moving is not None
            layer = self._swum(layer, seconds, float(tail or swimming), limit)
    if limit and self._on_ground and self._family in ("legs", "person"):
        striding = 0.0
        # Nothing new moves in the first and last instants of a scene: the cut stays seamless.
        calm = limit * _ease(ms / _SETTLE_MS) * _ease((self._last_ms(scene) - ms) / _SETTLE_MS)
        calm = min(calm, envelope)
        if walking is not None and walking[0].speed > 0:
            walk, gone_seconds = walking
            pace = (walk.body(gone_seconds + .05) - walk.body(gone_seconds - .05)) / .1
            striding = min(max(pace / walk.speed, 0.0), 1.0)
            if striding * calm > 1e-3 and rig is not None and rig.family == "legs":
                # The shoulders go ahead of the feet, more the faster it walks.
                forward = -1 if self._facing == "left" else 1
                reach = _WALK_LEAN * unit
                layer = self._lean(
                    layer, forward * reach * striding * calm * (1 - held), math.ceil(reach),
                )
        # Keep a named part under its teaching mark. Idle motion eases in and out at cuts.
        idle = 0.0 if any(
            e.template not in ("move", "name") for e in scene.events
        ) else 1.0
        legs = self._leg_length() if rig is not None and rig.family == "legs" else 0.0
        stride = max(striding, self._striding_now) if self._family == "person" else striding
        layer = self._breathing(layer, calm * (1 - stride) * idle, seconds, legs)
        if setting is not None and self._family == "legs" and (
            setting.gestures or setting.sounds or isinstance(rig, BendingRig)
        ):
            # What the words say it does where it stands; never while it walks or is taught.
            still = limit * (1 - striding) * (1 - held)
            # It stands as drawn where a walk into or out of the picture takes over.
            if self._entry_end:
                still *= _ease((ms - self._entry_end) / _SETTLE_MS)
            if self._exit_start is not None:
                still *= _ease((self._exit_start - ms) / _SETTLE_MS)
            # Legs that were cut out are laid forward when it lies down; a drawing in one
            # piece can only sink over its feet.
            folds = isinstance(rig, BendingRig) and rig.family == "legs"
            lain = lying_at(setting.gestures, ms) * still if folds else 0.0
            if lain > 1e-3 and isinstance(rig, BendingRig):
                layer = rig.lying(
                    lain, tail_seconds=seconds, tail_amount=0.5 * envelope * (1 - lain),
                    bent=bent,
                )
            without = BIRD_LEANS if self._walking_bird else ("lie",) if folds else ()
            back, front = drops_at(setting.gestures, ms, without=without)
            layer = posed(layer, self._leg_length(), back * still, front * still, self._facing)
            if self._walking_bird:
                # A bird posed by its skeleton has bowed, pecked, called and flapped already:
                # only the way in at a low door is left to show.
                shown = rig_motion.poses_bird(self)
                layer = self._bird_posed(
                    layer, replace(setting, gestures=(), sounds=()) if shown else setting,
                    ms, still, 0.0 if shown else calm * (1 - striding) * idle, seconds,
                )
            head = None if self._walking_bird else self._head_box(layer)
            if head is not None:
                opening = sound_at(setting.sounds, ms) * limit
                if opening > 0.05 and self._mouth is not None:
                    layer = open_mouth(layer, head, self._mouth, opening)
                twitch = 0.0
                since = seconds % _TWITCH_EVERY
                if isinstance(rig, BendingRig) and since < _TWITCH_SECONDS:
                    twitch = _TWITCH_DEGREES * math.sin(math.pi * since / _TWITCH_SECONDS) ** 2
                lowered = amount_at(setting.gestures, ms, "nose_down")
                layer = head_turned(layer, head, look_at(setting.gestures, ms) * still
                                    + twitch * calm * (1 - striding) * (1 - lowered) * idle)
                # The head goes down to the ground, or up with a call. A head that follows
                # a scent stays down while the subject walks.
                going = limit * (1 - held)
                nod = nod_at(setting.gestures, ms) * still + nod_at(
                    setting.gestures, ms, walking=True,
                ) * (going - still)
                if abs(nod) > 0.05:
                    head = self._head_box(layer)
                    assert head is not None
                    nose_left = (
                        self._facing == "left" if self._facing in ("left", "right")
                        else setting.mirrored
                    )
                    # A head that goes down leaves the legs under it whole.
                    floor = None
                    bounds = layer.getchannel("A").getbbox()
                    if nod > 0 and bounds is not None:
                        floor = bounds[3] - min(
                            self._leg_length(), 0.6 * (bounds[3] - bounds[1])
                        )
                    # A nose put to the ground goes all the way down to it: the head turns
                    # about the neck and is lowered whole, the legs stay where they stand.
                    down = 0.0
                    if lowered > 1e-3 and floor is not None and bounds is not None:
                        full = -NOSE_DOWN_DEGREES if nose_left else NOSE_DOWN_DEGREES
                        lowest = head_lowest(layer, head, full, low=True)
                        ground = bounds[3] - 0.1 * (bounds[3] - floor)
                        if lowest is not None:
                            down = min(max(nod, 0.0) / NOSE_DOWN_DEGREES, 1.0) * max(
                                0.0, ground - lowest
                            )
                    # A positive turn lifts the left side of the head.
                    shape = None
                    if lowered > 1e-3 and self._head_shape is not None:
                        # Laid on the head's box, which is where the head is shown.
                        drawn = self._head_shape.getbbox()
                        shape = Image.new("L", layer.size, 0)
                        if drawn is not None:
                            fitted = self._head_shape.crop(drawn).resize(
                                (max(1, round(head[2] - head[0])),
                                 max(1, round(head[3] - head[1]))),
                                Image.Resampling.BILINEAR,
                            )
                            shape.paste(fitted, (round(head[0]), round(head[1])))
                    layer = head_turned(
                        layer, head, -nod if nose_left else nod, floor=floor, down=down,
                        low=lowered > 1e-3, shape=shape,
                    )
            # Looking round, it turns to the other side and back: the very cut-out, mirrored.
            turn = turned_at(setting.gestures, ms, until=self._last_ms(scene))
            layer = turned_round(layer, turn * limit * (1 - striding))
    if self.taxis and self._ground_now is not None and self.gear_figures:
        layer = _plane_sheet(layer, self._subject, self.gear_figures, self._ground_now,
                             self._rolled)
    perched = False
    if self._bird and stage_action == "play":
        progress = self._action_time(scene, ms) / max(self._last_ms(scene), 1)
        approach = 1 - _ease((progress - .36) / .08)
        dy = -34 * unit * approach * math.sin(math.pi * progress * 5) ** 2
        peck = _window(progress * 1000, 430, 590, 80)
        angle = (1 if self._facing == "left" else -1) * 28 * peck
        dy += 10 * unit * peck
    elif self._bird and stage_action in ("stay", "land_on"):
        landing = 1.0 if stage_action == "stay" else _ease(
            (self._action_time(scene, ms) / max(self._last_ms(scene), 1) - .32) / .13
        )
        dy *= 1 - landing
        angle *= 1 - landing
        if self._perch_margin:
            angle += self._perch_angle * landing
            perched = landing == 1
    if self._wings is not None:
        landing_time = None
        if setting is None and scene.motion == "rest":
            landing_time = 0.0
        elif stage_action == "land_on":
            landing_time = self._landing_ms(scene) / 1000
        elapsed = self._action_time(scene, ms) / 1000
        departing_rest = stage_action == "leave" and self._resumed() is not None
        if stage_action == "stay":
            fold = .55 * stroke(seconds * .48, None)[0]
            flight = .24
        elif departing_rest:
            flight = _ease((ms / max(self._last_ms(scene), 1) - .62) / .12)
            gentle = stroke(seconds, 0)[0]
            fold = gentle + (stroke(seconds, None)[0] - gentle) * flight
        else:
            fold, flight = stroke(seconds if landing_time is None else elapsed, landing_time)
        for start, end in scene.flap_along:
            strength = _window(ms, start, end, 150)
            full = (1 - math.cos(math.tau * (ms - start) / 1000)) / 2
            fold += (full - fold) * strength
        if not self._bird:
            dy *= flight
            angle *= flight
        # Keep a gentle beat while pointing at a part that follows the flap.
        teaching = max(
            (_window(ms, e.start_ms, e.end_ms) for e in scene.events
             if self._wing_part(e) is not None),
            default=0.0,
        )
        # Travel may finish early. Keep beating on the frame clock until the cut.
        beat = envelope
        if setting is not None and not self._bird:
            beat = _ease(min(ms, self._last_ms(scene) - ms) / 140)
        self._wing_fold = fold * (amount + 0.55 * teaching) * beat
        layer = self._wings.flap(self._subject, self._wing_fold)
        dy += unit * envelope * amount * 5 * fold
        if stage_action == "land_on" or departing_rest:
            centre_x -= dx
            dy = angle = 0.0
            if stage_action == "land_on" and self._resumed() is None:
                dy = self._landing_dip(scene, ms) * envelope * amount
    if self._family == "person" and (
        stage_action == "stay" or rig_motion.person_driver(self) is not None
    ):
        # One that stays stands still. One on its own joints is moved by them: rocked as one
        # stiff piece about its middle, its feet would skate over the ground.
        angle = 0.0
    if self._family == "swim" and stage_action == "stay":
        dy *= STAY_CALM
        angle *= STAY_CALM
    if self._family == "static":
        dy = 0.0
        if stage_action == "stay":
            # A plant that stays still sways a little in the air; anything else stands.
            angle = angle * STAY_SWAY if self._plant else 0.0
    if self._family == "boat" and limit:
        if self.sailboat:
            layer = self._wind_in_sail(layer, seconds + self._start_seconds, limit)
        # A boat is never still on the water, also while a part of it is pointed at.
        rock, bob = self._afloat(ms)
        angle, dy = rock * limit * (1 - 0.5 * held), bob * limit
    departing = stage_action == "leave" and self._family == "wings" and not self.taxis
    departure = ms / max(self._last_ms(scene), 1) if departing else 0.0
    if departing and self._resumed() is None:
        wave = _window(departure * 1000, 410, 640, 55)
        angle += 12 * amount * envelope * wave * math.sin(math.tau * (departure - .41) * 8)
    plane_ground = self.taxis and self._on_ground and self._altitude(scene, ms) == 0
    if self.taxis:
        if plane_ground:
            dy, angle = 0.0, 0.0
            if self._family != "wheels":
                layer = self._breathing(layer, 0.45 * limit, seconds + self._start_seconds)
        else:
            clock = seconds + self._start_seconds
            # Low over the runway it flies steady: no bob, sway or lean is left when its wheels
            # come down on to the ground (or leave it), so it never drops or jolts there.
            steady = _ease(self._altitude(scene, ms) / _SETTLES) if self._on_ground else 1.0
            dy *= steady
            angle = steady * (angle + 3 * limit * math.sin(math.tau * clock / 2.4)
                              + limit * plane_tilt(self, scene, ms, stage_action or "stay"))
    self._part_angle = angle if self._family in ("person", "swim", "wings", "boat") or self.taxis else 0.0
    wide, height = self._subject.size
    base_y = feet + dy
    centre_y = base_y - height / 2
    if self._family == "static" and motion == "sway" and abs(angle) > 1e-3:
        # A plant bends from its planted foot; it does not tip over as one stiff piece.
        layer = bowing(layer, -math.tan(math.radians(angle)) * height)
        angle = 0.0
    if abs(angle) > 1e-3:
        if motion == "sway":  # turn about the foot
            radians = math.radians(angle)
            centre_x -= math.sin(radians) * height / 2
            centre_y = base_y - math.cos(radians) * height / 2
        layer = layer.rotate(angle, resample=Image.Resampling.BICUBIC, expand=True)
    if self._bird:
        rest = landing if stage_action in ("stay", "land_on") else 1 - strength
        layer = perch_breath(layer, rest * limit * (1 - held), seconds + self._start_seconds)
    scale = 1.0
    away = 0.0
    if departing and setting is not None:
        # Wave in place, then fly up and away, smaller, until it is out of the picture.
        away = _ease((departure - .62) / .31)
        scale = 1 - .5 * away
        beyond = wide * .3 + 4
        centre_x += ((-beyond if setting.mirrored else self.size[0] + beyond) - centre_x) * away
        centre_y += (.12 * self.size[1] - centre_y) * away
    if scale < 1:
        layer = layer.resize(
            (max(1, round(layer.width * scale)), max(1, round(layer.height * scale))),
            Image.Resampling.LANCZOS,
        )
    corner = (round(centre_x - wide / 2), round(centre_y - height / 2))
    if self._turned(scene, ms):
        layer = layer.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    x, y = round(centre_x - layer.width / 2), round(centre_y - layer.height / 2)
    box = layer.getchannel("A").getbbox() or (0, 0, layer.width, layer.height)
    if (self._on_ground and not self.taxis) or plane_ground or perched:
        sole = box[3]
        if perched:
            ink = binary(layer.getchannel("A")).getbbox()
            sole = ink[3] if ink is not None else sole
        if (
            limit and walking is not None and self._rest_sole is not None
            and abs(angle) <= 1e-3
        ):
            # A shorter leg stays at its drawn depth when the longest leg lifts.
            sole = self._rest_sole + round(rise)
            # A turned or lowered pose is a larger picture, by the same margin on each side.
            sole += (layer.height - self._rest_height) // 2
        down = round(base_y) - (y + sole)
        y += down
        corner = (corner[0], corner[1] + down)
    # Keep every pose in the safe area: a margin to each edge of the picture.
    margin = self._perch_margin if way is not None else 0
    # Leave room for a beak ring outside the silhouette on either perch side.
    side = max(margin + 18 if margin else 0, math.ceil(_SAFE * self.size[0]))
    across = _held(x + box[0], x + box[2], side, self.size[0] - side)
    if self.taxis and getattr(self, "_gate", None) is not None:
        across = 0  # it rolls out of the runway's picture and in on to the apron's
    down = 0
    if departing and setting is not None and away > 0:
        across = 0  # it is leaving the picture
    elif held_in:
        edge = max(margin, math.ceil(_SAFE * self.size[1]))
        down = _held(y + box[1], y + box[3], edge, self.size[1] - edge)
        if self._on_ground and not perched:
            down = min(down, 0)  # feet stay on the ground line; only a low pose is raised
    # A boat sailing the lake goes out of the picture's edge (and comes in at the other): it is
    # not held back at the edge, which would park it there for the rest of the story.
    sails = self._family == "boat" and way is not None and getattr(self, "_scene_count", 0) > 1
    if sails:
        across = 0
    # Where the walk has got to, before it is kept in the picture: the way home is measured
    # along it, and the home puts the subject in the picture itself.
    self._walked_centre = x + layer.width / 2
    x, y = x + across, y + down
    corner = (corner[0] + across, corner[1] + down)
    if self._water_bounds is not None:
        top, bottom = (edge * self.size[1] for edge in self._water_bounds)
        left, right = (edge * self.size[0] for edge in self._water_span)
        if setting is not None and setting.zoom > 1 and self._water_span != (0.0, 1.0):
            start, _, _, _ = setting._window(self._scenery_progress(scene, ms))
            left, right = (max(side, 0) for side in (
                (left - start) * setting.zoom, (right - start) * setting.zoom,
            ))
            left, right = min(left, self.size[0]), min(right, self.size[0])
        across_water = 0
        if self._family == "boat":
            middle = x + (box[0] + box[2]) / 2
            hull = min((box[2] - box[0]) / 2, (right - left) / 2)
            across_water = 0 if sails else _held(middle - hull, middle + hull, left, right)
            waterline = y + box[3] - .1 * (box[3] - box[1])
            correction = round(min(max(waterline, top), bottom) - waterline)
        else:
            top, bottom = math.ceil(top), math.floor(bottom)
            depth = max(1, bottom - top)
            span = max(1, math.floor(right) - math.ceil(left))
            wide, tall = box[2] - box[0], box[3] - box[1]
            scale = min(1.0, depth / tall, span / wide)
            if scale < 1:
                cut = layer.crop(box)
                width, height = max(1, round(wide * scale)), max(1, round(tall * scale))
                x += box[0] + (cut.width - width) // 2
                y += box[1] + (cut.height - height) // 2
                layer = cut.resize((width, height), Image.Resampling.LANCZOS)
                box = layer.getchannel("A").getbbox() or (0, 0, *layer.size)
                self._part_pose_known = False
            correction = _held(y + box[1], y + box[3], top, bottom)
            across_water = _held(x + box[0], x + box[2], left, right)
        x += across_water
        y += correction
        corner = (corner[0] + across_water, corner[1] + correction)
    self._feet_now = feet
    self._centre_now = x + layer.width / 2
    return layer, x, y, corner


def _turned(self: LayerRenderer, scene: LayerScene, ms: float) -> bool:
    """Does the subject look the other way now? A walker that goes back the way it came
    turns round instead of walking backwards, and stays turned until it goes on again
    (FEAT-118). Never in a scene that points at a part: the marks follow the drawing as it
    was drawn.
    """

    setting = self._setting
    if (
        self._walking_bird and self._goes_home and setting is not None
        and self._facing in ("left", "right")
    ):
        # The home stands behind it while it pecks about; it turns round to go in.
        return (self._facing == "left") != setting.mirrored
    if (
        setting is None or self._family != "legs" or self._bird
        or self._facing not in ("left", "right") or scene.reveal or scene.invitation
        or any(event.template != "move" for event in scene.events)
    ):
        return False
    forward = 1 if self._facing == "right" else -1
    tick = int(ms // _TURN_STEP_MS)
    while tick >= 0:
        heading = self._headings.get(tick)
        if heading is None:
            last = self._last_ms(scene)
            before = self._way(scene, min(tick * _TURN_STEP_MS, last))[0]
            after = self._way(scene, min((tick + 1) * _TURN_STEP_MS, last))[0]
            step = (after - before) * forward
            heading = 0 if abs(step) < _TURN_LEAST else (1 if step > 0 else -1)
            self._headings[tick] = heading
        if heading:
            return heading < 0
        tick -= 1
    return False


def _head_box(self: LayerRenderer, layer: Image.Image) -> tuple[float, float, float, float] | None:
    """The head's box in a layer that has the subject in its middle."""

    boxes = self._part_boxes.get(PART_CONCEPTS["head"], ())
    if len(boxes) != 1:
        return None
    wide, tall = self._subject.size
    x, y = (layer.width - wide) / 2, (layer.height - tall) / 2
    left, top, right, bottom = boxes[0]
    return x + left * wide, y + top * tall, x + right * wide, y + bottom * tall


def _breathing(
    layer: Image.Image, depth: float, seconds: float, legs: float = 0.0,
) -> Image.Image:
    """The standing subject sinks a little toward its planted feet and rises again. With
    ``legs`` (their length in pixels) only the body above them breathes: the legs stay as
    drawn and the feet stay planted.
    """

    # A slow breath with a quicker, smaller one over it: it never rests at the top for long.
    turn = 2 * math.pi * seconds / _BREATH_SECONDS
    squash = _BREATH * depth * (.5 - .4 * math.cos(turn) - .1 * math.cos(2.3 * turn))
    if squash < 1e-4:
        return layer
    feet = (layer.getbbox() or (0, 0, *layer.size))[3]
    scale = 1 / (1 - squash)
    hip = round(feet - legs) if 4 <= legs < feet else feet
    breathed = layer.transform(
        layer.size, Image.Transform.AFFINE, (1, 0, 0, 0, scale, hip * (1 - scale)),
        Image.Resampling.BILINEAR,
    )
    if hip >= feet:
        return breathed
    kept = layer.copy()
    kept.paste((0, 0, 0, 0), (0, 0, layer.width, hip))
    kept.paste(breathed.crop((0, 0, layer.width, hip)), (0, 0))
    return kept


def _lean(layer: Image.Image, lean: float, margin: int) -> Image.Image:
    """Ease the upper body sideways around the planted feet when no tail can bend."""
    if abs(lean) < 1e-3:
        return layer.crop((-margin, 0, layer.width + margin, layer.height))
    feet = (layer.getbbox() or (0, 0, *layer.size))[3] - 0.5
    slope = lean / max(feet, 1.0)
    return layer.transform(
        (layer.width + 2 * margin, layer.height), Image.Transform.AFFINE,
        (1, slope, -margin - lean, 0, 1, 0), Image.Resampling.BICUBIC,
    )


def _gesture(
    self: LayerRenderer, motion: str, seconds: float, unit: float, amount: float,
) -> tuple[float, float, float]:
    if self._family == "person" and motion in ("travel", "sway"):
        phase = 2 * math.pi * seconds / .85
        across = 5 * unit * math.sin(phase)
        if motion == "travel" and self._setting is None:
            across += 86 * unit * _ease(seconds / 3.2)
        return across * amount, 0.0, 4.5 * amount * math.sin(phase)
    if motion == "travel" and self._family == "wheels":
        direction = -1 if self._facing == "left" else 1
        across = 0.0 if self._setting else direction * 200 * unit * _ease(seconds / 3.2)
        return across * amount, 0.0, 0.0
    if motion == "travel" and self._setting is None and (
        self._rig is None or self._rig.family not in WALKING_RIGS
    ):
        return (
            120 * unit * amount * math.sin(2 * math.pi * seconds / 6),
            -8 * unit * amount * math.sin(2 * math.pi * seconds / 1.4) ** 2,
            0.0,
        )
    if motion == "float" and self._family == "swim":
        return self._swim_float(seconds, unit, amount)
    if motion == "float" and self._family == "wings":
        direction = 1 if self._facing == "left" else -1
        phase = 2 * math.pi * seconds / 1.55
        travel = -direction * 75 * unit * math.sin(seconds * math.pi / 3.8)
        across = 0.0 if self._setting else travel
        # Each stroke down lifts the body a little; the beak points where the flight goes.
        beat = 2 * wing_beat(seconds / WING_SECONDS - .08) - 1
        rise = -34 * (1 - math.cos(phase)) + 3.5 * beat
        return amount * across, unit * amount * rise, (
            -direction * 6 * amount * math.sin(phase)
        )
    if motion == "float":
        across, height = (50, 24) if self._setting is None else (0, 9)
        return (
            across * unit * amount * math.sin(2 * math.pi * seconds / 7),
            -height * unit * amount * (1 - math.cos(2 * math.pi * seconds / 3.2)),
            0.0,
        )
    if motion == "hop":
        phase = min((seconds / 1.2 % 1.0) / 0.7, 1.0)
        return 0.0, -80 * unit * amount * math.sin(math.pi * phase) ** 2, 0.0
    if motion == "sway":
        return 0.0, 0.0, 4 * amount * math.sin(2 * math.pi * seconds / 2.5)
    if motion == "spin":
        return 0.0, 0.0, -60 * seconds * amount
    if motion == "rest":
        return 0.0, -2 * unit * amount * (1 - math.cos(2 * math.pi * seconds / 3)), 0.0
    return 0.0, 0.0, 0.0
