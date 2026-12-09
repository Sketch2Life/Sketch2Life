"""Observation mode: a drawn plant is described as the real thing, not told as a character.

Montessori keeps reality and fantasy apart for ages three to six, so a tree or a flower gets no
name, no wish, no journey and no invented weather. Five scenes name the real parts the child can
see or touch and end with an invitation to look. Every sentence is built by code from the subject
word, the parts named by the drawing evidence or the lesson text, and the verified scene facts.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import learning_story as ls

from story_writer.checks import _count, _says
from story_writer.kinds import _nonliving, _subject_kind
from story_writer.plan import STORY_KEYS, _Plan

BACKGROUND = "A small sunny garden with soft green grass."

_EVIDENCE_FIELDS = (
    "topic", "lesson_direction", "lesson_subject_learning_notes", "adult_confirmed_idea",
    "rewrite_instruction", "adult_rewrite_hint",
)


def _core(plan: _Plan) -> str:
    return ls._subject_names(plan.subject)[0]


def observes(plan: _Plan) -> bool:
    """A Vietnamese tree or flower subject in a five-scene story."""

    core = _core(plan)
    return (
        _subject_kind(plan.subject) == "plant"
        and not _nonliving(plan.subject)
        and core.split()[:1] in (["cây"], ["hoa"], ["bông"])
        and plan.block["scene_count"] == 5
    )


def _noun(plan: _Plan) -> str:
    core = _core(plan)
    if core == "cây":
        return "cái cây"
    return f"bông {core}" if core.startswith("hoa") else core


def _evidence(plan: _Plan) -> str:
    said = [plan.subject, *map(str, plan.data.get("visible_features") or ())]
    said += [str(plan.data.get(field) or "") for field in _EVIDENCE_FIELDS]
    said += [fact["text"] for facts in plan.assigned for fact in facts]
    return ls._normal(" ".join(said))


def _tree_lines(noun: str, seen: Any) -> list[list[str]]:
    upper = noun[:1].upper() + noun[1:]
    brown = " nâu" if seen("nâu") else ""
    green = " xanh" if seen("xanh") else ""
    bark = seen("vỏ") or seen("sần sùi")
    leaves = seen("lá") or seen("tán")
    return [
        [f"Đây là một {noun}.", f"{upper} mọc lên từ mặt đất."],
        [f"Phần{brown} này là thân cây.", f"Thân cây giúp {noun} đứng vững."],
        ["Vỏ cây bọc bên ngoài thân cây.", "Sờ vào vỏ cây thấy sần sùi."] if bark
        else [f"{upper} đứng yên một chỗ.", f"Con hãy nhìn {noun} thật kỹ."],
        [f"Tán lá{green} nằm phía trên thân cây.", f"{upper} có rất nhiều lá."] if leaves
        else [f"Phần cao nhất là ngọn của {noun}.", "Ngọn cây nằm phía trên thân cây."],
        [f"Con ơi, hãy tìm đường vân trên vỏ của {noun} nhé." if bark
         else f"Con ơi, hãy tìm phần thân của {noun} nhé."],
    ]


def _flower_lines(noun: str, seen: Any) -> list[list[str]]:
    upper = noun[:1].upper() + noun[1:]
    pistil = seen("nhụy") or seen("nhị")
    stem = seen("thân") or seen("cuống")
    leaves = seen("lá")
    below = (
        [f"Thân hoa nằm phía dưới {noun}.", "Lá mọc ra từ thân hoa." if leaves else "Thân hoa nhỏ và dài."]
        if stem else
        [f"Lá nằm phía dưới {noun}.", "Lá có màu xanh." if seen("xanh") else "Lá mỏng và dẹt."]
        if leaves else
        [f"{upper} đứng yên một chỗ.", f"Con hãy nhìn {noun} thật kỹ."]
    )
    return [
        [f"Đây là một {noun}.", f"{upper} nở trong vườn."],
        ["Phần này là cánh hoa.", f"{upper} có nhiều cánh hoa."],
        [f"Nhụy hoa nằm ở giữa {noun}.", "Cánh hoa nằm quanh nhụy hoa."] if pistil
        else ["Cánh hoa mỏng và mềm.", "Các cánh hoa nằm cạnh nhau."],
        below,
        [f"Con ơi, hãy đếm các cánh hoa của {noun} nhé."],
    ]


def title(plan: _Plan) -> str:
    noun = _noun(plan)
    return f"{noun[:1].upper()}{noun[1:]} trong vườn"


def observation_rows(plan: _Plan) -> dict[int, dict[str, Any]]:
    """Five coded rows: what the plant is, its parts, and an invitation to look."""

    evidence = _evidence(plan)
    noun = _noun(plan)
    flower = not _core(plan).startswith("cây")
    scenes = (_flower_lines if flower else _tree_lines)(noun, lambda word: _says(evidence, word))
    rows: dict[int, dict[str, Any]] = {}
    for number, lines in zip(plan.numbers, scenes, strict=True):
        facts = [fact for fact in plan.facts_of(number) if fact not in lines]
        candidates = (
            [*lines[:1], *facts, *lines[1:]], [*lines[:1], *facts], [*facts, *lines[-1:]], facts,
        ) if facts else (lines,)
        chosen = next((
            list(candidate) for candidate in candidates
            if candidate and len(candidate) <= len(STORY_KEYS)
            and ls.MIN_NARRATION_WORDS <= _count(" ".join(candidate)) <= plan.block["max_words"]
        ), None)
        if chosen is None:
            raise ls.LearningStoryError("LEARNING_SCRIPT_INVALID")
        part = next((fact["part"] for fact in plan.assigned[number - 1] if fact.get("part")), None)
        rows[number] = {
            **dict.fromkeys(STORY_KEYS, ""), **dict(zip(STORY_KEYS, chosen)),
            "key_term": plan.subject, "part": part, "background_en": BACKGROUND, "props": [],
            "stage": {"place": "garden", "move": "stay", "view": "medium", "light": "day"},
            "coded": True, "approved_template": True,
        }
    return rows


def observation_story(plan: _Plan) -> tuple[dict[str, Any], dict[str, Any]]:
    """The observation rows in the stored shape, without a character name."""

    from story_writer.checks import _plot_lines
    from story_writer.staging import _assemble

    rows: Mapping[int, Mapping[str, Any]] = observation_rows(plan)
    return _assemble(
        plan, title(plan), rows, {}, set(), [" ".join(_plot_lines(rows[n])) for n in plan.numbers],
    )
