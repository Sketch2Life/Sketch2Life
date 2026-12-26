"""FEAT-101 P3: the pictures of a video's scenes: backgrounds and props, kept for a short while.

The words come from the story's direction; code adds the fixed frame (crayon, empty middle,
nothing alive, props alone on white paper). A picture is kept under the hash of its full prompt,
seed, size and model, so the video run finds what was painted during review. A prop is also cut
from its paper by name, on the same GPU. Pure code: the models are given as functions.
"""

from __future__ import annotations

import contextlib
import hashlib
from collections.abc import Callable
from pathlib import Path
from typing import Any

import sam3_things
from approved_catalogue import (
    PICTURE_PROPS,
    PLACES,
    PROPS,
    place_description,
    prop_description,
)

KINDS = ("background", "prop")
LIGHTS = ("day", "evening", "night")
SIZES = {"background": (1280, 768), "prop": (768, 768)}
MOST_PICTURES = 24
TTL_SECONDS = 2 * 60 * 60
_PNG = b"\x89PNG"
_BACKGROUND = (
    "Full-frame crayon illustration to every edge, waxy strokes, a calm picture for a young child. "
    "Empty scenery with no people, no animals, no faces, no text, no letters. "
    "{scene} {light} The middle of the picture is open and uncluttered. {lower}"
)
_LOWER = "The lower quarter is open and flat, the ground outdoors or a plain floor indoors, its far edge a straight quiet line."
_WATER_LIGHT = {
    "day": "Soft daylight filters through the water.",
    "evening": "Soft golden light filters through the water.",
    "night": "Faint blue light filters through the water.",
}
_LIGHT = {
    "day": "Bright daylight.",
    "evening": "Warm orange evening light.",
    "night": "A calm blue night with small stars.",
}
_PROP = (
    "A child's crayon drawing of one {thing}, alone in the middle of plain white paper, waxy "
    "strokes and a thick dark outline, nothing else on the paper, no ground, no shadow, no people, "
    "no animals, no faces, no text."
)

Job = tuple[str, int, int, int]  # prompt, seed, width, height
Paint = Callable[[list[Job]], list[bytes]]


def check_input(data: Any) -> list[dict[str, Any]]:
    """The pictures of a listed request."""

    if not isinstance(data, dict) or set(data) != {"pictures"}:
        raise ValueError("MODAL_INPUT_NOT_ALLOWED")
    pictures = data["pictures"]
    if not isinstance(pictures, list) or not 1 <= len(pictures) <= MOST_PICTURES:
        raise ValueError("MODAL_INPUT_NOT_ALLOWED")
    for item in pictures:
        if (
            not isinstance(item, dict)
            or set(item) != {"kind", "text", "light", "seed"}
            or item["kind"] not in KINDS
            or item["light"] not in LIGHTS
            or not isinstance(item["text"], str)
            or item["text"]
            not in (PLACES if item["kind"] == "background" else PROPS + PICTURE_PROPS)
            or type(item["seed"]) is not int
            or not 0 <= item["seed"] < 2**31
        ):
            raise ValueError("MODAL_INPUT_NOT_ALLOWED")
    return [dict(item) for item in pictures]


def job_of(item: dict[str, Any]) -> Job:
    text = item["text"]
    if item["kind"] == "prop":
        prompt = _PROP.format(thing=prop_description(text))
    else:
        underwater = text == "lake_bottom"
        text = place_description(text)
        light = (_WATER_LIGHT if underwater else _LIGHT)[item["light"]]
        lower = "An open, flat sandy bottom fills the lower quarter." if underwater else _LOWER
        prompt = _BACKGROUND.format(scene=f"{text.rstrip('.')}.", light=light, lower=lower)
    return (prompt, item["seed"], *SIZES[item["kind"]])


def _found(path: Path) -> bytes | None:
    try:
        picture = path.read_bytes()
    except OSError:
        return None
    return picture if picture.startswith(_PNG) else None


def _purge(root: Path, now: float) -> None:
    for path in root.glob("*"):
        with contextlib.suppress(OSError):
            if now - path.stat().st_mtime > TTL_SECONDS:
                path.unlink()


