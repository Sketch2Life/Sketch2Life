"""FEAT-099 P0: drawings with exact part masks, made from the drawing recipes."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from PIL import ImageChops

from sketch2life.benchmark.part_masks.scoring_set import (
    PAINTED_PROMPTS,
    STYLES,
    draw_subject,
    scored_subjects,
)
from sketch2life.domain.drawing_recipe import Recipe, parse_recipe
from sketch2life.domain.layer_profiles import RIG_FAMILIES
from sketch2life.domain.layer_rig import PART_CONCEPTS, concept_of_part, needed_concepts

RECIPES = Path(__file__).resolve().parents[2] / "src/sketch2life/resources/drawing_recipes"


def recipe(subject: str) -> Recipe:
    return parse_recipe(json.loads((RECIPES / f"vi.{subject}.simple.json").read_text("utf-8")))


@pytest.mark.parametrize(
    ("name", "concept"),
    [
        ("chân", "leg"),
        ("chân trước", "leg"),
        ("bánh sau", "wheel"),
        ("bánh xe", "wheel"),
        ("cánh trên", "wing"),
        ("cánh hoa", None),
        ("đuôi", "tail"),
        ("vây bụng", "fin"),
        ("đầu", "head"),
        ("đầu xe", None),
        ("thân xe", "body"),
        ("bụng", "body"),
        ("lông bụng", None),
        ("mắt", None),
    ],
)
def test_a_part_name_of_a_recipe_maps_to_one_concept(name: str, concept: str | None) -> None:
    assert concept_of_part(name) == concept


def test_each_family_needs_its_moving_concept_and_what_stays_still() -> None:
    assert needed_concepts("legs") == ("leg", "body", "head")
    assert needed_concepts("wheels") == ("wheel",)
    assert needed_concepts("wings") == ("wing", "body")
    assert needed_concepts("swim") == ("tail", "fin", "body")
    assert set(PART_CONCEPTS) == {
        "leg", "wheel", "wing", "tail", "fin", "antenna", "head", "body", "beak", "arm"
    }


@pytest.mark.parametrize("subject", ["cat", "goat", "rabbit", "bee"])
def test_a_part_called_rau_is_not_scored_since_it_is_also_a_whisker_or_a_beard(subject) -> None:
    parts = draw_subject(recipe(subject), "outline").parts

    assert "antenna" not in {part.concept for part in parts}


def test_the_set_holds_every_recipe_subject_with_moving_parts() -> None:
    subjects = scored_subjects()

    assert len(subjects) == 35
    assert all(RIG_FAMILIES[subject] == family for subject, family in subjects)
    assert STYLES == ("outline", "wobbly", "filled")


def test_a_drawing_has_the_pieces_of_each_concept_apart() -> None:
    drawing = draw_subject(recipe("dog"), "outline")

    counts = {concept: 0 for concept in PART_CONCEPTS}
    for part in drawing.parts:
        counts[part.concept] += 1
    assert counts == {
        "leg": 4, "wheel": 0, "wing": 0, "tail": 1, "fin": 0, "antenna": 0, "head": 1, "body": 1,
        "beak": 0, "arm": 0,
    }


def test_masks_are_drawn_pixels_and_no_pixel_has_two_owners() -> None:
    drawing = draw_subject(recipe("car"), "filled")

    assert drawing.parts
    for part in drawing.parts:
        assert part.mask.size == drawing.image.size and part.mask.mode == "L"
        assert part.mask.getbbox() is not None
        assert ImageChops.subtract(part.mask, drawing.ink).getbbox() is None
    for index, one in enumerate(drawing.parts):
        for other in drawing.parts[index + 1 :]:
            assert ImageChops.multiply(one.mask, other.mask).getbbox() is None


def test_marks_inside_a_part_belong_to_it() -> None:
    """A hub circle lies within its wheel, so each wheel mask covers its middle."""

    drawing = draw_subject(recipe("car"), "outline")

    for wheel in (part for part in drawing.parts if part.concept == "wheel"):
        left, top, right, bottom = wheel.mask.getbbox()
        middle = ((left + right) // 2, (top + bottom) // 2)
        width = right - left
        hub = wheel.mask.crop(
            (middle[0] - width // 4, middle[1] - width // 4,
             middle[0] + width // 4, middle[1] + width // 4)
        )
        assert hub.getbbox() is not None


def test_ears_are_counted_with_the_head() -> None:
    drawing = draw_subject(recipe("dog"), "outline")
    head = next(part for part in drawing.parts if part.concept == "head")
    # The ear of the dog recipe reaches left of the head outline (x 50 on the 0 to 100 grid,
    # where the head starts at 58).
    assert head.mask.getbbox()[0] < 100 + 6 * 55


@pytest.mark.parametrize(("subject", "mark"), [("elephant", "vòi"), ("sparrow", "mỏ"),
                                               ("chicken", "mào")])
def test_what_sticks_out_of_a_head_is_part_of_it(subject: str, mark: str) -> None:
    drawn = recipe(subject)
    points = [
        (100 + 6 * x, 6 * y)
        for step in drawn.steps if step.part == mark
        for stroke in step.strokes for x, y in stroke.samples
    ]
    head = next(part for part in draw_subject(drawn, "outline").parts if part.concept == "head")
    left, top, right, bottom = head.mask.getbbox()

    assert left - 8 <= min(x for x, _ in points) and max(x for x, _ in points) <= right + 8
    assert top - 8 <= min(y for _, y in points) and max(y for _, y in points) <= bottom + 8


def test_the_feathers_of_one_tail_are_one_piece() -> None:
    parts = draw_subject(recipe("chicken"), "outline").parts

    assert [part.concept for part in parts].count("tail") == 1


def test_only_what_sits_at_the_middle_of_a_wheel_turns_with_it() -> None:
    """The frame of a bicycle reaches into a wheel but is not part of it."""

    parts = draw_subject(recipe("bicycle"), "filled").parts
    wheels = [part.mask.getbbox() for part in parts if part.concept == "wheel"]
    frame = [
        (100 + 6 * x, 6 * y)
        for step in recipe("bicycle").steps if step.part == "khung"
        for stroke in step.strokes for x, y in stroke.samples
    ]
    for part in (p for p in parts if p.concept == "wheel"):
        left, top, right, bottom = part.mask.getbbox()
        centre, radius = ((left + right) / 2, (top + bottom) / 2), (right - left) / 2
        inside = [
            point for point in frame
            if 0.35 * radius < ((point[0] - centre[0]) ** 2 + (point[1] - centre[1]) ** 2) ** 0.5
            < 0.75 * radius
        ]
        held = sum(part.mask.getpixel((round(x), round(y))) > 0 for x, y in inside)
        assert held <= 0.1 * len(inside)
    assert len(wheels) == 2


def test_the_same_input_draws_the_same_picture_and_styles_differ() -> None:
    first = draw_subject(recipe("fish"), "wobbly")
    again = draw_subject(recipe("fish"), "wobbly")
    other = draw_subject(recipe("fish"), "filled")

    assert first.image.tobytes() == again.image.tobytes()
    assert first.image.tobytes() != other.image.tobytes()


def test_every_subject_in_every_style_shows_each_needed_concept() -> None:
    for subject, family in scored_subjects():
        for style in STYLES:
            found = {part.concept for part in draw_subject(recipe(subject), style).parts}
            needed = set(needed_concepts(family))
            if family == "swim":
                assert found & {"tail", "fin"} and "body" in found, (subject, style)
            else:
                # Some recipes draw no head part of their own (turtle has one, vehicles none).
                assert needed - {"head"} <= found, (subject, style, found)


def test_twelve_painted_drawings_are_asked_for_without_any_real_picture() -> None:
    assert len(PAINTED_PROMPTS) == 12
    assert {family for _subject, family, _prompt in PAINTED_PROMPTS} == {
        "legs", "wheels", "swim", "wings"
    }
    for subject, family, prompt in PAINTED_PROMPTS:
        assert RIG_FAMILIES[subject] == family
        assert "crayon drawing" in prompt and "white paper" in prompt
