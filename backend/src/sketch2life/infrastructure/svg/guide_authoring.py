"""Making, sending, approving and publishing guides (FEAT-113, amendment 3).

Two kinds of guide share one document shape (a layer over the built-in guide pack):

* the **system guide** of a subject, the one parents see. Only a platform admin writes it.
* a teacher's **own guide**: made from nothing or saved as a copy of the system guide, private until the teacher sends it for
  review. An admin approves it (it becomes the system guide of its subject) or rejects it with a reason.

Nothing here knows HTTP.
"""

from __future__ import annotations

import copy
import uuid
from datetime import UTC, datetime
from typing import Any, Final

from sketch2life.domain.guide_customization import SCHEMA_VERSION
from sketch2life.infrastructure.svg import guide_customization_store as store

MAX_NAME: Final = 60
EDITABLE_BY_OWNER: Final = ("DRAFT", "REJECTED")
# Who can see a guide. PRIVATE is the default. SCHOOL and TEACHERS are shared at once, as in the lesson library. PUBLIC (parents
# see it as the system guide) is not a setting: it needs another admin to approve, so only approval sets it. PARENTS is shared
# with parents as one more guide of the subject (the system guide stays): it also needs another admin to approve.
VISIBILITIES: Final = ("PRIVATE", "SCHOOL", "TEACHERS", "PARENTS", "PUBLIC")
SHAREABLE: Final = ("PRIVATE", "SCHOOL", "TEACHERS")


class AuthoringError(Exception):
    def __init__(self, code: str, status: int = 422) -> None:
        self.code, self.status = code, status
        super().__init__(code)


def _now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def empty_layer(subject_id: str) -> dict[str, Any]:
    return {"schema_version": SCHEMA_VERSION, "subject_id": subject_id, "status": "DRAFT", "uploads": {}, "steps": []}


def clean_name(name: str) -> str:
    cleaned = " ".join(name.split())
    if not 1 <= len(cleaned) <= MAX_NAME:
        raise AuthoringError("GUIDE_CUSTOM_NAME_INVALID")
    return cleaned


def new_guide(owner: str, subject_id: str, name: str, from_system: bool) -> dict[str, Any]:
    """A new guide of a teacher. ``from_system`` is "save as": it starts as a copy of what parents see, or of the draft."""

    layer = empty_layer(subject_id)
    if from_system:
        source = store.load(subject_id, "published") or store.load(subject_id, "draft")
        if source is not None:
            layer = copy.deepcopy(source)
    now = _now()
    guide = {
        **layer,
        "guide_id": f"g_{uuid.uuid4().hex[:12]}",
        "name": clean_name(name),
        "owner": owner,
        "based_on": "system" if from_system else "blank",
        "status": "DRAFT",
        "created_at": now,
        "updated_at": now,
        "review": {},
    }
    guide.pop("approved_from", None)
    store.save_guide(guide)
    return guide


def visibility_of(guide: dict[str, Any]) -> str:
    return guide.get("visibility") or ("PUBLIC" if guide.get("status") == "APPROVED" else "PRIVATE")


def can_see(guide: dict[str, Any], actor: str, is_admin: bool, schools: frozenset[str]) -> bool:
    """The library rule. A guide in review that was never shared stays out; the owner always sees their own."""

    if guide.get("owner") == actor:
        return True
    level = visibility_of(guide)
    if level in ("PUBLIC", "PARENTS"):
        return guide.get("status") == "APPROVED"
    if level == "TEACHERS":
        return True
    if level == "SCHOOL":
        return bool(schools & set(guide.get("school_ids") or ()))
    return False


