"""Strict versioned HTTP contracts for Teacher lesson presentations."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

from sketch2life.contracts.schemas.svg_engine import SvgDocumentV1

Sha256Hex = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
SlideRef = Annotated[str, Field(min_length=1, max_length=36, pattern=r"^[A-Za-z0-9-]+$")]
DraftRef = Annotated[str, Field(min_length=1, max_length=36, pattern=r"^[A-Za-z0-9-]+$")]
CatalogRef = Annotated[str, Field(min_length=1, max_length=128, pattern=r"^[A-Za-z0-9._:-]+$")]
UploadRef = Annotated[str, Field(min_length=5, max_length=64, pattern=r"^upl_[A-Za-z0-9._:-]+$")]


class StrictPresentationModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class CreatePresentationRequestV1(StrictPresentationModel):
    seed: Literal["PLAN_ACTIVITIES", "BLANK"] = "PLAN_ACTIVITIES"



SlideLayout = Literal[
    "TEXT", "TITLE", "PHOTO_TEXT", "OBSERVE", "DRAW_STEPS", "CLIP", "QUESTIONS", "VOCAB", "SAFETY", "FREE"
]
Unit = Annotated[float, Field(ge=0, le=1)]
GridNumber = Annotated[float, Field(ge=-1000, le=1000)]
ShortText = Annotated[str, Field(max_length=300)]
MediaId = Annotated[str, Field(min_length=1, max_length=80, pattern=r"^[A-Za-z0-9._:-]+$")]


class TextBlockV1(StrictPresentationModel):
    type: Literal["TEXT"]
    text: Annotated[str, Field(max_length=1200)]


class BulletsBlockV1(StrictPresentationModel):
    type: Literal["BULLETS"]
    items: list[ShortText] = Field(max_length=12)


class PhotoMarkV1(StrictPresentationModel):
    x: Unit
    y: Unit
    w: float = Field(gt=0, le=1)
    h: float = Field(gt=0, le=1)
    label: Annotated[str, Field(max_length=40)]
    note: Annotated[str, Field(max_length=200)] = ""
    color: Literal["red", "blue", "green", "purple", "orange", "pink"] | None = None


class PhotoBlockV1(StrictPresentationModel):
    type: Literal["PHOTO"]
    photo_id: MediaId
    aspect: float = Field(default=1.0, gt=0, le=10)
    marks: list[PhotoMarkV1] = Field(default_factory=list, max_length=12)
    caption: Annotated[str, Field(max_length=200)] = ""
    credit: Annotated[str, Field(max_length=300)] = ""


class ClipBlockV1(StrictPresentationModel):
    type: Literal["CLIP"]
    video_id: MediaId
    label: Annotated[str, Field(max_length=120)] = ""
    credit: Annotated[str, Field(max_length=300)] = ""


class DrawStepV1(StrictPresentationModel):
    text: Annotated[str, Field(max_length=300)]
    strokes: list[Annotated[list[Annotated[list[GridNumber], Field(min_length=2, max_length=2)]], Field(min_length=2, max_length=120)]] = Field(max_length=24)


class DrawStepsBlockV1(StrictPresentationModel):
    type: Literal["DRAW_STEPS"]
    steps: list[DrawStepV1] = Field(min_length=1, max_length=12)


class QuestionItemV1(StrictPresentationModel):
    text: ShortText
    answer: ShortText = ""


class QuestionsBlockV1(StrictPresentationModel):
    type: Literal["QUESTIONS"]
    items: list[QuestionItemV1] = Field(max_length=8)


class VocabItemV1(StrictPresentationModel):
    term: Annotated[str, Field(max_length=60)]
    plain: ShortText


class VocabBlockV1(StrictPresentationModel):
    type: Literal["VOCAB"]
    items: list[VocabItemV1] = Field(max_length=12)


class SafetyBlockV1(StrictPresentationModel):
    type: Literal["SAFETY"]
    items: list[ShortText] = Field(max_length=8)


HexColor = Annotated[str, Field(pattern=r"^#[0-9A-Fa-f]{6}$")]
FillColor = Annotated[str, Field(pattern=r"^(#[0-9A-Fa-f]{6}|none)$")]
CanvasCoord = Annotated[float, Field(ge=-1280, le=2560)]
CanvasSize = Annotated[float, Field(gt=0, le=2560)]
CanvasRotation = Annotated[float, Field(ge=-360, le=360)]
MAX_CANVAS_ELEMENTS = 60
# FEAT-121: every option below is optional; absent and null both mean "not set".
CanvasFontFamily = Literal[
    "BE_VIETNAM_PRO", "ROBOTO", "OPEN_SANS", "MONTSERRAT", "NUNITO", "LEXEND", "QUICKSAND",
    "COMFORTAA", "BALOO_2", "LORA", "MERRIWEATHER", "PLAYFAIR_DISPLAY", "NOTO_SERIF",
    "PATRICK_HAND", "MALI", "ITIM", "DANCING_SCRIPT", "PACIFICO",
]
CropSide = Annotated[float, Field(ge=0.05, le=1)]


class CanvasCropV1(StrictPresentationModel):
    """The part of a picture that shows, as fractions of the whole picture."""

    x: Unit
    y: Unit
    w: CropSide
    h: CropSide

    @model_validator(mode="after")
    def inside_the_picture(self) -> CanvasCropV1:
        # Fractions such as 0.7 + 0.3 are not exact, hence the small allowance.
        if self.x + self.w > 1 + 1e-9 or self.y + self.h > 1 + 1e-9:
            raise ValueError("crop must stay inside the picture")
        return self


class CanvasElementBaseV1(StrictPresentationModel):
    id: SlideRef
    x: CanvasCoord
    y: CanvasCoord
    w: CanvasSize
    h: CanvasSize
    rotation: CanvasRotation = 0
    opacity: Unit | None = None


class CanvasTextV1(CanvasElementBaseV1):
    type: Literal["TEXT"]
    text: Annotated[str, Field(max_length=600)]
    font: Literal["SANS", "ROUNDED", "SERIF"] = "SANS"
    font_size: float = Field(default=32, ge=8, le=200)
    bold: bool = False
    italic: bool = False
    align: Literal["left", "center", "right"] = "left"
    color: HexColor = "#000000"
    # `font` stays the fallback an older client draws; this names the exact face.
    font_family: CanvasFontFamily | None = None
    underline: bool | None = None
    strike: bool | None = None
    uppercase: bool | None = None
    letter_spacing: Annotated[float, Field(ge=-5, le=50)] | None = None
    line_height: Annotated[float, Field(ge=0.8, le=3)] | None = None
    effect: Literal["SHADOW", "HIGHLIGHT"] | None = None
    effect_color: HexColor | None = None


class CanvasShapeV1(CanvasElementBaseV1):
    type: Literal["SHAPE"]
    shape: Literal["RECT", "ELLIPSE", "TRIANGLE", "STAR", "LINE", "ARROW"]
    fill: FillColor = "#CCCCCC"
    stroke: FillColor = "none"
    stroke_width: float = Field(default=0, ge=0, le=24)
    radius: float = Field(default=0, ge=0, le=200)


class CanvasImageV1(CanvasElementBaseV1):
    type: Literal["IMAGE"]
    asset_ref: UploadRef | None = None
    photo_id: MediaId | None = None
    alt_text: Annotated[str, Field(max_length=300)] = ""
    crop: CanvasCropV1 | None = None
    flip_x: bool | None = None
    flip_y: bool | None = None
    radius: Annotated[float, Field(ge=0, le=200)] | None = None
    stroke: FillColor | None = None
    stroke_width: Annotated[float, Field(ge=0, le=24)] | None = None

    @model_validator(mode="after")
    def exactly_one_source(self) -> CanvasImageV1:
        if (self.asset_ref is None) == (self.photo_id is None):
            raise ValueError("exactly one of asset_ref or photo_id is required")
        return self


class CanvasVideoV1(CanvasElementBaseV1):
    type: Literal["VIDEO"]
    # Normalised to the privacy-friendly embed URL by the domain rules.
    url: Annotated[str, Field(min_length=1, max_length=2048)] | None = None
    asset_ref: UploadRef | None = None

    @model_validator(mode="after")
    def exactly_one_video_source(self) -> CanvasVideoV1:
        if (self.url is None) == (self.asset_ref is None):
            raise ValueError("exactly one video source is required")
        return self


class CanvasWidgetV1(CanvasElementBaseV1):
    type: Literal["WIDGET"]
    block: Annotated[
        DrawStepsBlockV1 | QuestionsBlockV1 | VocabBlockV1 | ClipBlockV1 | PhotoBlockV1,
        Field(discriminator="type"),
    ]


CanvasElementV1 = Annotated[
    CanvasTextV1 | CanvasShapeV1 | CanvasImageV1 | CanvasVideoV1 | CanvasWidgetV1,
    Field(discriminator="type"),
]


class CanvasBlockV1(StrictPresentationModel):
    type: Literal["CANVAS"]
    background: HexColor = "#FFFFFF"
    elements: list[CanvasElementV1] = Field(default_factory=list, max_length=MAX_CANVAS_ELEMENTS)


SlideBlockV1 = Annotated[
    TextBlockV1
    | BulletsBlockV1
    | PhotoBlockV1
    | ClipBlockV1
    | DrawStepsBlockV1
    | QuestionsBlockV1
    | VocabBlockV1
    | SafetyBlockV1
    | CanvasBlockV1,
    Field(discriminator="type"),
]
SlideBlocks = Annotated[list[SlideBlockV1], Field(max_length=8)]
SlideNotes = Annotated[str, Field(max_length=1000)]


class UpdateSlideOperationV1(StrictPresentationModel):
    op: Literal["UPDATE_SLIDE"]
    slide_id: SlideRef
    title: Annotated[str, Field(max_length=200)] | None = None
    body_text: Annotated[str, Field(max_length=2000)] | None = None

    @model_validator(mode="after")
    def needs_a_field(self) -> UpdateSlideOperationV1:
        if self.title is None and self.body_text is None:
            raise ValueError("at least one slide field is required")
        return self


class AddSlideOperationV1(StrictPresentationModel):
    op: Literal["ADD_SLIDE"]
    after_slide_id: SlideRef | None
    title: Annotated[str, Field(max_length=200)]
    body_text: Annotated[str, Field(max_length=2000)]
    layout: SlideLayout | None = None
    blocks: SlideBlocks | None = None
    notes: SlideNotes | None = None


class SetSlideContentOperationV1(StrictPresentationModel):
    op: Literal["SET_SLIDE_CONTENT"]
    slide_id: SlideRef
    layout: SlideLayout
    blocks: SlideBlocks
    notes: SlideNotes = ""


class DeleteSlideOperationV1(StrictPresentationModel):
    op: Literal["DELETE_SLIDE"]
    slide_id: SlideRef


class MoveSlideOperationV1(StrictPresentationModel):
    op: Literal["MOVE_SLIDE"]
    slide_id: SlideRef
    to_position: int = Field(ge=1, le=100)


class ImageSlideMediaInputV1(StrictPresentationModel):
    kind: Literal["IMAGE"]
    asset_ref: UploadRef
    alt_text: Annotated[str, Field(max_length=300)] = ""


class CatalogSvgSlideMediaInputV1(StrictPresentationModel):
    kind: Literal["SVG_CATALOG"]
    catalog_entry_id: CatalogRef
    alt_text: Annotated[str, Field(max_length=300)] = ""


class AiSvgSlideMediaInputV1(StrictPresentationModel):
    kind: Literal["SVG_AI"]
    svg_draft_id: DraftRef
    alt_text: Annotated[str, Field(max_length=300)] = ""


class VideoSlideMediaInputV1(StrictPresentationModel):
    kind: Literal["VIDEO_EMBED"]
    url: Annotated[str, Field(min_length=1, max_length=2048)]


SlideMediaInputV1 = Annotated[
    ImageSlideMediaInputV1
    | CatalogSvgSlideMediaInputV1
    | AiSvgSlideMediaInputV1
    | VideoSlideMediaInputV1,
    Field(discriminator="kind"),
]


class SetMediaOperationV1(StrictPresentationModel):
    op: Literal["SET_MEDIA"]
    slide_id: SlideRef
    placement: Literal["FULL", "LEFT", "RIGHT"]
    media: SlideMediaInputV1


class ClearMediaOperationV1(StrictPresentationModel):
    op: Literal["CLEAR_MEDIA"]
    slide_id: SlideRef


PresentationOperationV1 = Annotated[
    UpdateSlideOperationV1
    | AddSlideOperationV1
    | DeleteSlideOperationV1
    | MoveSlideOperationV1
    | SetMediaOperationV1
    | ClearMediaOperationV1
    | SetSlideContentOperationV1,
    Field(discriminator="op"),
]


class CreatePresentationRevisionRequestV1(StrictPresentationModel):
    repin_to_current_plan: bool = False
    operations: list[PresentationOperationV1] = Field(min_length=1, max_length=50)


class CreatePresentationSvgDraftRequestV1(StrictPresentationModel):
    plan_activity_id: Annotated[str, Field(min_length=1, max_length=36)]
    subject_text: Annotated[str, Field(min_length=1, max_length=80)]


class DecidePresentationSvgDraftRequestV1(StrictPresentationModel):
    decision: Literal["ACCEPT", "DISCARD"]


class ImageSlideMediaV1(StrictPresentationModel):
    kind: Literal["IMAGE"]
    asset_ref: UploadRef
    alt_text: str
    media_type: Literal["image/jpeg", "image/png", "image/webp"]
    width: int = Field(ge=1)
    height: int = Field(ge=1)
    placement: Literal["FULL", "LEFT", "RIGHT"]


class CatalogSvgSlideMediaV1(StrictPresentationModel):
    kind: Literal["SVG_CATALOG"]
    catalog_entry_id: CatalogRef
    alt_text: str
    canonical_sha256: Sha256Hex
    placement: Literal["FULL", "LEFT", "RIGHT"]


class AiSvgSlideMediaV1(StrictPresentationModel):
    kind: Literal["SVG_AI"]
    svg_draft_id: DraftRef
    alt_text: str
    canonical_sha256: Sha256Hex
    placement: Literal["FULL", "LEFT", "RIGHT"]


class VideoSlideMediaV1(StrictPresentationModel):
    kind: Literal["VIDEO_EMBED"]
    provider: Literal["YOUTUBE", "VIMEO"]
    video_id: str
    embed_url: str
    placement: Literal["FULL", "LEFT", "RIGHT"]


SlideMediaV1 = Annotated[
    ImageSlideMediaV1 | CatalogSvgSlideMediaV1 | AiSvgSlideMediaV1 | VideoSlideMediaV1,
    Field(discriminator="kind"),
]


class PresentationSlideV1(StrictPresentationModel):
    slide_id: SlideRef
    position: int = Field(ge=1, le=100)
    title: Annotated[str, Field(max_length=200)]
    body_text: Annotated[str, Field(max_length=2000)]
    media: SlideMediaV1 | None
    media_state: Literal["CURRENT", "STALE"] | None
    layout: SlideLayout = "TEXT"
    blocks: SlideBlocks = Field(default_factory=list)
    notes: SlideNotes = ""


class LessonPresentationRevisionV1(StrictPresentationModel):
    contract: Literal["LessonPresentationRevisionV1"] = "LessonPresentationRevisionV1"
    revision_no: int = Field(ge=1)
    base_revision_no: int | None = Field(default=None, ge=1)
    state: Literal["DRAFT", "READY", "SUPERSEDED"]
    aspect_ratio: Literal["16:9"] = "16:9"
    source_state: Literal["CURRENT", "STALE"]
    stale_reasons: list[Literal["PLAN_REVISION_CHANGED", "MEDIA_SOURCE_CHANGED"]]
    plan_revision_no: int = Field(ge=1)
    plan_content_hash: Sha256Hex
    content_hash: Sha256Hex
    slides: list[PresentationSlideV1] = Field(min_length=1, max_length=100)
    created_at: AwareDatetime
    readied_at: AwareDatetime | None


class LessonPresentationV1(StrictPresentationModel):
    contract: Literal["LessonPresentationV1"] = "LessonPresentationV1"
    presentation_id: Annotated[str, Field(min_length=1, max_length=36)]
    occurrence_id: Annotated[str, Field(min_length=1, max_length=36)]
    revision: int = Field(ge=1)
    head_revision_no: int = Field(ge=1)
    ready_revision_no: int | None = Field(default=None, ge=1)
    source_state: Literal["CURRENT", "STALE"]
    stale_reasons: list[Literal["PLAN_REVISION_CHANGED", "MEDIA_SOURCE_CHANGED"]]
    presentable: bool
    head: LessonPresentationRevisionV1


class PresentationSvgGeneratorV1(StrictPresentationModel):
    name: Annotated[str, Field(min_length=1, max_length=64)]
    version: Annotated[str, Field(min_length=1, max_length=128)]


class PresentationSvgDraftV1(StrictPresentationModel):
    contract: Literal["PresentationSvgDraftV1"] = "PresentationSvgDraftV1"
    svg_draft_id: Annotated[str, Field(min_length=1, max_length=36)]
    state: Literal["PENDING_REVIEW", "ACCEPTED", "DISCARDED"]
    revision: int = Field(ge=1)
    document: SvgDocumentV1
    preview_svg: str
    canonical_sha256: Sha256Hex
    generator: PresentationSvgGeneratorV1
    license_id: Annotated[str, Field(min_length=1, max_length=120)]
    created_at: AwareDatetime
    decided_at: AwareDatetime | None


__all__ = [
    "CanvasBlockV1",
    "CanvasElementV1",
    "CanvasImageV1",
    "CanvasShapeV1",
    "CanvasTextV1",
    "CanvasVideoV1",
    "CanvasWidgetV1",
    "AddSlideOperationV1",
    "AiSvgSlideMediaInputV1",
    "AiSvgSlideMediaV1",
    "CatalogSvgSlideMediaInputV1",
    "CatalogSvgSlideMediaV1",
    "ClearMediaOperationV1",
    "CreatePresentationRequestV1",
    "CreatePresentationRevisionRequestV1",
    "CreatePresentationSvgDraftRequestV1",
    "DecidePresentationSvgDraftRequestV1",
    "DeleteSlideOperationV1",
    "ImageSlideMediaInputV1",
    "ImageSlideMediaV1",
    "LessonPresentationRevisionV1",
    "LessonPresentationV1",
    "MoveSlideOperationV1",
    "PresentationOperationV1",
    "PresentationSlideV1",
    "PresentationSvgDraftV1",
    "SetMediaOperationV1",
    "SetSlideContentOperationV1",
    "SlideBlockV1",
    "SlideMediaInputV1",
    "SlideMediaV1",
    "UpdateSlideOperationV1",
    "VideoSlideMediaInputV1",
    "VideoSlideMediaV1",
]
