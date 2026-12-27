"""What a drawing guide teaches beside its strokes (FEAT-113, contract guide-learning v1).

An optional block on the guide response: a short word for each step, the part to circle, the
knowledge to show and the clips to read aloud. Older app builds ignore it.
"""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

SCHEMA_VERSION = "sketch2life.guide-learning.v1"
Text = Annotated[str, StringConstraints(min_length=1, max_length=240)]
Clip_id = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class GuideClipV1(_Strict):
    """Words to read aloud; ``clip_id`` names the recorded audio for them."""

    clip_id: Clip_id
    text: Annotated[str, StringConstraints(min_length=1, max_length=320)]
    clauses: list[Annotated[str, StringConstraints(min_length=1, max_length=100)]] = Field(
        min_length=1, max_length=3
    )


class GuideRegionV1(_Strict):
    """A rectangle on the 0 to 100 drawing grid."""

    x: float = Field(ge=0, le=100)
    y: float = Field(ge=0, le=100)
    w: float = Field(gt=0, le=100)
    h: float = Field(gt=0, le=100)


class GuideStepKnowledgeV1(_Strict):
    core_vi: Annotated[str, StringConstraints(min_length=1, max_length=120)]
    more_vi: Annotated[str, StringConstraints(min_length=1, max_length=220)]
    challenge_vi: Annotated[str, StringConstraints(min_length=1, max_length=160)]
    # What the child is told after the challenge, so the question is never left hanging.
    answer_vi: Annotated[str, StringConstraints(max_length=160)] = ""
    # "Con có biết không": up to four short facts, each about something the child can look for.
    facts_vi: list[Annotated[str, StringConstraints(min_length=1, max_length=170)]] = Field(
        default_factory=list, max_length=4
    )


class GuideStepVoiceV1(_Strict):
    core: GuideClipV1
    more: GuideClipV1
    challenge: GuideClipV1 | None = None
    answer: GuideClipV1 | None = None


Unit = Annotated[float, Field(ge=0, le=1)]


class GuidePhotoBoxV1(_Strict):
    """A rectangle on the photo, as fractions (0 to 1) of its width and height."""

    x: Unit
    y: Unit
    w: float = Field(gt=0, le=1)
    h: float = Field(gt=0, le=1)


class GuidePhotoMarkV1(GuidePhotoBoxV1):
    """A circle round one part in the photo, with a word and a short explanation."""

    label: Annotated[str, StringConstraints(min_length=1, max_length=40)]
    # Marks that share a label (the two ears) explain once: the first one carries the note.
    note: Annotated[str, StringConstraints(max_length=140)] = ""
    # The colour of the ring; ``None`` takes the colour of its place in the order (see ``domain.guide_ring``).
    color: Literal["red", "blue", "green", "purple", "orange", "pink"] | None = None


class GuidePhotoV1(_Strict):
    """The picture of a step: a 2D illustration made from the drawing recipe, or a photo a teacher uploaded.

    Author, licence and source are empty for both of those: the illustration is original art and a teacher's photo is
    theirs. They stay in the contract for older packs that credit a Commons photo.
    """

    photo_id: Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]{0,40}$")]
    title: Annotated[str, StringConstraints(max_length=200)] = ""
    author: Annotated[str, StringConstraints(max_length=160)] = ""
    license: Annotated[str, StringConstraints(max_length=60)] = ""
    license_url: Annotated[str, StringConstraints(max_length=300)] = ""
    source_url: Annotated[str, StringConstraints(max_length=300)] = ""
    origin: Literal["illustration", "teacher", "commons"] = "commons"
    aspect: float | None = Field(default=None, gt=0.2, lt=5)  # width over height
    focus: GuidePhotoBoxV1 | None = None  # the part to zoom into first
    marks: list[GuidePhotoMarkV1] = Field(default_factory=list, max_length=8)


