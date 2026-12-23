"""A house on fire: the flames of the library's fire at a window of the house its place shows.

The library's fire burns on logs, which on a street is a campfire that has nothing to do with the
house the words speak of. Where the place's own picture has a house, only the flames are kept and
they come out of one of its windows."""

from __future__ import annotations

from dataclasses import replace
from typing import Final

import numpy as np
from PIL import Image, ImageFilter

from sketch2life.infrastructure.story_video.layers.core.setting import Placed, Setting

FIRE: Final = "small_fire"
# The window that burns, by the code of the place: its middle across and its sill, and how tall
# the flames are, as shares of the place's picture.
_BURNING_WINDOW: Final = {"street_smoke": (0.238, 0.622, 0.2)}
_LOGS_FROM: Final = 0.79  # of the fire's picture: from here down it is logs
_SPECK: Final = 15  # pixels: what of the bark is as warm as a flame is thinner than this


def flames_of(fire: Image.Image) -> Image.Image | None:
    """The flames of a drawn fire without its logs and its smoke, cropped to them; ``None`` when
    it has no flames to tell apart."""

    picture = fire.convert("RGBA")
    data = np.asarray(picture).astype(np.int16)
    rows = np.arange(picture.height)[:, None]
    warm = (data[..., 3] > 40) & (data[..., 0] > 185) & (data[..., 0] - data[..., 2] > 70)
    warm &= rows < _LOGS_FROM * picture.height
    mask = Image.fromarray((warm * 255).astype(np.uint8))
    speck = max(3, round(_SPECK * picture.width / 1178) | 1)
    mask = mask.filter(ImageFilter.MaxFilter(speck)).filter(ImageFilter.MinFilter(speck))
    mask = mask.filter(ImageFilter.MinFilter(speck)).filter(ImageFilter.MaxFilter(speck))
    box = mask.getbbox()
    if box is None:
        return None
    alpha = np.minimum(np.asarray(mask.filter(ImageFilter.GaussianBlur(1))), data[..., 3])
    picture.putalpha(Image.fromarray(alpha.astype(np.uint8)))
    return picture.crop(box)


def on_the_house(setting: Setting, place: str) -> Setting:
    """``setting`` with its fire at the window of the house that ``place`` shows, where the hose
    is then turned; a place with no such house keeps its fire as it is."""

    spot = _BURNING_WINDOW.get(place)
    if spot is None or not any(thing.name == FIRE for thing in setting.things):
        return setting
    width, height = setting.size
    left, top, _right, _bottom = setting._window(0.0)
    middle = (spot[0] * width - left) * setting.zoom
    sill = (spot[1] * height - top) * setting.zoom
    tall = max(8, round(spot[2] * height * setting.zoom))
    things: list[Placed] = []
    for thing in setting.things:
        flames = flames_of(thing.picture) if thing.name == FIRE else None
        if flames is not None:
            shown = flames.resize(
                (max(8, round(flames.width * tall / flames.height)), tall),
                Image.Resampling.LANCZOS,
            )
            thing = replace(thing, picture=shown, hung=True, corner=(
                round(middle - shown.width / 2), round(sill - tall)))
        things.append(thing)
    return replace(setting, things=tuple(things))
