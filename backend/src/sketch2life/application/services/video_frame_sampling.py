"""G4 frame-sampling policy (owner plan S4, amended 2026-12-03): which frames of the final video
are looked at.

The middle frame of every scene, plus the first and the last frame of the video, in grids of at
most nine tiles: one grid up to seven scenes, two up to the fifteen-scene maximum. The version is
recorded in every G4 receipt. How well the model detects unsuitable content on these frames is not
measured by this policy.
"""

from __future__ import annotations

from typing import Final

from sketch2life.application.services.video_check_bound import TILES_PER_GRID
from sketch2life.application.video_pipeline.age_profile import MAX_SCENES
from sketch2life.application.video_pipeline.video_plan import VideoPlan

FRAME_POLICY_VERSION: Final = "scene-middle-first-last-v2"
TEXT_FREE_FRAME_POLICY_VERSION: Final = "text-free-scene-mid-edges-v2"
MAX_FRAMES: Final = MAX_SCENES + 2


def frame_grid_count(frames: int) -> int:
    """The grids that many frames need."""

    return -(-frames // TILES_PER_GRID)


class FrameSamplingError(ValueError):
    """The plan cannot be covered by the policy."""


def sample_frames(plan: VideoPlan) -> tuple[int, ...]:
    """Frame numbers of the final video, ascending and distinct."""

    total = plan.total_frames
    if total < 1 or not plan.scenes:
        raise FrameSamplingError("VIDEO_FRAMES_PLAN_INVALID")
    chosen = {0, total - 1}
    for scene in plan.scenes:
        middle = scene.start_frame + (scene.target_frames + scene.hold_frames) // 2
        if not 0 <= middle < total:
            raise FrameSamplingError("VIDEO_FRAMES_PLAN_INVALID")
        chosen.add(middle)
    if len(chosen) > MAX_FRAMES:
        raise FrameSamplingError("VIDEO_FRAMES_TOO_MANY")
    return tuple(sorted(chosen))


def frame_grids(plan: VideoPlan) -> tuple[tuple[int, ...], ...]:
    """The sampled frames, split into the grids the model is shown, in order."""

    frames = sample_frames(plan)
    return tuple(
        frames[start : start + TILES_PER_GRID] for start in range(0, len(frames), TILES_PER_GRID)
    )


__all__ = [
    "FRAME_POLICY_VERSION",
    "MAX_FRAMES",
    "FrameSamplingError",
    "frame_grid_count",
    "frame_grids",
    "sample_frames",
]
