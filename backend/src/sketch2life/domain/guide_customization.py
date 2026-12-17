"""What a teacher may change in a drawing guide (FEAT-113, amendment 2).

A customisation is a layer over a built-in guide pack. It never edits the pack: whatever it leaves
out falls through to the built-in value. Nothing here knows files, HTTP or a voice engine.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Mapping, Sequence
from typing import Any, Final
from urllib.parse import parse_qs, urlparse

from sketch2life.domain.guide_drawing import check_drawing

SCHEMA_VERSION: Final = "sketch2life.guide-customization.v1"
STATUSES: Final = ("DRAFT", "IN_REVIEW", "PUBLISHED", "APPROVED", "REJECTED")
MAX_STEPS: Final = 8
MAX_MARKS: Final = 8
MAX_NOTE: Final = 140
MAX_LABEL: Final = 40
MAX_VIDEOS: Final = 3
RING_COLORS: Final = ("red", "blue", "green", "purple", "orange", "pink")
MAX_CLIP_SECONDS: Final = 15
MAX_CLAUSE: Final = 100
MAX_CLAUSES: Final = 3
TEXT_LIMITS: Final = {
    "term_vi": 40,
    "callout_vi": 60,
    "core_vi": 120,
    "more_vi": 220,
    "challenge_vi": 160,
    "answer_vi": 160,
}
_UPLOAD_ID: Final = re.compile(r"^[a-z][a-z0-9_]{0,40}$")
_YOUTUBE_ID: Final = re.compile(r"^[A-Za-z0-9_-]{11}$")
_VIMEO_ID: Final = re.compile(r"^[0-9]{6,12}$")
_YOUTUBE_HOSTS: Final = {"youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be", "www.youtu.be"}
_VIMEO_HOSTS: Final = {"vimeo.com", "www.vimeo.com", "player.vimeo.com"}


def _text(value: Any) -> str:
    return unicodedata.normalize("NFC", value).strip() if isinstance(value, str) else ""


def parse_video_link(url: str) -> tuple[str, str] | None:
    """``(provider, id)`` for a YouTube or Vimeo link, ``None`` for anything else."""

    try:
        parts = urlparse(_text(url))
    except ValueError:
        return None
    if parts.scheme != "https":
        return None
    host = (parts.hostname or "").lower()
    path = [segment for segment in parts.path.split("/") if segment]
    if host in _YOUTUBE_HOSTS:
        candidate = None
        if host.endswith("youtu.be") and path:
            candidate = path[0]
        elif path[:1] == ["watch"]:
            candidate = (parse_qs(parts.query).get("v") or [""])[0]
        elif len(path) >= 2 and path[0] in {"embed", "shorts", "live"}:
            candidate = path[1]
        return ("youtube", candidate) if candidate and _YOUTUBE_ID.match(candidate) else None
    if host in _VIMEO_HOSTS:
        candidate = path[-1] if path else ""
        if host == "player.vimeo.com" and len(path) >= 2 and path[0] == "video":
            candidate = path[1]
        return ("vimeo", candidate) if _VIMEO_ID.match(candidate) else None
    return None


def embed_url(provider: str, video_ref: str, start: int, end: int) -> str:
    """The privacy-enhanced, no-related-videos player address for a linked video."""

    if provider == "youtube":
        return (
            f"https://www.youtube-nocookie.com/embed/{video_ref}"
            f"?start={start}&end={end}&rel=0&modestbranding=1&playsinline=1&fs=0&iv_load_policy=3"
        )
    return f"https://player.vimeo.com/video/{video_ref}?dnt=1#t={start}s"


def _sentences(text: str) -> list[str]:
    return [part.strip() for part in re.split(r"(?<=[.!?])\s+", _text(text)) if part.strip()]


def clauses_of(text: str) -> list[str]:
    """The sentences a voice reads for a typed text, at most three."""

    return _sentences(text)[:MAX_CLAUSES]


def _box_codes(box: Any, where: str, codes: list[str]) -> None:
    if not isinstance(box, Mapping):
        codes.append(f"CUSTOM_BOX_INVALID:{where}")
        return
    try:
        x, y, w, h = (float(box[key]) for key in ("x", "y", "w", "h"))
    except (KeyError, TypeError, ValueError):
        codes.append(f"CUSTOM_BOX_INVALID:{where}")
        return
    if not (0 <= x <= 1 and 0 <= y <= 1 and 0 < w <= 1 and 0 < h <= 1 and x + w <= 1.0001 and y + h <= 1.0001):
        codes.append(f"CUSTOM_BOX_OUT_OF_PHOTO:{where}")
    elif w < 0.02 or h < 0.02:
        codes.append(f"CUSTOM_BOX_TOO_SMALL:{where}")


def check_customization(raw: Mapping[str, Any], step_count: int, builtin_photo_ids: Sequence[str] = ()) -> list[str]:
    """Every broken rule of a customisation, stable order."""

    codes: list[str] = []
    if raw.get("schema_version") != SCHEMA_VERSION:
        codes.append("CUSTOM_SCHEMA_VERSION")
    if raw.get("status") not in STATUSES:
        codes.append("CUSTOM_STATUS_UNKNOWN")
    if not _text(raw.get("subject_id")):
        codes.append("CUSTOM_SUBJECT_MISSING")

    voice_id = raw.get("voice_id")
    if voice_id is not None and (not isinstance(voice_id, str) or not 3 <= len(voice_id) <= 60):
        codes.append("CUSTOM_VOICE_INVALID")

    uploads = raw.get("uploads") or {}
    upload_ids: set[str] = set()
    if not isinstance(uploads, Mapping):
        codes.append("CUSTOM_UPLOADS_INVALID")
    else:
        for photo_id, meta in uploads.items():
            where = f"uploads.{photo_id}"
            if not _UPLOAD_ID.match(str(photo_id)) or str(photo_id) in builtin_photo_ids:
                codes.append(f"CUSTOM_UPLOAD_ID:{where}")
            elif not isinstance(meta, Mapping):
                codes.append(f"CUSTOM_UPLOAD_INVALID:{where}")
            else:
                upload_ids.add(str(photo_id))

    steps = raw.get("steps")
    if not isinstance(steps, Sequence) or isinstance(steps, str):
        codes.append("CUSTOM_STEPS_INVALID")
        return list(dict.fromkeys(codes))
    seen: set[int] = set()
    for item in steps:
        if not isinstance(item, Mapping):
            codes.append("CUSTOM_STEP_INVALID")
            continue
        index = item.get("step_index")
        where = f"steps[{index}]"
        if isinstance(index, bool) or not isinstance(index, int) or not 1 <= index <= min(step_count, MAX_STEPS):
            codes.append(f"CUSTOM_STEP_INDEX:{where}")
            continue
        if index in seen:
            codes.append(f"CUSTOM_STEP_DUPLICATE:{where}")
        seen.add(index)

        texts = item.get("texts") or {}
        if not isinstance(texts, Mapping) or set(texts) - set(TEXT_LIMITS):
            codes.append(f"CUSTOM_TEXT_INVALID:{where}")
        else:
            for key, value in texts.items():
                text = _text(value)
                if not text or len(text) > TEXT_LIMITS[key]:
                    codes.append(f"CUSTOM_TEXT_LENGTH:{where}.{key}")
                elif key in ("core_vi", "more_vi", "challenge_vi", "answer_vi") and (
                    len(_sentences(text)) > MAX_CLAUSES or any(len(c) > MAX_CLAUSE for c in _sentences(text))
                ):
                    codes.append(f"CUSTOM_TEXT_CLAUSE:{where}.{key}")

        photo = item.get("photo")
        if photo is not None:
            if not isinstance(photo, Mapping):
                codes.append(f"CUSTOM_PHOTO_INVALID:{where}")
            else:
                photo_id = str(photo.get("photo_id", ""))
                if photo_id not in upload_ids and photo_id not in builtin_photo_ids:
                    codes.append(f"CUSTOM_PHOTO_UNKNOWN:{where}")
                if photo.get("focus") is not None:
                    _box_codes(photo["focus"], f"{where}.focus", codes)
                marks = photo.get("marks") or []
                if not isinstance(marks, Sequence) or isinstance(marks, str) or len(marks) > MAX_MARKS:
                    codes.append(f"CUSTOM_MARKS_INVALID:{where}")
                else:
                    for number, mark in enumerate(marks, start=1):
                        mark_where = f"{where}.marks[{number}]"
                        if not isinstance(mark, Mapping):
                            codes.append(f"CUSTOM_MARK_INVALID:{mark_where}")
                            continue
                        label = _text(mark.get("label"))
                        if not label or len(label) > MAX_LABEL:
                            codes.append(f"CUSTOM_MARK_LABEL:{mark_where}")
                        note = _text(mark.get("note"))
                        if len(note) > MAX_NOTE:
                            codes.append(f"CUSTOM_MARK_NOTE_LONG:{mark_where}")
                        elif any(len(c) > MAX_CLAUSE for c in clauses_of(note)):
                            codes.append(f"CUSTOM_MARK_CLAUSE_LONG:{mark_where}")
                        if mark.get("color") is not None and mark.get("color") not in RING_COLORS:
                            codes.append(f"CUSTOM_MARK_COLOR:{mark_where}")
                        _box_codes(mark, mark_where, codes)

        closeup = item.get("closeup")
        if closeup is not None:
            close_id = str(closeup.get("photo_id", "")) if isinstance(closeup, Mapping) else ""
            if close_id not in upload_ids and close_id not in builtin_photo_ids:
                codes.append(f"CUSTOM_PHOTO_UNKNOWN:{where}.closeup")

        videos = item.get("videos") or []
        if not isinstance(videos, Sequence) or isinstance(videos, str) or len(videos) > MAX_VIDEOS:
            codes.append(f"CUSTOM_VIDEOS_INVALID:{where}")
        else:
            for number, video in enumerate(videos, start=1):
                video_where = f"{where}.videos[{number}]"
                if not isinstance(video, Mapping):
                    codes.append(f"CUSTOM_VIDEO_INVALID:{video_where}")
                    continue
                parsed = parse_video_link(str(video.get("url", "")))
                if parsed is None:
                    codes.append(f"CUSTOM_VIDEO_LINK:{video_where}")
                label = _text(video.get("label_vi"))
                if not label or len(label) > 30:
                    codes.append(f"CUSTOM_VIDEO_LABEL:{video_where}")
                start, end = video.get("start", 0), video.get("end")
                if (
                    isinstance(start, bool) or isinstance(end, bool)
                    or not isinstance(start, int) or not isinstance(end, int)
                    or start < 0 or not 0 < end - start <= MAX_CLIP_SECONDS
                ):
                    codes.append(f"CUSTOM_VIDEO_RANGE:{video_where}")
    codes.extend(check_drawing(raw.get("drawing")))
    return list(dict.fromkeys(codes))


__all__ = [
    "SCHEMA_VERSION",
    "check_customization",
    "clauses_of",
    "embed_url",
    "parse_video_link",
]
