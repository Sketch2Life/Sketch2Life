"""FEAT-099 Rev 9: the bee video again, without any model call.

    python features/FEAT-099-video-motion-and-guide-level/evidence/rev9_video.py

The same story, drawing and draft pictures as ``full_video.py``, made by the pipeline as it is now.
Nothing is asked of a GPU: the reading and the narration are the ones kept from the first video, and
the part masks are the saved answers of the second part batch (``parts_bench/answers.json``), taken
through the product's chain of routes. A sentence with no kept narration stops the run.
"""

from __future__ import annotations

import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "backend" / "src"))
sys.path.insert(0, str(HERE))

from saved_parts import SavedCut  # noqa: E402

from sketch2life.infrastructure.story_video.modal_part_cutter import ModalPartCutter  # noqa: E402

NAME = "rev9-bee"


class NoLiveVoice:
    def synthesize(self, spoken: str) -> bytes:
        raise SystemExit(f"no kept narration for: {spoken}")


def main() -> None:
    module = runpy.run_path(str(HERE / "full_video.py"), run_name="rev9")
    space = module["make"].__globals__
    space["ModalPartCutter"] = lambda route, threshold: ModalPartCutter(
        route, threshold=threshold, function=SavedCut("bee")
    )
    space["ModalNarrationSynthesizer"] = NoLiveVoice
    space["make"]("bee", "chain", 0.3, "drafts", NAME)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
