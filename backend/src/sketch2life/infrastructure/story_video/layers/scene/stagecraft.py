"""How a finished picture is staged, the same way for every topic: a camera that breathes and
moves in on the subject, far scenery that travels less than the ground, light and small things in
the air, sparkles on the story's beats, and a sweep of light from one place to the next.

Everything here is a pure function of the scene and of the video's clock, so two scenes that
meet at a cut agree there. Nothing is read from the words at render time and no place is drawn:
the painted plate stays as it is, only seen through a camera and through the air before it.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from functools import lru_cache
from typing import Final

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

from sketch2life.domain.layer_scene import LayerScene
from sketch2life.infrastructure.story_video.layers.core import living
from sketch2life.infrastructure.story_video.layers.core.render_shared import _ease

BASE_ZOOM: Final = 0.07  # the camera is always this much nearer than the whole plate
PUSHES: Final = (0.10, 0.05, 0.12, 0.06)  # how far it moves in on the subject, scene after scene
HEAD_ROOM: Final = 0.05  # of the height, kept free over the head of a rider
PAN: Final = 36.0  # pixels the camera drifts to either side, at 1280 across
FAR: Final = 0.7  # the top of the sky travels this much less than the ground
_WAKE_MS: Final = 900.0  # after the opening, the camera starts to move
TAG_MS: Final = 1_200  # a word tag stays on the picture this long (the renderer's own time)
_TEXT_ROOM_MS: Final = 500.0  # the camera is still this long before a word is shown
_PUSH_MS: Final = 1_600.0
_BACK_MS: Final = 1_100.0
_BURST_MS: Final = 1_100.0
_FINALE_MS: Final = 2_000.0
_WARM: Final = (255, 244, 196)
_OUTDOORS: Final = (
    "meadow", "road", "garden", "forest", "farm", "pond", "beach", "mountain", "street", "park",
    "field", "zoo", "village", "market", "airport", "harbour", "lake", "river", "sky",
)
_INDOORS: Final = ("room", "kitchen", "indoor", "school", "classroom", "hospital", "station")


@dataclass(frozen=True, slots=True)
class View:
    """Where the camera is at one moment."""

    zoom: float = 1.0
    pan: float = 0.0  # pixels to the right of the middle
    rise: float = 0.0  # pixels up
    near: float = 0.0  # how far it has moved in on the subject, 0..1

    @property
    def still(self) -> bool:
        return self.zoom <= 1.0005 and abs(self.pan) < 0.05


@dataclass(frozen=True, slots=True)
class Beat:
    """A moment of the story that is seen and heard."""

    kind: str  # "appear", "word", "land", "finale", "wipe"
    at_ms: float
    box: tuple[float, float, float, float] | None = None  # where, in the frame, when it is seen


def calm(scene: LayerScene, ms: float) -> float:
    """1 while the camera may move, 0 while a word or a count is on the picture: its text stays
    where it was put, at the size it was drawn."""

    # A subject's name is only captioned, a word tag is read and leaves, a count stays.
    spans = [
        (e.start_ms, e.end_ms if e.count else min(e.end_ms, e.start_ms + TAG_MS))
        for e in scene.events if e.template not in ("move", "name")
    ]
    if scene.invitation is not None:
        spans.append(scene.invitation)
    free = 1.0
    for start, end in spans:
        before = (start - ms) / _TEXT_ROOM_MS
        after = (ms - end) / _TEXT_ROOM_MS
        free = min(free, _ease(max(before, after)))
    return free


def view(
    scene: LayerScene, index: int, seconds: float, ms: float, *, intro_ms: float = 0.0,
    width: int = 1280,
) -> View:
    """The camera at ``ms`` of a scene that is the ``index``-th of its video; ``seconds`` is the
    video's own clock, which the slow drift follows, so the drift goes on through every cut.
    The move in on the subject begins and ends inside the scene.
    """

    if ms < intro_ms:
        return View()
    last = max(scene.duration_ms - 1000 / 24, 1.0)
    awake = _ease((ms - intro_ms) / _WAKE_MS) if intro_ms else 1.0
    free = awake * calm(scene, ms)
    if free <= 0.0:
        return View()
    begun = intro_ms + (_WAKE_MS if intro_ms else 500.0)
    near = _ease((ms - begun) / _PUSH_MS) * _ease((last - ms) / _BACK_MS)
    scale = width / 1280
    pan = PAN * scale * math.sin(2 * math.pi * seconds / 23.0 + 0.6)
    rise = 3.0 * scale * math.sin(2 * math.pi * seconds / 17.0)
    zoom = 1.0 + free * (BASE_ZOOM + PUSHES[index % len(PUSHES)] * near)
    return View(zoom, free * pan, free * rise, free * near)


def sheared(picture: Image.Image, ground_y: float, seen: View) -> Image.Image:
    """The scenery with what is far shifted against the camera's drift: the top of the sky goes
    ``FAR`` of the way with the camera and the ground none of it, so the far things travel less
    across the frame than the near ones. Only what lies above the ground line moves.
    """

    shift = FAR * seen.pan
    width, height = picture.size
    level = round(ground_y * height)
    if abs(shift) < 0.3 or not 8 <= level <= height:
        return picture
    # The top row is read from inside the picture only, a little enlarged: nothing is uncovered at
    # an edge to be filled (a repeated column drew stripes, a turned one chevrons).
    left = abs(shift) - shift
    right = width - abs(shift) - shift
    upper = picture.crop((0, 0, width, level)).transform(
        (width, level), Image.Transform.QUAD,
        (left, 0, 0, level, width, level, right, 0),
        Image.Resampling.BILINEAR,
    )
    out = picture.copy()
    out.paste(upper, (0, 0))
    return out


def window(
    size: tuple[int, int], seen: View, centre: float, feet: float, tall: float,
    over: float = 0.0,
) -> tuple[float, float, float, float]:
    """The part of the frame the camera shows: the whole plate drifting by, and nearer to the
    subject the more it has moved in, with the subject's feet and the ground always in it. A
    rider rises ``over`` the subject: the camera comes no nearer than its head leaves room for."""

    width, height = size
    zoom, head = seen.zoom, feet - tall - over - HEAD_ROOM * height
    if over > 0.0:
        zoom = max(1.0, min(zoom, height / max(1.0, feet + 0.07 * height - head)))
    wide, high = width / zoom, height / zoom
    aim_x = width / 2 + seen.near * 0.7 * (centre - width / 2) + seen.pan
    middle = feet - 0.5 * tall
    aim_y = height / 2 + seen.near * 0.6 * (middle - height / 2) - seen.rise
    left = min(max(aim_x - wide / 2, 0.0), width - wide)
    top = aim_y - high / 2
    if over > 0.0:
        top = min(top, head)
    top = max(top, feet + 0.07 * height - high)  # the ground under the feet stays in view
    top = min(max(top, 0.0), height - high)
    return left, top, left + wide, top + high


def through(
    picture: Image.Image, seen: View, centre: float, feet: float, tall: float,
    over: float = 0.0,
) -> Image.Image:
    if seen.still:
        return picture
    return picture.resize(
        picture.size, Image.Resampling.BICUBIC,
        box=window(picture.size, seen, centre, feet, tall, over),
    )


NEAR: Final = 0.8  # what stands before the subject goes this much further than the ground


def fronted(
    picture: Image.Image, cut: Image.Image | None, seen: View, seconds: float,
    room: float | None = None, way: int = 0,
) -> Image.Image:
    """The frame with what stands before the subject drawn over its lower corners. It goes by
    faster than the ground under the camera's drift, and sways a little. ``room`` is how many
    rows lie below the subject's feet: it is never drawn higher than that."""

    return living.fronted(picture, cut, NEAR * seen.pan * seen.zoom, seconds, room, way)


