"""Drawing evidence, lesson facts, and the story plan."""

from __future__ import annotations

import hashlib
import re
from collections.abc import Mapping, Sequence
from typing import Any

import learning_story as ls
from story_lint import NAMES
from story_writer.checks import (
    _ABOUT_THE_PICTURE,
    _ANIMAL_VI,
    _OBJECT_NAMES,
    _PART_PREFIX,
    _PART_START,
    _PART_WORDS,
    _QUANTITY,
    _UNDRAWABLE_ACTION,
    _adult_name,
    _count,
    _part_count,
    _part_visible,
    _says,
    _usable_sentence,
)
from story_writer.kinds import _subject_kind, job_title
from story_writer.lexicon import PLACE_WORDS, PROP_WORDS, without_medium_words

_ADULT_NAME_FIELDS = ("rewrite_instruction", "adult_confirmed_idea")


SENTENCES_A_SCENE = 3


STORY_KEYS = ("story_1", "story_2", "story_3")


# Four beats across five scenes: wish (1), obstacle (2), solution (3–4:
# attempt then result), and ending (5).
ARC = (
    "mở đầu bằng một mong ước nhỏ hoặc việc cần làm",
    "gặp một trở ngại nhẹ",
    "thử một cách đúng với nhân vật",
    "cách đó có kết quả",
    "kết thúc ấm áp, đáp lại mong ước hoặc hoàn thành việc",
)


class _Plan:
    """What stays the same through the drafts: the request, the facts of every scene."""

    def __init__(self, data: Mapping[str, Any], facts: Sequence[Mapping[str, Any]]) -> None:
        self.data = data
        self.block = data["learning"]
        self.observation = self.block.get("fact_source") == "OBSERVATION" and not data.get("_lesson_mismatch")
        self.subject = " ".join(str(data["confirmed_subject"]).split())
        self.plot = self.block.get("plot") is True
        self.name = ""
        self.numbers = list(range(1, self.block["scene_count"] + 1))
        self.assigned: list[list[dict[str, Any]]]
        if self.plot:
            self.assigned = [[] for _ in self.numbers]
            first = 1
            if _subject_kind(self.subject) == "bird":
                first = min(2, len(self.numbers) - len(facts))
                placement = {"cánh": 0, "chân": 1, "mỏ": 2}
                facts = sorted(facts, key=lambda fact: placement.get(fact["part"], 3))
            for n, fact in enumerate(facts, first):
                self.assigned[n] = [dict(fact)]
        else:
            self.assigned = ls.assign_facts(self.block["scene_count"], [dict(f) for f in facts])

    def facts_of(self, number: int) -> list[str]:
        """The fact sentences of a scene; what was seen is said without the drawing medium."""

        said = self._fact_sentences(number)
        return [without_medium_words(text) for text in said] if self.observation else said

    def _fact_sentences(self, number: int) -> list[str]:
        facts = self.assigned[number - 1]
        if self.plot and self.observation:
            # Older Parent requests provide observation metadata phrased as picture notes.
            return [
                ls._sentence(f"{self.subject.capitalize()} có {fact['part']}")
                if ls._normal(fact["text"]).startswith("bức vẽ cho thấy ")
                else ls._sentence(fact["text"])
                for fact in facts
            ]
        return [ls._sentence(fact["text"]) for fact in facts]

    def free(self, number: int) -> int:
        return SENTENCES_A_SCENE if self.observation else max(1, SENTENCES_A_SCENE - len(self.assigned[number - 1]))

    def room(self, number: int) -> int:
        return self.block["max_words"] if self.observation else self.block["max_words"] - sum(map(_count, self.facts_of(number)))

    def written_of(self, number: int, scene: Mapping[str, Any]) -> list[str]:
        """The sentences of the story fields, without what the length limit cut off."""

        cap = self.block["max_words"] * ls.MAX_CHARS_PER_WORD
        said: list[str] = []
        for key in STORY_KEYS[: self.free(number)]:
            text = " ".join(str(scene.get(key) or "").split())
            pieces = [piece for piece in re.split(r"(?<=[.!?…])\s+", text) if piece]
            if pieces and len(text) >= cap - 1 and not text.endswith((".", "!", "?", "…")):
                pieces.pop()
            said += [ls._sentence(piece) for piece in pieces]
        return said

    def about_the_picture(self, sentence: str) -> bool:
        said = ls._normal(sentence).replace(ls._normal(self.subject), " ")
        return bool(_ABOUT_THE_PICTURE.search(said))

    def story_of(self, number: int, scene: Mapping[str, Any]) -> list[str]:
        """The written sentences that say something new about the story, each once."""

        called = set(ls._words(self.subject))
        assigned = [fact["text"] for group in self.assigned for fact in group]
        known = [
            called | set(words)
            for text in assigned
            for words in (ls._words(text), ls._fact_signature(text).split())
        ]
        counts = {_part_count(text) for text in assigned} - {None}
        kept: list[str] = []
        for sentence in self.written_of(number, scene):
            words = set(ls._fact_signature(sentence).split())
            if self.about_the_picture(sentence):
                continue
            repeated = _part_count(sentence) in counts or any(words <= said for said in known)
            if sentence not in kept and (self.observation or not repeated):
                kept.append(sentence)
        return kept


