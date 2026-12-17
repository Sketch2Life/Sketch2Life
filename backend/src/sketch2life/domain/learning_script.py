"""The learning script of a Parent video (FEAT-094 plan Rev 2, section 6, and Amendment A).

One text: what the adult confirms is what the video says. The story model writes it; these rules are checked again here
so that a worker answer can never skip them. Pure code: no files, HTTP or model.
"""

from __future__ import annotations

import logging
import math
import re
import unicodedata
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Final

from sketch2life.domain.layer_stage import checked_proposal, proposal_record
from sketch2life.domain.preschool_content import IDEA_KINDS, check_fact_text
from sketch2life.domain.video_direction import checked_direction, checked_review

_LOG: Final = logging.getLogger(__name__)

# Where the narration came from (stage S5): stored with the learning block, never shown to a client
# and never hashed. A block without the pair means "not recorded".
SOURCE_KEYS: Final = ("script_source", "scene_sources")
SCRIPT_SOURCES: Final = ("MODEL", "MIXED", "TEMPLATE")
SCENE_SOURCES: Final = ("MODEL", "TEMPLATE")

SCENE_SECONDS: Final = 10
# Scene length from the narration (owner decision 2026-12-02), for the five-scene video of seven
# seconds a scene: each scene is as long as its voice needs, at least MIN_SCENE_SECONDS and at most
# the band's seven, and the whole video stays inside the SRS window (30 s) and the band's 35 s.
# The worker keeps the same function (``deployment/modal/srs_v23/learning_story.py``).
SPEECH_LETTERS_PER_SECOND: Final = 15.74  # measured on the owner's render: 340 letters in 21.6 s
# Owner decision of 2026-12-03: the only tempos a video voice may be rendered at. The story's
# learning block says which one (``voice_tempo``); a block without it is spoken as synthesized.
VOICE_TEMPOS: Final = (1.0, 0.91)
VOICE_MARGIN_MS: Final = 700  # the lead-in (400 ms) and the tail (300 ms) of a scene
MIN_SCENE_SECONDS: Final = 5
MIN_VIDEO_SECONDS: Final = 30
MIN_FACTS: Final = 3  # drafted facts may fall short of the band's number, never below this
# FEAT-101: CHECKED was looked up and checked by two requests and code; OBSERVATION says what the
# drawing shows. Neither was checked by a person.
FACT_SOURCES: Final = ("CARD", "LESSON", "AI_DRAFT", "CHECKED", "OBSERVATION")
_VERIFIED_SOURCES: Final = ("CARD",)
_FACT_KEYS: Final = ("id", "kind", "part", "text", "key_terms")
_CLASSIFIERS: Final = frozenset({"con", "chiếc", "cái"})
_PERSON_WORDS: Final = frozenset({
    "bé", "người", "mẹ", "bố", "bà", "ông", "gái", "trai",
    "bác sĩ", "cô giáo", "thầy giáo", "công an", "cảnh sát", "cứu hỏa", "đầu bếp",
})
_CHILD_OPENINGS: Final = ("bé ", "em bé ", "con yêu ")
_PEOPLE_EN: Final = re.compile(
    r"\b(child|children|kid|kids|boy|boys|girl|girls|baby|toddler|person|people|man|woman|mother|father|mom|dad|"
    r"parent|parents|adult|adults|human|someone|hand|hands|finger|fingers)\b",
    re.IGNORECASE,
)


