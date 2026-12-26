"""Ports of the Parent video pipeline (FEAT-093). Infrastructure implements them; the orchestrator only calls them.

Scene preparation and rendering are implemented by the composited layers engine; narration and
timeline generation use their respective adapters.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Protocol

from sketch2life.application.video_pipeline.caption_plan import Cue
from sketch2life.application.video_pipeline.timeline_planner import PlannerSubject
from sketch2life.application.video_pipeline.video_plan import ScenePlan, VideoPlan
from sketch2life.domain.drawn_text_check import DrawnText, ExpectedDrawnText, TextMaskRegion
from sketch2life.domain.layer_scene import Beat
from sketch2life.domain.layer_stage import SceneWords
from sketch2life.domain.safety_receipt import PictureDecision


class VideoPipelineError(RuntimeError):
    """A failure with a safe, content-free code."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


class VideoPipelineCancelled(RuntimeError):
    """The adult cancelled the run; the work is discarded."""


@dataclass(frozen=True, slots=True)
class ComposedAsset:
    """One background or prop in the exact form the renderer composes: its kind and SHA-256."""

    kind: str  # "BACKGROUND" | "PROP"
    sha256: str


@dataclass(frozen=True, slots=True)
class AssetVerdict:
    """The G3 decision on one asset: the verdict of the grid that contained it."""

    kind: str
    sha256: str
    verdict: str  # "PASS" | "UNSAFE" | "UNKNOWN"


class AssetSafetyRecorderPort(Protocol):
    def record_assets(self, verdicts: Sequence[AssetVerdict]) -> None:
        """Keep one receipt per asset before the verdict is acted on; raises when it cannot."""

    def asset_history(self, digests: Sequence[str]) -> Mapping[str, PictureDecision]:
        """What this run already decided about these bytes; a digest never seen may be left out."""


@dataclass(frozen=True, slots=True)
class VideoSource:
    """Everything the pipeline reads about a confirmed story (read-only)."""

    run_id: str
    story_sha256: str
    story: Mapping[str, Any]
    topic: str
    age_months: int
    subjects: tuple[PlannerSubject, ...]
    activity: Mapping[str, Any]
    drawing_png: bytes
    drawing_sha256: str
    subject_boxes: Mapping[str, tuple[int, int, int, int]]  # entity id -> 20x20 grid box
    # FEAT-094: {"title", "scenes": [{"title", "narration", "action_en", "setting_en", ...}]} of a learning script.
    learning: Mapping[str, Any] | None = None
    # G4: the confirmed context texts of the revision's input row (the G0 subjects of this video).
    context_texts: tuple[str, ...] = ()
    main_subject_parts: tuple[str, ...] = ()
    confirmed_subject: str | None = None
    # The lesson's own call of its animal or vehicle (16-bit PCM WAV), heard after the line that
    # invites the child to listen; none when the lesson carries no sound.
    call_sound: bytes | None = None


@dataclass(frozen=True, slots=True)
class ScenePrepJob:
    scene: ScenePlan
    drawing_sha256: str
    subject_labels: Mapping[str, str]
    subject_boxes: Mapping[str, tuple[int, int, int, int]]
    main_entity_id: str
    drawing_png: bytes = b""
    staging: Mapping[str, Any] | None = None  # ``sketch2life.story-staging.v1`` for the whole plan
    secondary_ids: tuple[str, ...] = ()
    plate_attempt: int = 0  # above 0: paint the background again with another seed
    # FEAT-101: what the script asks to be painted for this scene, and in which light.
    direction: Mapping[str, Any] | None = None
    light: str = "day"


@dataclass(frozen=True, slots=True)
class PictureRequest:
    """One picture to paint: ``background`` or ``prop``, from checked English words."""

    kind: str
    text: str
    light: str
    seed: int


@dataclass(frozen=True, slots=True)
class PreparedScene:
    keyframe_png: bytes
    background: str  # "AI" | "PAPER" | "SET"
    layers: object | None = None  # what the ``layers`` engine prepared for its own renderer


@dataclass(frozen=True, slots=True)
class SceneRenderJob:
    scene: ScenePlan
    keyframe_png: bytes
    storyboard_sha256: str = ""  # the confirmed story's hash; the renderer falls back to its own default
    scene_count: int = 0
    # FEAT-099: for a learning script, when each sentence is spoken inside the scene and the fact
    # it tells; the age it is told to; and what preparation made for the renderer.
    beats: tuple[Beat, ...] = ()
    age_months: int = 0
    layers: object | None = None
    # FEAT-099 Rev 9: what every scene of the script says; each scene is set from it.
    words: tuple[SceneWords, ...] = ()
    expected_drawn_text: ExpectedDrawnText | None = None
    text_free_check: bool = False


@dataclass(frozen=True, slots=True)
class SceneClip:
    scene_index: int
    video: bytes
    frames: int
    # FEAT-101: already at the video's size, rate and format, so the assembler may join it as it is.
    final: bool = False
    drawn_text: tuple[DrawnText, ...] | None = None
    dropped_labels: int = 0
    text_free_video: bytes | None = None
    text_mask_regions: tuple[TextMaskRegion, ...] | None = None


@dataclass(frozen=True, slots=True)
class PlacedChunk:
    """One synthesised clause on the master clock; the assembler trims the silent edges."""

    start_ms: int
    wav: bytes
    trim_head_ms: int
    trim_tail_ms: int
    duration_ms: int  # playback duration after trimming and pacing