# -- the air before the picture ---------------------------------------------------------------


_OVERCAST: Final = 0.5  # how far a painted place goes grey under the rain


def overcast(picture: Image.Image, strength: float) -> Image.Image:
    """A painted place under rain: its colours dulled and cooled, so that a painted sun and a
    blue sky no longer shine while it rains. ``strength`` 0..1 is how hard it rains."""

    share = _OVERCAST * min(max(strength, 0.0), 1.0)
    if share <= 0.01:
        return picture
    grey = picture.convert("L")
    cool = Image.merge("RGB", (
        grey.point(lambda v: round(v * 0.80)), grey.point(lambda v: round(v * 0.86)),
        grey.point(lambda v: round(v * 0.95)),
    ))
    dull = Image.blend(picture.convert("RGB"), cool, share)
    # What shines is held down too: painted rays of the sun do not come through the rain.
    knee, give = 178, 1.0 - 1.1 * share
    dull = dull.point(lambda v: v if v <= knee else round(knee + (v - knee) * give))
    return dull.convert(picture.mode)


def air_kind(place: str | None, light: str | None, *, under_water: bool = False) -> str | None:
    """What is in the air of a place: nothing where the place is not known."""

    if under_water:
        return "water"
    if place is None:
        return None
    if place == "night" or light == "night":
        return "night"
    if place == "snow":
        return "snow"
    if place in _INDOORS:
        return "indoors"
    if place == "water":
        return "day"
    if place in _OUTDOORS:
        return "evening" if light == "evening" else "day"
    return None


