"""CPU assembler of the Parent video (FEAT-093): scene clips + narration chunks -> one MP4 on the master clock.

Each scene clip fills a 1280x720 (16:9) frame at 24 fps, cut to its planned frames and extended by holding its last frame when
the narration needs more time. A scene that teaches a part shows the part's name over its first seconds. Narration chunks are trimmed to their speech and placed at their start times on a 48 kHz
track that is loudness-normalised. The container is faststart. Commands run through an injected runner, so the structure is
unit-tested without ffmpeg; the real runner calls the executable without a shell.
"""

from __future__ import annotations

import math
import subprocess
import tempfile
from collections.abc import Callable, Iterable, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
from typing import Final

from PIL import Image, ImageChops, ImageDraw, ImageStat

from sketch2life.application.video_pipeline.age_profile import FPS
from sketch2life.application.video_pipeline.caption_plan import (
    MAX_LINE_CHARS,
    MAX_LINES,
    Cue,
    wrap_caption,
)
from sketch2life.application.video_pipeline.ports import (
    AssembledVideo,
    AssembleJob,
    VideoPipelineError,
)
from sketch2life.application.video_pipeline.text_free_check import G4_TEXT_FREE_MISMATCH
from sketch2life.application.video_pipeline.video_plan import ScenePlan
from sketch2life.domain.drawn_part_words import PART_WORDS
from sketch2life.domain.drawn_text_check import DrawnText, TextMaskRegion, select_drawn_part_label
from sketch2life.infrastructure.story_video.typography import (
    DEJAVU_FONT,
    story_font,
    story_label_font,
)

WIDTH: Final = 1280
HEIGHT: Final = 720
SAMPLE_RATE: Final = 48_000
TARGET_LUFS: Final = -16
LABEL_FONT: Final = DEJAVU_FONT
LABEL_FROM_SECONDS: Final = 0.4
LABEL_TO_SECONDS: Final = 4.4
# Between two scenes whose pictures differ the old picture's last frame fades out over the first
# frames of the new one: a soft dissolve, never a hard cut. The scenes keep their frame counts.
DISSOLVE_FRAMES: Final = 12
DISSOLVE_SHORTEST_SCENE: Final = 3 * DISSOLVE_FRAMES
DISSOLVE_LEAST_CHANGE: Final = 2.0  # mean 0-255 change of a downscaled frame that makes a cut
# A cut whose upper picture (the place, above where the subject stands) is this alike is the same
# place seen again: a dissolve there shows two subjects at once (a ghost), so it is a clean cut.
SAME_PLACE_MOST_CHANGE: Final = 3.0
_PLACE_BAND: Final = 0.4  # the top share of the frame that shows the place, not the subject
Runner = Callable[[Sequence[str]], None]
# Chroma subsampling and lossy inter-frame prediction can change pixels beyond an overlay.
LOSSLESS_RGB = (
    "-c:v", "libx264rgb", "-preset", "veryfast", "-threads", "2", "-qp", "0", "-pix_fmt", "rgb24",
)
DELIVERY_VIDEO = (
    "-c:v", "libx264", "-preset", "fast", "-threads", "2", "-crf", "18",
    "-pix_fmt", "yuv420p",
)


def encode_text_free_pair_clip(
    frames: Iterable[Image.Image], *, size: tuple[int, int], fps: int,
) -> bytes:
    with tempfile.TemporaryDirectory(prefix="s2l-rgb-") as directory:
        output = Path(directory) / "scene.mp4"
        command = [
            "ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
            "-s", f"{size[0]}x{size[1]}", "-r", str(fps), "-i", "-",
            *LOSSLESS_RGB, str(output),
        ]
        try:
            with subprocess.Popen(  # noqa: S603 - fixed argv
                command, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL,
            ) as process:
                assert process.stdin is not None
                try:
                    for frame in frames:
                        process.stdin.write(frame.convert("RGB").tobytes())
                    process.stdin.close()
                    if process.wait(timeout=600) != 0:
                        raise VideoPipelineError(G4_TEXT_FREE_MISMATCH)
                except BaseException:
                    process.kill()
                    raise
            return output.read_bytes()
        except (OSError, subprocess.SubprocessError):
            raise VideoPipelineError(G4_TEXT_FREE_MISMATCH) from None


