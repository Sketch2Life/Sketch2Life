"""Observation mode: a drawn plant is described as the real thing, not told as a character.

Montessori keeps reality and fantasy apart for ages three to six, so a tree or a flower gets no
name, no wish, no journey and no invented weather. Five scenes name the real parts the child can
see or touch, each saying one new thing in its own shape of sentence, and end with an invitation
to look. Every sentence is built by code from the subject word, the parts and the feel named by
the drawing evidence or the lesson text, and the verified scene facts. A scene that names a part
carries a part fact, so that the video points at the part while it is named.
"""

from __future__ import annotations

import copy
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

import learning_story as ls

from story_writer.checks import _count, _says
from story_writer.kinds import _nonliving, _subject_kind
from story_writer.plan import STORY_KEYS, _Plan, without_medium_words

BACKGROUND = "A small sunny garden with soft green grass."

_ROUGH = ("sần sùi", "nhám", "xù xì", "thô ráp")  # how bark feels; the lesson's own word is used when it has one
# Words that carry no news of their own: a lesson sentence made only of these adds nothing.
_PLAIN_WORDS = frozenset(
    "ở bên ngoài trong trên dưới của là có một cái những các này đó và rất thì nằm phần phía "
    "cây hoa bông con thấy được cũng".split()
)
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


@dataclass(frozen=True)
class _Scene:
    lines: tuple[str, ...]
    part: str | None = None  # the part the picture points at while it is named
    roots: tuple[str, ...] = ()  # the first word of a fact's part that belongs to this scene
    keep: int = 0  # the line that stays when a fact needs the room: what the child sees or feels


def _tree_scenes(noun: str, seen: Any) -> list[_Scene]:
    upper = noun[:1].upper() + noun[1:]
    green = " xanh" if seen("xanh") else ""
    bark = seen("vỏ") or any(map(seen, _ROUGH))
    leaves = seen("lá") or seen("tán")
    rough = [word for word in _ROUGH if seen(word)] or ["sần sùi"]
    size = next((word for word in ("to", "nhỏ") if seen(f"thân cây {word}") or seen(f"thân {word}")), "")
    trunk = (
        "Nhìn gần, thân cây có màu nâu." if seen("nâu") else "Phần thẳng ở giữa là thân cây.",
        f"Thân cây {size} giúp {noun} đứng vững." if size else f"Thân cây giúp {noun} đứng vững.",
    )
    return [
        _Scene((f"Đây là một {noun}.", f"{upper} mọc lên từ mặt đất.")),
        _Scene(trunk, "thân cây", ("thân",)),
        _Scene(
            ("Vỏ cây bọc quanh thân cây.", f"Sờ vào vỏ cây thấy {' và '.join(rough[:2])}."),
            "vỏ cây", ("vỏ",), keep=1,
        ) if bark else _Scene((f"{upper} đứng yên một chỗ.", f"Con hãy nhìn {noun} thật kỹ.")),
        _Scene(
            (f"Phía trên cao là tán lá{green}.", "Tán lá có rất nhiều chiếc lá nhỏ."),
            "tán lá", ("tán", "lá"),
        ) if leaves else _Scene((f"Phần cao nhất là ngọn của {noun}.", "Ngọn cây nằm phía trên thân cây.")),
        _Scene((
            f"Con ơi, hãy tìm đường vân trên vỏ của {noun} nhé." if bark
            else f"Con ơi, hãy tìm phần thân của {noun} nhé.",
        )),
    ]


def _flower_scenes(noun: str, seen: Any) -> list[_Scene]:
    upper = noun[:1].upper() + noun[1:]
    pistil = seen("nhụy") or seen("nhị")
    stem = seen("thân") or seen("cuống")
    leaves = seen("lá")
    below = (
        _Scene(
            (f"Phía dưới {noun} là thân hoa.", "Lá mọc ra từ thân hoa." if leaves else "Thân hoa nhỏ và dài."),
            "thân hoa", ("thân", "cuống", "lá") if leaves else ("thân", "cuống"),
        ) if stem else
        _Scene(
            (f"Lá nằm phía dưới {noun}.", "Lá có màu xanh." if seen("xanh") else "Lá mỏng và dẹt."),
            roots=("lá",),
        ) if leaves else
        _Scene((f"{upper} đứng yên một chỗ.", f"Con hãy nhìn {noun} thật kỹ."))
    )
    return [
        _Scene((f"Đây là một {noun}.", f"{upper} nở trong vườn.")),
        _Scene(("Vòng quanh bên ngoài là những cánh hoa.", f"{upper} có nhiều cánh hoa."), "cánh hoa", ("cánh",)),
        _Scene((f"Nhụy hoa nằm ở giữa {noun}.", "Cánh hoa nằm quanh nhụy hoa."), roots=("nhụy", "nhị")) if pistil
        else _Scene(("Sờ nhẹ vào cánh hoa thấy mỏng và mềm.", "Các cánh hoa nằm cạnh nhau.")),
        below,
        _Scene((f"Con ơi, hãy đếm các cánh hoa của {noun} nhé.",)),
    ]