def _plot_input(data: Mapping[str, Any]) -> Mapping[str, Any]:
    """Use drawing evidence alone when the pinned lesson is about another subject."""
    block = data["learning"]
    notes = str(data.get("lesson_subject_learning_notes") or "")
    if not block.get("plot") or block.get("fact_source") != "LESSON" or not notes:
        return data
    subject = str(data["confirmed_subject"]).strip()
    words = ls._words(subject)
    core = " ".join(word for word in words if word not in ls._CLASSIFIERS) or " ".join(words)
    if _says(notes, core) or _says(str(data.get("topic") or ""), core):
        return data
    picture = {
        **data,
        "topic": subject,
        "_lesson_mismatch": True,
        "learning": {**block, "fact_source": "OBSERVATION", "facts": []},
    }
    topic = str(data.get("topic") or "")
    topic_words = ls._words(topic)
    topic_core = topic_words[-1] if topic_words else ""
    for key in _ADULT_NAME_FIELDS:
        text = str(picture.get(key) or "")
        if not _says(text, core) and (_says(text, topic) or _says(text, topic_core)):
            picture.pop(key, None)
    for key in ("lesson_subject_learning_notes", "primary_activity", "primary_activity_sha256"):
        picture.pop(key, None)
    direction = str(picture.pop("lesson_direction", None) or "")
    relevant = [
        line.strip() for line in re.split(r"(?<=[.!?])\s+|\n+", direction)
        if _says(line, core)
    ]
    if relevant:
        picture["lesson_direction"] = " ".join(relevant)
    picture["learning"]["facts"] = _observed_facts(subject, data["visible_features"])
    return picture


def _observed_facts(subject: str, descriptions: Sequence[str]) -> list[dict[str, Any]]:
    features = []
    for feature in descriptions:
        visible = ls._normal(without_medium_words(feature)).strip(" .,;!")
        # "đầu có hai tai cụp và mũi đen" reports two separate features.
        pieces = re.split(rf"[,;]|\bvà (?={_PART_PREFIX}(?:{_PART_WORDS})\b)", visible)
        for piece in pieces:
            piece = re.sub(r"^(?:(?:phần )?đầu )?có ", "", piece.strip())
            match = _PART_START.match(piece)
            if match:
                features.append((match["part"], piece, match.start("part") > 0 and
                                 bool(re.match(rf"(?:{_QUANTITY})\b", piece))))
    features.sort(key=lambda item: (not item[2], item[0] in ("thân hình", "thân", "đầu")))
    return [
        {"id": f"observed-{index}", "kind": "PART", "part": part,
         "text": ls._sentence(f"{subject.capitalize()} có {feature}"), "key_terms": [part]}
        for index, (part, feature, _) in enumerate(features, 1)
    ]


def _short_lesson_statement(rest: str) -> str:
    """Extract a complete positive main clause from these explicit lesson constructions."""
    patterns = (
        r"((?:là (?:một )?(?:loài )?động vật )?sống dưới nước)(?=,| và |[.!]|$)",
        rf"(có {_PART_START.pattern})(?=,| và | để | giúp | dùng |[.!]|$)",
        rf"(dùng (?:{_PART_WORDS}) để (?:bơi|bay|thở|di chuyển))(?=,| và |[.!]|$)",
        rf"((?:bơi|bay|thở|di chuyển) bằng (?:{_PART_WORDS}))(?=,| và |[.!]|$)",
    )
    for pattern in patterns:
        # Only explicit independent clauses can survive removal of a trailing clause.
        if match := re.match(pattern, rest):
            tail = rest[match.end():].lstrip(" ,")
            if re.match(r"(?:chỉ|khi|nếu|trừ|tùy|riêng|nhưng|không phải)\b", tail):
                return rest
            return match[1]
    return rest


