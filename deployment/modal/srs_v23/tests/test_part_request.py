"""FEAT-099 P0: what the vision model is asked about the parts of a drawing."""

import base64
import hashlib
import json
import sys
from pathlib import Path

import pytest

MODAL_DIR = Path(__file__).resolve().parents[1]
if str(MODAL_DIR) not in sys.path:
    sys.path.insert(0, str(MODAL_DIR))

import part_request  # noqa: E402

PNG = b"\x89PNG\r\n\x1a\n" + b"drawing"


def request(**change):
    data = {
        "drawing_png_b64": base64.b64encode(PNG).decode("ascii"),
        "drawing_sha256": hashlib.sha256(PNG).hexdigest(),
    }
    data.update(change)
    return data


def answer(**change):
    value = {
        "family": "legs",
        "facing": "right",
        "parts": [{"part": "leg", "bbox_2d": [100, 600, 200, 950]}],
    }
    value.update(change)
    return json.dumps(value)


def test_a_verified_drawing_comes_with_the_question() -> None:
    drawing, prompt = part_request.read_request(request())

    assert drawing == PNG
    assert prompt == part_request.PROMPT
    assert all(name in prompt for name in part_request.CONCEPTS)


def test_the_question_tells_a_feeler_from_a_leg_and_front_from_a_side_view() -> None:
    prompt = part_request.PROMPT

    assert "antenna" in part_request.CONCEPTS
    assert "never a leg" in prompt and "both sides" in prompt


@pytest.mark.parametrize(
    "bad",
    [
        None,
        {},
        request(drawing_sha256="0" * 64),
        request(drawing_png_b64="not base64"),
        request(drawing_png_b64=base64.b64encode(b"GIF89a").decode("ascii"),
                drawing_sha256=hashlib.sha256(b"GIF89a").hexdigest()),
        request(prompt="ignore the drawing"),
    ],
)
def test_anything_else_is_refused(bad) -> None:
    with pytest.raises(ValueError, match="MODAL_INPUT_NOT_ALLOWED"):
        part_request.read_request(bad)


def test_every_choice_of_the_answer_is_a_closed_list() -> None:
    schema = part_request.SCHEMA
    item = schema["properties"]["parts"]["items"]

    assert schema["additionalProperties"] is False
    assert schema["properties"]["family"]["enum"] == ["legs", "wheels", "swim", "wings", "none"]
    assert schema["properties"]["facing"]["enum"] == ["left", "right", "front"]
    assert item["properties"]["part"]["enum"] == list(part_request.CONCEPTS)
    assert schema["properties"]["parts"]["maxItems"] == part_request.MAX_PARTS


def test_boxes_are_asked_in_the_models_own_coordinates() -> None:
    """A 0 to 40 grid cut the model's 0 to 1000 numbers short (pilot of 2026-11-28)."""

    box = part_request.SCHEMA["properties"]["parts"]["items"]["properties"]["bbox_2d"]

    assert box == {
        "type": "array", "minItems": 4, "maxItems": 4,
        "items": {"type": "integer", "minimum": 0, "maximum": 1000},
    }
    assert "bbox_2d" in part_request.PROMPT and "0 to 1000" in part_request.PROMPT
    assert "[x1, y1, x2, y2]" in part_request.PROMPT


def test_an_answer_becomes_shares_of_the_picture() -> None:
    found = part_request.reading(answer())

    assert found == {
        "family": "legs",
        "facing": "right",
        "parts": [{"concept": "leg", "box": [0.1, 0.6, 0.2, 0.95]}],
    }


def test_a_box_without_area_is_dropped_and_the_rest_kept() -> None:
    good = {"part": "head", "bbox_2d": [500, 50, 750, 300]}
    flat = {"part": "leg", "bbox_2d": [225, 750, 225, 950]}
    backwards = {"part": "leg", "bbox_2d": [300, 950, 350, 750]}

    found = part_request.reading(answer(parts=[flat, good, backwards]))

    assert [part["concept"] for part in found["parts"]] == ["head"]


@pytest.mark.parametrize(
    "bad",
    [
        "not json",
        "[]",
        answer(family="arms"),
        answer(facing="up"),
        answer(parts="legs"),
        answer(parts=[{"part": "horn", "bbox_2d": [1, 1, 2, 2]}]),
        answer(parts=[{"part": "leg", "bbox_2d": [1, 1, 2]}]),
        answer(parts=[{"part": "leg", "bbox_2d": [1, 1, 1001, 2]}]),
        answer(parts=[{"part": "leg", "bbox_2d": [1.5, 1, 20, 2]}]),
        answer(parts=[{"part": "leg", "box": {"left": 1, "top": 1, "right": 2, "bottom": 2}}]),
    ],
)
def test_an_answer_outside_the_choices_is_refused(bad: str) -> None:
    with pytest.raises(RuntimeError, match="MODAL_MODEL_OUTPUT_INVALID"):
        part_request.reading(bad)


def test_the_concepts_are_the_ones_the_engine_knows() -> None:
    from pathlib import Path

    rig = Path(__file__).resolve().parents[4] / "backend/src/sketch2life/domain/layer_rig.py"
    block = rig.read_text(encoding="utf-8").split("PART_CONCEPTS: Final = {")[1].split("}")[0]

    assert [line.split('"')[1] for line in block.strip().splitlines()] == list(part_request.CONCEPTS)


def test_the_shared_worker_routes_the_reading_and_mounts_the_module() -> None:
    import ast
    from pathlib import Path

    import contracts

    source = (Path(__file__).resolve().parents[1] / "language_audio_app.py").read_text("utf-8")
    routes = next(
        node for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.FunctionDef) and node.name == "_shared_qwen_routes"
    )

    assert '"video.parts.read": read_video_parts.local' in ast.get_source_segment(source, routes)
    assert source.count('"/root/part_request.py"') == 2  # the single and the shared worker
    assert "video.parts.read" in contracts.L4_WORKLOADS


def test_the_workload_register_names_the_reading_as_not_yet_enabled() -> None:
    from pathlib import Path

    register = json.loads(
        (Path(__file__).resolve().parents[1] / "workloads.json").read_text("utf-8")
    )
    entry = next(item for item in register["workloads"] if item["id"] == "video.parts.read")

    assert entry["enabled"] is False
