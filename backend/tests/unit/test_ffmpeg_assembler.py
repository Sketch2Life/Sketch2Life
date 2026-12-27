"""FEAT-093: the assembler builds frame-exact commands (fake runner; ffmpeg itself runs in the live check)."""

from __future__ import annotations

import re
from dataclasses import replace
from pathlib import Path

import pytest

from sketch2life.application.video_pipeline.age_profile import profile_for_age_months
from sketch2life.application.video_pipeline.caption_plan import Cue
from sketch2life.application.video_pipeline.ports import (
    AssembleJob,
    PlacedChunk,
    SceneClip,
    VideoPipelineError,
)
from sketch2life.application.video_pipeline.story_timeline import parse_timeline
from sketch2life.application.video_pipeline.timeline_planner import assign_timing
from sketch2life.application.video_pipeline.video_plan import apply_stretches, build_video_plan
from sketch2life.domain.drawn_text_check import ExpectedDrawnText
from sketch2life.infrastructure.story_video.ffmpeg_assembler import FfmpegAssembler
from sketch2life.infrastructure.story_video.typography import story_font

TEST_FONT = Path(__file__).resolve().parents[3] / ".claude/plugins/anthropic-skills/skills/canvas-design/canvas-fonts/BricolageGrotesque-Regular.ttf"


@pytest.fixture(autouse=True)
def subtitle_font(monkeypatch, tmp_path):
    font = Path(story_font())
    original = FfmpegAssembler.__init__

    def init(self, **kwargs):
        kwargs.setdefault("subtitle_font", str(font))
        original(self, **kwargs)

    monkeypatch.setattr(FfmpegAssembler, "__init__", init)


def _plan():
    profile = profile_for_age_months(48)
    scenes = [
        {"title": f"Cảnh {i}", "action": "Rùa đi.", "visual_prompt": "A turtle walks, crayon style.",
         "background_prompt": "A sunny garden, crayon texture.", "narration": "Rùa con bò đi.", "dialogue": [],
         "subjects": ["main"], "interactions": []}
        for i in range(1, 6)
    ]
    timeline = parse_timeline(
        assign_timing(profile, {"title": "Rùa con", "scenes": scenes}), profile=profile, entity_ids={"main"}
    )
    return build_video_plan(timeline, story_sha256="a" * 64, main_entity_id="main")


class _Runner:
    def __init__(self, fail=False, skip_output=False):
        self.commands: list[list[str]] = []
        self.fail, self.skip_output = fail, skip_output

    def __call__(self, command):
        self.commands.append(list(command))
        if self.fail:
            raise VideoPipelineError("VIDEO_ASSEMBLE_FFMPEG_FAILED")
        if command[-1].endswith("final.mp4"):
            if not self.skip_output:
                Path(command[-1]).write_bytes(b"FINAL")
        elif command[-1].endswith(".mp4"):
            Path(command[-1]).write_bytes(b"x")


def _job(plan, chunks=None):
    clips = [SceneClip(s.index, b"clip", s.target_frames) for s in plan.scenes]
    chunks = chunks if chunks is not None else [PlacedChunk(500, b"RIFFwav", 40, 30, 2_000)]
    return AssembleJob(plan=plan, clips=clips, chunks=chunks, cues=[Cue(0, 1000, "Rùa con bò đi.", "narration")])


def test_scene_clips_are_cut_to_planned_frames_and_held() -> None:
    plan = _plan()
    runner = _Runner()

    assert FfmpegAssembler(runner=runner).assemble(_job(plan)) == b"FINAL"

    scene_commands = [c for c in runner.commands if c[-1].endswith(tuple(f"scene-{i}.mp4" for i in range(1, 6)))]
    assert len(scene_commands) == 5
    first = scene_commands[0]
    assert f"trim=end_frame={plan.scenes[0].target_frames}" in first[first.index("-vf") + 1]
    assert "libx264" in first and "-an" in first


