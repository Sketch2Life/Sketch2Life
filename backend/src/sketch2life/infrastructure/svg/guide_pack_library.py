"""The guide packs beside the drawing recipes, and the ``learning`` block built from one (FEAT-113).

A pack is read once, checked against its recipe and the pack rules, and never served when it
breaks one: the same fail-closed rule the recipes follow.
"""

from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any, Final

from sketch2life.contracts.schemas.guide_learning import GuideLearningV1
from sketch2life.domain.drawing_recipe import Recipe
from sketch2life.domain.guide_customization import clauses_of, embed_url, parse_video_link
from sketch2life.domain.guide_voices import known as voice_known
from sketch2life.domain.guide_pack import (
    GuidePackError,
    check_pack,
    clip_sha256,
    clip_text,
    region_of,
)
from sketch2life.infrastructure.svg import guide_gemini
from sketch2life.infrastructure.svg.guide_illustration import illustration_id, places, raw_box, ring_colors
from sketch2life.infrastructure.svg.recipe_guide import recipe_for_subject

PACK_DIRECTORY: Final = Path(__file__).resolve().parents[2] / "resources" / "guide_packs"
# The voice every clip is recorded with; a different voice is a different clip file.
VOICE_ID: Final = "vieneu-v3-turbo/hai-dang"


@lru_cache(maxsize=1)
def _shared_source_ids() -> tuple[str, ...]:
    raw = json.loads((PACK_DIRECTORY / "_sources.json").read_text(encoding="utf-8"))
    return tuple(item["id"] for item in raw)


@lru_cache(maxsize=1)
def _photos() -> dict[str, dict[str, str]]:
    path = PACK_DIRECTORY / "_photos.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}


@lru_cache(maxsize=1)
def _videos() -> dict[str, dict[str, Any]]:
    path = PACK_DIRECTORY / "_videos.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}


def _boxes(recipe: Recipe, step_index: int) -> list[tuple[float, float, float, float]]:
    boxes = []
    for stroke in recipe.steps[step_index].strokes:
        xs = [point[0] for point in stroke.samples]
        ys = [point[1] for point in stroke.samples]
        boxes.append((min(xs), min(ys), max(xs), max(ys)))
    return boxes


@lru_cache(maxsize=1)
def _library() -> dict[str, dict[str, Any]]:
    packs: dict[str, dict[str, Any]] = {}
    answers = json.loads((PACK_DIRECTORY / "answers.json").read_text(encoding="utf-8"))  # what the child is told after each challenge
    for path in sorted(PACK_DIRECTORY.glob("vi.*.pack.json")):
        raw = json.loads(path.read_text(encoding="utf-8"))
        recipe = recipe_for_subject(str(raw.get("subject_id", "")))
        if recipe is None:
            raise GuidePackError("PACK_RECIPE_MISSING", detail=path.name)
        broken = check_pack(
            raw,
            [step.part for step in recipe.steps],
            [len(step.strokes) for step in recipe.steps],
            _shared_source_ids(),
        )
        if broken:
            raise GuidePackError(broken[0], detail=path.name)
        for step in raw["steps"]:
            if step.get("photo") and step["photo"] not in _photos():
                raise GuidePackError("PACK_PHOTO_UNKNOWN", detail=f"{path.name}:{step['photo']}")
            for video_id in step.get("videos", []):
                if video_id not in _videos():
                    raise GuidePackError("PACK_VIDEO_UNKNOWN", detail=f"{path.name}:{video_id}")
        given = answers.get(recipe.subject_id, [])
        if len(given) != len(raw["steps"]):
            raise GuidePackError("PACK_ANSWERS_MISSING", detail=path.name)
        for step, answer in zip(raw["steps"], given, strict=True):
            step["knowledge"]["answer_vi"] = answer
        packs[recipe.subject_id] = raw
    return packs


@lru_cache(maxsize=1)
def voices() -> tuple[dict[str, str], ...]:
    """The voices a guide may be read in, from ``resources/guide_voices.json``."""

    path = PACK_DIRECTORY.parent / "guide_voices.json"
    return tuple(json.loads(path.read_text(encoding="utf-8")))


