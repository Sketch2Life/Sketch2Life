"""FEAT-099: cutting parts with SAM 3 and the SAM 2.1 baseline; the models are fakes."""

from __future__ import annotations

import contextlib
import io
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from PIL import Image

MODAL_DIR = Path(__file__).resolve().parents[1]
if str(MODAL_DIR) not in sys.path:
    sys.path.insert(0, str(MODAL_DIR))

import sam3_parts  # noqa: E402


class Batch(dict):
    """What a processor returns: a mapping that can also be read as attributes and moved."""

    __getattr__ = dict.__getitem__

    def to(self, _device):
        return self


def square(left: int, size: int = 20, side: int = 100) -> np.ndarray:
    mask = np.zeros((side, side), dtype=bool)
    mask[10 : 10 + size, left : left + size] = True
    return mask


class ConceptModel:
    device = "cpu"

    def __init__(self, answers):
        self.answers, self.images, self.texts = answers, 0, []

    def get_vision_features(self, pixel_values):
        self.images += 1
        return "embeddings"

    def __call__(self, vision_embeds, text):
        assert vision_embeds == "embeddings"
        self.texts.append(text)
        return text


class ConceptProcessor:
    def __init__(self, model):
        self.model = model

    def __call__(self, images=None, text=None, return_tensors=None):
        if images is not None:
            return Batch(pixel_values="pixels", original_sizes=np.array([[100, 100]]))
        return Batch(text=text)

    def post_process_instance_segmentation(self, outputs, threshold, mask_threshold, target_sizes):
        assert target_sizes == [[100, 100]] and threshold == sam3_parts.KEEP_SCORE
        found = self.model.answers.get(outputs, [])
        return [{"masks": [mask for mask, _ in found], "scores": [score for _, score in found]}]


def concepts(answers):
    model = ConceptModel(answers)
    return sam3_parts.Sam3Concepts(model, ConceptProcessor(model), contextlib.nullcontext), model


def test_the_picture_is_encoded_once_and_each_concept_asked_by_name() -> None:
    cutter, model = concepts({"leg": [(square(5), 0.9), (square(60), 0.7)]})

    found = cutter.cut(Image.new("RGB", (100, 100)), ("leg", "wheel"))

    assert model.images == 1 and model.texts == ["leg", "wheel"]
    assert [(part.concept, part.score) for part in found] == [("leg", 0.9), ("leg", 0.7)]
    assert found[0].mask.dtype == bool and found[0].mask.sum() == 400


def test_a_subject_has_one_head_and_the_surest_one_wins() -> None:
    cutter, _ = concepts({"head": [(square(5), 0.4), (square(60), 0.8)]})

    found = cutter.cut(Image.new("RGB", (100, 100)), ("head",))

    assert [part.score for part in found] == [0.8]


def test_every_concept_can_be_asked_by_name_and_an_animal_has_two_feelers() -> None:
    cutter, _ = concepts({"antenna": [(square(5), 0.9), (square(40), 0.8), (square(70), 0.2)]})

    found = cutter.cut(Image.new("RGB", (100, 100)), sam3_parts.CONCEPTS)

    assert [part.score for part in found] == [0.9, 0.8]


def test_specks_are_left_out() -> None:
    cutter, _ = concepts({"leg": [(square(5, size=3), 0.9)]})

    assert cutter.cut(Image.new("RGB", (100, 100)), ("leg",)) == []


class TrackerModel:
    device = "cpu"

    def __init__(self):
        self.calls = []

    def __call__(self, multimask_output, **inputs):
        self.calls.append((multimask_output, inputs["input_boxes"]))
        count = len(inputs["input_boxes"][0])
        masks = np.stack([square(5 + 40 * i)[None] for i in range(count)])
        return SimpleNamespace(pred_masks=masks, iou_scores=np.array([[[0.9], [0.3]][:count]]))


class TrackerProcessor:
    def __call__(self, images, input_boxes, return_tensors):
        return Batch(input_boxes=input_boxes, original_sizes=np.array([[100, 100]]))

    def post_process_masks(self, masks, original_sizes):
        return [masks]