class LearningScriptError(ValueError):
    """A content-free code naming the first broken rule."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


@dataclass(frozen=True, slots=True)
class LearningBand:
    min_months: int
    max_months: int
    scene_count: int
    scene_seconds: int
    max_words: int
    fact_count: int


BANDS: Final = (
    # FEAT-098: about twice the words and more facts in the same scene length. The word caps keep
    # today's caption reading speed inside a 10 s scene.
    LearningBand(36, 71, 5, 7, 23, 4),
    LearningBand(72, 107, 6, SCENE_SECONDS, 32, 6),
    LearningBand(108, 120, 7, SCENE_SECONDS, 32, 7),
)


def fits_voice(scene_count: int, scene_seconds: int) -> bool:
    """Do the scenes of this request take their length from the narration?"""

    return scene_count == 5 and scene_seconds == 7


def voice_tempo_of(learning: Mapping[str, Any] | None) -> float:
    """The tempo of a learning block: 1.0 when it names none; a value outside the set is refused."""

    if not learning or "voice_tempo" not in learning:
        return 1.0
    value = learning["voice_tempo"]
    if type(value) not in (int, float) or value not in VOICE_TEMPOS:
        raise LearningScriptError("LEARNING_VOICE_TEMPO_INVALID")
    return float(value)


def scene_seconds_for(
    narrations: Sequence[str], nominal: int, *, voice_tempo: float = 1.0
) -> list[int]:
    """Whole seconds of every scene: the voice of its narration plus the margin, rounded up, between
    MIN_SCENE_SECONDS and ``nominal``; short scenes are lengthened (longest voice first) until the
    video reaches MIN_VIDEO_SECONDS. The sum never exceeds ``len(narrations) * nominal``."""

    letters = [sum(ch.isalnum() for ch in " ".join(text.split())) for text in narrations]
    rate = SPEECH_LETTERS_PER_SECOND * voice_tempo
    seconds = [
        min(nominal, max(MIN_SCENE_SECONDS, math.ceil(
            (count / rate * 1000 + VOICE_MARGIN_MS) / 1000)))
        for count in letters
    ]
    order = sorted(range(len(seconds)), key=lambda index: (-letters[index], index))
    while sum(seconds) < MIN_VIDEO_SECONDS and any(value < nominal for value in seconds):
        for index in order:
            if sum(seconds) < MIN_VIDEO_SECONDS and seconds[index] < nominal:
                seconds[index] += 1
    return seconds


def band_for_age_months(age_months: int) -> LearningBand:
    for band in BANDS:
        if type(age_months) is int and band.min_months <= age_months <= band.max_months:
            return band
    raise LearningScriptError("LEARNING_AGE_UNSUPPORTED")


def count_limit(age_months: int) -> int | None:
    """How far a video counts for this age, ``None`` for no limit.

    FEAT-099; the worker keeps the same table.
    """

    band_for_age_months(age_months)
    if age_months >= 108:
        return None
    if age_months >= 72:
        return 20
    return 10 if age_months >= 60 else 5


# "chín" is left out on its own ("quả chín" is ripe fruit); "một" is mostly an article.
_NUMBER_WORDS: Final = {
    "hai": 2, "ba": 3, "bốn": 4, "năm": 5, "sáu": 6, "bảy": 7, "bẩy": 7, "tám": 8,
    "mười": 10, "trăm": 100, "nghìn": 1_000, "ngàn": 1_000, "triệu": 1_000_000,
}
_UNITS_AFTER_TEN: Final = {
    "một": 1, "mốt": 1, "hai": 2, "ba": 3, "bốn": 4, "tư": 4, "năm": 5, "lăm": 5,
    "sáu": 6, "bảy": 7, "bẩy": 7, "tám": 8, "chín": 9,
}


def largest_count(text: str) -> int:
    """The largest number a sentence says, in digits or in Vietnamese words; 0 when it says none.

    The worker keeps the same function (``deployment/modal/srs_v23/learning_story.py``).
    """

    words = _words(text)
    found = [int(word) for word in words if word.isdigit()]
    for index, word in enumerate(words):
        if word == "mươi":
            found.append(10 * _UNITS_AFTER_TEN.get(words[index - 1] if index else "", 2))
        elif word == "mười":
            following = words[index + 1] if index + 1 < len(words) else ""
            found.append(10 + _UNITS_AFTER_TEN.get(following, 0))
        elif word in _NUMBER_WORDS:
            found.append(_NUMBER_WORDS[word])
    return max(found, default=0)


def _normal(value: str) -> str:
    return " ".join(unicodedata.normalize("NFC", value).casefold().split())


def _words(value: str) -> list[str]:
    return re.findall(r"\w+", _normal(value), flags=re.UNICODE)


def _subject_core(subject: str) -> str:
    words = _words(subject)
    return " ".join(word for word in words if word not in _CLASSIFIERS) or " ".join(words)


def _is_person(subject: str) -> bool:
    label = " ".join(_words(subject))
    if label.startswith(("xe ", "chiếc xe ", "ô tô ", "chiếc ô tô ")):
        return False
    return any(f" {phrase} " in f" {label} " for phrase in _PERSON_WORDS)


def _subject_names(subject: str) -> list[str]:
    """The words that name the subject in a narration: its label, and the short word the approved
    templates use for it ("bé" for a person, "xe" for a road vehicle, "chó", "mèo", "chim", "cá",
    "hoa", "cây", "nhà", "tàu")."""

    words = set(_words(subject))
    names = [_subject_core(subject)]
    if _is_person(subject):
        names.append("bé")
    if "xe" in words or {"ô", "tô"} <= words or {"car", "bus", "truck"} & words:
        names.append("xe")
    own = ("chó", "mèo", "chim", "cá", "hoa", "cây", "nhà", "tàu")
    names.extend(word for word in own if word in words)
    return names


def _contains(text: str, phrase: str) -> bool:
    return f" {phrase} " in f" {' '.join(_words(text))} "


_NAME_LIMIT: Final = 40


def _name_is_paired(narrations: Sequence[str], names: Sequence[str], called: str) -> bool:
    """Does the first mention of the name follow a subject word ("chú chó Na")?"""

    for narration in narrations:
        for sentence in re.split(r"[.!?…]+", narration):
            spoken = f" {' '.join(_words(sentence))} "
            at = spoken.find(f" {called} ")
            if at >= 0:
                before = spoken[: at + 1]
                return any(before.endswith(f" {name} ") for name in names)
    return False


def subject_repeated(narrations: Sequence[str], *, subject: str, character_name: str = "") -> bool:
    """The subject word in at least two scenes and the character in at least three (owner decision
    OD-2): once the first mention pairs the subject word with the name, the name alone counts.

    The worker keeps the same rule (``deployment/modal/srs_v23/learning_story.py``)."""

    names = [name for name in _subject_names(subject) if name]
    called = " ".join(_words(character_name))
    paired = bool(called) and _name_is_paired(narrations, names, called)
    by_word = named = 0
    for narration in narrations:
        word = any(_contains(narration, name) for name in names)
        by_word += word
        named += word or (paired and _contains(narration, called))
    return by_word >= 2 and named >= 3


def _character_name(learning: Mapping[str, Any]) -> str:
    """The name the worker gave the character: transient input of the naming rule, never part of the
    stored block. Anything unusable counts as no name."""

    name = learning.get("character_name")
    return name if isinstance(name, str) and len(name) <= _NAME_LIMIT else ""


def _text(value: Any, *, limit: int) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise LearningScriptError("LEARNING_SHAPE_INVALID")
    return value.strip()


def _prompt(value: Any) -> str:
    if (
        not isinstance(value, str)
        or not 8 <= len(value.strip()) <= 300
        or any(ch.isalpha() and not ch.isascii() for ch in value)
        or _PEOPLE_EN.search(value)
    ):
        raise LearningScriptError("LEARNING_PROMPT_NOT_ALLOWED")
    return value.strip()


def _facts(raw: Any) -> list[dict[str, Any]]:
    if not isinstance(raw, Sequence) or isinstance(raw, str) or not raw:
        raise LearningScriptError("LEARNING_SHAPE_INVALID")
    facts = []
    for item in raw:
        if not isinstance(item, Mapping) or item.get("kind") not in IDEA_KINDS:
            raise LearningScriptError("LEARNING_SHAPE_INVALID")
        terms = item.get("key_terms")
        if not isinstance(terms, Sequence) or isinstance(terms, str) or not 1 <= len(terms) <= 4:
            raise LearningScriptError("LEARNING_SHAPE_INVALID")
        part = item.get("part")
        facts.append(
            {
                "id": _text(item.get("id"), limit=40),
                "kind": item["kind"],
                "part": None if part is None else _text(part, limit=60),
                "text": _text(item.get("text"), limit=200),
                "key_terms": [_text(term, limit=40) for term in terms],
            }
        )
    if len({fact["id"] for fact in facts}) != len(facts):
        raise LearningScriptError("LEARNING_SHAPE_INVALID")
    return facts


def _source_pair(learning: Mapping[str, Any], scene_count: int) -> dict[str, Any]:
    """The source pair to store: empty when none was sent or when it breaks a rule. A broken pair is
    dropped and logged by code only; it never fails the story."""

    if not any(key in learning for key in SOURCE_KEYS):
        return {}
    script, scenes = learning.get("script_source"), learning.get("scene_sources")
    if not all(key in learning for key in SOURCE_KEYS):
        code = "LEARNING_SOURCE_INCOMPLETE"
    elif (
        not isinstance(script, str)
        or script not in SCRIPT_SOURCES
        or not isinstance(scenes, list)
        or any(not isinstance(source, str) or source not in SCENE_SOURCES for source in scenes)
    ):
        code = "LEARNING_SOURCE_INVALID"
    elif len(scenes) != scene_count:
        code = "LEARNING_SOURCE_LENGTH"
    elif script != (scenes[0] if len(set(scenes)) == 1 else "MIXED"):
        code = "LEARNING_SOURCE_INCONSISTENT"
    else:
        return {"script_source": script, "scene_sources": list(scenes)}
    _LOG.warning("learning_source_dropped reason=%s", code)
    return {}


def without_source_pair(story_content: Any) -> Any:
    """Stored story content as a client may see it: its learning block loses the source pair."""

    if not isinstance(story_content, Mapping):
        return story_content
    if not isinstance(story_content.get("learning"), Mapping):
        return story_content
    learning = {k: v for k, v in story_content["learning"].items() if k not in SOURCE_KEYS}
    return {**story_content, "learning": learning}


def check_learning_script(
    story: Mapping[str, Any],
    learning: Any,
    *,
    request: Mapping[str, Any],
    subject: str,
    age_months: int | None = None,
) -> dict[str, Any]:
    """The learning block to store, or ``LearningScriptError``."""

    if not isinstance(learning, Mapping) or learning.get("fact_source") not in FACT_SOURCES:
        raise LearningScriptError("LEARNING_SHAPE_INVALID")
    plot = request.get("plot") is True
    raw_facts = learning.get("facts")
    facts = [] if plot and raw_facts == [] else _facts(raw_facts)
    if plot and any(
        (not fact["part"] if fact["kind"] == "PART" else learning["fact_source"] != "LESSON")
        for fact in facts
    ):
        raise LearningScriptError("LEARNING_SHAPE_INVALID")
    given = request.get("facts") or []
    if given:
        wanted = {fact["id"]: (fact["text"], list(fact["key_terms"])) for fact in given}
        if any(wanted.get(fact["id"]) != (fact["text"], fact["key_terms"]) for fact in facts):
            raise LearningScriptError("LEARNING_FACT_CHANGED")
    scenes = story.get("scenes")
    plan = learning.get("scenes")
    count = request["scene_count"]
    if not isinstance(scenes, list) or not isinstance(plan, list) or len(scenes) != count or len(plan) != count:
        raise LearningScriptError("LEARNING_SCENE_COUNT")
    tempo = voice_tempo_of(learning)
    if tempo != 1.0 and not fits_voice(count, request["scene_seconds"]):
        raise LearningScriptError("LEARNING_VOICE_TEMPO_INVALID")
    if fits_voice(count, request["scene_seconds"]):
        lengths = scene_seconds_for(
            [scene.get("narration") if isinstance(scene.get("narration"), str) else "" for scene in scenes],
            request["scene_seconds"],
            voice_tempo=tempo,
        )
    else:
        lengths = [request["scene_seconds"]] * count
    by_id = {fact["id"]: fact for fact in facts}
    subject_is_person = _is_person(subject)
    told: list[str] = []
    narrations: list[str] = []
    checked = []
    for index, (scene, entry) in enumerate(zip(scenes, plan, strict=True), start=1):
        if not isinstance(entry, Mapping) or entry.get("scene_index") != index:
            raise LearningScriptError("LEARNING_SHAPE_INVALID")
        narration = _text(scene.get("narration"), limit=500)
        if scene.get("duration_ms") != lengths[index - 1] * 1000:
            raise LearningScriptError("LEARNING_SCENE_LENGTH")
        if len(narration.split()) > request["max_words"]:
            raise LearningScriptError("LEARNING_NARRATION_TOO_LONG")
        if not subject_is_person and _normal(narration).startswith(_CHILD_OPENINGS):
            raise LearningScriptError("LEARNING_CHILD_AS_PROTAGONIST")
        narrations.append(narration)
        fact_id, also = entry.get("fact_id"), entry.get("also_fact_id")
        if also is not None and fact_id is None:
            raise LearningScriptError("LEARNING_SHAPE_INVALID")  # a second fact needs a first one
        for told_id in (fact_id, also):
            if told_id is None:
                continue
            if told_id not in by_id:
                raise LearningScriptError("LEARNING_FACT_UNKNOWN")
            told.append(told_id)
            if any(_normal(term) not in _normal(narration) for term in by_id[told_id]["key_terms"]):
                raise LearningScriptError("LEARNING_FACT_TERM_MISSING")
        part = entry.get("part")
        stage = checked_proposal(entry.get("stage"))  # FEAT-099: only picks the picture behind
        direction = checked_direction(entry.get("direction"))  # FEAT-101: what is painted
        checked.append(
            {
                "scene_index": index,
                "fact_id": fact_id,
                **({} if also is None else {"also_fact_id": also}),
                "key_term": _text(entry.get("key_term"), limit=60),
                "part": None if part is None else _text(part, limit=60),
                "action_en": _prompt(entry.get("action_en")),
                "setting_en": _prompt(entry.get("setting_en")),
                **({} if stage is None else {"stage": proposal_record(stage)}),
                **({} if direction is None else {"direction": direction}),
            }
        )
    # Facts from a card or the lesson are all told; drafted facts may be fewer than asked, never
    # more.
    if plot:
        fewest = 0  # A plot can still be told when there are fewer than two grounded parts.
    elif not given and request.get("direction") and learning["fact_source"] == "LESSON":
        fewest = 1  # Equivalent statements from lesson notes can collapse to one fact.
    else:
        fewest = len(given) if given else MIN_FACTS
    preschool = (
        36 <= age_months <= 71
        if age_months is not None
        else request["max_words"] == BANDS[0].max_words
    )
    plot_limit = 4 if preschool and learning["fact_source"] == "LESSON" else 3
    most = min(plot_limit, request["fact_count"]) if plot else request["fact_count"]
    if sorted(told) != sorted(by_id) or not fewest <= len(by_id) <= most:
        raise LearningScriptError("LEARNING_FACT_NOT_TOLD_ONCE")
    if not subject_repeated(narrations, subject=subject, character_name=_character_name(learning)):
        raise LearningScriptError("LEARNING_SUBJECT_NOT_REPEATED")
    if preschool:
        # Preserve legacy facts and report only codes, never lesson or child text.
        for fact in facts:
            for code in check_fact_text(fact["text"]):
                _LOG.warning("preschool_fact_warning code=%s", code)
    review = checked_review(learning.get("review"), count)
    return {
        "fact_source": learning["fact_source"],
        "facts": facts,
        "scenes": checked,
        **({"voice_tempo": tempo} if "voice_tempo" in learning else {}),
        **({} if review is None else {"review": review}),
        **_source_pair(learning, count),
    }


def learning_view(learning: Mapping[str, Any] | None) -> dict[str, Any] | None:
    """What the adult sees beside the story: the learning points and whether a person had checked them."""

    if not learning or not learning["facts"]:
        return None
    view = {
        "fact_source": learning["fact_source"],
        "verified": learning["fact_source"] in _VERIFIED_SOURCES,
        "points": [fact["text"] for fact in learning["facts"]],
    }
    pages = learning.get("sources") or {}
    sources = [
        {"point": fact["text"], "title": page["title"], "url": page["url"]}
        for fact in learning["facts"]
        if (page := pages.get(fact["id"]))
    ]
    if sources:
        view["sources"] = sources
    doubts = (learning.get("review") or {}).get("scenes")
    if doubts:
        view["review"] = [dict(entry) for entry in doubts]
    return view


__all__ = [
    "BANDS",
    "FACT_SOURCES",
    "LearningBand",
    "LearningScriptError",
    "SCENE_SECONDS",
    "SCENE_SOURCES",
    "SCRIPT_SOURCES",
    "SOURCE_KEYS",
    "VOICE_TEMPOS",
    "band_for_age_months",
    "count_limit",
    "largest_count",
    "check_learning_script",
    "fits_voice",
    "scene_seconds_for",
    "subject_repeated",
    "learning_view",
    "voice_tempo_of",
    "without_source_pair",
]