def set_visibility(guide: dict[str, Any], visibility: str, schools: frozenset[str]) -> dict[str, Any]:
    """Share a guide with the school or with all teachers, or take it back to private. PUBLIC goes through review instead."""

    if visibility not in SHAREABLE:
        raise AuthoringError("GUIDE_CUSTOM_VISIBILITY_INVALID")
    if guide["status"] == "IN_REVIEW":
        raise AuthoringError("GUIDE_CUSTOM_LOCKED", 409)
    if guide["status"] == "APPROVED":
        raise AuthoringError("GUIDE_CUSTOM_LOCKED", 409)
    if visibility == "SCHOOL" and not schools:
        raise AuthoringError("GUIDE_CUSTOM_NO_SCHOOL", 409)
    changed = {**guide, "visibility": visibility, "school_ids": sorted(schools) if visibility == "SCHOOL" else [], "updated_at": _now()}
    store.save_guide(changed)
    return changed


def request_parents_share(guide: dict[str, Any]) -> dict[str, Any]:
    """Ask to share a guide with parents. It goes to review like a system guide, but approval keeps it as an extra guide."""

    if guide["status"] not in EDITABLE_BY_OWNER:
        raise AuthoringError("GUIDE_CUSTOM_LOCKED", 409)
    sent = {**guide, "status": "IN_REVIEW", "for_parents": True, "updated_at": _now(), "review": {"submitted_at": _now()}}
    store.save_guide(sent)
    return sent


def parent_guides() -> list[dict[str, Any]]:
    """The guides approved to be shared with parents, newest first."""

    found = [g for g in store.list_guides() if g.get("for_parents") and g.get("status") == "APPROVED"]
    return sorted(found, key=lambda g: g.get("updated_at", ""), reverse=True)


def library_entry(guide: dict[str, Any], actor: str) -> dict[str, Any]:
    """What the library shows of a shared guide: no owner id, only whether it is the viewer's own."""

    entry = summary(guide)
    entry["is_mine"] = guide.get("owner") == actor
    entry["visibility"] = visibility_of(guide)
    entry.pop("owner", None)
    entry.pop("review", None)
    return entry


def request_system_publish(admin: str, subject_id: str, draft: dict[str, Any], name: str) -> dict[str, Any]:
    """An admin's system draft goes live only when another admin approves it, the same review a teacher's guide gets."""

    now = _now()
    guide = {
        **copy.deepcopy({key: draft[key] for key in ("schema_version", "subject_id", "uploads", "steps", "drawing", "voice_id") if key in draft}),
        "status": "IN_REVIEW", "guide_id": f"g_{uuid.uuid4().hex[:12]}", "name": clean_name(name), "owner": admin,
        "based_on": "system-draft", "created_at": now, "updated_at": now, "review": {"submitted_at": now},
    }
    store.save_guide(guide)
    return guide


def copy_from_library(owner: str, source: dict[str, Any], name: str) -> dict[str, Any]:
    """Save a shared guide as the viewer's own draft. The source is never changed."""

    now = _now()
    guide = {
        **{key: copy.deepcopy(source[key]) for key in ("schema_version", "subject_id", "uploads", "steps", "drawing", "voice_id") if key in source},
        "status": "DRAFT",
        "guide_id": f"g_{uuid.uuid4().hex[:12]}",
        "name": clean_name(name),
        "owner": owner,
        "based_on": f"library:{source['guide_id']}",
        "created_at": now,
        "updated_at": now,
        "review": {},
    }
    store.save_guide(guide)
    return guide


def get_guide(guide_id: str, actor: str, is_admin: bool) -> dict[str, Any]:
    guide = store.load_guide(guide_id)
    if guide is None or not (is_admin or guide.get("owner") == actor):
        raise AuthoringError("GUIDE_CUSTOM_GUIDE_NOT_FOUND", 404)
    return guide


def update_guide(guide: dict[str, Any], document: dict[str, Any], name: str | None, is_admin: bool) -> dict[str, Any]:
    if not is_admin and guide["status"] not in EDITABLE_BY_OWNER:
        raise AuthoringError("GUIDE_CUSTOM_LOCKED", 409)
    changed = {
        **guide,
        "uploads": document.get("uploads", {}),
        "steps": document.get("steps", []),
        "updated_at": _now(),
    }
    if document.get("drawing") is not None:
        changed["drawing"] = document["drawing"]
    else:
        changed.pop("drawing", None)
    if document.get("voice_id"):
        changed["voice_id"] = document["voice_id"]
    else:
        changed.pop("voice_id", None)
    if name is not None:
        changed["name"] = clean_name(name)
    if not is_admin and guide["status"] == "REJECTED":
        changed["status"] = "DRAFT"  # the author is working on it again
    store.save_guide(changed)
    return changed


