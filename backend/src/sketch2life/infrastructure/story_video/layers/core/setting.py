"""One scene's surroundings, made ready to draw: the picture behind (its view and light) and the
things of the story with the places they stand (FEAT-099 Rev 9).

The ground line stays where it is in every view, so feet and shadows agree with the picture.
"""

from __future__ import annotations

import math
import random
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import Any, Final

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageOps, ImageStat

from sketch2life.domain.layer_stage import Stage, things_named
from sketch2life.infrastructure.story_video.layers.core import world_scale
from sketch2life.infrastructure.story_video.layers.core.backdrop import (
    Backdrop,
    Picture,
    _crayon_texture,
    _textured,
    backdrop_for,
    drawn_backdrop,
    painted_backdrop,
)
from sketch2life.infrastructure.story_video.layers.core.day_sky import (
    SUN_ROOM,
    Sun,
    sun_alive,
    sun_spin,
)
from sketch2life.infrastructure.story_video.layers.core.doorway import Doorway, kind_of
from sketch2life.infrastructure.story_video.layers.core.painted import PaintedProp, ScenePictures
from sketch2life.infrastructure.story_video.layers.core.picture_library import current_subject
from sketch2life.infrastructure.story_video.layers.core.things import (
    HANGING,
    PROP_PLACE,
    perch_picture,
    prop_code,
    thing_picture,
)
from sketch2life.infrastructure.story_video.layers.core.water import (
    UNDER_WATER,
    _water_band,
    _water_span,
)
from sketch2life.infrastructure.story_video.layers.core.water_world import SwimWay, WaterWorld
from sketch2life.infrastructure.story_video.layers.core.woodwork import pot_on_table

VIEW_SIZE: Final = {"wide": 0.62, "medium": 1.0, "close": 1.35}  # of the subject's usual size
_ZOOM: Final = {"wide": 1.0, "medium": 1.18, "close": 1.7}  # into the picture behind
_TRAVEL_ZOOM: Final = 1.18  # room to move the picture along while crossing
_PLANT_PAINTED_INSET: Final = 0.02  # keep the paper margins outside the camera
_PAINTED_INSET: Final = 0.015  # the same for any painted place: its pale paper edge is not shown
_SOFT: Final = 3.0  # blur behind a close subject, at 720 lines
_LOOKS: Final = (0.38, 0.62, 0.5)  # which part of the picture a scene shows
_PAN: Final = (0.3, 0.7)
# A night picture exists for open ground; other places are darkened.
_NIGHT_PICTURE_FOR: Final = ("meadow",)
_GRADE: Final = {"evening": ((255, 128, 60), 0.26, 0.92), "night": ((22, 32, 86), 0.5, 0.74)}
_HEIGHT: Final = {  # of the frame, in a medium view
    "flower": 0.27, "hive": 0.38, "branch": 0.26, "tree": 0.6, "nest": 0.17, "house": 0.42,
    "rock": 0.16, "bush": 0.24,
}
# FEAT-118: the camera comes this near to the subject in a scene that teaches no part, so a
# story's scenes are framed differently also when they share one place.
CAMERA: Final = {"wide": 1.0, "medium": 1.12, "close": 1.32}
_THING_VIEW: Final = {"wide": 0.85, "medium": 1.0, "close": 1.2}
_SIDES: Final = (0.82, 0.16)  # the first thing ahead of the subject, a second one behind
_HUNG_AT: Final = 0.30
# FEAT-101: where painted props stand, and how tall they are in a medium view.
_PROP_HEIGHT: Final = {"small": 0.18, "medium": 0.30, "large": 0.45}
_PROP_AT: Final = {"left": 0.16, "right": 0.82, "middle": 0.68}
_PAINTED_GROUND: Final = 0.79
# ...but where a plate's ground is a line the wheels run on, they stand on it: the near rail's top.
_PAINTED_GROUNDS: Final = {"railway": 0.8}
# Where a thing lies on the bed of the water a plate shows: lower than the swimmer's own ground.
_WATER_BEDS: Final = {"lake_bottom": 0.9}
# An approved prop code has its own height (``PROP_PLACE``), the same in every scene.
_SKY_AT: Final = 0.07  # the top of a thing of the sky, as a share of the frame's height
_OBSTACLE_SUBJECT_AT: Final = 0.45  # where the subject stands beside a lying thing
_OBSTACLE_GAP: Final = 0.02  # of the frame, between a painted lying thing and the subject
_MET_CLOUD_WIDE: Final = 0.4  # of the frame: a cloud the flyer meets on its way
_FLYER_AT: Final = 0.45  # of the frame's height: the level a flyer crosses the sky at
_VERGE: Final = 0.08  # of the frame: from the feet line back to the far edge of a road
_OBSTACLE_TALLEST: Final = 0.2  # of the frame: a lying thing grown to span the way
_LYING_ABOVE: Final = 0.8  # how much of a thing lying on the ground is above the feet line
_STAYING: Final = ("stay", "wag", "bob", "wave")  # the subject keeps its place
_LANDING_TALL: Final = 0.48  # what a flyer lands on: far larger than anything painted behind
_GOAL_TALL: Final = 0.42  # what the subject goes to: large enough to be read as the thing named
_LANDING_AT: Final = 0.72  # with room for the open wings over it
_LANDING_FOOT: Final = 0.05  # it stands this far in front of the ground line
# A thing set down at the feet of whoever fills it (a cook's basket): small, on the ground just
# ahead of where the subject stands, whatever else the scene shows.
# (where across the frame, how tall of it). A pot on its stove stands under the cook's ladle.
_SET_DOWN: Final = {"basket": (0.5, 0.17), "cooking_pot": (0.5, 0.236),
                    "pupils": (0.77, 0.31)}  # a class, before its teacher and clear of her table
_BESIDE_AT: Final = 0.70  # where a standing prop is while the subject stays: close beside it
# Of the frame: the room kept between the thing the subject comes to and the picture's edge, so
# it is seen whole and the subject stops beside it inside the picture.
_EDGE_ROOM: Final = 0.12
_VIEW_ROOM: Final = 0.02  # of the frame: never nearer the edge than this, whatever the pan
_SWIM_EDGE: Final = 0.025  # of the frame: how near the edge the thing a swimmer swims to stands
# What a walker goes round stands nearer the middle, with room for the walker before it and
# beyond it, and a little in front of the ground line: the walker passes behind it.
_ROUND_AT: Final = 0.58
_ROUND_FOOT: Final = 0.03
# No drawn thing stands in on a painting: a movement to a missing prop becomes one needing none.
_WITHOUT_GOAL: Final = {"go_to": "cross", "land_on": "enter"}
_UNDER_WEED: Final = 0.42  # of the frame: how tall a weed told of stands on the bed
_NO_STRIP: Final = ("water", "sky", "open_water")  # nothing grows in front of the feet there


