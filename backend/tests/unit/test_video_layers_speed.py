"""FEAT-101 phase S: scenes drawn at the same time, encoded once, with a faster encoder."""

from __future__ import annotations

import hashlib
import multiprocessing
import os
import shutil
from dataclasses import replace
from functools import partial
from pathlib import Path

import pytest
from test_ffmpeg_assembler import TEST_FONT, _plan, _Runner
from test_video_layers_engine import Cutter, Reader, prepared, scene

from sketch2life.application.video_pipeline.caption_plan import Cue
from sketch2life.application.video_pipeline.ports import (
    AssembleJob,
    PlacedChunk,
    SceneClip,
    SceneRenderJob,
    VideoPipelineCancelled,
)
from sketch2life.application.video_pipeline.video_plan import apply_stretches
from sketch2life.domain.layer_stage import SceneWords
from sketch2life.infrastructure.story_video.ffmpeg_assembler import FfmpegAssembler
from sketch2life.infrastructure.story_video.layers.core import bend
from sketch2life.infrastructure.story_video.layers.core.encoder import encode_mp4
from sketch2life.infrastructure.story_video.layers.scene.engine import LayersSceneRenderer

WORDS = (
    SceneWords(1, "Chú chó ra vườn hoa.", setting="a flower garden"),
    SceneWords(2, "Chú chó đi trên đồng cỏ.", setting="a meadow"),
    SceneWords(3, "Trời tối, chú chó về nhà.", setting="a house at night"),
)


def _ffmpeg() -> str:
    imageio_ffmpeg = pytest.importorskip("imageio_ffmpeg")
    return shutil.which("ffmpeg") or imageio_ffmpeg.get_ffmpeg_exe()


class Encoder:
    """Stands for the encoder: the clip is the hash of every frame it was given."""

    def __call__(self, frames, *, size, fps) -> bytes:
        seen = hashlib.sha256()
        for frame in frames:
            seen.update(frame.tobytes())
        return seen.digest()


@pytest.fixture(scope="module")
def layers():
    return prepared(Reader(), Cutter()).layers


@pytest.fixture(scope="module")
def small():
    return prepared(Reader(), Cutter(), size=(320, 180)).layers


def jobs(layers, count: int = 3, frames: int = 18) -> list[SceneRenderJob]:
    return [
        SceneRenderJob(
            scene=scene(index, frames), keyframe_png=b"", storyboard_sha256="s" * 64,
            scene_count=count, age_months=48, layers=layers, words=WORDS[:count],
        )
        for index in range(1, count + 1)
    ]


def test_scenes_asked_together_equal_scenes_asked_one_by_one(small) -> None:
    one_by_one = LayersSceneRenderer(encode=Encoder())
    first = [one_by_one.render(job) for job in jobs(small)]

    together = LayersSceneRenderer(encode=Encoder()).render_many(jobs(small))

    assert [clip.video for clip in together] == [clip.video for clip in first]
    assert [clip.scene_index for clip in together] == [1, 2, 3]


@pytest.mark.real_library  # a spawned process reads the real library, so the parent must too
def test_scenes_drawn_in_two_processes_are_the_same(small) -> None:
    encode = partial(encode_mp4, executable=_ffmpeg())
    here = LayersSceneRenderer(encode=encode).render_many(jobs(small))
    renderer = LayersSceneRenderer(encode=encode, processes=2)
    try:
        there = renderer.render_many(jobs(small))
    finally:
        renderer.close()

    assert [clip.video for clip in there] == [clip.video for clip in here]


def test_the_picture_a_scene_turns_from_is_found_without_drawing_the_scene_before(small) -> None:
    renderer = LayersSceneRenderer(encode=Encoder())
    before = jobs(small)[0]
    drawn, shown = renderer.frames_of(before)

    last = renderer.last_picture(before)

    assert last is not None and last.tobytes() == list(shown)[-1].tobytes()