@dataclass(frozen=True, slots=True)
class AssembleJob:
    plan: VideoPlan
    clips: Sequence[SceneClip]
    chunks: Sequence[PlacedChunk]
    cues: Sequence[Cue]
    part_labels: Mapping[int, str] = field(default_factory=dict)  # scene index -> name of the part it teaches
    expected_drawn_text: ExpectedDrawnText | None = None
    text_free_check: bool = False
    bed: bytes | None = None  # a quiet WAV mixed under the narration, as long as the video
    captions_top: bool = False  # the captions at the top: the ground of the picture stays clear
    effects: Sequence[PlacedChunk] = ()  # scene-scoped library sounds mixed under speech


@dataclass(frozen=True, slots=True)
class AssembledVideo:
    video: bytes
    drawn_text: tuple[DrawnText, ...] | None
    dropped_labels: int = 0
    text_free_video: bytes | None = None
    text_mask_regions: tuple[TextMaskRegion, ...] | None = None
    published_master: bytes | None = None


@dataclass(frozen=True, slots=True)
class ValidationReport:
    technical_ok: bool = True
    consistency_ok: bool = True
    safety_ok: bool = True
    finding_codes: tuple[str, ...] = ()
    failure_code: str | None = None


class ScenePreparationPort(Protocol):
    def prepare(self, job: ScenePrepJob) -> PreparedScene: ...


class SceneRenderPort(Protocol):
    def render(self, job: SceneRenderJob) -> SceneClip: ...



class PicturePainterPort(Protocol):
    def paint(self, requests: Sequence[PictureRequest]) -> list[bytes]:
        """A PNG per request, in order; raises ``VideoPipelineError`` when it cannot paint."""

    def paint_ahead(self, requests: Sequence[PictureRequest]) -> None:
        """Ask for pictures that will be wanted soon; nothing is waited for or reported."""


class PictureCheckPort(Protocol):
    def check_picture(self, picture_png: bytes, kind: str, asked: str) -> tuple[str, ...]:
        """Problem codes seen in one painted picture; raises ``VideoPipelineError`` when it cannot
        look."""


class PropCutterPort(Protocol):
    def cut_things(self, items: Sequence[tuple[bytes, str]]) -> list[Any]:
        """For each ``(picture, name)`` the thing's mask (mode ``L``, the picture's size) or
        ``None``; raises ``VideoPipelineError`` when it cannot cut."""


class SceneCheckPort(Protocol):
    def check(self, clip: SceneClip, keyframe_png: bytes) -> tuple[str, ...]:
        """Problem codes seen in one rendered scene; raises ``VideoPipelineError`` when it cannot look."""

    def check_keyframe(self, drawing_png: bytes, keyframe_png: bytes) -> tuple[str, ...]:
        """Problem codes seen in one composed first frame, before it is rendered."""


class NarrationPort(Protocol):
    def synthesize(self, spoken_text: str) -> bytes:
        """A 16-bit PCM WAV of one clause."""


class VoiceTempoPort(Protocol):
    def stretch(self, wav: bytes, tempo: float) -> bytes:
        """The same clause spoken at ``tempo`` (pitch kept), as a 16-bit PCM WAV of the same format;
        raises ``VideoPipelineError`` when it cannot."""


class AssemblerPort(Protocol):
    def assemble(self, job: AssembleJob) -> bytes:
        """The final MP4 (video, narration track, faststart)."""


class VideoValidatorPort(Protocol):
    def validate(self, video: bytes, plan: VideoPlan) -> ValidationReport: ...


@dataclass(frozen=True, slots=True)
class PipelineResult:
    video: bytes
    captions_vtt: str
    cues: tuple[Cue, ...]
    plan: VideoPlan
    report: ValidationReport
    backgrounds: Mapping[int, str]
    # FEAT-094: scene index -> problem codes seen by the visual check (empty when it is off or found nothing).
    findings: Mapping[int, tuple[str, ...]] = field(default_factory=dict)
    # G4: what was fed to the assembler, and every background and prop in its composed form.
    assembly: AssembleJob | None = None
    composed: tuple[ComposedAsset, ...] | None = None
    motion_family: str | None = None  # how the renderer moves the subject
    voice_tempo: float = 1.0  # the tempo the narration was rendered at
    drawn_text: tuple[DrawnText, ...] | None = None
    expected_drawn_text: ExpectedDrawnText | None = None
    dropped_labels: int = 0
    text_free_video: bytes | None = None
    text_mask_regions: tuple[TextMaskRegion, ...] | None = None
    published_master: bytes | None = None


__all__ = [
    "AssetSafetyRecorderPort",
    "AssetVerdict",
    "ComposedAsset",
    "AssembleJob",
    "AssemblerPort",
    "NarrationPort",
    "PictureCheckPort",
    "PicturePainterPort",
    "PictureRequest",
    "PipelineResult",
    "PlacedChunk",
    "PreparedScene",
    "PropCutterPort",
    "SceneCheckPort",
    "SceneClip",
    "ScenePrepJob",
    "ScenePreparationPort",
    "SceneRenderJob",
    "SceneRenderPort",
    "ValidationReport",
    "VideoPipelineCancelled",
    "VideoPipelineError",
    "VideoSource",
    "VideoValidatorPort",
    "VoiceTempoPort",
]
