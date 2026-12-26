"""FEAT-099 P1: from the answers of the measuring worker to one table per route."""

from __future__ import annotations

import io

import numpy as np
from PIL import Image

from sketch2life.benchmark.part_masks.report import (
    THRESHOLDS,
    agreed,
    box_answer,
    overlay,
    painted_case,
    painted_table,
    paste_back,
    route_found,
    route_table,
    scoring_cases,
    subject_window,
)
from sketch2life.infrastructure.story_video.layers.core.parts import PartMask


def one_bit(mask: Image.Image) -> bytes:
    out = io.BytesIO()
    mask.convert("1").save(out, "PNG")
    return out.getvalue()


def answer(case, route: str, parts, seconds: float = 0.5, error: str | None = None) -> dict:
    return {
        "id": case.name,
        "route": route,
        "seconds": seconds,
        "error": error,
        "parts": [
            {"concept": part.concept, "score": score, "png": one_bit(part.mask.crop(case.window))}
            for part, score in parts
        ],
    }


def test_the_window_holds_the_subject_with_a_margin_inside_the_picture() -> None:
    picture = Image.new("RGB", (200, 100), (247, 244, 236))
    picture.paste((20, 20, 20), (2, 20, 102, 60))

    left, top, right, bottom = subject_window(picture)

    assert left == 0 and top < 20 and right > 102 and bottom > 60
    assert right <= 200 and bottom <= 100


def test_a_blank_picture_is_shown_whole() -> None:
    assert subject_window(Image.new("RGB", (80, 60), "white")) == (0, 0, 80, 60)


def test_a_mask_of_the_crop_goes_back_to_its_place() -> None:
    cut = Image.new("L", (20, 10), 0)
    cut.paste(255, (0, 0, 5, 5))

    full = paste_back(one_bit(cut), (30, 40, 50, 50), (100, 100))

    assert full.mode == "L" and full.getbbox() == (30, 40, 35, 45)


def test_the_cases_cover_every_recipe_drawing_in_every_style() -> None:
    cases = scoring_cases()

    assert len(cases) == 35 * 3
    assert [case.name for case in scoring_cases(("dog",))] == [
        "dog-outline", "dog-wobbly", "dog-filled"
    ]
    assert len({case.name for case in cases}) == len(cases)
    first = cases[0]
    shown = Image.open(io.BytesIO(first.crop_png))
    assert shown.size == (first.window[2] - first.window[0], first.window[3] - first.window[1])


def box_mask(left: int, right: int) -> Image.Image:
    array = np.zeros((100, 100), dtype=np.uint8)
    array[10:40, left:right] = 255
    return Image.fromarray(array)


def test_agreement_keeps_the_box_mask_where_the_named_one_overlaps_it() -> None:
    named = [PartMask("leg", box_mask(10, 30)), PartMask("tail", box_mask(60, 70))]
    boxed = [PartMask("leg", box_mask(12, 30)), PartMask("wheel", box_mask(10, 30))]

    kept = agreed(named, boxed)

    assert [(part.concept, part.mask.getbbox()) for part in kept] == [("leg", (12, 10, 30, 40))]


def test_a_part_named_twice_counts_once_as_the_product_counts_it() -> None:
    case = scoring_cases(("dog",))[0]
    leg = next(part for part in case.drawing.parts if part.concept == "leg")
    named = answer(case, "sam3_text", [(leg, 0.4), (leg, 0.9)])

    assert len(route_found(case, [named], "sam3_text", 0.2)) == 1
    boxed = answer(case, "sam3_box", [(leg, 0.9), (leg, 0.9)])
    assert len(route_found(case, [boxed], "sam3_box", 0.0)) == 2