def remove_guide(guide: dict[str, Any], is_admin: bool) -> None:
    if guide["status"] == "IN_REVIEW" and not is_admin:
        raise AuthoringError("GUIDE_CUSTOM_LOCKED", 409)
    store.delete_guide(guide["guide_id"])


def submit(guide: dict[str, Any]) -> dict[str, Any]:
    if guide["status"] not in EDITABLE_BY_OWNER:
        raise AuthoringError("GUIDE_CUSTOM_LOCKED", 409)
    sent = {**guide, "status": "IN_REVIEW", "for_parents": False, "updated_at": _now(), "review": {"submitted_at": _now()}}
    store.save_guide(sent)
    return sent


def reject(guide: dict[str, Any], admin: str, reason: str) -> dict[str, Any]:
    if guide["status"] != "IN_REVIEW":
        raise AuthoringError("GUIDE_CUSTOM_NOT_IN_REVIEW", 409)
    reason = " ".join(reason.split())
    if not 1 <= len(reason) <= 300:
        raise AuthoringError("GUIDE_CUSTOM_REASON_REQUIRED")
    decided = {**guide, "status": "REJECTED", "updated_at": _now(),
               "review": {**guide.get("review", {}), "decision": "REJECTED", "decided_by": admin,
                          "decided_at": _now(), "reason": reason}}
    store.save_guide(decided)
    return decided


def approve(guide: dict[str, Any], admin: str) -> dict[str, Any]:
    """The guide becomes the system guide of its subject, replacing the one parents saw."""

    if guide["status"] != "IN_REVIEW":
        raise AuthoringError("GUIDE_CUSTOM_NOT_IN_REVIEW", 409)
    if guide.get("owner") == admin:
        raise AuthoringError("GUIDE_CUSTOM_SELF_APPROVAL", 403)  # the author never approves their own guide, admin or not
    if guide.get("for_parents"):  # shared with parents as one more guide: the system guide of the subject is not touched
        shared = {**guide, "status": "APPROVED", "visibility": "PARENTS", "updated_at": _now(),
                  "review": {**guide.get("review", {}), "decision": "APPROVED", "decided_by": admin, "decided_at": _now()}}
        store.save_guide(shared)
        return shared
    layer = {
        "schema_version": SCHEMA_VERSION, "subject_id": guide["subject_id"], "status": "DRAFT",
        "uploads": guide.get("uploads", {}), "steps": guide.get("steps", []),
        **({"drawing": guide["drawing"]} if guide.get("drawing") else {}),
        **({"voice_id": guide["voice_id"]} if guide.get("voice_id") else {}),
        "approved_from": guide["guide_id"], "approved_by": admin,
    }
    store.save(guide["subject_id"], "draft", layer)
    store.publish(guide["subject_id"])
    decided = {**guide, "status": "APPROVED", "visibility": "PUBLIC", "updated_at": _now(),
               "review": {**guide.get("review", {}), "decision": "APPROVED", "decided_by": admin, "decided_at": _now()}}
    store.save_guide(decided)
    return decided


def summary(guide: dict[str, Any]) -> dict[str, Any]:
    return {key: guide.get(key) for key in ("guide_id", "subject_id", "name", "owner", "based_on", "status",
                                            "created_at", "updated_at", "review", "visibility")}


__all__ = ["AuthoringError", "approve", "clean_name", "SHAREABLE", "VISIBILITIES", "can_see", "copy_from_library", "library_entry", "parent_guides", "request_parents_share", "request_system_publish", "set_visibility", "visibility_of", "empty_layer", "get_guide", "new_guide", "reject", "remove_guide",
           "submit", "summary", "update_guide"]
