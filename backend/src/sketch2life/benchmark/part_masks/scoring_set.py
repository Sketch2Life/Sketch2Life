"""Synthetic drawings with exact part masks, made from the drawing recipes (FEAT-099 P0).

Every painted pixel remembers which piece painted it last, so a mask holds exactly the ink a person
sees of that piece. Marks drawn inside a piece (eyes in a head, a hub in a wheel) count with it. No
real child's drawing is used. The images exist only to measure part finders.
"""

from __future__ import annotations

import json
import math
import random
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from PIL import Image, ImageChops, ImageDraw

from sketch2life.domain.drawing_recipe import TOUCH_DISTANCE, Recipe, Stroke, parse_recipe
from sketch2life.domain.layer_profiles import RIG_FAMILIES
from sketch2life.domain.layer_rig import concept_of_part, merge_boxes
from sketch2life.infrastructure.story_video.layers.core.parts import PartMask

RECIPES: Final = Path(__file__).resolve().parents[2] / "resources" / "drawing_recipes"
SIZE: Final = (800, 600)
PAPER: Final = (247, 244, 236)
STYLES: Final = ("outline", "wobbly", "filled")
_COLOURS: Final = (
    (150, 85, 40), (210, 60, 50), (45, 110, 190), (60, 140, 70), (230, 130, 20), (120, 70, 160),
)
# style -> (line width, jitter in pixels, passes over each line, closed shapes coloured in)
_PENS: Final = {"outline": (5, 1.6, 3, False), "wobbly": (3, 4.0, 3, False),
                "filled": (6, 2.0, 2, True)}
_CLOSED: Final = 0.35  # an end gap under this share of the stroke's diagonal closes the shape
_WITHIN: Final = 0.9  # a mark this far inside a piece belongs to it
_HEAD_MARKS: Final = (
    "tai", "lòng tai", "mắt", "con ngươi", "miệng", "mũi", "mỏ", "mõm", "sừng", "mào",
    "chỏm đầu", "vòi", "cằm",
)
_ONE_PIECE: Final = ("head", "body", "tail")  # a drawing has one of each
_PAINTED: Final = (
    "A young child's crayon drawing of {what}, side view, the whole {noun} in the middle, thick "
    "wax crayon lines and uneven colouring, on plain white paper, nothing else on the page"
)
PAINTED_PROMPTS: Final = tuple(
    (subject, RIG_FAMILIES[subject], _PAINTED.format(what=what, noun=noun))
    for subject, what, noun in (
        ("dog", "one standing dog with four legs and a tail", "dog"),
        ("cat", "one standing cat with its legs and a tail", "cat"),
        ("horse", "one standing horse with four legs", "horse"),
        ("rabbit", "one standing rabbit with its legs", "rabbit"),
        ("car", "one car with two wheels", "car"),
        ("bus", "one bus with two wheels", "bus"),
        ("bicycle", "one bicycle with two wheels", "bicycle"),
        ("fish", "one fish with a tail and fins", "fish"),
        ("dolphin", "one dolphin with a tail and fins", "dolphin"),
        ("butterfly", "one butterfly with open wings, seen from above", "butterfly"),
        ("bee", "one bee with two wings", "bee"),
        ("dragonfly", "one dragonfly with four wings, seen from above", "dragonfly"),
    )
)


@dataclass(frozen=True, slots=True)
class Drawing:
    image: Image.Image  # RGB
    ink: Image.Image  # "L", 255 on every painted pixel
    parts: tuple[PartMask, ...]  # each mask holds the ink of one piece


def scored_subjects() -> tuple[tuple[str, str], ...]:
    """``(subject, family)`` of every recipe whose subject has moving parts."""

    return tuple(
        (subject, family)
        for subject, family in sorted(RIG_FAMILIES.items(), key=lambda item: (item[1], item[0]))
        if (RECIPES / f"vi.{subject}.simple.json").is_file()
    )


def load_recipe(subject: str) -> Recipe:
    return parse_recipe(
        json.loads((RECIPES / f"vi.{subject}.simple.json").read_text(encoding="utf-8"))
    )


def _box(stroke: Stroke) -> tuple[float, float, float, float]:
    xs, ys = [x for x, _ in stroke.samples], [y for _, y in stroke.samples]
    return min(xs), min(ys), max(xs), max(ys)


def _share(inner: tuple[float, ...], outer: tuple[float, ...]) -> float:
    """How much of ``inner``'s box lies in ``outer``; a flat box counts as one unit wide."""

    wide = max(inner[2] - inner[0], 1.0)
    high = max(inner[3] - inner[1], 1.0)
    across = max(0.0, min(inner[0] + wide, outer[2]) - max(inner[0], outer[0]))
    down = max(0.0, min(inner[1] + high, outer[3]) - max(inner[1], outer[1]))
    return across * down / (wide * high)


def _union(boxes: Sequence[tuple[float, ...]]) -> tuple[float, float, float, float]:
    return (min(b[0] for b in boxes), min(b[1] for b in boxes),
            max(b[2] for b in boxes), max(b[3] for b in boxes))


