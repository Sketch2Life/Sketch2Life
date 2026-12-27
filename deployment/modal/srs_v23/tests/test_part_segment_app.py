"""FEAT-099: how the measuring app is declared (read from source and the imported module)."""

from __future__ import annotations

import ast
import sys
from pathlib import Path

import pytest

MODAL_DIR = Path(__file__).resolve().parents[1]
if str(MODAL_DIR) not in sys.path:
    sys.path.insert(0, str(MODAL_DIR))

SOURCE = (MODAL_DIR / "part_segment_app.py").read_text(encoding="utf-8")


def keywords(function: str) -> dict[str, str]:
    node = next(
        node for node in ast.walk(ast.parse(SOURCE))
        if isinstance(node, ast.FunctionDef) and node.name == function
    )
    call = next(
        item for item in node.decorator_list
        if isinstance(item, ast.Call) and ast.unparse(item.func) == "app.function"
    )
    return {item.arg: ast.unparse(item.value) for item in call.keywords}


def test_sam3_is_pinned_and_only_its_download_sees_the_token() -> None:
    assert '"3c879f39826c281e95690f02c7821c4de09afae7"' in SOURCE
    assert "secrets" in keywords("download_sam3_checkpoint")
    assert "secrets" not in keywords("cut_parts")
    assert "sam3.pt" not in SOURCE.split("SAM3_FILES")[1].split(")")[0]


@pytest.mark.parametrize("function", ["download_sam3_checkpoint", "cut_parts"])
def test_nothing_stays_running_and_nothing_is_retried(function: str) -> None:
    declared = keywords(function)

    assert declared["min_containers"] == "0" and declared["max_containers"] == "1"
    assert declared["retries"] == "0"


def test_the_measurement_prefers_l4_with_fallbacks_and_cannot_write_the_weights() -> None:
    declared = keywords("cut_parts")

    assert ast.literal_eval(declared["gpu"]) == ["L4", "L40S", "A10"]
    assert "read_only=True" in declared["volumes"]
    assert int(declared["timeout"].replace("_", "")) <= 1_200


def test_the_modules_it_imports_are_in_its_picture() -> None:
    for name in ("contracts.py", "worker_observability.py", "part_request.py", "sam3_parts.py"):
        assert f'"/root/{name}"' in SOURCE or "/root/{name}" in SOURCE and f'"{name}"' in SOURCE


def test_the_app_can_be_imported_without_a_model() -> None:
    import part_segment_app

    assert part_segment_app.APP_NAME == "sketch2life-srs23-part-segment-dev"
    assert part_segment_app.SAM3_DIR.as_posix().endswith(part_segment_app.SAM3_REVISION)


def test_only_the_routes_that_were_asked_for_are_run() -> None:
    import part_segment_app

    asked = part_segment_app.asked_routes

    assert asked({"drawings": []}) == ("sam3_text", "sam3_box", "sam2_box")
    assert asked({"drawings": [], "routes": ["sam2_box"]}) == ("sam2_box",)
    assert asked({"drawings": [], "routes": ["sam3_box", "sam3_text"]}) == ("sam3_box", "sam3_text")


@pytest.mark.parametrize(
    "payload",
    [None, [], {}, {"drawings": [], "extra": 1}, {"drawings": [], "routes": []},
     {"drawings": [], "routes": "sam2_box"}, {"drawings": [], "routes": ["guess"]},
     {"drawings": [], "routes": ["sam2_box", "sam2_box"]}, {"drawings": [], "routes": [{}]}],
)
def test_an_unknown_request_is_refused(payload) -> None:
    import part_segment_app

    with pytest.raises(ValueError, match="MODAL_INPUT_NOT_ALLOWED"):
        part_segment_app.asked_routes(payload)


def test_the_painted_drawings_are_asked_for_in_the_words_the_backend_scores() -> None:
    sys.path.insert(0, str(MODAL_DIR.parents[2] / "backend" / "src"))
    import part_benchmark_prompts
    from sketch2life.benchmark.part_masks.scoring_set import PAINTED_PROMPTS

    assert tuple(
        (subject, prompt) for subject, _family, prompt in PAINTED_PROMPTS
    ) == part_benchmark_prompts.PROMPTS


def test_the_free_worded_draft_bank_painters_are_retired() -> None:
    """Scenery and props are painted from approved codes only (``video_pictures``)."""

    source = (MODAL_DIR / "flux_image_app.py").read_text(encoding="utf-8")
    functions = {
        node.name: ast.get_source_segment(source, node)
        for node in ast.walk(ast.parse(source)) if isinstance(node, ast.FunctionDef)
    }
    assert not {"paint_background_set", "paint_library_additions"} & set(functions)
    assert "background_prompts" not in source
    assert not (MODAL_DIR / "background_prompts.py").exists()
    # The only other fixed-words painter left is the benchmark of invented drawings.
    assert [name for name, body in functions.items()
            if "_paint_fixed(" in body and name != "_paint_fixed"] == [
        "paint_part_benchmark_drawings"
    ]


def test_the_painting_takes_no_words_from_its_caller() -> None:
    source = (MODAL_DIR / "flux_image_app.py").read_text(encoding="utf-8")
    painter = next(
        node for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.FunctionDef) and node.name == "paint_part_benchmark_drawings"
    )

    assert [argument.arg for argument in painter.args.args] == []
    assert "part_benchmark_prompts.PROMPTS" in ast.get_source_segment(source, painter)
    assert source.count('"/root/part_benchmark_prompts.py"') == 1


def test_the_part_models_are_loaded_once_per_container() -> None:
    assert "_part_models: dict[str, Any] = {}" in SOURCE
    body = SOURCE.split("def loaded(name: str, load: Any) -> Any:")[1].split("def freshly_loaded")[0]
    assert "if name in _part_models" in body and "return _part_models[name]" in body
