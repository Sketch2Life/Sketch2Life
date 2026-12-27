"""Renders the voice clips the API asked for (FEAT-113, amendment 9).

    SKETCH2LIFE_GUIDE_AUDIO_DIR=<dir> SKETCH2LIFE_TTS_MODELS=<dir with vieneu/ and codec/> python -m sketch2life.workers.guide_tts_worker

Takes one job at a time from ``<audio dir>/_queue``, renders every clause with a few takes, keeps the cleanest of each, joins the clauses
with a short silence and writes ``<clip_id>.wav``. CPU only by default; on the deployed worker SKETCH2LIFE_TTS_ENGINE=cloud uses VieNeu Cloud instead. A clip that fails goes to ``_failed`` so the screen can say so.
"""

from __future__ import annotations

import json
import os
import sys
import time
import wave
from pathlib import Path

import numpy as np

from sketch2life.infrastructure.tts.audio_quality import finish, measure
from sketch2life.infrastructure.tts.guide_clip_queue import audio_directory, finish_job, next_job

TAKES = int(os.environ.get("SKETCH2LIFE_TTS_TAKES", "3"))
GAP_SECONDS = 0.25
VOICES_FILE = Path(__file__).resolve().parents[1] / "resources" / "guide_voices.json"


class VieneuEngine:
    """The local VieNeu v3 Turbo engine. ``voice_id`` is ``vieneu-v3-turbo/<name>``; ``VOICE_NAMES`` maps it to the engine's own name."""

    VOICE_NAMES = {item["voice_id"]: item["engine_name"] for item in json.loads(VOICES_FILE.read_text(encoding="utf-8"))
                   if item["voice_id"].startswith("vieneu-v3-turbo/")}

    def __init__(self, models: Path) -> None:
        from vieneu import Vieneu  # imported late: only the worker needs it

        backbone, codec = str(models / "vieneu"), str(models / "codec")
        self.engine = Vieneu(mode="v3turbo", backbone_repo=backbone, device="cpu", backend="onnx", precision="fp32",
                             onnx_repo=backbone, onnx_dir=backbone + "/onnx_update", codec_repo=codec, codec_dir=codec, threads=4)

    def take(self, clause: str, voice_id: str, scratch: Path) -> tuple[np.ndarray, int]:
        name = self.VOICE_NAMES[voice_id]
        self.engine.save(self.engine.infer(clause, voice=name, max_new_frames=240, max_chars=100), str(scratch))
        with wave.open(str(scratch)) as handle:
            assert handle.getnchannels() == 1 and handle.getsampwidth() == 2
            pcm = np.frombuffer(handle.readframes(handle.getnframes()), dtype=np.int16)
            return pcm.astype(np.float32) / 32768.0, handle.getframerate()


class CloudEngine:
    """VieNeu Cloud (v4) for the deployed worker: ``SKETCH2LIFE_TTS_ENGINE=cloud`` and ``VIENEU_API_KEY``.

    One take per clause (every call is billed). A voice with no cloud counterpart is refused, never swapped for another.
    """

    SLUGS = {item["voice_id"]: item["cloud_slug"] for item in json.loads(VOICES_FILE.read_text(encoding="utf-8")) if item.get("cloud_slug")}

    def take(self, clause: str, voice_id: str, scratch: Path) -> tuple[np.ndarray, int]:
        from sketch2life.infrastructure.tts import vieneu_cloud

        slug = self.SLUGS.get(voice_id)
        if slug is None:
            raise RuntimeError(f"voice {voice_id} has no cloud counterpart")
        scratch.write_bytes(vieneu_cloud.synthesize(clause, slug))
        with wave.open(str(scratch)) as handle:
            channels, width = handle.getnchannels(), handle.getsampwidth()
            pcm = np.frombuffer(handle.readframes(handle.getnframes()), dtype=np.int16 if width == 2 else np.uint8)
            samples = pcm.astype(np.float32) / (32768.0 if width == 2 else 128.0)
            return samples.reshape(-1, channels).mean(axis=1), handle.getframerate()


def render_clip(engine: "VieneuEngine | CloudEngine", job: dict, directory: Path) -> Path:
    scratch = directory / "_scratch.wav"
    parts: list[np.ndarray] = []
    rate = 24000
    for clause in job["clauses"]:
        best, best_score = None, None
        for _ in range(1 if isinstance(engine, CloudEngine) else max(1, TAKES)):
            wave_, rate = engine.take(clause, job["voice_id"], scratch)
            score = measure(wave_, rate).score
            if best is None or score < best_score:
                best, best_score = wave_, score
            if best_score is not None and best_score < 0.06:
                break
        parts += [best, np.zeros(int(rate * GAP_SECONDS), dtype=np.float32)]
    joined = finish(np.concatenate(parts[:-1]), rate)
    target = directory / f"{job['clip_id']}.wav"
    temporary = directory / f"{job['clip_id']}.tmp"
    with wave.open(str(temporary), "wb") as handle:
        handle.setnchannels(1); handle.setsampwidth(2); handle.setframerate(rate)
        handle.writeframes((np.clip(joined, -1.0, 1.0) * 32767.0).astype(np.int16).tobytes())
    temporary.replace(target)
    scratch.unlink(missing_ok=True)
    return target


def main() -> int:
    directory, models = audio_directory(), os.environ.get("SKETCH2LIFE_TTS_MODELS", "").strip()
    cloud = os.environ.get("SKETCH2LIFE_TTS_ENGINE", "local").strip().lower() == "cloud"
    if directory is None or not (models or cloud):
        print("Set SKETCH2LIFE_GUIDE_AUDIO_DIR and SKETCH2LIFE_TTS_MODELS (local CPU), or SKETCH2LIFE_TTS_ENGINE=cloud with VIENEU_API_KEY", file=sys.stderr)
        return 2
    if cloud and not os.environ.get("VIENEU_API_KEY", "").strip():
        print("SKETCH2LIFE_TTS_ENGINE=cloud needs VIENEU_API_KEY", file=sys.stderr)
        return 2
    directory.mkdir(parents=True, exist_ok=True)
    engine: VieneuEngine | CloudEngine = CloudEngine() if cloud else VieneuEngine(Path(models))
    print("guide tts worker ready", flush=True)
    while True:
        job = next_job(directory)
        if job is None:
            time.sleep(2)
            continue
        started = time.time()
        try:
            render_clip(engine, job, directory)
            finish_job(directory, job["clip_id"])
            print(f"ok {job['clip_id'][:10]} {round(time.time() - started, 1)}s", flush=True)
        except Exception as error:  # noqa: BLE001 - one bad clip must not stop the queue
            finish_job(directory, job["clip_id"], failed=f"{type(error).__name__}: {error}")
            print(f"failed {job['clip_id'][:10]} {error}", flush=True)


if __name__ == "__main__":
    sys.exit(main())
