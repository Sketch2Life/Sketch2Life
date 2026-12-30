"""A home's way in: which things are homes or food (by the words of their codes), the door
and ramp written beside a library picture or found in it, and that way in placed in the frame.
Used by the painted pictures and the setting (core) and by the set pieces (scene).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from PIL import Image, ImageChops, ImageFilter

from sketch2life.infrastructure.story_video.layers.core.cutout import pieces_of

# Words of a code that make the thing a home a subject goes into, or food it eats.
_HOME_WORDS: Final = frozenset({
    "coop", "house", "henhouse", "doghouse", "birdhouse", "kennel", "hutch", "nest", "barn",
    "stable", "shed", "burrow", "den", "hive", "shelter",
})
_FOOD_WORDS: Final = frozenset({
    "rice", "grain", "grains", "seed", "seeds", "corn", "feed", "food", "bowl", "bone", "bones",
    "carrot", "carrots", "hay", "worm", "worms", "pellets", "crumbs",
})
_DOOR_DARK: Final = 70  # an opening is no lighter than this (0-255) ...
_DOOR_DARKEST: Final = 1 / 12  # ... and among the darkest twelfth of the picture
_DOOR_LEAST: Final = 0.012  # of the picture's box: a smaller dark patch is not a door
_DOOR_ROUND: Final = (0.6, 3.2)  # how much taller than wide an opening is
_DOOR_FILLED: Final = 0.55  # share of its box a door's dark patch fills
_DOOR_INSET: Final = 0.1  # of its size: the frame drawn round the opening
_RAMP_LEAST: Final = 0.12  # of the picture's height: a shorter way down is a step, not a ramp


def kind_of(name: str) -> str | None:
    """``"home"`` or ``"food"`` when a thing's code names one (by the words it is made of);
    else nothing.
    """

    code = "_".join(name.casefold().replace("_", " ").split())
    words = set(code.split("_"))
    if words & _HOME_WORDS:
        return "home"
    if words & _FOOD_WORDS:
        return "food"
    return None


@dataclass(frozen=True)
class WayIn:
    """Where a home is entered, as shares of its picture drawn for a subject that looks right:
    the door's opening, and the ramp from the door sill down to the ground.
    """

    door: tuple[float, float, float, float]
    ramp: tuple[tuple[float, float], tuple[float, float]]  # its top, its foot


@dataclass(frozen=True)
class Doorway:
    """A way in where its home stands in the frame, in pixels."""

    door: tuple[float, float, float, float]
    top: tuple[float, float]
    foot: tuple[float, float]


def way_in_from(note: object) -> WayIn | None:
    """The way in written beside a library picture; nothing when the note is not one."""

    try:
        door = tuple(float(value) for value in note["door"])  # type: ignore[index]
        top, foot = (
            (float(point[0]), float(point[1])) for point in note["ramp"]  # type: ignore[index]
        )
    except (KeyError, TypeError, ValueError, IndexError):
        return None
    shares = (*door, *top, *foot)
    if len(door) != 4 or not all(0.0 <= share <= 1.0 for share in shares):
        return None
    if door[0] >= door[2] or door[1] >= door[3] or foot[1] <= top[1]:
        return None
    return WayIn((door[0], door[1], door[2], door[3]), (top, foot))


def way_in_seen(picture: Image.Image) -> WayIn | None:
    """A home's way in, found in its picture: its door is the largest dark, filled, upright
    opening inside the outline, and its ramp the strip of the picture that runs down from the
    door's sill. A door with nothing under it is entered by a short step from the ground beside
    it. Nothing when no opening is seen.
    """

    picture = picture.convert("RGBA")
    solid = picture.getchannel("A").point(lambda value: 255 if value > 128 else 0)
    bounds = solid.getbbox()
    if bounds is None:
        return None
    wide, tall = bounds[2] - bounds[0], bounds[3] - bounds[1]
    light = picture.convert("L")
    seen = sorted(
        value for value, kept in zip(light.tobytes(), solid.tobytes(), strict=True) if kept
    )
    if not seen:
        return None
    darkest = min(_DOOR_DARK, seen[int(len(seen) * _DOOR_DARKEST)])
    dark = ImageChops.multiply(light.point(lambda value: 255 if value <= darkest else 0), solid)
    # Crayon leaves specks of light in a dark patch: they are closed first. Lines are drawn
    # thin, an opening is filled: what a thick brush cannot rub out is kept.
    specks = max(3, (min(wide, tall) // 40) | 1)
    dark = dark.filter(ImageFilter.MaxFilter(specks)).filter(ImageFilter.MinFilter(specks))
    brush = max(5, (min(wide, tall) // 16) | 1)
    dark = dark.filter(ImageFilter.MinFilter(brush)).filter(ImageFilter.MaxFilter(brush))
    best: tuple[int, tuple[int, int, int, int]] | None = None
    for piece in pieces_of(dark, 0.0):
        box = piece.getbbox()
        if box is None:
            continue
        x0, y0, x1, y1 = box
        across, down = x1 - x0, y1 - y0
        area = piece.histogram()[255]
        if (across * down < _DOOR_LEAST * wide * tall
                or not _DOOR_ROUND[0] <= down / max(across, 1) <= _DOOR_ROUND[1]
                or area < _DOOR_FILLED * across * down
                or y1 < bounds[1] + 0.3 * tall
                or x0 <= bounds[0] + 2 or x1 >= bounds[2] - 2):
            continue
        if best is None or area > best[0]:
            best = (area, box)
    if best is None:
        return None
    x0, y0, x1, y1 = best[1]
    inset_x, inset_y = _DOOR_INSET * (x1 - x0) / 2, _DOOR_INSET * (y1 - y0) / 2
    width, height = picture.size
    door = ((x0 + inset_x) / width, (y0 + inset_y) / height,
            (x1 - inset_x) / width, (y1 - inset_y) / height)
    middle, sill = (x0 + x1) / 2, y1 - inset_y
    track = _down_from(solid, middle, sill, 0.5 * (x1 - x0))
    top = (middle / width, min(sill + 2, height - 1) / height)
    if track and track[-1][0] - sill >= _RAMP_LEAST * tall:
        # The foot is where the strip ends, a little up from its very end.
        row, centre = track[max(0, round(0.94 * (len(track) - 1)))]
        foot = (centre / width, row / height)
    else:
        # No ramp: a step from the ground, on the side of the door away from the middle.
        outward = -1.0 if middle < (bounds[0] + bounds[2]) / 2 else 1.0
        foot = ((middle + outward * 0.6 * (x1 - x0)) / width, (bounds[3] - 1) / height)
    if foot[1] <= top[1] or not all(0.0 <= share <= 1.0 for share in (*door, *top, *foot)):
        return None
    return WayIn(door, (top, foot))


def _down_from(
    solid: Image.Image, x: float, y: float, narrowest: float,
) -> list[tuple[int, float]]:
    """The rows and middles of the run of the picture that goes on down from ``(x, y)``: at each
    row the run that overlaps the one above, nearest its middle.
    """

    width, height = solid.size
    data = solid.tobytes()
    low, high = x - 2, x + 2
    track: list[tuple[int, float]] = []
    for row in range(max(0, round(y) + 2), height):
        line = data[row * width:(row + 1) * width]
        runs: list[tuple[int, int]] = []
        start = None
        for column, value in enumerate(line):
            if value and start is None:
                start = column
            elif not value and start is not None:
                runs.append((start, column - 1))
                start = None
        if start is not None:
            runs.append((start, width - 1))
        over = [run for run in runs if run[0] <= high and run[1] >= low]
        if not over:
            break
        # A leg that stands under the floor is thinner than a way in: the ramp goes on.
        over = [run for run in over if run[1] - run[0] >= narrowest] or over
        middle = (low + high) / 2
        run = min(
            over, key=lambda run: abs((run[0] + run[1]) / 2 - middle) + 0.2 * (run[1] - run[0]),
        )
        # A run far wider than the door is the home's body: the way stays under the door.
        if run[1] - run[0] <= 3 * narrowest:
            low, high = run
        track.append((row, (low + high) / 2))
    return track


__all__ = ["Doorway", "WayIn", "kind_of", "way_in_from", "way_in_seen"]