@lru_cache(maxsize=8)
def _rays(size: tuple[int, int], warm: bool) -> tuple[Image.Image, Image.Image, Image.Image]:
    """Two sets of soft beams from the upper left and the light they are made of."""

    width, height = size
    small = (width // 4, height // 4)
    masks = []
    for turn in (0.0, 0.035):
        mask = Image.new("L", small, 0)
        draw = ImageDraw.Draw(mask)
        source = (-0.08 * small[0], -0.25 * small[1])
        for k, (angle, spread, strength) in enumerate(
            ((0.52, 0.035, 150), (0.74, 0.05, 110), (0.98, 0.03, 130), (1.2, 0.045, 90))
        ):
            angle += turn * (1 if k % 2 else -1)
            reach = 1.7 * small[0]
            draw.polygon(
                [source,
                 (source[0] + reach * math.cos(angle - spread),
                  source[1] + reach * math.sin(angle - spread)),
                 (source[0] + reach * math.cos(angle + spread),
                  source[1] + reach * math.sin(angle + spread))],
                fill=strength,
            )
        mask = mask.filter(ImageFilter.GaussianBlur(7))
        # The beams thin out towards the ground.
        fade = Image.linear_gradient("L").resize(small).point(lambda v: 255 - int(v * 0.8))
        masks.append(ImageChops.multiply(mask, fade).resize(size, Image.Resampling.BILINEAR))
    light = Image.new("RGB", size, (255, 214, 150) if warm else (255, 248, 214))
    return masks[0], masks[1], light


def _lit(
    picture: Image.Image, seconds: float, strength: float, warm: bool, *, right: bool = False,
) -> Image.Image:
    one, other, light = _rays(picture.size, warm)
    beams = Image.blend(one, other, 0.5 + 0.5 * math.sin(2 * math.pi * seconds / 9.0))
    if right:
        beams = beams.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    share = strength * (0.4 + 0.06 * math.sin(2 * math.pi * seconds / 5.3))
    return Image.composite(light, picture, beams.point(lambda v: int(v * share)))


@lru_cache(maxsize=64)
def _sprite(kind: str, size: int, turn: int, tint: int) -> Image.Image:
    """One small thing in the air, drawn large and reduced so its edge is soft."""

    big = size * 4
    art = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    draw = ImageDraw.Draw(art)
    middle = big / 2
    if kind == "petal":
        colour = ((255, 190, 205), (255, 236, 150), (190, 226, 140), (255, 255, 255))[tint % 4]
        draw.ellipse((big * 0.12, big * 0.33, big * 0.88, big * 0.67), fill=(*colour, 235))
        draw.line((big * 0.2, middle, big * 0.8, middle), fill=(255, 255, 255, 120), width=2)
        art = art.rotate(turn * 30, resample=Image.Resampling.BICUBIC)
    elif kind == "star":
        colour = ((255, 250, 205), (255, 255, 255), (255, 226, 140))[tint % 3]
        long, short = big * 0.48, big * 0.09
        points = []
        for k in range(8):
            reach = long if k % 2 == 0 else short
            angle = math.pi * k / 4 + turn * math.pi / 12
            points.append((middle + reach * math.cos(angle), middle + reach * math.sin(angle)))
        glow = Image.new("L", (big, big), 0)
        ImageDraw.Draw(glow).ellipse((big * 0.2, big * 0.2, big * 0.8, big * 0.8), fill=110)
        art = _tinted(glow.filter(ImageFilter.GaussianBlur(big * 0.12)), colour)
        ImageDraw.Draw(art).polygon(points, fill=(*colour, 255))
    elif kind == "bubble":
        draw.ellipse(
            (big * 0.1, big * 0.1, big * 0.9, big * 0.9), fill=(255, 255, 255, 28),
            outline=(255, 255, 255, 190), width=max(2, big // 14),
        )
        draw.ellipse((big * 0.27, big * 0.24, big * 0.45, big * 0.42), fill=(255, 255, 255, 200))
    else:  # a mote of dust, a firefly, a flake of snow: a soft dot
        colour = {"firefly": (236, 255, 150), "flake": (255, 255, 255)}.get(kind, _WARM)
        dot = Image.new("L", (big, big), 0)
        ImageDraw.Draw(dot).ellipse((big * 0.25, big * 0.25, big * 0.75, big * 0.75), fill=255)
        art = _tinted(dot.filter(ImageFilter.GaussianBlur(big * 0.1)), colour)
    return art.resize((size, size), Image.Resampling.LANCZOS)


def _tinted(cover: Image.Image, colour: tuple[int, int, int]) -> Image.Image:
    """One colour seen as far as ``cover`` lets it: a soft edge stays that colour, never dark."""

    art = Image.new("RGBA", cover.size, (*colour, 0))
    art.putalpha(cover)
    return art


def _unit(seed: int, salt: int) -> float:
    """A fixed number in 0..1 for the ``seed``-th thing: the same in every process."""

    return ((seed * 7919 + salt * 104729 + 13) * 2654435761 % 4294967296) / 4294967296


def _faded(sprite: Image.Image, share: float) -> Image.Image:
    if share >= 0.995:
        return sprite
    out = sprite.copy()
    out.putalpha(sprite.getchannel("A").point(lambda v: int(v * max(share, 0.0))))
    return out


def _drifting(
    picture: Image.Image, kind: str, count: int, seconds: float, strength: float,
    *, fall: float, wind: float, sizes: tuple[int, int], band: tuple[float, float] = (0.0, 1.0),
    blink: float = 0.0,
) -> None:
    """``count`` things of one kind on their slow way through the frame (drawn into it)."""

    width, height = picture.size
    scale = width / 1280
    room_x, room_y = width + 80, (band[1] - band[0]) * height + 80
    for k in range(count):
        size = max(4, round((sizes[0] + (sizes[1] - sizes[0]) * _unit(k, 1)) * scale))
        speed = 0.6 + 0.8 * _unit(k, 2)
        sway = 26 * scale * math.sin(seconds * (0.5 + _unit(k, 3)) + 6.28 * _unit(k, 4))
        x = (_unit(k, 5) * room_x + wind * speed * seconds * scale + sway) % room_x - 40
        y = (_unit(k, 6) * room_y + fall * speed * seconds * scale) % room_y - 40
        y += band[0] * height
        seen = strength
        if blink:
            seen *= 0.5 + 0.5 * math.sin(seconds * blink * (0.6 + _unit(k, 7)) + 6.28 * _unit(k, 8))
        if seen <= 0.03:
            continue
        turn = 0
        if kind == "petal":
            turn = int(seconds * (1.5 + 2 * _unit(k, 9)) + 12 * _unit(k, 10)) % 12
        sprite = _faded(_sprite(kind, size, turn, k), seen)
        picture.paste(sprite, (round(x), round(y)), sprite)


def sun_on_right(picture: Image.Image) -> bool:
    """Is the upper right of a place the brighter side? The beams come from where its light is."""

    top = np.asarray(picture.convert("L").resize((2, 2), Image.Resampling.BOX))
    return bool(top[0, 1] > top[0, 0])


def air(
    picture: Image.Image, kind: str | None, seconds: float, strength: float = 1.0,
    *, light_from_right: bool | None = None,
) -> Image.Image:
    """The picture seen through the air of its place: beams of sun and a few petals and specks of
    light by day, warm light and fireflies in the evening, fireflies at night, dust in a beam
    indoors, bubbles under water, flakes in the snow. ``strength`` 0 leaves it as it is (rain).
    """

    if kind is None or strength <= 0.02:
        return picture
    out = picture.copy()
    right = light_from_right if light_from_right is not None else sun_on_right(picture)
    if kind == "day":
        out = _lit(out, seconds, strength, warm=False, right=right)
        _drifting(out, "petal", 9, seconds, strength, fall=22, wind=34, sizes=(15, 26))
        _drifting(out, "star", 7, seconds, 0.85 * strength, fall=-5, wind=9, sizes=(10, 18),
                  band=(0.05, 0.7), blink=2.2)
    elif kind == "evening":
        out = _lit(out, seconds, strength, warm=True, right=right)
        _drifting(out, "firefly", 10, seconds, strength, fall=-4, wind=7, sizes=(9, 15),
                  band=(0.3, 0.85), blink=1.6)
    elif kind == "night":
        _drifting(out, "firefly", 12, seconds, strength, fall=-3, wind=6, sizes=(9, 15),
                  band=(0.3, 0.85), blink=1.6)
        _drifting(out, "star", 6, seconds, 0.8 * strength, fall=0, wind=0, sizes=(9, 15),
                  band=(0.02, 0.4), blink=2.6)
    elif kind == "indoors":
        out = _lit(out, seconds, 0.6 * strength, warm=False, right=right)
        _drifting(out, "mote", 16, seconds, 0.7 * strength, fall=5, wind=6, sizes=(5, 10),
                  blink=0.9)
    elif kind == "water":
        out = _lit(out, seconds, 0.8 * strength, warm=False)
        _drifting(out, "bubble", 11, seconds, 0.9 * strength, fall=-46, wind=3, sizes=(10, 24))
    elif kind == "snow":
        _drifting(out, "flake", 26, seconds, strength, fall=48, wind=14, sizes=(6, 13))
    return out


# -- sparkles on the beats ----------------------------------------------------------------------


def burst(
    picture: Image.Image, box: tuple[float, float, float, float], share: float, *, count: int = 12,
    seed: int = 0,
) -> None:
    """Sparkles thrown out round ``box`` (drawn into the picture): ``share`` 0 as they start, 1
    when the last has gone out."""

    if not 0.0 < share < 1.0:
        return
    left, top, right, bottom = box
    cx, cy = (left + right) / 2, (top + bottom) / 2
    rx, ry = max(right - left, 40) / 2, max(bottom - top, 40) / 2
    scale = picture.width / 1280
    out = 1 - (1 - share) ** 2
    for k in range(count):
        angle = 2 * math.pi * (k + 0.5 * _unit(k + seed, 1)) / count
        reach = 0.75 + 0.55 * out + 0.25 * _unit(k + seed, 2)
        x = cx + rx * reach * math.cos(angle)
        y = cy + ry * reach * math.sin(angle) - 18 * scale * out
        late = _unit(k + seed, 3) * 0.25
        seen = math.sin(math.pi * min(max((share - late) / (1 - late), 0.0), 1.0))
        if seen <= 0.05:
            continue
        size = max(6, round((14 + 16 * _unit(k + seed, 4)) * scale * (0.6 + 0.4 * seen)))
        sprite = _faded(_sprite("star", size, k % 3, k), seen)
        picture.paste(sprite, (round(x - size / 2), round(y - size / 2)), sprite)


def puff(picture: Image.Image, at: tuple[float, float], share: float) -> None:
    """A little dust where the subject lands (drawn into the picture)."""

    if not 0.0 < share < 1.0:
        return
    scale = picture.width / 1280
    for k in range(7):
        side = -1 if k % 2 else 1
        x = at[0] + side * (16 + 22 * (k // 2) * share * 2.2) * scale
        y = at[1] - (4 + 14 * share * _unit(k, 2)) * scale
        size = max(6, round((16 + 12 * _unit(k, 1) + 14 * share) * scale))
        sprite = _faded(_sprite("mote", size, 0, 0), 0.55 * (1 - share) ** 1.5)
        picture.paste(sprite, (round(x - size / 2), round(y - size / 2)), sprite)


def sparkled(
    picture: Image.Image, beats: Sequence[Beat], ms: float, *,
    subject: tuple[float, float, float, float] | None = None,
) -> Image.Image:
    """The picture with what its beats show at ``ms``. A beat without a place of its own is shown
    round ``subject`` (its box in the frame)."""

    live = [
        beat for beat in beats
        if beat.kind in ("appear", "land", "finale")
        and beat.at_ms < ms < beat.at_ms + (_FINALE_MS if beat.kind == "finale" else _BURST_MS)
    ]
    if not live:
        return picture
    out = picture.copy()
    for beat in live:
        box = beat.box or subject
        if box is None:
            continue
        if beat.kind == "finale":
            for wave in range(3):
                share = (ms - beat.at_ms - 450 * wave) / (_FINALE_MS - 900)
                burst(out, _grown(box, 1.15 + 0.2 * wave), share, count=14, seed=31 * wave)
        elif beat.kind == "land":
            share = (ms - beat.at_ms) / _BURST_MS
            puff(out, ((box[0] + box[2]) / 2, box[3]), share * 1.4)
            burst(out, box, share, count=10, seed=5)
        else:
            burst(out, _grown(box, 1.1), (ms - beat.at_ms) / _BURST_MS, seed=round(beat.at_ms))
    return out


def _grown(box: tuple[float, float, float, float], by: float) -> tuple[float, float, float, float]:
    cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    half_w, half_h = (box[2] - box[0]) * by / 2, (box[3] - box[1]) * by / 2
    return cx - half_w, cy - half_h, cx + half_w, cy + half_h


_PLAIN: Final = ("raindrops", "rain", "cloud", "puddle")  # weather comes without sparkles
_FRESH_MS: Final = 900.0  # a thing new at a cut is greeted this long after it


def beats_of(
    scene: LayerScene, things: Sequence[object] = (), *, intro_ms: float = 0.0,
    new_place: bool = False, fresh: frozenset[str] = frozenset(),
) -> list[Beat]:
    """The beats of a scene, from what is staged in it: the landing out of the opening, a thing
    that comes into view, a word shown, another place, and the end of the story."""

    found: list[Beat] = []
    if intro_ms:
        found.append(Beat("alive", 0.23 * intro_ms))
        found.append(Beat("open", 0.5 * intro_ms))
        found.append(Beat("land", intro_ms - 80))
    elif new_place:
        found.append(Beat("wipe", 0.0))
    for thing in things:
        comes = getattr(thing, "comes", None)
        picture, corner = getattr(thing, "picture", None), getattr(thing, "corner", None)
        name = getattr(thing, "name", "")
        if picture is None or corner is None or name in _PLAIN:
            continue
        if comes is None:
            if name not in fresh or intro_ms:
                continue
            comes = (_FRESH_MS, _FRESH_MS)
        found.append(Beat("appear", float(comes[0]) + 0.35 * (comes[1] - comes[0]), (
            corner[0], corner[1], corner[0] + picture.width, corner[1] + picture.height,
        )))
    for event in scene.events:
        if event.template != "move" and event.start_ms >= intro_ms:
            found.append(Beat("word", float(event.start_ms)))
    if scene.is_last:
        found.append(Beat("finale", max(scene.duration_ms - _FINALE_MS - 300, intro_ms + 400)))
    return sorted(found, key=lambda beat: beat.at_ms)


_HEARD: Final = {
    "alive": "twinkle", "open": "whoosh", "land": "pop", "appear": "chime", "word": "pop",
    "wipe": "whoosh", "finale": "twinkle",
}


def sounds_of(beats: Sequence[Beat], duration_ms: int) -> list[tuple[str, int]]:
    """What is heard on a scene's beats, ``(kind, ms)``; two sounds never start together."""

    heard: list[tuple[str, int]] = []
    last = -10_000.0
    for beat in beats:
        kind = _HEARD.get(beat.kind)
        if kind is None or beat.at_ms - last < 350 or not 0 <= beat.at_ms < duration_ms - 200:
            continue
        heard.append((kind, round(beat.at_ms)))
        last = beat.at_ms
    return heard


# -- from one place to the next -----------------------------------------------------------------


def wiped(old: Image.Image, new: Image.Image, share: float) -> Image.Image:
    """The view on the way from ``old`` to ``new``: a slanted front of warm light sweeps across
    and leaves the new place behind it, instead of the two being seen through each other.
    ``share`` 0 is all ``old``, 1 all ``new``; the front is in the middle at 0.5.
    """

    if share <= 0.0:
        return old
    if share >= 1.0:
        return new
    width, height = old.size
    soft = 0.11 * width
    slant = 0.28
    reach = soft + slant * height / 2
    front = -reach + (width + 2 * reach) * share
    across = np.arange(width, dtype=np.float32)[None, :]
    down = (np.arange(height, dtype=np.float32)[:, None] - height / 2) * slant
    place = across + down - front  # < 0 behind the front (the new place)
    behind = np.clip(0.5 - place / soft, 0.0, 1.0)
    mask = Image.fromarray((behind * 255).astype(np.uint8), "L")
    out = Image.composite(new, old, mask)
    glow = np.exp(-((place / (0.55 * soft)) ** 2)) * (150 * math.sin(math.pi * share) ** 0.6)
    light = Image.new("RGB", old.size, (255, 247, 214))
    return Image.composite(light, out, Image.fromarray(glow.astype(np.uint8), "L"))


__all__ = [
    "Beat", "View", "air", "air_kind", "beats_of", "burst", "calm", "fronted",
    "overcast", "puff", "sheared",
    "sounds_of", "sparkled", "through", "view", "wiped", "window",
]
