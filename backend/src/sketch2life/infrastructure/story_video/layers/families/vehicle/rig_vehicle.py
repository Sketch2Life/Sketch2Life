"""A wheeled vehicle from its fixed joints (RIG_SPEC class ``vehicle_wheeled``): every drawn
wheel turns by the distance travelled over its radius, so it rolls without slipping, a drawn
crank (the ``pedal`` joint) turns once for every two turns of the wheels, and the body rides
lightly on its springs, more the faster it goes. No wheel is ever invented.

The wheels turn under the body: a frame drawn across a wheel stays in front of it. Where the
cut-out left a hole in a wheel's disc (a crayon wheel is not filled in evenly), the disc is
filled with the paper of the fullest wheel, so a turning wheel never shows a gap and all the
wheels look alike. Wheels drawn see-through (no wheel mostly filled) stay see-through.

The car keeps its old rolling motion (see ``rig_motion``).
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from typing import Any, Final

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from sketch2life.infrastructure.story_video.layers.core.rig_drive import (
    Pace,
    Placed,
    has,
    ink_of,
    laid,
)
from sketch2life.infrastructure.story_video.layers.core.rig_skin import (
    Bone,
    Skin,
    apply,
    moved,
    turn_about,
)
from sketch2life.infrastructure.story_video.layers.core.rig_wheels import (
    wheel_bones,
    wheels_of,
    with_wheels,
)

KIND: Final = "vehicle_wheeled"
REQUIRED: Final = ("front", "rear")
_BOUNCE: Final = 0.005  # of the picture's height
_PLAIN: Final = 0.035  # less dark ink than this between hub and tyre: it looks the same turned
_CHUG: Final = 0.011  # of the picture's height: a steam engine's bob, once for each wheel half-turn
_PUFF_WAY: Final = 0.9  # of the drawing's width: the way gone while one breath of smoke drifts off
_PUFF_DRIFT: Final = (0.12, 0.12)  # how far it drifts back and up, of the drawing's width, height
_FILLED: Final = 0.6  # share of a wheel's disc that is opaque in a filled-in wheel
_CRANK_REACH: Final = 0.9  # of the wheel radius: how far the crank and pedals may reach
_CRANK_COLOUR: Final = 40.0  # least RGB distance between a crank and its frame
_CRANK_RATE: Final = 1.5  # crank turns per wheel turn (a low gear: the pedalling must show)
_PIN_AT: Final = 0.55  # of a wheel's radius: where its crank pin sits off the hub
_PIN_ANGLE: Final = 0.35  # radians: where the pin stands when the wheel is as drawn
_ROD_GREY: Final = (112, 114, 120, 255)
_TYRE: Final = (44, 44, 48, 255)  # a clean engine wheel: tyre, spokes, hub
_FACE: Final = (214, 214, 216, 255)
_PIN: Final = (96, 98, 104, 255)
_SPOKES: Final = 6
_TYRE_MOST: Final = 1.12  # of a wheel's radius: how far its drawn tyre may stand out of it
_BIKE_SPOKES: Final = 14


def usable(kept: Mapping[str, Any] | None) -> bool:
    return has(kept, REQUIRED, KIND) and bool(wheels_of(kept or {}, "wheels"))


class VehicleRig:
    def __init__(self, at: Placed, skin: Skin, radii: dict[str, float],
                 crank: bool = False) -> None:
        self.at = at
        self.skin = skin
        self.radii = radii
        self.crank = crank
        self.sign = -1.0 if at.mirrored else 1.0
        self.pace = Pace(full_speed=4 * max(radii.values()))
        self.last = (0.0, 0.0)  # the way gone and the spring's lift of the latest frame
        self.planted = 0.0  # 0 to 1: the rider has stopped and put a foot down on the ground
        self.seconds = 0.0  # the clock a standing rider breathes and looks about by
        self.rung: float | None = None  # how long its bell has been ringing, in seconds
        self.worlds: dict[str, Any] = {}  # where each bone was in the latest frame
        self.centres: dict[str, tuple[float, float]] = {}  # the drawn tyres' own middles
        self.rail = 0.0  # the row the tyres stand on (the lowest tyre's foot)
        self.drops: dict[str, float] = {}  # how far a wheel is set down to stand on that row
        self.marked = False  # spokes were drawn on its plain wheels to show them turning
        self.puffs: Image.Image | None = None  # the smoke drawn over its chimney, set adrift
        self.pins: dict[str, tuple[float, float]] = {}  # each engine wheel's crank pin, as drawn
        self.pin_size = 2.0  # half the width of the coupling rod that joins the pins

    def turns(self, distance: float) -> dict[str, float]:
        # Going forward (to the left as drawn) a wheel turns anticlockwise on the screen.
        radii = self.radii
        if self.pins:  # coupled wheels turn as one, whatever their drawn sizes: the rod stays level
            radii = dict.fromkeys(radii, sum(radii.values()) / len(radii))
        turns = {name: -self.sign * distance / radius for name, radius in radii.items()}
        if self.crank:
            turns["crank"] = _CRANK_RATE * -self.sign * distance / max(self.radii.values())
        return turns

    def frame(self, seconds: float, distance: float, calm: float = 1.0) -> Image.Image:
        going = self.pace.step(seconds, distance)
        bounce = _BOUNCE * self.at.size[1] * (0.3 * calm + going) * (
            0.6 * math.sin(2 * math.pi * seconds * 1.3)
            + 0.4 * math.sin(2 * math.pi * seconds * 2.9))
        if self.at.get("chimney_top") is not None:
            # An engine chugs in time with its wheels: twice a turn, as the rods push.
            beat = 2 * abs(distance) / max(self.radii.values())
            bounce = _CHUG * self.at.size[1] * going * (0.5 + 0.5 * math.sin(beat))
        turns = self.turns(abs(distance))
        worlds = self.skin.worlds(turns)
        for name, centre in self.centres.items():
            # Each wheel turns about the middle of its drawn tyre (so it cannot bob off the
            # rail) and stands on the one rail.
            worlds[name] = moved(0.0, self.drops.get(name, 0.0)) @ turn_about(
                centre, turns.get(name, 0.0))
        lifted = self.skin.worlds(turns, shift=(0.0, -abs(bounce)))
        worlds["body"] = lifted["body"]  # the wheels stay on the road
        self.last = (abs(distance), abs(bounce))
        if "crank" in worlds:
            worlds["crank"] = lifted["crank"]  # the crank turns in the frame
        self.worlds = worlds
        posed = self.skin.posed(worlds)
        if self.pins:
            self._rod(posed, worlds)
        if self.puffs is not None:
            self._drift(posed, abs(distance), going, abs(bounce))
        return posed

    def _rod(self, posed: Image.Image, worlds: Mapping[str, Any]) -> None:
        """The coupling rod of an engine: one bar from crank pin to crank pin, so the turning
        wheels read as driven together (the rod rises and falls as the pins go round)."""

        margin = self.skin.margin
        ends = sorted(
            (apply(worlds[name], pin) for name, pin in self.pins.items() if name in worlds),
            key=lambda end: end[0])
        if len(ends) < 2:
            return
        grow = 3  # drawn larger and brought down, so the bar's edge is not stepped
        layer = Image.new("RGBA", (posed.width * grow, posed.height * grow), (0, 0, 0, 0))
        draw = ImageDraw.Draw(layer)
        line = [((x + margin) * grow, (y + margin) * grow) for x, y in ends]
        thick = max(2, round(self.pin_size * 2 * grow))
        draw.line(line, fill=_ROD_GREY, width=thick, joint="curve")
        for x, y in line:
            draw.ellipse((x - self.pin_size * grow, y - self.pin_size * grow,
                          x + self.pin_size * grow, y + self.pin_size * grow), fill=_ROD_GREY)
        posed.alpha_composite(layer.resize(posed.size, Image.Resampling.LANCZOS))

    def _drift(self, posed: Image.Image, distance: float, going: float, lift: float) -> None:
        """The drawn smoke blown back and up off the chimney as the vehicle goes, fading as it
        goes while the drawing's own puffs form again; still as drawn once it has stopped."""

        assert self.puffs is not None
        phase = (distance / (_PUFF_WAY * self.at.size[0])) % 1.0
        margin = round(self.skin.margin)
        back = self.sign * _PUFF_DRIFT[0] * self.puffs.width  # behind it: toward its rear
        settle = 1.0 - going  # stopped: the puffs stand as drawn
        for share, fade in ((phase, 1.0 - phase), (0.0, phase)):
            alpha = settle * (1.0 if share == 0.0 else 0.0) + going * fade
            if alpha <= 0.01:
                continue
            shown = self.puffs.copy()
            shown.putalpha(shown.getchannel("A").point(lambda v, a=alpha: round(v * a)))
            corner = (margin + round(back * share * going),
                      margin - round(_PUFF_DRIFT[1] * self.puffs.height * share * going + lift))
            posed.alpha_composite(shown, corner)


    def chimney(self) -> tuple[float, float] | None:
        """The drawn chimney's top in the posed picture (its smoke comes out there)."""

        top = self.at.get("chimney_top")
        if top is None:
            return None
        return top[0] + self.skin.margin, top[1] + self.skin.margin - self.last[1]


