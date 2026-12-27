"""Deterministic checks and sentence repair for video narration."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Mapping, Sequence
from difflib import SequenceMatcher
from itertools import takewhile
from typing import TYPE_CHECKING, Any

import learning_story as ls
from story_writer.kinds import (
    _AIR_VEHICLE,
    ENGINE_VERBS,
    NOT_SHOWN,
    NOT_TRAVELLING,
    TRAVEL_ACTIONS,
    _subject_kind,
    family_verbs,
    motion_family,
    unlisted_motion,
)
from story_writer.lexicon import named_props, names_a_prop, other_places
from story_writer.prompts import prompt_text
from story_writer.staging import (
    _PLOT_PROPS,
    _allowed_move,
    _head,
    _plot_directions,
    _props,
    _shows,
    _shows_a_place,
)

if TYPE_CHECKING:
    from story_writer.plan import _Plan


_NAME_CUE = re.compile(r"\btên\s+(?:là\b\s*)?", re.IGNORECASE)


_NAME_STOP = re.compile(r"[.!?,;:…](?=\s|$)")


_VIETNAMESE_LETTERS = frozenset(
    "abcdeghiklmnopqrstuvxyđ"
    "àáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩị"
    "òóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵ"
)


# Animals cannot be painted as props or scenery; catch common invented animals even
# when a semantic reviewer overlooks them. The reviewer covers other entities.
_ANIMAL_VI = re.compile(r"\bcon\s+(cá|chó|mèo|chim|ong|bướm|vịt|thỏ|gà|ngựa|rùa)\b")


_DROPPED = {"new_claim", "unreviewed", "TEXT", "META"}  # the scene keeps only its facts


# A story sentence about the drawing, its paper or who looks at it: a video cannot show that.
_ABOUT_THE_PICTURE = re.compile(
    r"\b(bức tranh|khung tranh|trong tranh|khỏi tranh|tờ giấy|trang giấy|mặt giấy|người xem|"
    r"mọi người|bạn nhỏ|chúc bé|hẹn gặp lại)\b"
)


# The renderer cannot change the drawing's pose, expression or grip.
_UNDRAWABLE_ACTION = re.compile(
    r"\b(?:nằm|ngồi(?:\s+(?:xuống|dậy|yên))?"
    r"|ngủ|thiếp đi|nhắm\s+(?:đôi\s+)?mắt|khép\s+(?:đôi\s+)?mắt"
    r"|nhảy(?:\s+(?:lên|xuống|qua))?|cầm|nắm|ôm|giữ\s+(?:một|cái|chiếc|bông|quả)"
    r"|chạm(?:\s+(?:vào|tới))?|húc|dụi|đẩy|lăn\s+(?:(?:quả|trái|cái|một)\s+)?bóng|(?:hít\s+)?ngửi(?!\s+bằng\b)|liếm|chơi\s+với"
    r"|(?:đi|bước|chạy|chui)\s+(?:xuyên(?:\s+qua)?|qua)\s+(?:(?:cái|chiếc)\s+)?hàng\s+rào"
    r"|(?:vào|bên trong)\s+(?:bên\s+|trong\s+)?(?:ngôi\s+|căn\s+|tòa\s+)?"
    r"(?:nhà|phòng|lớp học|trường|chuồng|kho|cửa hàng|thư viện|hầm)"
    r"|đá\s+(?:vào\s+)?(?:một|cái|quả|trái|chiếc|bóng))\b"
)


_PART_NAMES = (
    "bánh xe", "thân hình", "vây lưng", "vây bụng", "vây ngực", "vây đuôi",
    "chân", "tai", "mũi", "mắt", "miệng", "mỏ", "đuôi", "cánh", "vây", "râu", "đầu", "thân",
    "mang", "vảy", "mai", "lông", "cổ", "lá", "hoa", "rễ", "cành",
)


_PART_WORDS = "|".join(_PART_NAMES)


_PART_FUNCTION = re.compile(
    rf"\b(?:{_PART_WORDS})(?: \w+){{0,4}} (?:giúp|dùng để|có tác dụng|có chức năng)\b"
    rf"|(?:^|\bcó )(?:(?:đôi|hai|bốn|các) )?(?:{_PART_WORDS}) để\b"
    rf"|\b(?:nghe|ngửi|nhìn|thở|bơi|bay|đứng|đi|chạy|giữ thăng bằng) bằng "
    rf"(?:(?:đôi|hai|bốn|các) )?(?:{_PART_WORDS})\b"
)


_PART_AS_ACTOR = re.compile(
    rf"^(?:{_PART_WORDS})(?: (?:của|để|dùng) \w+)? "
    r"(?:nghe|ngửi|nhìn|thở|giữ thăng bằng)\b"
)


# Older drawing analysis can report parts in English or describe their shape.
_PART_ALIASES = {
    "đuôi": ("tail", "tails", "caudal fin"),
    "mắt": ("eye", "eyes"),
    "vây": ("fin", "fins"),
    "vây lưng": ("dorsal fin", "dorsal fins"),
    "vây bụng": ("pelvic fin", "pelvic fins", "ventral fin", "ventral fins"),
    "vây ngực": ("pectoral fin", "pectoral fins"),
    "thân": ("body", "bodies", "thân mình", "phần mình"),
    "vảy": ("scales", "scaly", "vẩy"),
    "mang": ("gill", "gills"),
}


_QUANTITY = r"\d+|mười(?: \w+)?|\w+ mươi(?: \w+)?|một|hai|ba|bốn|năm|sáu|bảy|bẩy|tám|chín"


_PART_PREFIX = rf"(?:(?:{_QUANTITY}) )?(?:(?:đôi|chiếc|cái) )?"


_PART_START = re.compile(rf"{_PART_PREFIX}(?P<part>{_PART_WORDS})\b")


def _count(text: str) -> int:
    return len(text.split())


def _may_be_shown(text: str) -> bool:
    return bool(text) and not ls.has_banned_word(text) and not ls.foreign_letters(text)


def _unfinished(sentence: str) -> bool:
    """Does any part up to a full stop end on a word that needs another after it?"""

    return ls.narration_unfinished(sentence)


def _picture_action(
    sentence: str, scene: Mapping[str, Any], own: set[str] | None = None
) -> bool:
    text = ls._normal(sentence)
    if _UNDRAWABLE_ACTION.search(text):
        return True
    if not re.search(r"\bcổng\b", text):
        return False
    background = scene.get("background_en")
    background = background if isinstance(background, str) and _shows_a_place(background) else ""
    pictured = re.sub(
        r"\b(?:no|without)\s+(?:(?:a|an|any)\s+)?(?:\w+\s+){0,2}gates?\b",
        "", background, flags=re.IGNORECASE,
    )
    return not (
        re.search(r"\bgates?\b", pictured, re.IGNORECASE)
        or any(_head(prop["name_en"]) == "gate" for prop in _props(scene, own or set(), background))
    )


def _part_count(text: str) -> tuple[str, str] | None:
    signature = ls._fact_signature(text)
    if signature != " ".join(ls._words(text)):
        _, quantity, part = signature.rsplit(" ", 2)
        return quantity, part
    return None


def _says(text: str, phrase: str) -> bool:
    return bool(phrase) and f" {' '.join(ls._words(phrase))} " in f" {' '.join(ls._words(text))} "


def _adult_name(plan: _Plan, *, max_syllables: int = 2) -> str:
    from story_writer.plan import _ADULT_NAME_FIELDS

    for field in _ADULT_NAME_FIELDS:
        idea = plan.data.get(field)
        if not isinstance(idea, str):
            continue
        text = unicodedata.normalize("NFC", idea)
        for cue in _NAME_CUE.finditer(text):
            clause = _NAME_STOP.split(text[cue.end():], maxsplit=1)[0]
            words = list(takewhile(lambda word: word[0].isupper(), clause.split()))
            letters = "".join(words)
            name = " ".join(words)
            if (
                1 <= len(words) <= max_syllables
                and 2 <= len(letters) <= 16
                and all(word.istitle() for word in words)
                and set(letters.lower()) <= _VIETNAMESE_LETTERS
                and not _says(plan.subject, name)
                and _may_be_shown(name)
            ):
                return name
    return ""


def _sentence_problem(sentence: str, *, person: bool) -> str | None:
    if ls.has_banned_word(sentence):
        return "BANNED_WORD"
    if ls.foreign_letters(sentence):
        return "FOREIGN_LETTERS"
    if any(unicodedata.category(ch).startswith("C") for ch in sentence):
        return "CONTROL_CHARACTER"
    if "?" in sentence or not sentence.endswith((".", "!")):
        return "NOT_A_STATEMENT"
    if _unfinished(sentence):
        return "UNFINISHED"
    if re.search(r"\bnhấp nhô\b", ls._normal(sentence)):
        return "PICTURE_ACTION"
    if not person and ls._normal(sentence).startswith(ls._CHILD_OPENINGS):
        return "CHILD_PROTAGONIST"
    return None


def _usable_sentence(sentence: str, *, person: bool) -> bool:
    return _sentence_problem(sentence, person=person) is None


def _code_problems(
    plan: _Plan, number: int, scene: Mapping[str, Any], own: set[str] | None = None
) -> list[str]:
    """What code alone can refuse in a written scene."""

    found = []
    evidence = ls._normal(plan.subject + " " + " ".join(map(str, plan.data.get("visible_features") or [])))
    narration = " ".join([*plan.facts_of(number), *plan.written_of(number, scene)])
    if any(not re.search(r"\b" + re.escape(match.group(1)) + r"\b", evidence)
           for match in _ANIMAL_VI.finditer(ls._normal(narration))):
        found.append("PICTURE_ENTITY")
    sentences = plan.story_of(number, scene)
    spoken = [*([] if plan.observation else plan.facts_of(number)), *sentences]
    if any(_picture_action(sentence, scene, own) for sentence in spoken):
        found.append("PICTURE_ACTION")
    person = ls._person_subject(plan.subject)
    written = plan.written_of(number, scene)
    if not sentences and written:
        found.append("META" if any(map(plan.about_the_picture, written)) else "REPEAT")
    elif not sentences or any(not _usable_sentence(sentence, person=person) for sentence in sentences):
        found.append("TEXT")
    elif _count(sentences[0]) > plan.room(number):
        found.append("LONG")  # not even the first sentence fits beside the facts
    background = scene.get("background_en")
    if not isinstance(background, str) or not _shows_a_place(background):
        found.append("BACKGROUND")
    return found


def _fits_narration(plan: _Plan, text: str) -> bool:
    from story_writer.write import MAX_SCENE_TEXT

    return (
        _count(text) <= plan.block["max_words"]
        and (not plan.plot or len(text) <= MAX_SCENE_TEXT)
    )


def _narration(
    plan: _Plan, number: int, story: Sequence[str], seen: list[set[str]],
    fallback_reasons: dict[int, set[str]] | None = None,
) -> str:
    facts = [] if plan.observation else plan.facts_of(number)
    most = plan.block["max_words"]
    story = list(story)
    while story:
        narration = " ".join([*facts, *story])
        if _fits_narration(plan, narration):
            break
        story.pop()
    kept: list[tuple[str, set[str]]] = []
    required = [
        ls._normal(term) for fact in plan.assigned[number - 1] for term in fact["key_terms"]
    ] if plan.observation else []
    for index, sentence in enumerate(story):
        words = set(ls._fact_signature(sentence).split())
        if any(words <= previous for previous in seen) or any(words <= previous for _, previous in kept):
            # Keep narration and any observation terms that would otherwise be lost.
            remaining = [*(text for text, _ in kept), *story[index + 1:]]
            without = ls._normal(" ".join(remaining))
            if (facts or remaining) and all(term in without for term in required):
                continue
        kept.append((sentence, words))
    spoken = [sentence for sentence, _ in kept]
    sentences = [*facts, *spoken]
    if _count(" ".join(sentences)) < ls.MIN_NARRATION_WORDS:
        filler = f"Hôm nay con biết thêm về {plan.subject}."
        person = _subject_kind(plan.subject) == "person"
        if _count(" ".join([*sentences, filler])) <= most and _usable_sentence(filler, person=person):
            sentences.append(filler)
            if fallback_reasons is not None:
                fallback_reasons.setdefault(number, set()).add("SHORT")
        else:
            # The original, budgeted narration may be needed to meet the word floor.
            spoken = story
            sentences = [*facts, *spoken]
    narration = " ".join(sentences)
    if plan.observation and any(
        ls._normal(fact) in ls._normal(narration) for fact in plan.facts_of(number)
    ):
        raise ls.LearningStoryError("LEARNING_SCRIPT_INVALID")
    seen.extend(set(ls._fact_signature(sentence).split()) for sentence in spoken)
    return narration


def _named(
    plan: _Plan, narrations: list[str], fallback_reasons: dict[int, set[str]] | None = None,
) -> list[str]:
    """The same lines, with the subject named in at least three of them."""

    words = ls._words(plan.subject)
    core = " ".join(word for word in words if word not in ls._CLASSIFIERS) or " ".join(words)

    def names(line: str) -> bool:
        return f" {core} " in f" {' '.join(ls._words(line))} "

    said = f"Đó là {plan.subject}."
    if not _usable_sentence(said, person=_subject_kind(plan.subject) == "person"):
        return narrations
    lines = list(narrations)
    for index, line in enumerate(lines):
        if sum(map(names, lines)) >= 3:
            break
        if names(line):
            continue
        facts = [] if plan.observation else plan.facts_of(index + 1)
        kept = [part for part in re.split(r"(?<=[.!…])\s+", line) if part]
        protected = set(facts)
        if plan.observation:
            protected.update(
                sentence for sentence in kept if any(
                    _says(sentence, term) for fact in plan.assigned[index] for term in fact["key_terms"]
                )
            )
        for position in reversed(range(len(kept))):
            if _fits_narration(plan, " ".join([*kept, said])):
                break
            if kept[position] not in protected:
                kept.pop(position)
        if _fits_narration(plan, " ".join([*kept, said])):
            lines[index] = " ".join([*kept, said])
            if fallback_reasons is not None:
                fallback_reasons.setdefault(index + 1, set()).add("NAME")
    return lines


def _part_visible(part: str, evidence: str) -> bool:
    return any(_says(evidence, term) for term in (part, *_PART_ALIASES.get(part, ())))


_PLOT_UNSUPPORTED = re.compile(
    r"^(?:đã |đang |liền |bèn |lại |khẽ |thử )*"
    r"(?:" + "|".join(map(re.escape, (*NOT_SHOWN, "ngồi", "nắm", "húc", "dụi", "đá", "đẩy", "chạm", "chơi với", "nhấp nhô"))) + r")\b"
)


# These gestures are unshowable even after instrumental phrases such as "dùng mỏ".
_PLOT_UNSHOWABLE_GESTURE = re.compile(
    r"\b(?:liếm|ngửi|mổ|thiếp đi|nhắm (?:đôi )?mắt|khép (?:đôi )?mắt)\b"
)


_FEELINGS = re.compile(r"\b(?:vui(?: vẻ| mừng)?|buồn|mừng|lo lắng|sợ|háo hức|nhẹ nhõm|thích thú)\b")


_OBJECT_INTENT = re.compile(r"\b(?:muốn|ước|hy vọng|mong|ước gì)\b")


_PLOT_CLAUSES = re.compile(r"[,;]|\b(?:và|rồi|nhưng|nên|sau đó)\b")


_REPEATED_LINK = re.compile(r"\b(và|rồi|để|nhưng|nên|vì|của|trong|trên|bên)(?: \1)+\b", re.IGNORECASE)


_PLOT_BLOCKED_PATH = re.compile(
    r"\b(?:đi|bước|chạy|chui)\s+(?:xuyên\s+)?qua\s+(?:(?:cái|chiếc)\s+)?hàng rào\b"
    r"|\b(?:đi|bước|chạy|chui|bay)\s+vào\s+(?:trong\s+)?(?:(?:ngôi|căn)\s+)?(?:nhà|phòng)\b"
)


def _plot_picture_problem(plan: _Plan, sentence: str) -> str:
    """One clearly unshowable action by the main character, or an empty string."""
    text = ls._normal(sentence)
    if match := (_PLOT_BLOCKED_PATH.search(text) or _PLOT_UNSHOWABLE_GESTURE.search(text)):
        return match[0]
    kind = _subject_kind(plan.subject)
    if kind in ("vehicle", "object") and (match := (_FEELINGS.search(text) or _OBJECT_INTENT.search(text))):
        return match[0]
    actor_words = (
        _plot_actor(plan), plan.subject, _subject_core(plan), plan.name, "bạn ấy", "chú ấy", "cô ấy", "nó",
        "chú",
    )
    for clause in _PLOT_CLAUSES.split(text):
        clause = clause.strip()
        for actor in sorted({ls._normal(actor) for actor in actor_words if actor}, key=len, reverse=True):
            clause = re.sub(
                rf"^(?:(?:chú|cô|bạn|bé|con|chiếc) )?{re.escape(actor)}\b(?: nhỏ\b)?\s*", "", clause,
            )
        match = _PLOT_UNSUPPORTED.match(clause)
        if match:
            return match[0]
    return ""


def _subject_core(plan: _Plan) -> str:
    return " ".join(word for word in ls._words(plan.subject) if word not in ls._CLASSIFIERS) or plan.subject


def _character_intro(plan: _Plan, call: str) -> str:
    subject = plan.subject.lower()
    if call:
        core = _subject_core(plan)
        if _says(call, core):
            subject = call
        elif not _says(subject, call):
            subject = f"{call} {core}"
    return f"{subject.capitalize()} {plan.name}".strip()


def normalize_character_mentions(plan: _Plan, draft: Sequence[Mapping[str, Any]], call: str) -> None:
    if not plan.name:
        return
    core = _subject_core(plan)
    intro = _character_intro(plan, call)
    prefixes = {plan.subject, core, intro.removesuffix(f" {plan.name}"), "người bạn"}
    labels = "|".join(re.escape(label) for label in sorted(prefixes, key=lambda label: (-len(label), label)))
    classifiers = "chú|cô|bạn|bé|con|chiếc|cái|anh|chị|em|bác"
    name = re.escape(plan.name)
    mention = re.compile(rf"\b(?:(?:(?:{classifiers}) )?(?:{labels}) |(?:{classifiers}) )?{name}\b", re.IGNORECASE)
    introduced = False
    # Later sentences as written, where the writer itself put the subject word beside the name.
    with_word: list[tuple[Mapping[str, Any], int, str]] = []
    for scene in draft:
        for index, line in enumerate(scene["narration"]):
            shortened = False

            def form(match: re.Match[str]) -> str:
                nonlocal introduced, shortened
                if introduced:
                    shortened = shortened or _says(match[0], core)
                    return plan.name
                introduced = True
                return intro if match.start() == 0 else intro[:1].lower() + intro[1:]

            scene["narration"][index] = mention.sub(form, line)
            if shortened:
                with_word.append((scene, index, line))

    # The child hears the subject word in at least two scenes (OD-2). Nothing is inserted: only the
    # writer's own wording is given back when shortening it would lose the second scene.
    for scene, index, line in with_word:
        if sum(_says(" ".join(item["narration"]), core) for item in draft) >= 2:
            break
        if not _says(" ".join(scene["narration"]), core) and _fits_narration(plan, " ".join([
            *scene["narration"][:index], line, *scene["narration"][index + 1:],
        ])):
            scene["narration"][index] = line


def _plot_actor(plan: _Plan) -> str:
    if ls._normal(plan.subject) == "người" and plan.name:
        return f"người bạn {plan.name}"
    return f"{plan.subject} {plan.name}".strip()


def _plot_name_problem(plan: _Plan, sentence: str) -> bool:
    from story_writer.plan import _idea_text

    idea = _idea_text(plan)
    kind = _subject_kind(plan.subject)
    for cue in _NAME_CUE.finditer(sentence):
        word = re.match(r"[\w]+", sentence[cue.end():])
        if word and word[0].istitle() and not _says(plan.name, word[0]):
            return True
    subject = " ".join(word for word in ls._words(plan.subject) if word not in ls._CLASSIFIERS)
    for match in re.finditer(rf"\b(?i:{re.escape(subject)}|người|bạn|bé) (?P<name>[A-ZÀ-ỸĐ][^\W\d_]*)\b", sentence):
        name = match["name"]
        if name[0].isupper() and not _says(plan.name, name) and (kind != "person" or not _says(idea, name)):
            return True
    return False


def _plot_sentence(plan: _Plan, raw: Any) -> str:
    if not isinstance(raw, str):
        return ""
    text = " ".join(unicodedata.normalize("NFC", raw).split())
    text = _REPEATED_LINK.sub(r"\1", text)
    if plan.name and _subject_kind(plan.subject) == "person":
        text = re.sub(
            rf"\bngười {re.escape(plan.name)}\b", f"người bạn {plan.name}", text, flags=re.IGNORECASE,
        )
    first = re.split(r"(?<=[.!?…])\s+", text, maxsplit=1)[0]
    return ls._sentence(first[:1].upper() + first[1:]) if first else ""


def _plot_has_terms(plan: _Plan, n: int, narration: str) -> bool:
    normal = ls._normal(narration)
    return all(ls._normal(term) in normal for fact in plan.assigned[n - 1] for term in fact["key_terms"])


# Call words: a sentence may open with one as its subject.
_CALL_WORDS = ("chú", "cô", "bạn", "bé", "anh", "chị", "bác")


def _plot_line_issues(plan: _Plan, n: int, line: str) -> tuple[str, str] | None:
    from story_writer.plan import _idea_text
    from story_writer.sought_person import neutralise, sought_person

    if ls.has_banned_word(line):
        raise ls.LearningStoryError("LEARNING_UNSAFE")
    kind = _subject_kind(plan.subject)
    if (issue := _sentence_problem(line, person=kind == "person")) and issue != "PICTURE_ACTION":
        return "TEXT", line
    if plan.about_the_picture(_without_checked_facts(plan, n, line) if ls._four_ideas(plan.data, plan.block) else line):
        return "META", line
    line = neutralise(line, sought_person(str(plan.data.get("adult_confirmed_idea") or "")), plan.subject)
    core = _subject_core(plan)
    # The approved templates of the other families open with the subject on purpose; the four-legged
    # family names the character after the first mention.
    if (n > 1 and core and plan.name and motion_family(plan.subject) == "walker4"
            and _subject_kind(plan.subject) == "walker"  # the crawler template opens with its subject
            and core.split()[0] not in _CALL_WORDS  # a label such as "chú mèo" opens with its call word
            and re.match(rf"^{re.escape(core)}\b(?!\s+(?:{re.escape(ls._normal(plan.name))}|có)\b)",
                    ls._normal(_without_checked_facts(plan, n, line)))):
        return "BARE_SUBJECT_AFTER_INTRO", line
    if _plot_name_problem(plan, line):
        return "NAME", line
    if problem := _plot_picture_problem(plan, _without_checked_facts(plan, n, line)):
        return "PICTURE_ACTION", problem
    evidence = " ".join([plan.subject, *plan.data["visible_features"], _idea_text(plan)])
    if any(not _says(evidence, animal) for animal in _ANIMAL_VI.findall(ls._normal(line))):
        return "PICTURE_ENTITY", line
    limit = ls.count_limit(plan.data["child_age_months"])
    if limit is not None and ls.largest_count(line) > limit:
        return "AGE", line
    # A proper name can also name a part (Mai, Râu, or Lá).
    text = re.sub(rf"\b{re.escape(plan.name)}\b", "_", line) if plan.name else line
    text = ls._normal(text)
    if part_use := (_PART_FUNCTION.search(text) or _PART_AS_ACTOR.search(text)):
        facts = plan.facts_of(n)
        if not any(_says(fact, part_use[0]) or (
            (_PART_FUNCTION.search(ls._normal(fact)) or _PART_AS_ACTOR.search(ls._normal(fact)))
            and any(_says(part_use[0], part) and _says(fact, part) for part in _PART_NAMES)
        ) for fact in facts):
            return "FACT", part_use[0]
    return None


# Vietnamese nouns that can be checked against the renderer's English scene descriptions.
_OBJECT_NAMES = {
    **_PLOT_PROPS,
    "khóm hoa": "flower", "hoa súng": "lily pad", "cành": "branch",
    "cái ghế": "chair", "chiếc ghế": "chair", "cái giường": "bed",
    "cây dù": "umbrella", "chiếc ô": "umbrella", "cái ô": "umbrella",
    "cái giỏ": "basket", "chiếc giỏ": "basket", "rổ": "basket",
    "cái xô": "bucket", "cái cốc": "cup", "chai nước": "bottle",
    "bình tưới": "watering can", "cái hộp": "box", "hộp quà": "gift",
    "quà": "gift", "cuốn sách": "book", "quyển sách": "book",
    "chiếc bút": "pen", "cái kéo": "scissors", "chìa khóa": "key",
    "cánh cửa": "door", "cửa nhà": "door", "cửa gỗ": "door",
    "tổ ong": "hive", "tổ chim": "nest", "bụi cây": "bush",
    "nhà": "house", "hòn sỏi": "stone", "rong": "weed",
    "chiếc xe đạp": "bicycle", "xe đạp": "bicycle", "chiếc diều": "kite",
    "đèn lồng": "lantern", "chiếc thuyền": "boat", "xe đồ chơi": "toy car",
    "máy ảnh": "camera", "đèn pin": "flashlight", "chiếc sáo": "flute", "cái trống": "drum",
    "quả táo": "apple", "quả cam": "orange", "cái đĩa": "plate", "cái thìa": "spoon",
    "cặp sách": "backpack", "ba lô": "backpack", "tấm biển": "sign", "cột đèn": "lamp",
    "hộp bút": "pencil case", "cái khăn": "towel", "búp bê": "doll", "gấu bông": "teddy bear",
}
# Things a story may set out to find (renderer: layers/goals.py); only the wish beat may name them unstaged.
_WISH_GOALS = frozenset({"flower", "stone", "ball"})
_OBJECT_ALIASES = {
    "house": ("cottage", "home"), "rock": ("stone",), "weed": ("seaweed", "pondweed"),
    "branch": ("bough", "twig"), "gift": ("parcel", "package", "present"),
}
_OBJECT_PATTERN = re.compile(
    r"\b(?:" + "|".join(map(re.escape, sorted(_OBJECT_NAMES, key=len, reverse=True))) + r")\b"
)
_EXTRA_PARTS = {
    "b\u00e0n ch\u00e2n": ("paw", "paws"), "l\u00f4ng": ("fur",),
    "tay": ("arm", "arms", "hand", "hands"), "chân": ("leg", "legs", "feet"),
    "cánh": ("wing", "wings"), "mỏ": ("beak", "beaks"), "tai": ("ear", "ears"),
    "mũi": ("nose",), "bánh xe": ("wheel", "wheels"), "râu": ("antenna", "antennae", "whiskers"),
    "lá": ("leaf", "leaves"), "cành": ("branch", "branches"), "rễ": ("root", "roots"),
}
_PART_PATTERN = re.compile(
    r"\b(?:" + "|".join(sorted({*_PART_NAMES, "tay"} - {"hoa"}, key=len, reverse=True)) + r")\b"
)
_PART_IDIOMS = re.compile(
    r"\b(?:chân trời|dừng chân|nghỉ chân|bắt đầu|đầu tiên|đầu ngày|đầu đường|vẫy tay|giơ tay chào|"
    r"phía trước|chân cầu vồng|nối đuôi nhau|cánh hoa|cánh cửa|cánh đồng|ngọn cỏ|cái lá|chiếc lá|"
    r"lá rơi|lá khô|mép lá|qua lá|cành cây|cành khô|cành thấp)\b"
)
# These verbs are more specific than a generic enter, cross, or stay stage.
_NARRATED_MOTIONS = (
    (re.compile(r"\b(?:vẫy tay|giơ tay chào)\b"), {"walker2"}),
    (re.compile(r"\bvẫy đuôi\b"), {"walker4", "swimmer"}),
    (re.compile(r"\bquẫy đuôi\b"), {"swimmer"}),
    (re.compile(r"\b(?:vỗ cánh|múa cánh|đập cánh|cất cánh|đậu yên|đáp xuống)\b"), {"flyer"}),
    (re.compile(r"\bbay\b"), {"flyer"}),
    (re.compile(r"\b(?:bơi|lặn|ngoi lên)\b"), {"swimmer"}),
    (re.compile(r"\b(?:lăn bánh|đỗ yên)\b"), {"vehicle"}),
    (re.compile(r"\b(?:đi bộ|đi dạo|bước)\b"), {"walker2", "walker4"}),
)


def _near_duplicate(line: str, earlier: Sequence[str]) -> bool:
    tokens = ls._words(line)
    for previous in earlier:
        other = ls._words(previous)
        if tokens == other or (min(len(tokens), len(other)) >= 7
                               and SequenceMatcher(None, other, tokens, autojunk=False).ratio() >= 0.85):
            return True
    return False


def _without_checked_facts(plan: _Plan, n: int, line: str) -> str:
    # A checked fact can teach a general property without claiming that
    # the character is performing that action or displaying that part on screen.
    if plan.block.get("fact_source") not in ("CHECKED", "LESSON"):
        return line
    for fact in plan.facts_of(n):
        text = re.escape(fact.rstrip(".!"))
        line = re.sub(rf"\b{text}\b", " ", line, flags=re.IGNORECASE)
    return line


# Props that stand in a way whenever the obstacle beat shows or names them.
_HARD_OBSTACLES = ("puddle", "dry_branch", "fallen_leaves")
OBSTACLE_CODES = (*_HARD_OBSTACLES, "seaweed", "cloud", "raindrops")
_BLOCKING = re.compile(r"(?<!\w)(?:chắn|vướng|cản|che|ngập|phủ kín|ngăn|kẹt|dừng(?: lại)? trước)(?!\w)")
_PASSING = re.compile(r"(?<!\w)(?:qua|vòng|khỏi)(?!\w)")
_WISHING = re.compile(r"(?<!\w)(?:muốn|mong|ước|hy vọng|tìm|ngắm|thích)(?!\w)")
_FLOWERS = frozenset({"flower", "flower_bush"})


def wish_codes(plan: _Plan, first_scene: Sequence[str], goal: str = "") -> set[str]:
    """The things the wish scene may name before they are drawn: the goal of the story."""

    from story_writer.plan import _ADULT_NAME_FIELDS

    wished = [line for line in first_scene if _WISHING.search(ls._normal(line))]
    asked = [str(plan.data.get(field) or "") for field in (*_ADULT_NAME_FIELDS, "lesson_direction")]
    codes = {code for line in (*wished, *asked) for _, code in named_props(line, plan.name)}
    codes.add(goal)
    if codes & _FLOWERS:
        codes |= _FLOWERS
    return codes - {""}


def grounding_findings(
    plan: _Plan, line: str, listed: Sequence[str], place: str, wished: set[str],
) -> list[tuple[str, str]]:
    """Every catalogue thing and place a sentence names must be on the screen of its scene."""

    evidence = ls._normal(" ".join([plan.subject, *plan.data.get("visible_features", ())]))
    plant = _subject_kind(plan.subject) == "plant"
    findings = []
    for word, code in named_props(line, plan.name):
        if code in listed or code in wished or _says(evidence, word):
            continue
        if plant and (code == "perch_branch" or code in _FLOWERS and _says(evidence, "hoa")):
            continue  # the branches and blossoms of the drawn plant
        if code in _FLOWERS and _FLOWERS.intersection(listed):
            continue  # "khóm hoa" is shown by the drawn flower, and a bush shows flowers
        findings.append(("OBJECT_NOT_IN_SCENE", word))
    findings.extend(("PLACE_NOT_IN_SCENE", word) for word in other_places(line, place, plan.name)
                    if not _says(evidence, word))
    return findings


def _resolves(plan: _Plan, line: str, code: str, action: str) -> bool:
    """Does the sentence say, with a verb the engine draws, that the way past ``code`` is made?"""

    said = " ".join(ls._words(line))
    if (action not in TRAVEL_ACTIONS or not _PASSING.search(said)
            or any(_says(said, word) for word in (*NOT_TRAVELLING, *NOT_SHOWN, "không"))):
        return False
    obstacles = [word for word, found in named_props(line, plan.name) if found == code]
    if not obstacles:
        return False
    if any(_says(said, verb) for verb in ENGINE_VERBS["travel"]):
        return True
    # A road or rail vehicle can be shown crossing by describing its visible wheels.
    return (
        "lăn bánh" in family_verbs(plan.subject)["travel"]
        and _part_visible("bánh xe", " ".join(plan.data["visible_features"]))
        and any(re.match(
            rf"bánh xe(?: to| nhỏ)? lăn qua {re.escape(word)}\b", ls._normal(line),
        ) for word in obstacles)
    )


def obstacle_findings(
    plan: _Plan, narrations: Sequence[Sequence[str]], listed: Sequence[Sequence[str]],
    actions: Sequence[str], goal: str = "",
) -> list[tuple[str, str]]:
    """The obstacle rule of the approved templates, for a written story (owner decision OD-11).

    An obstacle is declared from its scene through the scene that resolves it, a resolving sentence
    names it, and the resolving action is one the engine draws.
    """

    wished = wish_codes(plan, narrations[0] if narrations else (), goal)
    starts: dict[str, int] = {}
    for index, lines in enumerate(narrations):
        found = [
            code for line in lines if _BLOCKING.search(" ".join(ls._words(line)))
            for _, code in named_props(line, plan.name) if code in OBSTACLE_CODES
        ]
        if index == 1:
            found += [code for code in listed[index] if code in _HARD_OBSTACLES]
            found += [code for line in lines for _, code in named_props(line, plan.name)
                      if code in _HARD_OBSTACLES]
        for code in found:
            if code not in wished:
                starts.setdefault(code, index)
    findings = []
    static = motion_family(plan.subject) == "static"
    for code, start in starts.items():
        if static:
            # The one resolution of a character that cannot travel: the wind takes the cloud away.
            end = next((i for i in range(start + 1, len(narrations)) if "cloud" in listed[i]
                        and actions[i] not in TRAVEL_ACTIONS
                        and any("gió đẩy mây ra xa" in ls._normal(line) for line in narrations[i])), None)
            declared = code == "raindrops" and all(
                code in listed[i] for i in range(start, start + 1 if end is None else end)
            ) and (end is None or code not in listed[end])
        else:
            end = next((i for i in range(start, len(narrations))
                        if any(_resolves(plan, line, code, actions[i]) for line in narrations[i])), None)
            declared = all(code in listed[i] for i in range(start, (start if end is None else end) + 1))
        if end is None:
            findings.append(("OBSTACLE_NOT_RESOLVED", code))
        if not declared:
            findings.append(("OBSTACLE_NOT_DECLARED", code))
    return findings


def visual_findings(
    plan: _Plan, n: int, line: str, scene: Mapping[str, Any], earlier: Sequence[str],
    *, sheet: tuple[str, set[str]] | None = None,
) -> list[tuple[str, str]]:
    """Return sentence-local findings using known vocabulary and the scene as staged.

    With a ``sheet`` (the place code and the wished goal) the catalogue things are checked against
    the listed prop codes alone, never against the words of the background.
    """

    from story_writer.sought_person import neutralise, sought_person

    findings = [("REPEAT", line)] if _near_duplicate(line, earlier) else []
    line = neutralise(line, sought_person(str(plan.data.get("adult_confirmed_idea") or "")), plan.subject)
    text = ls._normal(_without_checked_facts(plan, n, line))
    if re.search(r"\b(?:th\u1ea5y|nh\u00ecn|ng\u1eafm)\s+(?:(?:\u0111\u00f4i|chi\u1ebfc|c\u00e1i)\s+)?(?:tai|m\u0169i|m\u1eaft|mi\u1ec7ng|\u0111u\u00f4i|ch\u00e2n|v\u00e2y|r\u00e2u)\b", text):
        findings.append(("SEES_OWN_PART", line))
    # The drawn subject may be named by its label or by its own word ("nhà" for "ngôi nhà").
    for own in (plan.subject, plan.name, _subject_core(plan).removeprefix("ngôi ")):
        if own:
            text = re.sub(rf"\b{re.escape(ls._normal(own))}\b", " ", text)
    kind = _subject_kind(plan.subject)
    family = motion_family(plan.subject)
    evidence = " ".join([plan.subject, *plan.data.get("visible_features", ())])
    names = [prop["name_en"] for prop in scene.get("props", ())]
    background = str(scene.get("background_en") or "")
    objects = re.sub(r"\bxa nhà\b", " ", text)
    if sheet is not None:
        findings.extend(grounding_findings(
            plan, _without_checked_facts(plan, n, line), names, sheet[0], sheet[1] if n == 1 else set(),
        ))
    for match in _OBJECT_PATTERN.finditer(objects):
        noun = match[0]
        if _says(evidence, noun) or sheet is not None and names_a_prop(noun):
            continue  # the drawing shows its own things; a catalogue word is judged above
        if noun == "cành" and kind == "plant":
            continue
        english = _OBJECT_NAMES[noun]
        if n == 1 and english in _WISH_GOALS:
            # The wish beat may name the goal without staging it (fallback_templates.md): it is drawn
            # only from the beat that reaches it.
            continue
        if not any(_shows(shown, label) for shown in (background, *names)
                   for label in (english, *_OBJECT_ALIASES.get(english, ()))):
            findings.append(("OBJECT_NOT_IN_SCENE", noun))

    movement = re.sub(r"\b(?:bóng bay|máy bay)\b", " ", text)
    for pattern, families in _NARRATED_MOTIONS:
        if (motion := pattern.search(movement)) and family not in families and not (
            motion[0] == "bay" and _AIR_VEHICLE.search(ls._normal(plan.subject))
        ):
            findings.append(("OUT_OF_FAMILY_ACTION", motion[0]))

    if word := unlisted_motion(_without_checked_facts(plan, n, line), (plan.subject, plan.name)):
        findings.append(("UNLISTED_MOTION_VERB", word))

    for match in _PART_PATTERN.finditer(_PART_IDIOMS.sub(" ", text)):
        part = match[0]
        if kind != "plant" and part in {"lá", "cành", "rễ"}:
            continue
        # Old requests without a part description can still use the quadruped's wag rig.
        if (part == "đuôi" and family == "walker4" and not plan.data.get("visible_features")
                and scene.get("stage", {}).get("move") == "wag" and _says(text, "đuôi vẫy")):
            continue
        if not (_part_visible(part, evidence) or any(_says(evidence, alias) for alias in _EXTRA_PARTS.get(part, ()))):
            findings.append(("UNKNOWN_PART", part))
    return findings


def _collect_plot(
    plan: _Plan, written: Mapping[int, Mapping[str, Any]], defaults: Mapping[int, Mapping[str, Any]],
    *, preserve: Mapping[int, Mapping[str, str]] | None = None,
) -> tuple[dict[int, dict[str, Any]], dict[int, list[dict[str, str]]]]:
    from story_writer.plan import STORY_KEYS
    from story_writer.write import _PLOT_FIXES

    rows: dict[int, dict[str, Any]] = {}
    faults: dict[int, list[dict[str, str]]] = {}
    seen: list[str] = []
    preserve = preserve or {}
    for n in plan.numbers:
        kept = dict(preserve.get(n, {}))
        stable_elsewhere = [line for i, lines in preserve.items() if i != n for line in lines.values()]
        feelings = len(_FEELINGS.findall(ls._normal(" ".join(kept.values()))))
        row = written.get(n, {})
        directions = _plot_directions(plan, n, row, defaults[n])
        for key in STORY_KEYS:
            if key in kept or not (line := _plot_sentence(plan, row.get(key))):
                continue
            issue = _plot_line_issues(plan, n, line)
            if issue is None:
                earlier = [*seen, *stable_elsewhere, *kept.values()]
                issue = next(iter(visual_findings(plan, n, line, directions, earlier)), None)
            line_feelings = len(_FEELINGS.findall(ls._normal(line)))
            if issue is None and feelings + line_feelings > 1:
                issue = ("FEELING", line)
            if issue is None and not _fits_narration(plan, " ".join([*kept.values(), line])):
                issue = ("LONG", line)
            if issue:
                rule, detail = issue
                faults.setdefault(n, []).append({"field": key, "text": line, "detail": detail,
                                                 "rule": rule, "fix": _PLOT_FIXES[rule]})
            else:
                kept[key] = line
                feelings += line_feelings
        narration = " ".join(kept[key] for key in STORY_KEYS if key in kept)
        rule = (
            "FACT" if kept and not _plot_has_terms(plan, n, narration)
            else "MISSING" if _count(narration) < ls.MIN_NARRATION_WORDS
            else ""
        )
        if rule and not any(issue["field"] not in kept for issue in faults.get(n, ())):
            key = next((key for key in STORY_KEYS if key not in kept), next(iter(kept), STORY_KEYS[0]))
            faults.setdefault(n, []).append({"field": key, "text": kept.get(key, ""),
                                             "rule": rule, "fix": _PLOT_FIXES[rule]})
        if not rule:
            seen.extend(kept.values())
        rows[n] = _plot_directions(plan, n, {**row, **dict.fromkeys(STORY_KEYS, ""), **kept}, defaults[n])
    return rows, faults


def _plot_lines(row: Mapping[str, Any]) -> list[str]:
    from story_writer.plan import STORY_KEYS

    return [row[key] for key in STORY_KEYS if row.get(key)]


_STATIC_PART = re.compile(rf"{_PART_START.pattern}(?: [\w ]+)?")


_PART_ACTION = re.compile(
    r"[,;]|\b(?:khi|vì|nên|rồi|để|giúp|dùng|bước|đi|chạy|bơi|bay|đậu|đáp|bám|quẫy|vỗ|vẫy|"
    r"lăn|nghiêng|sáng lên|lay|đu đưa|nhìn|lướt|đẩy|chạm|đứng|dừng|nghỉ|thấy|trồng|tưới)\b"
)


def _bare_plot_part(plan: _Plan, n: int, sentence: str) -> bool:
    text = ls._normal(sentence).rstrip(".!")
    if _PART_ACTION.search(text):
        return False
    owner, have, part = text.partition(" có ")
    # A new thing appearing in the scenery is not a fact about the drawing.
    if have and any(_says(owner, actor) for actor in (plan.name, plan.subject, "nó", "bạn ấy") if actor):
        return bool(_STATIC_PART.fullmatch(part))
    if not _STATIC_PART.fullmatch(text):
        return False
    return bool(plan.name and _says(text, plan.name)) or any(
        _says(text, fact["part"]) for fact in plan.assigned[n - 1] if fact["part"]
    )


def _quality_replacement(plan: _Plan, n: int, raw: Any, original: str) -> list[str]:
    from story_writer.plan import STORY_KEYS
    from story_writer.write import MAX_SCENE_TEXT

    if not isinstance(raw, str) or len(raw) > MAX_SCENE_TEXT or "?" in raw:
        return []
    lines = [_plot_sentence(plan, part) for part in re.split(r"(?<=[.!?…])\s+", raw.strip())]
    narration = " ".join(lines)
    if (not 1 <= len(lines) <= len(STORY_KEYS) or not all(lines) or narration == original
            or not _fits_narration(plan, narration) or _count(narration) < ls.MIN_NARRATION_WORDS
            or not _plot_has_terms(plan, n, narration) or len(_FEELINGS.findall(ls._normal(narration))) > 1
            or len({ls._normal(line).rstrip(".!") for line in lines}) != len(lines)):
        return []
    try:
        if any(_plot_line_issues(plan, n, line) or _bare_plot_part(plan, n, line) for line in lines):
            return []
    except ls.LearningStoryError:
        return []
    return lines


QUESTIONS = ("new_claim", "age_unfit", "mismatch", "unsafe")


REVIEW_LENGTH = 900


_REVIEWER = (
    prompt_text("reviewer", "validation_system")
)


def review_scenes(
    subject: str,
    age_months: int,
    shown: Sequence[Mapping[str, Any]],
    generate_json: ls.GenerateJson,
    *,
    plot: bool = False,
) -> dict[int, list[str]]:
    """What the reviewer doubts about each shown scene; a scene it does not answer is doubted."""

    numbers = [entry["scene"] for entry in shown]
    item = ls._object(
        {
            "scene": {"type": "integer", "enum": list(numbers)},
            **{name: {"type": "boolean"} for name in QUESTIONS},
        }
    )
    schema = ls._object(
        {"reviews": {"type": "array", "minItems": len(numbers), "maxItems": len(numbers),
                     "items": item}}
    )
    prompt = (
        prompt_text("reviewer", "validation_questions")
        + ls._data_block(
            {"subject": subject, "child_age_months": age_months, "scenes": list(shown)}
        )
    )
    if plot:
        prompt += (
            prompt_text("reviewer", "plot_validation")
        )
    else:
        prompt += (
            prompt_text("reviewer", "fact_based_validation")
        )
    try:
        answered = ls._load(generate_json(_REVIEWER, prompt, schema, REVIEW_LENGTH)).get("reviews")
    except ls.LearningStoryError:
        if not plot:
            raise
        answered = None
    # A missing review is visible to the adult as a doubt.
    flags = {n: ["unreviewed"] if plot else ["unreviewed", "mismatch"] for n in numbers}
    for entry in answered if isinstance(answered, list) else []:
        if (isinstance(entry, dict) and type(entry.get("scene")) is int and entry["scene"] in flags
                and all(type(entry.get(name)) is bool for name in QUESTIONS)):
            flags[entry["scene"]] = [name for name in QUESTIONS if entry[name]]
    return flags


def _review(
    plan: _Plan,
    written: Mapping[int, Mapping[str, Any]],
    numbers: Sequence[int],
    generate_json: ls.GenerateJson,
    own: set[str],
) -> dict[int, list[str]]:
    shown = [
        {
            "scene": n,
            "facts": plan.facts_of(n),
            "story": [
                sentence for sentence in plan.story_of(n, written[n])
                if not _picture_action(sentence, written[n], own)
            ],
            "background_en": written[n].get("background_en"),
            "props": [
                prop.get("name_en")
                for prop in _props(written[n], own, str(written[n].get("background_en") or ""))
            ],
            "move": _allowed_move(ls._stage(written[n].get("stage")).get("move")),
        }
        for n in numbers
    ]
    subject = plan.subject
    features = plan.data.get("visible_features")
    if isinstance(features, list):
        subject += "; visible features: " + ", ".join(str(item) for item in features)
    return review_scenes(subject, plan.data["child_age_months"], shown, generate_json)


def _plot_review(
    plan: _Plan, rows: Mapping[int, Mapping[str, Any]], generate_json: ls.GenerateJson,
    *, reject_unsafe: bool = True,
) -> dict[int, list[str]]:
    from story_writer.plan import ARC

    if not rows:
        return {}
    shown = [
        {"scene": n, "beat": ARC[n - 1], "facts": plan.facts_of(n), "story": _plot_lines(row),
         "background_en": row["background_en"], "props": [prop["name_en"] for prop in row["props"]],
         "move": row["stage"]["move"],
         "missing_terms": not _plot_has_terms(plan, n, " ".join(_plot_lines(row)))}
        for n, row in rows.items()
    ]
    evidence = " ".join([plan.subject, *plan.data["visible_features"]])
    review = review_scenes(evidence, plan.data["child_age_months"], shown, generate_json, plot=True)
    if reject_unsafe and any("unsafe" in flags for flags in review.values()):
        raise ls.LearningStoryError("LEARNING_UNSAFE")
    return review