def painted(
    pictures: list[dict[str, Any]], *, revision: str, root: Path, paint: Paint, now: float
) -> tuple[list[bytes], dict[str, int]]:
    """A PNG per asked picture in order; the missing ones are painted in one batch."""

    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    _purge(root, now)
    keys, found, missing = [], {}, {}
    for item in pictures:
        job = job_of(item)
        key = hashlib.sha256(f"{revision}\x00{job!r}".encode()).hexdigest()
        keys.append(key)
        if key in found or key in missing:
            continue
        kept = _found(root / f"{key}.png")
        if kept is None:
            missing[key] = job
        else:
            found[key] = kept
    kept_count = sum(key in found for key in keys)
    if missing:
        results = paint(list(missing.values()))
        if len(results) != len(missing) or any(not item.startswith(_PNG) for item in results):
            raise RuntimeError("MODAL_OUTPUT_INVALID")
        for key, picture in zip(missing, results, strict=True):
            found[key] = picture
            partial = root / f"{key}.part"
            with contextlib.suppress(OSError):  # best effort: only painted again later
                partial.write_bytes(picture)
                partial.replace(root / f"{key}.png")
    return [found[key] for key in keys], {"pictures": len(keys), "kept": kept_count}


def with_room(paint: Paint, release: Callable[[], bool]) -> Paint:
    """Paint; when the card is full, free what ``release`` can and paint once more."""

    def painting(jobs: list[Job]) -> list[bytes]:
        try:
            return paint(jobs)
        except Exception as failed:
            if type(failed).__name__ != "OutOfMemoryError":
                raise
            full = failed.with_traceback(None)
        # Outside the handler, so that the failed try no longer holds memory.
        if not release():
            raise full
        return paint(jobs)

    return painting


def _mask_of(png: bytes, name: str, named: Any) -> dict[str, bytes | None] | None:
    try:
        answer = sam3_things.cut({"things": [{"png": png, "name": name}]}, named)[0]
    except Exception:  # noqa: BLE001 - the separate cutter or the paper cut stands in
        return None
    return None if answer["error"] else {"png": answer["png"]}


def cut(
    pictures: list[dict[str, Any]],
    painted_pngs: list[bytes],
    *,
    revision: str,
    root: Path,
    load: Callable[[], Any],
) -> list[dict[str, bytes | None] | None]:
    """The cut of every prop, by its name, in the order of the pictures.

    ``None``: not cut here (a background, a name the model does not take, or no working model).
    Otherwise ``{"png": mask}``, with ``None`` for a prop looked at where nothing was found.
    ``load`` gives the model, or ``None``; it is asked only when a mask is missing.
    """

    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    loaded: list[Any] = []
    cuts: list[dict[str, bytes | None] | None] = []
    for item, png in zip(pictures, painted_pngs, strict=True):
        if item["kind"] != "prop":
            cuts.append(None)
            continue
        name = prop_description(item["text"])  # the cutter is asked in plain words
        picture = hashlib.sha256(png).hexdigest()
        key = hashlib.sha256(f"{revision}\x00{picture}\x00{name}".encode()).hexdigest()
        path = root / f"{key}.mask.png"
        kept = _found(path)
        if kept is not None:
            cuts.append({"png": kept})
            continue
        if not loaded:
            try:
                loaded.append(load())
            except Exception:  # noqa: BLE001 - painting never fails because of the cut
                loaded.append(None)
        answer = None if loaded[0] is None else _mask_of(png, name, loaded[0])
        if answer is not None and answer["png"] is not None:
            with contextlib.suppress(OSError):  # best effort: only cut again later
                partial = root / f"{key}.mask.part"
                partial.write_bytes(answer["png"])
                partial.replace(path)
        cuts.append(answer)
    return cuts


def _card_use(cuda: Any) -> dict[str, float]:
    """The most the card held since the container started and what is free now, in GiB."""

    try:
        free, total = cuda.mem_get_info()
        held = {
            "peak_gb": cuda.max_memory_allocated(),
            "reserved_gb": cuda.max_memory_reserved(),
            "free_gb": free,
            "card_gb": total,
        }
        return {name: round(size / 2**30, 2) for name, size in held.items()}
    except Exception:  # noqa: BLE001 - a number for the record, never a failed painting
        return {}


def measured(
    cuts: list[dict[str, bytes | None] | None], *, times: tuple[float, float, float], cuda: Any
) -> dict[str, float | int]:
    """What one request took. ``times``: when painting began, when it ended, when cutting ended."""

    began, painted_at, ended = times
    return {
        "paint_seconds": round(painted_at - began, 2),
        "cut_seconds": round(ended - painted_at, 2),
        "props_looked_at": sum(item is not None for item in cuts),
        "masks": sum(item is not None and item["png"] is not None for item in cuts),
        **_card_use(cuda),
    }


__all__ = [
    "KINDS", "LIGHTS", "MOST_PICTURES", "SIZES", "TTL_SECONDS", "check_input", "cut", "measured",
    "painted", "with_room",
]
