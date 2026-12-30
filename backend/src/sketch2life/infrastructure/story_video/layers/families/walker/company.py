"""Who else is in a walker's scene, told by the scene's own words: ducks that cross its way and a
lost child it helps. Also the water an elephant sprays. Pictures come from the library; no model
is asked."""

from __future__ import annotations

import math
import re
from functools import lru_cache
from typing import Final

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from sketch2life.infrastructure.story_video.layers.core.backdrop import _crayon_texture, _textured
from sketch2life.infrastructure.story_video.layers.core.picture_library import PictureLibrary
from sketch2life.infrastructure.story_video.layers.core.redraw_match import design_mask
from sketch2life.infrastructure.story_video.layers.core.ride_world import cut_on_white, glow
from sketch2life.infrastructure.story_video.layers.core.sheet import aligned, cells, steadied

DUCKS: Final = re.compile(r"đàn vịt|nhà vịt", re.IGNORECASE)
CHILD: Final = re.compile(
    r"(một|dẫn|dắt|đưa|cùng|đón|ôm) (em )?bé(?!\w)|(?<!\w)bé (bị lạc|chờ|đi cùng)", re.IGNORECASE,
)
LED: Final = re.compile(r"(dẫn|dắt|đưa|cùng)[^.]*bé|bé[^.]*(đi cùng|theo)", re.IGNORECASE)
SPRAY: Final = re.compile(r"phun", re.IGNORECASE)
SIP: Final = re.compile(r"(?<!\w)hút(?!\w)", re.IGNORECASE)
# The ducks and the people who may share any grown-up's story are in the library's ``shared``
# folder (``shared/company.ducks.png``, ``shared/people/``).
# Who a lesson may speak of beside the walker: how the narration names them, and the fixed words
# a picture of them is asked with (never the narration itself). Child and mother are told by
# CHILD and the journey's own words.
PEOPLE: Final = {
    name: (re.compile(told, re.IGNORECASE), words) for name, told, words in (
        ("father", r"(?<!\w)(bố|cha)(?!\w)|ba của (bé|con|bạn)",
         "a friendly Vietnamese father in a simple shirt and long trousers"),
        ("grandmother", r"bà (nội|ngoại|cụ|lão)|cụ bà",
         "a kind old Vietnamese grandmother with grey hair in a bun and simple clothes"),
        ("grandfather", r"ông (nội|ngoại|cụ|lão)|cụ ông",
         "a kind old Vietnamese grandfather with grey hair, glasses and simple clothes"),
    )
}
_DUCKS_WIDE: Final = 520
_CHILD_TALL: Final = 0.62  # of the walker's height
_THROUGH: Final = 0.16  # of a leg deep under water that still shows
_THROUGH_TOP: Final = 0.6  # ... and right under the waterline, where the water is thin
_THROUGH_DEEP: Final = 0.07  # of the picture's height: this far down it is deep
HUG_TALL: Final = 1.22 * _CHILD_TALL  # the two of them: the child in it as tall as standing
COMPANIONS: Final = ("lost_child", "mother", *PEOPLE)
_WALK_FRAMES: Final = 4  # drawn in one row, facing as the still picture does
_PACE: Final = 0.2  # of its height: the ground covered while one drawn frame shows
_WATER: Final = ((96, 170, 232, 235), (150, 205, 245, 225))
_EYES: Final = ((0.2, 0.185),)  # the one eye the side-view prop.lost_child shows


def ducks() -> Image.Image | None:
    """The duck family facing right, in one picture; the story cuts them apart."""

    path = PictureLibrary().find("company.ducks.png")
    if path is None:
        return None
    try:
        with Image.open(path) as opened:
            family = cut_on_white(opened.convert("RGB"), _DUCKS_WIDE)
    except OSError:
        return None
    if family is None:
        return None
    return crayoned(family, "company/ducks").transpose(Image.Transpose.FLIP_LEFT_RIGHT)


def mother() -> Image.Image | None:
    """The mother of a lost child, when the library holds her picture."""

    return figure("mother")


def lost_child() -> Image.Image | None:
    return figure("lost_child")


