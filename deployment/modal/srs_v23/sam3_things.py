"""FEAT-101: a painted prop cut from its paper by SAM 3, asked for by its English name. Pure code.

Every piece the model is sure enough of is joined into one mask. The backend decides whether the
mask is used; without a usable one it cuts by the colour of the paper.
"""

from __future__ import annotations

import io
from collections.abc import Callable, Sequence
from typing import Any

import numpy as np
from PIL import Image

SURE = 0.3
MOST_THINGS = 24
MAX_PIXELS = 2_000_000

def _a_name(value: Any) -> bool:
    """What the backend lets a prop be called: short, one line, no letters beyond English."""

    return (
        isinstance(value, str)
        and 3 <= len(value) <= 40
        and value.isprintable()
        and not any(ch.isalpha() and not ch.isascii() for ch in value)
    )


def read(payload: Any) -> list[tuple[Image.Image, str]]:
    """The pictures and names of a listed request."""

    try:
        things = payload["things"]
        if set(payload) != {"things"} or not 1 <= len(things) <= MOST_THINGS:
            raise ValueError
        ready = []
        for item in things:
            data, name = item["png"], item["name"]
            if set(item) != {"png", "name"} or not _a_name(name) or not data.startswith(b"\x89PNG"):
                raise ValueError
            with Image.open(io.BytesIO(data)) as opened:
                if opened.width * opened.height > MAX_PIXELS:
                    raise ValueError
                ready.append((opened.convert("RGB"), name))
    except (AttributeError, KeyError, OSError, TypeError, ValueError):
        raise ValueError("MODAL_INPUT_NOT_ALLOWED") from None
    return ready


def _encode(mask: np.ndarray) -> bytes:
    out = io.BytesIO()
    Image.fromarray(mask.astype(np.uint8) * 255).convert("1").save(out, "PNG")
    return out.getvalue()


def cut(payload: Any, named: Callable[[Image.Image, str], Sequence[Any]]) -> list[dict[str, Any]]:
    """A mask per thing in order; ``None`` where nothing sure was found or the model failed."""

    answers = []
    for image, name in read(payload):
        try:
            pieces = [piece for piece in named(image, name) if piece.score >= SURE]
        except Exception as failed:  # noqa: BLE001 - only the kind of error leaves the worker
            answers.append({"png": None, "score": 0.0, "error": type(failed).__name__})
            continue
        if not pieces:
            answers.append({"png": None, "score": 0.0, "error": None})
            continue
        joined = np.logical_or.reduce([piece.mask for piece in pieces])
        answers.append(
            {"png": _encode(joined), "score": max(p.score for p in pieces), "error": None}
        )
    return answers


__all__ = ["MAX_PIXELS", "MOST_THINGS", "SURE", "cut", "read"]