@dataclass(frozen=True)
class Placed:
    name: str
    picture: Image.Image  # RGBA
    corner: tuple[int, int]
    anchored: bool = False
    front: bool = False  # what a flyer lands on, standing before the picture
    over: bool = False  # it is drawn over the subject, which passes behind it
    origin: PaintedProp | None = None  # a home's or a food's own picture, to place it anew
    doorway: Doorway | None = None  # where a home is entered, in the frame
    # A helping of food: (when in ms, how much is left from then), the first one at the start.
    eaten: tuple[tuple[float, float], ...] | None = None
    # It comes out from under what hid it: (from, to) in ms on the scene's clock and how far it
    # was from where it ends (pixels across, down) when it began to move.
    emerges: tuple[float, float, int, int] | None = None
    carried: bool = False  # the subject carries it (at its mouth), not lying on the ground
    picked: bool = False  # it is carried from when the subject's mouth reaches it
    hung: bool = False  # it stands on no ground (a fire at a window): no shadow under it
    # In the sky or served: it comes into view after a cut (from, to in ms) and goes out of view
    # before one, instead of being there and gone at a stroke.
    comes: tuple[int, int] | None = None
    goes: tuple[int, int] | None = None
    # A cloud drifts by its own width: the part of that way this scene shows, when the scenes of
    # one view share it.
    drift: tuple[float, float] = (0.0, 1.0)
    kept_clear: bool = False  # what the story comes to: kept _EDGE_ROOM off the edge all scene


def seen_through(picture: Image.Image, thing: Placed, ms: float) -> Image.Image:
    """``picture`` of ``thing`` as far as it has come into view, or has not yet gone out of it."""

    share = 1.0
    if thing.comes is not None:
        share = (ms - thing.comes[0]) / max(thing.comes[1] - thing.comes[0], 1)
    if thing.goes is not None:
        share = min(share, (thing.goes[1] - ms) / max(thing.goes[1] - thing.goes[0], 1))
    share = min(max(share, 0.0), 1.0)
    if share >= 1.0:
        return picture
    faded = picture.copy()
    faded.putalpha(picture.getchannel("A").point(lambda value: round(value * share)))
    return faded


