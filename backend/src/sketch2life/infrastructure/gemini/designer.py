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
from typing import TYPE_CHECKING, Any, Final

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
    "and lights, the same wheel size and the same rough crayon strokes and line weight as the "
    "picture, never a smoother or realistic render: draw it as the same young child would, with "
    "wobbly uneven lines, not straight or exact ones. Round dark tyres, white paper inside the "
    "wheels and between the spokes, no grey wash. Plain pure white background. No "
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
    "clothes and markings, the same head size against the body and the same line weight and "
    "crayon strokes as the picture. The whole figure standing, feet level at the bottom. "
    "Closed outline. Plain pure white background. No ground line, no shadow, no "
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
        "A meadow with one yellow flower standing at the left side, the flower about one third "
        "as tall as the picture, small flowers around."
    ),
    "meadow_sunset": "A grass meadow with trees and gentle hills at sunset, orange sky, low sun.",
    "street": "A small town street with a wide pavement in front, colourful shop houses behind.",
    "crossing": (
        "A street corner with a zebra crossing and a traffic light on the right side, only the "
        "red lamp lit and the two other lamps dark grey, pavement in front."
    ),
    "station": (
        "A small police station building with a blue sign that shows one big yellow star and "
        "no letters, pavement in front."
    ),
    "park": "A city park with a bench, a lamp post and trees, paved path in front.",
    "street_sunset": (
        "A small town street at sunset, warm windows, a wide band of orange sky above the low "
        "roofs."
    ),
    "forest": (
        "A forest clearing with tall leafy trees and bushes behind, short grass in front."
    ),
}


_MATCH: Final = (
    "Every figure must look like the same drawing as the picture: the same head size against "
    "the body, the same leg and arm length and thickness, the same line weight and crayon "
    "pressure. Do not trace it cleaner, rounder or more lifelike than the picture. "
)
_KEEP: Final = (
    "Keep the child's own drawing: the same rough wax-crayon scribbles with white gaps, the same "
    "wobbly outlines, proportions, leg and foot shapes, face, colours and markings. Do not "
    "improve or restyle it and add nothing that is not drawn: no shading, joints, wrinkles, "
    "nails, solid fills or smooth lines. "
)
_PAGE: Final = (
    "Plain pure white background, no text, no labels, no borders, no ground line, no shadow."
)
_GRID: Final = (
    "Make a strict grid of equal cells with one whole figure centred in each, all drawn at the "
    "same size, feet on the same level, figures never touching each other. "
)
_OF: Final = "The picture is a character from a child's drawing. "
# The character sheet, in the order it is asked for. The first is drawn from the cut; every
# other one from that first picture, so the character stays the same across them.
MODEL_SHEET: Final = (
    "model", "1:1",
    "Draw this cut-out character once more as its clean 2D animation model, whole and "
    "centred, in the same pose and facing the same way. " + _KEEP + _PAGE,
)
SHEET_SHAPES: Final = {
    "turnaround": (1, 5), "states": (1, 3), "motion": (2, 4), "drink": (1, 1),
    "swim": (2, 4), "flap": (1, 4), "rock": (1, 4), "bank": (1, 4),
}
# The subjects that are no walker, each with the one motion sheet asked after its model. Code
# moves them first (the body wave, the bob, the tilt); a sheet's frames are played only where
# code has nothing to move, and only when every frame is faithful to the model.
SUBJECT_MOTION: Final = {
    "swimmer": "swim", "bird": "flap", "vessel": "rock", "aircraft": "bank",
}
_MADE: Final = frozenset({"vessel", "aircraft"})  # a made thing, drawn with its own turnaround
_CELLS: Final = (
    "Make a strict grid of equal cells with one whole figure centred in each, all drawn at the "
    "same size, figures never touching each other. "
)
_KEEP_MADE: Final = (
    "Keep the child's own drawing: the same rough wax-crayon strokes with white gaps, the same "
    "wobbly outline, proportions, colours, windows and markings. Do not improve or restyle it "
    "and add nothing that is not drawn: no shading, no water, no sky, no people. "
)
_SUBJECT_WORDS: Final = {
    "swim": (
        "Draw it swimming: eight key frames in two rows of four, read left to right, in true "
        "side view facing left. Its whole body bends in one smooth wave that runs from just "
        "behind the head to the tail: in frames 1 to 4 the tail sweeps from up to down, in "
        "frames 5 to 8 back from down to up, and the fins lift and lower with it. The head, eye, "
        "mouth, colours and markings stay the same in all eight; it keeps its size and never "
        "turns. No two frames may look alike. "
    ),
    "flap": (
        "Draw it flapping its wings: four frames in one row, left to right, in true side view "
        "facing left, standing on its two legs with its feet in the same place: 1) wings "
        "folded; 2) wings half raised; 3) both wings raised high and spread wide; 4) wings "
        "coming down. Only the wings move; head, beak, comb, tail, legs and colours stay the "
        "same in all four. "
    ),
    "rock": (
        "Draw it rocking on a wave: four frames in one row, left to right, in true side view "
        "facing left: 1) level; 2) its front tipped up a little; 3) level; 4) its back tipped up "
        "a little. Sails, flags and every part stay the same in all four. "
    ),
    "bank": (
        "Draw it in flight: four frames in one row, left to right, in true side view facing "
        "left: 1) level; 2) its nose raised a little, climbing; 3) level; 4) its nose lowered a "
        "little, coming down. Wings, windows and every part stay the same in all four. "
    ),
}
STATE_NAMES: Final = {
    "animal": ("stand", "ears", "trunk"),
    "person": ("stand", "wave", "smile"),
}
_STATE_WORDS: Final = {
    "animal": (
        "1) standing still; 2) both ears spread wide open, clearly far bigger than when "
        "standing; 3) trunk raised high, or if it has no "
        "trunk, head raised. All three in true side view facing left."
    ),
    "person": (
        "1) standing still in true side view facing left; 2) seen from the front, one hand "
        "raised high waving; 3) seen from the front, smiling broadly."
    ),
}


