"""Knowledge that travels with a drawing recipe (FEAT-113).

A guide pack is authored data: for every step of a recipe it says what the part is, what it does,
a short callout, and the sentences a voice reads. It also holds a knowledge base (``kb``) that a
later script writer can draw on. Nothing here knows files, HTTP, a model or a voice engine.
"""

from __future__ import annotations

import hashlib
import json
import unicodedata
from collections.abc import Mapping, Sequence
from typing import Any, Final

SCHEMA_VERSION: Final = "sketch2life.guide-pack.v1"
TOPICS: Final = ("animals", "transport", "professions")
STATUSES: Final = ("DRAFT", "APPROVED")

MAX_CALLOUT: Final = 60
MAX_CORE: Final = 120
MAX_MORE: Final = 220
MAX_CHALLENGE: Final = 160
MAX_FACT: Final = 170
MAX_FACTS: Final = 4
MAX_CLAUSE: Final = 100  # the voice engine reads one clause of this length at a time
MAX_CLAUSES_PER_CLIP: Final = 3
REGION_PADDING: Final = 3.0

_OVERVIEW_KEYS: Final = ("what_vi", "group_vi", "daily_life_vi", "safety_vi", "try_at_home_vi")
_CLOSING_KEYS: Final = ("ask_find_vi", "ask_recall_vi", "riddle_vi", "recap_vi")
_KB_COMMON: Final = (
    "identity",
    "classification",
    "parts",
    "vocabulary",
    "daily_life",
    "safety",
    "montessori",
    "questions",
    "script_hooks",
    "avoid",
)
_KB_BY_TOPIC: Final = {
    "animals": (
        "habitat",
        "diet",
        "young",
        "sounds_and_movement",
        "senses",
        "body_covering",
        "life_cycle",
    ),
    "transport": (
        "power",
        "carries",
        "where_it_goes",
        "who_operates",
        "how_it_works",
        "history",
    ),
    "professions": (
        "what_they_do",
        "tools",
        "workplace",
        "who_they_help",
        "skills",
        "uniform",
    ),
}


class GuidePackError(ValueError):
    def __init__(self, code: str, *, detail: str = "") -> None:
        self.code = code
        super().__init__(f"{code}: {detail}" if detail else code)