def _owners(recipe: Recipe) -> tuple[list[str], dict[tuple[int, int], int]]:
    """The concept of every piece, and which piece each stroke belongs to (-1: none)."""

    strokes = {
        (number, position): (step.part, stroke)
        for number, step in enumerate(recipe.steps)
        for position, stroke in enumerate(step.strokes)
    }
    grouped: dict[str, list[tuple[int, int]]] = {}
    for key, (name, _stroke) in strokes.items():
        concept = concept_of_part(name)
        if concept is not None:
            grouped.setdefault(concept, []).append(key)
    concepts: list[str] = []
    boxes: list[tuple[float, float, float, float]] = []
    owner: dict[tuple[int, int], int] = {}
    for concept, keys in grouped.items():
        found = [_box(strokes[key][1]) for key in keys]
        # Legs, wheels, wings and fins come in several pieces.
        pieces = (_union(found),) if concept in _ONE_PIECE else merge_boxes(found)
        for piece in pieces:
            owner.update(
                {
                    key: len(concepts)
                    for key, box in zip(keys, found, strict=True)
                    if key not in owner and _union((box, piece)) == piece
                }
            )
            concepts.append(concept)
            boxes.append(piece)
    head = next((index for index, concept in enumerate(concepts) if concept == "head"), None)
    for key in _on_head(strokes, [key for key, index in owner.items() if index == head]):
        owner[key] = head
    for key, (name, stroke) in strokes.items():
        if concept_of_part(name) is not None or key in owner:
            continue
        box = _box(stroke)
        holding = [index for index, outer in enumerate(boxes) if _share(box, outer) >= _WITHIN]
        owner[key] = min(
            holding,
            key=lambda index: (boxes[index][2] - boxes[index][0])
            * (boxes[index][3] - boxes[index][1]),
            default=-1,
        )
    return concepts, owner


def _on_head(
    strokes: dict[tuple[int, int], tuple[str, Stroke]], head: list[tuple[int, int]]
) -> list[tuple[int, int]]:
    """Head features that touch the head, also through one another (a trunk in three strokes)."""

    points = [point for key in head for point in strokes[key][1].samples]
    waiting = [key for key, (name, _stroke) in strokes.items() if name in _HEAD_MARKS]
    found: list[tuple[int, int]] = []
    grown = bool(points)
    while grown:
        left, top, right, bottom = _union([(x, y, x, y) for x, y in points])
        grown = False
        for key in list(waiting):
            samples = strokes[key][1].samples
            inside = all(left <= x <= right and top <= y <= bottom for x, y in samples)
            if inside or any(
                math.dist(point, other) <= TOUCH_DISTANCE for point in samples for other in points
            ):
                found.append(key)
                waiting.remove(key)
                points += samples
                grown = True
    return found


def _closed(points: Sequence[tuple[float, float]]) -> bool:
    if len(points) < 4:
        return False
    xs, ys = [x for x, _ in points], [y for _, y in points]
    diagonal = math.hypot(max(xs) - min(xs), max(ys) - min(ys))
    return diagonal > 0 and math.dist(points[0], points[-1]) < _CLOSED * diagonal


def draw_subject(recipe: Recipe, style: str) -> Drawing:
    """The recipe drawn in one of ``STYLES``, with the ink of each piece."""

    width, jitter, passes, coloured = _PENS[style]
    concepts, owner = _owners(recipe)
    image = Image.new("RGB", SIZE, PAPER)
    owned = Image.new("L", SIZE, 0)  # 0 paper, 1 ink of no piece, 2 + index a piece
    paint, mark = ImageDraw.Draw(image), ImageDraw.Draw(owned)
    shake = random.Random(f"{recipe.subject_id}/{style}")
    shift = STYLES.index(style)

    def place(point: tuple[float, float]) -> tuple[float, float]:
        return 100 + 6 * point[0], 6 * point[1]

    for number, step in enumerate(recipe.steps):
        colour = _COLOURS[(number + shift) % len(_COLOURS)]
        for position, stroke in enumerate(step.strokes):
            value = 2 + owner[(number, position)]
            points = [place(point) for point in stroke.samples]
            if coloured and _closed(points):
                light = tuple(min(255, channel + 120) for channel in colour)
                paint.polygon(points, fill=light)
                mark.polygon(points, fill=value)
            for _pass in range(passes):
                moved = [
                    (x + shake.uniform(-jitter, jitter), y + shake.uniform(-jitter, jitter))
                    for x, y in points
                ]
                if len(moved) > 1:
                    paint.line(moved, fill=colour, width=width, joint="curve")
                    mark.line(moved, fill=value, width=width, joint="curve")
            if stroke.shape == "dot":
                xs, ys = [x for x, _ in points], [y for _, y in points]
                dot = (min(xs), min(ys), max(xs), max(ys))
                paint.ellipse(dot, fill=colour)
                mark.ellipse(dot, fill=value)
    ink = owned.point(lambda value: 255 if value else 0)
    parts = []
    for index, concept in enumerate(concepts):
        mask = owned.point([255 if value == 2 + index else 0 for value in range(256)])
        if ImageChops.multiply(mask, ink).getbbox() is not None:
            parts.append(PartMask(concept, mask))
    return Drawing(image, ink, tuple(parts))


__all__ = [
    "PAINTED_PROMPTS", "PAPER", "SIZE", "STYLES", "Drawing", "draw_subject",
    "load_recipe", "scored_subjects",
]
