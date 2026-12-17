"""Where a teacher's guide customisations live (FEAT-113, amendment 2).

One JSON file per subject and state, plus the uploaded photos, under the directory named by
``SKETCH2LIFE_GUIDE_CUSTOM_DIR``. A database adapter can replace this class: the rest of the code only
uses ``load``, ``save``, ``publish``, ``unpublish`` and ``save_photo``.
"""

from __future__ import annotations

import io
import json
import os
import re
from pathlib import Path
from typing import Any, Final

from PIL import Image, ImageOps

CUSTOM_DIRECTORY_ENV: Final = "SKETCH2LIFE_GUIDE_CUSTOM_DIR"
MAX_UPLOAD_BYTES: Final = 2 * 1024 * 1024
MAX_SIDE: Final = 1600
_SUBJECT: Final = re.compile(r"^[a-z][a-z0-9_]{0,40}$")


class CustomStoreError(ValueError):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def custom_directory() -> Path | None:
    value = os.environ.get(CUSTOM_DIRECTORY_ENV, "").strip()
    return Path(value) if value else None


def _root() -> Path:
    root = custom_directory()
    if root is None:
        raise CustomStoreError("GUIDE_CUSTOM_STORE_NOT_CONFIGURED")
    root.mkdir(parents=True, exist_ok=True)
    return root


def _file(subject_id: str, state: str) -> Path:
    if not _SUBJECT.match(subject_id):
        raise CustomStoreError("GUIDE_CUSTOM_SUBJECT_INVALID")
    return _root() / f"{subject_id}.{state}.json"


def load(subject_id: str, state: str) -> dict[str, Any] | None:
    """``state`` is ``draft`` or ``published``."""

    path = _file(subject_id, state)
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


def save(subject_id: str, state: str, document: dict[str, Any]) -> None:
    path = _file(subject_id, state)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(document, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(path)


def publish(subject_id: str) -> None:
    draft = load(subject_id, "draft")
    if draft is None:
        raise CustomStoreError("GUIDE_CUSTOM_NOTHING_TO_PUBLISH")
    save(subject_id, "published", {**draft, "status": "PUBLISHED"})


def unpublish(subject_id: str) -> None:
    path = _file(subject_id, "published")
    if path.is_file():
        path.unlink()


def published(subject_id: str) -> dict[str, Any] | None:
    """The layer the Parent app sees; ``None`` when the store is off or nothing is published."""

    if custom_directory() is None:
        return None
    try:
        return load(subject_id, "published")
    except (OSError, ValueError):
        return None


def photo_path(photo_id: str) -> Path | None:
    root = custom_directory()
    if root is None or not _SUBJECT.match(photo_id):
        return None
    path = root / "photos" / f"{photo_id}.jpg"
    return path if path.is_file() else None


def save_photo(photo_id: str, data: bytes, uploader: str = "") -> tuple[int, int]:
    """Re-encode an upload as JPEG (strips metadata, bounds the size); returns its width and height."""

    if not _SUBJECT.match(photo_id):
        raise CustomStoreError("GUIDE_CUSTOM_PHOTO_ID_INVALID")
    if len(data) > MAX_UPLOAD_BYTES:
        raise CustomStoreError("GUIDE_CUSTOM_PHOTO_TOO_LARGE")
    try:
        with Image.open(io.BytesIO(data)) as source:
            if source.format not in {"JPEG", "PNG"}:
                raise CustomStoreError("GUIDE_CUSTOM_PHOTO_FORMAT")
            image = ImageOps.exif_transpose(source).convert("RGB")
    except CustomStoreError:
        raise
    except Exception as exc:  # noqa: BLE001 - any decoder failure is "not a usable image"
        raise CustomStoreError("GUIDE_CUSTOM_PHOTO_UNREADABLE") from exc
    image.thumbnail((MAX_SIDE, MAX_SIDE))
    target = _root() / "photos"
    target.mkdir(parents=True, exist_ok=True)
    image.save(target / f"{photo_id}.jpg", "JPEG", quality=88)
    if uploader:  # who put the photo here; no credit is asked, the photo is the teacher's own
        (target / f"{photo_id}.owner").write_text(uploader, encoding="utf-8")
    return image.size


# --- a teacher's own guides: one file each, ``guides/<guide_id>.json`` --------------------------------------------------

_GUIDE_ID: Final = re.compile(r"^g_[0-9a-f]{12}$")


def _guide_file(guide_id: str) -> Path:
    if not _GUIDE_ID.match(guide_id):
        raise CustomStoreError("GUIDE_CUSTOM_GUIDE_ID_INVALID")
    return _root() / "guides" / f"{guide_id}.json"


def load_guide(guide_id: str) -> dict[str, Any] | None:
    path = _guide_file(guide_id)
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


def save_guide(guide: dict[str, Any]) -> None:
    path = _guide_file(str(guide.get("guide_id", "")))
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(guide, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(path)


def delete_guide(guide_id: str) -> None:
    path = _guide_file(guide_id)
    if path.is_file():
        path.unlink()


def list_guides() -> list[dict[str, Any]]:
    """Every guide, newest change first. The set is small (a few per teacher), so a directory scan is enough."""

    folder = _root() / "guides"
    if not folder.is_dir():
        return []
    guides = [json.loads(path.read_text(encoding="utf-8")) for path in folder.glob("g_*.json")]
    return sorted(guides, key=lambda item: item.get("updated_at", ""), reverse=True)


def default_voice() -> str | None:
    """The voice an admin chose for the whole system, or ``None`` before one was chosen (or when no store is configured)."""

    root = custom_directory()
    path = None if root is None else root / "_voice.json"
    if path is None or not path.is_file():
        return None
    try:
        value = json.loads(path.read_text(encoding="utf-8")).get("voice_id")
    except (OSError, ValueError, AttributeError):
        return None
    return value if isinstance(value, str) else None


def save_default_voice(voice_id: str) -> None:
    path = _root() / "_voice.json"
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps({"voice_id": voice_id}), encoding="utf-8")
    temporary.replace(path)