def _part_lesson_statement(line: str, subject: str, max_words: int) -> tuple[str, str] | None:
    """Keep explicitly attributed parts, shortening only recognized lesson clauses."""
    normalized = ls._normal(line).rstrip(".!")
    subject_pattern = re.escape(subject)
    if re.fullmatch(
        rf"vây lưng và vây bụng giúp {subject_pattern} giữ thăng bằng khi bơi", normalized
    ):
        return "vây", ls._sentence(f"Vây lưng và vây bụng giúp {subject} bơi vững")
    if re.fullmatch(
        rf"da {subject_pattern} thường có vảy để bảo vệ cơ thể khỏi ma sát và vi khuẩn", normalized
    ):
        return "vảy", ls._sentence(f"Da {subject} thường có vảy")
    match = re.fullmatch(
        rf"(?P<part>{_PART_WORDS}) (?:(?:con|chiếc|cái) )?{subject_pattern} (?P<rest>.+)",
        normalized,
    )
    if not match:
        return None
    part, rest = match["part"], match["rest"]
    short = (
        (rf"đóng vai trò chính trong việc đẩy ({subject_pattern} tiến về phía trước)", r"giúp \1"),
        (r"((?:thường )?có hình bầu dục) giúp di chuyển dễ dàng trong nước", r"\1"),
        (r"nằm (ở hai bên đầu) để quan sát môi trường xung quanh", r"\1"),
    )
    if _count(line) > max_words:
        for pattern, replacement in short:
            if clause := re.fullmatch(pattern, rest):
                rest = clause.expand(replacement)
                break
    if not re.match(r"(?:thường )?(?:có|nằm|ở|giúp|bảo vệ|giữ|đóng vai trò)\b", rest):
        return None
    return part, ls._sentence(f"{part.capitalize()} {subject} {rest}")