def subprocess_runner(command: Sequence[str]) -> None:
    try:
        subprocess.run(  # noqa: S603 - fixed argv, no shell, paths are ours
            list(command), check=True, capture_output=True, timeout=600
        )
    except (OSError, subprocess.SubprocessError):
        raise VideoPipelineError("VIDEO_ASSEMBLE_FFMPEG_FAILED") from None


def _filter_path(path: Path | str) -> str:
    """A path inside a quoted filter option: forward slashes, and the drive colon escaped (Windows)."""

    return str(path).replace(chr(92), "/").replace(":", chr(92) + ":")


def _subtitle_lines(text: str) -> list[str]:
    """Balance the burned-in lines while keeping timed cue text intact."""
    lines = wrap_caption(text)
    words = text.split()
    if len(lines) <= 1:
        return lines
    if len(words) <= 5:
        return [" ".join(words)]
    pairs = [
        (" ".join(words[:cut]), " ".join(words[cut:]))
        for cut in range(3, len(words) - 2)
    ]
    first, second = min(pairs, key=lambda pair: abs(len(pair[0]) - len(pair[1])))
    return [first, second]


def _subtitle_image(
    cue: Cue, font_path: str, scene: int, records: list[DrawnText],
) -> Image.Image:
    font = story_label_font(font_path, 34)
    lines = _subtitle_lines(cue.text)
    boxes = [font.getbbox(line) for line in lines]
    width = math.ceil(max(box[2] - box[0] for box in boxes)) + 28
    line_height = 40
    image = Image.new("RGBA", (width, line_height * len(lines) + 12))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((0, 0, width - 1, image.height - 1), radius=14, fill=(20, 20, 24, 140))
    for index, (line, box) in enumerate(zip(lines, boxes, strict=True)):
        x = (width - (box[2] - box[0])) / 2 - box[0]
        y = 6 + index * line_height
        draw.text((x, y - box[1]), line, font=font, fill="white")
        # The mux uses the centered overlay on a subsampled frame. Round the
        # origin down to the chroma grid and cover fractional glyph positions.
        left = (WIDTH - width) // 4 * 2 + x + box[0]
        top = (HEIGHT - image.height - 18) // 2 * 2 + y
        records.append(DrawnText(
            "caption", line, scene, cue.start_ms, cue.end_ms,
            (left, top, left + box[2] - box[0] + 1, top + box[3] - box[1]),
        ))
    return image


def _change(before: Path, after: Path, band: float = 1.0) -> float:
    """How much two stills differ: the mean change of a small grey copy, 0-255. ``band``: only
    this top share of the pictures is compared."""

    with Image.open(before) as one, Image.open(after) as two:
        a = one.convert("L").resize((64, 36))
        b = two.convert("L").resize((64, 36))
    if band < 1.0:
        rows = max(1, round(36 * band))
        a, b = a.crop((0, 0, 64, rows)), b.crop((0, 0, 64, rows))
    return float(ImageStat.Stat(ImageChops.difference(a, b)).mean[0])


