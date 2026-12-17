"""Authoring of the drawing guides (FEAT-113, amendments 2 and 3).

Teachers make their own guides (from nothing, or saved as a copy of the system guide) and send them for review. A platform admin
writes the system guide that parents see, and approves or rejects what teachers send. The built-in pack is never edited: every
guide is a layer over it. Every save follows the rules of ``guide_customization``; sending and publishing also need the review
checks of ``guide_review`` to have no error.
"""

from __future__ import annotations

import json
import os
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, Any

import time
from collections import defaultdict, deque

from fastapi import APIRouter, Body, Depends, File, Form, HTTPException, Path as PathParam, Query, UploadFile
from pydantic import BaseModel, Field
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from sketch2life.infrastructure.svg.recipe_guide import recipe_for_subject
from sketch2life.application.ports.identity import VerifiedPrincipal
from sketch2life.domain.guide_customization import check_customization, clauses_of
from sketch2life.domain.guide_review import blocking, review_checks
from sketch2life.infrastructure.persistence.be1_models import AdultIdentityModel, OrganizationAssignmentModel
from sketch2life.infrastructure.svg import guide_authoring as authoring
from sketch2life.infrastructure.svg import guide_customization_store as store
from sketch2life.domain.guide_pack import clip_sha256
from sketch2life.domain.guide_voices import check_text, known as voice_known
from sketch2life.infrastructure.svg.guide_pack_library import (
    all_clips,
    build_learning,
    builtin_photo_ids,
    cloud_voices,
    step_count,
    subject_ids_with_pack,
    voice_of,
    voices,
)
from sketch2life.infrastructure.svg import guide_line_art as line_art
from sketch2life.infrastructure.svg import guide_subject_store as subjects_store
from sketch2life.infrastructure.svg import new_subject_guide
from sketch2life.infrastructure.tts import guide_clip_queue as queue
from sketch2life.infrastructure.tts import vieneu_cloud as cloud
from sketch2life.interfaces.http.be1_runtime import get_db, get_verified_adult

router = APIRouter(prefix="/api/guide-custom/v1", tags=["Guide authoring v1"])
Subject = Annotated[str, PathParam(pattern=r"^[a-z][a-z0-9_]{0,40}$")]
GuideId = Annotated[str, PathParam(pattern=r"^g_[0-9a-f]{12}$")]
AUDIO_DIRECTORY_ENV = "SKETCH2LIFE_GUIDE_AUDIO_DIR"


@dataclass(frozen=True)
class Actor:
    subject: str
    is_admin: bool
    manager_of: frozenset[str] = frozenset()  # schools whose manager this person is


def _actor(db: Session, principal: VerifiedPrincipal, roles: set[str]) -> Actor:
    identity = db.get(AdultIdentityModel, principal.subject)
    if (
        identity is None
        or identity.state != "active"
        or identity.issuer != principal.issuer
        or identity.account_role not in roles
    ):
        raise HTTPException(status_code=403, detail={"code": "ACTION_NOT_ALLOWED"})
    managed = _schools(db, principal.subject) if identity.account_role == "school_manager" else frozenset()
    return Actor(principal.subject, identity.account_role == "platform_admin", managed)


def _schools(db: Session, subject: str) -> frozenset[str]:
    """The schools a person works at, from their active assignments. Used for the "my school" level of sharing."""

    rows = db.scalars(select(OrganizationAssignmentModel.organization_id).where(
        OrganizationAssignmentModel.subject == subject, OrganizationAssignmentModel.active.is_(True))).all()
    return frozenset(rows)


def require_author(principal: VerifiedPrincipal = Depends(get_verified_adult), db: Session = Depends(get_db)) -> Actor:
    return _actor(db, principal, {"teacher", "platform_admin"})


def require_reviewer(principal: VerifiedPrincipal = Depends(get_verified_adult), db: Session = Depends(get_db)) -> Actor:
    """Whoever may approve a new subject: a platform admin, or the manager of a school."""

    return _actor(db, principal, {"platform_admin", "school_manager"})


def require_reviewer_or_author(principal: VerifiedPrincipal = Depends(get_verified_adult), db: Session = Depends(get_db)) -> Actor:
    return _actor(db, principal, {"teacher", "platform_admin", "school_manager"})


def require_admin(principal: VerifiedPrincipal = Depends(get_verified_adult), db: Session = Depends(get_db)) -> Actor:
    return _actor(db, principal, {"platform_admin"})


def _known(subject_id: str) -> None:
    if subject_id not in subject_ids_with_pack():
        raise HTTPException(status_code=404, detail={"code": "GUIDE_SUBJECT_NOT_FOUND"})


