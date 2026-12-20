"""A side-on railway drawn in crayon, with the near rail under the wheels."""

import io
import math
from collections.abc import Sequence
from dataclasses import replace
from typing import Final

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from sketch2life.infrastructure.story_video.layers.core.parts import PartMask
from sketch2life.infrastructure.story_video.layers.core.picture_library import PictureLibrary
from sketch2life.infrastructure.story_video.layers.core.ride_world import cut_on_white
from sketch2life.infrastructure.story_video.layers.core.setting import Placed


def beyond_tracks(thing: Placed, size: tuple[int, int], ground: float) -> Placed:
    if thing.name in ("cloud", "rainbow", "raindrops"):
        return thing
    picture = thing.picture
    bounds = picture.getchannel("A").getbbox()
    if bounds is None:
        return thing
    sprite = picture.crop(bounds)
    tall, back = _BEYOND.get(thing.name, (.18, .19))
    sprite.thumbnail((size[0], max(1, round(tall * size[1]))), Image.Resampling.LANCZOS)
    sprite = _grounded(sprite)
    left = thing.corner[0] + (bounds[0] + bounds[2] - sprite.width) // 2
    left = min(max(left, 0), size[0] - sprite.width)  # wholly in the picture, never cut by its edge
    foot = min(thing.corner[1] + bounds[3], round((ground - back) * size[1]))
    return replace(thing, picture=sprite, corner=(left, foot - sprite.height), front=False)


# What stands beyond the rails: (its height, how far behind the near rail its foot is), as shares
# of the frame. A stall the train comes to is large and near the line, where it can be read.
_BEYOND = {"market_stall": (.34, .1)}


