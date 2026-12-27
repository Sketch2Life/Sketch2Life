"""How well found parts match the true ones, and whether the engine can use them (FEAT-099 P0)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Final

from PIL import ImageChops

from sketch2life.benchmark.part_masks.scoring_set import Drawing
from sketch2life.domain.layer_rig import needed_concepts
from sketch2life.infrastructure.story_video.layers.core.art import cut_subject, paper_mask
from sketch2life.infrastructure.story_video.layers.core.bend import build_bending_rig
from sketch2life.infrastructure.story_video.layers.core.parts import (
    SAME_AT,
    PartMask,
    binary,
    cropped,
    overlap,
)

FOUND_AT: Final = SAME_AT  # a piece overlapping this much is found
# The bar of plan Rev 8, section 2.
MEAN_OVERLAP_BAR: Final = 0.60
ALL_FOUND_BAR: Final = 0.70


@dataclass(frozen=True, slots=True)
class DrawingScore:
    overlap: float  # mean overlap over the needed pieces; a missed piece counts as 0
    all_found: bool
    missing: tuple[str, ...]  # the concept of every needed piece that was not found


@dataclass(frozen=True, slots=True)
class Summary:
    drawings: int
    mean_overlap: float
    share_all_found: float
    passes: bool


def score_drawing(drawing: Drawing, found: Sequence[PartMask], family: str) -> DrawingScore:
    """Compare painted pixels only, each found mask standing for at most one true piece."""

    needed = needed_concepts(family)
    truth = [part for part in drawing.parts if part.concept in needed]
    true_masks = [ImageChops.darker(binary(part.mask), drawing.ink) for part in truth]
    found_masks = [ImageChops.darker(binary(part.mask), drawing.ink) for part in found]
    pairs = sorted(
        (
            (overlap(true_masks[i], found_masks[j]), i, j)
            for i, piece in enumerate(truth)
            for j, other in enumerate(found)
            if piece.concept == other.concept
        ),
        reverse=True,
    )
    matched: dict[int, float] = {}
    used: set[int] = set()
    for value, i, j in pairs:
        if value > 0 and i not in matched and j not in used:
            matched[i] = value
            used.add(j)
    missing = tuple(
        piece.concept for i, piece in enumerate(truth) if matched.get(i, 0.0) < FOUND_AT
    )
    mean = sum(matched.values()) / len(truth) if truth else 0.0
    return DrawingScore(mean, bool(truth) and not missing, missing)


def summarise(scores: Sequence[DrawingScore]) -> Summary:
    count = len(scores)
    mean = sum(score.overlap for score in scores) / count if count else 0.0
    share = sum(score.all_found for score in scores) / count if count else 0.0
    passes = count > 0 and mean >= MEAN_OVERLAP_BAR - 1e-9 and share >= ALL_FOUND_BAR - 1e-9
    return Summary(count, mean, share, passes)


def engine_gate(drawing: Drawing, found: Sequence[PartMask], family: str) -> str:
    """``ok`` when the engine would move parts with these masks, else why it would not."""

    subject = paper_mask(drawing.image)
    frame = subject.getbbox()
    if frame is None:
        return "NO_SUBJECT"
    art = cut_subject(drawing.image, subject)
    return build_bending_rig(art.image, family, cropped(found, frame), art.paper)[1]


__all__ = [
    "ALL_FOUND_BAR", "FOUND_AT", "MEAN_OVERLAP_BAR", "DrawingScore", "Summary", "engine_gate",
    "score_drawing", "summarise",
]