def test_the_video_is_16_by_9_and_fills_the_frame_without_white_bands() -> None:
    runner = _Runner()

    FfmpegAssembler(runner=runner).assemble(_job(_plan()))

    command = next(c for c in runner.commands if c[-1].endswith("scene-1.mp4"))
    filters = command[command.index("-vf") + 1]
    assert "scale=1280:720:force_original_aspect_ratio=increase" in filters
    assert "crop=1280:720" in filters and "pad=" not in filters


def test_a_hold_extends_the_scene_by_cloning_the_last_frame() -> None:
    plan = apply_stretches(_plan(), {1: 36})
    held = next(s for s in plan.scenes if s.hold_frames > 0)
    runner = _Runner()

    FfmpegAssembler(runner=runner).assemble(_job(plan))

    command = next(c for c in runner.commands if c[-1].endswith(f"scene-{held.index}.mp4"))
    assert f"tpad=stop_mode=clone:stop={held.hold_frames}" in command[command.index("-vf") + 1]


def test_the_narration_is_trimmed_placed_normalised_and_faststart() -> None:
    plan = _plan()
    runner = _Runner()

    FfmpegAssembler(runner=runner).assemble(_job(plan))

    mux = runner.commands[-1]
    graph = mux[mux.index("-filter_complex") + 1]
    assert "atrim=start=0.040:duration=2.000" in graph and "adelay=500:all=1" in graph
    assert "loudnorm=I=-16" in graph and f"whole_dur={plan.total_frames / 24:.3f}" in graph
    assert mux[mux.index("-movflags") + 1] == "+faststart" and mux[mux.index("-t") + 1] == f"{plan.total_frames / 24:.3f}"
    assert "libx264" in mux and "aac" in mux and "[vout]" in mux


def test_narration_trim_keeps_its_natural_duration() -> None:
    runner = _Runner()
    chunk = PlacedChunk(500, b"RIFFwav", 140, 210, 1_200)

    FfmpegAssembler(runner=runner).assemble(_job(_plan(), chunks=[chunk]))

    mux = runner.commands[-1]
    graph = mux[mux.index("-filter_complex") + 1]
    assert "atrim=start=0.140:duration=1.200,asetpts=PTS-STARTPTS,adelay=500" in graph
    assert "atempo" not in graph


def test_missing_clips_missing_narration_and_ffmpeg_failures_are_reported() -> None:
    plan = _plan()
    job = _job(plan)
    incomplete = AssembleJob(plan=plan, clips=job.clips[:-1], chunks=job.chunks, cues=job.cues)
    for assembler, bad, code in (
        (FfmpegAssembler(runner=_Runner()), incomplete, "VIDEO_ASSEMBLE_CLIPS_INCOMPLETE"),
        (FfmpegAssembler(runner=_Runner()), _job(plan, chunks=[]), "VIDEO_ASSEMBLE_NO_NARRATION"),
        (FfmpegAssembler(runner=_Runner(fail=True)), job, "VIDEO_ASSEMBLE_FFMPEG_FAILED"),
        (FfmpegAssembler(runner=_Runner(skip_output=True)), job, "VIDEO_ASSEMBLE_OUTPUT_MISSING"),
    ):
        with pytest.raises(VideoPipelineError) as error:
            assembler.assemble(bad)
        assert error.value.code == code


def _labelled(labels: dict[int, str], font: Path) -> tuple[list[str], dict[str, str]]:
    written: dict[str, str] = {}

    class _Reading(_Runner):
        def __call__(self, command):
            filters = command[command.index("-vf") + 1] if "-vf" in command else ""
            for found in re.findall(r"textfile=(.+?):expansion", filters):
                path = Path(found.strip("'").replace(chr(92) + ":", ":"))
                written[path.name] = path.read_text(encoding="utf-8")
            super().__call__(command)

    runner = _Reading()
    plan = _plan()
    job = _job(plan)
    FfmpegAssembler(runner=runner, label_font=str(font)).assemble(
        AssembleJob(plan=plan, clips=job.clips, chunks=job.chunks, cues=job.cues, part_labels=labels)
    )
    scenes = sorted((c for c in runner.commands if "-vf" in c), key=lambda c: c[-1])
    return [c[c.index("-vf") + 1] for c in scenes], written