def figure(code: str) -> Image.Image | None:
    found = _figure(code)
    return None if found is None else found.copy()


@lru_cache(maxsize=32)
def _figure(code: str) -> Image.Image | None:
    found = PictureLibrary().prop(code)
    if found is None or found.getbbox() is None:
        return None
    return crayoned(found.crop(found.getbbox()), f"company/{code}")


def crayoned(picture: Image.Image, seed: str) -> Image.Image:
    """A library figure given the wax grain of a child's crayon, laid on twice, so it is not
    drawn cleaner than the child's own drawing it stands beside; its outline is kept."""

    texture = _crayon_texture(picture.size, seed, horizontal=False)
    return _textured(_textured(picture.copy(), texture), texture)


def mentioned(said: str) -> tuple[str, ...]:
    """Who of ``PEOPLE`` the words speak of, in the order they are first named."""

    found = [(match.start(), code) for code, (told, _) in PEOPLE.items()
             if (match := told.search(said))]
    return tuple(code for _, code in sorted(found))


def cut_figure(picture: Image.Image) -> Image.Image | None:
    """A figure drawn on white, cut out to what is drawn."""

    found = cut_on_white(picture, 215)
    return None if found is None or found.getbbox() is None else found.crop(found.getbbox())


def hug() -> Image.Image | None:
    """The mother on one knee holding her child: one drawing, as two cannot be made to hug."""

    return figure("hug")


_LEADS: Final = {"father": "bố|ba|cha", "grandmother": "bà|cụ bà", "grandfather": "ông|cụ ông"}


def led_along(said: str, others: tuple[str, ...]) -> str | None:
    """The one among ``others`` the words take along by the hand, as in "đưa bà qua đường"."""

    return next((code for code in others if re.search(
        rf"(dẫn|đưa|dắt|đỡ) ({_LEADS[code]})(?!\w)", said, re.IGNORECASE)), None)


def walk_cells(sheet: Image.Image) -> list[Image.Image] | None:
    """The steps drawn in one row of a walk sheet, or ``None`` for a sheet cut wrongly."""

    found = cells(sheet, 1, _WALK_FRAMES, design_mask)
    return None if found is None else aligned(steadied(found))


def walk_frames(code: str) -> list[Image.Image] | None:
    """The drawn steps of one of the company, when the library holds its sheet: without it
    the still picture rocks along."""

    path = PictureLibrary().find(f"walk.{code}.png")
    if path is None:
        return None
    try:
        with Image.open(path) as opened:
            found = walk_cells(opened)
    except OSError:
        return None
    return None if found is None else [crayoned(cell, f"company/{code}") for cell in found]


def stand_child(layer: Image.Image, child: Image.Image, x: float, ground: float, tall: float,
                walking: float, seconds: float, share: float = 0.0, crying: bool = False,
                turned: bool = False, steps: list[Image.Image] | None = None) -> None:
    """The child at ``x`` with its shadow; it bobs while it walks along. ``share`` draws a
    grown-up instead; ``turned`` mirrors a picture to face the other way; ``steps`` are its
    drawn walk frames."""

    high = max(1, round(tall * (share or _CHILD_TALL)))
    drawn = steps is not None and walking > 0.2
    if steps is not None and drawn:  # the feet keep step with the ground covered
        child = steps[int(abs(x) / (_PACE * high)) % len(steps)]
    sized = child.resize(
        (max(1, round(child.width * high / child.height)), high), Image.Resampling.LANCZOS,
    )
    if crying:
        _tears(sized, seconds)
    if turned:
        sized = sized.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    glow(layer, x, ground - 2, sized.width * 0.5, max(4.0, sized.width * 0.07),
         (40, 35, 30), 0.4, 7)
    step = 0.0 if drawn else math.sin(2 * math.pi * 1.8 * seconds) * walking
    sob = math.sin(2 * math.pi * 2.4 * seconds) if crying else 0.0  # shoulders shake as it sobs
    hand = max(0.0, math.sin(2 * math.pi * seconds / 3.4)) if crying else 0.0  # head dips to wipe
    sized = sized.rotate(
        2.5 * step + 3.2 * sob - 2.5 * hand, resample=Image.Resampling.BICUBIC, expand=True,
    )
    lift = 7 * abs(step) + 4 * abs(sob)
    layer.alpha_composite(
        sized, (round(x - sized.width / 2), round(ground - sized.height - lift)),
    )


