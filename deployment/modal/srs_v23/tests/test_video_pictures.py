"""FEAT-101 P3: the pictures of a video's scenes, painted once and kept for the video run."""

from __future__ import annotations

import ast
import io
import os
import re
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from PIL import Image

MODAL_DIR = Path(__file__).resolve().parents[1]
if str(MODAL_DIR) not in sys.path:
    sys.path.insert(0, str(MODAL_DIR))

import video_pictures  # noqa: E402

PNG = b"\x89PNG\r\n\x1a\n"


def asked(*pictures: dict[str, Any]) -> dict[str, Any]:
    return {"pictures": list(pictures) or [picture()]}


def picture(**changes: Any) -> dict[str, Any]:
    return {
        "kind": "background", "text": "garden", "light": "day",
        "seed": 7, **changes,
    }


class Painter:
    def __init__(self) -> None:
        self.batches: list[list[tuple[str, int, int, int]]] = []

    def __call__(self, jobs):
        self.batches.append(list(jobs))
        return [PNG + f"{prompt}|{seed}".encode() for prompt, seed, _w, _h in jobs]


def run(tmp_path, data, painter, *, now=1_000.0, revision="r1"):
    return video_pictures.painted(
        video_pictures.check_input(data), revision=revision, root=tmp_path, paint=painter, now=now
    )


def test_the_picture_words_are_framed_by_code(tmp_path) -> None:
    painter = Painter()
    prop = picture(kind="prop", text="market_stall")

    run(tmp_path, asked(picture(light="night"), prop), painter)

    background, thing = painter.batches[0]
    assert background[2:] == (1280, 768) and thing[2:] == (768, 768)
    assert "no people, no animals" in background[0] and " garden. " in background[0]
    assert "night" in background[0]
    assert "one market stall," in thing[0] and "plain white paper" in thing[0]
    assert "market_stall" not in thing[0]


def test_all_missing_pictures_are_painted_in_one_batch_in_order(tmp_path) -> None:
    painter = Painter()
    data = asked(picture(seed=1), picture(seed=2), picture(seed=1))

    pictures, counts = run(tmp_path, data, painter)

    assert len(painter.batches) == 1 and len(painter.batches[0]) == 2
    assert pictures[0] == pictures[2] != pictures[1]
    assert counts == {"pictures": 3, "kept": 0}


def test_a_kept_picture_is_not_painted_again(tmp_path) -> None:
    run(tmp_path, asked(picture(seed=1)), Painter())
    again = Painter()

    _pictures, counts = run(tmp_path, asked(picture(seed=1), picture(seed=2)), again, now=1_100.0)

    assert [seed for _p, seed, _w, _h in again.batches[0]] == [2]
    assert counts["kept"] == 1


def test_nothing_to_paint_loads_no_model(tmp_path) -> None:
    run(tmp_path, asked(), Painter())

    def never(_jobs):
        raise AssertionError("the model must stay unloaded")

    run(tmp_path, asked(), never, now=1_001.0)


def test_another_model_paints_again(tmp_path) -> None:
    run(tmp_path, asked(), Painter())
    again = Painter()

    run(tmp_path, asked(), again, revision="r2")

    assert again.batches


def test_pictures_are_removed_after_two_hours(tmp_path) -> None:
    run(tmp_path, asked(), Painter())
    # Near the present: exFAT cannot store a date before 1980.
    old = time.time() - 3 * 3600
    for path in tmp_path.rglob("*.png"):
        os.utime(path, (old, old))
    again = Painter()

    run(tmp_path, asked(), again, now=time.time())

    assert again.batches


def test_a_damaged_painting_is_refused(tmp_path) -> None:
    with pytest.raises(RuntimeError, match="MODAL_OUTPUT_INVALID"):
        run(tmp_path, asked(), lambda jobs: [b"nope" for _job in jobs])
    assert not list(tmp_path.rglob("*.png"))


@pytest.mark.parametrize(
    "changes",
    [
        {"kind": "person"},
        {"text": "A child in a park."},
        {"text": "Khu vườn đầy nắng."},
        {"text": "no"},
        {"text": "x" * 301},
        {"text": "A sunny garden with round bushes."},
        {"text": "flower"},  # a prop code is no place
        {"kind": "prop", "text": "red barn"},
        {"kind": "prop", "text": "garden"},
        {"light": "noon"},
        {"seed": -1},
        {"seed": True},
        {"extra": 1},
    ],
)
def test_other_requests_are_refused(changes) -> None:
    with pytest.raises(ValueError, match="MODAL_INPUT_NOT_ALLOWED"):
        video_pictures.check_input(asked(picture(**changes)))