def _disc(size: tuple[int, int], centre: tuple[float, float], radius: float) -> np.ndarray:
    ys, xs = np.mgrid[0:size[1], 0:size[0]].astype(np.float32)
    inside: np.ndarray = np.hypot(xs - centre[0], ys - centre[1]) <= radius
    return inside


def _filled_wheels(skin: Skin, wheels: list[tuple[Bone, float]]) -> None:
    """Fill the holes of each wheel's turning disc with the paper of the fullest wheel."""

    size = skin.picture.size
    alpha = np.asarray(skin.picture.getchannel("A"), dtype=np.float32) / 255
    rgb = np.asarray(skin.picture.convert("RGB"), dtype=np.float32)
    # Round the middle of the tyre as drawn: a joint a little off it would lay the paper in a
    # second, lopsided disc inside the wheel.
    middles = {bone.name: _tyre_centre(skin, bone, radius) for bone, radius in wheels}
    discs = {bone.name: _disc(size, middles[bone.name], 0.8 * radius) for bone, radius in wheels}
    # How filled in a wheel is, read away from its hub, where the spokes crowd together.
    rings = {bone.name: discs[bone.name] & ~_disc(size, middles[bone.name], 0.4 * radius)
             for bone, radius in wheels}
    shares = {name: float(alpha[ring].mean()) if ring.any() else 0.0
              for name, ring in rings.items()}
    fullest = max(shares, key=lambda name: shares[name])
    if shares[fullest] < _FILLED:
        return  # wheels drawn see-through
    disc = discs[fullest]
    light = disc & (alpha > 0.9) & (rgb.mean(axis=2) > 140)
    paper = np.median(rgb[light], axis=0) if light.any() else np.array([240.0, 240.0, 240.0])
    for name, disc in discs.items():
        layer = skin.layers.get(name)
        if layer is None:
            continue
        data = np.asarray(layer, dtype=np.float32).copy()  # premultiplied RGBa
        shown = data[..., 3:4] / 255
        gap = (1 - shown) * disc[..., None]
        data[..., :3] += paper * gap
        data[..., 3:4] += 255 * gap
        skin.layers[name] = Image.fromarray(np.rint(np.clip(data, 0, 255)).astype(np.uint8),
                                            "RGBa")


