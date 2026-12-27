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
from collections.abc import (
    Mapping,
)
from typing import (
    Any,
    Final,
)

import numpy as np
from PIL import (
    Image,
    ImageDraw,
    ImageFilter,
)

from sketch2life.infrastructure.story_video.layers.core.crayon import (
    stroke,
)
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
    sun_rays,
)
from sketch2life.infrastructure.story_video.layers.core.things import prop_picture
from sketch2life.infrastructure.story_video.layers.scene.told_story import (
    _CROSS_EACH,
    _CROSS_LONG,
    BRIDGE,
    CRUISE,
    HELLO,
    INTRO,
    ROLLS,
    STOP,
    SUNSET,
    ToldStory,
    Traveller,
    _way,
    roles_of,
)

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
_FLARE_PEAK: Final = 0.62  # the most the flare covers the picture (never a blank frame)
_DRIFT: Final = 130.0  # the painted evening land still rolls this far once it is all seen
# Each walker crosses straight over the road for this share of the stop scene, one after another.
_CROSS_FROM: Final = 0.31
# Once over, each walks on away from us into the field for this share, smaller and fainter
# as it goes up to ``_FIELD`` and a little left, and is gone before the traveller drives on.
_AWAY_LONG: Final = 0.12
# The traveller turns to show more of itself while it waits, and back before it goes.
WAIT_TURNS: Final = ((0.295, "three_quarter_front"), (0.815, "side"))
_REAR_NEAR: Final = 1.2  # seen from close behind it stands this much taller
_REAR_FAR: Final = 1.5  # and is this many times smaller when the scene ends, still clear
_OBSTACLE_WIDE: Final = 210
_CROSSER_WIDE: Final = 380
# Words of the stop scene that say the thing in the way walks over the road and leaves by itself.
_CROSSES: Final = re.compile(r"\b(cross(es|ing)?|walk(s|ing)? (across|over))\b", re.IGNORECASE)
_REAR_LANE: Final = 175.0  # right of the centre line as it drives away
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


class RideStory(ToldStory):
    """One scene of a vehicle's journey."""

    def __init__(
        self, traveller: Traveller, plates: Mapping[str, Image.Image], *, words: str = "",
        puddle: bool = False, told: Mapping[int, str] | None = None, index: int, **scene: Any,
    ) -> None:
        super().__init__(traveller, plates, words=words, told=told, index=index, **scene)
        self.puddle = puddle  # the script lays water in the way, not a branch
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

    def _scene(self, share: float, ms: float, t: float) -> Image.Image:
        return {
            INTRO: self._cruise, HELLO: self._hello, STOP: self._stop, BRIDGE: self._bridge,
            CRUISE: self._cruise, SUNSET: self._sunset,
        }[self.role](share, ms, t)

    def _make_world(self, key: str) -> Any:
        """The place this scene rolls through."""

        return _world(key, self.plates, self.roles)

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

    def _dust(self, frame: Image.Image, x: float, ground: float, t: float, speed: float) -> None:
        strength = min(max((speed - 60) / 240, 0.0), 1.0)
        for i in range(6):
            u = (t * 2.2 + i / 6) % 1
            glow(frame, x + self.traveller.width / 2 + 8 + u * 130, ground - 8 - u * 26,
                 5 + 10 * u, 4 + 8 * u, (214, 204, 186), 0.6 * (1 - u) * strength, 3)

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
        lamps = getattr(self.traveller, "lamps", True)
        if view != "side" and brake > 0 and lamps:  # its red light still shows at the back corner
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
        wide = _CROSSER_WIDE if self.walkers_seen else _OBSTACLE_WIDE
        puddle = prop_picture("puddle", round(wide / 2.6)) if self.puddle else None
        if puddle is not None and not self.walkers_seen:
            return puddle
        painted = self.plates.get("obstacle")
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
            self.world.over(place, s)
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
    # Never quite opaque: a flat sheet of colour for a moment would read as a blank frame.
    alpha = np.clip(core ** 1.5 * 1.2 * k + k ** 4, 0, _FLARE_PEAK)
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
