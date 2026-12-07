"""FEAT-099 Rev 10: the bee video with its antennae taught and its legs counted as drawn.

    python features/FEAT-099-video-motion-and-guide-level/evidence/rev10_video.py

The drawing, draft pictures, kept reading and saved part masks of ``rev9_video.py``, with a new
script for scenes 3 to 5. No GPU is asked for. Sentences without a kept narration are spoken by the
CPU narration function on ``dev`` and kept in ``full_video/voice``.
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

NAME = "rev10-bee"


def story(scene) -> dict:
    """Written by hand. The painted bee shows two wings, two antennae and four legs."""

    facts = [
        ("f1", "WHAT_IT_IS", None, "Ong là một loài côn trùng.", ["côn trùng"]),
        ("f2", "PART", "cánh", "Bạn ong có hai cánh.", ["hai cánh"]),
        ("f3", "PART", "râu", "Bạn ong có hai cái râu.", ["hai", "râu"]),
        ("f4", "PART", "chân", "Tranh của con vẽ bốn cái chân.", ["bốn", "chân"]),
        ("f5", "USE", None, "Ong giúp hoa kết trái.", ["hoa", "kết trái"]),
    ]
    return {
        "title": "Bạn ong chăm chỉ",
        "facts": [
            {"id": key, "kind": kind, "part": part, "text": text, "key_terms": terms}
            for key, kind, part, text, terms in facts
        ],
        "scenes": [
            scene(1, "Bạn ong",
                  "Đây là bạn ong trong bức tranh của con. Ong là một loài côn trùng nhỏ bé.",
                  fact="f1"),
            scene(2, "Đôi cánh",
                  "Nhìn kìa, bạn ong có hai cánh mỏng. Cánh vỗ thật nhanh để đưa bạn lên cao.",
                  fact="f2", part="cánh"),
            scene(3, "Đôi râu",
                  "Bạn ong có hai cái râu. Râu giúp ong ngửi mùi hoa và sờ để nhận biết.",
                  fact="f3", part="râu"),
            scene(4, "Những cái chân",
                  "Tranh của con vẽ bốn cái chân. Ong ngoài đời có tận sáu chân đấy.",
                  fact="f4", part="chân"),
            scene(5, "Đi tìm mật",
                  "Bạn ong đi hết bông hoa này đến bông hoa khác tìm mật. Ong giúp hoa kết trái.",
                  fact="f5"),
            scene(6, "Tạm biệt",
                  "Bạn ong của con thật chăm chỉ. Chiều xuống, bạn bay về tổ để nghỉ ngơi."),
        ],
    }


def main() -> None:
    module = runpy.run_path(str(HERE / "full_video.py"), run_name="rev10")
    space = module["make"].__globals__
    space["ModalPartCutter"] = lambda route, threshold: ModalPartCutter(
        route, threshold=threshold, function=SavedCut("bee")
    )
    space["STORIES"]["bee"] = {"label": "con ong", "learning": story(space["scene"])}
    space["make"]("bee", "chain", 0.3, "drafts", NAME)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
