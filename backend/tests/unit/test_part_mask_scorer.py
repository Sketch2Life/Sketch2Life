"""FEAT-099 P0: how well found parts match the true ones, and whether the engine can use them."""

from __future__ import annotations

import pytest
from PIL import Image, ImageChops, ImageDraw
from pinned_recipes import load_recipe

from sketch2life.benchmark.part_masks.scorer import (
    DrawingScore,
    engine_gate,
    score_drawing,
    summarise,
)
from sketch2life.benchmark.part_masks.scoring_set import draw_subject
from sketch2life.infrastructure.story_video.layers.core.parts import PartMask, part_boxes_from_masks


@pytest.fixture(scope="module")
def dog():
    return draw_subject(load_recipe("dog"), "outline")


def test_the_true_masks_score_one(dog) -> None:
    score = score_drawing(dog, dog.parts, "legs")

    assert score.overlap == pytest.approx(1.0)
    assert score.all_found is True and score.missing == ()


def test_a_missed_piece_counts_as_no_overlap(dog) -> None:
    first_leg = next(part for part in dog.parts if part.concept == "leg")

    score = score_drawing(dog, [part for part in dog.parts if part is not first_leg], "legs")

    # Six pieces are needed on this dog: four legs, the body and the head.
    assert score.overlap == pytest.approx(5 / 6)
    assert score.all_found is False and score.missing == ("leg",)


def test_one_found_mask_cannot_stand_for_two_pieces(dog) -> None:
    legs = [part for part in dog.parts if part.concept == "leg"]
    joined = legs[0].mask
    for leg in legs[1:]:
        joined = ImageChops.lighter(joined, leg.mask)
    others = [part for part in dog.parts if part.concept != "leg"]

    score = score_drawing(dog, [*others, PartMask("leg", joined)], "legs")

    assert score.all_found is False
    assert score.missing == ("leg",) * 4  # a quarter of the joined mask is under half


def test_a_mask_of_another_concept_does_not_count(dog) -> None:
    renamed = [PartMask("wing", part.mask) for part in dog.parts]

    assert score_drawing(dog, renamed, "legs").overlap == 0.0


def test_only_painted_pixels_are_compared(dog) -> None:
    """A finder returns whole regions; the empty paper inside them changes nothing."""

    padded = [
        PartMask(part.concept, ImageChops.lighter(part.mask, ImageChops.invert(dog.ink)))
        for part in dog.parts
    ]

    assert score_drawing(dog, padded, "legs").overlap == pytest.approx(1.0)


def test_ink_taken_from_elsewhere_lowers_the_overlap(dog) -> None:
    tail = next(part for part in dog.parts if part.concept == "tail")
    greedy = [
        PartMask(p.concept, ImageChops.lighter(p.mask, tail.mask)) if p.concept == "head" else p
        for p in dog.parts
    ]

    assert score_drawing(dog, greedy, "legs").overlap < 0.99


def test_the_bar_asks_for_overlap_and_for_every_needed_part() -> None:
    good, poor = DrawingScore(0.8, True, ()), DrawingScore(0.7, False, ("leg",))

    passing = summarise([good] * 7 + [poor] * 3)
    too_many_missed = summarise([good] * 6 + [poor] * 4)
    too_loose = summarise([DrawingScore(0.55, True, ())] * 10)

    assert passing.passes is True and passing.share_all_found == pytest.approx(0.7)
    assert too_many_missed.passes is False
    assert too_loose.passes is False
    assert summarise([]).passes is False


def test_boxes_for_the_rig_are_shares_of_the_subject() -> None:
    mask = Image.new("L", (200, 100), 0)
    ImageDraw.Draw(mask).rectangle((60, 40, 99, 79), fill=255)

    boxes = part_boxes_from_masks(
        [PartMask("leg", mask), PartMask("wheel", Image.new("L", (200, 100), 0))],
        (20, 0, 180, 80),
        grow=0,
    )

    assert boxes == {"chân": ((0.25, 0.5, 0.5, 1.0),)}


def test_the_engine_gate_accepts_true_masks_and_names_why_it_refuses(dog) -> None:
    assert engine_gate(dog, dog.parts, "legs") == "ok"
    assert engine_gate(dog, [], "legs") == "NO_PARTS"
