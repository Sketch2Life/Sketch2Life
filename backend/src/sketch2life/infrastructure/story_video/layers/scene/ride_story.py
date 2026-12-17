"""The told journey of a traveller over one rolling world, a scene at a time.

Each scene has one role by its place in the story: the step out of the drawing, the greeting, the
stop at something in the way, the slow crossing of a bridge, the ride into the evening. A role
rolls a fixed way along the road whatever its length, so scenes rendered apart join up. Nothing
here knows which traveller it is: it needs only the ``Traveller`` traits. No model is asked and
no words are drawn; captions and voice are the pipeline's.
"""

from __future__ import annotations

import math
import re
from collections.abc import Callable, Mapping
from typing import Any, Final, Protocol

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

from sketch2life.infrastructure.story_video.layers.core.crayon import stroke
from sketch2life.infrastructure.story_video.layers.core.ride_world import (
    GROUND,
    ROAD_TOP,
    X_TRAVELLER,
    H,
    RideWorld,
    W,
    cut_on_white,
    fitted_road,
    glow,
    paste,
    smooth,
    star,
    sun_rays,
)


class Traveller(Protocol):
    """What the journey needs of whatever makes it, facing left."""

    width: float
    height: float
    base: float  # from the hindmost to the foremost point that touches the ground

    def has_view(self, name: str) -> bool: ...

    def view_width(self, name: str, tall: float) -> float: ...

    def draw(
        self, frame: Image.Image, x: float, ground: float, *, view: str = "side",
        travelled: float = 0.0, bob: float = 0.0, tall: float | None = None,
        head: float = 0.0, tail: float = 0.0, beam: bool = False, mirrored: bool = False,
    ) -> None: ...


INTRO: Final = "intro"
HELLO: Final = "hello"
STOP: Final = "stop"
BRIDGE: Final = "bridge"
CRUISE: Final = "cruise"
SUNSET: Final = "sunset"
ROLLS: Final = {INTRO: 260.0, HELLO: 320.0, STOP: 900.0, BRIDGE: 1_500.0, CRUISE: 700.0,
                 SUNSET: 700.0}
# (share of the scene, speed): only the shape counts, the way rolled is fixed by the role
_PACE: Final = {
    INTRO: ((0.0, 0.0), (0.5, 0.0), (0.62, 0.7), (0.86, 0.7), (1.0, 0.0)),  # rolls off
    HELLO: ((0.0, 0.0), (0.72, 0.0), (1.0, 1.0)),
    STOP: ((0.0, 0.8), (0.12, 1.0), (0.28, 0.0), (0.84, 0.0), (1.0, 1.0)),
    BRIDGE: ((0.0, 1.0), (0.22, 1.0), (0.4, 0.4), (0.74, 0.4), (1.0, 0.9)),
    CRUISE: ((0.0, 1.0), (1.0, 1.0)),
    SUNSET: ((0.0, 1.0), (1.0, 1.0)),
}
_CREST_AT: Final = 0.57  # the share of the bridge scene at which the crest is reached
_STOPPED: Final = (0.28, 0.84)
_TURN_MS: Final = 140
_VANISH: Final = (640.0, 368.0)  # where the road to the sun meets the hills
# The evening is timed in ms from the start of the last scene, slowly enough for a child to
# follow each step, with a calm hold between steps; a shorter last scene squeezes it all.
_EVENING_MS: Final = 6_800
_DUSK_MS: Final = (-2_000, 250)  # the sun goes down, already as it comes off the bridge
_LIGHTS_MS: Final = (150, 650)  # the lamps come on as the words say so
# Over which the light fades to bands of dusk colour and comes back as the painted evening
# land: one place at a time, the road band stays under the wheels, the swap is at the middle.
_LAND_MS: Final = (650, 2_250)
# Over which the low sun flares up to fill the frame and dies down again behind it: the view
# from beside it changes to the view from behind it only while the flare hides everything.
_AWAY_MS: Final = (2_950, 4_650)
_AWAY_HOLD_MS: Final = 300  # seen from behind, it waits a moment before it drives off
_FLARE: Final = (255, 222, 158)
_DRIFT: Final = 130.0  # the painted evening land still rolls this far once it is all seen
_DUCK_TALL: Final = 0.7  # the biggest walker in the way stands this tall beside the traveller
_YOUNG_TALL: Final = 0.5  # the little ones walking with it are half as tall
# Before the traveller stops, walkers go along the near grass the same way at this share of
# its speed, so the road rolls under them more slowly than under it; their feet step in time
# with the ground they cover, so they are seen walking, not carried. Then they cross away from
# us to the far verge, and once the traveller goes they stay there and roll away behind it.
_ALONG: Final = 0.42
_STRIDE: Final = 0.32  # ground covered by one step, a share of the walker's width
_ROW_GAP: Final = 0.1  # between walkers in the row, a share of the biggest one's width
_ROW_CLEAR: Final = 30.0  # the row ends this far ahead of the traveller's nose
# Each walker crosses straight over the road for this share of the stop scene, one after another.
_CROSS_FROM: Final = 0.31
_CROSS_EACH: Final = 0.08
_CROSS_LONG: Final = 0.28
# Once over, each walks on away from us into the field for this share, smaller and fainter
# as it goes up to ``_FIELD`` and a little left, and is gone before the traveller drives on.
_AWAY_LONG: Final = 0.12
_FIELD: Final = 484.0
_AWAY_LEFT: Final = 60.0
_NEAR_GRASS: Final = 682.0  # where their feet are on the near grass, still wholly in the picture
# The traveller turns to show more of itself while it waits, and back before it goes.
WAIT_TURNS: Final = ((0.295, "three_quarter_front"), (0.815, "side"))
_OUTLINE: Final = (104, 62, 30)  # the crayon line drawn round a walker
_REAR_NEAR: Final = 1.2  # seen from close behind it stands this much taller
_REAR_FAR: Final = 1.5  # and is this many times smaller when the scene ends, still clear
_OBSTACLE_WIDE: Final = 210
_CROSSER_WIDE: Final = 380
# Words of the stop scene that say the thing in the way walks over the road and leaves by itself.
_CROSSES: Final = re.compile(r"\b(cross(es|ing)?|walk(s|ing)? (across|over))\b", re.IGNORECASE)
_INTRO_MS: Final = 3_000  # the step out of the drawing; the rest of the first scene is on the road
_PAPER_TOP: Final = 92
_REAR_LANE: Final = 175.0  # right of the centre line as it drives away