def test_each_finished_scene_is_reported(small) -> None:
    done: list[int] = []

    LayersSceneRenderer(encode=Encoder()).render_many(jobs(small), on_done=done.append)

    assert sorted(done) == [1, 2, 3]


@pytest.mark.parametrize("processes", [1, 2])
def test_a_cancel_stops_the_drawing(small, processes) -> None:
    def check() -> None:
        raise VideoPipelineCancelled()

    renderer = LayersSceneRenderer(
        encode=partial(encode_mp4, executable=_ffmpeg()), processes=processes
    )
    try:
        with pytest.raises(VideoPipelineCancelled):
            renderer.render_many(jobs(small), check=check)
    finally:
        renderer.close()


def _dies_in_a_child(frames, *, size, fps) -> bytes:
    if multiprocessing.parent_process() is not None:
        os._exit(1)
    return b"drawn here:" + str(sum(1 for _frame in frames)).encode()


def test_scenes_are_drawn_here_when_the_other_processes_die(small) -> None:
    renderer = LayersSceneRenderer(encode=_dies_in_a_child, processes=2)
    try:
        clips = renderer.render_many(jobs(small))
    finally:
        renderer.close()

    assert [clip.video for clip in clips] == [b"drawn here:18"] * 3


def test_a_clip_of_the_video_size_needs_no_second_encoding(layers, small) -> None:
    full = LayersSceneRenderer(encode=Encoder()).render(jobs(layers, 1, 6)[0])
    little = LayersSceneRenderer(encode=Encoder()).render(jobs(small, 1, 6)[0])

    assert (full.final, little.final) == (True, False)


def test_layer_clips_are_encoded_with_the_faster_setting(small) -> None:
    renderer = LayersSceneRenderer(encode=partial(encode_mp4, executable=_ffmpeg()))

    clip = renderer.render(jobs(small, 1, 12)[0])

    assert b"crf=19.0" in clip.video


def test_bent_parts_are_warped_in_cells_of_sixteen_pixels() -> None:
    assert bend._STEP == 16


def _final_job(plan, *, changed: dict[int, SceneClip] | None = None, labels=None) -> AssembleJob:
    clips = [
        SceneClip(item.index, f"clip-{item.index}".encode(), item.target_frames, final=True)
        for item in plan.scenes
    ]
    clips = [(changed or {}).get(clip.scene_index, clip) for clip in clips]
    return AssembleJob(
        plan=plan, clips=clips, chunks=[PlacedChunk(500, b"RIFFwav", 40, 30, 2_000)],
        cues=[Cue(0, 3000, "Hello", "narration")],
        part_labels=labels or {},
    )


class _Kept(_Runner):
    """Remembers what each joined file held."""

    def __call__(self, command):
        if "concat" in command:
            listing = Path(command[command.index("-i") + 1])
            names = [line.split("'")[1] for line in listing.read_text().splitlines()]
            self.joined = [(listing.parent / name).read_bytes() for name in names]
        super().__call__(command)


def test_final_clips_are_joined_as_they_are(tmp_path) -> None:
    plan, runner = _plan(), _Kept()
    FfmpegAssembler(runner=runner, subtitle_font=str(TEST_FONT)).assemble(_final_job(plan))

    assert len(runner.commands) == 2  # the join and the sound
    assert runner.joined == [f"clip-{item.index}".encode() for item in plan.scenes]


