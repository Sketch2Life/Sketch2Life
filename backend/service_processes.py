"""Run the HTTP API and its background workers in one service instance."""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import time

STORY_FLAG = "SKETCH2LIFE_STAGING_STORY_PIPELINE_ENABLED"
# FEAT-108: what the staging story pipeline needs unless the service sets it. One render process
# keeps the small instance within its memory.
STORY_DEFAULTS = {
    "SKETCH2LIFE_SCANNER_ADAPTER": "modal_clamav",
    "SKETCH2LIFE_STORY_VIDEO_ADAPTERS": "billing",
    "SKETCH2LIFE_STORY_VIDEO_RENDERER": "modal_dev",
    "SKETCH2LIFE_STORY_SWEEP_ENABLED": "true",
    "SKETCH2LIFE_STORY_VIDEO_RENDER_PROCESSES": "1",
}
STORY_WORKERS = (
    "sketch2life.infrastructure.story_video.video_worker",
    "sketch2life.infrastructure.story_video.sweep_worker",
)
RESTART_SECONDS = 15.0


def _enabled(name: str) -> bool:
    return os.environ.get(name, "").strip().lower() in {"true", "1"}


def _module(name: str, *args: str) -> subprocess.Popen[bytes]:
    return subprocess.Popen([sys.executable, "-m", name, *args])


def main() -> int:
    story = _enabled(STORY_FLAG)
    if story:
        for name, value in STORY_DEFAULTS.items():
            os.environ.setdefault(name, value)
    children: list[subprocess.Popen[bytes]] = []
    stopping = False

    def stop(_signum: int, _frame: object) -> None:
        nonlocal stopping
        stopping = True
        for child in children:
            if child.poll() is None:
                child.terminate()

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)

    # A story worker that ends is started again; it must not take the API down with it.
    workers: dict[str, subprocess.Popen[bytes]] = {}
    ended_at: dict[str, float] = {}
    try:
        if _enabled("SKETCH2LIFE_EMAIL_WORKER_ENABLED") or not story:
            children.append(
                _module("sketch2life.infrastructure.platform_admin.email_worker", "--loop")
            )
        children.append(
            _module(
                "uvicorn", "sketch2life.main:app",
                "--host", "0.0.0.0", "--port", os.environ.get("PORT", "8000"),
            )
        )
        if story:
            for name in STORY_WORKERS:
                workers[name] = _module(name)
        while not stopping:
            for name, worker in workers.items():
                status = worker.poll()
                if status is None:
                    continue
                if name not in ended_at:
                    print(f"{name.rsplit('.', 1)[-1]} exited with status {status}", flush=True)
                    ended_at[name] = time.monotonic()
                elif time.monotonic() - ended_at[name] >= RESTART_SECONDS:
                    del ended_at[name]
                    workers[name] = _module(name)
            for child in children:
                status = child.poll()
                if status is not None:
                    print(f"Service child process exited with status {status}", flush=True)
                    return 1
            time.sleep(1)
        return 0
    finally:
        children.extend(workers.values())
        for child in children:
            if child.poll() is None:
                child.terminate()
        for child in children:
            try:
                child.wait(timeout=10)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()


if __name__ == "__main__":
    raise SystemExit(main())