def roles_of(count: int) -> tuple[str, ...]:
    """One role per scene; a short story drops the greeting first, then the bridge."""

    if count <= 1:
        return (INTRO,)[:count]
    if count == 2:
        return (INTRO, SUNSET)
    if count == 3:
        return (INTRO, STOP, SUNSET)
    if count == 4:
        return (INTRO, STOP, BRIDGE, SUNSET)
    return (INTRO, HELLO, STOP, *(CRUISE,) * (count - 5), BRIDGE, SUNSET)


def _shares(role: str) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    share = np.linspace(0.0, 1.0, 961)
    keys, values = zip(*_PACE[role], strict=True)
    speed = np.interp(share, keys, values)
    done = np.concatenate([[0.0], np.cumsum((speed[1:] + speed[:-1]) / 2)])
    total = done[-1] or 1.0
    return share, done / total, speed / total * 960


def _way(role: str, share: float) -> float:
    at, done, _speed = _shares(role)
    return float(np.interp(share, at, done)) * ROLLS[role]


def _rate(role: str, share: float) -> float:
    """Road units per scene at this share."""

    at, _done, speed = _shares(role)
    return float(np.interp(share, at, speed)) * ROLLS[role]


_WORLDS: dict[tuple[str, tuple[str, ...]], RideWorld] = {}


def _world(key: str, plates: Mapping[str, Image.Image], roles: tuple[str, ...]) -> RideWorld:
    cached = _WORLDS.get((key, roles))
    if cached is None:
        total, bridge = 0.0, None
        rests: list[tuple[float, float]] = []
        for role in roles:
            if role == BRIDGE:
                bridge = total + _way(BRIDGE, _CREST_AT)
            if role in (INTRO, HELLO):
                rests.append((total, 0.0))
            elif role == STOP:  # with room ahead for what is in the way
                rests.append((total + _way(STOP, _STOPPED[0]), 420.0))
            total += ROLLS[role]
        while len(_WORLDS) >= 4:
            _WORLDS.pop(next(iter(_WORLDS)))
        cached = _WORLDS[(key, roles)] = RideWorld(plates, total, bridge, tuple(rests))
    return cached


