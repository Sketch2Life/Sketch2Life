"""A clean 2D crayon redraw of a cut vehicle: one side view on plain white.

Only the cut subject goes to Gemini (alone on white: no page, no other objects, no names or
metadata), so this is off by default and only a guarded client can make it. Only the side view is
asked for: the lights, the turning wheels, the slope and the movement are all drawn by code. The
caller checks each answer against the cut; a redraw that is not faithful enough is asked for once
more, within the cost cap. Over the cap, or on any failure, there is no design and the cut is used.
"""

from __future__ import annotations

import hashlib
import logging
from collections.abc import Callable, Collection
from typing import TYPE_CHECKING, Final

from .client import RetryablePaintingError
from .guard import Adapter
from .painter import as_png

if TYPE_CHECKING:
    from .client import GeminiClient

_LOG = logging.getLogger(__name__)
ATTEMPTS: Final = 2  # the first redraw and one retry when it is not faithful enough
INSTRUCTION: Final = (
    "Redraw this cut-out vehicle as one clean 2D children's crayon illustration. Stay faithful "
    "to it: at least 85% the same. Keep exactly the same hues and where each colour is, the "
    "same silhouette and proportions, the same number and layout of windows, doors, wheels and "
    "lights. Do not restyle, add or remove anything. Exact side view, facing the same way, whole "
    "vehicle visible and centred. Clean even crayon fill, round dark tyres, evenly coloured "
    "windows. Plain pure white background. No road, no ground line, no shadow, no sky, no "
    "people, no text, no border, no white sticker outline."
)


_SAME: Final = (
    "It is the same vehicle: exactly the same hues and where each colour is, the same windows "
    "and lights. Clean even crayon fill, round dark tyres. Plain pure white background. No "
    "road, no ground line, no shadow, no sky, no people, no text, no border."
)
VIEWS: Final = {
    "front": "Draw the vehicle in this picture seen straight from the front. " + _SAME,
    "three_quarter_front": (
        "Draw the vehicle in this picture in a three-quarter front view, its front turned "
        "towards the left. " + _SAME
    ),
    "rear": (
        "Draw the vehicle in this picture seen straight from behind, with two red rear lamps. "
        + _SAME
    ),
}
LIVING_INSTRUCTION: Final = (
    "Redraw this cut-out figure as one clean 2D children's crayon illustration. Stay faithful "
    "to it: at least 85% the same. Keep exactly the same hues and where each colour is, the "
    "same silhouette and proportions, the same pose, face, clothes, markings and number of "
    "limbs. Do not restyle, add or remove anything. Facing the same way, the whole figure "
    "visible and centred, feet level at the bottom, every leg and arm clearly apart. Closed "
    "outline, clean even crayon fill. Plain pure white background. No ground line, no shadow, "
    "no scenery, no other figures, no text, no border, no white sticker outline."
)
_SAME_LIVING: Final = (
    "It is the same character: exactly the same hues and where each colour is, the same face, "
    "clothes and markings. The whole figure standing, feet level at the bottom. Clean even "
    "crayon fill, closed outline. Plain pure white background. No ground line, no shadow, no "
    "scenery, no other figures, no text, no border."
)
LIVING_VIEWS: Final = {
    "front": "Draw the character in this picture seen straight from the front. " + _SAME_LIVING,
    "three_quarter_front": (
        "Draw the character in this picture in a three-quarter front view, turned towards the "
        "left. " + _SAME_LIVING
    ),
    "rear": "Draw the character in this picture seen straight from behind. " + _SAME_LIVING,
}
_STYLE: Final = (
    "Children's crayon illustration, flat soft colours. No vehicles, no people, no animals, "
    "no text, no border."
)
SCENERY: Final = {
    "road": (
        "A wide side view of a countryside: a straight level grey road with a dashed line "
        "across the whole picture in the lower part, green grass, gentle hills, blue sky. "
        + _STYLE,
        "16:9",
    ),
    "bridge": (
        "A wide side view of a countryside: a straight level grey road with a dashed line "
        "across the whole picture in the lower part, crossing a river on a low stone bridge "
        "with three arches and a wooden rail, green grass, blue sky. " + _STYLE,
        "16:9",
    ),
    "house": (
        "One small cosy cottage with a red roof, a chimney, a door and a window on plain pure "
        "white. " + _STYLE,
        "4:3",
    ),
    "sunset": (
        "A wide side view of a countryside at sunset: a straight level grey road with a dashed "
        "line across the whole picture in the lower part, low orange sun at the upper right, "
        "warm evening sky, fields and hills. " + _STYLE,
        "16:9",
    ),
    "road_to_sun": (
        "A straight grey road seen from behind, running from the bottom centre to a point on "
        "the horizon in the exact middle of the picture, towards a setting sun, green fields "
        "both sides, orange evening sky. " + _STYLE,
        "16:9",
    ),
    "tree": ("One round green tree with a brown trunk on plain pure white. " + _STYLE, "1:1"),
    "cloud": ("One fluffy pale blue cloud on plain pure white. " + _STYLE, "4:3"),
    "obstacle": (
        "One fallen brown tree branch with a few green leaves, lying flat, on plain pure "
        "white. " + _STYLE,
        "4:3",
    ),
}