@dataclass
class Setting:
    stage: Stage
    backdrop: Backdrop
    size: tuple[int, int]
    zoom: float
    pan: tuple[float, float]  # the middle of the shown part, at the start and the end
    blur: float
    subject_size: float
    mirrored: bool  # the subject looks left, so the story runs to the left
    things: tuple[Placed, ...] = ()
    goal: tuple[float, float] | None = None  # shares of the frame, for a subject looking right
    perch: tuple[float, float] | None = None  # screen coordinates as shares, after mirroring
    painted: bool = False  # the picture behind was painted for this scene
    duration_ms: int = 0  # how long the scene lasts, when it is told in clauses
    rain: bool = False
    rain_begins: bool = False  # it was dry in the scene before: the rain grows from the first drops
    rain_ends: int | None = None  # it rained before and stops here: when (ms) its last words begin
    blown: tuple[int, int] | None = None  # the wind takes the cloud out of the picture: from, to
    # When the words say the subject travels: from, to (ms on the scene's clock) and the pace.
    travel: tuple[tuple[int, int, str], ...] = ()
    # A swimmer's way to one thing told over several scenes that follow each other: which part
    # of the way this scene shows, and of how many (1 of 1: the whole way).
    leg: tuple[int, int] = (1, 1)
    # A swimmer that the scene before sent to a thing and that this scene does not send anywhere
    # else keeps its place beside that thing (its name) until the words name another.
    beside: str | None = None
    # Scenes in one stretch of water: the way the swimmer goes over its bed in this one.
    swim: SwimWay | None = None

    near: Image.Image | None = None  # what stands before the subject, at the foot of the frame
    near_way: int = 0  # which of the ways of standing it there
    plate: str = ""  # the place code of the picture behind it, whatever place the stage names
    rides_in: bool = False  # a pedalled vehicle still rolling at the cut into this scene
    # ... that comes from a ride at its speed, still has it at the cut, and rides on after that.
    ridden: tuple[bool, bool, bool] = (False, False, False)

    # When the words say what it does where it stands (lies down, listens, calls): ``gestures``.
    gestures: tuple[tuple[int, int, str], ...] = ()
    # When the subject is heard to call: from and to (ms on the scene's clock), mouth open.
    sounds: tuple[tuple[int, int], ...] = ()
    # How far the whole picture is enlarged around the subject once the scene has begun (1: not).
    camera: float = 1.0
    # Things the story sends the subject round in one of its scenes: in every scene that shows
    # such a thing it is in the way, and the walker passes behind it.
    in_the_way: frozenset[str] = frozenset()
    horizontal_inset: float = 0.0
    _kept: dict[str, Image.Image] = field(default_factory=dict, repr=False)
    _front: tuple[Image.Image, tuple[int, int]] | None = field(
        default=None, init=False, repr=False, compare=False
    )

    def _window(self, progress: float) -> tuple[float, float, float, float]:
        width, height = self.size
        start, end = self.pan
        middle = start + (end - start) * min(max(progress, 0.0), 1.0)
        inset = self.horizontal_inset
        left = min(max(middle - 0.5 / self.zoom, inset), 1.0 - 1.0 / self.zoom - inset)
        ground = self.backdrop.ground_y
        top = ground - ground / self.zoom  # the ground line does not move
        return (
            left * width, top * height,
            (left + 1 / self.zoom) * width, (top + 1 / self.zoom) * height,
        )

    def _viewed(self, picture: Image.Image, progress: float) -> Image.Image:
        if self.zoom <= 1.0001:
            return picture
        return picture.resize(self.size, Image.Resampling.BILINEAR, box=self._window(progress))

    def behind(self, seconds: float, progress: float, look: float = 0.0) -> Image.Image:
        """The picture behind the subject at one instant (a new image each time); ``look`` is
        how far to the right of its middle the camera stands, which a place with depths shows.
        """

        # What this view leaves out over its top: the sun stands under it, whole.
        lit = self._sunlit()
        if lit is not None:
            lit.cut_above = self._window(progress)[1] if self.zoom > 1.0001 else 0.0
        if self.swim is not None:
            return self._afloat(seconds, self.swim.along(progress))
        still = not self.backdrop.moves or self.blur > 0
        if still:
            plate = self._kept.get("plate")
            if plate is None:
                plate = self._kept["plate"] = self.backdrop.at(0.0)
        elif getattr(self.backdrop, "tracks", False):
            # A place in layers: the scene's own view over it is a camera's way too, so what
            # is far goes less of that way than the ground does.
            left, _top, right, _bottom = self._window(progress)
            own = (left + right - self.size[0]) / 2 if self.zoom > 1.0001 else 0.0
            plate = self.backdrop.at(seconds, look + own)  # type: ignore[call-arg]
        elif look and getattr(self.backdrop, "deep", False):
            plate = self.backdrop.at(seconds, look)  # type: ignore[call-arg]
        else:
            plate = self.backdrop.at(seconds)
        fixed = still and self.pan[0] == self.pan[1]
        if fixed and "behind" in self._kept:
            return self._kept["behind"].copy()
        picture = self._viewed(plate, progress)
        if self.blur > 0:
            picture = picture.filter(ImageFilter.GaussianBlur(self.blur))
        if fixed:
            self._kept["behind"] = picture
        return picture.copy() if fixed or picture is plate and still else picture

    def _sunlit(self) -> Any:
        """What draws the sun of this place: its sky read by hour, or its layers."""

        day = getattr(self.backdrop, "day", None)
        return day if day is not None else getattr(self.backdrop, "laid", None)

    def sun_seen(self, progress: float) -> tuple[float, float, float] | None:
        """The sun as this view shows it: its middle and its radius, in the frame's pixels."""

        lit = self._sunlit()
        sun: Sun | None = None
        if lit is not None:
            sun = getattr(lit, "sun", None) or getattr(lit, "_sun", None)
        if sun is None or sun.low or self.swim is not None:
            return None
        cut = self._window(progress)[1] if self.zoom > 1.0001 else 0.0
        left, top = (self._window(progress)[:2] if self.zoom > 1.0001 else (0.0, 0.0))
        zoom = max(self.zoom, 1.0)
        down = max(sun.y, cut + SUN_ROOM * sun.radius)
        return (sun.x - left) * zoom, (down - top) * zoom, sun.radius * zoom

    def _afloat(self, seconds: float, gone: float) -> Image.Image:
        """The water scene ``gone`` along its way: it ripples, and a sun in its sky turns."""

        world = self.water_world()
        sun: Sun | None = self._kept.get("water_sun")  # type: ignore[assignment]
        shore: int | None = self._kept.get("water_shore")  # type: ignore[assignment]
        picture = world.behind(gone, seconds, shore)
        if sun is not None:
            at = (sun.x - world.start(round(sun.y), gone, seconds), sun.y)
            picture = sun_spin(picture, at, sun.radius, seconds)
            picture = sun_alive(picture, sun, seconds, 1.0, at)
        return picture

    def water_world(self) -> WaterWorld:
        world: WaterWorld | None = self._kept.get("water_world")  # type: ignore[assignment]
        if world is None:
            assert self.swim is not None
            # Every scene of the stretch shows the same part of the plate: no jump at a cut.
            still = replace(self, pan=(0.5, 0.5))
            day = getattr(self.backdrop, "day", None)
            if day is not None:
                day.cut_above = still._window(0.5)[1] if still.zoom > 1.0001 else 0.0
            world = WaterWorld(still._viewed(self.backdrop.at(0.0), 0.5), self.swim)
            left, top = (still._window(0.5)[:2] if still.zoom > 1.0001 else (0.0, 0.0))
            zoom = max(still.zoom, 1.0)
            sun = None if day is None else day.sun
            if sun is not None and not sun.low:
                stands = max(sun.y, day.cut_above + SUN_ROOM * sun.radius)
                self._kept["water_sun"] = replace(  # type: ignore[assignment]
                    sun, x=(sun.x - left) * zoom, y=(stands - top) * zoom,
                    radius=sun.radius * zoom)
            water = getattr(self.backdrop, "water", None)
            if water is not None:
                wet = np.flatnonzero((np.asarray(water) > 127).mean(axis=1) > 0.5)
                if wet.size:
                    self._kept["water_shore"] = round(  # type: ignore[assignment]
                        (float(wet[0]) - top) * zoom)
            self._kept["water_world"] = world  # type: ignore[assignment]
        return world

    def front(self, progress: float) -> tuple[Image.Image, tuple[int, int]] | None:
        """The visible rows of foreground, resized with the same view as the scenery."""
        picture = self.backdrop.front
        if picture is None or self.stage.view == "close":
            return None
        fixed = self.pan[0] == self.pan[1] or self.zoom <= 1.0001
        if fixed and self._front is not None:
            return self._front
        if self.zoom > 1.0001:
            source = self._kept.get("front_source")
            if source is None:
                source = self._kept["front_source"] = picture.convert("RGBa")
            picture = self._viewed(source, progress)
        bounds = picture.getbbox()
        if bounds is None:
            return None
        # Pillow also resizes in premultiplied alpha for RGBA. Convert only the visible strip back.
        result = picture.crop(bounds).convert("RGBA"), (bounds[0], bounds[1])
        if fixed:
            self._front = result
        return result

    def shift(self, progress: float) -> int:
        """How far, in pixels, the things have moved with the picture behind them."""

        if self.swim is not None:
            return round(self.swim.way * self.swim.along(progress))
        return round((self._window(0.0)[0] - self._window(progress)[0]) * self.zoom)

    def gone_round(self) -> Placed | None:
        """The thing the subject goes round in this scene: it passes behind it and comes out at
        its far side.
        """

        if self.stage.action != "go_to":
            return None
        return next((t for t in self.things if t.over and t.name == self.stage.goal), None)


def graded(picture: Image.Image, light: str) -> Image.Image:
    """A picture painted by day, in the light of another time of day."""

    return _warm(picture) if light == "evening" else _graded(picture, light)


def evening_sky(picture: Image.Image) -> Image.Image:
    """A whole place painted by day as it is toward evening: warm light, a glow in the sky and
    the sun low and orange.
    """

    return _warm(_low_sun(picture.convert("RGB")), sky=True)