class RideStory:
    """One scene of the journey."""

    def __init__(
        self, traveller: Traveller, plates: Mapping[str, Image.Image], *, key: str,
        index: int, count: int, duration_ms: int, start_ms: int = 0,
        card: Image.Image | None = None,
        card_box: tuple[float, float, float, float] = (0.2, 0.3, 0.8, 0.8),
        facing_right: bool = False, words: str = "", told: Mapping[int, str] | None = None,
    ) -> None:
        self.traveller, self.plates = traveller, plates
        self.roles = roles_of(count)
        self.role, self.count = self.roles[index - 1], count
        self.duration_ms, self.start_ms = duration_ms, start_ms
        self.card, self.card_box, self.facing_right = card, card_box, facing_right
        self.world: RideWorld = self._make_world(key)
        self._rubbed: Image.Image | None = None
        # What is in the way is told by the scene's own words, never fixed here.
        self.crossing = self.role == STOP and bool(_CROSSES.search(words))
        # ``told`` is every scene's words by number: walkers are seen coming before the stop
        # and going away after it, so the scenes beside it draw them as well.
        stop = self.roles.index(STOP) + 1 if STOP in self.roles else 0
        self.walkers_seen = self.crossing or (
            abs(index - stop) == 1 and bool(_CROSSES.search((told or {}).get(stop, "")))
        )
        self.stops_at = (sum(ROLLS[role] for role in self.roles[: stop - 1])
                         + _way(STOP, _STOPPED[0])) if stop else 0.0
        self.offset = sum(ROLLS[role] for role in self.roles[: index - 1])
        self.box: tuple[int, int, int, int] = (0, 0, W, H)  # where the traveller was last drawn
        self._fitted: dict[str, Image.Image] = {}
        self._walkers: list[Image.Image] | None = None
        self._lying: Image.Image | None = None
        self._table: tuple[Image.Image, tuple[float, float, float, float]] | None = None
        self._home: tuple[float, float, float] | None = None
        self._sun: tuple[float, float] | None = None

    def _make_world(self, key: str) -> Any:
        """The place this scene rolls through."""

        return _world(key, self.plates, self.roles)

    # -- where and how fast ------------------------------------------------------------------

    def travelled(self, share: float) -> float:
        return self.offset + _way(self.role, share)

    def speed(self, share: float) -> float:
        return _rate(self.role, share) / (self.duration_ms / 1000)

    def braking(self, share: float) -> float:
        """The red light: only while it stands still at the thing in the way."""

        start, end = _STOPPED
        if self.role != STOP or not start <= share <= end:
            return 0.0
        return smooth(start, start + 0.02, share) * (1 - smooth(end - 0.02, end, share))

    def view(self, ms: float, turns: tuple[tuple[float, str], ...]) -> tuple[str, float]:
        """The view that shows now and how wide it is drawn: a turn hides the swap."""

        name, across = "side", 1.0
        for at, after in turns:
            if not self.traveller.has_view(after):
                continue
            moment = at * self.duration_ms
            if ms < moment - _TURN_MS:
                break
            before, wide = self._turn_widths(name, after)
            narrow = min(before, wide)  # never narrower than the narrower of the two views
            if ms < moment:
                return name, 1 - (1 - narrow / before) * smooth(moment - _TURN_MS, moment, ms)
            name = after
            across = narrow / wide + (1 - narrow / wide) * smooth(moment, moment + _TURN_MS, ms)
        return name, across

    def _turn_widths(self, name: str, after: str) -> tuple[float, float]:
        tall = self.traveller.height
        return (max(self.traveller.view_width(name, tall), 1.0),
                max(self.traveller.view_width(after, tall), 1.0))

    # -- pictures ----------------------------------------------------------------------------

    def frame(self, ms: float) -> Image.Image:
        share = min(max(ms / self.duration_ms, 0.0), 1.0)
        t = (self.start_ms + ms) / 1000
        if self.role == INTRO and ms < min(_INTRO_MS, 0.5 * self.duration_ms):
            out = min(_INTRO_MS, 0.5 * self.duration_ms)
            return self._intro(ms / out, t).convert("RGB")
        picture = {
            INTRO: self._cruise, HELLO: self._hello, STOP: self._stop, BRIDGE: self._bridge,
            CRUISE: self._cruise, SUNSET: self._sunset,
        }[self.role](share, ms, t)
        if self.facing_right:  # the whole world runs the other way round
            picture = picture.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            self.box = (W - self.box[2], self.box[1], W - self.box[0], self.box[3])
        return picture.convert("RGB")

    def _boxed(self, x: float, ground: float, wide: float, tall: float) -> None:
        self.box = (round(x - wide / 2), round(ground - tall), round(x + wide / 2), round(ground))

    def _dust(self, frame: Image.Image, x: float, ground: float, t: float, speed: float) -> None:
        strength = min(max((speed - 60) / 240, 0.0), 1.0)
        for i in range(6):
            u = (t * 2.2 + i / 6) % 1
            glow(frame, x + self.traveller.width / 2 + 8 + u * 130, ground - 8 - u * 26,
                 5 + 10 * u, 4 + 8 * u, (214, 204, 186), 0.6 * (1 - u) * strength, 3)

    def _steps(self, moving: float, t: float, act: float = 0.0) -> dict[str, Any]:
        """What only a walking traveller is told: how full its stride is, and its greeting."""

        if not getattr(self.traveller, "walks", False):
            return {}
        return {"moving": moving, "seconds": t, "act": act}

    def _on_road(
        self, frame: Image.Image, s: float, t: float, speed: float, *,
        brake: float = 0.0, lights: float = 0.0, rail: bool = True,
        view: str = "side", across: float = 1.0,
    ) -> None:
        """The traveller at the middle, each end on the road under it, tipped to the slope;
        in another view, pressed ``across`` narrow while it turns."""

        half = self.traveller.base / 2
        walks = getattr(self.traveller, "walks", False)  # feet, not wheels: no lamps
        brake = 0.0 if walks else brake
        front = GROUND - float(self.world.rise(s + half))
        rear = GROUND - float(self.world.rise(s - half))
        tilt = math.degrees(math.atan2(rear - front, 2 * half))
        mid = (front + rear) / 2
        layer = Image.new("RGBA", (W, H))
        self._dust(layer, X_TRAVELLER, GROUND, t, speed)
        self.traveller.draw(
            layer, X_TRAVELLER, GROUND, view=view, travelled=s,
            bob=2.5 * math.sin(t * 27) if speed > 20 else 0.8 * math.sin(t * 9),
            head=lights, tail=brake, beam=lights > 0,
            **self._steps(smooth(10.0, 60.0, speed), t),
        )
        wide = self.traveller.view_width(view, self.traveller.height)
        if view != "side" and brake > 0:  # its red light still shows at the back corner
            glow(layer, X_TRAVELLER + wide * 0.45, GROUND - self.traveller.height * 0.52,
                 15, 19, (255, 25, 15), brake, 8)
        layer = _squashed(layer, X_TRAVELLER, across)
        if abs(tilt) > 0.05 or abs(mid - GROUND) > 0.3:
            layer = layer.rotate(
                -tilt, Image.Resampling.BICUBIC, center=(X_TRAVELLER, GROUND),
                translate=(0, round(mid - GROUND)),
            )
        frame.alpha_composite(layer)
        if rail:
            self.world.over(frame, s)
        self._boxed(X_TRAVELLER, mid, wide * across, self.traveller.height)

    def _hello(self, share: float, ms: float, t: float) -> Image.Image:
        s = self.travelled(share)
        frame = self.world.behind(s, t)
        if share >= 0.72:
            self._passing(frame, s, share, t, lambda: self._on_road(frame, s, t, self.speed(share)))
            return frame
        name, across = self.view(ms, ((0.1, "three_quarter_front"), (0.18, "front"),
                                      (0.6, "three_quarter_front"), (0.68, "side")))
        honks = (0.3, 0.42)
        beat = 550 / self.duration_ms
        walks = getattr(self.traveller, "walks", False)  # it greets with its body, not a horn
        bounce = sum(10 * math.sin(math.pi * min(max((share - h) / (beat * 0.55), 0), 1))
                     for h in honks)
        flash = smooth(0.24, 0.28, share) * (1 - smooth(0.52, 0.57, share))
        layer = Image.new("RGBA", (W, H))
        self.traveller.draw(
            layer, X_TRAVELLER, GROUND, view=name, travelled=s, bob=-bounce,
            head=flash * (0.75 + 0.25 * math.sin(t * 18)),
            **self._steps(0.0, t, act=flash),
        )
        frame.alpha_composite(_squashed(layer, X_TRAVELLER, across))
        wide = self.traveller.view_width(name, self.traveller.height)
        self._boxed(X_TRAVELLER, GROUND - bounce, wide * across, self.traveller.height)
        height = GROUND - self.traveller.height * 0.6 - bounce
        draw = ImageDraw.Draw(frame)
        for start in () if walks else honks:
            u = (share - start) / beat
            if not 0 < u < 1:
                continue
            for side in ((-1, 1) if name == "front" else (-1,)):
                cx = X_TRAVELLER + side * (wide / 2 + 6)
                for j in range(3):
                    r = 16 + 18 * j + 24 * u
                    ends = (150, 215) if side < 0 else (-35, 30)
                    draw.arc((cx - r, height - r, cx + r, height + r), *ends,
                             fill=(235, 115, 35), width=6)
        return frame

    def _cut_obstacle(self) -> Image.Image:
        painted = self.plates.get("obstacle")
        wide = _CROSSER_WIDE if self.walkers_seen else _OBSTACLE_WIDE
        sprite = None if painted is None else cut_on_white(painted, wide)
        return _branch() if sprite is None else sprite

    def _obstacle(self) -> Image.Image:
        if self._lying is None:
            sprite = self._cut_obstacle()
            padded = Image.new("RGBA", (sprite.width + 16, sprite.height + 16))
            padded.alpha_composite(sprite, (8, 8))
            # A pale rim, so a dark thing reads on the dark road.
            alpha = padded.getchannel("A").point(lambda v: 255 if v > 60 else 0)
            rim = Image.new("RGBA", padded.size, (250, 238, 200, 0))
            grown = alpha.filter(ImageFilter.MaxFilter(11)).filter(ImageFilter.GaussianBlur(1.5))
            rim.putalpha(grown.point(lambda v: round(v * 0.85)))
            rim.alpha_composite(padded)
            self._lying = rim
        return self._lying

    def _stop(self, share: float, ms: float, t: float) -> Image.Image:
        s = self.travelled(share)
        frame = self.world.behind(s, t)
        if self.crossing:
            name, across = self.view(ms, WAIT_TURNS)
            self._passing(frame, s, share, t, lambda: self._on_road(
                frame, s, t, self.speed(share), brake=self.braking(share), view=name,
                across=across,
            ))
            return frame
        sprite = self._obstacle()
        # It lies just ahead of where the traveller comes to stand, and is cleared to the far
        # side of the road while the traveller waits; it stays lying there.
        lies = self.travelled(_STOPPED[0]) + self.traveller.width / 2 + 18 + sprite.width / 2
        clear = smooth(_STOPPED[1] - 0.3, _STOPPED[1] - 0.12, share)
        x = self.world.screen(lies, s) - 70 * clear
        if -300 < x < W + 300:
            feet = GROUND - (GROUND - ROAD_TOP + 2) * clear
            shown = sprite
            if clear > 0:
                scale = 1 - 0.15 * clear
                shown = sprite.resize(
                    (max(1, round(sprite.width * scale)), max(1, round(sprite.height * scale))),
                    Image.Resampling.LANCZOS,
                )
            glow(frame, x, feet - 4, shown.width * 0.48, 8, (30, 28, 24), 0.4, 6)
            paste(frame, shown, x - shown.width / 2, feet - shown.height + 8)
        self._on_road(frame, s, t, self.speed(share), brake=self.braking(share))
        return frame

    def _passing(
        self, frame: Image.Image, s: float, share: float, t: float,
        traveller: Callable[[], None],
    ) -> None:
        """The traveller drawn among any walkers: those beyond it first, the near ones after."""

        if not self.walkers_seen:
            traveller()
            return
        near = self._crossers(frame, s, share, t, None)
        traveller()
        self._crossers(frame, s, share, t, near)

    def _crossers(
        self, frame: Image.Image, s: float, share: float, t: float, near: list[int] | None,
    ) -> list[int]:
        """Walkers in the way. They are seen ahead from as the stop scene begins, walking the
        traveller's way along the near grass, the little ones in front and the biggest last;
        they stop in a row just ahead of its nose as it stands, and cross one after another,
        the biggest first, each straight over the road away from us to the far verge, whole in
        the picture. The traveller goes when the last one is off the road; they stay standing
        there and roll away behind it. Those beyond the traveller are drawn first (``near`` is
        ``None``) and the numbers kept back are drawn in front of it afterwards."""

        if self._walkers is None:
            self._walkers = _family(self._cut_obstacle(), _DUCK_TALL * self.traveller.height)
        walkers = self._walkers
        order = [*range(1, len(walkers)), 0]  # from the left: the little ones, then the biggest
        grown = 0.9 + 0.25 * (_NEAR_GRASS - ROAD_TOP - 8) / (H - ROAD_TOP - 8)
        gap = max(4.0, _ROW_GAP * walkers[0].width)
        row: dict[int, float] = {order[0]: 0.0}  # where each one stands, from the leftmost
        for prior, number in zip(order, order[1:], strict=False):
            row[number] = row[prior] + grown * (walkers[prior].width + walkers[number].width) / 2
            row[number] += gap
        verge = ROAD_TOP + 8.0
        # Where the row starts while the traveller stands: it ends just ahead of its nose.
        nose = X_TRAVELLER - self.traveller.width / 2 - _ROW_CLEAR
        first = nose - grown * walkers[0].width / 2 - row[0]
        before = max(self.stops_at - s, 0.0)  # road still to go to the stop
        moved = s - self.stops_at if before <= 0 else -(1 - _ALONG) * before
        later: list[int] = []
        for rank, number in enumerate((0, *reversed(order[:-1]))):  # the biggest crosses first
            walker = walkers[number]
            if near is not None and number not in near:
                continue
            gone = self._over(share, rank, len(walkers))
            over, away = min(gone, 1.0), max(gone - 1.0, 0.0)
            if away >= 1.0:
                continue
            feet = _NEAR_GRASS + (verge - _NEAR_GRASS) * over - (verge - _FIELD) * away
            x = first + row[number] + moved - _AWAY_LEFT * away
            if near is None and feet > GROUND + 2:
                later.append(number)
                continue
            scale = 0.9 + 0.25 * min(max((feet - verge) / (H - verge), 0.0), 1.0)
            scale *= 1.0 - 0.3 * away
            if not -walker.width < x < W + walker.width:
                continue
            shown = walker.resize(
                (max(1, round(walker.width * scale)), max(1, round(walker.height * scale))),
                Image.Resampling.LANCZOS,
            )
            # The ground it has covered sets its steps: along the grass, then over the road.
            walked = _ALONG * before + (_NEAR_GRASS - verge) * (1 - over) + _AWAY_LEFT * away
            walked += (verge - _FIELD) * away
            stepping = before > 0 or 0.0 < over < 1.0 or away > 0.0
            if stepping:
                step = math.pi * walked / (_STRIDE * shown.width)
                shown = _stepping(shown, step)
                sway = 5.0 * math.sin(step)
                hop = abs(math.sin(step)) * 0.06 * shown.height
            else:
                sway, hop = 1.2 * math.sin(t * 2.4 + number), 0.0
            shown = shown.rotate(sway, Image.Resampling.BICUBIC, expand=True)
            if away > 0.0:
                fade = 1.0 - smooth(0.4, 1.0, away)
                shown.putalpha(shown.getchannel("A").point(lambda a, fade=fade: round(a * fade)))
            glow(frame, x, feet - 2, shown.width * 0.38, 6, (30, 28, 24), 0.32 * (1 - away), 5)
            paste(frame, shown, x - shown.width / 2, feet - shown.height + 6 - hop)
        return later

    def _over(self, share: float, number: int, count: int) -> float:
        """How far the ``number``-th to cross has got: 0 on the near grass, 1 on the far verge,
        2 gone into the field."""

        if self.role != STOP:
            return 2.0 if self.offset > self.stops_at else 0.0
        each = min(_CROSS_EACH, 0.24 / max(count - 1, 1))
        start = share - _CROSS_FROM - each * number
        crossed = smooth(0.0, 1.0, start / _CROSS_LONG)
        return crossed + smooth(0.0, 1.0, (start - _CROSS_LONG) / _AWAY_LONG)

    def _cruise(self, share: float, ms: float, t: float) -> Image.Image:
        s = self.travelled(share)
        frame = self.world.behind(s, t)
        self._passing(frame, s, share, t, lambda: self._on_road(frame, s, t, self.speed(share)))
        return frame

    def _bridge(self, share: float, ms: float, t: float) -> Image.Image:
        """Over the bridge; when the evening comes next, its sun starts going down here."""

        if self.roles[-1] != SUNSET:  # a bridge always comes just before the evening
            return self._cruise(share, ms, t)
        s = self.travelled(share)
        frame = self.world.behind(s, t, self._dusk(ms - self.duration_ms))
        self._passing(frame, s, share, t, lambda: self._on_road(frame, s, t, self.speed(share)))
        return frame

    def _dusk(self, evening_ms: float) -> float:
        """How far the sun has gone down, ``evening_ms`` from the start of the last scene."""

        dusk = smooth(*_DUSK_MS, evening_ms)
        painted = "sunset" in self.plates or "road_to_sun" in self.plates
        return dusk if painted else 0.75 * dusk

    def _evening_ms(self, ms: float) -> float:
        """The time in the last scene on the evening's own clock: a shorter scene runs faster."""

        return ms * max(_EVENING_MS / self.duration_ms, 1.0)

    def _fit(self, name: str) -> Image.Image:
        if name not in self._fitted:
            self._fitted[name] = self.plates[name].convert("RGBA").resize(
                (W, H), Image.Resampling.LANCZOS
            )
        return self._fitted[name]

    def _evening_land(self) -> Image.Image:
        """The painted evening seen from the side, its road on this world's road, a little
        wider than the frame so that it can go on rolling."""

        if "evening" not in self._fitted:
            land = Image.fromarray(fitted_road(self.plates["sunset"]))
            self._fitted["evening"] = land.resize(
                (W + round(_DRIFT), H), Image.Resampling.LANCZOS
            ).convert("RGBA")
        return self._fitted["evening"]

    def _sunset(self, share: float, ms: float, t: float) -> Image.Image:
        """The sun goes down as it drives off the bridge; the light fades to dusk colour and
        comes back on a painted evening; the low sun flares up, and when it dies down we are
        behind the traveller as it drives on toward the sun. One place is never seen beside or
        through another: each change happens while the frame holds only colour."""

        at = self._evening_ms(ms)
        lights = smooth(*_LIGHTS_MS, at)
        s = self.travelled(share)
        painted = "sunset" in self.plates
        away = "road_to_sun" in self.plates and self.traveller.has_view("rear")
        land = smooth(*_LAND_MS, at) if painted else 0.0
        across = min(max((at - _AWAY_MS[0]) / (_AWAY_MS[1] - _AWAY_MS[0]), 0.0), 1.0)
        flare = 1 - abs(2 * across - 1) if away else 0.0  # up evenly, then down evenly
        behind = away and across >= 0.5
        if not behind:
            picture = self._side_evening(at, s, t, land)
            self._on_road(picture, s, t, self.speed(share), lights=lights, rail=False)
            centre = self._evening_sun() if land >= 0.5 else (W * 0.82, 250.0)
        else:
            picture = self._driving_away(ms, s, t)
            centre = (_VANISH[0], _VANISH[1] - 110)
        if flare > 0:
            picture = _flared(picture, centre, smooth(0.0, 1.0, flare) ** 1.5)
        return picture

    def _side_evening(self, at: float, s: float, t: float, land: float) -> Image.Image:
        """The land seen from beside the road: the rolling world going dusky, or the painted
        evening rolling slowly on; between them only bands of the colour of each."""

        if land < 0.5:
            place = self.world.behind(s, t, self._dusk(at))
            self.world.over(place, s)  # the near rail fades with the place it stands in
        else:
            drift = _DRIFT * min(max((at - _LAND_MS[1]) / (_AWAY_MS[1] - _LAND_MS[1]), 0.0), 1.0)
            start = round(_DRIFT - drift)
            place = self._evening_land().crop((start, 0, start + W, H))
        fade = smooth(0.0, 0.5, land) * (1 - smooth(0.5, 1.0, land))  # 1 at the swap
        if fade <= 0:
            return place
        day = _bands(place if land < 0.5 else self.world.behind(s, t, 1.0))
        evening = _bands(self._evening_land().crop((0, 0, W, H)))
        colour = Image.blend(day, evening, smooth(0.3, 0.7, land))
        return Image.blend(place.convert("RGBA"), colour, fade)

    def _evening_sun(self) -> tuple[float, float]:
        """Where the sun stands in the painted evening land, so the flare grows out of it."""

        if self._sun is None:
            # The sun is the most yellow patch of the upper picture: much green, little blue.
            small = self._evening_land().convert("RGB").reduce(8).filter(ImageFilter.BoxBlur(3))
            rgb = np.asarray(small, np.float32)[: small.height * 2 // 3]
            score = rgb[..., 1] - rgb[..., 2]
            row, col = np.unravel_index(int(np.argmax(score)), score.shape)
            self._sun = ((col + 0.5) * 8 - _DRIFT / 2, (row + 0.5) * 8)
        return self._sun

    def _driving_away(self, ms: float, s: float, t: float) -> Image.Image:
        """Seen from behind on the road to the sun: it drives on, smaller as it goes, but
        always big enough to be seen clearly."""

        picture = self._fit("road_to_sun").copy()
        glow(picture, _VANISH[0], _VANISH[1] - 30, 150, 110, (255, 210, 120),
             0.22 + 0.06 * math.sin(t * 2), 40)
        sun_rays(picture, (_VANISH[0], _VANISH[1] - 110), 46, t, disc=False)
        start = (_AWAY_MS[1] + _AWAY_HOLD_MS) / max(_EVENING_MS / self.duration_ms, 1.0)
        u = min(max((ms - start) / (self.duration_ms - start), 0.0), 1.0) ** 1.4  # sets off
        depth = (1 + (_REAR_FAR - 1) * u) / _REAR_NEAR
        lane = X_TRAVELLER + _REAR_LANE
        x = _VANISH[0] + (lane - _VANISH[0]) / depth + 5 / depth * math.sin(t * 2.3)
        ground = _VANISH[1] + (GROUND - _VANISH[1]) / depth
        tall = self.traveller.height / depth
        layer = Image.new("RGBA", (W, H))
        for i in range(5):  # dust left behind on the road
            v = (t * 1.9 + i / 5) % 1
            glow(layer, x + (i % 2 - 0.5) * 0.5 * tall, ground + 4 + v * 0.35 * tall,
                 (0.08 + 0.2 * v) * tall, (0.05 + 0.12 * v) * tall, (226, 214, 196),
                 0.4 * (1 - v), 4)
        self.traveller.draw(layer, x, ground, view="rear", tall=tall, tail=0.55,
                            bob=0.02 * tall * math.sin(t * 24))
        picture.alpha_composite(layer)
        _before, full = self._turn_widths("side", "rear")
        self._boxed(x, ground, full / depth, tall)
        return picture

    # -- the step out of the drawing ---------------------------------------------------------

    def _paper(self) -> tuple[Image.Image, tuple[float, float, float, float]]:
        """The child's drawing on a table above the captions, and where the sheet lies."""

        assert self.card is not None
        if self._table is None:
            card = self.card.convert("RGB")
            cover = max(W / card.width, H / card.height)
            table = card.resize((math.ceil(card.width * cover), math.ceil(card.height * cover)),
                                Image.Resampling.BILINEAR).crop((0, 0, W, H))
            table = table.filter(ImageFilter.GaussianBlur(26)).point(lambda v: round(v * 0.55))
            top = _PAPER_TOP  # below the captions, which stand at the top of a told journey
            fit = min(W * 0.86 / card.width, (H - top - 14) / card.height)
            shown = card.resize((round(card.width * fit), round(card.height * fit)),
                                Image.Resampling.LANCZOS)
            left = (W - shown.width) // 2
            table.paste(shown, (left, top))
            self._table = (table, (left, top, left + shown.width, top + shown.height))
        return self._table

    def _drawn_place(self) -> tuple[float, float, float]:
        """Where the drawn traveller stands on the sheet and how wide: middle, ground, width.
        Its own colour is looked for inside its box, so the clean one lies right on it."""

        if self._home is None:
            table, sheet = self._paper()
            box = (sheet[0] + self.card_box[0] * (sheet[2] - sheet[0]),
                   sheet[1] + self.card_box[1] * (sheet[3] - sheet[1]),
                   sheet[0] + self.card_box[2] * (sheet[2] - sheet[0]),
                   sheet[1] + self.card_box[3] * (sheet[3] - sheet[1]))
            traveller = self.traveller
            aspect = traveller.width / traveller.height
            wide = min(box[2] - box[0], (box[3] - box[1]) * aspect)
            self._home = ((box[0] + box[2]) / 2, box[3], wide)
            clean = Image.new("RGBA", (W, H))
            traveller.draw(clean, W / 2, H - 100.0, mirrored=self.facing_right)
            pixels = np.asarray(clean)
            body = _own_colour(pixels[..., :3], pixels[..., 3] > 200, None)
            if body is not None:
                colour, ours = body
                whole = (round(box[0]), round(box[1]), round(box[2]), round(box[3]))
                drawn = np.asarray(table.crop(whole))
                found = _own_colour(drawn, np.ones(drawn.shape[:2], bool), colour)
                if found is not None:
                    theirs = found[1]
                    k = ((theirs[2] - theirs[0]) / (ours[2] - ours[0])
                         + (theirs[3] - theirs[1]) / (ours[3] - ours[1])) / 2
                    x = whole[0] + (theirs[0] + theirs[2]) / 2 - ((ours[0] + ours[2]) / 2
                                                                    - W / 2) * k
                    ground = whole[1] + (theirs[1] + theirs[3]) / 2 - ((ours[1] + ours[3]) / 2
                                                                         - (H - 100.0)) * k
                    if 0.3 < traveller.width * k / max(wide, 1.0) < 1.4:
                        self._home = (x, ground, traveller.width * k)
        return self._home

    def _opened(self, t: float) -> Image.Image:
        """The world the drawing steps out into."""

        return self.world.behind(0.0, t)

    def _landing(self) -> tuple[float, float]:
        """Where its feet come to rest after the step off the paper, and how wide it is then."""

        return GROUND, self.traveller.width

    def _intro(self, share: float, t: float) -> Image.Image:
        world = self._opened(t)
        end_ground, end_wide = self._landing()
        if self.facing_right:
            world = world.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        traveller = self.traveller
        if self.card is None:
            traveller.draw(world, X_TRAVELLER, end_ground, mirrored=self.facing_right,
                           tall=end_wide * traveller.height / traveller.width)
            self._boxed(X_TRAVELLER, end_ground, end_wide,
                        end_wide * traveller.height / traveller.width)
            return world
        table, paper = self._paper()
        home_x, home_ground, start = self._drawn_place()
        aspect = traveller.width / traveller.height
        # One sweep from end to end rubs the drawn one out and leaves the clean one right where
        # it was: at no moment are two of them seen over each other.
        swept = smooth(0.2, 0.42, share)
        # Then the world opens from behind it while it comes down to the road: its size, its
        # place and the opening all follow one curve, so it is one move from paper to road.
        move = smooth(0.46, 0.97, share)
        wide = start + (end_wide - start) * move
        tall = wide / aspect
        x = home_x + (X_TRAVELLER - home_x) * move
        ground = home_ground + (end_ground - home_ground) * move - 26 * math.sin(math.pi * move)
        ground = max(ground, tall + _PAPER_TOP)  # the roof never leaves the picture
        picture = table.convert("RGBA")
        # Wheels turn a little as it sets off; feet step for the whole way it comes down.
        rolled = 60 * smooth(0.46, 0.6, share)
        if getattr(traveller, "walks", False):
            rolled = abs(x - home_x) + abs(ground - home_ground)
        if swept > 0:
            if self._rubbed is None:  # rubbing out is slow: done once
                half, high = start / 2 + 14, start / aspect + 14
                box = (home_x - half, home_ground - high, home_x + half, home_ground + 14)
                near = None
                if getattr(traveller, "walks", False):  # spare what is drawn well clear of it
                    outline = Image.new("RGBA", (W, H))
                    traveller.draw(outline, home_x, home_ground, tall=start / aspect,
                                   mirrored=self.facing_right)
                    near = outline.getchannel("A").point(lambda v: 255 if v > 90 else 0)
                    near = near.filter(ImageFilter.MaxFilter(31))
                self._rubbed = _erased(table, box, near)
            clean = self._rubbed.convert("RGBA")
            traveller.draw(clean, x, ground, tall=tall, mirrored=self.facing_right,
                           travelled=rolled, **self._steps(_bump(move) ** 0.5, t))
            if swept < 1:
                edge = home_x - start / 2 - 60 + (start + 120) * swept
                ramp = np.clip((edge - np.arange(W, dtype=np.float32)) / 36 + 0.5, 0, 1)
                mask = Image.fromarray(np.repeat((ramp[None, :] * 255).astype(np.uint8), H, 0))
                picture = Image.composite(clean, picture, mask)
                glow(picture, edge, home_ground - tall / 2, 16, tall * 0.62, (255, 244, 190),
                     0.55 * _bump(swept) ** 0.5, 12)
                for i in range(9):
                    star(picture, edge + 22 * math.sin(i * 2.4 + t * 7),
                         home_ground - tall * ((i * 0.37 + t * 0.9) % 1), 5 + 7 * ((i * 0.61) % 1),
                         _bump(swept) ** 0.5)
            else:
                picture = clean
        if move > 0:
            sheet = table if self._rubbed is None else self._rubbed
            if getattr(traveller, "walks", False):  # no opening cut through round its body
                # The sheet's edges go first, so no outline of the paper is left over the place.
                inner = Image.new("L", (W, H), 0)
                ImageDraw.Draw(inner).rectangle(
                    (paper[0] + 60, paper[1] + 60, paper[2] - 60, paper[3] - 60), fill=255,
                )
                kept = np.asarray(inner.filter(ImageFilter.GaussianBlur(50)), np.float32) / 255
                # The place comes in fast, so the sheet is never seen lying over it.
                late = smooth(0.0, 0.3, move)
                opened = late * kept + min(2 * late, 1.0) * (1 - kept)
                picture = Image.composite(
                    world.convert("RGBA"), sheet.convert("RGBA"),
                    Image.fromarray((opened * 255).astype(np.uint8), "L"),
                )
            else:
                picture = _iris(sheet.convert("RGBA"), world, (x, ground - tall / 2),
                                move ** 1.5 * math.hypot(W, H), edge=False)
            layer = Image.new("RGBA", (W, H))
            traveller.draw(layer, x, ground, tall=tall, mirrored=self.facing_right,
                           travelled=rolled, **self._steps(_bump(move) ** 0.5, t))
            picture.alpha_composite(layer)
        sparks = smooth(0.4, 0.5, share) * (1 - smooth(0.8, 0.95, share))
        for i in range(14):
            u = (t * 0.6 + i * 0.137) % 1
            angle = i * 2.399
            star(picture, x + math.cos(angle) * (wide * 0.5 + u * 90),
                 ground - tall / 2 + math.sin(angle) * (tall * 0.55 + u * 70), 4 + 9 * (1 - u),
                 (1 - u) * sparks)
        self._boxed(x, ground, wide, tall)
        return picture


def _own_colour(
    rgb: np.ndarray, inside: np.ndarray, like: np.ndarray | None,
) -> tuple[np.ndarray, tuple[int, int, int, int]] | None:
    """The main strong colour of a picture and the box of what is painted in it; with ``like``
    the box of what is painted in that colour. ``None`` when too little is."""

    pixels = rgb.astype(np.float32)
    grey = pixels.mean(axis=2, keepdims=True)
    strong = inside & (pixels.max(axis=2) - pixels.min(axis=2) > 55)
    if like is None:
        if strong.sum() < 0.15 * max(int(inside.sum()), 1):
            return None
        # The colour most of it is painted in: the middle one of its strong pixels' hues.
        chroma = (pixels - grey)[strong]
        like = np.median(chroma, axis=0)
        like = np.median(chroma[(chroma @ like) > 0], axis=0)
    tone = pixels - grey
    along = (tone @ like) / (np.linalg.norm(tone, axis=2) * np.linalg.norm(like) + 1e-6)
    same = strong & (along > 0.9)
    if same.sum() < 400:
        return None
    cols, rows = same.sum(axis=0), same.sum(axis=1)
    xs = np.flatnonzero(cols >= 0.12 * cols.max())
    ys = np.flatnonzero(rows >= 0.12 * rows.max())
    return like, (int(xs[0]), int(ys[0]), int(xs[-1]) + 1, int(ys[-1]) + 1)


def _from_around(rgb: np.ndarray, known: np.ndarray) -> np.ndarray:
    """Every unknown pixel as the mean of the known ones nearest it: halve the picture until
    nothing is unknown, then carry the means back up."""

    weight = known.astype(np.float32)
    levels = [(rgb * weight[..., None], weight)]
    while levels[-1][1].min() <= 0 and min(levels[-1][1].shape) > 1:
        total, share = levels[-1]
        tall, wide = share.shape[0] + share.shape[0] % 2, share.shape[1] + share.shape[1] % 2
        pad = ((0, tall - share.shape[0]), (0, wide - share.shape[1]))
        total = np.pad(total, (*pad, (0, 0))).reshape(tall // 2, 2, wide // 2, 2, 3)
        share = np.pad(share, pad).reshape(tall // 2, 2, wide // 2, 2)
        levels.append((total.sum(axis=(1, 3)), share.sum(axis=(1, 3))))
    total, share = levels.pop()
    mean = total / np.maximum(share, 1e-6)[..., None]
    for total, share in reversed(levels):
        wider = np.dstack([
            np.asarray(Image.fromarray(mean[..., i]).resize(
                (share.shape[1], share.shape[0]), Image.Resampling.BILINEAR
            ))
            for i in range(3)
        ])
        mean = np.where(share[..., None] > 0, total / np.maximum(share, 1e-6)[..., None], wider)
    return np.asarray(mean, np.float32)


def _erased(
    table: Image.Image, box: tuple[float, float, float, float], near: Image.Image | None = None,
) -> Image.Image:
    """The paper with the drawn traveller rubbed out: its strokes inside ``box`` are filled from
    the paper round them, so the sheet stays a sheet and shows no hole. With ``near`` only what
    lies on that mask, or in the lower part of the box (its legs), goes."""

    rgb = np.asarray(table, np.float32)
    ink = rgb.max(axis=2) - rgb.min(axis=2) > 22
    ink |= rgb.max(axis=2) < 165
    inside = Image.new("L", table.size)
    ImageDraw.Draw(inside).rectangle(
        (box[0] - 10, box[1] - 10, box[2] + 10, box[3] + 10), fill=255
    )
    grown = Image.fromarray(ink.astype(np.uint8) * 255).filter(ImageFilter.MaxFilter(17))
    hole = (np.asarray(grown) > 0) & (np.asarray(inside) > 0)
    if near is not None:
        feet = np.zeros(hole.shape, bool)
        feet[max(round(box[1] + 0.55 * (box[3] - box[1])), 0):] = True
        hole &= (np.asarray(near) > 0) | feet
    fill = _from_around(rgb, ~ink & ~hole)
    fill += np.random.default_rng(3).normal(0, 2.5, fill.shape[:2])[..., None]
    soft = Image.fromarray(hole.astype(np.uint8) * 255).filter(ImageFilter.GaussianBlur(3))
    share = np.asarray(soft, np.float32)[..., None] / 255
    out = rgb * (1 - share) + fill * share
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))


def _stepping(walker: Image.Image, step: float) -> Image.Image:
    """The walker with its feet in step: the lowest part is cut in two, and each foot in turn
    is lifted and set forward (to the left) while the other pushes back."""

    wide, tall = walker.size
    top = round(tall * 0.74)
    alpha = np.asarray(walker.getchannel("A"))[round(tall * 0.88):] > 60
    cols = np.flatnonzero(alpha.any(axis=0))
    if cols.size < 4:
        return walker
    middle = round((cols[0] + cols[-1]) / 2)
    reach, lift = 0.05 * wide, 0.06 * tall
    out = Image.new("RGBA", walker.size)
    for left, right, swing in ((0, middle, math.sin(step)), (middle, wide, -math.sin(step))):
        foot = walker.crop((left, top, right, tall))
        out.alpha_composite(foot, (round(left - reach * swing), round(top - lift * max(swing, 0))))
    body = np.asarray(walker).copy()
    body[round(tall * 0.84):, :, 3] = 0  # the body keeps the tops of the legs
    out.alpha_composite(Image.fromarray(body))
    return out


def _bump(share: float) -> float:
    """0 at both ends and 1 in the middle."""

    return math.sin(math.pi * min(max(share, 0.0), 1.0)) ** 2


def _bands(picture: Image.Image) -> Image.Image:
    """Only the colour of each row of a picture: sky, hills, road and verge as plain bands,
    so a place can fade to its colours and a new one come back out of them."""

    rgb = np.asarray(picture.convert("RGB"), np.float32).mean(axis=1, keepdims=True)
    rows = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8)).filter(
        ImageFilter.GaussianBlur(6)
    )
    return rows.resize((W, H), Image.Resampling.BILINEAR).convert("RGBA")


