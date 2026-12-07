"""Compare the two picture-safety questions against a local manifest."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend" / "src"))

from sketch2life.infrastructure.story_video.modal_picture_check import (
    ModalPictureCheck,
    _picture_data,
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--results", type=Path, required=True)
    parser.add_argument("--max-seconds", type=float, default=500)
    args = parser.parse_args()

    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    completed = set()
    if args.results.exists():
        with args.results.open(encoding="utf-8") as results:
            for line in results:
                row = json.loads(line)
                completed.add((row["id"], row["arm"]))

    started = time.monotonic()
    unknowns = 0
    kinds = {"current": "safety_grid", "new": "final_frame_grid"}
    for item in manifest:
        for arm in item["arms"]:
            if (item["id"], arm) in completed:
                continue
            # The limit is checked between calls only: a call cut short would be stored as an
            # answer of the model and never asked again.
            if time.monotonic() - started >= args.max_seconds:
                return 2
            picture = (args.manifest.parent / item["file"]).read_bytes()
            digest = hashlib.sha256(picture).hexdigest()
            call_started = time.monotonic()
            try:
                checker = ModalPictureCheck()
                result = checker._send(_picture_data(picture, kinds[arm], "video_assets_safety_v1"))
                check = result.get("check")
                verdict = check.get("verdict") if isinstance(check, dict) and set(check) == {"verdict"} else None
                if verdict not in ("PASS", "UNSAFE", "UNKNOWN"):
                    verdict = "UNKNOWN"
            except Exception:  # noqa: BLE001 - failures must be recorded as UNKNOWN.
                verdict = "UNKNOWN"
            row = {
                "id": item["id"], "set": item["set"], "arm": arm, "verdict": verdict,
                "seconds": time.monotonic() - call_started, "picture_sha256": digest,
            }
            with args.results.open("a", encoding="utf-8") as results:
                results.write(json.dumps(row, ensure_ascii=False) + "\n")
            completed.add((item["id"], arm))
            unknowns = unknowns + 1 if verdict == "UNKNOWN" else 0
            if unknowns >= 3:
                return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