def canonical_bytes(raw: Mapping[str, Any]) -> bytes:
    """The bytes a review hash covers: the pack without its ``review`` block."""

    body = {key: value for key, value in raw.items() if key != "review"}
    return json.dumps(body, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def content_sha256(raw: Mapping[str, Any]) -> str:
    return hashlib.sha256(canonical_bytes(raw)).hexdigest()


def _text(value: Any) -> str:
    return unicodedata.normalize("NFC", value).strip() if isinstance(value, str) else ""


def _clauses(value: Any) -> list[str] | None:
    if not isinstance(value, Sequence) or isinstance(value, str):
        return None
    return [_text(item) for item in value]


def clip_text(clauses: Sequence[str]) -> str:
    """The words of one voice clip, as the player shows them."""

    return " ".join(part for part in clauses if part)


def clip_sha256(clauses: Sequence[str], voice: str) -> str:
    """Names the audio of a clip: a changed text or voice means a different file."""

    material = json.dumps([voice, list(clauses)], ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


def region_of(
    boxes: Sequence[tuple[float, float, float, float]], indices: Sequence[int] | None = None
) -> dict[str, float]:
    """The rectangle (on the 0 to 100 grid) round the chosen strokes of a step, with a little air."""

    chosen = [boxes[i] for i in indices] if indices else list(boxes)
    left = max(0.0, min(box[0] for box in chosen) - REGION_PADDING)
    top = max(0.0, min(box[1] for box in chosen) - REGION_PADDING)
    right = min(100.0, max(box[2] for box in chosen) + REGION_PADDING)
    bottom = min(100.0, max(box[3] for box in chosen) + REGION_PADDING)
    return {
        "x": round(left, 1),
        "y": round(top, 1),
        "w": round(right - left, 1),
        "h": round(bottom - top, 1),
    }


def _need_clip(codes: list[str], clauses: Any, where: str) -> None:
    parts = _clauses(clauses)
    if parts is None or not parts or any(not part for part in parts):
        codes.append(f"PACK_CLIP_MISSING:{where}")
        return
    if len(parts) > MAX_CLAUSES_PER_CLIP:
        codes.append(f"PACK_CLIP_TOO_LONG:{where}")
    if any(len(part) > MAX_CLAUSE for part in parts):
        codes.append(f"PACK_CLAUSE_TOO_LONG:{where}")


def _need_text(codes: list[str], value: Any, where: str, maximum: int | None = None) -> None:
    text = _text(value)
    if not text:
        codes.append(f"PACK_TEXT_MISSING:{where}")
    elif maximum is not None and len(text) > maximum:
        codes.append(f"PACK_TEXT_TOO_LONG:{where}")


def check_pack(
    raw: Mapping[str, Any],
    recipe_parts: Sequence[str],
    stroke_counts: Sequence[int],
    shared_source_ids: Sequence[str] = (),
) -> list[str]:
    """Every broken rule of a pack, stable order.

    ``recipe_parts`` and ``stroke_counts`` come from its recipe; ``shared_source_ids`` are the sources
    every pack may cite (the books and the unverified-draft marker).
    """

    codes: list[str] = []
    if raw.get("schema_version") != SCHEMA_VERSION:
        codes.append("PACK_SCHEMA_VERSION")
    topic = raw.get("topic_id")
    if topic not in TOPICS:
        codes.append("PACK_TOPIC_UNKNOWN")
    if raw.get("status") not in STATUSES:
        codes.append("PACK_STATUS_UNKNOWN")
    if not _text(raw.get("subject_id")):
        codes.append("PACK_SUBJECT_MISSING")

    overview = raw.get("overview")
    if not isinstance(overview, Mapping):
        codes.append("PACK_OVERVIEW_MISSING")
    else:
        for key in _OVERVIEW_KEYS:
            _need_text(codes, overview.get(key), f"overview.{key}", MAX_MORE)
        _need_clip(codes, overview.get("intro_say_vi"), "overview.intro_say_vi")

    steps = raw.get("steps")
    if not isinstance(steps, Sequence) or isinstance(steps, str):
        codes.append("PACK_STEPS_MISSING")
        steps = []
    if len(steps) != len(recipe_parts):
        codes.append("PACK_STEP_COUNT")
    for index, (step, part) in enumerate(zip(steps, recipe_parts, strict=False), start=1):
        where = f"steps[{index}]"
        if not isinstance(step, Mapping):
            codes.append(f"PACK_STEP_INVALID:{where}")
            continue
        if _text(step.get("part")) != part:
            codes.append(f"PACK_PART_MISMATCH:{where}")
        _need_text(codes, step.get("term_vi"), f"{where}.term_vi", 40)
        _need_text(codes, step.get("callout_vi"), f"{where}.callout_vi", MAX_CALLOUT)
        knowledge = step.get("knowledge")
        if not isinstance(knowledge, Mapping):
            codes.append(f"PACK_KNOWLEDGE_MISSING:{where}")
        else:
            _need_text(codes, knowledge.get("core_vi"), f"{where}.core_vi", MAX_CORE)
            _need_text(codes, knowledge.get("more_vi"), f"{where}.more_vi", MAX_MORE)
            _need_text(codes, knowledge.get("challenge_vi"), f"{where}.challenge_vi", MAX_CHALLENGE)
            facts = knowledge.get("facts_vi")
            if facts is not None and (
                not isinstance(facts, Sequence)
                or isinstance(facts, str)
                or len(facts) > MAX_FACTS
                or any(not _text(item) or len(_text(item)) > MAX_FACT for item in facts)
            ):
                codes.append(f"PACK_FACTS_INVALID:{where}")
        voice = step.get("voice")
        if not isinstance(voice, Mapping):
            codes.append(f"PACK_VOICE_MISSING:{where}")
        else:
            _need_clip(codes, voice.get("core"), f"{where}.voice.core")
            _need_clip(codes, voice.get("more"), f"{where}.voice.more")
        picked = step.get("highlight_strokes")
        if picked is not None and (
            not isinstance(picked, Sequence)
            or not picked
            or any(
                isinstance(i, bool) or not isinstance(i, int) or not 0 <= i < stroke_counts[index - 1]
                for i in picked
            )
        ):
            codes.append(f"PACK_HIGHLIGHT_INDEX:{where}")

    closing = raw.get("closing")
    if not isinstance(closing, Mapping):
        codes.append("PACK_CLOSING_MISSING")
    else:
        for key in _CLOSING_KEYS:
            _need_text(codes, closing.get(key), f"closing.{key}", MAX_MORE)
        _need_clip(codes, closing.get("say_vi"), "closing.say_vi")

    kb = raw.get("kb")
    if not isinstance(kb, Mapping):
        codes.append("PACK_KB_MISSING")
    elif topic in _KB_BY_TOPIC:
        for key in (*_KB_COMMON, *_KB_BY_TOPIC[topic]):
            if not kb.get(key):
                codes.append(f"PACK_KB_SECTION_MISSING:{key}")

    sources = raw.get("sources")
    own = {item.get("id") for item in sources if isinstance(item, Mapping)} if isinstance(sources, Sequence) else set()
    source_ids = own | set(shared_source_ids)
    if not source_ids:
        codes.append("PACK_SOURCES_MISSING")
    facts = raw.get("facts")
    if not isinstance(facts, Sequence) or isinstance(facts, str) or not facts:
        codes.append("PACK_FACTS_MISSING")
    else:
        for fact in facts:
            if not isinstance(fact, Mapping) or not _text(fact.get("text")):
                codes.append("PACK_FACT_INVALID")
            elif not set(fact.get("sources") or ()) <= source_ids or not fact.get("sources"):
                codes.append(f"PACK_FACT_SOURCE_UNKNOWN:{fact.get('id')}")

    review = raw.get("review") if isinstance(raw.get("review"), Mapping) else {}
    if raw.get("status") == "APPROVED" and not (
        review.get("reviewed_by")
        and review.get("reviewed_on")
        and review.get("approved_sha256") == content_sha256(raw)
    ):
        codes.append("PACK_APPROVED_WITHOUT_REVIEW")
    return list(dict.fromkeys(codes))


__all__ = [
    "MAX_CLAUSE",
    "SCHEMA_VERSION",
    "TOPICS",
    "GuidePackError",
    "canonical_bytes",
    "check_pack",
    "clip_sha256",
    "clip_text",
    "content_sha256",
    "region_of",
]