# What tells a person's eight frames apart. Without it the second step comes back as a copy of
# the first.
_WALK_WORDS: Final = {
    "animal": (
        "No two frames may look alike and the second row is never a copy of the first: in frames "
        "1 to 4 the near front leg and the far hind leg reach forward; in frames 5 to 8 the far "
        "front leg and the near hind leg reach forward, so the other legs are in front. "
    ),
    "person": (
        "No two frames may look alike. 1) long stride, near leg forward on its heel, near arm "
        "swung back; 2) near knee bent taking the weight, far foot just off the ground behind; "
        "3) upright on the near leg, far knee bent high as it passes; 4) far leg reaching "
        "forward, near heel lifting; 5) long stride, far leg forward, near leg behind, near arm "
        "swung forward; 6) far knee bent taking the weight, near foot just off the ground "
        "behind; 7) upright on the far leg, near knee bent high in front; 8) near leg reaching "
        "forward, far heel lifting. The near leg and arm are drawn over the far ones. "
        "The second row is never a copy of the first: in frames 5 to 8 the other leg is in front "
        "and the other arm swings forward. "
    ),
}


# Somebody who shares a story with the walker (a lost child, a parent): a picture of the
# library, never of the child's drawing, asked to take steps.
COMPANION_WALK: Final = (
    "The picture is a character from a children's crayon story. Draw its walk cycle: exactly "
    "four key frames in one single row, left to right, the same person facing the same way as "
    "in the picture, side view. 1) long stride, near leg forward on its heel; 2) legs passing, "
    "far knee bent; 3) long stride, far leg forward; 4) legs passing, near knee bent. Same "
    "face, hair, clothes, colours, size and crayon strokes in all four. " + _GRID + _PAGE
)


COMPANION_STILL: Final = (
    "Draw {who}, one person standing, the whole body centred, in true side view facing "
    "left, as a clean 2D children's crayon illustration with soft flat colours and a dark "
    "wobbly outline. " + _PAGE
)


_LIKE: Final = (
    "The picture given shows the drawing style only: use the same head and body proportions, "
    "outline, crayon shading and face, and draw another person, not the one shown. "
)


