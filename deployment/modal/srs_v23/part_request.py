"""FEAT-099: what the vision model is asked about the parts of one drawing. Pure code.

The model chooses from closed lists only: a family of movement, the way the subject looks and a box
per part over the picture it is shown (the caller shows it the subject's crop). Boxes are asked in the
model's own form, ``bbox_2d`` on 0 to 1000: a 0 to 40 grid cut those numbers short.
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import json
from typing import Any

MAX_DRAWING_BYTES = 8 * 1024 * 1024
SCALE = 1000
MAX_PARTS = 12
# The concepts of ``layer_rig.PART_CONCEPTS`` in the backend, in the same order.
CONCEPTS = ("leg", "wheel", "wing", "tail", "fin", "antenna", "head", "body", "beak", "arm")
FAMILIES = ("legs", "wheels", "swim", "wings", "none")
FACINGS = ("left", "right", "front")
SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["family", "facing", "parts"],
    "properties": {
        "family": {"type": "string", "enum": list(FAMILIES)},
        "facing": {"type": "string", "enum": list(FACINGS)},
        "parts": {
            "type": "array",
            "minItems": 0,
            "maxItems": MAX_PARTS,
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["part", "bbox_2d"],
                "properties": {
                    "part": {"type": "string", "enum": list(CONCEPTS)},
                    "bbox_2d": {
                        "type": "array",
                        "minItems": 4,
                        "maxItems": 4,
                        "items": {"type": "integer", "minimum": 0, "maximum": SCALE},
                    },
                },
            },
        },
    },
}
PROMPT = (
    "This is a child's drawing of one subject. Say how it would move and where its drawn parts are. "
    "family: legs (it walks), wheels (it rolls), swim (it swims), wings (it flies with wings), or none. "
    "facing: left or right as its head or front points in the picture; front only when it looks at "
    "us and both sides look alike. "
    "parts: one entry for every drawn part, each leg, arm, wheel, wing, tail, fin and antenna on its own, "
    "and the head, body and beak if present. An antenna is a feeler on the head, never a leg. "
    f"Use only these names: {', '.join(CONCEPTS)}. "
    "bbox_2d: the smallest box around that part as [x1, y1, x2, y2], whole numbers from "
    f"0 to {SCALE} across the whole picture: x1, y1 its top-left corner, x2, y2 its bottom-right. "
    "List only what is really drawn."
)


def read_request(data: Any) -> tuple[bytes, str]:
    """The verified drawing and the question about it."""

    if not isinstance(data, dict) or set(data) != {"drawing_png_b64", "drawing_sha256"}:
        raise ValueError("MODAL_INPUT_NOT_ALLOWED")
    try:
        drawing = base64.b64decode(data["drawing_png_b64"], validate=True)
    except (binascii.Error, TypeError, ValueError):
        raise ValueError("MODAL_INPUT_NOT_ALLOWED") from None
    if (
        not drawing.startswith(b"\x89PNG")
        or len(drawing) > MAX_DRAWING_BYTES
        or hashlib.sha256(drawing).hexdigest() != data["drawing_sha256"]
    ):
        raise ValueError("MODAL_INPUT_NOT_ALLOWED")
    return drawing, PROMPT


def reading(answer: str) -> dict[str, Any]:
    """The checked answer, boxes as shares of the picture; boxes without area are left out."""

    try:
        value = json.loads(answer)
        if (
            not isinstance(value, dict)
            or value.get("family") not in FAMILIES
            or value.get("facing") not in FACINGS
            or not isinstance(value.get("parts"), list)
        ):
            raise ValueError
        parts = []
        for item in value["parts"][:MAX_PARTS]:
            if not isinstance(item, dict) or item.get("part") not in CONCEPTS:
                raise ValueError
            box = item.get("bbox_2d")
            if (
                not isinstance(box, list)
                or len(box) != 4
                or any(type(edge) is not int or not 0 <= edge <= SCALE for edge in box)
            ):
                raise ValueError
            left, top, right, bottom = box
            if left < right and top < bottom:
                parts.append({"concept": item["part"], "box": [edge / SCALE for edge in box]})
    except (TypeError, ValueError):
        raise RuntimeError("MODAL_MODEL_OUTPUT_INVALID") from None
    return {"family": value["family"], "facing": value["facing"], "parts": parts}


__all__ = ["CONCEPTS", "FACINGS", "FAMILIES", "MAX_PARTS", "PROMPT", "SCALE", "SCHEMA",
           "read_request", "reading"]
