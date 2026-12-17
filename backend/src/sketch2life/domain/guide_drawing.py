"""The drawing steps a teacher may define for a subject (FEAT-113, amendment 6).

A ``drawing`` is an optional layer of a guide document: the strokes of the picture split into steps, in a 0-100 square.
Pure rules only; nothing here knows files or HTTP.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any, Final

MIN_STEPS: Final = 8
MAX_STEPS: Final = 14
MAX_STROKES_PER_STEP: Final = 40
MAX_POINTS: Final = 80
MAX_PART: Final = 40
MAX_TEXT: Final = 120
MAX_WORDS: Final = 12


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def check_drawing(drawing: Any) -> list[str]:
    """Every broken limit of a drawing layer, stable order. ``None`` (no layer) is fine."""

    if drawing is None:
        return []
    codes: list[str] = []
    steps = drawing.get("steps") if isinstance(drawing, Mapping) else None
    if not isinstance(steps, Sequence) or isinstance(steps, str):
        return ["CUSTOM_DRAWING_INVALID"]
    if len(steps) > MAX_STEPS:
        codes.append("CUSTOM_DRAWING_TOO_MANY_STEPS")
    for number, step in enumerate(steps, start=1):
        where = f"drawing.steps[{number}]"
        if not isinstance(step, Mapping):
            codes.append(f"CUSTOM_DRAWING_STEP_INVALID:{where}")
            continue
        for key, limit in (("part", MAX_PART), ("text", MAX_TEXT)):
            value = step.get(key, "")
            if not isinstance(value, str) or len(value.strip()) > limit:
                codes.append(f"CUSTOM_DRAWING_TEXT:{where}.{key}")
        strokes = step.get("strokes")
        if not isinstance(strokes, Sequence) or isinstance(strokes, str) or len(strokes) > MAX_STROKES_PER_STEP:
            codes.append(f"CUSTOM_DRAWING_STROKES:{where}")
            continue
        for stroke in strokes:
            ok = isinstance(stroke, Sequence) and not isinstance(stroke, str) and 2 <= len(stroke) <= MAX_POINTS
            ok = ok and all(
                isinstance(p, Sequence) and len(p) == 2 and all(_is_number(c) and 0 <= c <= 100 for c in p) for p in stroke
            )
            if not ok:
                codes.append(f"CUSTOM_DRAWING_POINTS:{where}")
                break
    return list(dict.fromkeys(codes))


def drawing_review(drawing: Mapping[str, Any] | None) -> list[dict[str, Any]]:
    """Review checks for the drawing layer (an ``error`` blocks sending and publishing)."""

    if not drawing:
        return []
    steps = drawing.get("steps") or []
    checks: list[dict[str, Any]] = []
    if len(steps) < MIN_STEPS:
        checks.append({"code": "REVIEW_DRAWING_FEW_STEPS", "level": "error", "step_index": None,
                       "message_vi": f"Cần ít nhất {MIN_STEPS} bước vẽ cho bé 3 đến 6 tuổi."})
    for number, step in enumerate(steps, start=1):
        if not step.get("strokes"):
            checks.append({"code": "REVIEW_DRAWING_EMPTY_STEP", "level": "error", "step_index": number,
                           "message_vi": "Có bước vẽ đang trống."})
        if len(str(step.get("text", "")).split()) > MAX_WORDS:
            checks.append({"code": "REVIEW_DRAWING_TEXT_LONG", "level": "warn", "step_index": number,
                           "message_vi": f"Lời hướng dẫn nên không quá {MAX_WORDS} từ."})
    return checks


__all__ = ["check_drawing", "drawing_review"]