def _failed(error: store.CustomStoreError | authoring.AuthoringError) -> HTTPException:
    if isinstance(error, authoring.AuthoringError):
        return HTTPException(status_code=error.status, detail={"code": error.code})
    return HTTPException(status_code=503 if error.code == "GUIDE_CUSTOM_STORE_NOT_CONFIGURED" else 422,
                         detail={"code": error.code})


def _validated(subject_id: str, document: dict[str, Any]) -> dict[str, Any]:
    broken = check_customization(document, step_count(subject_id), builtin_photo_ids())
    if broken:
        raise HTTPException(status_code=422, detail={"code": "GUIDE_CUSTOM_INVALID", "problems": broken})
    return document


def _missing_audio(subject_id: str, document: dict[str, Any]) -> list[dict[str, str]]:
    """Clips the guide reads aloud that have no recorded audio yet (the system's own clips count too)."""

    return [
        {"clip_id": clip["clip_id"], "text": clip["text"]}
        for clip in all_clips(subject_id, document)
        if not queue.is_ready(clip["clip_id"])
    ]


def _voice_state(subject_id: str, document: dict[str, Any], *, ask: bool = False) -> dict[str, Any]:
    """The voice of a guide and how many of its clips exist. ``ask`` puts the missing ones in the render queue."""

    voice = voice_of(document)
    clips = all_clips(subject_id, document)
    if ask:
        queue.enqueue_all(clips, voice)
    return {"voice_id": voice, "voices": list(voices()), "audio": queue.status([clip["clip_id"] for clip in clips])}


def _workspace(subject_id: str, document: dict[str, Any], *, ask: bool = False) -> dict[str, Any]:
    audio = _missing_audio(subject_id, document)
    return {
        "builtin": build_learning(subject_id),
        "preview": build_learning(subject_id, document),
        "missing_audio": audio,
        "voice": _voice_state(subject_id, document, ask=ask),
        "checks": review_checks(document, len(audio)),
    }


def _must_pass(document: dict[str, Any], subject_id: str) -> None:
    checks = _workspace(subject_id, document)["checks"]
    if blocking(checks):
        raise HTTPException(status_code=422, detail={"code": "GUIDE_CUSTOM_REVIEW_BLOCKED", "checks": checks})


# --- subjects and the system guide ---------------------------------------------------------------------------------------


@router.get("/subjects", summary="Subjects with their guide state")
def list_subjects(actor: Actor = Depends(require_author)) -> dict[str, Any]:
    try:
        guides = store.list_guides()
        return {
            "subjects": [
                {
                    "subject_id": subject,
                    "step_count": len(_auto_steps(subject)) or step_count(subject),
                    "has_draft": store.load(subject, "draft") is not None,
                    "is_published": store.load(subject, "published") is not None,
                    "my_guides": sum(1 for g in guides if g["subject_id"] == subject and g["owner"] == actor.subject),
                    "in_review": sum(1 for g in guides if g["subject_id"] == subject and g["status"] == "IN_REVIEW"),
                }
                for subject in subject_ids_with_pack()
            ]
        }
    except store.CustomStoreError as error:
        raise _failed(error) from None


@router.get("/subjects/{subject_id}/system", summary="The system guide: built-in, draft and what parents see")
def get_system(subject_id: Subject, _who: Actor = Depends(require_author)) -> dict[str, Any]:
    _known(subject_id)
    try:
        draft = store.load(subject_id, "draft") or authoring.empty_layer(subject_id)
        return {**_workspace(subject_id, draft), "draft": draft, "is_published": store.load(subject_id, "published") is not None}
    except store.CustomStoreError as error:
        raise _failed(error) from None


_AUTO_STEPS = Path(__file__).resolve().parents[3] / "resources" / "guide_drawings" / "auto_steps.json"


def _auto_steps(subject_id: str) -> list[list[list[list[float]]]]:
    all_steps = json.loads(_AUTO_STEPS.read_text(encoding="utf-8")) if _AUTO_STEPS.is_file() else {}
    return all_steps.get(subject_id, [])


