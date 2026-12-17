"""Topics and new subjects of the drawing guides (FEAT-113, amendment 15).

The fifteen built-in subjects come with the code. Everything here is added by people:

* a **topic** is a group such as animals or transport. Three are built in; an admin adds, renames and removes the others.
* a **new subject** is one thing to draw (a turtle, a house) made by a teacher or an admin from a picture: the picture, the
  strokes cut from it and its place in a topic. It is a draft until it has been reviewed.

Files live in the custom guide directory: ``topics.json`` and ``subjects/<subject_id>.json``. Nothing here knows HTTP.
"""

from __future__ import annotations

import json
import re
import uuid
from datetime import UTC, datetime
from typing import Any, Final

from sketch2life.infrastructure.svg import guide_customization_store as store

BUILTIN_TOPICS: Final = (
    {"topic_id": "animals", "name_vi": "Động vật"},
    {"topic_id": "transport", "name_vi": "Phương tiện"},
    {"topic_id": "professions", "name_vi": "Nghề nghiệp"},
)
SCOPES: Final = ("SCHOOL", "PLATFORM")
MAX_NAME: Final = 60
_TOPIC: Final = re.compile(r"^[a-z][a-z0-9_]{0,40}$")
_SUBJECT: Final = re.compile(r"^u_[0-9a-f]{10}$")


class SubjectError(Exception):
    def __init__(self, code: str, status: int = 422) -> None:
        self.code, self.status = code, status
        super().__init__(code)


def _now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def clean_name(name: str) -> str:
    cleaned = " ".join(name.split())
    if not 1 <= len(cleaned) <= MAX_NAME:
        raise SubjectError("GUIDE_SUBJECT_NAME_INVALID")
    return cleaned


def _root() -> Any:
    return store._root()  # noqa: SLF001 - one directory for everything the authors write


# --- topics ----------------------------------------------------------------------------------------------------------


def _custom_topics() -> list[dict[str, Any]]:
    path = _root() / "topics.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else []


