"""Swimmer traits of the layer renderer: the body wave, the float through the water, the calm of
a swimmer told to stay, and the fin and tail beat in a scene.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, Final

from PIL import Image

from sketch2life.infrastructure.story_video.layers.core.bend import TAIL_SECONDS
from sketch2life.infrastructure.story_video.layers.core.setting import Setting
from sketch2life.infrastructure.story_video.layers.families.swimmer.body_wave import (
    BODY_WAVE,
    undulating,
)

if TYPE_CHECKING:
    from sketch2life.infrastructure.story_video.layers.scene.renderer import LayerRenderer

STAY_CALM: Final = .18  # a swimmer told to stay keeps this share of its bob and its tilt


def _swum(
    self: LayerRenderer, layer: Image.Image, seconds: float, setting: Setting | None,
    strength: float, envelope: float,
) -> Image.Image:
    """The whole body swims, also when no tail could be cut. The caller asks only for a swimmer
    that faces left or right."""

    assert self._facing is not None
    clock = seconds + (self._start_seconds if setting is not None else 0.0)
    return undulating(
        layer, self._facing, BODY_WAVE * self._subject.height * strength * envelope,
        2 * math.pi * clock / TAIL_SECONDS,
    )


def _swim_float(
    self: LayerRenderer, seconds: float, unit: float, amount: float,
) -> tuple[float, float, float]:
    """A swimmer floating: drifting to and fro (not in a scene), rising and tilting with a wave."""

    phase = 2 * math.pi * seconds / 2.15
    across = 0.0 if self._setting else 55 * unit * math.sin(phase / 2)
    wave = amount * math.sin(phase)
    return amount * across, 15 * unit * wave, 3 * wave


def _fin_beat(self: LayerRenderer, seconds: float, strength: float) -> tuple[float, float]:
    """In a scene the fins and the tail beat on the video's clock and never stop."""

    seconds += self._start_seconds
    strength = 0.45 + 0.55 * strength
    return seconds, strength