@router.get("/subjects/{subject_id}/lineart", summary="The strokes of the subject, step by step, for a drawing-itself preview")
def get_lineart(subject_id: Subject, _who: Actor = Depends(require_author)) -> dict[str, Any]:
    """What parents' guide draws: the published drawing layer, else the automatic split, else the built-in recipe."""

    _known(subject_id)
    try:
        layer = store.load(subject_id, "published")
    except store.CustomStoreError:
        layer = None
    chosen = [step["strokes"] for step in ((layer or {}).get("drawing") or {}).get("steps", [])] or _auto_steps(subject_id)
    if chosen:
        return {"subject_id": subject_id, "steps": [[{"shape": "polyline", "fill": None, "points": stroke} for stroke in step] for step in chosen]}
    recipe = recipe_for_subject(subject_id)
    steps = [] if recipe is None else [
        [{"shape": stroke.shape, "fill": stroke.fill, "points": [[round(x, 1), round(y, 1)] for x, y in stroke.samples]} for stroke in step.strokes]
        for step in recipe.steps
    ]
    return {"subject_id": subject_id, "steps": steps}


@router.get("/subjects/{subject_id}/drawing-draft", summary="The automatic split of the picture into drawing steps, to start from")
def get_drawing_draft(subject_id: Subject, _who: Actor = Depends(require_author)) -> dict[str, Any]:
    _known(subject_id)
    return {"subject_id": subject_id, "steps": [{"part": "", "text": "", "strokes": strokes} for strokes in _auto_steps(subject_id)]}


@router.put("/subjects/{subject_id}/system/draft", summary="Admin: save the system draft")
def save_system_draft(
    subject_id: Subject, document: Annotated[dict[str, Any], Body()], _admin: Actor = Depends(require_admin)
) -> dict[str, Any]:
    _known(subject_id)
    document = _validated(subject_id, {**document, "subject_id": subject_id, "status": "DRAFT"})
    try:
        store.save(subject_id, "draft", document)
    except store.CustomStoreError as error:
        raise _failed(error) from None
    return _workspace(subject_id, document, ask=True)


@router.post("/subjects/{subject_id}/system/publish", summary="Admin: send the system draft for another admin to approve (then parents see it)")
def publish_system(subject_id: Subject, admin: Actor = Depends(require_admin)) -> dict[str, Any]:
    """Not live yet: the draft goes to the review queue and another admin has to approve it."""

    _known(subject_id)
    try:
        draft = store.load(subject_id, "draft")
        if draft is None:
            raise HTTPException(status_code=422, detail={"code": "GUIDE_CUSTOM_NOTHING_TO_PUBLISH"})
        _validated(subject_id, draft)
        _must_pass(draft, subject_id)
        sent = authoring.request_system_publish(admin.subject, subject_id, draft, f"{subject_id} (bản hệ thống)")
    except (store.CustomStoreError, authoring.AuthoringError) as error:
        raise _failed(error) from None
    return {"is_published": False, "pending_review": sent["guide_id"]}


@router.delete("/subjects/{subject_id}/system/publish", summary="Admin: parents see the built-in guide again")
def unpublish_system(subject_id: Subject, _admin: Actor = Depends(require_admin)) -> dict[str, bool]:
    _known(subject_id)
    try:
        store.unpublish(subject_id)
    except store.CustomStoreError as error:
        raise _failed(error) from None
    return {"is_published": False}


# --- a teacher's own guides, and the review of them ---------------------------------------------------------------------


class NewGuide(BaseModel):
    subject_id: str = Field(pattern=r"^[a-z][a-z0-9_]{0,40}$")
    name: str = Field(min_length=1, max_length=80)
    from_system: bool = False


class SaveGuide(BaseModel):
    name: str | None = Field(default=None, max_length=80)
    document: dict[str, Any]


class Rejection(BaseModel):
    reason: str = Field(min_length=1, max_length=300)


@router.get("/guides", summary="Guides: a teacher's own, or for an admin everyone's")
def list_guides(
    subject_id: Annotated[str | None, Query(pattern=r"^[a-z][a-z0-9_]{0,40}$")] = None,
    status: Annotated[str | None, Query(pattern=r"^[A-Z_]{4,12}$")] = None,
    mine: bool = False,
    actor: Actor = Depends(require_author),
) -> dict[str, Any]:
    try:
        guides = [
            authoring.summary(g)
            for g in store.list_guides()
            if ((actor.is_admin and not mine) or g["owner"] == actor.subject)
            and (subject_id is None or g["subject_id"] == subject_id)
            and (status is None or g["status"] == status)
        ]
    except store.CustomStoreError as error:
        raise _failed(error) from None
    return {"guides": guides}


class LibraryCopy(BaseModel):
    name: str = Field(min_length=1, max_length=80)


class Visibility(BaseModel):
    visibility: str = Field(pattern=r"^(PRIVATE|SCHOOL|TEACHERS|PARENTS)$")