def _warm(picture: Image.Image, *, sky: bool = False) -> Image.Image:
    """Evening light that keeps the colours: less blue and green, not a wash of one colour."""

    shown = picture.convert("RGBA")
    alpha = shown.getchannel("A")
    red, green, blue = shown.convert("RGB").split()
    flat = Image.merge("RGB", (
        red, green.point(lambda value: round(value * .93)),
        blue.point(lambda value: round(value * .78)),
    ))
    if sky:
        # High up the sky stays cool; toward the horizon it glows orange.
        height = flat.height
        low = max(2, round(height * .36))
        cool = Image.new("L", (1, height), 255)
        warm = Image.new("L", (1, height), 0)
        for row in range(low):
            share = row / low
            cool.putpixel((0, row), round(255 * (.35 + .65 * share)))
            warm.putpixel((0, row), round(120 * share ** 1.5))
        for row in range(low, min(height, round(low * 1.5))):
            warm.putpixel((0, row), round(120 * (1 - (row - low) / (low * .5)) ** 2))
        flat = Image.composite(flat, shown.convert("RGB"), cool.resize(flat.size))
        glow = Image.new("RGB", flat.size, (255, 150, 84))
        flat = Image.composite(glow, flat, warm.resize(flat.size))
    result = flat.convert("RGBA")
    result.putalpha(alpha)
    return result


def _low_sun(picture: Image.Image) -> Image.Image:
    """The picture with its sun lower and orange; unchanged when no sun is found for certain.

    A sun is one round, bright yellow patch alone in the upper quarter. The sky beside it, turned
    round, is laid over where it was.
    """

    width, height = picture.size
    upper = picture.crop((0, 0, width, round(height * .25)))
    hue, strength, value = upper.convert("HSV").split()
    yellow = ImageChops.multiply(
        ImageChops.multiply(
            hue.point(lambda v: 255 if 20 <= v <= 50 else 0),
            strength.point(lambda v: 255 if v > 60 else 0),
        ),
        value.point(lambda v: 255 if v > 190 else 0),
    )
    grain = max(7, round(height * .03)) | 1  # flowers and fence posts are smaller than a sun
    core = yellow.filter(ImageFilter.MinFilter(grain)).filter(ImageFilter.MaxFilter(grain))
    box = core.getbbox()
    if box is None:
        return picture
    wide, tall = box[2] - box[0], box[3] - box[1]
    filled = sum(core.crop(box).histogram()[255:]) / (wide * tall)
    if not (.03 * height <= tall <= .22 * height and .7 <= wide / tall <= 1.45 and filled > .55):
        return picture
    pad = round(max(wide, tall) * .3)
    area = (max(0, box[0] - pad), max(0, box[1] - pad),
            min(width, box[2] + pad), min(upper.height, box[3] + pad))
    across, down = area[2] - area[0], area[3] - area[1]
    beside = area[0] - across if area[0] - across >= 0 else area[2]
    if beside + across > width:
        return picture
    soft = Image.new("L", (across, down), 0)
    ImageDraw.Draw(soft).ellipse((2, 2, across - 3, down - 3), fill=255)
    soft = soft.filter(ImageFilter.GaussianBlur(max(1, pad / 3)))
    sky = picture.crop((beside, area[1], beside + across, area[3]))
    red, green, blue = picture.crop(area).split()
    sun = Image.merge("RGB", (
        red, green.point(lambda v: round(v * .72)), blue.point(lambda v: round(v * .45)),
    ))
    result = picture.copy()
    result.paste(sky.transpose(Image.Transpose.FLIP_LEFT_RIGHT), area[:2], soft)
    lower = max(0, min(round(height * .16), round(height * .31) - area[3]))
    disc = yellow.crop(area).filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(2))
    result.paste(sun, (area[0], area[1] + lower), ImageChops.multiply(disc, soft))
    return result


GRADED_LIGHTS: Final = ("evening", "night")


def _graded(picture: Image.Image, light: str) -> Image.Image:
    colour, share, brightness = _GRADE[light]
    shown = picture.convert("RGBA")
    alpha = shown.getchannel("A")
    flat = shown.convert("RGB")
    flat = Image.blend(flat, Image.new("RGB", flat.size, colour), share)
    result = ImageEnhance.Brightness(flat).enhance(brightness).convert("RGBA")
    result.putalpha(alpha)
    return result


def _lit(backdrop: Backdrop, light: str) -> Backdrop:
    layers = tuple(
        type(layer)(_graded(layer.image, light), layer.drift, layer.period)
        for layer in backdrop.layers
    )
    front = None if backdrop.front is None else _graded(backdrop.front, light)
    return Backdrop(backdrop.place, backdrop.ground_y, backdrop.size, layers, front)


_TOY_WORDS: Final = ("ball", "b\u00f3ng", "toy", "\u0111\u1ed3 ch\u01a1i", "yarn", "kite")
_TOY_SCALE: Final = 1.5  # a thing the story looks for is seen at a glance
_TOY_TALLEST: Final = 0.2
_TOY_SHORTEST: Final = 0.13  # of the picture's height: a ball smaller than this is lost in grass
_TOY_AT: Final = 0.74  # across the picture, before mirroring: well inside it, not at its edge
_TOY_LINE: Final = (62, 36, 32)


def is_toy(name: str) -> bool:
    """A small thing to play with: it stands in front, outlined, on a shadow of its own."""

    return any(word in name.casefold() for word in _TOY_WORDS)