@pytest.mark.parametrize("reason", ["not_final", "other_length", "held", "labelled"])
def test_one_clip_that_needs_work_sends_every_clip_through_the_encoder(reason, tmp_path) -> None:
    plan, runner = _plan(), _Kept()
    first = plan.scenes[0]
    changed = labels = None
    if reason == "not_final":
        changed = {1: SceneClip(1, b"clip-1", first.target_frames)}
    elif reason == "other_length":
        changed = {1: SceneClip(1, b"clip-1", first.target_frames - 1, final=True)}
    elif reason == "held":
        plan = apply_stretches(plan, {1: 12})
    else:
        labels = {1: "cái cánh"}
    font = tmp_path / "font.ttf"
    font.write_bytes(b"font")
    job = _final_job(plan, changed=changed, labels=labels)
    if reason == "held":
        job = replace(job, clips=[replace(clip, frames=item.target_frames) for clip, item
                                  in zip(job.clips, plan.scenes, strict=True)])

    FfmpegAssembler(runner=runner, label_font=str(font), subtitle_font=str(TEST_FONT)).assemble(job)

    assert len(runner.commands) == len(plan.scenes) + 2


def test_a_real_video_is_joined_from_final_clips(layers) -> None:
    executable = _ffmpeg()
    font = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")
    if not font.is_file():
        font = TEST_FONT
    renderer = LayersSceneRenderer(encode=partial(encode_mp4, executable=executable))
    plan = _plan()
    cut = replace(
        plan,
        total_frames=36,  # the joined video runs for the planned length
        scenes=tuple(
            replace(item, start_frame=number * 12, target_frames=12, hold_frames=0, lines=())
            for number, item in enumerate(plan.scenes[:3])
        ),
    )
    clips = renderer.render_many(
        [replace(job, scene=cut.scenes[job.scene.index - 1]) for job in jobs(layers, 3, 12)]
    )
    from test_video_pipeline_orchestrator import _wav

    video = FfmpegAssembler(executable=executable, subtitle_font=str(font)).assemble(
        AssembleJob(plan=cut, clips=clips, chunks=[PlacedChunk(100, _wav(0.4), 50, 50, 400)],
                    cues=[Cue(0, 1000, "Hello", "narration")])
    )

    assert video[4:8] == b"ftyp" and _frames_of(video, executable) == 36


def _frames_of(video: bytes, executable: str) -> int:
    import subprocess
    import tempfile

    with tempfile.TemporaryDirectory() as folder:
        source = Path(folder) / "video.mp4"
        source.write_bytes(video)
        counted = subprocess.run(
            [executable, "-i", str(source), "-map", "0:v", "-f", "framemd5", "-"],
            capture_output=True, check=True,
        )
    return sum(1 for line in counted.stdout.splitlines() if line and not line.startswith(b"#"))


class _AllAtOnce:
    """A renderer that takes every scene together."""

    def __init__(self) -> None:
        self.asked: list[list[int]] = []

    def check_safety_assets(self, jobs) -> None:
        """Passes: the pipeline refuses a renderer without this check."""

    def render(self, job):
        raise AssertionError("asked one by one")

    def render_many(self, jobs, *, on_done=None, check=None):
        self.asked.append([job.scene.index for job in jobs])
        for job in reversed(jobs):
            check()
            on_done(job.scene.index)
        return [SceneClip(job.scene.index, b"clip", job.scene.target_frames) for job in jobs]


def test_the_pipeline_asks_for_every_scene_together_and_progress_only_goes_forward() -> None:
    from test_video_pipeline_orchestrator import _pipeline, _source

    renderer = _AllAtOnce()
    seen: list[int] = []

    result = _pipeline(render=renderer)[0].run(
        _source(),
        progress=lambda stage, number, _count: seen.append(number) if stage == "RENDERING" else None,
    )

    assert renderer.asked == [[1, 2, 3, 4, 5]] and result.video == b"MP4-5"
    assert seen == [1, 2, 3, 4, 5]


@pytest.mark.parametrize(("asked", "cpus", "used"), [(0, 32, 6), (0, 4, 3), (0, 1, 1), (2, 32, 2)])
def test_the_number_of_drawing_processes_follows_the_processors(asked, cpus, used) -> None:
    from sketch2life.infrastructure.story_video.video_worker import render_processes

    assert render_processes(asked, cpus=cpus) == used