@router.get("/guides/library", summary="Library: guides shared with you (your school, all teachers, or approved for everyone)")
def guide_library(actor: Actor = Depends(require_author), db: Session = Depends(get_db)) -> dict[str, Any]:
    schools = _schools(db, actor.subject)
    try:
        entries = [authoring.library_entry(g, actor.subject) for g in store.list_guides()
                   if authoring.visibility_of(g) != "PRIVATE" and authoring.can_see(g, actor.subject, actor.is_admin, schools)]
    except store.CustomStoreError as error:
        raise _failed(error) from None
    return {"guides": entries}


def _shared_guide(guide_id: str, actor: Actor, db: Session) -> dict[str, Any]:
    guide = store.load_guide(guide_id)
    if guide is None or not authoring.can_see(guide, actor.subject, actor.is_admin, _schools(db, actor.subject)) or authoring.visibility_of(guide) == "PRIVATE":
        raise HTTPException(status_code=404, detail={"code": "GUIDE_CUSTOM_GUIDE_NOT_FOUND"})
    return guide


@router.get("/guides/library/{guide_id}", summary="One shared guide, to look at before saving it")
def library_guide(guide_id: GuideId, actor: Actor = Depends(require_author), db: Session = Depends(get_db)) -> dict[str, Any]:
    guide = _shared_guide(guide_id, actor, db)
    return {"guide": {key: value for key, value in guide.items() if key not in ("owner", "review", "school_ids")}, **_workspace(guide["subject_id"], guide)}


@router.post("/guides/library/{guide_id}/copy", summary="Save a shared guide as a draft of your own")
def copy_library_guide(guide_id: GuideId, body: LibraryCopy, actor: Actor = Depends(require_author), db: Session = Depends(get_db)) -> dict[str, Any]:
    source = _shared_guide(guide_id, actor, db)
    try:
        guide = authoring.copy_from_library(actor.subject, source, body.name)
    except (store.CustomStoreError, authoring.AuthoringError) as error:
        raise _failed(error) from None
    return {"guide": guide, **_workspace(guide["subject_id"], guide)}


@router.put("/guides/{guide_id}/visibility", summary="Share a guide with your school, all teachers or parents (after review), or keep it private")
def set_guide_visibility(guide_id: GuideId, body: Visibility, actor: Actor = Depends(require_author), db: Session = Depends(get_db)) -> dict[str, Any]:
    try:
        guide = authoring.get_guide(guide_id, actor.subject, False)  # only the owner changes who sees it
        if body.visibility != "PRIVATE":
            _validated(guide["subject_id"], guide)
            _must_pass(guide, guide["subject_id"])
        if body.visibility == "PARENTS":  # parents see it only after another admin approves
            guide = authoring.request_parents_share(guide)
        else:
            guide = authoring.set_visibility(guide, body.visibility, _schools(db, actor.subject))
    except (store.CustomStoreError, authoring.AuthoringError) as error:
        raise _failed(error) from None
    return {"guide": guide}


@router.post("/guides", summary="Make a guide: from nothing, or saved as a copy of the system guide")
def create_guide(body: NewGuide, actor: Actor = Depends(require_author)) -> dict[str, Any]:
    _known(body.subject_id)
    try:
        guide = authoring.new_guide(actor.subject, body.subject_id, body.name, body.from_system)
    except (store.CustomStoreError, authoring.AuthoringError) as error:
        raise _failed(error) from None
    return {"guide": guide, **_workspace(body.subject_id, guide)}


@router.get("/guides/{guide_id}", summary="One guide with its preview and review checks")
def get_guide(guide_id: GuideId, actor: Actor = Depends(require_author)) -> dict[str, Any]:
    try:
        guide = authoring.get_guide(guide_id, actor.subject, actor.is_admin)
    except (store.CustomStoreError, authoring.AuthoringError) as error:
        raise _failed(error) from None
    return {"guide": guide, **_workspace(guide["subject_id"], guide)}


@router.put("/guides/{guide_id}", summary="Save a guide")
def save_guide(guide_id: GuideId, body: SaveGuide, actor: Actor = Depends(require_author)) -> dict[str, Any]:
    try:
        guide = authoring.get_guide(guide_id, actor.subject, actor.is_admin)
        document = _validated(guide["subject_id"], {**body.document, "subject_id": guide["subject_id"], "status": "DRAFT"})
        guide = authoring.update_guide(guide, document, body.name, actor.is_admin)
    except (store.CustomStoreError, authoring.AuthoringError) as error:
        raise _failed(error) from None
    return {"guide": guide, **_workspace(guide["subject_id"], guide, ask=True)}


