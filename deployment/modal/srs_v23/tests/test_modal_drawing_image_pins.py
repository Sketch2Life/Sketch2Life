"""The drawing image carries the same Qwen3.8 runtime pins and Triton shim as the language image."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DRAWING = (ROOT / "drawing_vlm_app.py").read_text(encoding="utf-8")


def test_drawing_qwen38_image_pins_torch_triton_and_flash_linear_attention() -> None:
    # The stack of FEAT-085 Plan Rev1 (drawing image aligned to the language worker).
    image = DRAWING[DRAWING.index("inference_image = (") : DRAWING.index('name="download-pinned-model"')]
    for pin in (
        '"torch==2.8.0"',
        '"torchvision==0.23.0"',
        '"transformers[kernels]==5.22.1"',
        '"kernels==0.17.2"',
        'f"flash-linear-attention[cuda]=={QWEN_FLA_VERSION}"',
        "QWEN_CAUSAL_CONV1D_WHEEL",
        'f"triton=={QWEN_TRITON_VERSION}"',
    ):
        assert pin in image
    assert 'QWEN_FLA_VERSION = "0.6.0"' in DRAWING
    assert 'QWEN_TRITON_VERSION = "3.4.0"' in DRAWING
    assert "causal_conv1d-1.7.0%2Bcu12torch2.8cxx11abiTRUE" in DRAWING
    assert "#sha256=b28c3657a9d6855e1f95bc912ab94f893434276b437dec8008c92c9f38b6a1f4" in DRAWING
    assert "torch==2.7" not in DRAWING


def test_drawing_kernel_preload_applies_the_triton_shim_before_the_download() -> None:
    preload = DRAWING[DRAWING.index("def _preload_allowlisted_fp8_kernel(") :]
    assert preload.index("_ensure_fp8_triton_import_compatibility()") < preload.index("get_kernel(")


def test_drawing_runs_on_l40s_only() -> None:
    assert 'gpu=["L40S", "L4", "A10"]' not in DRAWING
