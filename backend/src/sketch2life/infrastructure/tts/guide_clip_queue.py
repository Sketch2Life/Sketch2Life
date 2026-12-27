"""A folder-backed queue of voice clips to render (FEAT-113, amendment 9).

The API writes one small job file per clip that has no audio yet; a worker process (``sketch2life.workers.guide_tts_worker``) renders
it and writes ``<clip_id>.wav`` next to the others. A folder on a shared volume needs no broker, survives a restart of either side,
and a clip that already exists is never asked for twice.
"""

from __future__ import annotations

import json
import os
from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import Any

AUDIO_DIRECTORY_ENV = "SKETCH2LIFE_GUIDE_AUDIO_DIR"
QUEUE_NAME = "_queue"
FAILED_NAME = "_failed"


def audio_directory() -> Path | None:
    raw = os.environ.get(AUDIO_DIRECTORY_ENV, "").strip()
    return Path(raw) if raw else None


def wav_path(clip_id: str, directory: Path | None = None) -> Path | None:
    base = directory or audio_directory()
    return None if base is None else base / f"{clip_id}.wav"


def is_ready(clip_id: str, directory: Path | None = None) -> bool:
    target = wav_path(clip_id, directory)
    return target is not None and target.is_file()


def enqueue(clip: dict[str, Any], voice_id: str, directory: Path | None = None) -> str:
    """Ask for one clip. Returns ``ready``, ``queued`` or ``off`` (no audio folder is configured)."""

    base = directory or audio_directory()
    if base is None:
        return "off"
    if is_ready(clip["clip_id"], base):
        return "ready"
    queue = base / QUEUE_NAME
    queue.mkdir(parents=True, exist_ok=True)
    job = queue / f"{clip['clip_id']}.json"
    if not job.exists():
        temporary = job.with_suffix(".tmp")
        temporary.write_text(json.dumps({"clip_id": clip["clip_id"], "voice_id": voice_id, "clauses": clip["clauses"]}, ensure_ascii=False), encoding="utf-8")
        temporary.replace(job)
    return "queued"


def enqueue_all(clips: Iterable[dict[str, Any]], voice_id: str, directory: Path | None = None) -> dict[str, int]:
    counts = {"ready": 0, "queued": 0, "off": 0}
    for clip in clips:
        counts[enqueue(clip, voice_id, directory)] += 1
    return counts


def status(clip_ids: Sequence[str], directory: Path | None = None) -> dict[str, int]:
    base = directory or audio_directory()
    total = len(set(clip_ids))
    ready = sum(1 for clip_id in set(clip_ids) if is_ready(clip_id, base))
    failed = 0 if base is None else sum(1 for clip_id in set(clip_ids) if (base / FAILED_NAME / f"{clip_id}.json").is_file())
    return {"total": total, "ready": ready, "failed": failed, "pending": total - ready - failed}


def next_job(directory: Path) -> dict[str, Any] | None:
    queue = directory / QUEUE_NAME
    if not queue.is_dir():
        return None
    for job in sorted(queue.glob("*.json"), key=lambda item: item.stat().st_mtime):
        try:
            data = json.loads(job.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            job.unlink(missing_ok=True)
            continue
        if is_ready(data["clip_id"], directory):
            job.unlink(missing_ok=True)
            continue
        return data
    return None


def finish_job(directory: Path, clip_id: str, *, failed: str = "") -> None:
    (directory / QUEUE_NAME / f"{clip_id}.json").unlink(missing_ok=True)
    if failed:
        folder = directory / FAILED_NAME
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"{clip_id}.json").write_text(json.dumps({"error": failed[:300]}), encoding="utf-8")
