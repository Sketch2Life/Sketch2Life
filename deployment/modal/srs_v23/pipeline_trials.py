"""FEAT-101 P0: what a painting trial asks for. Pure code; the video path never imports it."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import video_pictures

MOST_BATCH = 8
BACKGROUND_SIZES = ((1280, 768), (1024, 576))

Job = tuple[str, int, int, int]  # prompt, seed, width, height


def read_request(payload: Any) -> tuple[list[Job], int]:
    """The jobs of the video path's own pictures, how many to paint together and, optionally,
    another background size."""

    allowed = {"pictures", "batch", "background_size"}
    if (
        not isinstance(payload, dict)
        or not {"pictures", "batch"} <= set(payload) <= allowed
        or type(payload["batch"]) is not int
        or not 1 <= payload["batch"] <= MOST_BATCH
    ):
        raise ValueError("MODAL_INPUT_NOT_ALLOWED")
    size = payload.get("background_size")
    if size is not None and tuple(size) not in BACKGROUND_SIZES:
        raise ValueError("MODAL_INPUT_NOT_ALLOWED")
    pictures = video_pictures.check_input({"pictures": payload["pictures"]})
    jobs = []
    for item in pictures:
        prompt, seed, width, height = video_pictures.job_of(item)
        if size is not None and item["kind"] == "background":
            width, height = size
        jobs.append((prompt, seed, width, height))
    return jobs, payload["batch"]


def painted_in_batches(
    jobs: list[Job], batch: int, paint: Callable[[list[Job]], list[bytes]]
) -> list[bytes]:
    """A picture per job in order; jobs of one size are painted ``batch`` at a time."""

    by_size: dict[tuple[int, int], list[int]] = {}
    for place, (_prompt, _seed, width, height) in enumerate(jobs):
        by_size.setdefault((width, height), []).append(place)
    painted: dict[int, bytes] = {}
    for places in by_size.values():
        for start in range(0, len(places), batch):
            group = places[start : start + batch]
            results = paint([jobs[place] for place in group])
            painted.update(zip(group, results, strict=True))
    return [painted[place] for place in range(len(jobs))]


__all__ = ["BACKGROUND_SIZES", "MOST_BATCH", "painted_in_batches", "read_request"]
