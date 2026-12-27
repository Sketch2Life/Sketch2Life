"""The rules a guide must follow before others see it (FEAT-113, amendment 3).

Pure: it reads a customisation and the guide built from it, and answers a list of checks. An ``error`` blocks sending a guide for
review and publishing it; a ``warn`` is shown to the author and the reviewer; an ``info`` only informs. The limits that make a save
fail (text length, clip length, boxes inside the picture) live in ``guide_customization``; these are the rules for the reader, a
child of three to six.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import Any, Final

from sketch2life.domain.guide_customization import clauses_of
from sketch2life.domain.guide_drawing import drawing_review

ERROR: Final = "error"
WARN: Final = "warn"
INFO: Final = "info"
MAX_WORDS_PER_SENTENCE: Final = 14
_LINK: Final = re.compile(r"(https?://|www\.|\.com\b|\.vn\b|@[A-Za-z0-9_.-]+\.)", re.IGNORECASE)
_PHONE: Final = re.compile(r"(?<!\d)(?:\+?84|0)?[\s.-]?\d(?:[\s.-]?\d){7,10}(?!\d)")
# Words that are not for young children; a warning, because a teacher may have a gentle reason to use one.
_FRIGHTENING: Final = ("chết", "máu", "giết", "ma quỷ", "đau đớn", "hung dữ", "súng", "đánh nhau", "kinh dị")
_TEXT_KEYS: Final = ("term_vi", "callout_vi", "core_vi", "more_vi", "challenge_vi")


def _check(code: str, level: str, message: str, step: int | None = None) -> dict[str, Any]:
    return {"code": code, "level": level, "message_vi": message, "step_index": step}


def _texts(step: Mapping[str, Any]) -> list[tuple[str, str]]:
    found = [(key, str(value)) for key, value in (step.get("texts") or {}).items() if key in _TEXT_KEYS]
    for mark in (step.get("photo") or {}).get("marks", []) or []:
        found += [("mark", str(mark.get("label", ""))), ("mark", str(mark.get("note", "")))]
    found += [("video", str(video.get("label_vi", ""))) for video in step.get("videos", []) or []]
    return found


def has_changes(document: Mapping[str, Any]) -> bool:
    return bool(document.get("drawing")) or bool(document.get("voice_id")) or any(
        step.get("texts") or step.get("photo") or step.get("closeup") or step.get("videos") for step in document.get("steps", []) or []
    )


def review_checks(document: Mapping[str, Any], missing_audio: int = 0) -> list[dict[str, Any]]:
    """Every check of one guide, in the order a reviewer reads them."""

    checks: list[dict[str, Any]] = []
    if not has_changes(document):
        checks.append(_check("REVIEW_NO_CHANGES", ERROR, "Chưa có thay đổi nào so với hướng dẫn gốc."))
    for step in document.get("steps", []) or []:
        index = step.get("step_index")
        for key, text in _texts(step):
            if _LINK.search(text) or _PHONE.search(text):
                checks.append(_check("REVIEW_CONTACT_IN_TEXT", ERROR,
                                     "Chữ trong bài không được có đường dẫn, email hay số điện thoại.", index))
            lowered = text.lower()
            if any(word in lowered for word in _FRIGHTENING):
                checks.append(_check("REVIEW_FRIGHTENING_WORD", WARN,
                                     "Có từ có thể làm bé sợ. Hãy xem lại cho bé 3 đến 6 tuổi.", index))
            if key in ("core_vi", "more_vi"):
                for sentence in clauses_of(text):
                    if len(sentence.split()) > MAX_WORDS_PER_SENTENCE:
                        checks.append(_check("REVIEW_SENTENCE_LONG", WARN,
                                             f"Có câu hơn {MAX_WORDS_PER_SENTENCE} từ. Câu ngắn dễ nghe hơn.", index))
                        break
        challenge = (step.get("texts") or {}).get("challenge_vi")
        if challenge and "?" not in challenge:
            checks.append(_check("REVIEW_CHALLENGE_NOT_QUESTION", WARN, "Thử thách nên là một câu hỏi cho bé.", index))
        photo = step.get("photo") or {}
        marks = photo.get("marks") or []
        if len(marks) > 1 and any(not str(mark.get("note", "")).strip() for mark in marks):
            checks.append(_check("REVIEW_MARK_WITHOUT_NOTE", WARN,
                                 "Vòng chưa có lời giải thích sẽ không được đọc khi giới thiệu từng bộ phận.", index))
    checks.extend(drawing_review(document.get("drawing")))
    if missing_audio:
        checks.append(_check("REVIEW_VOICE_MISSING", INFO,
                             f"{missing_audio} câu chưa có giọng đọc; app sẽ chỉ hiện chữ cho những câu đó."))
    return checks


def blocking(checks: Sequence[Mapping[str, Any]]) -> list[Mapping[str, Any]]:
    return [check for check in checks if check["level"] == ERROR]


__all__ = ["ERROR", "INFO", "WARN", "blocking", "has_changes", "review_checks"]
