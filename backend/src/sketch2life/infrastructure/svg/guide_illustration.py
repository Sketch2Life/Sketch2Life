"""The picture of a guide (FEAT-113, amendments 3 and 4).

Every subject is drawn again from its own drawing recipe as flat colour shapes with an outline, so the child sees the thing it is
about to draw, in colour. It is original art made by this code: nothing is uploaded, stored or credited. The picture is square.
The part a step talks about is circled on this picture (its boxes are in ``guide_photos/places.json``); the close-up of the part
is a separate picture (``guide_gemini``).
"""

from __future__ import annotations

import io
import json
from functools import lru_cache
from pathlib import Path
from typing import Final

from PIL import Image, ImageDraw

from sketch2life.domain.guide_ring import Rgb, best_ring_color
from sketch2life.infrastructure.svg.recipe_guide import recipe_for_subject

ILLUSTRATION_PREFIX: Final = "ill_"
SIZE: Final = 1024
_SUPERSAMPLE: Final = 2
_BACKGROUND: Final = (255, 248, 238)
_INK: Final = (74, 58, 92)
_PALETTE: Final = (
    (246, 183, 168), (251, 213, 138), (169, 216, 184), (156, 201, 238),
    (216, 180, 240), (244, 166, 200), (184, 224, 210), (247, 197, 159),
)


_PHOTO_DIR: Final = Path(__file__).resolve().parents[2] / "resources" / "guide_photos"


@lru_cache(maxsize=1)
def _photo_boxes() -> dict[str, list[list[list[float]]]]:
    """Where each step's part lies in a subject's own picture: for every step one or more boxes ``[x, y, w, h]`` as fractions.

    A step with two of a part (the two ears) has two boxes. Amendment 10: measured on the picture itself, one by one.
    """

    target = _PHOTO_DIR / "places.json"
    return json.loads(target.read_text(encoding="utf-8")) if target.is_file() else {}


def photo_file(subject_id: str) -> Path | None:
    """The picture made for a subject, a child-friendly photo-style image; ``None`` falls back to the drawn one."""

    target = _PHOTO_DIR / f"{subject_id}.jpg"
    return target if target.is_file() and subject_id in _photo_boxes() else None



def is_illustration_id(photo_id: str) -> bool:
    return photo_id.startswith(ILLUSTRATION_PREFIX) and recipe_for_subject(photo_id[len(ILLUSTRATION_PREFIX):]) is not None


def illustration_id(subject_id: str) -> str:
    return f"{ILLUSTRATION_PREFIX}{subject_id}"


def _lighter(color: tuple[int, int, int]) -> tuple[int, int, int]:
    return tuple(int(channel + (255 - channel) * 0.45) for channel in color)  # type: ignore[return-value]


def _roomy(points: list[tuple[float, float]], least: float) -> bool:
    """A polyline that encloses room (it is not a thin zigzag or a straight run) is filled, closed by a chord."""

    xs, ys = [x for x, _ in points], [y for _, y in points]
    return min(max(xs) - min(xs), max(ys) - min(ys)) >= least


@lru_cache(maxsize=64)
def render_illustration(subject_id: str) -> bytes:
    """A JPEG of the whole subject; empty when the subject has no recipe."""

    recipe = recipe_for_subject(subject_id)
    if recipe is None:
        return b""
    own = photo_file(subject_id)
    if own is not None:
        return own.read_bytes()
    width = SIZE * _SUPERSAMPLE
    scale = width / 100
    image = Image.new("RGB", (width, width), _BACKGROUND)
    draw = ImageDraw.Draw(image)
    for index, step in enumerate(recipe.steps):
        color = _PALETTE[index % len(_PALETTE)]
        filled = 0
        for stroke in step.strokes:
            points = [(x * scale, y * scale) for x, y in stroke.samples]
            if stroke.shape == "dot":
                draw.polygon(points, fill=_INK)
                continue
            fillable = stroke.shape in {"circle", "oval", "rect", "triangle", "curve"} or (
                stroke.shape == "polyline" and len(points) >= 4 and _roomy(points, 4 * scale)
            )
            if fillable and len(points) > 2:
                draw.polygon(points, fill=color if filled == 0 else _lighter(color))
                filled += 1
            draw.line(points, fill=_INK, width=int(1.1 * scale), joint="curve")
    return _jpeg(image.resize((SIZE, SIZE), Image.LANCZOS))


def _jpeg(image: Image.Image) -> bytes:
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=92)
    return buffer.getvalue()


def places(subject_id: str, step_index: int) -> list[tuple[float, float, float, float]]:
    """The boxes of a step's part in the subject's picture, as fractions ``(x, y, w, h)``; empty when the picture has none."""

    boxes = _photo_boxes().get(subject_id) if photo_file(subject_id) else None
    if boxes is None or not 0 <= step_index < len(boxes):
        return []
    return [(x, y, max(w, 0.02), max(h, 0.02)) for x, y, w, h in boxes[step_index]]


@lru_cache(maxsize=32)
def _small_picture(subject_id: str) -> Image.Image | None:
    own = photo_file(subject_id)
    if own is None:
        return None
    with Image.open(own) as image:
        return image.convert("RGB").resize((256, 256), Image.LANCZOS)


def ring_colors(subject_id: str, parts: dict[str, list[tuple[float, float, float, float]]]) -> dict[str, str]:
    """For every named part (its boxes), the ring colour that shows on the picture along the edge of its rings.

    Parts that share a step take different colours when the picture lets them. An orange ring on the orange cat is the case this is for.
    """

    from math import cos, pi, sin

    picture = _small_picture(subject_id)
    chosen: dict[str, str] = {}
    for label, boxes in parts.items():
        samples: list[Rgb] = []
        for x, y, w, h in boxes:
            for step in range(48):
                angle = 2 * pi * step / 48
                px = min(255, max(0, round((x + w / 2 + cos(angle) * w / 2) * 255)))
                py = min(255, max(0, round((y + h / 2 + sin(angle) * h / 2) * 255)))
                if picture is not None:
                    samples.append(picture.getpixel((px, py)))  # type: ignore[arg-type]
        chosen[label] = best_ring_color(samples, chosen.values())
    return chosen


def raw_box(subject_id: str, step_index: int) -> tuple[float, float, float, float] | None:
    """The smallest box holding all of a step's part, as fractions ``(x, y, w, h)``."""

    found = places(subject_id, step_index)
    if not found:
        return None
    left, top = min(x for x, _, _, _ in found), min(y for _, y, _, _ in found)
    right, bottom = max(x + w for x, _, w, _ in found), max(y + h for _, y, _, h in found)
    return left, top, right - left, bottom - top


__all__ = ["ILLUSTRATION_PREFIX", "photo_file", "illustration_id", "is_illustration_id", "places", "raw_box", "render_illustration", "ring_colors"]
