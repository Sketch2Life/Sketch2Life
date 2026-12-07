"""The saved part masks of the second batch, answered for whatever crop the engine shows.

The batch cut each painted drawing in the scorer's window; the engine's window is a little
different. A saved mask is put back on the whole drawing and cut to the engine's window, found by
looking the crop up in the drawing pixel for pixel. No model is called.
"""

from __future__ import annotations

import base64
import io
import json
from pathlib import Path

from PIL import Image
from sketch2life.benchmark.part_masks.report import painted_case

BENCH = Path(__file__).resolve().parent / "parts_bench"


def _place_of(crop: Image.Image, drawing: Image.Image) -> tuple[int, int]:
    """The top left corner of ``crop`` in ``drawing``."""

    row = crop.height // 2
    wanted = crop.crop((0, row, crop.width, row + 1)).tobytes()
    for y in range(drawing.height - crop.height + 1):
        line = drawing.crop((0, y + row, drawing.width, y + row + 1)).tobytes()
        at = line.find(wanted)
        while at >= 0:
            x = at // 3
            if at % 3 == 0 and drawing.crop(
                (x, y, x + crop.width, y + crop.height)
            ).tobytes() == crop.tobytes():
                return x, y
            at = line.find(wanted, at + 1)
    raise SystemExit("the crop is not a piece of the painted drawing")


class SavedCut:
    """Stands where the Modal function stands: ``spawn(payload).get(timeout)``."""

    def __init__(self, subject: str) -> None:
        png = (BENCH / "painted" / f"{subject}.png").read_bytes()
        self._case = painted_case(subject, "legs", png)  # only its window is used

    def spawn(self, payload):
        shown = Image.open(io.BytesIO(payload["drawings"][0]["png"])).convert("RGB")
        drawing = self._case.drawing.image
        left, top = _place_of(shown, drawing)
        window = (left, top, left + shown.width, top + shown.height)

        def moved(png: str) -> bytes:
            whole = Image.new("L", drawing.size, 0)
            with Image.open(io.BytesIO(base64.b64decode(png))) as cut:
                whole.paste(cut.convert("L"), self._case.window[:2])
            out = io.BytesIO()
            whole.crop(window).save(out, "PNG")
            return out.getvalue()

        saved = json.loads((BENCH / "answers.json").read_text(encoding="utf-8"))["answers"]
        answers = [
            {**item, "parts": [{**part, "png": moved(part["png"])} for part in item["parts"]]}
            for item in saved
            if item["id"] == self._case.name and item["route"] in payload["routes"]
        ]

        class Call:
            def get(self, timeout):
                return {"answers": answers}

        return Call()
