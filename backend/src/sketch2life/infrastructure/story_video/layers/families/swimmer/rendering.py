"""Swimmer traits of the layer renderer: the body wave, the float through the water, the calm of
a swimmer told to stay, and the fin and tail beat in a scene.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, Final

from PIL import Image

from sketch2life.infrastructure.story_video.layers.families.swimmer import rig_swim
from sketch2life.infrastructure.story_video.layers.families.swimmer.body_wave import (
    BODY_WAVE,
    undulating,
)

if TYPE_CHECKING:
    from sketch2life.infrastructure.story_video.layers.scene.renderer import LayerRenderer

STAY_CALM: Final = .45  # a swimmer told to stay keeps this share of its bob and its tilt
_DRIFT: Final = 40  # how far a swimmer in a place swims to and fro, in units


def _swum(
    self: LayerRenderer, layer: Image.Image, seconds: float, strength: float, limit: float,
) -> Image.Image:
    """Keep a small wave at rest, even when no separate tail could be cut."""
    clock = seconds + self._start_seconds
    if rig_swim.usable(self.rig):
        # The fixed joints of the drawing drive the swim: the whole fish is one warped picture.
        pace = getattr(self, "_swim_pace", 0.0)
        wanted = (0.5 + 0.5 * min(max(strength, 0.0), 1.0)) * (0.8 + 0.2 * pace)
        # A tail flick the words tell ('quẫy đuôi') is a big, clear wave.
        wanted = min(1.6, wanted + 0.9 * getattr(self, "_gestures_now", {}).get("wag", 0.0))
        before = getattr(self, "_swim_amount", None)
        last = getattr(self, "_swim_clock", None)
        if before is not None and last is not None and 0 <= clock - last < 0.2:
            wanted = before + (wanted - before) * min(1.0, 5 * (clock - last) + 0.02)
        self._swim_amount, self._swim_clock = wanted, clock
        body = getattr(self, "_swim_body", None)
        if body is None:
            body = self._swim_body = rig_swim.filled(self._subject)
        return rig_swim.swum(body, self.rig, self._facing or "left", clock, wanted)
    amplitude = BODY_WAVE * self._subject.height * (0.45 + 0.55 * strength) * max(limit, .5)
    return undulating(
        layer, self._facing or "right", amplitude,
        2 * math.pi * clock * 1.45,
    )


def _swim_float(
    self: LayerRenderer, seconds: float, unit: float, amount: float,
) -> tuple[float, float, float]:
    """A swimmer floating: drifting to and fro (not in a scene), rising and tilting with a wave."""

    phase = 2 * math.pi * seconds / 2.15
    # In a place it does not hang in the middle: it swims slowly to and fro in front of it.
    across = (_DRIFT if self._setting else 55) * unit * math.sin(phase / 2)
    if self._swim_target() is not None or getattr(self._setting, "swim", None) is not None:
        across = 0.0  # it swims to a thing and stays beside it: no to and fro
    wave = amount * math.sin(phase)
    return amount * across, 15 * unit * wave, 3 * wave


def _fin_beat(self: LayerRenderer, seconds: float, strength: float) -> tuple[float, float]:
    """In a scene the fins and the tail beat on the video's clock and never stop."""

    seconds += self._start_seconds
    strength = 0.45 + 0.55 * strength
    return seconds, strength