def title(plan: _Plan) -> str:
    noun = _noun(plan)
    return f"{noun[:1].upper()}{noun[1:]} trong vườn"


def _adds(text: str, scene: _Scene, plan: _Plan) -> bool:
    """Does a lesson sentence say something the scene's own lines do not?"""

    known = set(ls._words(" ".join(scene.lines))) | set(ls._words(plan.subject)) | _PLAIN_WORDS
    return bool(set(ls._words(text)) - known)


def _fits(plan: _Plan, sentences: Sequence[str]) -> bool:
    return (
        0 < len(sentences) <= len(STORY_KEYS)
        and ls.MIN_NARRATION_WORDS <= _count(" ".join(sentences)) <= plan.block["max_words"]
    )


def _observed(plan: _Plan) -> tuple[dict[int, dict[str, Any]], list[list[dict[str, Any]]]]:
    """Five coded rows and the facts each one tells.

    Facts the request brought are told word for word, each in the scene of its part. Without
    them, every scene that names a part gets a fact of its own, so that the video points at the
    part while it is named; a sentence of the lesson that adds something is said after it.
    """

    evidence = _evidence(plan)
    noun = _noun(plan)
    flower = not _core(plan).startswith("cây")
    scenes = (_flower_scenes if flower else _tree_scenes)(noun, lambda word: _says(evidence, word))
    drafted = [fact for facts in plan.assigned for fact in facts]
    told: list[list[dict[str, Any]]] = [[] for _ in scenes]
    more: list[list[str]] = [[] for _ in scenes]

    def home(fact: Mapping[str, Any]) -> int | None:
        root = ls._words(str(fact.get("part") or ""))[:1]
        return next((index for index, scene in enumerate(scenes) if root and root[0] in scene.roots), None)

    given = bool(plan.block.get("facts"))
    if given:
        free = [index for index in (1, 2, 3, 0) if scenes[index].part is None] + [1, 2, 3, 0]
        for fact in drafted:
            index = home(fact)
            if index is None or len(told[index]) >= 2:
                index = next((spot for spot in free if len(told[spot]) < 2), None)
            if index is None:
                raise ls.LearningStoryError("LEARNING_SCRIPT_INVALID")
            told[index].append(fact)
    else:
        room = min(3, int(plan.block.get("fact_count") or 0))
        for index, scene in enumerate(scenes):
            if scene.part and sum(map(len, told)) < room:
                kept = scene.lines[min(scene.keep, len(scene.lines) - 1)]
                text = next(
                    line for line in (kept, *scene.lines) if _says(ls._normal(line), scene.part)
                )
                told[index].append({
                    "id": f"observed-part-{index + 1}", "kind": "PART", "part": scene.part,
                    "text": text, "key_terms": [scene.part],
                })
        for fact in drafted:
            index, text = home(fact), without_medium_words(ls._sentence(fact["text"]))
            if index is not None and text not in more[index] and _adds(text, scenes[index], plan):
                more[index].append(text)
    spoken = copy.copy(plan)
    spoken.assigned = told
    rows: dict[int, dict[str, Any]] = {}
    for number, scene in zip(plan.numbers, scenes, strict=True):
        lines = list(scene.lines)
        kept = lines[min(scene.keep, len(lines) - 1)]
        must = [text for text in (spoken.facts_of(number) if given else ()) if text not in lines]
        extra = [text for text in more[number - 1] if text not in lines]
        # Beside a fact, the line that repeats it least: the scene says two things, not one twice.
        news = set(ls._words(" ".join(must)))
        lead = min(lines, key=lambda line: (len(news & set(ls._words(line))), line != kept))
        candidates = (
            ([lead, *must], [kept, *must], [*must, kept], must)
            if must else
            ([*lines, *extra[:1]], [kept, *extra[:1]], lines)
        )
        chosen = next((list(candidate) for candidate in candidates if _fits(plan, candidate)), None)
        if chosen is None:
            raise ls.LearningStoryError("LEARNING_SCRIPT_INVALID")
        part = next((fact["part"] for fact in told[number - 1] if fact.get("part")), None)
        rows[number] = {
            **dict.fromkeys(STORY_KEYS, ""), **dict(zip(STORY_KEYS, chosen)),
            "key_term": plan.subject, "part": part, "background_en": BACKGROUND, "props": [],
            "stage": {"place": "garden", "move": "stay", "view": "medium", "light": "day"},
            "coded": True, "approved_template": True,
        }
    return rows, told


def observation_rows(plan: _Plan) -> dict[int, dict[str, Any]]:
    """Five coded rows: what the plant is, its parts, and an invitation to look."""

    return _observed(plan)[0]


def observation_story(plan: _Plan) -> tuple[dict[str, Any], dict[str, Any]]:
    """The observation rows in the stored shape, without a character name."""

    from story_writer.checks import _plot_lines
    from story_writer.staging import _assemble

    rows, told = _observed(plan)
    spoken = copy.copy(plan)
    spoken.assigned = told
    return _assemble(
        spoken, title(plan), rows, {}, set(), [" ".join(_plot_lines(rows[n])) for n in plan.numbers],
    )