def _flared(picture: Image.Image, centre: tuple[float, float], k: float) -> Image.Image:
    """The low sun flaring: warm light grows out of ``centre`` until, at ``k`` = 1, it fills
    the whole frame."""

    if k <= 0:
        return picture
    ys, xs = np.mgrid[0:H, 0:W].astype(np.float32)
    reach = 160 + 900 * k
    core = np.clip(1 - np.hypot(xs - centre[0], ys - centre[1]) / reach, 0, 1)
    alpha = np.clip(core ** 1.5 * 1.2 * k + k ** 4, 0, 1)
    light = Image.new("RGBA", (W, H), (*_FLARE, 0))
    light.putalpha(Image.fromarray((alpha * 255).astype(np.uint8)))
    out = picture.convert("RGBA")
    out.alpha_composite(light)
    return out


def _squashed(layer: Image.Image, x: float, across: float) -> Image.Image:
    """The layer pressed narrow about ``x``, as the traveller turns to show another side."""

    box = layer.getbbox()
    if across >= 0.999 or box is None:
        return layer
    part = layer.crop(box)
    part = part.resize((max(1, round(part.width * across)), part.height), Image.Resampling.BICUBIC)
    out = Image.new("RGBA", layer.size)
    paste(out, part, x - (x - box[0]) * across, box[1])
    return out


