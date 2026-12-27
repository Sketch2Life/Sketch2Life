"""From the answers of the measuring worker to one table per route (FEAT-099 P1).

Routes: ``sam3_text`` (parts asked by name, one row per score threshold), ``sam3_box`` and
``sam2_box`` (the vision model's boxes), and ``agree`` (a box mask kept only where the named mask
overlaps it). Offline: no model and no network.
"""

from __future__ import annotations

import io
import statistics
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Final

from PIL import Image

from sketch2life.benchmark.part_masks.scorer import (
    engine_gate,
    score_drawing,
    summarise,
)
from sketch2life.benchmark.part_masks.scoring_set import (
    STYLES,
    Drawing,
    draw_subject,
    load_recipe,
    scored_subjects,
)
from sketch2life.infrastructure.story_video.layers.core.art import paper_mask, window_around
from sketch2life.infrastructure.story_video.layers.core.parts import (
    PartMask,
    agreed,
    binary,
    without_repeats,
)

THRESHOLDS: Final = (0.1, 0.2, 0.3, 0.4, 0.5)
# ``vlm_box`` is the model's boxes taken as masks: what the engine gets without any cutting.
BOX_ROUTES: Final = ("sam3_box", "sam2_box", "vlm_box")
_TINTS: Final = {
    "leg": (220, 30, 30), "wheel": (30, 90, 220), "wing": (20, 160, 60), "tail": (230, 140, 0),
    "fin": (150, 40, 180), "head": (0, 165, 175), "body": (110, 110, 110),
    "antenna": (120, 80, 30),
}
Window = tuple[int, int, int, int]


@dataclass(frozen=True, slots=True)
class Case:
    name: str
    family: str
    drawing: Drawing
    window: Window
    crop_png: bytes  # what the models are shown


@dataclass(frozen=True, slots=True)
class Row:
    route: str
    threshold: float  # the lowest score kept; 0 for box routes
    drawings: int
    mean_overlap: float
    share_all_found: float
    gate_ok: int
    passes: bool
    errors: int
    median_seconds: float


def subject_window(picture: Image.Image) -> Window:
    """The subject's box with a margin, or the whole picture when nothing is drawn."""

    return window_around(paper_mask(picture).getbbox(), picture.size)


def crop_png(picture: Image.Image, window: Window) -> bytes:
    out = io.BytesIO()
    picture.convert("RGB").crop(window).save(out, "PNG")
    return out.getvalue()


def paste_back(mask_png: bytes, window: Window, size: tuple[int, int]) -> Image.Image:
    full = Image.new("L", size, 0)
    with Image.open(io.BytesIO(mask_png)) as cut:
        full.paste(cut.convert("L"), window[:2])
    return full


def scoring_cases(subjects: Sequence[str] | None = None) -> list[Case]:
    """Every recipe drawing in every style, or only those of ``subjects``."""

    cases = []
    for subject, family in scored_subjects():
        if subjects is not None and subject not in subjects:
            continue
        recipe = load_recipe(subject)
        for style in STYLES:
            drawing = draw_subject(recipe, style)
            # Its ink is known exactly, so the slower search for a subject is not needed.
            window = window_around(drawing.ink.getbbox(), drawing.image.size)
            cases.append(
                Case(f"{subject}-{style}", family, drawing, window,
                     crop_png(drawing.image, window))
            )
    return cases


def masks_of(case: Case, answer: Mapping[str, Any] | None, threshold: float) -> list[PartMask]:
    """The masks of an answer as the product takes them: named parts surest first, repeats out."""

    if answer is None:
        return []
    size = case.drawing.image.size
    named = answer.get("route") == "sam3_text"
    parts = answer["parts"]
    if named:
        parts = sorted(parts, key=lambda part: -part["score"])
    masks = [
        PartMask(part["concept"], paste_back(part["png"], case.window, size))
        for part in parts
        if part["score"] >= threshold
    ]
    return without_repeats(masks) if named else masks


Gate = Callable[[Drawing, Sequence[PartMask], str], str]


def _wanted(answers: Sequence[Mapping[str, Any]]) -> list[tuple[str, float]]:
    routes = {item["route"] for item in answers}
    wanted: list[tuple[str, float]] = []
    if "sam3_text" in routes:
        wanted += [("sam3_text", threshold) for threshold in THRESHOLDS]
    wanted += [(route, 0.0) for route in BOX_ROUTES if route in routes]
    if {"sam3_text", "sam3_box"} <= routes:
        wanted += [("agree", threshold) for threshold in THRESHOLDS]
    return wanted