def _outlined(picture: Image.Image) -> Image.Image:
    """``picture`` with a dark crayon line round it, so it does not sink into the place."""

    line = max(2, round(picture.height / 32))
    grown = ImageOps.expand(picture, border=line + 1)
    solid = grown.getchannel("A").point(lambda value: 255 if value > 128 else 0)
    edge = solid.filter(ImageFilter.MaxFilter(2 * line + 1))
    grain = random.Random("outline")
    # Pressed harder here and lighter there, as a hand draws: not a speck by speck line.
    coarse = (max(2, edge.width // 7), max(2, edge.height // 7))
    noise = Image.new("L", coarse)
    noise.putdata([grain.randrange(150, 256) for _ in range(coarse[0] * coarse[1])])
    noise = noise.resize(edge.size, Image.Resampling.BICUBIC)
    under = Image.new("RGBA", grown.size, (*_TOY_LINE, 0))
    under.putalpha(ImageChops.multiply(edge, noise))
    under.alpha_composite(grown)
    return under


def _plate_scale(place: str) -> float:
    """How much smaller the subject stands on a plate drawn at a wider scale than its own usual
    one (a dog by the big front gate): its own entry in the world scale table over its usual
    scale. Never larger; 1 when the table has no entry of its own for the plate."""

    subject = current_subject()
    if not place or subject is None:
        return 1.0
    own, usual = world_scale.px_per_metre(subject, place), world_scale.px_per_metre(subject, "")
    if own is None or not usual:
        return 1.0
    return max(0.3, min(1.0, own / usual))


def _world_tall(name: str, place: str, frame_height: int) -> int | None:
    """The height of ``name`` from the one world scale table for the subject shown now on its
    plate of ``place``; ``None`` when the table does not know it (the code height then holds)."""

    found = world_scale.height_px(name, current_subject(), place, frame_height=frame_height)
    return None if found is None else max(8, round(found))


def _standing(
    props: Sequence[PaintedProp], stage: Stage, size: tuple[int, int], ground: float,
    mirrored: bool, subject_width: int = 0, landing: frozenset[str] = frozenset(),
    round_goal: bool = False, rolls: bool = False, swims: bool = False, plate: str = "",
) -> tuple[tuple[Placed, ...], tuple[float, float] | None]:
    """Painted props on the ground, each at a side of its own, and what the story goes to.
    ``plate``: the library place code of the picture behind them (its ground scale)."""

    width, height = size
    placed: list[Placed] = []
    targets: dict[str, tuple[float, float]] = {}
    free = ["right", "left", "middle"]
    # An explicit destination is placed first so the subject heads toward that prop.
    def is_goal(prop: PaintedProp) -> bool:
        return prop.name == stage.goal or (
            stage.goal == "branch" and "branch" in prop.name.casefold()
        )

    ordered = sorted(props, key=lambda prop: not is_goal(prop))
    for index, prop in enumerate(ordered[: len(free)]):
        side = "right" if index == 0 else (prop.side if prop.side in free else free[0])
        free.remove(side)
        code = prop_code(prop.name)
        share, where = (_PROP_HEIGHT[prop.size], "stand") if code is None else PROP_PLACE[code]
        # An approved prop has one world height: the size a scene asks for and the shot do not
        # change it (the camera zoom is applied to the whole picture, not to the prop).
        if code is None:
            tall = max(8, round(height * share * _THING_VIEW[stage.view]))
        else:
            tall = max(8, round(height * share))
        world = _world_tall(code or prop.name, plate or stage.place or "", height)
        tall = world or tall
        # Alike in every scene that shows it, not only the one the flyer lands in.
        # A bush keeps its own size: the one bloom a flyer lands on is what comes forward.
        named = {prop.name, *things_named(prop.name)}
        front = where == "stand" and "bush" not in named and bool(landing & named)
        art = prop.picture
        # The thing itself, not the faint paper or the specks a cut leaves round it: opening
        # drops those, which would otherwise set its size and its foot.
        solid = art.getchannel("A").point(lambda value: 255 if value > 128 else 0)
        box = solid.filter(ImageFilter.MinFilter(5)).filter(ImageFilter.MaxFilter(5)).getbbox()
        if front:
            tall = max(tall, round(height * _LANDING_TALL))
            art = art.crop(box) if box else art
        elif box and box[3] - box[1] < 0.75 * art.height:
            # A wide margin would make the thing far smaller than asked; thin ends stay in.
            art = art.crop((
                max(0, box[0] - 8), max(0, box[1] - 8),
                min(art.width, box[2] + 8), min(art.height, box[3] + 8),
            ))
        if (where == "stand" and stage.action == "go_to" and is_goal(prop) and share >= .25
                and code != "white_pebble" and world is None):  # a pebble keeps one size
            # A large thing the story goes to (a bush, a tree) is shown large; a pebble stays one.
            tall = max(tall, round(height * _GOAL_TALL))
        if code == "puddle":
            tall = max(tall, round(height * 0.13))
        toy = where in ("stand", "line") and is_toy(prop.name)
        if toy and world is None:  # a toy of the world table keeps its one world size
            tall = max(tall, min(max(round(tall * _TOY_SCALE), round(height * _TOY_SHORTEST)),
                                 round(height * _TOY_TALLEST)))
        if prop.name in _SET_DOWN:
            tall = max(8, round(height * _SET_DOWN[prop.name][1]))
        wide = max(1, round(art.width * tall / art.height))
        obstacle = code in ("puddle", "fallen_leaves", "dry_branch")
        # In the sky the subject flies through, a cloud of the story is met on its way: large,
        # at its height, ahead of it. Elsewhere a cloud stays a small thing of the sky.
        met = code == "cloud" and where == "sky" and stage.place == "sky"
        if met:
            tall = max(8, round(tall * width * _MET_CLOUD_WIDE / wide))
            wide = round(width * _MET_CLOUD_WIDE)
        if code == "cloud" and wide > width * 0.28 and not met:
            tall = max(8, round(tall * width * 0.28 / wide))
            wide = round(width * 0.28)
        if wide > width * 0.4 and not obstacle:
            tall, wide = max(8, round(tall * width * 0.4 / wide)), round(width * 0.4)
        if obstacle:
            alpha = art.getchannel("A").getbbox()
            visible_width = alpha[2] - alpha[0] if alpha else art.width
            reach = math.ceil(subject_width * art.width / visible_width)
            # Beside the subject it fits the room ahead of it, never under it.
            room = round(width * (1 - _OBSTACLE_SUBJECT_AT - _OBSTACLE_GAP) - subject_width / 2)
            beside = stage.action != "cross" and room > 8
            if prop.painted:
                # A painted thing spans what is to be blocked with its own proportions.
                if reach > wide:
                    tall = min(round(tall * reach / wide), round(height * _OBSTACLE_TALLEST))
                    wide = round(art.width * tall / art.height)
                if beside and wide > room:
                    tall, wide = max(8, round(tall * room / wide)), room
            else:
                wide = max(wide, reach)
                if beside and rolls:  # a thing on wheels stops beside it, never on it
                    wide = min(wide, room)
        picture = art.resize((wide, tall), Image.Resampling.LANCZOS)
        if code is not None and not prop.painted:  # a painting keeps its own colour
            texture = _crayon_texture(picture.size, f"placed/{code}", horizontal=False)
            picture = _textured(picture, texture)
        if toy or (obstacle and prop.painted):  # pale on pale: seen as a thing, not as road
            picture = _outlined(picture)
            wide, tall = picture.size
        if stage.light != "day":
            picture = _graded(picture, stage.light)
        if where == "sky" and code in ("cloud", "rainbow"):
            picture.putalpha(picture.getchannel("A").point(lambda value: round(value * .88)))
        across = 0.72 if stage.action == "play" and prop.name == stage.goal else _PROP_AT[side]
        if (code is not None and where == "stand" and index == 0 and stage.action in _STAYING
                and not toy):
            across = _BESIDE_AT  # the subject does not go to it: it is already beside it
        if toy and not (stage.action == "play" and prop.name == stage.goal):
            across = min(max(across, 1 - _TOY_AT), _TOY_AT)
        if code == "cloud":
            across = 0.55
        elif where == "sky" and stage.place == "sky":
            # In the sky a flyer goes through, what is seen there stands behind it, not on its way.
            across = _PROP_AT["left"]  # laid out facing right; a mirrored scene turns it round
        if met:
            across = (1 - wide / (2 * width) - _OBSTACLE_GAP if stage.action == "go_to"
                      else 0.5 + (subject_width + wide) / (2 * width) + _OBSTACLE_GAP)
        if obstacle:
            across = 0.5 if stage.action == "cross" else _OBSTACLE_SUBJECT_AT + (
                subject_width + wide) / (2 * width) + (_OBSTACLE_GAP if prop.painted else 0.0)
        elif code == "seaweed" and stage.action == "go_to" and not is_goal(prop):
            across = 0.53
        if prop.name in _SET_DOWN:
            across = _SET_DOWN[prop.name][0]
        bounds = picture.getchannel("A").getbbox() or (0, 0, wide, tall)
        is_ball = any(word in prop.name.casefold() for word in ("ball", "b\u00f3ng"))
        on_line = is_ball or (stage.action == "play" and prop.name == stage.goal)
        if front:
            across = _LANDING_AT
        if stage.action == "land_on" and stage.goal == "branch" and is_goal(prop):
            top = round(height * .49 - tall / 2)
        elif met:
            top = round(height * _FLYER_AT - tall / 2)
        elif where == "sky":
            top = round(height * _SKY_AT)
        elif where == "hang":
            top = round(height * _HUNG_AT - tall / 2)
        elif where == "lie":
            # Flat on the ground and seen from a little above: it reaches just under the feet.
            top = round(height * ground - _LYING_ABOVE * tall)
        else:
            top = (
                round(height * ground) - bounds[3] if on_line
                else round(height * (ground + 0.012)) - tall
            )
        if front:
            top = round(height * (ground + _LANDING_FOOT)) - bounds[3]
        elif toy:
            top = round(height * (ground + 0.012)) - bounds[3]  # on the ground, in front
        elif where == "stand" and stage.place == "road" and not is_goal(prop):
            top -= round(height * _VERGE)  # it grows beside the road, not on the way
        over = (round_goal and where == "stand" and stage.action == "go_to" and is_goal(prop)
                and not toy and not front)
        # A thing lying on the way that the words send the walker round is gone round too: it
        # lies where it lay, and the walker passes behind it and goes on.
        passed = (round_goal and where == "lie" and stage.action == "go_to" and is_goal(prop)
                  and not toy and not front)
        if over:
            across = _ROUND_AT
            top = round(height * (ground + _ROUND_FOOT)) - bounds[3]
        if (index == 0 and where == "stand" and code is not None and not toy and not front
                and not over and not met and not obstacle and code not in ("cloud", "pupils")):
            # The first thing (what the story comes to) stands clear of the edge (see also
            # ``kept_in_view``, which holds it there while the picture moves).
            across = min(across, 1 - _EDGE_ROOM - wide / (2 * width))
            if swims and stage.action in ("go_to", "cross"):
                # A swimmer is long and swims to the thing across the picture: the thing stands
                # at the far edge, so that there is water between them to swim through.
                across = 1 - _SWIM_EDGE - wide / (2 * width)
        left = min(max(round(width * across - wide / 2), 0), width - wide)
        if mirrored:
            picture = ImageOps.mirror(picture)
            left = width - left - wide
        if code == "pupils":  # drawn looking right, as she does: they look at their teacher
            picture = ImageOps.mirror(picture)
        clear = (index == 0 and where == "stand" and code is not None and not toy and not front
                 and not over and not met and not obstacle and code != "cloud")
        placed.append(Placed(
            prop.name, picture, (left, top), front=front or toy, over=over or passed,
            origin=prop if kind_of(prop.name) is not None else None, kept_clear=clear,
        ))
        targets[side] = (across, (top + 0.2 * tall) / height)
    goal = next((targets[side] for side in ("right", "middle", "left") if side in targets), None)
    return tuple(placed), goal if stage.goal is not None else None


def _on_table(pot: Placed) -> list[Placed]:
    """A cook's pot on a small table: the ladle dips in between its far rim and its front."""

    made = pot_on_table(pot.picture)
    if made is None:
        return [pot]
    whole, before, (across, down) = made
    corner = (pot.corner[0] - across, pot.corner[1] - down)
    return [replace(pot, picture=whole, corner=corner),
            replace(pot, picture=before, corner=corner, over=True, origin=None)]


def kept_in_view(setting: Setting) -> Setting:
    """What the story comes to is never cut by the edge (_VIEW_ROOM inside it) for the whole
    scene, also while the picture behind it moves (a pan carries the things with it). The layout
    keeps it _EDGE_ROOM inside; a long pan may take it nearer the edge, not out of the picture."""

    width = setting.size[0]
    moves = [setting.shift(step / 8) for step in range(9)]
    low, high = min(moves), max(moves)
    room = round(width * _VIEW_ROOM)
    things = []
    for thing in setting.things:
        if thing.kept_clear and not thing.anchored:
            wide = thing.picture.width
            least, most = room - low, width - room - wide - high
            x = thing.corner[0]
            x = round((least + most) / 2) if least > most else min(max(x, least), most)
            thing = replace(thing, corner=(x, thing.corner[1]))
        things.append(thing)
    return replace(setting, things=tuple(things))


def _perch_site(placed: Sequence[Placed], size: tuple[int, int]) -> tuple[float, float] | None:
    branch = next((item for item in placed if "branch" in item.name.casefold()), None)
    if branch is None:
        return None
    alpha = branch.picture.getchannel("A")
    middle = alpha.width // 2
    strip = alpha.crop((max(0, middle - 2), 0, middle + 3, alpha.height)).point(
        [0] * 128 + [255] * 128,
    )
    if branch.anchored:
        # The landing stretch is level and runs across the centre of the drawn branch.
        support = alpha.crop((middle, 0, middle + 1, alpha.height)).point(
            [0] * 128 + [255] * 128
        ).getbbox()
        if support is not None:
            x, y = branch.corner
            return (x + middle) / size[0], (y + support[1]) / size[1]
    hit = strip.getbbox()
    if hit is None:
        return None
    # Find the broad wooden surface in the middle, below any leafy sprig.
    surface = hit[1]
    reach = max(1, alpha.width // 7)
    pixels = branch.picture.load()
    across = range(max(0, middle - reach), min(alpha.width, middle + reach))
    for y in range(surface, alpha.height):
        wood = sum(
            a > 128 and r > g + 12 and g > b + 12
            for r, g, b, a in (pixels[x, y] for x in across)
        )
        if wood >= reach:
            surface = y
            break
    left, top = branch.corner
    width, height = size
    return (left + middle) / width, (top + surface + 2) / height


def _perchable(name: str) -> bool:
    """A branch to perch on; a dry branch lies on the ground and is no perch."""

    return "branch" in name.casefold() and prop_code(name) != "dry_branch"


def laid_out_width(width: int, view: str, rolls: bool) -> int:
    """The subject's width that the things of a scene are laid out for. A subject on wheels is
    drawn at one size in every view, so its own width; the others keep the view's usual size.
    """

    return width if rolls else math.ceil(width * VIEW_SIZE[view])


def setting_for(
    stage: Stage,
    scene_index: int,
    size: tuple[int, int],
    *,
    key: str,
    facing: str | None = None,
    pictures: Mapping[str, Sequence[Picture]] | None = None,
    painted_things: Mapping[str, Image.Image] | None = None,
    painted: ScenePictures | None = None,
    rain: bool = False,
    bird: bool = False,
    aquatic: bool = False,
    floating_leaves: bool = False,
    plant: bool = False,
    subject_width: int = 0,
    landing: frozenset[str] = frozenset(),
    round_goal: bool = False,
    rolls: bool = False,
    swims: bool = False,
    to_scenery: bool = False,
) -> Setting:
    """The surroundings of one scene. ``key`` keeps one video's pictures the same from scene to
    scene; approved paintings (``pictures``, ``painted_things``) take the place of drawn ones.
    What was painted for this scene (``painted``) comes first: its background was painted in the
    scene's light, and its props stand in the place of the drawn things.
    """

    painting = painted is not None and painted.background is not None
    props = () if painted is None else painted.props
    perch = stage.action == "land_on" and stage.goal == "branch"
    anchored_branch = bird and (perch or "branch" in stage.things
                                or any(_perchable(prop.name) for prop in props))
    if anchored_branch:
        props = tuple(prop for prop in props if not _perchable(prop.name))
    if (
        painting and not perch and stage.action in _WITHOUT_GOAL
        and (not props or stage.goal is None)
        # (``to_scenery``: it goes to a thing the painting itself shows, and stops by it)
        and not (to_scenery and stage.action == "go_to")
    ):
        stage = replace(stage, action=_WITHOUT_GOAL[stage.action], goal=None)
    if painting:
        backdrop = painted_backdrop(painted.background,
                                    _PAINTED_GROUNDS.get(
                                        (painted.place if painted else None) or stage.place,
                                        _PAINTED_GROUND), size,
                                    stage.place)
        if stage.place in _NO_STRIP:
            backdrop = replace(backdrop, front=None)
        if aquatic and _water_band(backdrop) is None:
            painting = False
            backdrop = drawn_backdrop(stage.place, size)
            if stage.light != "day":
                backdrop = _lit(backdrop, stage.light)
    else:
        night_picture = stage.light == "night" and stage.place in _NIGHT_PICTURE_FOR
        backdrop = backdrop_for("night" if night_picture else stage.place, size, key, pictures)
        if stage.light != "day" and not night_picture:
            backdrop = _lit(backdrop, stage.light)
    mirrored = facing == "left"
    # A painting enlarged far looks soft, and it is the scene: never blurred away.
    zoom = _ZOOM[stage.view] if not painting else min(_ZOOM[stage.view], _ZOOM["medium"])
    inset = (_PLANT_PAINTED_INSET if plant else _PAINTED_INSET) if painting else 0.0
    if inset:
        zoom = max(zoom, 1.0 / (1.0 - 2 * inset))
    if stage.action == "cross":
        zoom = max(zoom, _TRAVEL_ZOOM)
        pan = _PAN[::-1] if mirrored else _PAN
    else:
        # One library plate is seen from one place in every scene that shows it: a cut between
        # two of them moves no tree and no fence (no ghost of the place in the dissolve).
        look = 0.5 if painting else _LOOKS[scene_index % len(_LOOKS)]
        pan = (look, look)
    width, height = size
    placed: list[Placed] = []
    goal = None
    if props:
        behind = painted.place if painting and painted else ""
        bed = _WATER_BEDS.get(behind, backdrop.ground_y)
        standing, goal = _standing(
            props, stage, size, bed, mirrored, subject_width, landing,
            round_goal, rolls, swims, plate=behind,
        )
        # Water plants grow within the water, not on the shore's ground line.
        if stage.place in ("water", "pond", "beach", "open_water"):
            under = swims and painting and stage.place == "water"
            water = UNDER_WATER if under else _water_band(backdrop)
            if water is not None:
                # The camera zoom keeps the ground fixed, but moves the water edges.
                offset = backdrop.ground_y * (1 - 1 / zoom)
                visible_top = (water[0] - offset) * zoom
                visible_bottom = (water[1] - offset) * zoom
                top = math.ceil(height * max(water[0], visible_top, 0))
                # Rooted near the sea floor, under water, not on the sand line.
                floor = water[1] - .04 * (water[1] - water[0])
                bottom = math.floor(height * min(floor, visible_bottom, 1))
                adjusted = []
                for item in standing:
                    if prop_code(item.name) == "seaweed":
                        available = bottom - top
                        if available < 1:
                            continue
                        picture = item.picture
                        box = picture.getchannel("A").getbbox()
                        if box:
                            picture = picture.crop(box)  # size the plant, not its empty margin
                        target = min(available, round(height * (water[1] - water[0]) * .9))
                        if under:  # one plant on the bed, not a wall from bed to surface
                            target = min(target, round(height * _UNDER_WEED))
                        if target < 1:
                            continue
                        scale = target / picture.height
                        picture = picture.resize(
                            (max(1, round(picture.width * scale)), target),
                            Image.Resampling.LANCZOS,
                        )
                        left = min(max(0, item.corner[0]), width - picture.width)
                        item = replace(item, picture=picture,
                                       corner=(left, bottom - picture.height))
                    elif floating_leaves and item.name in ("fallen_leaves", "green leaves"):
                        level = round((visible_top + visible_bottom) * height / 2)
                        picture = item.picture
                        stretch = max(2, min(picture.height // 3, (bottom - top) // 3))
                        banks = _water_span(backdrop, water)
                        offsets = [
                            min(max(edge - .5 / zoom, inset), 1 - 1 / zoom - inset)
                            for edge in pan
                        ]
                        left = max(0, math.ceil((banks[0] - min(offsets)) * zoom * width))
                        right = min(width, math.floor((banks[1] - max(offsets)) * zoom * width))
                        if right <= left:
                            continue
                        wide = min(picture.width, right - left)
                        picture = picture.resize((wide, stretch), Image.Resampling.LANCZOS)
                        across = min(max(item.corner[0], left), right - wide)
                        item = replace(item, picture=picture, anchored=True,
                                       corner=(across, level - stretch // 2))
                    adjusted.append(item)
                standing = tuple(adjusted)
        placed.extend(standing)
    drawn = () if props or painting else stage.things[: len(_SIDES)]
    if anchored_branch:
        drawn = tuple(name for name in drawn if name != "branch")
        wide = max(8, round(width * .54))
        tall = max(8, round(height * .26 * _THING_VIEW[stage.view]))
        picture = perch_picture(wide, tall)
        if picture is not None:  # no library picture of the branch: reported, none is shown
            if stage.light != "day":
                picture = _graded(picture, stage.light)
            if mirrored:
                picture = ImageOps.mirror(picture)
            top = round(height * (.55 if perch else _HUNG_AT) - tall / 2)
            left = 0 if mirrored else width - wide
            placed.insert(0, Placed("branch", picture, (left, top), anchored=True))
            if perch or stage.goal == "branch":
                goal = (.73, .55 if perch else _HUNG_AT)
    elif perch and "branch" not in drawn and not any("branch" in p.name.casefold() for p in props):
        drawn = (*drawn, "branch")
    if stage.action == "play" and stage.goal == "ball" and not any(p.name == "ball" for p in props):
        ball = thing_picture("ball", max(8, round(height * .10)))
        if ball is not None:
            standing, goal = _standing(
                (PaintedProp("ball", "right", "small", ball),),
                stage, size, backdrop.ground_y, mirrored,
            )
            placed.extend(standing)
        drawn = tuple(name for name in drawn if name != "ball")
    for number, name in enumerate(drawn):
        tall = max(8, round(height * _HEIGHT[name] * _THING_VIEW[stage.view]))
        toy = is_toy(name) and name not in HANGING
        if toy:  # a thing the story looks for is seen at a glance, as a painted one is
            tall = min(max(round(tall * _TOY_SCALE), round(height * _TOY_SHORTEST)),
                       round(height * _TOY_TALLEST))
        painted = (painted_things or {}).get(name)
        if painted is None:
            picture = thing_picture(name, tall)
            if picture is None:  # no library picture: reported missing, not drawn
                continue
        else:
            wide = max(1, round(painted.width * tall / painted.height))
            picture = painted.convert("RGBA").resize((wide, tall), Image.Resampling.LANCZOS)
        if toy:
            picture = _outlined(picture)
            tall = picture.height
        if stage.light != "day":
            picture = _graded(picture, stage.light)
        across = _SIDES[number]
        if toy:
            across = min(max(across, 1 - _TOY_AT), _TOY_AT)
        if name in HANGING:
            hang_at = .49 if name == "branch" and perch else _HUNG_AT
            top = round(height * hang_at - tall / 2)
            target = (across, hang_at + 0.12 * tall / height)
        else:
            top = round(height * (backdrop.ground_y + 0.012)) - tall
            target = (across, (top + 0.2 * tall) / height)
        left = round(width * across - picture.width / 2)
        left = min(max(left, 0), width - picture.width)
        if mirrored:
            picture = ImageOps.mirror(picture)
            left = width - left - picture.width
        placed.append(Placed(name, picture, (left, top), front=toy))
        if name == stage.goal:
            goal = target
    if backdrop.place == "village_market":  # its painted stalls: one more stands on top of them
        placed = [item for item in placed if item.name != "market_stall"]
    # Blend painted props with the local backdrop and soften their cut edges.
    background = backdrop.at(0).convert("RGB")
    blended = []
    for item in placed:
        if item.name == "cooking_pot":
            blended += _on_table(item)
            continue
        if (item.name in _SET_DOWN or item.anchored or is_toy(item.name)
                or not any(p.name == item.name for p in props)):
            blended.append(item)
            continue
        x, y = item.corner
        patch = background.crop((max(0, x), max(0, y), min(width, x + item.picture.width),
                                 min(height, y + item.picture.height)))
        if patch.width and patch.height:
            colour = tuple(round(c) for c in ImageStat.Stat(patch).mean[:3])
            picture = item.picture.copy()
            alpha = picture.getchannel("A")
            # A hint of the place's colour only: more of it makes a pale sticker of the thing.
            rgb = Image.blend(picture.convert("RGB"), Image.new("RGB", picture.size, colour), .04)
            edge = ImageChops.subtract(alpha, alpha.filter(ImageFilter.MinFilter(3)))
            jitter = random.Random("edge/" + item.name)
            noise = Image.new("L", picture.size)
            noise.putdata([jitter.randrange(110, 256)
                           for _ in range(picture.width * picture.height)])
            rough = ImageChops.multiply(edge, noise)
            alpha = ImageChops.add(ImageChops.subtract(alpha, edge), rough)
            rgb.putalpha(alpha)
            item = replace(item, picture=rgb)
        blended.append(item)
    placed = blended
    return Setting(
        stage=stage,
        backdrop=backdrop,
        size=size,
        zoom=zoom,
        pan=pan,
        blur=_SOFT * height / 720 if stage.view == "close" and not painting else 0.0,
        subject_size=VIEW_SIZE[stage.view] * _plate_scale(
            painted.place if painting and painted else ""),
        mirrored=mirrored,
        things=tuple(placed),
        goal=goal,
        perch=_perch_site(placed, size) if perch else None,
        painted=painting,
        rain=rain,
        horizontal_inset=inset,
    )


__all__ = [
    "Placed", "Setting", "VIEW_SIZE", "kept_in_view", "laid_out_width", "seen_through",
    "setting_for",
]
