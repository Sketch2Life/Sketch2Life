"""FEAT-101: SAM 3 cuts a painted prop by its name; the model is a fake."""

from __future__ import annotations

import ast
import io
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

MODAL_DIR = Path(__file__).resolve().parents[1]
if str(MODAL_DIR) not in sys.path:
    sys.path.insert(0, str(MODAL_DIR))

import sam3_parts  # noqa: E402
import sam3_things  # noqa: E402
from test_sam3_parts import concepts, square  # noqa: E402


def png(side: int = 100) -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (side, side), (255, 255, 255)).save(out, "PNG")
    return out.getvalue()


def asked(*names: str) -> dict:
    return {"things": [{"png": png(), "name": name} for name in names]}


def mask_of(answer: dict) -> np.ndarray:
    with Image.open(io.BytesIO(answer["png"])) as opened:
        return np.asarray(opened.convert("L")) > 127


def test_a_thing_is_asked_for_by_its_name_and_every_sure_piece_is_joined() -> None:
    cutter, model = concepts(
        {"red flower": [(square(5), 0.9), (square(60), 0.5), (square(30, 5), 0.2)]}
    )

    (answer,) = sam3_things.cut(asked("red flower"), cutter.named)

    assert model.texts == ["red flower"]
    assert answer["score"] == pytest.approx(0.9)
    assert mask_of(answer).sum() == 800  # the two sure pieces; the doubtful one is left out


def test_a_thing_nobody_finds_gives_no_mask_and_the_others_go_on() -> None:
    cutter, _model = concepts({"grey rock": [(square(5), 0.8)]})

    first, second = sam3_things.cut(asked("red flower", "grey rock"), cutter.named)

    assert first == {"png": None, "score": 0.0, "error": None}
    assert second["png"] is not None


def test_one_failure_stays_with_its_own_thing() -> None:
    def named(_image, name):
        if name == "bad one":
            raise RuntimeError("private detail")
        return [sam3_parts.Found(name, square(5), 0.7)]

    first, second = sam3_things.cut(asked("bad one", "grey rock"), named)

    assert first == {"png": None, "score": 0.0, "error": "RuntimeError"}
    assert second["png"] is not None


@pytest.mark.parametrize(
    "name", ["toy car (red)", "3 red balls", "tree & bush.", "bird’s nest", "x" * 40]
)
def test_every_name_the_backend_lets_through_is_asked_for(name) -> None:
    # one refused name would refuse the whole list, and every prop would lose its SAM cut
    assert [said for _image, said in sam3_things.read(asked("red flower", name))] == [
        "red flower", name,
    ]


@pytest.mark.parametrize(
    "payload",
    [
        {}, {"things": []}, {"things": [{"png": png(), "name": "x"}] * 25},
        {"things": [{"png": png(), "name": "x"}]},
        {"things": [{"png": png(), "name": "hoa đỏ"}]},
        {"things": [{"png": png(), "name": "x" * 41}]},
        {"things": [{"png": png(), "name": "red\nflower"}]},
        {"things": [{"png": png(), "name": 123}]},
        {"things": [{"png": b"JPEG", "name": "red flower"}]},
        {"things": [{"png": png(), "name": "red flower", "box": []}]},
        {"things": [{"png": png(2000), "name": "red flower"}]},
        {"things": [{"png": png(), "name": "red flower"}], "drawings": []},
    ],
)
def test_other_requests_are_refused(payload) -> None:
    with pytest.raises(ValueError, match="MODAL_INPUT_NOT_ALLOWED"):
        sam3_things.read(payload)


def test_the_cutting_container_answers_things_too_and_holds_the_module() -> None:
    source = (MODAL_DIR / "part_segment_app.py").read_text(encoding="utf-8")
    function = next(
        node for node in ast.parse(source).body
        if isinstance(node, ast.FunctionDef) and node.name == "cut_parts"
    )
    body = ast.get_source_segment(source, function)

    assert body.index('"things" in payload') < body.index("asked_routes(payload)")
    assert '"sam3_things.py"' in source