def _wheel_art(
    size: tuple[int, int], centre: tuple[float, float], tyre: float, *, pin: bool,
    bike: bool = False,
) -> Image.Image:
    """One clean crayon-grey wheel on a transparent picture of ``size``: a dark tyre, a pale
    face, six spokes and a hub (and the crank pin on an engine's driving wheels)."""

    grow = 3  # drawn larger and brought down, so the edges are not stepped
    wide = Image.new("RGBA", (size[0] * grow, size[1] * grow), (0, 0, 0, 0))
    draw = ImageDraw.Draw(wide)
    cx, cy, big = centre[0] * grow, centre[1] * grow, tyre * grow
    if bike:  # a bicycle's wheel is open: a thin tyre, fine spokes, a small hub
        edge = max(grow + 1, round(0.07 * big))
        draw.ellipse((cx - big, cy - big, cx + big, cy + big), outline=_TYRE, width=edge)
        for k in range(_BIKE_SPOKES):
            angle = math.tau * k / _BIKE_SPOKES + 0.2
            draw.line((cx, cy, cx + math.cos(angle) * (big - edge),
                       cy + math.sin(angle) * (big - edge)),
                      fill=_ROD_GREY, width=max(2, round(0.02 * big)))
        hub = 0.1 * big
        draw.ellipse((cx - hub, cy - hub, cx + hub, cy + hub), fill=_TYRE)
        return wide.resize(size, Image.Resampling.LANCZOS)
    draw.ellipse((cx - big, cy - big, cx + big, cy + big), fill=_TYRE)
    face = 0.8 * big
    draw.ellipse((cx - face, cy - face, cx + face, cy + face), fill=_FACE)
    for k in range(_SPOKES):
        angle = math.tau * k / _SPOKES + 0.2
        draw.line((cx, cy, cx + math.cos(angle) * face, cy + math.sin(angle) * face),
                  fill=_TYRE, width=max(grow + 1, round(0.085 * big)))
    hub = 0.2 * big
    draw.ellipse((cx - hub, cy - hub, cx + hub, cy + hub), fill=_TYRE)
    if pin:
        px, py = _pin_of((cx, cy), big)
        dot = 0.13 * big
        draw.ellipse((px - dot, py - dot, px + dot, py + dot), fill=_PIN)
    return wide.resize(size, Image.Resampling.LANCZOS)


