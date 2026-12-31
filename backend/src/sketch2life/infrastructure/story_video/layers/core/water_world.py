"""The bed of the water a swimmer goes over: one long painted place that goes by in depths."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

import numpy as np
from PIL import Image, ImageEnhance, ImageFilter

from sketch2life.infrastructure.story_video.layers.core.ride_world import _looped

if TYPE_CHECKING:
    from sketch2life.infrastructure.story_video.layers.core.setting import Placed

_FAR_PACE: Final = 0.5  # how fast the far water goes by, of the pace of the bed under the things
_CURRENT: Final = 7.0  # pixels a second the water carries the world on by itself
_LONGEST: Final = 60.0  # seconds: longer than any story
_BED_FROM: Final = 0.66  # of the height: below this the plate shows the open bed
_THINGS_AT: Final = 0.93  # the row where the things of the story stand: they go with the bed
_NEAR_PACE: Final = 1.6
_JOIN_SOFT: Final = 48  # columns each way of the join over which the bed goes over
_NEAR_TALL: Final = 0.42  # of the height, the most of it below the picture's edge
_NEAR_SHOWN: Final = 0.62
_NEAR_EVERY: Final = 1.35  # of the width


@dataclass(frozen=True, slots=True)
class SwimWay:
    """The part of a swimmer's way that one scene shows."""

    things: tuple[Placed, ...]  # where each lies in the picture when the way begins
    way: int  # 1: the bed goes by to the right (it swims to the left)
    gone: tuple[float, float]  # how far the bed has gone by, in pixels: at the start, at the end
    centre: tuple[float, float]  # the swimmer's middle across the picture
    level: tuple[float, float]  # ... and down it
    begins: float  # the share of the scene after which it sets off (an opening comes first)
    goal: str | None
    whole: float  # how far the bed goes by in the whole story

    def share(self, moment: float) -> float:
        """How much of this scene's way is done at ``moment`` (0-1 of the scene): it gathers way
        and slows down gently, and is there a little before the scene ends."""

        done = min(max((moment - self.begins) / max(0.94 - self.begins, 0.05), 0.0), 1.0)
        return done * done * (3 - 2 * done)

    def pace(self, moment: float) -> float:
        done = min(max((moment - self.begins) / max(0.94 - self.begins, 0.05), 0.0), 1.0)
        return 4 * done * (1 - done)

    def along(self, share: float) -> float:
        return self.gone[0] + (self.gone[1] - self.gone[0]) * share

    def at(self, share: float) -> tuple[float, float]:
        return (
            self.centre[0] + (self.centre[1] - self.centre[0]) * share,
            self.level[0] + (self.level[1] - self.level[0]) * share,
        )


class WaterWorld:
    """``plate`` as the picture shows it, laid end to end, its far water slower than its bed."""

    def __init__(self, plate: Image.Image, way: SwimWay) -> None:
        self.size = plate.size
        self.way = way.way
        wide, tall = plate.size
        rows = (np.arange(tall) + 0.5) / tall
        climb = (1.0 - _FAR_PACE) / (_THINGS_AT - _BED_FROM)
        self.pace = _FAR_PACE + climb * np.maximum(rows - _BED_FROM, 0.0)
        self.bed = int(_BED_FROM * tall)
        room = int((way.whole + _CURRENT * _LONGEST) * float(self.pace[-1])) + wide + 4
        self.long = _looped(np.asarray(plate.convert("RGB")), room, _JOIN_SOFT)
        self.room = self.long.shape[1] - wide - 2
        weed = max(way.things, key=lambda thing: thing.picture.height, default=None)
        self.near = None if weed is None else _near(weed.picture, tall)
        self.whole = way.whole

    def _starts(self, gone: float) -> np.ndarray:
        """The column of the long picture at the left edge, for every row."""

        ahead: np.ndarray = self.pace * gone
        if self.way > 0:  # it goes by to the right: the way ahead lies to the left
            ahead = self.room - ahead
        starts: np.ndarray = np.clip(ahead, 0.0, self.room)
        return starts

    def start(self, row: int, gone: float, seconds: float = 0.0) -> float:
        """The column of the long picture at the left edge of ``row``."""

        row = min(max(row, 0), self.size[1] - 1)
        return float(self._starts(gone + _CURRENT * min(seconds, _LONGEST))[row])

    def behind(self, gone: float, seconds: float = 0.0,
               shore: int | None = None) -> Image.Image:
        """The world ``gone`` along the way. The water carries it on a little by itself as
        ``seconds`` pass, and from the row ``shore`` down it ripples."""

        wide, tall = self.size
        starts = self._starts(gone + _CURRENT * min(seconds, _LONGEST))
        if shore is not None and shore < tall:
            rows_down = np.arange(tall - shore, dtype=np.float64)
            depth = rows_down / max(tall - shore, 1)
            swell = (0.8 + 3.2 * depth) * np.sin(rows_down * 0.23 - seconds * 4.2)
            swell *= np.minimum(rows_down / 12.0, 1.0)  # the shore line holds still
            starts = starts.copy()
            starts[shore:] = np.clip(starts[shore:] + swell, 0.0, self.room)
        whole = np.floor(starts).astype(int)
        part = np.round((starts - whole) * 256).astype(np.uint16)
        columns = whole[:, None] + np.arange(wide)[None, :]
        rows = np.arange(tall)[:, None]
        here = self.long[rows, columns].astype(np.uint16)
        there = self.long[rows, columns + 1].astype(np.uint16)
        blend = part[:, None, None]
        mixed = ((here * (256 - blend) + there * blend) >> 8).astype(np.uint8)
        return Image.fromarray(mixed, "RGB")

    def before(self, picture: Image.Image, gone: float) -> None:
        """Weed that stands close before the picture and goes by fastest of all."""

        if self.near is None:
            return
        wide, tall = self.size
        top = tall - round(_NEAR_SHOWN * self.near.height)
        # At the end of the way one stands in the corner behind the swimmer.
        last = 0.93 * wide if self.way > 0 else 0.07 * wide
        across = last - self.way * _NEAR_PACE * (self.whole - gone)
        for passed in range(8):  # those further on have gone by already
            left = round(across + passed * self.way * _NEAR_EVERY * wide - self.near.width / 2)
            if -self.near.width < left < wide:
                picture.paste(self.near, (left, top), self.near)


def _near(weed: Image.Image, tall: int) -> Image.Image:
    box = weed.getchannel("A").getbbox() or (0, 0, *weed.size)
    cut = weed.crop(box)
    height = round(_NEAR_TALL * tall)
    big = cut.resize((max(1, round(cut.width * height / cut.height)), height),
                     Image.Resampling.LANCZOS)
    alpha = big.getchannel("A")
    dim = ImageEnhance.Brightness(big.convert("RGB")).enhance(0.62).convert("RGBA")
    dim.putalpha(alpha)
    return dim.filter(ImageFilter.GaussianBlur(max(1.0, tall / 420)))
