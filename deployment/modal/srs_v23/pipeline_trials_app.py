"""FEAT-101 P0: a trial of a second painting model (FLUX.2 klein 4B). Spends GPU credit.

A separate app that nothing in the video path calls; run it only when the trial is approved:

    modal run deployment/modal/srs_v23/pipeline_trials_app.py::fetch_flux2
    modal run deployment/modal/srs_v23/pipeline_trials_app.py::try_flux2 --batch 1

The weights are public (Apache 2.0). The revision that was fetched is written beside them and
returned with every result, so a chosen model can be pinned afterwards. ``try_flux2`` paints the
same fixed requests as the video path, from made-up words, and saves them on this computer.
"""

from __future__ import annotations

import io
import json
import time
from pathlib import Path
from typing import Any

import modal

APP_NAME = "sketch2life-srs23-pipeline-trials-dev"
FLUX2_ID = "black-forest-labs/FLUX.2-klein-4B"
MODEL_MOUNT = "/models"
FLUX2_ROOT = f"{MODEL_MOUNT}/trials/flux2-klein-4b"
_MODULE_DIR = Path(__file__).resolve().parent
def _approved_catalogue_file(module_dir: Path) -> Path:
    """The catalogue in the repository; in the container, where /root has no repository above
    it, the copy mounted next to this module."""

    parents = module_dir.parents
    if len(parents) > 2:
        found = parents[2] / "backend/src/sketch2life/domain/story_video/approved_catalogue.py"
        if found.is_file():
            return found
    return module_dir / "approved_catalogue.py"


_TRIAL_PICTURES = tuple(
    {"kind": kind, "text": text, "light": "day", "seed": seed}
    for seed, (kind, text) in enumerate(
        (
            *(("background", code) for code in (
                "garden_pond", "meadow", "lake_bottom", "village_road", "sky_clouds", "yard",
                "garden", "garden_path", "village_market", "classroom",
            )),
            *(("prop", code) for code in (
                "flower", "flower_bush", "puddle", "dry_branch", "white_pebble", "perch_branch",
                "seaweed", "rainbow", "market_stall", "ball",
            )),
        ),
        start=1,
    )
)

app = modal.App(APP_NAME)
model_volume = modal.Volume.from_name(
    "sketch2life-dev-model-weights-v2", environment_name="dev", create_if_missing=False, version=2
)
_base_image = modal.Image.debian_slim(python_version="3.11")
_download_image = _base_image.pip_install("huggingface_hub==1.32.0").env(
    {"HF_HUB_DISABLE_TELEMETRY": "1", "HF_XET_HIGH_PERFORMANCE": "1"}
)
_paint_image = (
    _base_image.uv_pip_install("torch==2.7.1", "torchvision==0.22.1")
    .uv_pip_install(
        "diffusers==0.42.1", "transformers==5.22.1", "accelerate==1.15.0",
        "huggingface_hub==1.32.0", "Pillow==11.2.1", "safetensors==0.8.0",
    )
    .run_commands(
        # fails here, on a CPU, if these versions cannot load the pipeline
        'python -c "from diffusers import Flux2KleinPipeline; from transformers import '
        'Qwen2TokenizerFast, Qwen3ForCausalLM"'
    )
    .env({"HF_HUB_DISABLE_TELEMETRY": "1", "HF_HUB_OFFLINE": "1"})
    .add_local_file(str(_MODULE_DIR / "video_pictures.py"), "/root/video_pictures.py")
    .add_local_file(str(_approved_catalogue_file(_MODULE_DIR)), "/root/approved_catalogue.py")
    .add_local_file(str(_MODULE_DIR / "pipeline_trials.py"), "/root/pipeline_trials.py")
)


@app.function(
    image=_download_image, volumes={MODEL_MOUNT: model_volume}, cpu=4.0, memory=16_384,
    max_containers=1, scaledown_window=30, timeout=3_600, retries=0,
)
def fetch_flux2() -> str:
    """Fetch the weights into the model volume; returns the revision fetched."""

    from huggingface_hub import HfApi, snapshot_download

    model_volume.reload()
    marker = Path(FLUX2_ROOT) / "revision.txt"
    if marker.is_file():
        return marker.read_text(encoding="utf-8").strip()
    revision = HfApi().model_info(FLUX2_ID).sha
    snapshot_download(
        repo_id=FLUX2_ID, revision=revision, local_dir=f"{FLUX2_ROOT}/model",
        ignore_patterns=["flux-2-klein-4b.safetensors", "*.jpg"],
    )
    marker.write_text(revision, encoding="utf-8")
    model_volume.commit()
    return revision


@app.function(
    image=_paint_image, gpu="L40S", cpu=4.0, memory=40_960,
    volumes={MODEL_MOUNT: model_volume.with_mount_options(read_only=True)},
    max_containers=1, scaledown_window=60, timeout=900, retries=0,
)
def paint_flux2(payload: dict[str, Any]) -> dict[str, Any]:
    import pipeline_trials
    import torch
    from diffusers import Flux2KleinPipeline

    jobs, batch = pipeline_trials.read_request(payload)
    revision = (Path(FLUX2_ROOT) / "revision.txt").read_text(encoding="utf-8").strip()
    started = time.perf_counter()
    pipeline = Flux2KleinPipeline.from_pretrained(
        f"{FLUX2_ROOT}/model", torch_dtype=torch.bfloat16, local_files_only=True
    ).to("cuda")
    loaded = time.perf_counter()

    def paint(group: list[tuple[str, int, int, int]]) -> list[bytes]:
        images = pipeline(
            prompt=[prompt for prompt, _seed, _width, _height in group],
            width=group[0][2], height=group[0][3], num_inference_steps=4, guidance_scale=1.0,
            generator=[
                torch.Generator(device="cuda").manual_seed(seed) for _p, seed, _w, _h in group
            ],
        ).images
        encoded = []
        for image in images:
            out = io.BytesIO()
            image.save(out, "PNG")
            encoded.append(out.getvalue())
        return encoded

    pictures = pipeline_trials.painted_in_batches(jobs, batch, paint)
    return {
        "pictures": pictures,
        "revision": revision,
        "load_seconds": round(loaded - started, 1),
        "paint_seconds": round(time.perf_counter() - loaded, 1),
        "peak_gb": round(torch.cuda.max_memory_allocated() / 2**30, 2),
    }


@app.local_entrypoint()
def try_flux2(batch: int = 1, width: int = 1280, height: int = 768) -> None:
    """Paint the fixed requests and keep the pictures and the times beside the P0 evidence."""

    result = paint_flux2.remote(
        {"pictures": list(_TRIAL_PICTURES), "batch": batch, "background_size": [width, height]}
    )
    out = (
        _MODULE_DIR.parents[2] / "features" / "FEAT-101-ai-knowledge-video-pipeline" / "evidence"
        / "p0" / "results" / f"flux2_batch{batch}_{width}x{height}"
    )
    out.mkdir(parents=True, exist_ok=True)
    for number, (item, picture) in enumerate(
        zip(_TRIAL_PICTURES, result.pop("pictures"), strict=True), start=1
    ):
        (out / f"{number:02d}_{item['kind']}.png").write_bytes(picture)
    (out / "times.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result))
