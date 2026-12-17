"""Vehicle traits of the layer renderer: floating on water, the wake and the surge."""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, Final

from PIL import Image, ImageDraw

from sketch2life.domain.layer_scene import LayerScene
from sketch2life.infrastructure.story_video.layers.core.render_shared import Rect

if TYPE_CHECKING:
    from sketch2life.infrastructure.story_video.layers.scene.renderer import LayerRenderer



_BOAT_ROCK: Final = 5.0  # degrees a boat rolls each way on the water
_BOAT_BOB: Final = 6.0  # pixels (at 720 lines) it rises and sinks with the waves

_WAKE: Final = (255, 255, 255)

_SURGE_REFERENCE: Final = 100.0  # acceleration (pixels per s^2 at 1280 wide) counted as full


def _afloat(self: LayerRenderer, ms: float) -> tuple[float, float]:
    """How far a boat is rolled (degrees) and lifted (pixels, down is positive) by the waves
    at this moment of the video. The clock runs on over the cuts, so the rocking never jumps.
    """

    clock = ms / 1000 + self._start_seconds
    roll = .75 * math.sin(2 * math.pi * clock / 2.6) + .25 * math.sin(
        2 * math.pi * clock / 1.1 + .7
    )
    bob = math.sin(2 * math.pi * clock / 1.9 + 1.2)
    return _BOAT_ROCK * roll, _BOAT_BOB * self.size[1] / 720 * bob


def _wake(
    self: LayerRenderer, picture: Image.Image, shown: Rect, ms: float, opacity: float,
) -> None:
    """Short lines on the water behind a boat and under its bow, longer the faster it goes."""

    if opacity <= 0 or shown[2] <= 0 or shown[0] >= self.size[0]:
        return
    unit = self.size[1] / 720
    clock = ms / 1000 + self._start_seconds
    # A boat that crosses the picture leaves a longer wake than one that drifts.
    crossing = (ms < self._entry_end and self._entry is not None) or (
        self._exit is not None and ms > self._exit.start
    )
    going = 1.0 if crossing else .5
    leftward = self._facing == "left" or (
        self._facing is None and self._setting is not None and self._setting.mirrored
    )
    stern, bow = (shown[2], shown[0]) if leftward else (shown[0], shown[2])
    behind = 1 if leftward else -1
    level = shown[3] - .10 * (shown[3] - shown[1])
    draw = ImageDraw.Draw(picture, "RGBA")
    wide = max(1, round(2.5 * unit))
    for index, (gap, length, drop) in enumerate(((6, 46, 0), (22, 34, 9), (2, 26, 17))):
        beat = .5 + .5 * math.sin(2 * math.pi * clock / 1.3 - 1.9 * index)
        reach = unit * length * going * (.55 + .45 * beat)
        start = stern + behind * unit * (gap + 10 * beat)
        y = level + unit * drop
        draw.line(
            (start, y, start + behind * reach, y + unit * 1.5 * math.sin(clock * 3 + index)),
            fill=(*_WAKE, round(170 * opacity * (.45 + .55 * going) * (1 - .35 * beat))),
            width=wide,
        )
    ripple = unit * 16 * (.6 + .4 * math.sin(2 * math.pi * clock / .9))
    draw.line(
        (bow - behind * unit * 4, level + unit * 6, bow - behind * (unit * 4 + ripple),
         level + unit * 6),
        fill=(*_WAKE, round(120 * opacity * going)), width=wide,
    )


def _surge(self: LayerRenderer, scene: LayerScene, ms: float, unit: float) -> float:
    """How hard the car speeds up (positive, to the right) or brakes, -1..1, from its route."""

    def road(at: float) -> float:
        across = self._gesture(scene.motion, at / 1000, unit, 1.0)[0]
        if self._setting is None:
            return across
        return self._way(scene, at)[0] * self.size[0] + across

    step = 150.0
    ahead, now, behind = road(ms + step), road(ms), road(ms - step)
    speeding = (ahead - 2 * now + behind) / (step / 1000) ** 2
    return math.tanh(speeding / (_SURGE_REFERENCE * unit))