def _lesson_statements(data: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Keep explicit lesson statements when the fact model misses them."""
    subject = ls._normal(str(data["confirmed_subject"]))
    core = re.sub(r"^(?:con|chiếc|cái) ", "", subject)
    subjects = (subject, core, "con " + core)
    max_words = _plot_fact_words(data)
    evidence = " ".join(data["visible_features"])
    notes = str(data.get("lesson_subject_learning_notes") or "")
    facts: list[dict[str, Any]] = []
    part: str | None
    for line in re.split(r"(?<=[.!?])\s+|\n+", notes):
        text = line.strip().lstrip("-• ").strip()
        said = ls._normal(text)
        name = next((name for name in subjects if said.startswith(name + " ")), "")
        if not name:
            if part_fact := _part_lesson_statement(text, core, max_words):
                part, statement = part_fact
                facts.append({"id": f"lesson-{len(facts) + 1}", "kind": "PART", "part": part,
                              "text": statement, "key_terms": [part]})
            continue
        rest = said[len(name) + 1:]
        if _count(text) > max_words:
            shorter = _short_lesson_statement(rest)
            if shorter != rest:
                rest, text = shorter, ls._sentence(f"{name.capitalize()} {shorter}")
        part = None
        if rest.startswith(("là ", "sống ")):
            kind, term = "WHAT_IT_IS", " ".join(ls._words(rest)[1:3])
        elif rest.startswith("có ") and (match := _PART_START.match(rest[3:])):
            kind, part, term = "PART", match["part"], match["part"]
        elif rest.startswith("đứng ") and (count := _part_count(text)):
            kind, part, term = "PART", count[1], count[1]
        elif re.match(r"(?:giúp |dùng |(?:bơi|bay|thở|di chuyển) bằng )", rest):
            function = re.match(rf"(?:dùng |(?:bơi|bay|thở|di chuyển) bằng )({_PART_WORDS})\b", rest)
            if function and _part_visible(function[1], evidence):
                kind, part, term = "PART", function[1], function[1]
            else:
                kind, term = "USE", " ".join(ls._words(rest)[1:3])
        else:
            continue
        facts.append({"id": f"lesson-{len(facts) + 1}", "kind": kind, "part": part,
                      "text": text, "key_terms": [term]})
    return facts


def _plot_fact_words(data: Mapping[str, Any]) -> int:
    return min(10 if data["child_age_months"] < 72 else 12, data["learning"]["max_words"] - 6)


def _plot_facts(data: Mapping[str, Any], facts: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    selected = []
    parts: set[str] = set()
    signatures: set[str] = set()
    age = data["child_age_months"]
    limit = ls.count_limit(age)
    observation = data["learning"]["fact_source"] == "OBSERVATION"
    subject = str(data["confirmed_subject"])
    evidence = " ".join([subject, *data["visible_features"]])
    person = ls._person_subject(subject)
    lesson = data["learning"]["fact_source"] == "LESSON"
    four = ls._four_ideas(data, data["learning"])
    # A visible part gets the label/count when a definition teaches the same count.
    candidates = sorted(facts, key=lambda fact: fact.get("kind") != "PART") if lesson else facts
    for fact in candidates:
        if not ls._fact_valid(dict(fact)):
            continue
        is_part = fact["kind"] == "PART"
        part = ls._normal(str(fact.get("part") or "")) if is_part else ""
        text = fact["text"]
        signature = ls._fact_signature(text, subject=subject)
        picture_text = ls._normal(text)
        if four:
            picture_text = picture_text.replace("mọi người", " ")
        if (
            (not is_part and not lesson) or (is_part and (not part or part in parts))
            or signature in signatures
            or not _usable_sentence(text, person=person)
            or len(re.split(r"(?<=[.!])\s+", text.strip())) != 1
            or not ls._usable_fact(dict(fact)) or (is_part and not _says(text, part))
            or _count(text) > _plot_fact_words(data)
            or limit is not None and ls.largest_count(text) > limit
            or age < 72 and not ls._preschool_text(text)
            # Lesson statements teach facts, not actions the renderer must perform.
            or not four and _UNDRAWABLE_ACTION.search(ls._normal(text))
            or not four and is_part and not _part_visible(part, evidence)
            or any(not _says(evidence, animal) for animal in _ANIMAL_VI.findall(ls._normal(text)))
            or (
                any(not _says(part, term) for term in fact["key_terms"]) if observation
                else _ABOUT_THE_PICTURE.search(picture_text)
            )
        ):
            continue
        selected.append(dict(fact))
        parts.add(part)
        signatures.add(signature)
    if lesson:
        first_of_kind: dict[str, dict[str, Any]] = {}
        for fact in selected:
            first_of_kind.setdefault(fact["kind"], fact)
        first = list(first_of_kind.values())
        if four and len(first) == 4:
            return [first_of_kind[kind] for kind in ls._KINDS]
        selected = [*first, *(fact for fact in selected if fact not in first)]
    return selected[:min(3, data["learning"]["fact_count"])]


def _idea_text(plan: _Plan) -> str:
    return ls._normal(" ".join(str(plan.data.get(field) or "") for field in (*_ADULT_NAME_FIELDS, "lesson_direction")))


_CATALOGUE_NOUNS = frozenset(ls._words(" ".join([
    *_OBJECT_NAMES, *_PART_WORDS.split("|"), *PLACE_WORDS,
    *(word for aliases in PROP_WORDS.values() for word in aliases),
])))


def code_name(plan: _Plan, start: int) -> str:
    """Preserve the preferred slot unless it shares a word with story nouns or supplied text."""
    used = _CATALOGUE_NOUNS.union(ls._words(" ".join([
        plan.subject, _idea_text(plan), *plan.data["visible_features"],
        *(line for n in plan.numbers for line in plan.facts_of(n)),
    ])))
    names = NAMES[start:] + NAMES[:start]
    return next((name for name in names if used.isdisjoint(ls._words(name))), "")


def template_name(plan: _Plan, start: int) -> str:
    """The word the approved template says for the character: a job's address, else a code name."""

    job = job_title(plan.subject)
    return job[0].capitalize() if job else code_name(plan, start)


def _make_plot_plan(
    data: Mapping[str, Any], facts: Sequence[Mapping[str, Any]], *, name_syllables: int = 2
) -> _Plan:
    data = _plot_input(data)
    if data.get("_lesson_mismatch"):
        facts = data["learning"]["facts"]
    lesson = _lesson_statements(data) if data["learning"]["fact_source"] == "LESSON" else []
    plan = _Plan(data, _plot_facts(data, [*facts, *lesson]))
    digest = str(data.get("drawing_sha256") or hashlib.sha256(plan.subject.encode()).hexdigest())
    plan.name = _adult_name(plan, max_syllables=name_syllables)
    if (not plan.name and not job_title(plan.subject)
            and _subject_kind(plan.subject) not in ("object", "vehicle")):
        plan.name = code_name(plan, int(digest[:8], 16) % len(NAMES))
    return plan
