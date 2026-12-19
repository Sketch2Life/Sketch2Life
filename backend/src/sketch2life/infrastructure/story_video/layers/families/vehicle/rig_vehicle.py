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
from sketch2life.infrastructure.story_video.layers.core.rig_skin import Bone, Skin
from sketch2life.infrastructure.story_video.layers.core.rig_wheels import (
    wheel_bones,
    wheels_of,
    with_wheels,
)

KIND: Final = "vehicle_wheeled"
REQUIRED: Final = ("front", "rear")
_BOUNCE: Final = 0.005  # of the picture's height
_PLAIN: Final = 0.035  # less dark ink than this between hub and tyre: it looks the same turned
_MARK_REACH: Final = 0.72  # of a wheel's radius: how far a turning mark reaches from the hub
_CHUG: Final = 0.005  # of the picture's height: a steam engine's bob, once for each wheel half-turn
_PUFF_WAY: Final = 0.9  # of the drawing's width: the way gone while one breath of smoke drifts off
_PUFF_DRIFT: Final = (0.12, 0.12)  # how far it drifts back and up, of the drawing's width, height
_FILLED: Final = 0.6  # share of a wheel's disc that is opaque in a filled-in wheel
_CRANK_REACH: Final = 0.9  # of the wheel radius: how far the crank and pedals may reach
_CRANK_COLOUR: Final = 40.0  # least RGB distance between a crank and its frame
_CRANK_RATE: Final = 0.5  # crank turns per wheel turn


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
        self.worlds: dict[str, Any] = {}  # where each bone was in the latest frame
        self.marked = False  # spokes were drawn on its plain wheels to show them turning
        self.puffs: Image.Image | None = None  # the smoke drawn over its chimney, set adrift

    def turns(self, distance: float) -> dict[str, float]:
        # Going forward (to the left as drawn) a wheel turns anticlockwise on the screen.
        turns = {name: -self.sign * distance / radius for name, radius in self.radii.items()}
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
        lifted = self.skin.worlds(turns, shift=(0.0, -abs(bounce)))
        worlds["body"] = lifted["body"]  # the wheels stay on the road
        self.last = (abs(distance), abs(bounce))
        if "crank" in worlds:
            worlds["crank"] = lifted["crank"]  # the crank turns in the frame
        self.worlds = worlds
        posed = self.skin.posed(worlds)
        if self.puffs is not None:
            self._drift(posed, abs(distance), going, abs(bounce))
        return posed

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
    discs = {bone.name: _disc(size, bone.a, 0.8 * radius) for bone, radius in wheels}
    # How filled in a wheel is, read away from its hub, where the spokes crowd together.
    rings = {bone.name: discs[bone.name] & ~_disc(size, bone.a, 0.4 * radius)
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


def _marked_wheels(skin: Skin, wheels: list[tuple[Bone, float]]) -> bool:
    """A wheel drawn the same all the way round (a ring and a hub) cannot be seen to turn: it
    gets two crossed crayon spokes in its own ink, which turn with it."""

    any_marked = False
    for bone, radius in wheels:
        layer = skin.layers.get(bone.name)
        if layer is not None:
            marked = turning_marks(layer.convert("RGBA"), bone.a, radius)
            if marked is not None:
                skin.layers[bone.name] = marked.convert(layer.mode)
                any_marked = True
    return any_marked


def turning_marks(
    wheel: Image.Image, centre: tuple[float, float], radius: float, *, always: bool = False,
) -> Image.Image | None:
    """``wheel`` (RGBA) with two crossed spokes in its own ink when nothing between its hub and
    its tyre would show it turning (or ``always``), else ``None``."""

    data = np.asarray(wheel, dtype=np.float32)
    inked = (data[..., 3] > 128) & (data[..., :3].mean(axis=2) < 150)
    cols = np.nonzero(inked.any(axis=0))[0]
    rows = np.nonzero(inked.any(axis=1))[0]
    if len(cols) and len(rows):  # the tyre as drawn, maybe smaller than its turning room
        radius = min(radius, (cols.max() - cols.min() + 1) / 2)
        centre = ((cols.max() + cols.min()) / 2, (rows.max() + rows.min()) / 2)
    ys, xs = np.mgrid[0:wheel.height, 0:wheel.width].astype(np.float32)
    reach = np.hypot(xs - centre[0], ys - centre[1])
    ring = (reach > 0.4 * radius) & (reach < 0.62 * radius)
    if not always and (not ring.any() or float(inked[ring].mean()) >= _PLAIN):
        return None  # spokes or marks already show it turning
    dark = (data[..., 3] > 200) & (reach < radius) & (data[..., :3].mean(axis=2) < 90)
    colour = (tuple(int(v) for v in np.median(data[dark][:, :3], axis=0))
              if dark.any() else (40, 36, 34))
    shown = wheel.copy()
    draw = ImageDraw.Draw(shown)
    width = max(2, round(0.08 * radius))
    for angle in (0.35, 0.35 + math.pi / 2):
        dx, dy = math.cos(angle) * _MARK_REACH * radius, math.sin(angle) * _MARK_REACH * radius
        draw.line([(centre[0] - dx, centre[1] - dy), (centre[0] + dx, centre[1] + dy)],
                  fill=(*colour, 255), width=width)
    return shown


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
    marked = _marked_wheels(skin, wheels)
    # The wheels turn under the body, which keeps a frame drawn across them in front.
    skin.order = [*(bone for bone, _ in wheels), body]
    crank = _crank(skin, at, _CRANK_REACH * max(radius for _, radius in wheels))
    rig = VehicleRig(at, skin, {bone.name: radius for bone, radius in wheels}, crank=crank)
    rig.marked = marked
    rig.puffs = _puffs(skin, at)
    return rig