def clean_wheel(radius: float) -> Image.Image:
    """The engine's clean spoked wheel, as a square picture, for the wagons that follow it."""

    side = math.ceil(1.08 * radius)
    return _wheel_art((2 * side, 2 * side), (side, side), radius, pin=False)


def _clean_wheels(
    skin: Skin, wheels: list[tuple[Bone, float]], *, bike: bool = False,
) -> dict[str, tuple[tuple[float, float], float]]:
    """An engine's wheels all alike: each drawn wheel is replaced by one clean crayon-grey disc
    (a dark tyre, a pale face, a hub and spokes) on the tyre's own middle and size, so every
    wheel shows the same turning spokes and none a smudge. The old tyre, drawn in the body, is
    wiped; the frame stays as drawn. Gives each wheel's middle and radius."""

    size = skin.picture.size
    ys, xs = np.mgrid[0:size[1], 0:size[0]].astype(np.float32)
    made: dict[str, tuple[tuple[float, float], float]] = {}
    for bone, radius in wheels:
        layer = skin.layers.get(bone.name)
        if layer is None:
            continue
        around = np.hypot(xs - bone.a[0], ys - bone.a[1])
        near = around <= 1.3 * radius
        # The tyre as it was drawn: the dark ink of every layer round the wheel, so the new disc
        # fills the hole the old one leaves in the frame behind it.
        dark = np.zeros(near.shape, bool)
        for held in skin.layers.values():
            raw = np.asarray(held.convert("RGBA"))
            dark |= near & (raw[..., 3] > 200) & (raw[..., :3].mean(axis=2) < 90)
        centre, tyre = bone.a, 1.02 * radius
        if dark.sum() > 50:
            cols, rows = np.nonzero(dark.any(axis=0))[0], np.nonzero(dark.any(axis=1))[0]
            centre = ((cols.min() + cols.max()) / 2, (rows.min() + rows.max()) / 2)
            # The dark ink round a wheel takes in the frame's outline and the crayon's spill, so
            # it overstates the tyre: the new disc is at most a tyre's thickness over the wheel's
            # own radius, never the larger wheel the spill would make.
            tyre = min(_TYRE_MOST * radius, max(radius, (cols.max() - cols.min() + rows.max()
                                                         - rows.min() + 2) / 4))
        if bike:
            # A tyre drawn against the edge of the paper: the whole ring fits on the picture, it
            # is never cut flat (the flat would turn with the wheel).
            tyre = min(tyre, *(max(side, 0.9 * radius) for side in (
                centre[0], centre[1], size[0] - centre[0], size[1] - centre[1])))
            centre = (min(max(centre[0], tyre), size[0] - tyre),
                      min(max(centre[1], tyre), size[1] - tyre))
        made[bone.name] = (centre, tyre)
        for other, held in list(skin.layers.items()):
            if other == bone.name or other in made:
                # (a wheel already made clean is not wiped by the next wheel's circle: the two
                # circles overlap, and it would be bitten where they do)
                continue
            raw = np.asarray(held.convert("RGBA")).copy()
            rgb = raw[..., :3].astype(np.int16)
            plain = (rgb.max(axis=2) - rgb.min(axis=2)) < 36  # tyre and face: black or grey
            tone = rgb.mean(axis=2)
            faint = raw[..., 3] < 235
            mid = (tone >= 105) & (tone <= 165)
            # A bicycle's old tyre leaves dotted grey flecks of crayon inside the new ring: the
            # mid greys go too, away from the hub where its own parts are.
            rim = bike & (around > 0.35 * radius)
            old = near & (raw[..., 3] > 0) & plain & ((tone < 105) | (tone > 165) | faint
                                                      | (mid & rim))
            if old.any():
                raw[old] = 0
                skin.layers[other] = Image.fromarray(raw, "RGBA").convert(held.mode)
        clean = _wheel_art(size, centre, tyre, pin=not bike, bike=bike)
        skin.layers[bone.name] = clean.convert(layer.mode)
    return made


