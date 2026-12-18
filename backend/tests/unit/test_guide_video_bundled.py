"""Every clip a guide pack names ships with the code and is served without any deployment directory (FEAT-113)."""

from __future__ import annotations

import json

from sketch2life.infrastructure.svg.guide_pack_library import PACK_DIRECTORY
from sketch2life.interfaces.http.routers.parent_guide_audio import BUNDLED_VIDEO_DIRECTORY


def test_every_video_a_pack_names_is_in_the_repository() -> None:
    named = set(json.loads((PACK_DIRECTORY / "_videos.json").read_text(encoding="utf-8")))
    shipped = {path.stem for path in BUNDLED_VIDEO_DIRECTORY.glob("*.webm")}
    assert named <= shipped, sorted(named - shipped)