def sheet_instructions(kind: str) -> dict[str, tuple[str, str]]:
    """Each sheet after the model, as its name, aspect and fixed words."""

    if kind in SUBJECT_MOTION:
        keep = _KEEP_MADE if kind in _MADE else _MATCH + _KEEP
        motion = SUBJECT_MOTION[kind]
        found = {
            motion: (
                "16:9" if SHEET_SHAPES[motion][0] > 1 else "21:9",
                _OF + _SUBJECT_WORDS[motion] + _CELLS + keep + _PAGE,
            ),
        }
        if kind in _MADE:  # its other sides, for the turns of a journey
            found["turnaround"] = (
                "21:9",
                _OF + "Draw its turnaround, five figures in one row, left to right: straight "
                "from the front; three-quarter front; true side view facing left; "
                "three-quarter rear; straight from behind. " + _CELLS + keep + _PAGE,
            )
        return found
    sheets = {
        "turnaround": (
            "21:9",
            _OF + "Draw its turnaround, five figures in one row, left to right: straight from "
            "the front; three-quarter front; true side view facing left; three-quarter rear; "
            "straight from behind. " + _GRID + _MATCH + _KEEP + _PAGE,
        ),
        "states": (
            "21:9",
            _OF + "Draw three figures in one row, left to right: " + _STATE_WORDS[kind] + " "
            + _GRID + _MATCH + _KEEP + _PAGE,
        ),
        "motion": (
            "16:9",
            _OF + "Draw its walk cycle: eight key frames in two rows of four, read left to "
            "right, in true side view facing left. Frames: contact, down, passing, up, then "
            "contact with the other leg, down, passing, up. The legs swing and lift from the "
            "body and every part stays joined to it. Only the legs change place; head, face and "
            "tail stay the same in all eight. Take the legs and feet exactly from the picture: the "
            "same scribble strokes with a rough broken edge and the same foot shapes and fill. No "
            "clean outline round a leg, no toes, no knees. Legs never spread wide or cross each "
            "other: each step is a short natural stride. " + _WALK_WORDS[kind] + _GRID
            + _MATCH + _KEEP + _PAGE,
        ),
    }
    if kind == "animal":  # the trunk at the mouth, a pose no frame of the others draws
        sheets["drink"] = (
            "1:1",
            _OF + "Draw it once in true side view facing left, standing, its trunk curled "
            "down and under with the tip in its mouth, as when drinking. " + _KEEP + _PAGE,
        )
    return sheets


JOINTS: Final = (
    "Rigging task. Do not generate or edit any image. Look at the attached character, seen from "
    "the side, standing, facing left. Return ONLY a JSON object. All points are [x, y] integers "
    "from 0 to 1000, relative to the picture's width and height, origin at the top left. Keys: "
    '"legs": every leg that reaches the ground, from left to right, each {"hip": where the leg '
    'joins the body (inside a coat or skirt: the true hip), "hem": the lowest point of clothing '
    'covering this leg or null, "foot": the middle of the foot or shoe, "width": thickness of '
    'the leg in the units of x}; "tail": null, or {"base": where the tail leaves the body, '
    '"outline": 8 to 14 points around the whole tail only}; "eyes": each {"centre": point, '
    '"radius": in the units of x}. Optional keys, only when the character has them (otherwise '
    'omit the key): "ears": each ear of an animal, each {"root": where the ear joins the head, '
    '"outline": 8 to 14 points around the whole ear}; "trunk": {"root": where the trunk leaves '
    'the face, "tip": the end of the trunk, "outline": 10 to 16 points around the whole trunk, '
    '"mouth": the middle of the mouth}.'
)