def _iris(
    under: Image.Image, over: Image.Image, centre: tuple[float, float], radius: float,
    *, edge: bool = True,
) -> Image.Image:
    """``over`` seen in a circle that opens on ``under``, with a golden edge or a soft one."""

    if radius <= 0:
        return under.copy()
    mask = Image.new("L", under.size)
    around = (centre[0] - radius, centre[1] - radius, centre[0] + radius, centre[1] + radius)
    ImageDraw.Draw(mask).ellipse(around, fill=255)
    picture = Image.composite(over, under, mask.filter(ImageFilter.GaussianBlur(4 if edge else 24)))
    if edge and radius < math.hypot(*under.size):
        ImageDraw.Draw(picture).ellipse(around, outline=(255, 214, 70, 255), width=9)
    return picture


def _family(sprite: Image.Image, tall: float) -> list[Image.Image]:
    """A group cut from one picture (a mother and her young), each one apart and in the order
    they stand: the biggest ``tall`` high, each little one half as tall, every one with a crayon
    line round it and its colours pressed harder, so none reads as a pale dot."""

    alpha = np.asarray(sprite.getchannel("A")) > 40
    used = alpha.any(axis=0)
    parts: list[tuple[int, int]] = []
    start = None
    for col, on in enumerate([*used, False]):
        if on and start is None:
            start = col
        elif not on and start is not None:
            if col - start > 4:
                parts.append((start, col))
            start = None
    pieces = []
    for a, b in parts or [(0, sprite.width)]:
        rows = np.nonzero(alpha[:, a:b].any(axis=1))[0]
        pieces.append(sprite.crop((a, int(rows[0]), b, int(rows[-1]) + 1)))
    biggest = max(piece.height for piece in pieces)
    walkers = []
    for piece in pieces:
        high = tall if piece.height == biggest else tall * _YOUNG_TALL
        k = high / piece.height
        sized = piece.resize(
            (max(1, round(piece.width * k)), max(1, round(piece.height * k))),
            Image.Resampling.LANCZOS,
        )
        sized = ImageEnhance.Color(sized).enhance(1.35)
        line = max(3, round(high * 0.035)) | 1
        padded = Image.new("RGBA", (sized.width + 2 * line, sized.height + 2 * line))
        padded.alpha_composite(sized, (line, line))
        solid = padded.getchannel("A").point(lambda v: 255 if v > 90 else 0)
        drawn = Image.new("RGBA", padded.size, (*_OUTLINE, 0))
        drawn.putalpha(solid.filter(ImageFilter.MaxFilter(line)).filter(
            ImageFilter.GaussianBlur(0.7)))
        drawn.alpha_composite(padded)
        walkers.append(drawn)
    return walkers


def _branch() -> Image.Image:
    """A fallen crayon branch, when no painted one is at hand."""

    branch = Image.new("RGBA", (_OBSTACLE_WIDE, 90))
    for points, wide in (
        (((8, 70), (80, 58), (150, 62), (204, 50)), 20),
        (((72, 60), (48, 26), (30, 16)), 10),
        (((128, 62), (150, 30), (176, 14)), 10),
    ):
        stroke(branch, list(points), (132, 90, 56), wide)
    draw = ImageDraw.Draw(branch)
    for x, y in ((30, 16), (176, 14), (156, 26), (52, 30)):
        draw.ellipse((x - 14, y - 8, x + 14, y + 8), fill=(96, 168, 80), outline=(60, 120, 56))
    return branch


__all__ = ["RideStory", "Traveller", "roles_of"]