class GuideVideoV1(_Strict):
    """A short silent clip of the subject doing something, with the credit its licence asks for."""

    video_id: Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]{0,40}$")]
    label_vi: Annotated[str, StringConstraints(min_length=1, max_length=30)]
    title: Annotated[str, StringConstraints(min_length=1, max_length=200)]
    author: Annotated[str, StringConstraints(min_length=1, max_length=160)]
    license: Annotated[str, StringConstraints(min_length=1, max_length=60)]
    license_url: Annotated[str, StringConstraints(max_length=300)]
    source_url: Annotated[str, StringConstraints(min_length=1, max_length=300)]
    aspect: float = Field(gt=0.2, lt=5)  # width over height
    seconds: float = Field(gt=0, le=15)


class GuideEmbedV1(_Strict):
    """A teacher's linked video (YouTube or Vimeo), played in a sandboxed player with related videos off."""

    provider: Literal["youtube", "vimeo"]
    video_ref: Annotated[str, StringConstraints(min_length=6, max_length=16)]
    label_vi: Annotated[str, StringConstraints(min_length=1, max_length=30)]
    start: int = Field(ge=0, le=36000)
    end: int = Field(gt=0, le=36015)
    embed_url: Annotated[str, StringConstraints(pattern=r"^https://", max_length=300)]


class GuideTourStopV1(_Strict):
    """One circled part the voice explains on its own, after the step's main clip."""

    label: Annotated[str, StringConstraints(min_length=1, max_length=40)]
    clip: GuideClipV1


class GuideLearningStepV1(_Strict):
    step_index: int = Field(ge=1, le=8)
    term_vi: Annotated[str, StringConstraints(min_length=1, max_length=60)]
    callout_vi: Annotated[str, StringConstraints(min_length=1, max_length=60)]
    region: GuideRegionV1
    knowledge: GuideStepKnowledgeV1
    voice: GuideStepVoiceV1
    # The picture the rings are on: the whole drawing the child is copying, with this step's part circled (amendment 10).
    # A guide of an older build, or a teacher's own picture with rings, has its single picture here instead.
    photo: GuidePhotoV1 | None = None
    # A close-up of this very part, with no ring: shown large, with the whole drawing small beside it. Older app builds ignore it.
    closeup: GuidePhotoV1 | None = None
    # Short silent clips of what this part does, shown once the voice has finished.
    videos: list[GuideVideoV1] = Field(default_factory=list, max_length=3)
    # Videos a teacher linked; absent in the built-in guides. Older app builds ignore the field.
    embeds: list[GuideEmbedV1] = Field(default_factory=list, max_length=3)
    # Every circled part in turn, each with its own spoken explanation; empty when the step has one part.
    tour: list[GuideTourStopV1] = Field(default_factory=list, max_length=8)


class GuideLearningOverviewV1(_Strict):
    what_vi: Text
    group_vi: Text
    daily_life_vi: Text
    safety_vi: Text
    try_at_home_vi: Text
    intro: GuideClipV1


class GuideLearningClosingV1(_Strict):
    ask_find_vi: Text
    ask_recall_vi: Text
    riddle_vi: Text
    recap_vi: Text
    say: GuideClipV1


class GuideLearningV1(_Strict):
    schema_version: Literal["sketch2life.guide-learning.v1"] = SCHEMA_VERSION
    subject_id: Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]{0,40}$")]
    topic_id: Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9-]{1,47}$")]
    # DRAFT until a qualified reviewer approves the pack; the app may say so.
    review_status: Literal["DRAFT", "APPROVED"]
    voice_id: Annotated[str, StringConstraints(min_length=1, max_length=80)]
    overview: GuideLearningOverviewV1
    steps: list[GuideLearningStepV1] = Field(min_length=4, max_length=8)
    closing: GuideLearningClosingV1
    photo: GuidePhotoV1 | None = None


__all__ = ["SCHEMA_VERSION", "GuideLearningV1"]