def _grounded(sprite: Image.Image) -> Image.Image:
    """The thing with a soft shadow under its foot, so it stands on the grass, not over it."""

    pad = max(2, sprite.height // 18)
    out = Image.new("RGBA", (sprite.width, sprite.height + pad))
    shadow = Image.new("RGBA", out.size)
    ImageDraw.Draw(shadow).ellipse(
        (sprite.width * .06, sprite.height - pad, sprite.width * .94, sprite.height + pad),
        fill=(60, 70, 40, 70))
    out.alpha_composite(shadow)
    out.alpha_composite(sprite, (0, 0))
    return out.crop((0, 0, sprite.width, sprite.height + pad // 2))


# Places whose library plate already lays rails under the wheels.
RAILED: Final = frozenset({"railway"})
_RAIL: Final = 0.011  # the near rail's height, of the frame's
_FAR_RAIL: Final = 0.045  # the far rail lies this far above the near one, of the frame's height
_SLEEPER: Final = (0.055, 0.016)  # a sleeper's spacing and height, of the frame's width, height
_STEEL: Final = (150, 150, 152)
_STEEL_DARK: Final = (82, 80, 78)
_WOOD: Final = (140, 96, 62)


def draw_tracks(picture: Image.Image, contact: int, shift: int = 0,
                place: str | None = None) -> None:
    """A train runs on rails in every scene: the near rail's top at ``contact`` (where its
    wheels touch), the far rail a little above and sleepers across both, in crayon, scrolled by
    ``shift``. A plate that lays its own rails (``RAILED``) is left as it is."""

    if place in RAILED:
        return
    width, height = picture.size
    rail = max(3, round(_RAIL * height))
    far = contact - round(_FAR_RAIL * height)
    step = max(12, round(_SLEEPER[0] * width))
    sleeper = max(3, round(_SLEEPER[1] * height))
    draw = ImageDraw.Draw(picture)
    for x in range(-step - (shift % step), width + step, step):
        draw.polygon([(x, contact + rail + sleeper), (x + 0.5 * step, contact + rail + sleeper),
                      (x + 0.62 * step, far - 1), (x + 0.24 * step, far - 1)], fill=_WOOD)
    for top, tall in ((far, max(2, rail // 2)), (contact, rail)):
        draw.rectangle((0, top, width, top + tall), fill=_STEEL)
        draw.line([(0, top + tall), (width, top + tall)], fill=_STEEL_DARK,
                  width=max(1, tall // 3))


def rail_glow(picture: Image.Image, contact: int, seconds: float) -> None:
    """A soft yellow glow along both rails that breathes: the rails the words point at."""

    width, height = picture.size
    far = contact - round(_FAR_RAIL * height)
    rail = max(3, round(_RAIL * height))
    pulse = 0.55 + 0.45 * math.sin(math.tau * seconds / 1.4)
    glow = Image.new("L", picture.size, 0)
    ink = ImageDraw.Draw(glow)
    for top, tall in ((far, max(2, rail // 2)), (contact, rail)):
        ink.rectangle((0, top - 2, width, top + tall + 2), fill=255)
    glow = glow.filter(ImageFilter.GaussianBlur(max(3, 0.012 * height)))
    glow = glow.point(lambda value: round(value * 0.8 * pulse))
    picture.paste((255, 214, 64), (0, 0), glow)


def train_kind(label: str, picture: Image.Image) -> str:
    if any(name in label.casefold() for name in ("cao tốc", "tàu nhanh", "bullet train", "high-speed", "high speed")):
        return "high_speed_train"
    if any(name in label.casefold() for name in ("hơi nước", "steam")):
        return "train"
    ink = np.asarray(picture.getchannel("A")) > 110
    height, width = ink.shape
    # The boiler and raised cab make a steam locomotive tall; a continuous low
    # body and tapered nose are characteristic of a high-speed drawing.
    if width > 2.65 * height and ink[:max(1, height // 3)].sum(axis=1).max() > .38 * width:
        return "high_speed_train"
    return "train"


def has_wagons(picture: Image.Image, masks: Sequence[PartMask]) -> bool:
    """Find a carriage body separated by empty space above its coupling."""
    return train_has_carriages(picture.getchannel("A"), masks)


def train_has_carriages(alpha: Image.Image, masks: Sequence[PartMask] = ()) -> bool:
    bounds = alpha.getbbox()
    if bounds is None:
        return False
    ink = np.asarray(alpha.crop(bounds)) > 110
    height, width = ink.shape
    wheels = [part.mask.getbbox() for part in masks if part.concept == "wheel"]
    wheels = [box for box in wheels if box is not None]
    deck = min((box[1] - bounds[1] for box in wheels), default=round(.82 * height))
    band = ink[round(.46 * deck):max(1, deck)]
    if not band.size:
        return False
    profile = band.mean(axis=0)
    for x in np.flatnonzero(profile < .24):
        if (width * .19 < x < width * .81
                and np.count_nonzero(profile[:x] > .30) > width * .15
                and np.count_nonzero(profile[x:] > .30) > width * .15):
            return True
    return False


def wagon_art(cut: bytes, kind: str, designer: object | None) -> Image.Image | None:
    """Try a redraw of one matching wagon, followed by reviewed library art."""
    ask = getattr(designer, "wagon", None)
    if ask is not None:
        found = []
        def accept(data: bytes) -> bool:
            try:
                with Image.open(io.BytesIO(data)) as opened:
                    sprite = cut_on_white(opened, 220)
            except (OSError, ValueError):
                return False
            if sprite is None or not .23 <= sprite.height / sprite.width <= .85:
                return False
            found.append(sprite)
            return True
        ask(cut, kind=kind, accept=accept)
        if found:
            return found[-1]
    return PictureLibrary(subject="train").prop(f"{kind}_wagon")


def _wagon_wheels(art: Image.Image) -> list[tuple[float, float, float, float]]:
    """The middle and the two half-sizes (across, up) of each dark wheel at the foot of a wagon's
    picture: the picture is squeezed to the wagon's size, so a round wheel may be an oval."""

    data = np.asarray(art.convert("RGBA"), dtype=np.float32)
    dark = (data[..., 3] > 128) & (data[..., :3].mean(axis=2) < 80)
    dark[: int(0.55 * dark.shape[0])] = False
    columns = np.nonzero(dark.any(axis=0))[0]
    if not len(columns):
        return []
    found = []
    for run in np.split(columns, np.nonzero(np.diff(columns) > 2)[0] + 1):
        rows = np.nonzero(dark[:, run[0]:run[-1] + 1].any(axis=1))[0]
        across = (run[-1] - run[0] + 1) / 2
        if across >= 2 and len(rows):
            found.append((float(run[0] + run[-1]) / 2, float(rows.min() + rows.max()) / 2,
                          float(across), float(rows.max() - rows.min() + 1) / 2))
    return found


def _turn_wheels(
    picture: Image.Image, corner: tuple[int, int],
    wheels: list[tuple[float, float, float, float]], angle: float,
) -> None:
    """A wagon's wheels, turned: a pale spoke through each hub, so its rolling can be seen
    (a plain black disc looks the same however far it has turned)."""

    draw = ImageDraw.Draw(picture)
    for cx, cy, across, up in wheels:
        x, y = corner[0] + cx, corner[1] + cy
        dx, dy = 0.7 * across * math.cos(angle), 0.7 * up * math.sin(angle)
        thick = max(1, round(0.2 * across))
        draw.line((x - dx, y - dy, x + dx, y + dy), fill=(176, 176, 182), width=thick)
        draw.line((x - dy * across / up, y + dx * up / across, x + dy * across / up,
                   y - dx * up / across), fill=(176, 176, 182), width=thick)


def draw_wagons(
    picture: Image.Image, engine: tuple[float, float, float, float], faces_left: bool,
    *, kind: str = "train", art: Image.Image | None = None, ran: float = 0.0,
) -> None:
    left, top, right, bottom = engine
    width = max(8, min(round((right - left) * .33), picture.width // 9))
    streamlined = kind == "high_speed_train"
    height = max(8, round((bottom - top) * (.85 if streamlined else .48)))
    finished = art.resize((width, height), Image.Resampling.LANCZOS) if art else None
    direction = 1 if faces_left else -1
    hitch = right if faces_left else left
    gap = max(4, width // 9)
    wheels = _wagon_wheels(finished) if finished is not None else []
    for _wagon in range(2):
        end = hitch + direction * gap
        x = round(end if faces_left else end - width)
        y = round(bottom - height)
        if finished is None:  # no wagon picture: reported missing, none is drawn
            PictureLibrary(subject="train").note_missing(f"prop.{kind}_wagon")
            return
        # A coupling between the two cars: a dark bar with its ends on the buffers.
        bar = sorted((hitch - direction * max(2, width // 40), end + direction * 2))
        level = y + round(0.72 * height)
        thick = max(2, height // 14)
        ImageDraw.Draw(picture).rectangle(
            (bar[0], level - thick // 2, bar[1], level + thick // 2),
            fill=(70, 70, 76), outline=(40, 40, 46),
        )
        picture.paste(finished, (x, y), finished)
        for wheel in wheels:  # rolling: as far round as the ground has gone by
            _turn_wheels(picture, (x, y), [wheel], (-1 if faces_left else 1) * ran / wheel[3])
        hitch = end + direction * width