def test_overlay_records_the_drawn_caption_and_only_the_selected_part() -> None:
    plan = _plan()
    runner = _Runner()
    assembler = FfmpegAssembler(runner=runner)
    job = replace(
        _job(plan),
        part_labels={1: "tai nhỏ", 2: "sừng", 3: "váy"},
        expected_drawn_text=ExpectedDrawnText(
            "Rùa con bò đi.", {1: ("tai nhỏ",), 2: ("sừng",), 3: ("váy",)},
            None, (), "", {"tai"}, {1: "Có tai nhỏ.", 2: "Có sừng.", 3: "Có váy."},
        ),
    )
    assembled = assembler.assemble_recorded(job)
    assert assembled.dropped_labels == 2
    part, caption = assembled.drawn_text
    assert (part.kind, part.text, part.scene) == ("part", "tai", 1)
    assert 400 <= part.start_ms < part.end_ms <= 4450
    assert (caption.kind, caption.text, caption.scene) == ("caption", "Rùa con bò đi.", 1)
    assert (caption.start_ms, caption.end_ms) == (0, 1000)
    for record in (part, caption):
        left, top, right, bottom = record.box
        assert 0 <= left < right <= 1280 and 0 <= top < bottom <= 720
    assert sum("drawtext=" in arg for command in runner.commands for arg in command) == 1


def test_a_part_name_is_written_over_the_start_of_its_scene(tmp_path: Path) -> None:
    font = tmp_path / "font.ttf"
    font.write_bytes(b"font")

    filters, written = _labelled({2: "Mỏ cam: 100%"}, font)

    assert "drawtext" not in filters[0] and "drawtext" in filters[1]
    # Quoted: on Windows the drive colon of a path otherwise ends the option (FEAT-099).
    assert "fontfile='" in filters[1] and "':textfile='" in filters[1]
    assert "':expansion=none" in filters[1]
    assert "expansion=none" in filters[1] and "between(t\\,0.4\\,4.4)" in filters[1]
    assert filters[1].index("setpts") < filters[1].index("drawtext")
    assert list(written.values()) == ["Mỏ cam: 100%"]


def test_a_missing_font_leaves_the_video_without_labels(tmp_path: Path) -> None:
    filters, _written = _labelled({2: "Mỏ"}, tmp_path / "absent.ttf")

    assert all("drawtext" not in item for item in filters)


def test_subtitles_are_burned_at_cue_times_and_missing_input_fails(tmp_path):
    plan = _plan()
    job = _job(plan)
    runner = _Runner()
    FfmpegAssembler(runner=runner).assemble(job)
    graph = runner.commands[-1][runner.commands[-1].index("-filter_complex") + 1]
    assert "overlay=" in graph and "gte(t,0.000)*lt(t,1.000)" in graph
    assert "x=(W-w)/2:y=H-h-18" in graph
    for assembler, bad, code in (
        (FfmpegAssembler(runner=_Runner(), subtitle_font=str(tmp_path / "missing.ttf")), job,
         "VIDEO_ASSEMBLE_SUBTITLE_FONT_MISSING"),
        (FfmpegAssembler(runner=_Runner()), AssembleJob(plan, job.clips, job.chunks, []),
         "VIDEO_ASSEMBLE_CUES_MISSING"),
        (FfmpegAssembler(runner=_Runner()), AssembleJob(plan, job.clips, job.chunks,
         [Cue(0, 100, "word", "narration")]), "VIDEO_ASSEMBLE_CUES_MISSING"),
        (FfmpegAssembler(runner=_Runner()), AssembleJob(plan, job.clips, job.chunks,
         [Cue(0, 1000, "", "narration")]), "VIDEO_ASSEMBLE_CUES_INVALID"),
    ):
        with pytest.raises(VideoPipelineError) as error:
            assembler.assemble(bad)
        assert error.value.code == code