def test_each_route_gets_a_row_and_the_true_masks_pass_the_bar() -> None:
    cases = scoring_cases(("dog",))
    answers = []
    for case in cases:
        true = [(part, 0.9) for part in case.drawing.parts]
        answers.append(answer(case, "sam3_text", true, seconds=0.2))
        answers.append(answer(case, "sam3_box", true, seconds=0.4))
        answers.append(answer(case, "sam2_box", [], error="RuntimeError"))

    rows = {(row.route, row.threshold): row for row in route_table(cases, answers)}

    best = rows[("sam3_text", THRESHOLDS[-1])]
    assert best.mean_overlap > 0.999 and best.share_all_found == 1.0 and best.passes
    assert best.gate_ok == 3 and best.drawings == 3 and best.median_seconds == 0.2
    assert rows[("agree", THRESHOLDS[0])].passes
    assert rows[("sam3_box", 0.0)].passes
    failed = rows[("sam2_box", 0.0)]
    assert failed.errors == 3 and failed.mean_overlap == 0.0 and not failed.passes


def test_a_higher_threshold_drops_unsure_masks_and_each_set_of_masks_is_gated_once() -> None:
    case = scoring_cases(("dog",))[0]
    unsure = [(part, 0.25) for part in case.drawing.parts]
    asked = []

    def gate(drawing, found, family):
        asked.append(len(found))
        return "ok" if found else "NO_PARTS"

    rows = {(row.route, row.threshold): row for row in
            route_table([case], [answer(case, "sam3_text", unsure)], gate=gate)}

    assert rows[("sam3_text", 0.2)].mean_overlap > 0.999
    assert rows[("sam3_text", 0.3)].mean_overlap == 0.0
    assert sorted(asked) == [0, len(unsure)]
    assert rows[("sam3_text", 0.2)].gate_ok == 1 and rows[("sam3_text", 0.3)].gate_ok == 0


def test_the_model_boxes_alone_are_a_route_of_their_own() -> None:
    case = scoring_cases(("dog",))[0]
    made = box_answer(case, [("leg", (0.0, 0.5, 0.5, 1.0))])

    assert (made["id"], made["route"], made["error"]) == (case.name, "vlm_box", None)
    cut = Image.open(io.BytesIO(made["parts"][0]["png"]))
    assert cut.size == (case.window[2] - case.window[0], case.window[3] - case.window[1])
    assert cut.getbbox() == (0, round(cut.height * 0.5), round(cut.width * 0.5), cut.height)
    assert [row.route for row in route_table([case], [made], gate=lambda *_: "ok")] == ["vlm_box"]


def painted() -> object:
    picture = Image.new("RGB", (300, 200), (250, 250, 250))
    picture.paste((200, 40, 40), (100, 50, 200, 150))
    out = io.BytesIO()
    picture.save(out, "PNG")
    return painted_case("dog", "legs", out.getvalue())


def test_a_painted_drawing_has_no_true_masks_and_is_judged_by_the_engine() -> None:
    case = painted()
    mask = Image.new("L", case.drawing.image.size, 0)
    mask.paste(255, (100, 100, 120, 150))
    answers = [answer(case, "sam3_box", [(PartMask("leg", mask), 0.9)])]
    seen = []

    def gate(drawing, found, family):
        seen.append((family, [part.concept for part in found]))
        return "NO_BODY"

    rows = painted_table([case], answers, gate=gate)

    assert case.name == "painted-dog" and case.drawing.parts == ()
    assert [(row.route, row.threshold, row.gate_ok, row.drawings) for row in rows] == [
        ("sam3_box", 0.0, 0, 1)
    ]
    assert rows[0].reasons == {"NO_BODY": 1}
    assert seen == [("legs", ["leg"])]


def test_the_masks_are_laid_over_the_crop_for_the_owner_to_look_at() -> None:
    case = painted()
    mask = Image.new("L", case.drawing.image.size, 0)
    mask.paste(255, (100, 50, 200, 150))

    shown = overlay(case, [PartMask("body", mask)])

    assert shown.size == (case.window[2] - case.window[0], case.window[3] - case.window[1])
    inside = shown.getpixel((shown.width // 2, shown.height // 2))
    assert inside != (200, 40, 40)
