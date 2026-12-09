"""Offline checks for the narration and visible staging of a five-scene plot."""
from __future__ import annotations

import re
from collections import Counter
from collections.abc import Mapping
from typing import Any

import learning_story as ls

from story_writer.prompts import prompt_text

NAMES = ("Mít", "Bông", "Cốm", "Kem", "Na", "Mây", "Bim", "Su")
# Narration-side aliases from the backend layer_stage place vocabulary. The worker
# image ships standalone and does not include the backend package.
_PLACE_WORDS = {
    "dưới biển": "water", "đại dương": "water", "biển": "water", "dưới nước": "water",
    "ao": "pond", "hồ": "pond", "đầm": "pond",
    "rừng": "forest", "trang trại": "farm", "nông trại": "farm", "sân": "farm",
    "vườn": "garden", "đồng cỏ": "meadow", "cánh đồng": "meadow", "bãi cỏ": "meadow",
    "con đường": "road", "đường phố": "road", "phố": "road", "mặt đường": "road",
    "bầu trời": "sky", "trong phòng": "room", "trong nhà": "room", "căn phòng": "room",
}
_THINGS = {
    "bóng bay": "balloon", "quả bóng": "ball", "cây cầu": "bridge", "con thuyền": "boat",
    "cổng": "gate", "hàng rào": "fence", "cửa sổ": "window", "bông hoa": "flower",
    "tảng đá": "rock", "hòn đá": "rock", "cái cây": "tree", "ngôi nhà": "house",
    "đám bèo": "lily pad", "rong xanh": "weed", "chiếc cốc": "cup",
}
_MOTION = re.compile(
    r"\b(?:đi vào|đi ra|đi qua|đi dọc|đi đến|chạy|bơi|bay|lăn|bước|tiến qua|"
    r"xuất hiện|dừng lại|nhấp nhô|lắc lư|vẫy đuôi)\b"
)
_SENTENCE = re.compile(r"(?<=[.!?…])\s+")
_QUALITY_REVIEWER = (
    prompt_text("reviewer", "quality_system")
)
_QUALITY_RUBRIC = (
    prompt_text("reviewer", "quality_rubric")
)


def review_plot(context: Mapping[str, Any], generate_json: ls.GenerateJson) -> dict[int, str]:
    """Read one verdict per scene. A malformed review cannot authorize a rewrite."""

    fields = {f"scene_{scene['scene']}": ls._string(200) for scene in context["scenes"]}
    answer = ls._load(generate_json(_QUALITY_REVIEWER, _QUALITY_RUBRIC + ls._data_block(context),
                                    ls._object({"quality": ls._object(fields)}), 700))
    verdicts = answer.get("quality")
    if set(answer) != {"quality"} or not isinstance(verdicts, dict) or set(verdicts) != set(fields):
        raise ls.LearningStoryError("LEARNING_QUALITY_REVIEW_INVALID")
    result = {}
    for key, suggestion in verdicts.items():
        if (not isinstance(suggestion, str) or not 1 <= len(suggestion.strip()) <= 200
                or ls.foreign_letters(suggestion)
                or (suggestion.strip().casefold() != "pass" and len(ls._words(suggestion)) < 4)):
            raise ls.LearningStoryError("LEARNING_QUALITY_REVIEW_INVALID")
        result[int(key.removeprefix("scene_"))] = suggestion.strip()
    return result


def _mentions(text: str, word: str) -> bool:
    return bool(word and re.search(rf"\b{re.escape(word)}\b", text))


def lint_story(
    story: Mapping[str, Any], learning: Mapping[str, Any], *, adult_name: str = "",
    allow_shared_place: bool = True,
) -> dict[int, set[str]]:
    """Return findings by scene index (zero for story-wide), allowing the validated adult name."""
    issues: dict[int, set[str]] = {}

    def flag(index: int, code: str) -> None:
        issues.setdefault(index, set()).add(code)

    name = ls._normal(str(story.get("character_name") or ""))
    if not name and (title := ls._normal(str(story.get("title") or ""))).startswith("chuyến đi của "):
        name = title.removeprefix("chuyến đi của ")
    subject = ls._normal(str(story.get("subject") or ""))
    from story_writer.kinds import _subject_kind

    # A plant is described as the real thing and has no character name.
    observed = not name and _subject_kind(subject) == "plant"
    if (not observed and name not in {ls._normal(item) for item in NAMES}
            and not (adult_name and name == ls._normal(adult_name))):
        flag(0, "NAME")
    multiword_name = re.compile(rf"\b{re.escape(name)}\b") if " " in name else None
    directions = learning["scenes"]
    by_id = {fact["id"]: fact["text"] for fact in learning["facts"] if "id" in fact}
    if len(learning["facts"]) < 2:
        flag(0, "FACTS")
    backgrounds: dict[str, list[int]] = {}
    descriptions: dict[str, list[int]] = {}
    openings: dict[tuple[str, ...], list[int]] = {}
    total = 0
    for scene, entry in zip(story["scenes"], directions, strict=True):
        index = entry["scene_index"]
        narration = ls._normal(scene["narration"])
        words = narration.split()
        total += len(words)
        if len(words) < 18:
            flag(index, "THIN")
        direction = entry.get("direction") or {}
        background = ls._normal(direction.get("background_en") or entry.get("setting_en") or "")
        stage = entry.get("stage") or {}
        place = stage.get("place")
        # Aquatic scenes share renderer place kinds while depicting distinct settings.
        location = place if place not in ("water", "pond") or _mentions(background, "lake") else background
        backgrounds.setdefault(location or background, []).append(index)
        descriptions.setdefault(background, []).append(index)
        visible = " ".join([background, *(prop["name_en"].lower() for prop in direction.get("props", ()))])
        spoken_facts = entry.get("spoken_facts", (
            by_id.get(entry.get("fact_id"), ""), by_id.get(entry.get("also_fact_id"), ""),
        ))
        facts = {ls._normal(fact) for fact in spoken_facts}
        sentences = [sentence for sentence in _SENTENCE.split(narration) if sentence not in facts]
        text = " ".join(sentences)
        if subject:
            text = re.sub(rf"\b{re.escape(subject)}\b", " ", text)
        if any(kind != place and _mentions(text, word) for word, kind in _PLACE_WORDS.items()):
            flag(index, "PLACE")
        for word, english in _THINGS.items():
            if _mentions(text, word) and not re.search(rf"\b{re.escape(english)}s?\b", visible):
                flag(index, "THING")
        for sentence in sentences:
            motion_text = sentence
            for thing in _THINGS:
                motion_text = re.sub(rf"\b{re.escape(thing)}\b", " ", motion_text)
            if _MOTION.search(motion_text) and not any(_mentions(sentence, actor) for actor in (name, subject)):
                flag(index, "MOTION")
        opening_text = multiword_name.sub("_", narration) if multiword_name else narration
        opening = tuple(re.findall(r"\w+", opening_text)[:4])
        openings.setdefault(opening, []).append(index)
    if not allow_shared_place and min(len(backgrounds), len(descriptions)) < len(directions):
        flag(0, "BACKGROUNDS")
        for indices in (*backgrounds.values(), *descriptions.values()):
            if len(indices) > 1:
                for index in indices:
                    flag(index, "BACKGROUNDS")
    if total < 95:
        flag(0, "THIN")
    for indices in openings.values():
        if len(indices) > 2:
            for index in indices:
                flag(index, "OPENING")
    return issues