def _marked_wheels(skin: Skin, wheels: list[tuple[Bone, float]], always: bool = False) -> bool:
    """A wheel drawn the same all the way round (a ring and a hub) cannot be seen to turn: it
    gets two crossed crayon spokes in its own ink, which turn with it."""

    any_marked = False
    for bone, radius in wheels:
        layer = skin.layers.get(bone.name)
        if layer is not None:
            marked = turning_marks(layer.convert("RGBA"), bone.a, radius, always=always)
            if marked is not None:
                skin.layers[bone.name] = marked.convert(layer.mode)
                any_marked = True
    return any_marked


def turning_marks(
    wheel: Image.Image, centre: tuple[float, float], radius: float, *, always: bool = False,
) -> Image.Image | None:
    """``wheel`` (RGBA) with a soft grey crank pin when nothing between its hub and
    its tyre would show it turning (or ``always``), else ``None``."""

    data = np.asarray(wheel, dtype=np.float32)
    inked = (data[..., 3] > 128) & (data[..., :3].mean(axis=2) < 150)
    centre, radius = _tyre_of(inked, centre, radius)
    ys, xs = np.mgrid[0:wheel.height, 0:wheel.width].astype(np.float32)
    reach = np.hypot(xs - centre[0], ys - centre[1])
    ring = (reach > 0.4 * radius) & (reach < 0.62 * radius)
    if not always and (not ring.any() or float(inked[ring].mean()) >= _PLAIN):
        return None  # spokes or marks already show it turning
    shown = wheel.copy()
    draw = ImageDraw.Draw(shown)
    pin = max(2.0, 0.13 * radius)  # a soft grey crank pin off the hub: it turns, no black cross
    px, py = _pin_of(centre, radius)
    draw.ellipse((px - pin, py - pin, px + pin, py + pin), fill=(120, 122, 128, 255))
    return shown


def _tyre_of(
    inked: np.ndarray, centre: tuple[float, float], radius: float,
) -> tuple[tuple[float, float], float]:
    """The tyre as drawn (its middle and radius), maybe smaller than its turning room."""

    cols = np.nonzero(inked.any(axis=0))[0]
    rows = np.nonzero(inked.any(axis=1))[0]
    if len(cols) and len(rows):
        radius = min(radius, (cols.max() - cols.min() + 1) / 2)
        centre = ((cols.max() + cols.min()) / 2, (rows.max() + rows.min()) / 2)
    return centre, radius


def _pin_of(centre: tuple[float, float], radius: float) -> tuple[float, float]:
    return (centre[0] + math.cos(_PIN_ANGLE) * _PIN_AT * radius,
            centre[1] + math.sin(_PIN_ANGLE) * _PIN_AT * radius)


def _tyre_centre(skin: Skin, bone: Bone, radius: float) -> tuple[float, float]:
    """The middle of the tyre as drawn (the bone's joint when the ink says nothing better)."""

    layer = skin.layers.get(bone.name)
    if layer is None:
        return bone.a
    data = np.asarray(layer.convert("RGBA"))
    ys, xs = np.mgrid[0:data.shape[0], 0:data.shape[1]]
    dark = (data[..., 3] > 128) & (data[..., :3].mean(axis=2) < 110)
    centre = bone.a
    for _ in range(3):  # a joint off the tyre: look again round the middle just found
        inked = dark & (np.hypot(xs - centre[0], ys - centre[1]) <= 1.25 * radius)
        if inked.sum() < 20:
            return bone.a
        cols, rows = np.nonzero(inked.any(axis=0))[0], np.nonzero(inked.any(axis=1))[0]
        centre = ((cols.min() + cols.max()) / 2, (rows.min() + rows.max()) / 2)
    return centre if math.dist(centre, bone.a) <= 0.6 * radius else bone.a


