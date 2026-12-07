"""Offline checks for cold-load timing without importing GPU libraries."""

import ast
import json
import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace


def test_loader_reports_import_and_metadata_without_changing_engine_options(monkeypatch, capsys):
    source = Path(__file__).resolve().parents[1] / "language_audio_app.py"
    tree = ast.parse(source.read_text(encoding="utf-8"))
    function = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "_load_vllm_text_model")
    module = ast.fix_missing_locations(ast.Module(body=[function], type_ignores=[]))
    calls = []
    qwen = ModuleType("qwen_vllm")
    qwen.engine_options = lambda **kwargs: {"max_model_len": 10, "speculative_config": {"method": "mtp"}}
    qwen.VllmTextModel = lambda llm, config: (llm, config)
    torch = ModuleType("torch")
    torch.__version__ = "test"
    torch.version = SimpleNamespace(cuda=None)
    transformers = ModuleType("transformers")
    transformers.AutoProcessor = SimpleNamespace(from_pretrained=lambda *a, **k: "processor")
    transformers.GenerationConfig = SimpleNamespace(from_pretrained=lambda *a, **k: "config")
    vllm = ModuleType("vllm")
    vllm.LLM = lambda **kwargs: calls.append(kwargs) or "engine"
    for name, value in (("qwen_vllm", qwen), ("torch", torch), ("transformers", transformers), ("vllm", vllm)):
        monkeypatch.setitem(sys.modules, name, value)
    clock = iter(range(20))
    namespace = {"Any": object, "Path": Path, "TEXT_MODEL_DIR": "model", "time": SimpleNamespace(perf_counter=lambda: next(clock)), "json": json, "_text_quantization_metadata": lambda path: {}, "_drawing_worker": SimpleNamespace(MAX_PROCESSOR_PIXELS=99), "worker_runtime_verified": lambda **kwargs: None}
    exec(compile(module, str(source), "exec"), namespace)  # noqa: S102 - isolated local function under test

    assert namespace["_load_vllm_text_model"]() == ("processor", ("engine", "config"))
    event = json.loads(capsys.readouterr().out)
    assert event["import_seconds"] == 1
    assert event["metadata_seconds"] == 1
    assert calls == [{"model": "model", "max_model_len": 10, "speculative_config": {"method": "mtp"}}]