@router.delete("/guides/{guide_id}", summary="Delete a guide")
def delete_guide(guide_id: GuideId, actor: Actor = Depends(require_author)) -> dict[str, bool]:
    try:
        authoring.remove_guide(authoring.get_guide(guide_id, actor.subject, actor.is_admin), actor.is_admin)
    except (store.CustomStoreError, authoring.AuthoringError) as error:
        raise _failed(error) from None
    return {"deleted": True}


@router.post("/guides/{guide_id}/submit", summary="Send a guide for review")
def submit_guide(guide_id: GuideId, actor: Actor = Depends(require_author)) -> dict[str, Any]:
    try:
        guide = authoring.get_guide(guide_id, actor.subject, actor.is_admin)
        _validated(guide["subject_id"], guide)
        _must_pass(guide, guide["subject_id"])
        guide = authoring.submit(guide)
    except (store.CustomStoreError, authoring.AuthoringError) as error:
        raise _failed(error) from None
    return {"guide": guide}


@router.post("/guides/{guide_id}/approve", summary="Admin: approve; the guide becomes the system guide")
def approve_guide(guide_id: GuideId, admin: Actor = Depends(require_admin)) -> dict[str, Any]:
    try:
        guide = authoring.get_guide(guide_id, admin.subject, True)
        _validated(guide["subject_id"], guide)
        _must_pass(guide, guide["subject_id"])
        guide = authoring.approve(guide, admin.subject)
    except (store.CustomStoreError, authoring.AuthoringError) as error:
        raise _failed(error) from None
    return {"guide": guide, "is_published": True}


@router.post("/guides/{guide_id}/reject", summary="Admin: send a guide back with a reason")
def reject_guide(guide_id: GuideId, body: Rejection, admin: Actor = Depends(require_admin)) -> dict[str, Any]:
    try:
        guide = authoring.reject(authoring.get_guide(guide_id, admin.subject, True), admin.subject, body.reason)
    except (store.CustomStoreError, authoring.AuthoringError) as error:
        raise _failed(error) from None
    return {"guide": guide}


# --- topics and new subjects (amendment 15) -------------------------------------------------------------------------------

TopicId = Annotated[str, PathParam(pattern=r"^[a-z][a-z0-9_]{0,40}$")]
NewSubjectId = Annotated[str, PathParam(pattern=r"^u_[0-9a-f]{10}$")]


class TopicName(BaseModel):
    name_vi: str = Field(min_length=1, max_length=80)


class SubjectEdit(BaseModel):
    name_vi: str | None = Field(default=None, max_length=80)
    topic_id: str | None = Field(default=None, pattern=r"^[a-z][a-z0-9_]{0,40}$")
    topic_name: str | None = Field(default=None, max_length=80)


def _subject_failed(error: subjects_store.SubjectError | store.CustomStoreError | line_art.LineArtError) -> HTTPException:
    if isinstance(error, subjects_store.SubjectError):
        return HTTPException(status_code=error.status, detail={"code": error.code})
    if isinstance(error, line_art.LineArtError):
        return HTTPException(status_code=503 if error.code == "GUIDE_LINE_ART_UNAVAILABLE" else 422, detail={"code": error.code})
    return _failed(error)


@router.get("/topics", summary="Topics (groups of subjects), built-in and added")
def get_topics(_who: Actor = Depends(require_author)) -> dict[str, Any]:
    try:
        return {"topics": subjects_store.list_topics()}
    except store.CustomStoreError as error:
        raise _failed(error) from None


@router.post("/topics", summary="Admin: add a topic")
def add_topic(body: TopicName, _admin: Actor = Depends(require_admin)) -> dict[str, Any]:
    try:
        return {"topic": subjects_store.create_topic(body.name_vi)}
    except (subjects_store.SubjectError, store.CustomStoreError) as error:
        raise _subject_failed(error) from None


@router.put("/topics/{topic_id}", summary="Admin: rename a topic you added")
def edit_topic(topic_id: TopicId, body: TopicName, _admin: Actor = Depends(require_admin)) -> dict[str, Any]:
    try:
        return {"topic": subjects_store.rename_topic(topic_id, body.name_vi)}
    except (subjects_store.SubjectError, store.CustomStoreError) as error:
        raise _subject_failed(error) from None


@router.delete("/topics/{topic_id}", summary="Admin: remove a topic you added that no subject uses")
def remove_topic(topic_id: TopicId, _admin: Actor = Depends(require_admin)) -> dict[str, bool]:
    try:
        subjects_store.delete_topic(topic_id)
    except (subjects_store.SubjectError, store.CustomStoreError) as error:
        raise _subject_failed(error) from None
    return {"deleted": True}


