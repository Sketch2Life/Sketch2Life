"""FEAT-101 P0: the painting trial of the second image model (never part of the video path)."""

from __future__ import annotations

import ast
import sys
from pathlib import Path

import pytest

MODAL_DIR = Path(__file__).resolve().parents[1]
if str(MODAL_DIR) not in sys.path:
    sys.path.insert(0, str(MODAL_DIR))

import pipeline_trials  # noqa: E402

PICTURES = [
    {"kind": "background", "text": "garden_pond", "light": "day", "seed": 1},
    {"kind": "prop", "text": "flower", "light": "day", "seed": 2},
    {"kind": "background", "text": "meadow", "light": "night", "seed": 3},
    {"kind": "prop", "text": "white_pebble", "light": "day", "seed": 4},
]


def test_a_trial_asks_for_the_same_pictures_as_the_video_path() -> None:
    jobs, batch = pipeline_trials.read_request({"pictures": PICTURES, "batch": 2})

    assert batch == 2 and len(jobs) == 4
    assert jobs[0][2:] == (1280, 768) and jobs[1][2:] == (768, 768)
    assert "Empty scenery" in jobs[0][0] and "plain white paper" in jobs[1][0]


def test_a_smaller_background_can_be_tried() -> None:
    jobs, _batch = pipeline_trials.read_request(
        {"pictures": PICTURES, "batch": 1, "background_size": [1024, 576]}
    )

    assert jobs[0][2:] == (1024, 576) and jobs[1][2:] == (768, 768)


@pytest.mark.parametrize(
    "payload",
    [
        {"pictures": PICTURES},
        {"pictures": PICTURES, "batch": 0},
        {"pictures": PICTURES, "batch": 9},
        {"pictures": PICTURES, "batch": 1, "background_size": [4000, 4000]},
        {"pictures": [{"kind": "prop", "text": "a child", "light": "day", "seed": 1}], "batch": 1},
        {"pictures": PICTURES, "batch": 1, "extra": True},
    ],
)
def test_other_requests_are_refused(payload) -> None:
    with pytest.raises(ValueError, match="MODAL_INPUT_NOT_ALLOWED"):
        pipeline_trials.read_request(payload)


def test_pictures_of_one_size_are_painted_together_and_returned_in_order() -> None:
    jobs, _batch = pipeline_trials.read_request({"pictures": PICTURES, "batch": 2})
    seen: list[list[int]] = []

    def paint(group):
        seen.append([seed for _prompt, seed, _width, _height in group])
        return [bytes([seed]) for _prompt, seed, _width, _height in group]

    painted = pipeline_trials.painted_in_batches(jobs, 2, paint)

    assert painted == [b"\x01", b"\x02", b"\x03", b"\x04"]
    assert seen == [[1, 3], [2, 4]]


def test_the_trial_app_is_separate_and_needs_no_key() -> None:
    source = (MODAL_DIR / "pipeline_trials_app.py").read_text(encoding="utf-8")

    assert 'APP_NAME = "sketch2life-srs23-pipeline-trials-dev"' in source
    assert "Secret" not in source and "HF_TOKEN" not in source
    assert "black-forest-labs/FLUX.2-klein-4B" in source
    assert '"/root/video_pictures.py"' in source and '"/root/pipeline_trials.py"' in source
    assert '"/root/approved_catalogue.py"' in source  # the picture module imports it


def test_the_fixed_trial_pictures_are_requests_the_video_path_accepts() -> None:
    source = (MODAL_DIR / "pipeline_trials_app.py").read_text(encoding="utf-8")
    assigned = next(
        node for node in ast.parse(source).body
        if isinstance(node, ast.Assign) and node.targets[0].id == "_TRIAL_PICTURES"
    )
    pictures = eval(compile(ast.Expression(assigned.value), "trial", "eval"), {})

    jobs, _batch = pipeline_trials.read_request({"pictures": list(pictures), "batch": 1})

    assert len(jobs) == 20


def test_a_wrong_image_fails_before_the_gpu_and_the_weights_are_fetched_once() -> None:
    source = (MODAL_DIR / "pipeline_trials_app.py").read_text(encoding="utf-8")

    # the pipeline is imported while the image is built, on a CPU
    assert "from diffusers import Flux2KleinPipeline; from transformers import " in source
    # the repository also holds the same weights as one file the pipeline never reads
    assert 'ignore_patterns=["flux-2-klein-4b.safetensors", "*.jpg"]' in source
