"""A redrawn subject turns to show its other views: all round as it steps out of the drawing,
and a road vehicle again while it stands in a drawn scene.

A told ride has its own turns (``ride_story``). This is for the scenes outside one: the vehicle
is seen from the side while it moves, and while it waits it turns to three quarters and to the
front and back again. It works from whichever views the vehicle has, so it fits any drawing.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Final

from PIL import Image

from sketch2life.infrastructure.story_video.layers.core.ride_world import smooth

_TURNS: Final = (
    (0.34, "three_quarter_front"), (0.46, "front"),
    (0.62, "three_quarter_front"), (0.74, "side"),
)
_SPINS: Final = (  # the fullest look round first; a shorter one when there is less time
    ("three_quarter_front", "front", "three_quarter_front", "side", "three_quarter_rear", "side"),
    ("three_quarter_front", "front", "three_quarter_front", "side"),
    ("three_quarter_front", "front", "side"),
    ("front", "side"),
    ("three_quarter_front", "side"),
)
_VIEW_SECONDS: Final = 0.38  # a view is held at least this long, or the turn flickers
_PRESS: Final = 0.25  # the share of a view's time it is pressed narrow at each swap
_TURN_MS: Final = 220.0


def view_at(views: Mapping[str, Image.Image], ms: float, duration_ms: float) -> tuple[str, float]:
    """The view that shows at ``ms`` and the share of its width it is drawn at: a turn is
    pressed narrow, which hides the swap."""

    name, across = "side", 1.0
    for at, after in _TURNS:
        if after != "side" and after not in views:
            continue
        moment = at * duration_ms
        if ms < moment - _TURN_MS:
            break
        if after == name:
            continue
        if ms < moment:
            return name, 1.0 - 0.45 * smooth(moment - _TURN_MS, moment, ms)
        name = after
        across = 0.55 + 0.45 * smooth(moment, moment + _TURN_MS, ms)
    return name, across


def _looks(
    views: Mapping[str, Image.Image], seconds: float | None, rear: bool = True
) -> list[str]:
    """The views of one look round, ending on the side: as many as ``seconds`` leave time for."""

    if not rear:  # something is coupled on behind it: it never shows its back
        views = {name: view for name, view in views.items() if name != "three_quarter_rear"}

    for spin in _SPINS:
        steps: list[str] = []
        for name in spin:
            if (name == "side" or name in views) and (not steps or steps[-1] != name):
                steps.append(name)
        if len(steps) < 2:
            continue
        if seconds is None or len(steps) * _VIEW_SECONDS <= seconds:
            return steps
    return []


def spun(
    layer: Image.Image, views: Mapping[str, Image.Image], phase: float, *, faces_right: bool,
    seconds: float | None = None, rear: bool = True,
) -> Image.Image:
    """``layer`` one full look round as ``phase`` goes from 0 to 1: three quarters and front,
    back to the side, then three quarters from behind, turned the other way.

    ``seconds`` is how long the look round lasts: a short one shows fewer views, each long
    enough to be seen. Every swap is hidden by pressing both views narrow, the side view it
    starts from too, and it ends on the side view at its full width. ``rear`` is False for a
    subject that pulls something (an engine with its wagons), which cannot turn its back.
    """

    steps = _looks(views, seconds, rear)
    if not 0.0 < phase < 1.0 or not steps:
        return layer
    position = phase * len(steps)
    at, within = min(int(position), len(steps) - 1), position % 1.0
    name = steps[at]
    opened, closing = within / _PRESS, (1.0 - within) / _PRESS
    if at == 0:  # the side view it stood in goes narrow first, then the new view opens
        if within < _PRESS:
            name, opened, closing = "side", 1.0, 1.0 - opened
        else:
            opened -= 1.0
    if at == len(steps) - 1:
        closing = 1.0
    across = 0.6 + 0.4 * min(1.0, max(opened, 0.0), max(closing, 0.0))
    if name == "side" and across >= 0.999:
        return layer
    mirrored = faces_right != (name == "three_quarter_rear")
    return _posed(layer, views, name, across, mirrored=mirrored and name != "side")[0]


def turned(
    layer: Image.Image, views: Mapping[str, Image.Image], ms: float, duration_ms: float,
    *, faces_right: bool,
) -> tuple[Image.Image, int]:
    """``layer`` with the vehicle in the view of this moment, standing on the same ground, and
    how far left of the old layer the new one begins."""

    name, across = view_at(views, ms, duration_ms)
    if name == "side" and across >= 0.999:
        return layer, 0
    return _posed(layer, views, name, across, mirrored=faces_right and name != "side")


def _posed(
    layer: Image.Image, views: Mapping[str, Image.Image], name: str, across: float,
    *, mirrored: bool,
) -> tuple[Image.Image, int]:
    box = layer.getchannel("A").getbbox()
    if box is None:
        return layer, 0
    left, top, right, bottom = box
    if name == "side":
        shown = layer.crop(box)
    else:
        whole = views[name].convert("RGBA")
        shown = whole.crop(whole.getchannel("A").getbbox())
        tall = bottom - top
        shown = shown.resize(
            (max(1, round(shown.width * tall / shown.height)), tall), Image.Resampling.LANCZOS)
        if mirrored:
            shown = shown.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    wide = max(1, round(shown.width * across))
    shown = shown.resize((wide, shown.height), Image.Resampling.LANCZOS)
    spare = max(0, (wide - layer.width + 1) // 2)
    canvas = Image.new("RGBA", (layer.width + 2 * spare, layer.height))
    canvas.alpha_composite(shown, (max(0, spare + (left + right - wide) // 2), top))
    return canvas, spare