_PLACE_STYLE: Final = (
    "Children's wax-crayon illustration, flat soft colours, visible strokes, side view like a "
    "stage, the lower third is flat empty ground where one character can stand and walk. No "
    "people, no animals, no vehicles, no text, no border."
)
WALKER_SCENERY: Final = {
    "meadow": "Sunny grass meadow with a few trees and gentle hills. No road.",
    "garden_path": "A garden with a narrow earth footpath, flower beds and a low wooden fence.",
    "pond": "A small pond with reeds and lily pads behind flat grass, hot sunny day.",
    "yellow_flower": (
        "A meadow with one big yellow flower standing at the right side, small flowers around."
    ),
    "meadow_sunset": "A grass meadow with trees and gentle hills at sunset, orange sky, low sun.",
    "street": "A small town street with a wide pavement in front, colourful shop houses behind.",
    "crossing": "A street corner with a zebra crossing and a traffic light, pavement in front.",
    "station": (
        "A small police station building with a blue sign without letters, pavement in front."
    ),
    "park": "A city park with a bench, a lamp post and trees, paved path in front.",
    "street_sunset": "A small town street at sunset, warm windows, orange sky.",
}


class GeminiDrawingDesigner(Adapter):
    def design(
        self, cut_png: bytes, *, accept: Callable[[bytes], bool] = lambda found: True,
        living: bool = False,
    ) -> bytes | None:
        """The first redraw ``accept`` keeps, or ``None``. ``cut_png`` must be the cut subject
        alone on white."""

        run = "redraw-" + hashlib.sha256(cut_png).hexdigest()[:32]
        for attempt in range(ATTEMPTS):
            try:
                found = as_png(*self.client.redraw(
                    cut_png, LIVING_INSTRUCTION if living else INSTRUCTION, run=run,
                    attempt=attempt,
                ))
            except RetryablePaintingError:
                continue
            except Exception:  # noqa: BLE001 - never log provider data; the cut is kept
                _LOG.warning("gemini_redraw_unavailable")
                return None
            if accept(found):
                return found
            _LOG.warning("gemini_redraw_not_faithful attempt=%d", attempt)
        return None

    def views(
        self, cut_png: bytes, *, accept: Callable[[bytes], bool] = lambda found: True,
        living: bool = False, only: Collection[str] | None = None,
    ) -> dict[str, bytes]:
        """The other sides of the same cut subject. A view that fails is left out; like
        ``design`` it is sent the cut alone on white."""

        run = "views-" + hashlib.sha256(cut_png).hexdigest()[:32]
        found: dict[str, bytes] = {}
        for number, (name, instruction) in enumerate((LIVING_VIEWS if living else VIEWS).items()):
            if only is not None and name not in only:
                continue
            try:
                picture = as_png(*self.client.redraw(
                    cut_png, instruction, run=run, attempt=number,
                ))
            except Exception:  # noqa: BLE001 - never log provider data; the side view serves
                _LOG.warning("gemini_view_unavailable view=%s", name)
                continue
            if accept(picture):
                found[name] = picture
        return found


class GeminiRideScenery(Adapter):
    """The painted places of a ride story, from fixed words only. Painted once per process."""

    def __init__(self, client: GeminiClient):
        super().__init__(client)
        self._painted: dict[str, bytes] = {}

    def plates(self, only: Collection[str] | None = None) -> dict[str, bytes]:
        for number, (name, (instruction, aspect)) in enumerate(SCENERY.items()):
            if name in self._painted or (only is not None and name not in only):
                continue
            try:
                self._painted[name] = as_png(*self.client.compose(
                    instruction, aspect=aspect, run="ride-scenery-v1", attempt=number,
                ))
            except Exception:  # noqa: BLE001 - never log provider data; code draws instead
                _LOG.warning("gemini_scenery_unavailable plate=%s", name)
        return dict(self._painted)

    def paint_places(self, names: Collection[str]) -> dict[str, bytes]:
        """The named places of a walker's story. Asked only by the saved-picture cache, so a
        walker costs nothing more where no folder is configured."""

        found: dict[str, bytes] = {}
        for number, (name, words) in enumerate(WALKER_SCENERY.items()):
            if name not in names:
                continue
            try:
                found[name] = as_png(*self.client.compose(
                    words + " " + _PLACE_STYLE, aspect="16:9", run="walker-places-v1",
                    attempt=number,
                ))
            except Exception:  # noqa: BLE001 - never log provider data; code draws instead
                _LOG.warning("gemini_scenery_unavailable plate=%s", name)
        return found


__all__ = [
    "ATTEMPTS", "INSTRUCTION", "LIVING_INSTRUCTION", "LIVING_VIEWS", "SCENERY", "VIEWS",
    "GeminiDrawingDesigner", "GeminiRideScenery",
]
