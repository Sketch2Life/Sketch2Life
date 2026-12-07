"""The structural worst case of the safety checks of one video (owner decision 3 of 2026-12-03).

Used to bound what is composed (more is refused) and to size the compute reservation made before
admission. Per scene: the backdrop and the strip in front of it; at most three standing props, an
anchored branch and a ball (``layers/setting.py``). Grids hold nine tiles, and every grid may be
asked twice. The final video adds the frame grids: the middle of every scene, the first and the
last frame.
"""

from __future__ import annotations

from typing import Final

from sketch2life.application.video_pipeline.age_profile import MAX_SCENES
from sketch2life.domain.safety_receipt import PICTURE_CHECKS_PER_SUBJECT

TILES_PER_GRID: Final = 9
MAX_BACKGROUNDS_PER_SCENE: Final = 2
MAX_PROPS_PER_SCENE: Final = 5
MAX_COMPOSED_ASSETS: Final = MAX_SCENES * (MAX_BACKGROUNDS_PER_SCENE + MAX_PROPS_PER_SCENE)
MAX_ASSET_GRIDS: Final = -(-MAX_COMPOSED_ASSETS // TILES_PER_GRID)
MAX_SAMPLED_FRAMES: Final = MAX_SCENES + 2
FRAME_GRIDS: Final = -(-MAX_SAMPLED_FRAMES // TILES_PER_GRID)
WORST_CASE_PICTURE_CHECKS: Final = (MAX_ASSET_GRIDS + FRAME_GRIDS) * PICTURE_CHECKS_PER_SUBJECT

__all__ = [
    "FRAME_GRIDS",
    "MAX_ASSET_GRIDS",
    "MAX_BACKGROUNDS_PER_SCENE",
    "MAX_COMPOSED_ASSETS",
    "MAX_PROPS_PER_SCENE",
    "MAX_SAMPLED_FRAMES",
    "TILES_PER_GRID",
    "WORST_CASE_PICTURE_CHECKS",
]