def test_all_boxes_of_a_picture_go_to_the_tracker_in_one_call() -> None:
    model = TrackerModel()
    cutter = sam3_parts.Sam3Boxes(model, TrackerProcessor(), contextlib.nullcontext)

    found = cutter.cut(
        Image.new("RGB", (100, 100)), [("leg", [5, 10, 25, 30]), ("tail", [45, 10, 65, 30])]
    )

    assert model.calls == [(False, [[[5, 10, 25, 30], [45, 10, 65, 30]]])]
    assert [(part.concept, part.score) for part in found] == [("leg", 0.9), ("tail", 0.3)]


def test_no_boxes_means_no_call() -> None:
    model = TrackerModel()
    cutter = sam3_parts.Sam3Boxes(model, TrackerProcessor(), contextlib.nullcontext)

    assert cutter.cut(Image.new("RGB", (100, 100)), []) == []
    assert model.calls == []


class Predictor:
    def __init__(self):
        self.images = 0

    def set_image(self, image):
        self.images += 1

    def predict(self, box, multimask_output):
        left = int(box[0])
        return square(left)[None], np.array([0.8]), None


def test_the_baseline_asks_sam2_box_by_box_on_one_embedding() -> None:
    predictor = Predictor()

    found = sam3_parts.Sam2Boxes(predictor, contextlib.nullcontext).cut(
        Image.new("RGB", (100, 100)), [("leg", [5, 10, 25, 30]), ("leg", [45, 10, 65, 30])]
    )

    assert predictor.images == 1
    assert [part.concept for part in found] == ["leg", "leg"]


def png(side: int = 100) -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (side, side), "white").save(out, "PNG")
    return out.getvalue()


def test_a_measurement_answers_every_route_and_one_failing_route_spoils_no_other() -> None:
    def good(image, boxes):
        return [sam3_parts.Found("leg", square(5), 0.9)]

    def broken(image, boxes):
        raise RuntimeError("out of memory on card 0: secret detail")

    ticks = iter(range(100))
    answers = sam3_parts.measure(
        [{"id": "dog-outline", "png": png(), "boxes": [{"concept": "leg", "box": [0.1, 0.1, 0.3, 0.3]}]}],
        {"text": good, "box": broken},
        clock=lambda: next(ticks),
    )

    text, box = answers
    assert (text["id"], text["route"], text["error"], text["seconds"]) == ("dog-outline", "text", None, 1)
    assert box["error"] == "RuntimeError" and box["parts"] == []
    mask = Image.open(io.BytesIO(text["parts"][0]["png"]))
    assert mask.mode == "1" and mask.getbbox() == (5, 10, 25, 30)


def test_box_shares_become_pixels_of_the_picture() -> None:
    seen = []

    def route(image, boxes):
        seen.extend(boxes)
        return []

    sam3_parts.measure(
        [{"id": "a", "png": png(200), "boxes": [{"concept": "tail", "box": [0.25, 0.5, 0.5, 1.0]}]}],
        {"box": route},
    )

    assert seen == [("tail", [50, 100, 100, 200])]


@pytest.mark.parametrize(
    "drawing",
    [
        {"id": "a", "png": b"GIF89a", "boxes": []},
        {"id": "../a", "png": png(), "boxes": []},
        {"id": "a", "png": png(), "boxes": [{"concept": "horn", "box": [0, 0, 1, 1]}]},
        {"id": "a", "png": png(), "boxes": [{"concept": "leg", "box": [0.5, 0, 0.2, 1]}]},
    ],
)
def test_a_measurement_refuses_what_it_was_not_made_for(drawing) -> None:
    with pytest.raises(ValueError, match="MODAL_INPUT_NOT_ALLOWED"):
        sam3_parts.measure([drawing], {})


def test_a_measurement_holds_a_bounded_number_of_drawings() -> None:
    drawing = {"id": "a", "png": png(), "boxes": []}

    with pytest.raises(ValueError, match="MODAL_INPUT_NOT_ALLOWED"):
        sam3_parts.measure([drawing] * (sam3_parts.MAX_DRAWINGS + 1), {})