@lru_cache(maxsize=1)
def cloud_voices() -> tuple[dict[str, str], ...]:
    """The voices that can only be listened to now (cloud), never used for the saved clips: ``resources/guide_voices_preview.json``."""

    return tuple(json.loads((PACK_DIRECTORY.parent / "guide_voices_preview.json").read_text(encoding="utf-8")))


def voice_of(customization: dict[str, Any] | None) -> str:
    """The voice a guide is read in: the author's choice, else the one the admin set for the system, else the built-in one."""

    from sketch2life.infrastructure.svg.guide_customization_store import default_voice  # late: the store needs no pack

    for candidate in ((customization or {}).get("voice_id"), default_voice(), VOICE_ID):
        if voice_known(candidate, voices()):
            return str(candidate)
    return VOICE_ID


def subject_ids_with_pack() -> tuple[str, ...]:
    return tuple(sorted(_library()))


def pack_of(subject_id: str) -> dict[str, Any] | None:
    """The checked pack of a subject (a copy), for readers that need its knowledge base; ``None`` when it has none."""

    raw = _library().get(subject_id)
    return json.loads(json.dumps(raw)) if raw is not None else None


def _sentences(text: str) -> list[str]:
    parts = [part.strip() for part in re.split(r"(?<=[.!?])\s+", text) if part.strip()]
    return parts[:3]


def _tour(photo: dict[str, Any] | None, voice: str = VOICE_ID) -> list[dict[str, Any]]:
    """The circled parts to explain one after another; a lone part is already told by the step clip."""

    stops: list[dict[str, Any]] = []
    for mark in (photo or {}).get("marks", []):
        if mark.get("note") and all(stop["label"] != mark["label"] for stop in stops):
            stops.append({"label": mark["label"], "clip": _clip(_sentences(mark["note"]), voice)})
    return stops if len(stops) > 1 else []


def _clip(clauses: list[str], voice: str = VOICE_ID) -> dict[str, Any]:
    return {
        "clip_id": clip_sha256(clauses, voice),
        "text": clip_text(clauses),
        "clauses": list(clauses),
    }


def builtin_photo_ids() -> tuple[str, ...]:
    """The 2D illustrations a guide step may show: one per subject with a pack."""

    return tuple(illustration_id(subject_id) for subject_id in subject_ids_with_pack()) + guide_gemini.all_photo_ids()


def step_count(subject_id: str) -> int:
    recipe = recipe_for_subject(subject_id)
    return len(recipe.steps) if recipe else 0


def _illustration_block(subject_id: str) -> dict[str, Any]:
    return {
        "photo_id": illustration_id(subject_id), "title": "Hình minh họa", "origin": "illustration", "aspect": 1.0,
        "marks": [],
    }


def _sub_parts(subject_id: str, index: int, count: int) -> list[int]:
    """The other steps whose part lies inside this step's part (the eyes, nose and mouth inside the head)."""

    own = raw_box(subject_id, index)
    if own is None:
        return []
    found = []
    for other in range(count):
        box = raw_box(subject_id, other)
        if other == index or box is None or box[2] * box[3] > 0.6 * own[2] * own[3]:
            continue
        centre = box[0] + box[2] / 2, box[1] + box[3] / 2
        if own[0] <= centre[0] <= own[0] + own[2] and own[1] <= centre[1] <= own[1] + own[3]:
            found.append(other)
    return found[:7]


def _ring(label: str, note: str, box: tuple[float, float, float, float]) -> dict[str, Any]:
    x, y, w, h = box
    return {"label": label[:40], "note": note[:140], "x": x, "y": y, "w": w, "h": h}