class GeminiDrawingDesigner(Adapter):
    def sheets(
        self, cut_png: bytes, *, kind: str,
        accept: Callable[[str, bytes], bool] = lambda name, found: True,
    ) -> dict[str, bytes]:
        """The character sheet of a living subject: the model, then the sheets drawn from it.
        Empty without a model; any other sheet that fails is left out."""

        run = "sheet-" + hashlib.sha256(cut_png).hexdigest()[:32]
        name, aspect, words = MODEL_SHEET
        model = self._sheet(cut_png, name, words, aspect, run, accept)
        if model is None:
            return {}
        found = {name: model}
        for name, (aspect, words) in sheet_instructions(kind).items():
            picture = self._sheet(model, name, words, aspect, run, accept)
            if picture is not None:
                found[name] = picture
        return found

    def person(
        self, who: str, *, style: bytes | None = None,
        accept: Callable[[bytes], bool] = lambda found: True,
    ) -> bytes | None:
        """A new companion drawn from fixed words, in the style of ``style``, one of the
        library's own companions: nothing of the child is sent."""

        words = COMPANION_STILL.format(who=who)
        run = "person-" + hashlib.sha256(who.encode("utf-8") + (style or b"")).hexdigest()[:32]
        for attempt in range(ATTEMPTS):
            try:
                picture = as_png(*(
                    self.client.compose(words, aspect="3:4", run=run, attempt=attempt)
                    if style is None else
                    self.client.redraw(
                        style, _LIKE + words, run=run, aspect="3:4", attempt=attempt,
                    )
                ))
            except RetryablePaintingError:
                continue
            except Exception:  # noqa: BLE001 - never log provider data
                _LOG.warning("gemini_person_unavailable")
                return None
            if accept(picture):
                return picture
        return None

    def walk(
        self, still_png: bytes, *, accept: Callable[[bytes], bool] = lambda found: True,
    ) -> bytes | None:
        """The walk sheet of a companion from its still library picture."""

        run = "walk-" + hashlib.sha256(still_png).hexdigest()[:32]
        return self._sheet(
            still_png, "walk", COMPANION_WALK, "16:9", run, lambda _, found: accept(found),
        )

    def skeleton(self, still_png: bytes) -> dict[str, Any] | None:
        """The joints of a standing side view, which code checks and moves."""

        run = "joints-" + hashlib.sha256(still_png).hexdigest()[:32]
        try:
            return self.client.read(still_png, JOINTS, run=run)
        except Exception:  # noqa: BLE001 - never log provider data; code finds the legs
            _LOG.warning("gemini_joints_unavailable")
            return None

    def _sheet(
        self, source: bytes, name: str, words: str, aspect: str, run: str,
        accept: Callable[[str, bytes], bool],
    ) -> bytes | None:
        for attempt in range(ATTEMPTS):
            try:
                picture = as_png(*self.client.redraw(
                    source, words, run=run, aspect=aspect,
                    attempt=attempt,
                ))
            except RetryablePaintingError:
                continue
            except Exception:  # noqa: BLE001 - never log provider data; code moves the cut
                _LOG.warning("gemini_sheet_unavailable sheet=%s", name)
                return None
            if accept(name, picture):
                return picture
            _LOG.warning("gemini_sheet_rejected sheet=%s attempt=%d", name, attempt)
        return None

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

    def wagon(
        self, cut_png: bytes, *, kind: str, accept: Callable[[bytes], bool],
    ) -> bytes | None:
        """Ask for a single matching wagon using the cut locomotive alone."""
        if kind not in ("train", "high_speed_train"):
            return None
        carriage = (
            "a low, streamlined passenger carriage with small black rail wheels and windows"
            if kind == "high_speed_train"
            else "a short wooden freight wagon with two visible dark rail wheels"
        )
        prompt = (
            f"Draw only {carriage} for this locomotive. Use the same palette, rough "
            "children's crayon strokes and uneven weight as the cut drawing. Exact side "
            "view, whole wagon centred with white margin. Keep the wheels on one level. "
            "Plain pure white background. No locomotive, other carriages, track, shadow, "
            "smoke, scenery, text, sticker outline or border."
        )
        run = "wagon-" + hashlib.sha256(cut_png + kind.encode()).hexdigest()[:32]
        for attempt in range(ATTEMPTS):
            try:
                picture = as_png(*self.client.redraw(cut_png, prompt, run=run, attempt=attempt))
            except RetryablePaintingError:
                continue
            except Exception:  # noqa: BLE001 - the library wagon serves
                _LOG.warning("gemini_wagon_unavailable")
                return None
            if accept(picture):
                return picture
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
        self._places: dict[str, bytes] = {}

    def places(self, names: Collection[str]) -> dict[str, bytes]:
        """The named places of a walker's story, each painted once per process."""

        missing = [name for name in names if name not in self._places]
        if missing:
            self._places.update(self.paint_places(missing))
        return {name: self._places[name] for name in names if name in self._places}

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
        """Paints the named places of a walker's story; ``places`` and the saved-picture cache
        keep them."""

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
    "SHEET_SHAPES", "STATE_NAMES", "SUBJECT_MOTION", "GeminiDrawingDesigner", "GeminiRideScenery",
    "sheet_instructions",
]
