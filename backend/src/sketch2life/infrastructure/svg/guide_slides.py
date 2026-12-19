"""Lesson slides built from a drawing-guide pack (FEAT-118).

The slides are made only from what the pack and the recipe already hold, so a teacher gets checked knowledge, the
photo credits and the drawing strokes without typing them. Nothing is saved here: the caller turns the slides into
normal presentation operations.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any, Final

from sketch2life.infrastructure.svg.guide_customization_store import published as published_customization
from sketch2life.infrastructure.svg.guide_pack_library import build_learning, pack_of, subject_ids_with_pack
from sketch2life.infrastructure.svg.recipe_guide import recipe_for_subject

AGE_GROUPS: Final = ("3_4", "5_6")
_MAX_POINTS: Final = 120
_AUTO_STEPS: Final = Path(__file__).resolve().parents[2] / "resources" / "guide_drawings" / "auto_steps.json"


@lru_cache(maxsize=1)
def _question_answers() -> dict[str, dict[str, str]]:
    path = Path(__file__).resolve().parents[2] / "resources" / "guide_packs" / "question_answers.json"
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _clip_text(value: str, limit: int) -> str:
    value = " ".join(str(value).split())
    return value if len(value) <= limit else value[: limit - 1].rstrip() + "…"


def _photo_credit(photo: dict[str, Any]) -> str:
    if photo.get("origin") == "illustration" or not (photo.get("author") or photo.get("license")):
        return "Hình minh họa của Sketch2Life"
    parts = [photo.get("author"), photo.get("license"), photo.get("source_url")]
    return _clip_text(", ".join(str(item) for item in parts if item), 300)


def _clip_credit(video: dict[str, Any]) -> str:
    parts = [video.get("author"), video.get("license"), video.get("source_url")]
    return _clip_text(", ".join(str(item) for item in parts if item), 300)


def _photo_block(photo: dict[str, Any], caption: str = "") -> dict[str, Any]:
    marks = [
        {
            "x": float(mark["x"]), "y": float(mark["y"]), "w": float(mark["w"]), "h": float(mark["h"]),
            "label": _clip_text(mark["label"], 40), "note": _clip_text(mark.get("note") or "", 200),
            **({"color": mark["color"]} if mark.get("color") else {}),
        }
        for mark in photo.get("marks", [])[:12]
    ]
    return {
        "type": "PHOTO", "photo_id": photo["photo_id"], "aspect": float(photo.get("aspect") or 1.0),
        "marks": marks, "caption": _clip_text(caption, 200), "credit": _photo_credit(photo),
    }


def _downsample(points: list[list[float]]) -> list[list[float]]:
    if len(points) <= _MAX_POINTS:
        return points
    step = (len(points) - 1) / (_MAX_POINTS - 1)
    return [points[round(index * step)] for index in range(_MAX_POINTS)]


def _auto_steps(subject_id: str) -> list[list[list[list[float]]]]:
    try:
        return json.loads(_AUTO_STEPS.read_text(encoding="utf-8")).get(subject_id, [])
    except (OSError, ValueError):
        return []


def _stroke_list(strokes: list[Any]) -> list[list[list[float]]]:
    shaped = [
        _downsample([[round(float(point[0]), 2), round(float(point[1]), 2)] for point in stroke])
        for stroke in strokes
        if len(stroke) >= 2
    ]
    return shaped[:24]


def _draw_block(subject_id: str) -> dict[str, Any] | None:
    """The strokes the Parent guide draws: the published drawing layer, else the picture split into steps, else the recipe."""

    layer = (published_customization(subject_id) or {}).get("drawing") or {}
    steps = [
        {"text": _clip_text(step.get("text") or step.get("part") or "", 300), "strokes": _stroke_list(step.get("strokes", []))}
        for step in layer.get("steps", [])[:12]
    ]
    if not steps:
        steps = [{"text": "", "strokes": _stroke_list(strokes)} for strokes in _auto_steps(subject_id)[:12]]
    if not steps:
        recipe = recipe_for_subject(subject_id)
        if recipe is None:
            return None
        steps = [
            {"text": _clip_text(step.instruction, 300), "strokes": _stroke_list([stroke.samples for stroke in step.strokes])}
            for step in recipe.steps[:12]
        ]
    steps = [step for step in steps if step["strokes"]]
    return {"type": "DRAW_STEPS", "steps": steps} if steps else None


def slide_set(subject_id: str, age_group: str = "3_4") -> dict[str, Any] | None:
    """The slides for one subject, or ``None`` when it has no pack."""

    pack = pack_of(subject_id)
    # The same layer the Parent guide shows: the words, photos and clips a teacher published over the built-in guide.
    learning = build_learning(subject_id, published_customization(subject_id))
    if pack is None or learning is None:
        return None
    group = age_group if age_group in AGE_GROUPS else "3_4"
    kb = pack["kb"]
    name = kb["identity"]["name_vi"]
    overview, closing = learning["overview"], learning["closing"]
    slides: list[dict[str, Any]] = []

    def add(title: str, layout: str, blocks: list[dict[str, Any]], notes: str = "", body: str = "") -> None:
        slides.append({
            "title": _clip_text(title, 200), "body_text": _clip_text(body, 2000), "layout": layout,
            "blocks": blocks[:8], "notes": _clip_text(notes, 1000),
        })

    add(
        f"Hôm nay mình vẽ {name}", "TITLE",
        [{"type": "BULLETS", "items": [_clip_text(overview["what_vi"], 300), _clip_text(overview["group_vi"], 300)]}],
        notes=" ".join(pack["overview"].get("intro_say_vi", [])), body=overview["what_vi"],
    )
    whole = learning["photo"]
    add(
        f"Quan sát {name}", "OBSERVE", [_photo_block(whole, "Con nhìn thấy những gì?"), {"type": "TEXT", "text": _clip_text(overview["daily_life_vi"], 1200)}],
        notes=f"Cho trẻ nhìn kỹ trước khi nói tên. {overview['try_at_home_vi']}", body=overview["daily_life_vi"],
    )
    for step in learning["steps"]:
        knowledge = step["knowledge"]
        photo = step.get("closeup") if step.get("closeup") and step["closeup"].get("photo_id") else step["photo"]
        if step.get("photo") and step["photo"].get("marks"):
            photo = step["photo"]
        blocks: list[dict[str, Any]] = [_photo_block(photo, step["callout_vi"]), {"type": "TEXT", "text": _clip_text(knowledge["core_vi"], 1200)}]
        if knowledge.get("facts_vi"):
            blocks.append({"type": "BULLETS", "items": [_clip_text(item, 300) for item in knowledge["facts_vi"][:4]]})
        if step.get("videos"):
            video = step["videos"][0]
            blocks.append({"type": "CLIP", "video_id": video["video_id"], "label": _clip_text(video.get("label_vi", ""), 120), "credit": _clip_credit(video)})
        asked = knowledge.get("challenge_vi", "")
        answer = knowledge.get("answer_vi", "")
        add(
            f"{step['term_vi'].capitalize()} của {name}", "PHOTO_TEXT", blocks,
            notes=f"{knowledge['more_vi']} Hỏi trẻ: {asked} Trả lời: {answer}".strip(), body=knowledge["core_vi"],
        )
    draw = _draw_block(subject_id)
    if draw:
        add(f"Cùng vẽ {name}", "DRAW_STEPS", [draw], notes="Bấm từng bước, cho trẻ vẽ theo bằng giấy và bút.", body=f"Vẽ {name} từng bước.")
    # Each question comes with its answer: the ones the steps already answer, else the written answers for the age questions.
    written = _question_answers().get(subject_id, {})
    answered = {" ".join(step["knowledge"]["challenge_vi"].split()): step["knowledge"].get("answer_vi", "") for step in learning["steps"] if step["knowledge"].get("challenge_vi")}
    asked: list[dict[str, str]] = []
    for text in [*kb["questions"][f"age_{group}"], closing["ask_recall_vi"], closing["ask_find_vi"]]:
        key = " ".join(text.split())
        if all(item["text"] != _clip_text(text, 300) for item in asked):
            answer = written.get(key) or answered.pop(key, "")
            asked.append({"text": _clip_text(text, 300), "answer": _clip_text(answer, 300)})
    asked = [item for item in asked if item["answer"]]  # a question without its answer would leave the teacher guessing
    for text, answer in answered.items():
        if answer and len(asked) < 6:
            asked.append({"text": _clip_text(text, 300), "answer": _clip_text(answer, 300)})
    age_name = "3–4 tuổi" if group == "3_4" else "5–6 tuổi"
    add(f"Câu hỏi cho trẻ {age_name}", "QUESTIONS", [{"type": "QUESTIONS", "items": asked[:8]}], notes="Chờ trẻ trả lời rồi mới nói tiếp.", body="Câu hỏi cho trẻ")
    if kb.get("vocabulary"):
        add(
            "Từ mới", "VOCAB",
            [{"type": "VOCAB", "items": [{"term": _clip_text(item["term"], 60), "plain": _clip_text(item["plain_vi"], 300)} for item in kb["vocabulary"][:12]]}],
            notes="Đọc từng từ, cho trẻ nhắc lại.", body="Từ mới",
        )
    safety: list[str] = []
    for text in [overview["safety_vi"], *kb.get("safety", [])]:
        # The overview sentence is often the first sentence of a longer note: show the longer one only.
        text = text.strip()
        if not text or any(text in other for other in safety):
            continue
        safety = [other for other in safety if other not in text]
        safety.append(text)
    safety = [_clip_text(item, 300) for item in safety]
    add("Lưu ý an toàn", "SAFETY", [{"type": "SAFETY", "items": safety[:8]}], notes="Nhắc trẻ trước khi chơi với con vật thật.", body=overview["safety_vi"])
    add(
        "Ôn lại", "TEXT",
        [{"type": "TEXT", "text": _clip_text(closing["recap_vi"], 1200)}, {"type": "TEXT", "text": _clip_text("Câu đố: " + closing["riddle_vi"], 1200)}],
        notes="Cho trẻ đoán câu đố trước khi tiết lộ.", body=closing["recap_vi"],
    )
    return {"subject_id": subject_id, "name_vi": name, "age_group": group, "slides": slides}


def subjects() -> list[dict[str, str]]:
    """The subjects a teacher can build slides for."""

    result = []
    for subject_id in subject_ids_with_pack():
        pack = pack_of(subject_id)
        if pack is not None:
            result.append({"subject_id": subject_id, "name_vi": pack["kb"]["identity"]["name_vi"]})
    return result


def _lines(value: str, limit: int = 300) -> list[str]:
    return [_clip_text(line.strip(" -•\t"), limit) for line in str(value).splitlines() if line.strip(" -•\t")]


def lesson_slide_set(lesson: dict[str, Any]) -> dict[str, Any]:
    """The slides a parent sees for a lesson: the lesson, the drawing guide of its subject, then its activities.

    Teacher notes are left out; they belong to the teacher.
    """

    from sketch2life.infrastructure.svg.recipe_guide import find_recipe

    slides: list[dict[str, Any]] = []

    def add(title: str, layout: str, blocks: list[dict[str, Any]]) -> None:
        slides.append({"title": _clip_text(title, 200), "layout": layout, "blocks": blocks[:8]})

    objectives = [_clip_text(item, 300) for item in lesson.get("objectives", []) if str(item).strip()][:12]
    add(lesson["title"], "TITLE", [{"type": "BULLETS", "items": objectives}] if objectives else [])
    recipe = find_recipe([lesson.get("drawing_subject", ""), lesson.get("topic", "")])
    built = slide_set(recipe.subject_id) if recipe is not None else None
    if built is not None:
        slides.extend({key: slide[key] for key in ("title", "layout", "blocks")} for slide in built["slides"][1:])
    else:
        steps = _lines(lesson.get("drawing_steps_text", ""))
        if steps:
            add("Các bước vẽ", "TEXT", [{"type": "BULLETS", "items": steps[:12]}])
    notes = str(lesson.get("subject_learning_notes") or "").strip()
    if notes:
        add("Trò chuyện cùng bé", "TEXT", [{"type": "TEXT", "text": _clip_text(notes, 1200)}])
    if lesson.get("script_following_allowed") and str(lesson.get("script_direction") or "").strip():
        add("Gợi ý kể chuyện", "TEXT", [{"type": "TEXT", "text": _clip_text(lesson["script_direction"], 1200)}])
    for activity in lesson.get("activities", []):
        blocks: list[dict[str, Any]] = [{"type": "TEXT", "text": _clip_text(activity["objective"], 1200)}]
        if _lines(activity.get("materials_text", "")):
            blocks.append({"type": "BULLETS", "items": ["Vật liệu: " + item for item in _lines(activity["materials_text"])][:12]})
        instructions = _lines(activity.get("instructions_text", ""))
        if instructions:
            blocks.append({"type": "BULLETS", "items": instructions[:12]})
        if _lines(activity.get("safety_notes", "")):
            blocks.append({"type": "SAFETY", "items": _lines(activity["safety_notes"])[:8]})
        add(activity["title"], "TEXT", blocks)
    return {
        "lesson_id": lesson["lesson_id"],
        "subject_id": recipe.subject_id if built is not None and recipe is not None else None,
        "slides": slides,
    }
