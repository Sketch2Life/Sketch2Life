"""Parent learning path endpoint."""

from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from sketch2life.application.ports.identity import VerifiedPrincipal
from sketch2life.application.services.parent_learning_path import build_path
from sketch2life.contracts.schemas.svg_engine import SvgTopicStrokeGuideSourceDraftResponseV1
from sketch2life.infrastructure.lesson_library.learning_path_repository import find_published
from sketch2life.infrastructure.lesson_library.lesson_packs import load_packs
from sketch2life.infrastructure.svg.parent_guide import build_parent_svg_guide
from sketch2life.interfaces.http.be1_runtime import get_db, get_verified_adult
from sketch2life.interfaces.http.routers.parent_topic_suggestions import _require_parent
from sketch2life.resources.learning_path_vi_v1 import TOPICS


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class PathLesson(StrictModel):
    pack_key: str
    order: int
    title_vi: str
    subject_id: str
    topic_vi: str | None
    drawing_subject: str | None
    lesson_id: str | None
    version_id: str | None
    available: bool


class PathTopic(StrictModel):
    topic_key: str
    title_vi: str
    lessons: list[PathLesson]


class ParentLearningPathV1(StrictModel):
    revision: str
    topics: list[PathTopic]


router = APIRouter(prefix="/api/parent/v1", tags=["Parent learning path v1"])
PACKS = Path(__file__).resolve().parents[3] / "resources" / "lesson_packs"


@router.get("/learning-path", response_model=ParentLearningPathV1)
def get_learning_path(
    db: Annotated[Session, Depends(get_db)],
    principal: Annotated[VerifiedPrincipal, Depends(get_verified_adult)],
) -> ParentLearningPathV1:
    _require_parent(db, principal)
    return ParentLearningPathV1.model_validate(
        build_path(load_packs(PACKS), lambda digest: find_published(db, digest))
    )


@router.get(
    "/learning-path/{pack_key}/guide",
    response_model=SvgTopicStrokeGuideSourceDraftResponseV1,
    responses={403: {"description": "Parent required"}, 404: {"description": "Guide not found"}},
)
def get_learning_path_guide(
    pack_key: str,
    db: Annotated[Session, Depends(get_db)],
    principal: Annotated[VerifiedPrincipal, Depends(get_verified_adult)],
) -> dict[str, object]:
    _require_parent(db, principal)
    for _, topic, entries in TOPICS:
        for subject, title in entries:
            if pack_key == f"rv3.{subject}":
                # The older path key keeps its public spelling, while the guide gallery uses police.
                guide_subject = "police" if subject == "police_officer" else subject
                guide = build_parent_svg_guide(
                    topic=topic, intended_subject=title, subject_id=guide_subject
                )
                if guide is not None:
                    return guide
    raise HTTPException(404, detail={"code": "LEARNING_PATH_GUIDE_NOT_FOUND"})