def _frown(child: Image.Image) -> None:
    """The smile of the library's child covered with its cheek and turned down."""

    wide, high = child.size
    at = child.getpixel((round(wide * 0.2), round(high * 0.262)))
    draw = ImageDraw.Draw(child)
    draw.ellipse((wide * 0.11, high * 0.279, wide * 0.36, high * 0.338), fill=at)
    draw.arc((wide * 0.13, high * 0.305, wide * 0.31, high * 0.35), 190, 350,
             fill=(186, 56, 52, 255), width=max(2, round(wide * 0.028)))


def _wipe(child: Image.Image, seconds: float) -> None:
    """A fist to the eye now and then, on a sleeve of the child's own colour."""

    wide, high = child.size
    hand = max(0.0, math.sin(2 * math.pi * seconds / 3.4))
    if hand < 0.25:
        return
    skin = child.getpixel((round(wide * 0.2), round(high * 0.262)))
    eye = (wide * _EYES[0][0], high * _EYES[0][1])
    near = 0.5 + 0.5 * hand
    start = (eye[0] + 0.2 * wide, eye[1] + 0.3 * high)
    fist = (start[0] + (eye[0] + 0.03 * wide - start[0]) * near,
            start[1] + (eye[1] + 0.05 * high - start[1]) * near)
    draw = ImageDraw.Draw(child)
    radius = max(3, round(wide * 0.05))
    draw.ellipse((fist[0] - radius, fist[1] - radius, fist[0] + radius, fist[1] + radius),
                 fill=skin, outline=(150, 90, 70, 255), width=1)  # a small fist to the cheek


def _tears(child: Image.Image, seconds: float) -> None:
    """Drops falling from the eye of the library's lost child, whose mouth is turned down."""

    _frown(child)
    _wipe(child, seconds)
    drops = Image.new("RGBA", child.size)
    draw = ImageDraw.Draw(drops)
    radius = max(2.0, child.width * 0.026)
    for number, (across, down) in enumerate(_EYES):
        for i in range(2):
            u = (seconds * 0.8 + i / 2 + number / 4) % 1
            x, y = child.width * across, child.height * (down + 0.11 * u)
            draw.ellipse((x - radius, y - radius * 1.4, x + radius, y + radius * 1.4),
                         fill=(*_WATER[0][:3], round(210 * (1 - u * u))))
    child.alpha_composite(drops)