class FfmpegAssembler:
    def __init__(
        self, *, executable: str = "ffmpeg", runner: Runner = subprocess_runner,
        label_font: str | None = None, subtitle_font: str | None = None,
        soft_cuts: bool = False,
    ) -> None:
        self._exe = executable
        # A dissolve between two scenes shows the subject twice at once (a ghost): story cuts
        # are clean unless soft cuts are asked for.
        self._soft_cuts = soft_cuts
        self._run = runner
        default_font = story_font()
        self._font = label_font or default_font
        self._subtitle_font = subtitle_font or default_font

    def assemble(self, job: AssembleJob) -> bytes:
        return self.assemble_recorded(job).video

    def assemble_recorded(self, job: AssembleJob) -> AssembledVideo:
        if not job.text_free_check:
            return self._assemble_pass(job)
        if any(not clip.final or not clip.text_free_video for clip in job.clips):
            raise VideoPipelineError(G4_TEXT_FREE_MISMATCH)
        chosen: list[int] = []
        published = self._assemble_pass(job, chosen=chosen)
        text_free = self._assemble_pass(job, hide_text=True, known=frozenset(chosen))
        return replace(published, text_free_video=text_free.video)

    def _assemble_pass(
        self, job: AssembleJob, *, hide_text: bool = False,
        known: frozenset[int] | None = None, chosen: list[int] | None = None,
    ) -> AssembledVideo:
        """``chosen`` collects the scenes that start with a dissolve; ``known`` is what a first
        pass chose, so the text-free video dissolves at the same cuts."""

        plan = job.plan
        clips = {clip.scene_index: clip for clip in job.clips}
        if [scene.index for scene in plan.scenes] != sorted(clips):
            raise VideoPipelineError("VIDEO_ASSEMBLE_CLIPS_INCOMPLETE")
        if not Path(self._subtitle_font).is_file():
            raise VideoPipelineError("VIDEO_ASSEMBLE_SUBTITLE_FONT_MISSING")
        if not job.cues or any(
            not any(cue.start_ms <= chunk.start_ms < cue.end_ms for cue in job.cues)
            for chunk in job.chunks
        ):
            raise VideoPipelineError("VIDEO_ASSEMBLE_CUES_MISSING")
        if any(
            not cue.text.strip() or cue.start_ms < 0 or cue.end_ms <= cue.start_ms
            or cue.end_ms > plan.total_ms or len(wrap_caption(cue.text)) > MAX_LINES
            or any(len(line) > MAX_LINE_CHARS for line in wrap_caption(cue.text))
            for cue in job.cues
        ):
            raise VideoPipelineError("VIDEO_ASSEMBLE_CUES_INVALID")
        with tempfile.TemporaryDirectory(prefix="s2l-assemble-") as directory:
            work = Path(directory)
            records: list[DrawnText] = []
            regions: list[TextMaskRegion] = []
            # FEAT-101: clips that need no change are joined as they are. All or none: a join without
            # re-encoding needs every part encoded alike.
            as_they_are = all(
                clips[scene.index].final
                and clips[scene.index].frames == scene.target_frames
                and scene.hold_frames == 0
                and not job.part_labels.get(scene.index)
                for scene in plan.scenes
            )
            def render_scene(scene: ScenePlan) -> tuple[Path, list[DrawnText], int]:
                labels: list[DrawnText] = []
                clip = clips[scene.index]
                video = clip.text_free_video if hide_text else clip.video
                if not video and job.text_free_check:
                    raise VideoPipelineError(G4_TEXT_FREE_MISMATCH)
                assert video is not None
                if as_they_are:
                    target = work / f"scene-{scene.index}.mp4"
                    target.write_bytes(video)
                    return target, labels, 0
                source = work / f"clip-{scene.index}.mp4"
                source.write_bytes(video)
                target = work / f"scene-{scene.index}.mp4"
                requested = job.part_labels.get(scene.index)
                text = requested
                if requested and job.expected_drawn_text is not None:
                    text = select_drawn_part_label(
                        requested, scene.index, job.expected_drawn_text, PART_WORDS,
                    )
                label = None if hide_text else self._label_filter(work, scene, text, labels)
                self._run(self._scene_command(
                    source, target, scene.target_frames, scene.hold_frames, label,
                    lossless=job.text_free_check,
                ))
                return target, labels, int(bool(requested) and text is None)

            with ThreadPoolExecutor(max_workers=2) as pool:
                normalised = list(pool.map(render_scene, plan.scenes))
            for _, labels, _ in normalised:
                records.extend(labels)
                if job.text_free_check:
                    regions.extend(
                        TextMaskRegion(label.start_ms, label.end_ms, label.box) for label in labels
                    )
            listing = work / "scenes.txt"
            listing.write_text(
                "".join(f"file '{path.name}'\n" for path, _, _ in normalised), encoding="utf-8",
            )
            silent = work / "silent.mp4"
            self._run([self._exe, "-y", "-f", "concat", "-safe", "0", "-i", str(listing), "-c", "copy", str(silent)])
            output = work / "final.mp4"
            master = work / "master.mp4" if job.text_free_check and not hide_text else output
            dissolves = self._dissolves(
                work, silent, plan.scenes, known, chosen if chosen is not None else [],
            )
            self._run(self._mux_command(
                work, silent, master, job, plan.total_frames, records,
                regions=regions if job.text_free_check else None, hide_text=hide_text,
                dissolves=dissolves,
            ))
            self._require_output(master)
            if master != output:
                self._run(self._delivery_command(master, output))
                self._require_output(output)
            return AssembledVideo(
                output.read_bytes(), tuple(records), sum(row[2] for row in normalised),
                text_mask_regions=tuple(regions) if job.text_free_check else None,
                published_master=master.read_bytes() if master != output else None,
            )

    def _dissolves(
        self, work: Path, silent: Path, scenes: Sequence[ScenePlan],
        known: frozenset[int] | None, chosen: list[int],
    ) -> list[tuple[int, Path]]:
        """The cuts that get a soft dissolve: (first frame of the new scene, the old picture's
        last frame as a still). A cut between two pictures that already run on into each other
        (a camera that goes with the subject) needs none and gets none. ``known``: the scenes a
        first pass chose (the second video dissolves at the same cuts); ``chosen`` is filled with
        the scenes this pass chose.
        """

        found: list[tuple[int, Path]] = []
        if not self._soft_cuts:
            return found
        start = 0
        for position, scene in enumerate(scenes):
            first, start = start, start + scene.target_frames + scene.hold_frames
            if not position or start - first < DISSOLVE_SHORTEST_SCENE:
                continue
            if known is not None and scene.index not in known:
                continue
            self._run([
                self._exe, "-y", "-v", "error", "-i", str(silent), "-filter:v",
                f"select='eq(n\\,{first - 1})+eq(n\\,{first})'", "-fps_mode", "passthrough",
                "-frames:v", "2", str(work / f"cut-{scene.index}-%d.png"),
            ])
            before = work / f"cut-{scene.index}-1.png"
            after = work / f"cut-{scene.index}-2.png"
            if not (before.is_file() and after.is_file()):
                continue  # no stills (a runner that only records commands): nothing to dissolve
            if known is None and (
                _change(before, after) < DISSOLVE_LEAST_CHANGE
                or _change(before, after, band=_PLACE_BAND) <= SAME_PLACE_MOST_CHANGE
            ):
                continue
            chosen.append(scene.index)
            found.append((first, before))
        return found

    @staticmethod
    def _require_output(path: Path) -> None:
        if not path.is_file() or path.stat().st_size == 0:
            raise VideoPipelineError("VIDEO_ASSEMBLE_OUTPUT_MISSING")

    def _delivery_command(self, master: Path, output: Path) -> list[str]:
        return [
            self._exe, "-y", "-xerror", "-threads", "2", "-filter_threads", "1",
            "-i", str(master), "-map", "0:v:0", "-map", "0:a:0",
            *DELIVERY_VIDEO, "-c:a", "copy", "-movflags", "+faststart", str(output),
        ]

    def _label_filter(
        self, work: Path, scene: ScenePlan, text: str | None, records: list[DrawnText],
    ) -> str | None:
        if not text or not Path(self._font).is_file():
            return None  # a label is a help, never a reason to lose the video
        path = work / f"label-{scene.index}.txt"
        path.write_text(text, encoding="utf-8")
        first = math.ceil(LABEL_FROM_SECONDS * FPS)
        last = min(scene.target_frames - 1, math.floor(LABEL_TO_SECONDS * FPS))
        if first <= last:
            # A padded final frame preserves an active label with the picture.
            end = last + 1 + (scene.hold_frames if last == scene.target_frames - 1 else 0)
            try:
                box = story_label_font(self._font, 52).getbbox(text)
                bounds = (
                    38, 30, min(WIDTH, 75 + box[2] - box[0]), min(HEIGHT, 67 + box[3] - box[1]),
                )
            except OSError:
                bounds = (0, 0, WIDTH, HEIGHT)  # ffmpeg owns the font-loading verdict
            records.append(DrawnText(
                "part", text, scene.index, (scene.start_frame + first) * 1000 / FPS,
                (scene.start_frame + end) * 1000 / FPS,
                bounds,
            ))
        return (
            f"drawtext=fontfile='{_filter_path(self._font)}':textfile='{_filter_path(path)}':expansion=none:"
            "fontsize=52:fontcolor=0x1F2937:box=1:boxcolor=white@0.85:boxborderw=18:x=56:y=48:"
            f"enable=between(t\\,{LABEL_FROM_SECONDS}\\,{LABEL_TO_SECONDS})"
        )

    def _scene_command(
        self, source: Path, target: Path, frames: int, hold: int, label: str | None = None,
        *, lossless: bool = False,
    ) -> list[str]:
        filters = [
            f"fps={FPS}",
            f"scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=increase",
            f"crop={WIDTH}:{HEIGHT}",
            "setsar=1",
            f"trim=end_frame={frames}",
            "setpts=PTS-STARTPTS",
        ]
        if label:
            filters.append(label)
        if hold > 0:
            filters.append(f"tpad=stop_mode=clone:stop={hold}")
        codec = LOSSLESS_RGB if lossless else (
            "-c:v", "libx264", "-preset", "fast", "-threads", "2", "-crf", "18", "-pix_fmt", "yuv420p",
        )
        return [
            self._exe, "-y", "-threads", "2", "-filter_threads", "1", "-i", str(source), "-an", "-vf", ",".join(filters),
            "-frames:v", str(frames + max(hold, 0)), "-r", str(FPS),
            *codec, str(target),
        ]

    def _mux_command(
        self, work: Path, silent: Path, output: Path, job: AssembleJob, total_frames: int,
        records: list[DrawnText] | None = None,
        *, regions: list[TextMaskRegion] | None = None, hide_text: bool = False,
        dissolves: Sequence[tuple[int, Path]] = (),
    ) -> list[str]:
        records = [] if records is None else records
        total_seconds = f"{total_frames / FPS:.3f}"
        command = [self._exe, "-y", "-threads", "2", "-filter_complex_threads", "1", "-i", str(silent)]
        # The old pictures' last frames come right after the video: input 1.. ; the rest follow.
        stills = len(dissolves)
        mixed = "rgb" if job.text_free_check else "auto"
        graph = [f"[0:v]setpts=N/({FPS}*TB),fps={FPS}[master]"] if job.text_free_check or hide_text else []
        here = "master" if graph else "0:v"
        for number, (first, still) in enumerate(dissolves):
            command += ["-loop", "1", "-framerate", str(FPS), "-i", str(still)]
            at, length = first / FPS, DISSOLVE_FRAMES / FPS
            graph.append(
                f"[{number + 1}:v]format=rgba,fade=t=out:st={at:.4f}:d={length:.4f}:alpha=1"
                f"[still{number}]"
            )
            graph.append(
                f"[{here}][still{number}]overlay=format={mixed}:"
                f"enable='between(t,{at:.4f},{at + length:.4f})'[soft{number}]"
            )
            here = f"soft{number}"
        if hide_text:
            graph.append(f"[{here}]null[vout]")
            return [
                *command, "-filter_complex", ";".join(graph), "-map", "[vout]", "-an",
                *LOSSLESS_RGB, "-t", total_seconds, str(output),
            ]
        for index, cue in enumerate(job.cues):
            path = work / f"subtitle-{index}.png"
            scene = next(
                scene for scene in reversed(job.plan.scenes) if scene.start_ms <= cue.start_ms
            )
            image = _subtitle_image(cue, self._subtitle_font, scene.index, records)
            if regions is not None:
                left = (WIDTH - image.width) // 2
                top = HEIGHT - image.height - 18
                regions.append(TextMaskRegion(
                    cue.start_ms, cue.end_ms, (left, top, left + image.width, top + image.height),
                ))
            image.save(path)
            command += ["-loop", "1", "-i", str(path)]
            source = here if index == 0 else f"sub{index - 1}"
            target = "vout" if index == len(job.cues) - 1 else f"sub{index}"
            rgb = "format=rgb:shortest=1:" if job.text_free_check else ""
            y = "18" if job.captions_top else "H-h-18"
            graph.append(
                f"[{source}][{index + 1 + stills}:v]overlay=x=(W-w)/2:y={y}:{rgb}"
                f"enable='gte(t,{cue.start_ms / 1000:.3f})*lt(t,{cue.end_ms / 1000:.3f})'[{target}]"
            )
        labels: list[str] = []
        for index, chunk in enumerate((*job.chunks, *job.effects)):
            path = work / f"chunk-{index}.wav"
            path.write_bytes(chunk.wav)
            command += ["-i", str(path)]
            label = f"c{index}"
            head = chunk.trim_head_ms / 1000
            length = chunk.duration_ms / 1000
            is_effect = index >= len(job.chunks)
            effect = f"volume=0.40,afade=t=out:st={max(0, length - 0.03):.3f}:d=0.030," if is_effect else ""
            graph.append(
                f"[{index + len(job.cues) + stills + 1}:a]aresample={SAMPLE_RATE},aformat=channel_layouts=mono,"
                f"atrim=start={head:.3f}:duration={length:.3f},asetpts=PTS-STARTPTS,"
                f"{effect}adelay={chunk.start_ms}:all=1[{label}]"
            )
            labels.append(f"[{label}]")
        if job.chunks:
            if job.bed is not None:  # already quiet: mixed with the voices before loudness
                path = work / "bed.wav"
                path.write_bytes(job.bed)
                command += ["-i", str(path)]
                graph.append(
                    f"[{len(job.cues) + len(job.chunks) + len(job.effects) + stills + 1}:a]aresample={SAMPLE_RATE},"
                    "aformat=channel_layouts=mono[bed]"
                )
                labels.append("[bed]")
            graph.append(
                "".join(labels) + f"amix=inputs={len(labels)}:normalize=0:dropout_transition=0,"
                f"loudnorm=I={TARGET_LUFS}:TP=-1.5:LRA=11,apad=whole_dur={total_seconds}[aout]"
            )
            command += ["-filter_complex", ";".join(graph), "-map", "[vout]", "-map", "[aout]"]
        else:
            raise VideoPipelineError("VIDEO_ASSEMBLE_NO_NARRATION")
        codec = LOSSLESS_RGB if job.text_free_check else DELIVERY_VIDEO
        command += [
            *codec,
            "-c:a", "aac", "-b:a", "128k", "-ar", str(SAMPLE_RATE), "-ac", "1",
            "-t", total_seconds, "-movflags", "+faststart", str(output),
        ]
        return command


__all__ = ["FfmpegAssembler", "subprocess_runner"]
