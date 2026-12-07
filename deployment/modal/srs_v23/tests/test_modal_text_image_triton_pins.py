"""The text image must carry a Triton that provides ``triton.tools.tensor_descriptor`` (Triton >= 3.4)."""

from __future__ import annotations

import ast
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1] / "language_audio_app.py"


def _text_image_install() -> list[str]:
    """The packages of the one ``uv_pip_install`` call that builds ``_text_image``, as source."""

    source = SOURCE.read_text(encoding="utf-8")
    for node in ast.parse(source).body:
        if isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == "_text_image" for target in node.targets
        ):
            calls = [
                call
                for call in ast.walk(node.value)
                if isinstance(call, ast.Call)
                and isinstance(call.func, ast.Attribute)
                and call.func.attr == "uv_pip_install"
            ]
            assert len(calls) == 1
            return [ast.get_source_segment(source, argument) or "" for argument in calls[0].args]
    raise AssertionError("_text_image is missing")


def test_qwen38_text_image_pins_torch_with_a_triton_that_has_tensor_descriptor() -> None:
    packages = _text_image_install()
    for pin in ('"torch==2.8.0"', '"torchvision==0.23.0"', 'f"triton=={QWEN_TRITON_VERSION}"'):
        assert pin in packages
    assert 'QWEN_TRITON_VERSION = "3.4.0"' in SOURCE.read_text(encoding="utf-8")


def test_no_qwen35_fallback_or_older_torch_pins_remain() -> None:
    # Qwen3.8 runs every active Qwen workload (FEAT-083 Rev4); there is no second pin set.
    source = SOURCE.read_text(encoding="utf-8")
    assert "torch==2.7" not in source
    assert "MODAL_QWEN_PROFILE" not in source


def test_text_image_installs_the_selected_pins_before_transformers() -> None:
    # Torch, Triton and Transformers are resolved in one install, so none can replace another later.
    packages = _text_image_install()
    transformers = packages.index('"transformers[kernels]==5.22.1"')
    assert packages.index('"torch==2.8.0"') < transformers
    assert 'f"triton=={QWEN_TRITON_VERSION}"' in packages
    assert "from triton.tools.tensor_descriptor import TensorDescriptor" in SOURCE.read_text(encoding="utf-8")


def test_qwen38_text_image_installs_flash_linear_attention_for_the_gated_delta_rule() -> None:
    # Without flash-linear-attention transformers falls back to a reference PyTorch implementation of
    # `fused_recurrent_gated_delta_rule` that is far too slow for a request/response workload.
    packages = _text_image_install()
    assert 'f"flash-linear-attention[cuda]=={QWEN_FLA_VERSION}"' in packages
    assert "QWEN_CAUSAL_CONV1D_WHEEL" in packages
    source = SOURCE.read_text(encoding="utf-8")
    assert 'QWEN_FLA_VERSION = "0.6.0"' in source
    assert "#sha256=b28c3657a9d6855e1f95bc912ab94f893434276b437dec8008c92c9f38b6a1f4" in source