def trunk_tip(walker: Image.Image) -> tuple[int, int] | None:
    """The highest point at the front of a walker that faces left: a lifted trunk's end."""

    solid = walker.getchannel("A").point(lambda v: 255 if v > 90 else 0)
    box = solid.getbbox()
    if box is None:
        return None
    front = solid.crop((box[0], box[1], box[0] + max(1, (box[2] - box[0]) // 8), box[3]))
    top = front.getbbox()
    if top is None:
        return None
    row = front.crop((0, top[1], front.width, top[1] + 3)).getbbox()
    assert row is not None
    return box[0] + (row[0] + row[2]) // 2, box[1] + top[1]


def trunk_end(walker: Image.Image, share: float = 0.1) -> tuple[int, int] | None:
    """The lowest point at the front (``share`` of its width) of a walker that faces left: a
    hanging trunk's end."""

    solid = walker.getchannel("A").point(lambda v: 255 if v > 90 else 0)
    box = solid.getbbox()
    if box is None:
        return None
    front = solid.crop((box[0], box[1], box[0] + max(1, int((box[2] - box[0]) * share)), box[3]))
    low = front.getbbox()
    if low is None:
        return None
    row = front.crop((0, low[3] - 3, front.width, low[3])).getbbox()
    assert row is not None
    return box[0] + (row[0] + row[2]) // 2, box[1] + low[3]


def sip(picture: Image.Image, end: tuple[int, int], ground: float, strength: float,
        seconds: float) -> None:
    """Water drawn up into a hanging trunk: rings where it dips, drops going up to its end."""

    if strength <= 0:
        return
    water = Image.new("RGBA", picture.size)
    draw = ImageDraw.Draw(water)
    x, top = end
    pool = max(ground - 4, top + 26)
    for i in range(3):
        u = (seconds * 0.9 + i / 3) % 1
        wide = (18 + 62 * u) * strength
        draw.ellipse((x - wide, pool - wide * 0.24, x + wide, pool + wide * 0.24),
                     outline=(*_WATER[0][:3], round(235 * (1 - u))), width=5)
    for i in range(9):
        u = (seconds * 1.6 + i / 9) % 1
        y = pool - (pool - top + 6) * u
        sway = 9 * math.sin(2 * math.pi * (u * 2 + i / 3)) * (1 - u)
        radius = (5 + 3 * (i % 3)) * strength
        draw.ellipse((x + sway - radius, y - radius * 1.3, x + sway + radius, y + radius * 1.3),
                     fill=_WATER[i % 2])
    picture.alpha_composite(water)


def wade(
    picture: Image.Image, behind: Image.Image, walker: Image.Image, level: float,
    seconds: float,
) -> None:
    """``walker`` stands in the water of the place: below a moving waterline the pond painted
    ``behind`` it covers it, its legs only just showing through, with rings round each."""

    alpha = np.asarray(walker.getchannel("A"))
    rows, columns = np.mgrid[0:alpha.shape[0], 0:alpha.shape[1]]
    line = level + 4 * np.sin(columns / 23 + 3.4 * seconds) + 2 * np.sin(columns / 9 - 2 * seconds)
    under = Image.fromarray((((alpha > 0) & (rows >= line)) * 255).astype(np.uint8), "L")
    if under.getbbox() is None:
        return
    deep = np.clip((rows - line) / (_THROUGH_DEEP * alpha.shape[0]), 0.0, 1.0)
    shows = _THROUGH_TOP + (_THROUGH - _THROUGH_TOP) * np.sqrt(deep)
    seen = Image.composite(picture, behind.convert("RGBA"),
                           Image.fromarray((shows * 255).astype(np.uint8), "L"))
    picture.paste(seen, (0, 0), under.filter(ImageFilter.GaussianBlur(1.2)))
    water = Image.new("RGBA", picture.size)
    draw = ImageDraw.Draw(water)
    top = min(max(round(level), 0), walker.height - 1)
    row = list(alpha[top] > 90)
    start = None
    for x, inside in enumerate([*row, False]):  # rings round each leg at the waterline
        if inside and start is None:
            start = x
        elif not inside and start is not None:
            if x - start > 6:
                beat = (seconds / 1.8 + start / 97) % 1
                draw.arc((start - 7, top - 7, x + 7, top + 7), 0, 180,
                         fill=(248, 253, 255, 245), width=5)
                draw.arc((start - 12, top - 4, x + 12, top + 9), 20, 160,
                         fill=(*_WATER[0][:3], 210), width=3)
                reach = 14 + 30 * beat
                draw.arc((start - reach, top - 10 - 6 * beat, x + reach, top + 12 + 8 * beat),
                         15, 165, fill=(236, 248, 255, round(220 * (1 - beat))), width=4)
            start = None
    picture.alpha_composite(water)


def hose_end(walker: Image.Image) -> tuple[int, int] | None:
    """The frontmost point at the middle height of a person that faces left: a held nozzle."""

    solid = walker.getchannel("A").point(lambda v: 255 if v > 90 else 0)
    box = solid.getbbox()
    if box is None:
        return None
    high = box[3] - box[1]
    top = box[1] + round(0.38 * high)
    band = solid.crop((box[0], top, box[2], box[1] + round(0.72 * high)))
    found = band.getbbox()
    if found is None:
        return None
    column = band.crop((found[0], 0, found[0] + 6, band.height)).getbbox()
    assert column is not None
    return box[0] + found[0], top + (column[1] + column[3]) // 2


_HELD_HOSE: Final = (204, 58, 48)  # the colour ``held.firehose`` draws the hose in
_HELD_RIM: Final = (146, 36, 34, 255)
_HELD_SHINE: Final = (232, 110, 96, 255)


def hose_run(picture: Image.Image, layer: Image.Image, corner: tuple[int, int]) -> None:
    """A held hose comes from somewhere: its run along the ground stops (and fades) with the
    person's own picture, so under it, on the frame, it goes on to the picture's edge. ``layer``
    is the person as laid at ``corner``; nothing is drawn when no hose lies behind its feet."""

    box = layer.getchannel("A").getbbox()
    if box is None:
        return
    data = np.asarray(layer.convert("RGBA")).astype(np.int16)
    solid = data[..., 3] > 250
    hose = solid & (np.abs(data[..., :3] - np.array(_HELD_HOSE)).sum(axis=2) < 24)
    high = box[3] - box[1]
    low = box[3] - round(0.09 * high)  # by the feet: the run along the ground
    hose[:low] = False
    xs = np.nonzero(hose)[1]
    head = np.nonzero(solid[box[1]:box[1] + high // 4])[1]
    if xs.size < 0.15 * high or not head.size:
        return
    back = 1 if xs.mean() > head.mean() else -1
    end = int(xs.max() if back > 0 else xs.min())
    at = end - back * round(0.04 * high)
    rows = np.nonzero(solid[low:, at])[0] + low
    if not rows.size:
        return
    middle = (rows.min() + rows.max()) / 2 + corner[1]
    thick = float(min(max(rows.max() - rows.min() + 1, 4), 0.05 * high))
    far = picture.width + 40 if back > 0 else -40
    line = [(float(at + corner[0]), float(middle)), (float(far), float(middle))]
    draw = ImageDraw.Draw(picture)
    draw.line(line, fill=_HELD_RIM, width=round(thick))
    draw.line(line, fill=(*_HELD_HOSE, 255), width=max(1, round(thick) - 2))
    shine = [(x, y - 0.25 * thick) for x, y in line]
    draw.line(shine, fill=_HELD_SHINE, width=max(1, round(0.25 * thick)))


def back_of(walker: Image.Image) -> tuple[int, int] | None:
    """The middle of a walker's back, where it is highest behind its head: where the water a
    trunk throws up comes down. The walker faces left; ``None`` for an empty picture."""

    solid = walker.getchannel("A").point(lambda v: 255 if v > 90 else 0)
    box = solid.getbbox()
    if box is None:
        return None
    x = box[0] + round(_BACK_AT * (box[2] - box[0]))
    column = solid.crop((x, box[1], x + 1, box[3])).getbbox()
    return x, box[1] + (0 if column is None else column[1])


_BACK_AT: Final = 0.64  # of a left-facing walker's length from its front: the middle of its back
_JET: Final = 34  # drops in the air at once
_WATER_RIM: Final = (52, 120, 200)
_OVER_HEAD: Final = 0.24  # of the way to the back: how high over the trunk's end the water goes


def _jet(
    picture: Image.Image, tip: tuple[int, int], onto: tuple[int, int], strength: float,
    seconds: float,
) -> None:
    """One arc of round crayon drops from the trunk's ``tip`` that end where they land, ``onto``
    the back, where a few splash up. No big drop falls on over the body."""

    reach, fall = onto[0] - tip[0], onto[1] - tip[1]
    rise = max(min(_OVER_HEAD * abs(reach), tip[1] - 24.0), 40.0)  # kept in the picture
    # x, y, radius, the way it flies (x, y), shade, how much is seen
    drops: list[tuple[float, float, float, float, float, int, float]] = []
    for i in range(_JET):
        u = (seconds * 0.9 + i / _JET) % 1
        if u > strength:
            continue
        spread = 0.86 + 0.28 * ((i * 7) % 11) / 10
        x = tip[0] + reach * u * (0.94 + 0.06 * spread)
        y = tip[1] - rise * spread * 4 * u * (1 - u) + fall * u * u
        # Small and close at the trunk, fatter and apart as they fly.
        radius = (3.5 + 3.5 * min(1.0, 2 * u)) * (0.75 + 0.5 * ((i * 5) % 7) / 6)
        vx, vy = reach, fall * 2 * u - rise * spread * 4 * (1 - 2 * u)
        way = max(math.hypot(vx, vy), 1e-6)
        drops.append((x, y, radius, vx / way, vy / way, i % 2, min(1.0, 8 * (1 - u))))
    for i in range(8):  # where it lands it splashes up a little
        if strength < 0.98:
            break
        u = (seconds * 2.2 + i / 8) % 1
        side = ((i * 5) % 8 - 3.5) / 3.5
        drops.append((onto[0] + 34 * side * u,
                      onto[1] - 4 - 26 * 4 * u * (1 - u) * (0.6 + 0.4 * abs(side)),
                      3.5, 0.6 * side, -0.8, 1, 1 - u))
    scale = 3  # drawn large and brought down: the drops stay round
    big = Image.new("RGBA", (picture.width * scale, picture.height * scale))
    draw = ImageDraw.Draw(big)
    for x, y, radius, vx, vy, shade, seen in drops:
        # A drop: round in front, drawn out to a point behind, a darker rim round it so the water
        # reads on a pale sky as on dark leaves.
        blue = _WATER[shade]
        for more, fill in ((1.2, (*_WATER_RIM, round(215 * seen))),
                           (0.0, (*blue[:3], round(blue[3] * seen)))):
            cx, cy, r = x * scale, y * scale, (radius + more) * scale
            tail = (cx - 2.4 * r * vx, cy - 2.4 * r * vy)
            sides = [(cx - 0.45 * r * vx + turn * 0.89 * r * vy,
                      cy - 0.45 * r * vy - turn * 0.89 * r * vx) for turn in (1.0, -1.0)]
            draw.polygon([tail, *sides], fill=fill)
            draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=fill)
        r = radius * scale
        gx, gy, glint = x * scale - 0.3 * r, y * scale - 0.3 * r, 0.22 * r
        draw.ellipse((gx - glint, gy - glint, gx + glint, gy + glint),
                     fill=(255, 255, 255, round(220 * seen)))
    picture.alpha_composite(big.resize(picture.size, Image.Resampling.LANCZOS))


def spray(
    picture: Image.Image, tip: tuple[int, int], strength: float, seconds: float,
    *, forward: bool = False, onto: tuple[int, int] | None = None,
) -> None:
    """Water thrown up from the trunk in one arc over its own head, coming down ``onto`` the
    middle of its back to cool it (never onto its face); with ``forward``, shot ahead from a
    nozzle and falling away from who holds it."""

    if strength <= 0:
        return
    if not forward and onto is not None:
        _jet(picture, tip, onto, strength, seconds)
        return
    drops = Image.new("RGBA", picture.size)
    draw = ImageDraw.Draw(drops)
    for i in range(46):
        u = (seconds * 1.3 + i / 46) % 1
        if u > strength:
            continue
        spread = 0.7 + 0.6 * ((i * 7) % 11) / 10
        # Back over the head onto the middle of the back, never onto the head.
        x = tip[0] + (-330 if forward else 420) * u * spread
        rise = (60 if forward else 170) * spread
        y = tip[1] - rise * 4 * u * (1 - u) + (150 if forward else 210) * u * u
        radius = 6 + 5 * ((i * 5) % 7) / 6
        draw.ellipse((x - radius, y - radius * 1.3, x + radius, y + radius * 1.3),
                     fill=_WATER[i % 2])
    picture.alpha_composite(drops)


__all__ = [
    "CHILD", "COMPANIONS", "DUCKS", "led_along", "HUG_TALL", "hug", "LED", "cut_figure", "PEOPLE",
    "mentioned", "SIP", "SPRAY", "ducks", "figure", "lost_child", "mother", "sip", "spray",
    "stand_child", "wade", "trunk_end", "trunk_tip", "walk_cells", "walk_frames", "hose_end",
    "crayoned",
]