def _puffs(skin: Skin, at: Placed) -> Image.Image | None:
    """The grey smoke drawn above the chimney, lifted out of the body's layer to drift on its
    own (``None`` when no chimney or no smoke was drawn)."""

    top = at.get("chimney_top")
    layer = skin.layers.get("body")
    if top is None or layer is None:
        return None
    body = np.asarray(layer.convert("RGBA")).astype(np.int16)
    rgb, alpha = body[..., :3], body[..., 3]
    grey = (alpha > 30) & (rgb.max(axis=2) - rgb.min(axis=2) < 40) & (rgb.mean(axis=2) > 70)
    grey[max(0, round(top[1]) - 2):] = False  # only what rises above the chimney's top
    hued = (alpha > 30) & (rgb.max(axis=2) - rgb.min(axis=2) >= 40)
    near = np.asarray(Image.fromarray((hued * 255).astype(np.uint8)).filter(
        ImageFilter.MaxFilter(2 * round(0.02 * at.size[1]) + 1))) > 0
    grey &= ~near  # the pale edge of a coloured stroke (a roof) is not smoke
    if grey.sum() < 0.0005 * grey.size:
        return None
    smoke = np.zeros_like(body)
    smoke[grey] = body[grey]
    kept = body.copy()
    kept[grey, 3] = 0
    skin.layers["body"] = Image.fromarray(kept.astype(np.uint8), "RGBA").convert(layer.mode)
    return Image.fromarray(smoke.astype(np.uint8), "RGBA")


