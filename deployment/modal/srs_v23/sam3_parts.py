"""FEAT-099: the drawn parts of a subject as masks, from SAM 3 by name or by box.

``Sam3Concepts`` asks for a part by its English name; ``Sam3Boxes`` and ``Sam2Boxes`` are given a box
per part. The models are injected (real ones in the worker, fakes in tests). ``measure`` runs several
of them over the same pictures so that they can be compared.
"""

from __future__ import annotations

import io
import re
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np
from part_request import CONCEPTS
from PIL import Image

KEEP_SCORE = 0.1  # kept with their score, so that a threshold can be chosen afterwards
MASK_THRESHOLD = 0.5
MIN_PIXELS = 24
MAX_PIXELS = 2_000_000
MAX_DRAWINGS = 200
MAX_BOXES = 12
# A subject has one head, one body and one tail; other parts come in several.
MOST = {
    "head": 1, "body": 1, "tail": 1, "leg": 6, "wheel": 4, "wing": 4, "fin": 4, "antenna": 2,
    "beak": 1, "arm": 2,
}
_ID = re.compile(r"\A[a-z0-9][a-z0-9_-]{0,63}\Z")


@dataclass(frozen=True)
class Found:
    concept: str
    mask: np.ndarray  # bool, the size of the picture
    score: float


Box = tuple[str, list[int]]


def _array(value: Any) -> np.ndarray:
    if hasattr(value, "detach"):
        value = value.detach().float().cpu().numpy()
    return np.asarray(value)


def _mask(value: Any) -> np.ndarray:
    return _array(value) > MASK_THRESHOLD


class Sam3Concepts:
    def __init__(self, model: Any, processor: Any, no_grad: Callable[[], Any]) -> None:
        self._model, self._processor, self._no_grad = model, processor, no_grad

    def named(self, image: Image.Image, name: str) -> list[Found]:
        """Every piece found for any short name, the surest first (FEAT-101)."""

        return self._asked(image, ((name, MAX_BOXES),))

    def cut(self, image: Image.Image, concepts: Sequence[str]) -> list[Found]:
        return self._asked(image, tuple((concept, MOST[concept]) for concept in concepts))

    def _asked(self, image: Image.Image, concepts: Sequence[tuple[str, int]]) -> list[Found]:
        device = self._model.device
        picture = self._processor(images=image, return_tensors="pt").to(device)
        sizes = picture["original_sizes"].tolist()
        found: list[Found] = []
        with self._no_grad():
            embedded = self._model.get_vision_features(pixel_values=picture.pixel_values)
            for concept, most in concepts:
                words = self._processor(text=concept, return_tensors="pt").to(device)
                outputs = self._model(vision_embeds=embedded, **words)
                result = self._processor.post_process_instance_segmentation(
                    outputs,
                    threshold=KEEP_SCORE,
                    mask_threshold=MASK_THRESHOLD,
                    target_sizes=sizes,
                )[0]
                pieces = [
                    Found(concept, _mask(mask), float(score))
                    for mask, score in zip(result["masks"], result["scores"], strict=True)
                ]
                pieces = [piece for piece in pieces if piece.mask.sum() >= MIN_PIXELS]
                pieces.sort(key=lambda piece: -piece.score)
                found += pieces[:most]
        return found


class Sam3Boxes:
    def __init__(self, model: Any, processor: Any, no_grad: Callable[[], Any]) -> None:
        self._model, self._processor, self._no_grad = model, processor, no_grad

    def cut(self, image: Image.Image, boxes: Sequence[Box]) -> list[Found]:
        if not boxes:
            return []
        inputs = self._processor(
            images=image, input_boxes=[[box for _, box in boxes]], return_tensors="pt"
        ).to(self._model.device)
        with self._no_grad():
            outputs = self._model(multimask_output=False, **inputs)
        masks = self._processor.post_process_masks(
            _array(outputs.pred_masks) if not hasattr(outputs.pred_masks, "cpu")
            else outputs.pred_masks.cpu(),
            inputs["original_sizes"],
        )[0]
        masks = _array(masks)
        # One row per box; the single mask of each is the first channel.
        masks = masks.reshape(len(boxes), -1, *masks.shape[-2:])[:, 0]
        scores = _array(outputs.iou_scores).reshape(len(boxes), -1)[:, 0]
        return [
            Found(concept, _mask(mask), float(score))
            for (concept, _), mask, score in zip(boxes, masks, scores, strict=True)
            if _mask(mask).sum() >= MIN_PIXELS
        ]


