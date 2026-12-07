"""Painter startup imports and retirement after interrupted or failed work."""

import ast
import sys
from pathlib import Path
from types import SimpleNamespace

import modal.exception
import pytest

MODAL_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(MODAL_DIR))
import flux_image_app as painter  # noqa: E402


def test_heavy_imports_are_bound_to_the_painter_image_before_inputs():
    tree = ast.parse((MODAL_DIR / "flux_image_app.py").read_text(encoding="utf-8"))
    blocks = [node for node in tree.body if isinstance(node, ast.With) and any(
        isinstance(item.context_expr, ast.Call)
        and ast.unparse(item.context_expr.func) == "_video_picture_image.imports"
        for item in node.items
    )]
    assert blocks
    entrypoint = next(node for node in tree.body if isinstance(node, ast.FunctionDef)
                      and node.name == "paint_video_pictures")
    assert any(isinstance(item, ast.Name) and item.id == "_retire_painter_on_failure"
               for item in entrypoint.decorator_list)
    imports = {ast.unparse(node) for block in blocks for node in ast.walk(block)
               if isinstance(node, (ast.Import, ast.ImportFrom))}
    assert {"import torch", "import video_pictures", "from diffusers import ModularPipeline",
            "from sam3_parts import Sam3Concepts",
            "from transformers import Sam3Model, Sam3Processor"} <= imports


@pytest.mark.parametrize("failure", [modal.exception.InputCancellation("cancelled"),
                                    RuntimeError("load failed")])
def test_failed_call_retires_container_and_preserves_error(monkeypatch, failure):
    stopped = []
    monkeypatch.setattr(painter, "_stop_painter", lambda: stopped.append(True))

    @painter._retire_painter_on_failure
    def run():
        raise failure

    with pytest.raises(type(failure)) as caught:
        run()
    assert caught.value is failure
    assert stopped == [True]


def test_cutter_runtime_failure_retires_but_keeps_fallback(monkeypatch):
    stopped = []
    monkeypatch.setattr(painter, "_stop_painter", lambda: stopped.append(True))
    monkeypatch.setattr(painter, "_video_cutter", None)
    monkeypatch.setattr(painter, "_video_cutter_failed", False)
    monkeypatch.setitem(sys.modules, "torch", SimpleNamespace())
    monkeypatch.setitem(sys.modules, "sam3_parts", SimpleNamespace(Sam3Concepts=object))
    monkeypatch.setitem(sys.modules, "transformers", SimpleNamespace(Sam3Model=object, Sam3Processor=object))
    assert painter._loaded_cutter() is None
    assert stopped == [True]


def test_stop_uses_modal_retirement_api(monkeypatch):
    import modal.experimental

    stopped = []
    monkeypatch.setattr(modal.experimental, "stop_fetching_inputs", lambda: stopped.append(True))
    painter._stop_painter()
    assert stopped == [True]
