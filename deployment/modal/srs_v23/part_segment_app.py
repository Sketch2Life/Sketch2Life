"""FEAT-099 P1: measure how well SAM 3 and SAM 2.1 cut the parts of a drawing. Dev only.

Synthetic drawings only; they travel with the call and nothing is stored. ``download_sam3_checkpoint``
needs the owner's Hugging Face token (the account SAM 3 access was given to), which only that function
sees. ``cut_parts`` runs one L4 container and returns masks, seconds and memory.

    modal run deployment/modal/srs_v23/part_segment_app.py::download_sam3_checkpoint
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
import time
from pathlib import Path
from typing import Any

import modal

_MODULE_DIR = Path(__file__).resolve().parent
if str(_MODULE_DIR) not in sys.path:
    sys.path.insert(0, str(_MODULE_DIR))

from worker_observability import observed_worker, worker_phase  # noqa: E402

APP_NAME = "sketch2life-srs23-part-segment-dev"
MODEL_VOLUME_NAME = "sketch2life-dev-model-weights-v2"
MODEL_MOUNT = "/models"
SAM3_ID = "facebook/sam3"
SAM3_REVISION = "3c879f39826c281e95690f02c7821c4de09afae7"
SAM3_LICENSE = "SAM License (gated; access granted to the owner's account)"
SAM3_FILES = (
    "LICENSE",
    "config.json",
    "merges.txt",
    "model.safetensors",
    "processor_config.json",
    "special_tokens_map.json",
    "tokenizer.json",
    "tokenizer_config.json",
    "vocab.json",
)
SAM3_DIR = Path(MODEL_MOUNT) / "sam3" / SAM3_REVISION
SAM3_MARKER = SAM3_DIR / "sketch2life-model-manifest.json"
# The checkpoint ``drawing_segment_app`` downloaded (the baseline the product already has).
SAM2_COMMIT = "2b90b9f5ceec907a1c18123530e92e794ad901a4"
SAM2_CHECKPOINT = Path(MODEL_MOUNT) / "sam2.1_hiera_small" / SAM2_COMMIT / "sam2.1_hiera_small.pt"
SAM2_SHA256 = "6d1aa6f30de5c92224f8172114de081d104bbd23dd9dc5c58996f0cad5dc4d38"
SAM2_CONFIG = "configs/sam2.1/sam2.1_hiera_s.yaml"
ROUTES = ("sam3_text", "sam3_box", "sam2_box")

app = modal.App(APP_NAME)
model_volume = modal.Volume.from_name(
    MODEL_VOLUME_NAME, environment_name="dev", create_if_missing=True, version=2
)


def _with_modules(image: modal.Image, *names: str) -> modal.Image:
    for name in names:
        image = image.add_local_file(str(_MODULE_DIR / name), f"/root/{name}")
    return image


_download_image = _with_modules(
    modal.Image.debian_slim(python_version="3.12")
    .pip_install("huggingface_hub==1.32.0")
    .env({"HF_HUB_DISABLE_TELEMETRY": "1", "HF_XET_HIGH_PERFORMANCE": "1"}),
    "worker_observability.py",
)
_cut_image = _with_modules(
    modal.Image.debian_slim(python_version="3.12")
    .apt_install("git")
    .uv_pip_install("torch==2.8.0", "torchvision==0.23.0")
    .uv_pip_install(
        "transformers==5.22.1", "accelerate==1.15.0", "numpy==2.4.6", "Pillow==11.2.1",
        "safetensors==0.8.0",
    )
    .env({"SAM2_BUILD_CUDA": "0", "HF_HUB_DISABLE_TELEMETRY": "1"})
    .uv_pip_install(f"git+https://github.com/facebookresearch/sam2.git@{SAM2_COMMIT}")
    .env({"HF_HUB_OFFLINE": "1", "HF_HOME": "/tmp/huggingface"}),
    "contracts.py",
    "worker_observability.py",
    "part_request.py",
    "sam3_parts.py",
    "sam3_things.py",  # FEAT-101
)
_things_model: Any = None  # loaded once per container for the painted props
# FEAT-118: the part models of ``cut_parts`` are kept by name too. Loading them on every call
# made each cut as slow as a cold one, and the backend gave up after 90 s.
_part_models: dict[str, Any] = {}


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        while chunk := source.read(8 * 1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


@app.function(
    name="download-sam3-checkpoint",
    image=_download_image,
    secrets=[modal.Secret.from_name("huggingface-secret", required_keys=["HF_TOKEN"])],
    volumes={MODEL_MOUNT: model_volume},
    cpu=4.0,
    memory=8_192,
    min_containers=0,
    max_containers=1,
    scaledown_window=30,
    timeout=1_800,
    retries=0,
)
@observed_worker(workload="model.download.sam3", model_id=SAM3_ID, model_revision=SAM3_REVISION)
def download_sam3_checkpoint() -> dict[str, Any]:
    """Fetch the pinned revision once and record the hash of its weights."""

    from huggingface_hub import snapshot_download

    model_volume.reload()
    if SAM3_MARKER.is_file():
        marker = json.loads(SAM3_MARKER.read_text(encoding="utf-8"))
        weights = SAM3_DIR / "model.safetensors"
        if marker.get("revision") != SAM3_REVISION or _sha256(weights) != marker.get("sha256"):
            raise RuntimeError("SAM3_CHECKPOINT_MARKER_MISMATCH")
        return {"status": "already_present", **marker}
    token = os.environ.get("HF_TOKEN")
    if not token:
        raise RuntimeError("MODAL_HF_TOKEN_MISSING")
    with worker_phase("checkpoint_download"):
        snapshot_download(
            repo_id=SAM3_ID,
            revision=SAM3_REVISION,
            local_dir=str(SAM3_DIR),
            token=token,
            allow_patterns=list(SAM3_FILES),
        )
    if any(not (SAM3_DIR / name).is_file() for name in SAM3_FILES):
        raise RuntimeError("SAM3_CHECKPOINT_INCOMPLETE")
    with worker_phase("checkpoint_validation"):
        marker = {
            "schema_version": "sketch2life.modal.model-manifest.v1",
            "model_id": SAM3_ID,
            "revision": SAM3_REVISION,
            "sha256": _sha256(SAM3_DIR / "model.safetensors"),
            "license": SAM3_LICENSE,
        }
    SAM3_MARKER.write_text(json.dumps(marker, sort_keys=True), encoding="utf-8")
    model_volume.commit()
    return {"status": "downloaded", **marker}


def _loaded_things() -> float:
    """SAM 3 for painted props, loaded once per container; the seconds the loading took."""

    global _things_model
    import torch
    from sam3_parts import Sam3Concepts
    from transformers import Sam3Model, Sam3Processor

    if not torch.cuda.is_available():
        raise RuntimeError("MODAL_GPU_UNAVAILABLE")
    if not SAM3_MARKER.is_file():
        raise RuntimeError("SAM3_CHECKPOINT_MISSING")
    if _things_model is not None:
        return 0.0
    started = time.perf_counter()
    with worker_phase("sam3_model_load"):
        local = {"local_files_only": True}
        model = Sam3Model.from_pretrained(SAM3_DIR, **local).to("cuda").eval()
        _things_model = Sam3Concepts(
            model, Sam3Processor.from_pretrained(SAM3_DIR, **local), torch.inference_mode
        )
    return round(time.perf_counter() - started, 1)


def _cut_things(payload: dict[str, Any]) -> dict[str, Any]:
    import sam3_things
    import torch

    sam3_things.read(payload)  # refused before any model is loaded
    load_seconds = _loaded_things()
    started = time.perf_counter()
    with worker_phase("things_cut"):
        things = sam3_things.cut(payload, _things_model.named)
    return {
        "things": things,
        "load_seconds": load_seconds,
        "cut_seconds": round(time.perf_counter() - started, 2),
        "peak_gb": round(torch.cuda.max_memory_allocated() / 2**30, 2),
        "models": {SAM3_ID: SAM3_REVISION},
    }


def asked_routes(payload: Any) -> tuple[str, ...]:
    """The routes of one request: all of them when none is named. Only their models are loaded."""

    if isinstance(payload, dict) and set(payload) - {"routes"} == {"drawings"}:
        routes = payload.get("routes", list(ROUTES))
        if (
            isinstance(routes, list)
            and routes
            and all(isinstance(route, str) and route in ROUTES for route in routes)
            and len(set(routes)) == len(routes)
        ):
            return tuple(routes)
    raise ValueError("MODAL_INPUT_NOT_ALLOWED")


@app.function(
    name="cut-drawing-parts",
    image=_cut_image,
    gpu=["L4", "L40S", "A10"],
    cpu=4.0,
    memory=24_576,
    volumes={MODEL_MOUNT: model_volume.with_mount_options(read_only=True)},
    min_containers=0,
    max_containers=1,
    scaledown_window=120,
    timeout=1_200,
    retries=0,
)
@observed_worker(
    workload="video.parts.measure", model_id=SAM3_ID, model_revision=SAM3_REVISION, gpu_class="L4|L40S|A10"
)
def cut_parts(payload: dict[str, Any]) -> dict[str, Any]:
    """Run the asked routes over ``payload["drawings"]``; see ``sam3_parts.measure``. A request of
    ``things`` cuts painted props by their names instead (FEAT-101; see ``sam3_things``)."""

    if isinstance(payload, dict) and "things" in payload:
        return _cut_things(payload)

    import torch
    from part_request import CONCEPTS
    from sam2.build_sam import build_sam2
    from sam2.sam2_image_predictor import SAM2ImagePredictor
    from sam3_parts import Sam2Boxes, Sam3Boxes, Sam3Concepts, measure
    from transformers import Sam3Model, Sam3Processor, Sam3TrackerModel, Sam3TrackerProcessor

    asked = asked_routes(payload)
    if not torch.cuda.is_available():
        raise RuntimeError("MODAL_GPU_UNAVAILABLE")
    if {"sam3_text", "sam3_box"} & set(asked) and not SAM3_MARKER.is_file():
        raise RuntimeError("SAM3_CHECKPOINT_MISSING")
    if "sam2_box" in asked and (
        not SAM2_CHECKPOINT.is_file() or _sha256(SAM2_CHECKPOINT) != SAM2_SHA256
    ):
        raise RuntimeError("SAM2_CHECKPOINT_INTEGRITY_INVALID")
    memory: dict[str, float] = {}
    load_seconds: dict[str, float] = {}

    def loaded(name: str, load: Any) -> Any:
        if name in _part_models:
            load_seconds[name] = memory[name] = 0.0
            return _part_models[name]
        _part_models[name] = result = freshly_loaded(name, load)
        return result

    def freshly_loaded(name: str, load: Any) -> Any:
        before, started = torch.cuda.memory_allocated(), time.perf_counter()
        with worker_phase(f"{name}_model_load"):
            result = load()
        load_seconds[name] = round(time.perf_counter() - started, 1)
        memory[name] = round((torch.cuda.memory_allocated() - before) / 2**30, 2)
        return result

    local = {"local_files_only": True}
    runs: dict[str, Any] = {}
    if "sam3_text" in asked:
        by_name = loaded(
            "sam3", lambda: Sam3Model.from_pretrained(SAM3_DIR, **local).to("cuda").eval()
        )
        concepts = Sam3Concepts(by_name, Sam3Processor.from_pretrained(SAM3_DIR, **local),
                                torch.inference_mode)
        runs["sam3_text"] = lambda image, boxes: concepts.cut(image, CONCEPTS)
    if "sam3_box" in asked:
        by_box = loaded(
            "sam3_tracker",
            lambda: Sam3TrackerModel.from_pretrained(SAM3_DIR, **local).to("cuda").eval(),
        )
        runs["sam3_box"] = Sam3Boxes(
            by_box, Sam3TrackerProcessor.from_pretrained(SAM3_DIR, **local), torch.inference_mode
        ).cut
    if "sam2_box" in asked:
        baseline = loaded(
            "sam2",
            lambda: build_sam2(
                SAM2_CONFIG, str(SAM2_CHECKPOINT), device="cuda", apply_postprocessing=False
            ),
        )
        runs["sam2_box"] = Sam2Boxes(SAM2ImagePredictor(baseline), torch.inference_mode).cut
    peaks: dict[str, float] = {}

    def watched(name: str, run: Any) -> Any:
        def call(image: Any, boxes: Any) -> Any:
            torch.cuda.reset_peak_memory_stats()
            try:
                return run(image, boxes)
            finally:
                peak = torch.cuda.max_memory_allocated() / 2**30
                peaks[name] = round(max(peak, peaks.get(name, 0.0)), 2)

        return call

    def clock() -> float:
        torch.cuda.synchronize()
        return time.perf_counter()

    routes = {name: watched(name, runs[name]) for name in asked}
    with worker_phase("measurement"):
        answers = measure(payload["drawings"], routes, clock)
    return {
        "answers": answers,
        "memory_gb": memory,
        "peak_gb": peaks,
        "load_seconds": load_seconds,
        "models": {SAM3_ID: SAM3_REVISION, "sam2.1_hiera_small": SAM2_COMMIT},
    }