def _illustration_step(subject_id: str, index: int, entries: list[dict[str, Any]]) -> tuple[dict[str, Any], list[dict[str, Any]], dict[str, Any] | None]:
    """The whole picture with the step's part circled, the parts told one by one, and the close-up of the part (amendment 10).

    The circle sits on the whole picture the child is drawing, so the child sees where the part is; the close-up shows what it looks
    like and carries no circle. A step whose part holds the parts of two or more later steps (the head holds eyes, nose and mouth)
    circles each of them and reads each one's own clip, which already exists as that step's core clip.
    """

    entry = entries[index]
    block = _illustration_block(subject_id)
    close_up = guide_gemini.photo_id(subject_id, index)
    closeup = {"photo_id": close_up, "title": "Ảnh nhìn gần", "origin": "illustration", "aspect": 1.0, "marks": []} if close_up else None
    own = places(subject_id, index)
    if not own:
        return block, [], closeup
    label = entry["term_vi"][:40]
    marks = [_ring(label, "", box) for box in own]
    tour: list[dict[str, Any]] = []
    seen = {label}
    subs = []
    for other in _sub_parts(subject_id, index, len(entries)):
        name = entries[other]["term_vi"][:40]
        if name not in seen:
            seen.add(name)
            subs.append(entries[other])
    if len(subs) >= 2:
        extra = [(sub, places(subject_id, sub["step_index"] - 1)) for sub in subs]
        while len(marks) + sum(len(boxes) for _, boxes in extra) > 8:  # a picture holds up to eight rings
            extra.pop()
        if len(extra) >= 2:
            tour = [{"label": label, "clip": entry["voice"]["core"]}]
            marks[0]["note"] = entry["knowledge"]["core_vi"][:140]
            for sub, boxes in extra:
                name = sub["term_vi"][:40]
                for number, box in enumerate(boxes):
                    marks.append(_ring(name, sub["knowledge"]["core_vi"] if number == 0 else "", box))
                tour.append({"label": name, "clip": sub["voice"]["core"]})
    parts: dict[str, list[tuple[float, float, float, float]]] = {}
    for mark in marks:
        parts.setdefault(mark["label"], []).append((mark["x"], mark["y"], mark["w"], mark["h"]))
    colors = ring_colors(subject_id, parts)  # a ring must show on the picture: no orange ring on the orange cat
    block["marks"] = [{**mark, "color": colors[mark["label"]]} for mark in marks]
    return block, tour, closeup


def _customized(entry: dict[str, Any], custom: dict[str, Any], uploads: dict[str, Any], voice: str = VOICE_ID) -> dict[str, Any]:
    """Lay one step of a teacher's customisation over the built-in step."""

    texts = custom.get("texts") or {}
    for key in ("term_vi", "callout_vi"):
        if key in texts:
            entry[key] = texts[key]
    knowledge = entry["knowledge"]
    for key in ("core_vi", "more_vi", "challenge_vi", "answer_vi"):
        if key in texts:
            knowledge[key] = texts[key]
    for key, slot in (("core_vi", "core"), ("more_vi", "more"), ("challenge_vi", "challenge"), ("answer_vi", "answer")):
        if key in texts:
            entry["voice"][slot] = _clip(clauses_of(texts[key]), voice)
    photo = custom.get("photo")
    if photo:
        photo_id = photo["photo_id"]
        base = (
            {"title": "Hình minh họa", "origin": "illustration", "aspect": 1.0}
            if photo_id.startswith(("ill_", guide_gemini.PREFIX))
            else {**uploads[photo_id], "origin": "teacher"}
        )
        meta = {key: value for key, value in base.items() if key not in ("marks", "focus")}
        meta["marks"] = [dict(mark) for mark in photo.get("marks", [])]
        if photo.get("focus"):
            meta["focus"] = dict(photo["focus"])
        elif base.get("focus"):
            meta["focus"] = dict(base["focus"])
        entry["photo"] = {"photo_id": photo_id, **meta}
        entry["tour"] = _tour(meta, voice)
        if not photo_id.startswith("ill_"):  # a single picture with its own rings, as older drafts have it: no whole picture beside it
            entry["closeup"] = None
    closeup = custom.get("closeup")
    if closeup:
        close_id = closeup["photo_id"]
        shown = (
            {"title": "Ảnh nhìn gần", "origin": "illustration", "aspect": 1.0}
            if close_id.startswith(("ill_", guide_gemini.PREFIX))
            else {**uploads[close_id], "origin": "teacher"}
        )
        entry["closeup"] = {"photo_id": close_id, **{key: value for key, value in shown.items() if key not in ("marks", "focus")}, "marks": []}
    embeds = []
    for video in custom.get("videos", []):
        provider, ref = parse_video_link(video["url"]) or ("", "")
        if provider:
            embeds.append({
                "provider": provider,
                "video_ref": ref,
                "label_vi": video["label_vi"],
                "start": video.get("start", 0),
                "end": video["end"],
                "embed_url": embed_url(provider, ref, video.get("start", 0), video["end"]),
            })
    if embeds:
        entry["embeds"] = embeds
    return entry