def _found(
    case: Case, by_key: Mapping[tuple[str, str], Mapping[str, Any]], route: str, threshold: float
) -> tuple[list[PartMask], list[Mapping[str, Any] | None]]:
    """The masks a route gives for one case, and the answers they came from."""

    asked = ("sam3_text", "sam3_box") if route == "agree" else (route,)
    used = [by_key.get((case.name, name)) for name in asked]
    if route == "agree":
        return agreed(masks_of(case, used[0], threshold), masks_of(case, used[1], 0.0)), used
    return masks_of(case, used[0], threshold), used


def box_answer(
    case: Case, parts: Sequence[tuple[str, tuple[float, float, float, float]]]
) -> dict[str, Any]:
    """The vision model's boxes written like an answer of the measuring worker."""

    width, height = case.window[2] - case.window[0], case.window[3] - case.window[1]
    found = []
    for concept, (left, top, right, bottom) in parts:
        mask = Image.new("1", (width, height), 0)
        mask.paste(1, (round(left * width), round(top * height),
                       round(right * width), round(bottom * height)))
        out = io.BytesIO()
        mask.save(out, "PNG")
        found.append({"concept": concept, "score": 1.0, "png": out.getvalue()})
    return {"id": case.name, "route": "vlm_box", "seconds": 0.0, "error": None, "parts": found}


def painted_case(subject: str, family: str, png: bytes) -> Case:
    """A painted drawing: no true masks, so only the engine and a person can judge it."""

    with Image.open(io.BytesIO(png)) as opened:
        picture = opened.convert("RGB")
    ink = paper_mask(picture)
    window = window_around(ink.getbbox(), picture.size)
    return Case(f"painted-{subject}", family, Drawing(picture, ink, ()), window,
                crop_png(picture, window))


@dataclass(frozen=True, slots=True)
class PaintedRow:
    route: str
    threshold: float
    drawings: int
    gate_ok: int
    errors: int
    reasons: dict[str, int]  # why the engine refused, and how often


def painted_table(
    cases: Sequence[Case], answers: Sequence[Mapping[str, Any]], gate: Gate = engine_gate
) -> list[PaintedRow]:
    by_key = {(item["id"], item["route"]): item for item in answers}
    rows = []
    for route, threshold in _wanted(answers):
        results, errors = [], 0
        for case in cases:
            found, used = _found(case, by_key, route, threshold)
            errors += any(item is None or item["error"] for item in used)
            results.append(gate(case.drawing, found, case.family))
        reasons = {name: results.count(name) for name in sorted(set(results)) if name != "ok"}
        rows.append(
            PaintedRow(route, threshold, len(cases), results.count("ok"), errors, reasons)
        )
    return rows


def route_found(
    case: Case, answers: Sequence[Mapping[str, Any]], route: str, threshold: float
) -> list[PartMask]:
    by_key = {(item["id"], item["route"]): item for item in answers}
    return _found(case, by_key, route, threshold)[0]


def overlay(case: Case, found: Sequence[PartMask]) -> Image.Image:
    """The crop with each mask tinted by its concept, for a contact sheet."""

    shown = case.drawing.image.crop(case.window).convert("RGB")
    for part in found:
        tint = Image.new("RGB", shown.size, _TINTS[part.concept])
        cut = binary(part.mask.crop(case.window)).point([0] * 128 + [150] * 128)
        shown.paste(tint, (0, 0), cut)
    return shown


def route_table(
    cases: Sequence[Case], answers: Sequence[Mapping[str, Any]], gate: Gate = engine_gate
) -> list[Row]:
    """One row per route and threshold. The gate is slow, so equal sets of masks are asked once."""

    gated: dict[tuple[str, tuple[tuple[str, int], ...]], bool] = {}
    by_key = {(item["id"], item["route"]): item for item in answers}
    rows = []
    for route, threshold in _wanted(answers):
        scores, gates, errors, seconds = [], 0, 0, []
        for case in cases:
            found, used = _found(case, by_key, route, threshold)
            errors += any(item is None or item["error"] for item in used)
            seconds.append(sum(item["seconds"] for item in used if item))
            scores.append(score_drawing(case.drawing, found, case.family))
            key = (case.name, tuple((part.concept, hash(part.mask.tobytes())) for part in found))
            if key not in gated:
                gated[key] = gate(case.drawing, found, case.family) == "ok"
            gates += gated[key]
        total = summarise(scores)
        rows.append(
            Row(route, threshold, total.drawings, total.mean_overlap, total.share_all_found,
                gates, total.passes, errors, statistics.median(seconds) if seconds else 0.0)
        )
    return rows


__all__ = [
    "BOX_ROUTES", "THRESHOLDS", "Case", "PaintedRow", "Row", "agreed", "box_answer", "crop_png",
    "masks_of", "overlay", "paste_back", "painted_case", "painted_table", "route_found",
    "route_table", "scoring_cases", "subject_window",
]