def _own_subject(subject_id: str, actor: Actor) -> dict[str, Any]:
    subject = subjects_store.load_subject(subject_id)
    if subject is None or not (actor.is_admin or subject["owner"] == actor.subject or _may_review(subject, actor)):
        raise HTTPException(status_code=404, detail={"code": "GUIDE_SUBJECT_NOT_FOUND"})
    return subject


def _may_review(subject: dict[str, Any], actor: Actor) -> bool:
    """A school's subject is reviewed by that school's manager or an admin; a platform subject only by an admin. Never its owner."""

    if subject["owner"] == actor.subject:
        return False
    return actor.is_admin or (subject["scope"] == "SCHOOL" and subject["organization_id"] in actor.manager_of)


def _may_see(subject: dict[str, Any], actor: Actor, schools: frozenset[str]) -> bool:
    if subject["owner"] == actor.subject or actor.is_admin or _may_review(subject, actor):
        return True
    return subject["status"] == "APPROVED" and (subject["scope"] == "PLATFORM" or subject["organization_id"] in schools)


@router.get("/new-subjects", summary="New subjects you made, and the approved ones you may use")
def list_new_subjects(actor: Actor = Depends(require_author), db: Session = Depends(get_db)) -> dict[str, Any]:
    schools = _schools(db, actor.subject)
    try:
        return {"subjects": [subjects_store.summary(s) | {"is_mine": s["owner"] == actor.subject}
                             for s in subjects_store.list_subjects() if _may_see(s, actor, schools)]}
    except (subjects_store.SubjectError, store.CustomStoreError) as error:
        raise _subject_failed(error) from None


@router.get("/new-subjects/review", summary="New subjects waiting for you to approve")
def new_subject_queue(actor: Actor = Depends(require_reviewer)) -> dict[str, Any]:
    try:
        return {"subjects": [s for s in subjects_store.list_subjects() if s["status"] == "IN_REVIEW" and _may_review(s, actor)]}
    except (subjects_store.SubjectError, store.CustomStoreError) as error:
        raise _subject_failed(error) from None