def build_learning(subject_id: str, customization: dict[str, Any] | None = None) -> dict[str, Any] | None:
    """The ``learning`` block for a subject, or ``None`` when it has no pack.

    ``customization`` is a teacher's published layer; it is applied over the built-in steps.
    """

    raw = _library().get(subject_id)
    recipe = recipe_for_subject(subject_id)
    if raw is None or recipe is None:
        return None
    voice = voice_of(customization)
    entries = []
    for index, step in enumerate(raw["steps"]):
        boxes = _boxes(recipe, index)
        entries.append({
            "step_index": index + 1,
            "term_vi": step["term_vi"],
            "callout_vi": step["callout_vi"],
            "region": region_of(boxes, step.get("highlight_strokes")),
            "knowledge": dict(step["knowledge"]),
            "voice": {
                "core": _clip(step["voice"]["core"], voice),
                "more": _clip(step["voice"]["more"], voice),
                "challenge": _clip(clauses_of(step["knowledge"]["challenge_vi"]), voice),
                "answer": _clip(clauses_of(step["knowledge"]["answer_vi"]), voice),
            },
            "videos": [
                {"video_id": video_id, **{key: value for key, value in _videos()[video_id].items() if key != "subject"}}
                for video_id in step.get("videos", [])
            ],
        })
    by_index = {item["step_index"]: item for item in (customization or {}).get("steps", [])}
    steps = []
    for index, entry in enumerate(entries):
        entry = {**entry, "knowledge": dict(entry["knowledge"]), "voice": dict(entry["voice"])}
        entry["photo"], entry["tour"], entry["closeup"] = _illustration_step(subject_id, index, entries)
        if index + 1 in by_index:
            entry = _customized(entry, by_index[index + 1], (customization or {}).get("uploads") or {}, voice)
        steps.append(entry)
    overview = raw["overview"]
    closing = raw["closing"]
    block = {
        "subject_id": subject_id,
        "topic_id": raw["topic_id"],
        "review_status": raw["status"],
        "voice_id": voice,
        "overview": {
            **{key: overview[key] for key in (
                "what_vi", "group_vi", "daily_life_vi", "safety_vi", "try_at_home_vi"
            )},
            "intro": _clip(overview["intro_say_vi"], voice),
        },
        "steps": steps,
        "closing": {
            **{key: closing[key] for key in (
                "ask_find_vi", "ask_recall_vi", "riddle_vi", "recap_vi"
            )},
            "say": _clip(closing["say_vi"], voice),
        },
    }
    block["photo"] = _illustration_block(subject_id)
    return GuideLearningV1.model_validate(block).model_dump(mode="json")


def all_clips(subject_id: str, customization: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    """Every clip of a subject's guide, in reading order, for the voice renderer."""

    block = build_learning(subject_id, customization)
    if block is None:
        return []
    clips = [block["overview"]["intro"]]
    for step in block["steps"]:
        clips += [step["voice"][slot] for slot in ("core", "more", "challenge", "answer")]
        clips += [stop["clip"] for stop in step["tour"]]
    clips.append(block["closing"]["say"])
    unique: dict[str, dict[str, Any]] = {}
    for clip in clips:  # a tour stop may reuse the core clip of another step: one recording serves both
        unique.setdefault(clip["clip_id"], clip)
    return list(unique.values())


__all__ = ["VOICE_ID", "cloud_voices", "voice_of", "voices", "all_clips", "build_learning", "builtin_photo_ids", "step_count", "subject_ids_with_pack"]