def _joined(marks: np.ndarray, seed: np.ndarray, gap: int) -> np.ndarray:
    """The marks that reach ``seed`` over gaps of at most ``gap`` pixels (a crayon line is not
    solid): a stray speck of the same colour stays where it is."""

    side = 2 * gap + 1
    bridged = Image.fromarray((marks * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(side))
    allowed = np.asarray(bridged) > 0
    grown = seed & allowed
    for _ in range(200):
        wider = np.asarray(Image.fromarray((grown * 255).astype(np.uint8)).filter(
            ImageFilter.MaxFilter(3))) > 0
        wider &= allowed
        if wider.sum() == grown.sum():
            break
        grown = wider
    joined: np.ndarray = marks & grown
    return joined


def _crank(skin: Skin, at: Placed, reach: float) -> bool:
    """Take the drawn crank and pedals (the ink of the hub's colour about the ``pedal`` joint)
    off the body, to turn on their own; ``False`` when no crank is drawn there."""

    if at.get("pedal") is None or "body" not in skin.layers:
        return False
    hub = at["pedal"]
    rgb = np.asarray(skin.picture.convert("RGB"), dtype=np.float32)
    body = np.asarray(skin.layers["body"], dtype=np.float32).copy()
    owned = body[..., 3] > 40
    # Coloured marks (not the paper, not a grey tyre or spoke) that are not the frame's colour:
    # the frame is what leaves the hub and goes on past the crank's reach.
    marks = owned & (rgb.mean(axis=2) < 170) & (rgb.max(axis=2) - rgb.min(axis=2) > 40)
    size = skin.picture.size
    inside = _disc(size, hub, reach)
    centre = marks & _disc(size, hub, 0.3 * reach)
    leaving = marks & _disc(size, hub, 1.6 * reach) & ~inside
    if centre.sum() < 12:
        return False
    own = np.median(rgb[centre], axis=0)
    crank = marks & inside
    if leaving.sum() >= 24:
        frame = np.median(rgb[leaving], axis=0)
        if np.linalg.norm(own - frame) < _CRANK_COLOUR:
            return False  # crank and frame in one colour: no telling them apart
        crank &= np.linalg.norm(rgb - own, axis=2) < np.linalg.norm(rgb - frame, axis=2)
        # By hue, not lightness: the pale edge of a crayon stroke is still its colour.
        hue = rgb / np.maximum(rgb.sum(axis=2, keepdims=True), 1.0)
        hued = (np.linalg.norm(hue - own / max(own.sum(), 1.0), axis=2)
                < np.linalg.norm(hue - frame / max(frame.sum(), 1.0), axis=2))
    else:
        hued = np.ones(crank.shape, dtype=bool)
    gap = max(3, round(0.06 * reach))
    crank = _joined(crank, _disc(size, hub, 0.15 * reach), gap)
    if crank.sum() < 24:
        return False
    # The pale edge of each crayon stroke goes with it, or it would stay behind as a ghost.
    edge = np.asarray(Image.fromarray((crank * 255).astype(np.uint8)).filter(
        ImageFilter.MaxFilter(2 * gap + 1))) > 0
    paper_like = (rgb.mean(axis=2) > 200) & (rgb.max(axis=2) - rgb.min(axis=2) < 25)
    crank |= edge & (body[..., 3] > 0) & inside & hued & ~paper_like
    taken = body * crank[..., None]
    # Where the crank lay over the drawing (the paper inside the frame), that paper shows when
    # it turns away; where it stood out on its own, nothing does.
    rest = owned & ~crank
    near = _disc(skin.picture.size, hub, reach) & rest & (rgb.mean(axis=2) > 140)
    paper = np.median(rgb[near], axis=0) if near.any() else None
    body[crank] = 0
    if paper is not None:
        side = max(3, round(0.15 * reach)) | 1
        around = Image.fromarray((rest * 255).astype(np.uint8)).filter(
            ImageFilter.BoxBlur(side // 2))
        covered = crank & (np.asarray(around) > 140)
        body[covered] = [*paper, 255.0]
    skin.layers["body"] = Image.fromarray(np.rint(body).astype(np.uint8), "RGBa")
    skin.layers["crank"] = Image.fromarray(np.rint(taken).astype(np.uint8), "RGBa")
    bone = Bone("crank", "body", hub, hub, 70, fixed=True)
    skin.bones["crank"] = bone
    skin.order.append(bone)
    return True


def build(kept: Mapping[str, Any] | None, picture: Image.Image) -> VehicleRig | None:
    if not usable(kept):
        return None
    assert kept is not None
    at = laid(with_wheels(kept, wheels_of(kept, "wheels"), "wheel"), picture)
    if at is None:
        return None
    height = picture.size[1]
    wheels = wheel_bones(at, "wheel", "body", 60, picture)
    if not wheels:
        return None
    rows = np.nonzero(ink_of(picture).any(axis=1))[0]
    floor, tall = float(rows.max()), float(rows.max() - rows.min() + 1)
    if any(bone.a[1] + radius < floor - 0.2 * tall for bone, radius in wheels):
        return None  # a wheel that does not stand on the road: the joints are not this drawing's
    body = Bone("body", None, at["rear"], at["front"], 50, weight=4.0)
    skin = Skin(picture, [body, *(bone for bone, _ in wheels)], feather=0.004 * height,
                margin=0.04 * height)
    if any(skin.claimed.get(bone.name, 0) == 0 for bone, _ in wheels):
        return None
    _filled_wheels(skin, wheels)
    engine = at.get("chimney_top") is not None
    cycle = not engine and at.get("pedal") is not None and len(wheels) == 2
    # An engine's wheels, and a bicycle's, are redrawn clean: black scribbles for tyres would
    # turn as a tangle.
    fresh = _clean_wheels(skin, wheels, bike=cycle) if engine or cycle else {}
    marked = False if engine or cycle else _marked_wheels(skin, wheels)
    # The wheels turn under the body, which keeps a frame drawn across them in front.
    skin.order = [*(bone for bone, _ in wheels), body]
    crank = _crank(skin, at, _CRANK_REACH * max(radius for _, radius in wheels))
    rig = VehicleRig(at, skin, {bone.name: radius for bone, radius in wheels}, crank=crank)
    rig.marked = marked
    for bone, radius in wheels:
        rig.centres[bone.name] = _tyre_centre(skin, bone, radius)
    rig.rail = max(rig.centres[bone.name][1] + radius for bone, radius in wheels)
    rig.drops = {bone.name: rig.rail - (rig.centres[bone.name][1] + radius)
                 for bone, radius in wheels
                 if 0.5 < rig.rail - (rig.centres[bone.name][1] + radius) < 0.3 * radius}
    rig.puffs = _puffs(skin, at)
    if engine and len(wheels) > 1:
        for bone, radius in wheels:
            centre, tyre = fresh.get(bone.name, (bone.a, radius))
            rig.pins[bone.name] = _pin_of(centre, tyre)
        rig.pin_size = max(2.0, 0.09 * min(radius for _, radius in wheels))
    return rig