@pytest.mark.parametrize("data", [None, {}, {"pictures": []}, {"pictures": [picture()] * 25}])
def test_the_number_of_pictures_is_bounded(data) -> None:
    with pytest.raises(ValueError, match="MODAL_INPUT_NOT_ALLOWED"):
        video_pictures.check_input(data)


def test_the_painting_app_serves_the_function() -> None:
    source = (MODAL_DIR / "flux_image_app.py").read_text(encoding="utf-8")
    functions = {
        node.name for node in ast.parse(source).body if isinstance(node, ast.FunctionDef)
    }

    assert "paint_video_pictures" in functions
    assert 'name="paint-video-pictures"' in source
    assert '"/root/video_pictures.py"' in source


def test_a_room_is_not_asked_to_have_grass_under_it() -> None:
    prompt = video_pictures.job_of(
        {"kind": "background", "text": "classroom", "light": "day", "seed": 1}
    )[0]

    assert "a plain floor indoors" in prompt and "ground outdoors" in prompt


# ---------------------------------------------------------------- cutting what was painted
def painted_png(shade: int = 200) -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (64, 64), (shade, 40, 40)).save(out, "PNG")
    return out.getvalue()


class Piece:
    def __init__(self, score: float = 0.9) -> None:
        self.score = score
        self.mask = np.zeros((64, 64), dtype=bool)
        self.mask[8:40, 8:40] = True


class Sam:
    """Loads once per call that needs it, and finds one piece unless told otherwise."""

    def __init__(self, *, usable: bool = True, pieces=None, error: Exception | None = None):
        self.loads, self.names = 0, []
        self.usable, self.pieces, self.error = usable, pieces, error

    def load(self):
        self.loads += 1
        return self.named if self.usable else None

    def named(self, image, name):
        self.names.append(name)
        if self.error:
            raise self.error
        return [Piece()] if self.pieces is None else self.pieces


def cuts(tmp_path, items, pictures, sam):
    return video_pictures.cut(
        video_pictures.check_input({"pictures": items}), pictures, revision="sam-1",
        root=tmp_path, load=sam.load,
    )


def test_underwater_background_asks_for_a_sandy_bottom_and_filtered_light():
    prompt, *_ = video_pictures.job_of({
        "kind": "background", "text": "lake_bottom",
        "light": "evening", "seed": 1,
    })
    assert "An open, flat sandy bottom fills the lower quarter." in prompt
    assert "Soft golden light filters through the water." in prompt
    assert "ground outdoors" not in prompt and "plain floor indoors" not in prompt


def test_a_prop_comes_back_with_a_mask_and_a_background_without(tmp_path) -> None:
    sam = Sam()
    items = [picture(), picture(kind="prop", text="market_stall", seed=2)]

    first, second = cuts(tmp_path, items, [painted_png(1), painted_png(2)], sam)

    assert first is None and second["png"].startswith(PNG[:4])
    assert sam.names == ["market stall"]
    with Image.open(io.BytesIO(second["png"])) as mask:
        assert mask.size == (64, 64)


def test_only_backgrounds_load_no_cutter(tmp_path) -> None:
    sam = Sam()

    assert cuts(tmp_path, [picture()], [painted_png()], sam) == [None]
    assert sam.loads == 0


def test_a_kept_mask_is_not_computed_again(tmp_path) -> None:
    item = picture(kind="prop", text="market_stall")
    first = cuts(tmp_path, [item], [painted_png()], Sam())
    again = Sam()

    assert cuts(tmp_path, [item], [painted_png()], again) == first
    assert again.loads == 0


def test_nothing_found_is_said_and_not_confused_with_not_cut(tmp_path) -> None:
    item = picture(kind="prop", text="market_stall")

    assert cuts(tmp_path, [item], [painted_png()], Sam(pieces=[])) == [{"png": None}]