def test_subtitles_balance_lines_and_center_them(tmp_path):
    from sketch2life.infrastructure.story_video.ffmpeg_assembler import _subtitle_lines
    from PIL import Image
    plan = _plan()
    text = "Trên đường, chó Héo dừng lại khi mưa rơi."
    job = replace(_job(plan), cues=[Cue(0, 1000, text, "narration")])
    command = FfmpegAssembler()._mux_command(
        tmp_path, tmp_path / "silent.mp4", tmp_path / "final.mp4", job, plan.total_frames
    )
    graph = command[command.index("-filter_complex") + 1]
    lines = _subtitle_lines(text)
    assert len(lines) == 2 and all(len(line.split()) >= 3 for line in lines)
    assert abs(len(lines[0]) - len(lines[1])) <= 8
    assert "x=(W-w)/2:y=H-h-18" in graph
    with Image.open(tmp_path / "subtitle-0.png") as subtitle:
        assert subtitle.mode == "RGBA" and subtitle.height < 110


class _Stills(_Runner):
    """A runner that also writes the two stills of a cut: unlike pictures, or the same one."""

    def __init__(self, alike: bool = False):
        super().__init__()
        self.alike = alike

    def __call__(self, command):
        from PIL import Image

        if command[-1].endswith("-%d.png"):
            self.commands.append(list(command))
            for number, shade in ((1, 40), (2, 40 if self.alike else 200)):
                Image.new("RGB", (64, 36), (shade, shade, shade)).save(
                    command[-1].replace("%d", str(number))
                )
            return
        super().__call__(command)


def test_a_cut_to_another_picture_dissolves_and_keeps_every_frame_count() -> None:
    plan = _plan()
    runner = _Stills()

    FfmpegAssembler(runner=runner, soft_cuts=True).assemble(_job(plan))

    mux = runner.commands[-1]
    graph = mux[mux.index("-filter_complex") + 1]
    starts = [scene.start_frame for scene in plan.scenes[1:]]
    for number, first in enumerate(starts):
        at = first / 24
        assert f"[{number + 1}:v]format=rgba,fade=t=out:st={at:.4f}:d=0.5000:alpha=1" in graph
        assert f"enable='between(t,{at:.4f},{at + 0.5:.4f})'[soft{number}]" in graph
        cut = next(c for c in runner.commands if c[-1].endswith(f"cut-{number + 2}-%d.png"))
        assert f"eq(n\\,{first - 1})+eq(n\\,{first})" in cut[cut.index("-filter:v") + 1]
    stills = len(starts)
    # The captions and the voices follow the stills in the list of inputs.
    assert f"[soft{stills - 1}][{stills + 1}:v]overlay=x=(W-w)/2" in graph
    assert f"[{stills + 2}:a]aresample" in graph
    assert mux.count("-loop") == stills + 1
    assert mux[mux.index("-t") + 1] == f"{plan.total_frames / 24:.3f}"


def test_a_cut_between_two_pictures_that_run_on_gets_no_dissolve() -> None:
    runner = _Stills(alike=True)

    FfmpegAssembler(runner=runner, soft_cuts=True).assemble(_job(_plan()))

    mux = runner.commands[-1]
    graph = mux[mux.index("-filter_complex") + 1]
    assert "fade=t=out" not in graph and "[0:v][1:v]overlay=x=(W-w)/2" in graph


def test_story_cuts_are_clean_so_the_subject_is_never_shown_twice() -> None:
    runner = _Stills()

    FfmpegAssembler(runner=runner).assemble(_job(_plan()))

    mux = runner.commands[-1]
    graph = mux[mux.index("-filter_complex") + 1]
    assert "fade=t=out" not in graph
    assert not any(command[-1].endswith("-%d.png") for command in runner.commands)