def _save_topics(topics: list[dict[str, Any]]) -> None:
    path = _root() / "topics.json"
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(topics, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(path)


def list_topics() -> list[dict[str, Any]]:
    return [{**item, "builtin": True} for item in BUILTIN_TOPICS] + [{**item, "builtin": False} for item in _custom_topics()]


def topic_ids() -> set[str]:
    return {item["topic_id"] for item in list_topics()}


def create_topic(name: str) -> dict[str, Any]:
    topic = {"topic_id": f"t_{uuid.uuid4().hex[:8]}", "name_vi": clean_name(name)}
    if any(item["name_vi"].casefold() == topic["name_vi"].casefold() for item in list_topics()):
        raise SubjectError("GUIDE_TOPIC_EXISTS", 409)
    _save_topics([*_custom_topics(), topic])
    return {**topic, "builtin": False}


def rename_topic(topic_id: str, name: str) -> dict[str, Any]:
    topics = _custom_topics()
    target = next((item for item in topics if item["topic_id"] == topic_id), None)
    if target is None:
        raise SubjectError("GUIDE_TOPIC_NOT_FOUND", 404)  # a built-in topic is not renamed either
    name = clean_name(name)
    if any(item["topic_id"] != topic_id and item["name_vi"].casefold() == name.casefold() for item in list_topics()):
        raise SubjectError("GUIDE_TOPIC_EXISTS", 409)
    target["name_vi"] = name
    _save_topics(topics)
    return {**target, "builtin": False}


def delete_topic(topic_id: str) -> None:
    topics = _custom_topics()
    if not any(item["topic_id"] == topic_id for item in topics):
        raise SubjectError("GUIDE_TOPIC_NOT_FOUND", 404)
    if any(item["topic_id"] == topic_id for item in list_subjects()):
        raise SubjectError("GUIDE_TOPIC_IN_USE", 409)
    _save_topics([item for item in topics if item["topic_id"] != topic_id])


# --- new subjects ------------------------------------------------------------------------------------------------------


def _file(subject_id: str) -> Any:
    if not _SUBJECT.match(subject_id):
        raise SubjectError("GUIDE_SUBJECT_NOT_FOUND", 404)
    return _root() / "subjects" / f"{subject_id}.json"


def load_subject(subject_id: str) -> dict[str, Any] | None:
    path = _file(subject_id)
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


def save_subject(subject: dict[str, Any]) -> None:
    path = _file(subject["subject_id"])
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(subject, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(path)


def list_subjects() -> list[dict[str, Any]]:
    folder = _root() / "subjects"
    if not folder.is_dir():
        return []
    return sorted((json.loads(p.read_text(encoding="utf-8")) for p in folder.glob("u_*.json")), key=lambda s: s["created_at"])


def _topic_choice(topic_id: str | None, topic_name: str | None) -> tuple[str | None, str | None]:
    """An existing topic, or a name typed by the author. A typed name that matches a topic is that topic; otherwise the topic is
    only created when the subject is approved, so a refused subject leaves no topic behind."""

    if topic_id:
        if topic_id not in topic_ids():
            raise SubjectError("GUIDE_TOPIC_NOT_FOUND", 404)
        return topic_id, None
    label = clean_name(topic_name or "")
    same = next((t for t in list_topics() if t["name_vi"].casefold() == label.casefold()), None)
    return (same["topic_id"], None) if same else (None, label)


def default_text(index: int) -> dict[str, str]:
    return {"label_vi": f"Phần {index + 1}", "instruction_vi": f"Vẽ phần thứ {index + 1} theo nét đỏ."}


def set_texts(subject: dict[str, Any], texts: list[dict[str, str]]) -> dict[str, Any]:
    """What each step says to the child: the name of the part and one instruction. One entry per step."""

    if subject["status"] not in ("DRAFT", "REJECTED"):
        raise SubjectError("GUIDE_CUSTOM_LOCKED", 409)
    if len(texts) != len(subject["strokes"]):
        raise SubjectError("GUIDE_SUBJECT_TEXTS_COUNT")
    cleaned = []
    for item in texts:
        label = " ".join(str(item.get("label_vi", "")).split())[:40]
        instruction = " ".join(str(item.get("instruction_vi", "")).split())[:120]
        if not label or not instruction:
            raise SubjectError("GUIDE_SUBJECT_TEXTS_EMPTY")
        cleaned.append({"label_vi": label, "instruction_vi": instruction})
    changed = {**subject, "texts": cleaned, "texts_done": True, "updated_at": _now()}
    save_subject(changed)
    return changed


def submit_subject(subject: dict[str, Any]) -> dict[str, Any]:
    if subject["status"] not in ("DRAFT", "REJECTED"):
        raise SubjectError("GUIDE_CUSTOM_LOCKED", 409)
    if not subject.get("texts_done"):
        raise SubjectError("GUIDE_SUBJECT_TEXTS_MISSING", 409)
    changed = {**subject, "status": "IN_REVIEW", "updated_at": _now(), "review": {}}
    save_subject(changed)
    return changed


def reject_subject(subject: dict[str, Any], reviewer: str, reason: str) -> dict[str, Any]:
    if subject["status"] != "IN_REVIEW":
        raise SubjectError("GUIDE_CUSTOM_NOT_IN_REVIEW", 409)
    note = " ".join(reason.split())[:300]
    if not note:
        raise SubjectError("GUIDE_SUBJECT_REASON_MISSING")
    changed = {**subject, "status": "REJECTED", "updated_at": _now(), "review": {"by": reviewer, "at": _now(), "reason": note}}
    save_subject(changed)
    return changed


def new_subject(*, owner: str, name: str, topic_id: str | None, topic_name: str | None = None, scope: str,
                organization_id: str | None, picture_id: str, steps: list[list[list[list[float]]]]) -> dict[str, Any]:
    topic_id, pending = _topic_choice(topic_id, topic_name)
    if scope not in SCOPES or (scope == "SCHOOL" and not organization_id):
        raise SubjectError("GUIDE_SUBJECT_SCOPE_INVALID")
    now = _now()
    subject = {
        "subject_id": f"u_{uuid.uuid4().hex[:10]}", "name_vi": clean_name(name), "topic_id": topic_id, "topic_name": pending, "owner": owner,
        "scope": scope, "organization_id": organization_id if scope == "SCHOOL" else None, "status": "DRAFT",
        "picture_id": picture_id, "strokes": steps, "texts": [default_text(i) for i in range(len(steps))], "texts_done": False,
        "created_at": now, "updated_at": now, "review": {},
    }
    save_subject(subject)
    return subject


def update_subject(subject: dict[str, Any], *, name: str | None, topic_id: str | None, topic_name: str | None = None) -> dict[str, Any]:
    if subject["status"] not in ("DRAFT", "REJECTED"):
        raise SubjectError("GUIDE_CUSTOM_LOCKED", 409)
    changed = {**subject, "updated_at": _now()}
    if name is not None:
        changed["name_vi"] = clean_name(name)
    if topic_id or topic_name:
        changed["topic_id"], changed["topic_name"] = _topic_choice(topic_id, topic_name)
    save_subject(changed)
    return changed


def approve_subject(subject: dict[str, Any], reviewer: str) -> dict[str, Any]:
    """Approval makes the subject usable and, if its topic was only typed, creates that topic now."""

    if subject["status"] != "IN_REVIEW":
        raise SubjectError("GUIDE_CUSTOM_NOT_IN_REVIEW", 409)
    approved = {**subject, "status": "APPROVED", "updated_at": _now(), "review": {"by": reviewer, "at": _now()}}
    if not approved.get("topic_id"):
        approved["topic_id"] = _topic_choice(None, approved["topic_name"])[0] or create_topic(approved["topic_name"])["topic_id"]
        approved["topic_name"] = None
    save_subject(approved)
    return approved


def delete_subject(subject: dict[str, Any], is_admin: bool) -> None:
    if subject["status"] in ("IN_REVIEW", "APPROVED") and not is_admin:
        raise SubjectError("GUIDE_CUSTOM_LOCKED", 409)
    _file(subject["subject_id"]).unlink(missing_ok=True)


def summary(subject: dict[str, Any]) -> dict[str, Any]:
    """What lists show: no stroke data."""

    return {key: subject.get(key) for key in ("subject_id", "name_vi", "topic_id", "topic_name", "owner", "scope", "organization_id",
                                              "status", "picture_id", "created_at", "updated_at", "review")} | {
        "step_count": len(subject.get("strokes", []))}


__all__ = ["BUILTIN_TOPICS", "SCOPES", "SubjectError", "approve_subject", "default_text", "reject_subject", "set_texts", "submit_subject", "clean_name", "create_topic", "delete_subject", "delete_topic", "list_subjects",
           "list_topics", "load_subject", "new_subject", "rename_topic", "save_subject", "summary", "topic_ids", "update_subject"]
