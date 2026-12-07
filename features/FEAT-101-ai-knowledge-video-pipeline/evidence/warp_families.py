"""FEAT-101 S5: bending in cells of 16 pixels against 8, on a drawing of every moving family.

    backend/.venv/Scripts/python.exe features/FEAT-101-ai-knowledge-video-pipeline/evidence/warp_families.py OUT_DIR

Offline: the benchmark's drawn recipes with their true part masks. Only this process changes the
cell size. Figures go to warp_families.json; the frame that differs most is written to OUT_DIR as
a pair (8 left, 16 right) for a person to look at.
"""

from __future__ import annotations

import hashlib
import io
import json
import sys
import time
from pathlib import Path

from PIL import Image, ImageChops

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "backend" / "src"))

SUBJECTS = (("dog", "legs"), ("car", "wheels"), ("fish", "swim"), ("bee", "wings"))
CLEARLY = 24  # grey levels


def main(out: Path) -> None:
    from sketch2life.benchmark.part_masks.scoring_set import draw_subject, load_recipe
    from sketch2life.domain.layer_scene import LayerScene
    from sketch2life.domain.layer_stage import SceneWords
    from sketch2life.infrastructure.story_video.layers import bend
    from sketch2life.infrastructure.story_video.layers.engine import (
        LayersScenePreparation,
        setting_of,
        subject_of,
    )
    from sketch2life.domain.layer_scene import plan_scene
    from sketch2life.infrastructure.story_video.modal_part_reading import PartReading

    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for name, family in SUBJECTS:
        drawing = draw_subject(load_recipe(name), "filled")

        class Reader:
            def read(self, _crop):
                return PartReading(family, "right", (("leg", (0.1, 0.7, 0.2, 1.0)),))

        class Cutter:
            def cut(self, _crop, _boxes, window):
                return [type(part)(part.concept, part.mask.crop(window)) for part in drawing.parts]

        packed = io.BytesIO()
        drawing.image.save(packed, "PNG")
        data = packed.getvalue()
        shown: dict[int, list[Image.Image]] = {}
        seconds: dict[int, float] = {}
        rig = ""
        for cell in (8, 16):
            bend._STEP = cell
            assets, _still = LayersScenePreparation(reader=Reader(), cutter=Cutter()).assets(
                data, hashlib.sha256(data).hexdigest(), {"e1": (1, 1, 19, 19)}, {"e1": name}, "e1"
            )
            rig = assets.renderer.report.rig
            words = (SceneWords(1, "Nó đi trên đồng cỏ.", setting="a meadow"),)
            scene = plan_scene(
                beats=(), subject=subject_of(assets), duration_ms=5_000, age_months=48,
                is_first=False, is_last=False,
            )
            renderer = assets.renderer
            started = time.perf_counter()
            shown[cell] = list(renderer.frames(scene, setting_of(assets, words, 1, renderer.size)))
            seconds[cell] = round(time.perf_counter() - started, 2)
        worst, worst_index = 0.0, 0
        for index, (one, other) in enumerate(zip(shown[8], shown[16], strict=True)):
            histogram = ImageChops.difference(one, other).convert("L").histogram()
            share = sum(histogram[CLEARLY:]) / (one.width * one.height)
            if share > worst:
                worst, worst_index = share, index
        pair = Image.new("RGB", (shown[8][0].width * 2 + 8, shown[8][0].height), (255, 0, 255))
        pair.paste(shown[8][worst_index], (0, 0))
        pair.paste(shown[16][worst_index], (shown[8][0].width + 8, 0))
        pair.save(out / f"{family}.png")
        rows.append({
            "subject": name, "family": family, "rig": rig, "frames": len(shown[8]),
            "draw_seconds_cell_8": seconds[8], "draw_seconds_cell_16": seconds[16],
            "worst_frame_share_of_pixels_changed": round(worst, 5), "worst_frame": worst_index,
        })
        print(rows[-1], flush=True)
    text = json.dumps({"clearly_grey_levels": CLEARLY, "subjects": rows}, indent=1) + "\n"
    (HERE / "warp_families.json").write_text(text, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main(Path(sys.argv[1]).resolve())