@router.post("/new-subjects", summary="Make a new subject from a picture: the picture is cut into drawing steps")
async def create_new_subject(
    file: Annotated[UploadFile, File()],
    name_vi: Annotated[str, Form(min_length=1, max_length=80)],
    topic_id: Annotated[str | None, Form(pattern=r"^[a-z][a-z0-9_]{0,40}$")] = None,
    topic_name: Annotated[str | None, Form(max_length=80)] = None,
    scope: Annotated[str, Form(pattern=r"^(SCHOOL|PLATFORM)$")] = "PLATFORM",
    actor: Actor = Depends(require_author),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    data = await file.read(store.MAX_UPLOAD_BYTES + 1)
    schools = sorted(_schools(db, actor.subject))
    if actor.is_admin:
        scope = "PLATFORM"  # an admin works for the platform
    try:
        if scope == "SCHOOL" and not schools:
            raise subjects_store.SubjectError("GUIDE_CUSTOM_NO_SCHOOL", 409)
        steps = line_art.cut_picture(data)
        picture_id = f"up_{uuid.uuid4().hex[:12]}"
        store.save_photo(picture_id, line_art.flatten(data), uploader=actor.subject)
        subject = subjects_store.new_subject(owner=actor.subject, name=name_vi, topic_id=topic_id or None, topic_name=topic_name, scope=scope,
                                             organization_id=schools[0] if schools else None, picture_id=picture_id, steps=steps)
    except (subjects_store.SubjectError, store.CustomStoreError, line_art.LineArtError) as error:
        raise _subject_failed(error) from None
    return {"subject": subject}


@router.get("/new-subjects/{subject_id}", summary="One new subject with its strokes")
def get_new_subject(subject_id: NewSubjectId, actor: Actor = Depends(require_reviewer_or_author), db: Session = Depends(get_db)) -> dict[str, Any]:
    subject = subjects_store.load_subject(subject_id)
    if subject is None or not _may_see(subject, actor, _schools(db, actor.subject)):
        raise HTTPException(status_code=404, detail={"code": "GUIDE_SUBJECT_NOT_FOUND"})
    return {"subject": subject}


@router.put("/new-subjects/{subject_id}", summary="Rename a new subject or move it to another topic")
def edit_new_subject(subject_id: NewSubjectId, body: SubjectEdit, actor: Actor = Depends(require_author)) -> dict[str, Any]:
    subject = _own_subject(subject_id, actor)
    try:
        return {"subject": subjects_store.update_subject(subject, name=body.name_vi, topic_id=body.topic_id, topic_name=body.topic_name)}
    except (subjects_store.SubjectError, store.CustomStoreError) as error:
        raise _subject_failed(error) from None


@router.delete("/new-subjects/{subject_id}", summary="Delete a new subject")
def remove_new_subject(subject_id: NewSubjectId, actor: Actor = Depends(require_author)) -> dict[str, bool]:
    subject = _own_subject(subject_id, actor)
    try:
        subjects_store.delete_subject(subject, actor.is_admin)
    except (subjects_store.SubjectError, store.CustomStoreError) as error:
        raise _subject_failed(error) from None
    return {"deleted": True}

class TextsBody(BaseModel):
    steps: list[dict[str, str]] = Field(min_length=1, max_length=8)


class ReasonBody(BaseModel):
    reason: str = Field(min_length=1, max_length=300)


def _owned(subject_id: str, actor: Actor) -> dict[str, Any]:
    subject = subjects_store.load_subject(subject_id)
    if subject is None or subject["owner"] != actor.subject:
        raise HTTPException(status_code=404, detail={"code": "GUIDE_SUBJECT_NOT_FOUND"})
    return subject


@router.put("/new-subjects/{subject_id}/texts", summary="Write what each step of a new subject says")
def write_subject_texts(subject_id: NewSubjectId, body: TextsBody, actor: Actor = Depends(require_author)) -> dict[str, Any]:
    subject = _owned(subject_id, actor)
    try:
        return {"subject": subjects_store.set_texts(subject, body.steps)}
    except (subjects_store.SubjectError, store.CustomStoreError) as error:
        raise _subject_failed(error) from None


@router.post("/new-subjects/{subject_id}/submit", summary="Send a new subject to be reviewed")
def submit_new_subject(subject_id: NewSubjectId, actor: Actor = Depends(require_author)) -> dict[str, Any]:
    subject = _owned(subject_id, actor)
    try:
        return {"subject": subjects_store.submit_subject(subject)}
    except (subjects_store.SubjectError, store.CustomStoreError) as error:
        raise _subject_failed(error) from None


@router.post("/new-subjects/{subject_id}/approve", summary="Approve a new subject; a typed topic is created now")
def approve_new_subject(subject_id: NewSubjectId, actor: Actor = Depends(require_reviewer)) -> dict[str, Any]:
    subject = subjects_store.load_subject(subject_id)
    if subject is None or not _may_review(subject, actor):
        if subject is not None and subject["owner"] == actor.subject and actor.is_admin:
            raise HTTPException(status_code=403, detail={"code": "GUIDE_CUSTOM_SELF_APPROVAL"})
        raise HTTPException(status_code=404, detail={"code": "GUIDE_SUBJECT_NOT_FOUND"})
    try:
        approved = subjects_store.approve_subject(subject, actor.subject)
        try:  # the cloud voice reads the teacher's words; only approved subjects are recorded, so a draft costs nothing
            queue.enqueue_all(new_subject_guide.clips(approved), voice_of(None))
        except Exception:  # noqa: BLE001 - no audio directory: the subject still works, silently, and can be recorded later
            pass
        return {"subject": approved}
    except (subjects_store.SubjectError, store.CustomStoreError) as error:
        raise _subject_failed(error) from None


@router.post("/new-subjects/{subject_id}/reject", summary="Send a new subject back with a reason; no topic is created")
def reject_new_subject(subject_id: NewSubjectId, body: ReasonBody, actor: Actor = Depends(require_reviewer)) -> dict[str, Any]:
    subject = subjects_store.load_subject(subject_id)
    if subject is None or not _may_review(subject, actor):
        raise HTTPException(status_code=404, detail={"code": "GUIDE_SUBJECT_NOT_FOUND"})
    try:
        return {"subject": subjects_store.reject_subject(subject, actor.subject, body.reason)}
    except (subjects_store.SubjectError, store.CustomStoreError) as error:
        raise _subject_failed(error) from None



# --- photos ---------------------------------------------------------------------------------------------------------------


@router.post("/photos", summary="Upload a photo of your own for a guide step (JPEG or PNG, at most 2 MB)")
async def upload_photo(file: Annotated[UploadFile, File()], actor: Actor = Depends(require_author)) -> dict[str, Any]:
    photo_id = f"up_{uuid.uuid4().hex[:12]}"
    data = await file.read(store.MAX_UPLOAD_BYTES + 1)
    try:
        width, height = store.save_photo(photo_id, data, uploader=actor.subject)
    except store.CustomStoreError as error:
        raise _failed(error) from None
    aspect = round(width / height, 4)
    return {"photo_id": photo_id, "aspect": aspect, "meta": {"origin": "teacher", "aspect": aspect}}


# --- voices ---------------------------------------------------------------------------------------------------------------


class VoiceChoice(BaseModel):
    voice_id: str = Field(min_length=3, max_length=60)


class PreviewText(BaseModel):
    text: str = Field(min_length=1, max_length=300)
    voice_id: str | None = Field(default=None, min_length=3, max_length=60)


@router.get("/voices", summary="The voices a guide can be read in, and the one the system uses")
def list_voices(_who: Actor = Depends(require_author)) -> dict[str, Any]:
    return {"voices": list(voices()), "default": voice_of(None), "preview_voices": list(cloud_voices()) if cloud.configured() else []}


@router.put("/voices/default", summary="Admin: the voice the system guides are read in")
def set_default_voice(body: VoiceChoice, _admin: Actor = Depends(require_admin)) -> dict[str, Any]:
    if not voice_known(body.voice_id, voices()):
        raise HTTPException(status_code=422, detail={"code": "GUIDE_VOICE_UNKNOWN"})
    try:
        store.save_default_voice(body.voice_id)
    except store.CustomStoreError as error:
        raise _failed(error) from None
    for subject in subject_ids_with_pack():  # the system guides are read in the new voice: ask for what is missing
        queue.enqueue_all(all_clips(subject), body.voice_id)
    return {"default": voice_of(None)}


@router.post("/voices/preview", summary="Ask for one sentence in a voice, to listen before saving")
def preview_voice(body: PreviewText, _who: Actor = Depends(require_author)) -> dict[str, Any]:
    voice = body.voice_id or voice_of(None)
    if not voice_known(voice, voices()):
        raise HTTPException(status_code=422, detail={"code": "GUIDE_VOICE_UNKNOWN"})
    problems = check_text(body.text)
    if problems:
        raise HTTPException(status_code=422, detail={"code": problems[0]})
    clauses = clauses_of(body.text)
    clip = {"clip_id": clip_sha256(clauses, voice), "clauses": clauses}
    state = queue.enqueue(clip, voice)
    return {"clip_id": clip["clip_id"], "state": state}


_SPEAK_LOG: dict[str, deque[float]] = defaultdict(deque)
_SPEAK_PER_MINUTE = 20


class SpeakText(BaseModel):
    text: str = Field(min_length=1, max_length=300)
    voice_id: str = Field(min_length=3, max_length=60)


@router.post("/voices/speak", summary="Listen to one sentence right now in a cloud voice (preview only, nothing is saved)")
def speak_now(body: SpeakText, who: Actor = Depends(require_author)) -> Response:
    chosen = next((item for item in cloud_voices() if item["voice_id"] == body.voice_id), None)
    if chosen is None:
        raise HTTPException(status_code=422, detail={"code": "GUIDE_VOICE_UNKNOWN"})
    problems = check_text(body.text)
    if problems:
        raise HTTPException(status_code=422, detail={"code": problems[0]})
    recent = _SPEAK_LOG[who.subject]
    now = time.monotonic()
    while recent and now - recent[0] > 60:
        recent.popleft()
    if len(recent) >= _SPEAK_PER_MINUTE:
        raise HTTPException(status_code=429, detail={"code": "GUIDE_VOICE_TOO_MANY"})
    recent.append(now)
    try:
        audio = cloud.synthesize(body.text, chosen["engine_name"])
    except cloud.CloudVoiceError as error:
        raise HTTPException(status_code=503 if error.code == "GUIDE_VOICE_CLOUD_OFF" else 502, detail={"code": error.code}) from None
    return Response(content=audio, media_type="audio/wav", headers={"Cache-Control": "no-store"})


@router.get("/voices/status", summary="How many clips of a guide have their voice")
def voice_status(
    subject_id: Annotated[str, Query(pattern=r"^[a-z][a-z0-9_]{0,40}$")],
    guide_id: Annotated[str | None, Query(pattern=r"^g_[0-9a-f]{12}$")] = None,
    actor: Actor = Depends(require_author),
) -> dict[str, Any]:
    _known(subject_id)
    try:
        document = (authoring.get_guide(guide_id, actor.subject, actor.is_admin) if guide_id
                    else store.load(subject_id, "draft") or authoring.empty_layer(subject_id))
    except (store.CustomStoreError, authoring.AuthoringError) as error:
        raise _failed(error) from None
    return _voice_state(subject_id, document)