class Sam2Boxes:
    """The baseline: the box prompt of SAM 2.1, which the product already has."""

    def __init__(self, predictor: Any, no_grad: Callable[[], Any]) -> None:
        self._predictor, self._no_grad = predictor, no_grad

    def cut(self, image: Image.Image, boxes: Sequence[Box]) -> list[Found]:
        if not boxes:
            return []
        found = []
        with self._no_grad():
            self._predictor.set_image(np.asarray(image))
            for concept, box in boxes:
                raw, scores, _ = self._predictor.predict(
                    box=np.array(box, dtype=np.float32), multimask_output=False
                )
                mask = _mask(raw[0])
                if mask.sum() >= MIN_PIXELS:
                    found.append(Found(concept, mask, float(_array(scores).reshape(-1)[0])))
        return found


def _encode(mask: np.ndarray) -> bytes:
    out = io.BytesIO()
    Image.fromarray(mask.astype(np.uint8) * 255).convert("1").save(out, "PNG")
    return out.getvalue()


def _read(drawing: Any) -> tuple[str, Image.Image, list[Box]]:
    try:
        name, data, boxes = drawing["id"], drawing["png"], drawing["boxes"]
        if not _ID.match(name) or not data.startswith(b"\x89PNG") or len(boxes) > MAX_BOXES:
            raise ValueError
        with Image.open(io.BytesIO(data)) as opened:
            if opened.width * opened.height > MAX_PIXELS:
                raise ValueError
            image = opened.convert("RGB")
        pixels: list[Box] = []
        for item in boxes:
            concept, (left, top, right, bottom) = item["concept"], item["box"]
            if concept not in CONCEPTS or not (0 <= left < right <= 1 and 0 <= top < bottom <= 1):
                raise ValueError
            pixels.append(
                (
                    concept,
                    [round(left * image.width), round(top * image.height),
                     round(right * image.width), round(bottom * image.height)],
                )
            )
    except (AttributeError, KeyError, OSError, TypeError, ValueError):
        raise ValueError("MODAL_INPUT_NOT_ALLOWED") from None
    return name, image, pixels


def measure(
    drawings: Sequence[Any],
    routes: dict[str, Callable[[Image.Image, list[Box]], list[Found]]],
    clock: Callable[[], float] = time.perf_counter,
) -> list[dict[str, Any]]:
    """Every route over every drawing: the masks, the seconds, and the kind of error if one failed."""

    if len(drawings) > MAX_DRAWINGS:
        raise ValueError("MODAL_INPUT_NOT_ALLOWED")
    ready = [_read(drawing) for drawing in drawings]
    answers = []
    for name, image, boxes in ready:
        for route, run in routes.items():
            started = clock()
            try:
                found, error = run(image, boxes), None
            except Exception as failed:  # noqa: BLE001 - only the kind of error leaves the worker
                found, error = [], type(failed).__name__
            answers.append(
                {
                    "id": name,
                    "route": route,
                    "seconds": clock() - started,
                    "error": error,
                    "parts": [
                        {"concept": part.concept, "score": part.score, "png": _encode(part.mask)}
                        for part in found
                    ],
                }
            )
    return answers


__all__ = ["CONCEPTS", "KEEP_SCORE", "MAX_DRAWINGS", "Found", "Sam2Boxes", "Sam3Boxes", "Sam3Concepts",
           "measure"]
