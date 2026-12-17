"""Drawing guides shared with parents (FEAT-113, amendment 16).

A parent sees two kinds of extra guide beside the system guides: a teacher's guide of a built-in subject that an admin approved for
parents, and a new subject (made from a picture) that an admin approved for the whole platform. Everything here is read only.
"""

from __future__ import annotations

from typing import Annotated, Any
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Path as PathParam

from sketch2life.infrastructure.svg import guide_authoring as authoring
from sketch2life.infrastructure.svg import guide_customization_store as store
from sketch2life.infrastructure.svg import guide_subject_store as subjects
from sketch2life.infrastructure.svg import new_subject_guide
from sketch2life.infrastructure.svg.guide_pack_library import build_learning
from sketch2life.infrastructure.svg.parent_guide import build_parent_svg_guide
from sketch2life.interfaces.http.be1_runtime import get_verified_adult

router = APIRouter(prefix="/api/parent/v1/guide-library", tags=["Parent guide library v1"])
_NOT_FOUND = HTTPException(status_code=404, detail={"code": "GUIDE_LIBRARY_ITEM_NOT_FOUND"})


def _items() -> list[dict[str, Any]]:
    try:
        shared = [{"kind": "guide", "id": g["guide_id"], "subject_id": g["subject_id"], "name_vi": g["name"], "step_count": len(g.get("steps", []))}
                  for g in authoring.parent_guides()]
        made = [{"kind": "subject", "id": s["subject_id"], "subject_id": s["subject_id"], "name_vi": s["name_vi"], "step_count": len(s["strokes"])}
                for s in subjects.list_subjects() if s["status"] == "APPROVED" and s["scope"] == "PLATFORM"]
    except store.CustomStoreError:
        return []
    return shared + made


@router.get("", summary="Guides teachers and admins shared with parents")
def parent_library(_principal=Depends(get_verified_adult)) -> dict[str, Any]:
    return {"items": _items()}


@router.get("/{kind}/{item_id}", summary="One shared guide, in the same shape as a drawing guide draft")
def parent_library_item(
    kind: Annotated[str, PathParam(pattern=r"^(guide|subject)$")],
    item_id: Annotated[str, PathParam(pattern=r"^[A-Za-z0-9_]{3,40}$")],
    _principal=Depends(get_verified_adult),
) -> dict[str, Any]:
    request_id = str(uuid4())
    try:
        if kind == "subject":
            found = subjects.load_subject(item_id)
            if found is None or found["status"] != "APPROVED" or found["scope"] != "PLATFORM":
                raise _NOT_FOUND
            return new_subject_guide.build(found, topic=found["name_vi"], intended_subject=found["name_vi"], request_id=request_id)
        guide = store.load_guide(item_id)
        if guide is None or not guide.get("for_parents") or guide.get("status") != "APPROVED":
            raise _NOT_FOUND
    except (subjects.SubjectError, store.CustomStoreError):
        raise _NOT_FOUND from None
    draft = build_parent_svg_guide(topic=guide["subject_id"], intended_subject=guide["subject_id"], request_id=request_id)
    if draft is None:
        raise _NOT_FOUND
    draft["learning"] = build_learning(guide["subject_id"], guide)  # this teacher's words, photos and voice over the built-in guide
    return draft