@pytest.mark.parametrize(
    "sam", [Sam(usable=False), Sam(error=RuntimeError("model detail"))], ids=["unusable", "fails"]
)
def test_without_a_working_cutter_the_entry_says_not_cut(tmp_path, sam) -> None:
    item = picture(kind="prop", text="market_stall")

    assert cuts(tmp_path, [item, {**item, "seed": 9}], [painted_png(1), painted_png(2)], sam) == [
        None, None,
    ]
    assert sam.loads == 1


def test_a_name_the_cutter_cannot_take_is_left_uncut_and_the_others_are_cut(tmp_path) -> None:
    class RefusesOneName(Sam):
        def named(self, image, name):
            if name == "puddle":
                raise ValueError("name not taken")
            return super().named(image, name)

    refused = picture(kind="prop", text="puddle")
    taken = picture(kind="prop", text="market_stall", seed=2)

    pictures = [painted_png(1), painted_png(2)]

    first, second = cuts(tmp_path, [refused, taken], pictures, RefusesOneName())

    assert first is None and second["png"] is not None


class OutOfMemoryError(RuntimeError):
    pass


def test_painting_out_of_memory_releases_the_cutter_and_paints_once_more() -> None:
    painter, released, tries = Painter(), [], []

    def paint(jobs):
        tries.append(len(jobs))
        if len(tries) == 1:
            raise OutOfMemoryError("CUDA out of memory")
        return painter(jobs)

    result = video_pictures.with_room(paint, lambda: released.append(True) or True)(
        [("a", 1, 8, 8)]
    )

    assert tries == [1, 1] and released == [True] and result


@pytest.mark.parametrize(("error", "freed"), [
    (OutOfMemoryError("full"), False), (RuntimeError("other"), True),
])
def test_other_painting_errors_and_a_full_card_with_nothing_to_free_pass_on(error, freed) -> None:
    def paint(_jobs):
        raise error

    with pytest.raises(type(error)):
        video_pictures.with_room(paint, lambda: freed)([("a", 1, 8, 8)])


class Card:
    """What ``torch.cuda`` reports: bytes held at most, bytes reserved, bytes free and in all."""

    def max_memory_allocated(self) -> int:
        return 20 * 2**30

    def max_memory_reserved(self) -> int:
        return 22 * 2**30

    def mem_get_info(self) -> tuple[int, int]:
        return 24 * 2**30, 48 * 2**30


def test_a_painting_says_its_seconds_its_masks_and_the_card_memory() -> None:
    cuts_made = [None, {"png": PNG}, {"png": None}]

    said = video_pictures.measured(cuts_made, times=(10.0, 22.5, 24.25), cuda=Card())

    assert said == {
        "paint_seconds": 12.5, "cut_seconds": 1.75, "props_looked_at": 2, "masks": 1,
        "peak_gb": 20.0, "reserved_gb": 22.0, "free_gb": 24.0, "card_gb": 48.0,
    }


def test_a_card_that_cannot_be_read_only_leaves_the_memory_out() -> None:
    said = video_pictures.measured([None], times=(1.0, 2.0, 2.0), cuda=object())

    assert said == {"paint_seconds": 1.0, "cut_seconds": 0.0, "props_looked_at": 0, "masks": 0}


def test_the_painting_app_answers_what_it_measured() -> None:
    source = (MODAL_DIR / "flux_image_app.py").read_text(encoding="utf-8")
    body = source.split("def paint_video_pictures")[1].split("\ndef ")[0]

    assert "video_pictures.measured(" in body and '"measured": measured' in body


def test_the_painter_carries_the_cutter_and_the_same_weights_as_the_cutting_app() -> None:
    painter = (MODAL_DIR / "flux_image_app.py").read_text(encoding="utf-8")
    cutting = (MODAL_DIR / "part_segment_app.py").read_text(encoding="utf-8")
    revision = re.search(r'SAM3_REVISION = "([0-9a-f]{40})"', cutting).group(1)

    for name in ("sam3_things.py", "sam3_parts.py", "part_request.py"):
        assert f'"/root/{name}"' in painter
    assert f'SAM3_REVISION = "{revision}"' in painter
    warm_up = painter.split('def paint_video_pictures')[1].split('def ')[0]
    assert "_loaded_cutter()" in warm_up and '"cuts"' in warm_up
    assert '"numpy==' in painter
