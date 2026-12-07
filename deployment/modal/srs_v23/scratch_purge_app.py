"""Standalone CPU-only scratch retention app for the Modal dev environment."""

from __future__ import annotations

import json
from pathlib import Path

import modal

APP_NAME = "sketch2life-srs23-dev-scratch-purge"
ENVIRONMENT_NAME = "dev"
SCRATCH_MOUNT = "/scratch"
app = modal.App(APP_NAME)
scratch_volume = modal.Volume.from_name(
    "sketch2life-dev-job-scratch-v2", environment_name=ENVIRONMENT_NAME, version=2,
)
image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install("modal==1.6.3")
    .add_local_file(str(Path(__file__).with_name("scratch_purge.py")), "/root/scratch_purge.py")
)


@app.function(
    image=image,
    volumes={SCRATCH_MOUNT: scratch_volume},
    schedule=modal.Period(minutes=20),
    cpu=0.25,
    memory=256,
    min_containers=0,
    max_containers=1,
    timeout=300,
    retries=0,
)
def purge_scratch(dry_run: bool = False) -> dict[str, int]:
    from scratch_purge import empty_counts, purge

    counts = empty_counts()
    try:
        scratch_volume.reload()
        counts = purge(Path(SCRATCH_MOUNT), dry_run=dry_run)
        if not dry_run and any(count for name, count in counts.items() if name != "errors"):
            scratch_volume.commit()
    except Exception:  # noqa: BLE001 - provider errors can include paths
        counts["errors"] += 1
    print(json.dumps(counts, sort_keys=True), flush=True)
    if counts["errors"]:
        raise RuntimeError("SCRATCH_PURGE_FAILED") from None
    return counts
