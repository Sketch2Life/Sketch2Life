"""What each scene of a video shows (FEAT-099): one fact, one picture template, with a fallback that
is always true.

The ``layers`` video engine draws these plans. Nothing is shown that was not located in the drawing
or approved as an extra picture: a template that cannot be honest becomes a simpler one and records
what was wanted. Pure code: no files, images, HTTP or model.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import Final

from sketch2life.domain.drawn_part_words import LESSON_PART_WORDS
from sketch2life.domain.learning_script import count_limit, largest_count

TEMPLATES: Final = ("name", "part", "count", "move", "use", "change", "compare")
MOTIONS: Final = ("rest", "travel", "float", "hop", "sway", "spin")
EFFECTS: Final = ("none", "dust", "bubbles", "rain", "stars", "clouds", "leaves", "sparkles")
INVITATION_TEXT: Final = "Mình cùng đếm nhé"
_REVEAL_MS: Final = 1_500
_COUNT_IN_MS: Final = 320  # one more number of a count
_STACKED: Final = 0.5
_CHANGE_WORDS: Final = ("lớn lên", "mọc", "rụng", "trở thành", "biến thành", "nở")
_COMPARE_WORDS: Final = (
    "to hơn",
    "nhỏ hơn",
    "cao hơn",
    "thấp hơn",
    "dài hơn",
    "ngắn hơn",
    "nhanh hơn",
    "chậm hơn",
    "nặng hơn",
)
# "bò" is also a cow and "đi" alone is in too many sentences, so neither starts a movement.
_MOVE_WORDS: Final = {
    "chạy": "travel",
    "lăn": "travel",
    "bay": "float",
    "bơi": "float",
    "nhảy": "hop",
    "đi dạo": "travel",
    "đi bộ": "travel",
    "bước đi": "travel",
    "đi lại": "travel",
}
MOVE_WORDS: Final = frozenset(_MOVE_WORDS)
_NOT_MOVING: Final = ("máy bay", "sân bay")
_CLASSIFIERS: Final = frozenset({"con", "chiếc", "cái", "quả", "bông", "cây", "ngôi"})
_NUMBER_WORD: Final = re.compile(
    r"\d+|\b(?:hai|ba|bốn|năm|sáu|bảy|bẩy|tám|mười|trăm|nghìn|ngàn|triệu)\b"
)
_LEGACY_COUNTED_PARTS: Final = ("bánh xe", "chân", "tai", "mắt", "cánh", "vây", "râu", "đuôi")

Box = tuple[
    float, float, float, float
]  # left, top, right, bottom as shares of the subject's own box


@dataclass(frozen=True, slots=True)
class Beat:
    """One spoken clause on the scene's clock, with the fact it tells, if any."""

    text: str
    start_ms: int
    end_ms: int
    kind: str | None = None
    part: str | None = None
    visible_part: bool = False  # the director checked the part against the drawing description
    sentence_end_ms: int | None = None  # a sentence may span more than one spoken clause
    # When each word is heard, from ``start_ms``, read from the voice; empty when not known.
    words_ms: tuple[tuple[int, int], ...] = ()
    # When a real call (a bark, a toot) joined to the clause is loud, from ``start_ms``.
    calls_ms: tuple[tuple[int, int], ...] = ()


@dataclass(frozen=True, slots=True)
class Subject:
    name: str
    parts: Mapping[str, tuple[Box, ...]] = field(
        default_factory=dict
    )  # only parts that were located
    countable: frozenset[str] = (
        frozenset()
    )  # parts whose boxes are separate pieces of one kind, not just strokes
    pictures: frozenset[str] = (
        frozenset()
    )  # approved extra pictures, by the template that shows them
    motion: str = "rest"
    effect: str = "none"
    plant: bool = False


@dataclass(frozen=True, slots=True)
class Event:
    template: str
    start_ms: int
    end_ms: int
    label: str
    boxes: tuple[Box, ...] = ()
    count: int = 0
    wanted: str | None = None  # the template that could not be shown, when this one is its fallback
    motion: str = "rest"
    spoken_end_ms: int | None = None  # counts must reach the total before speech ends


@dataclass(frozen=True, slots=True)
class LayerScene:
    duration_ms: int
    motion: str
    effect: str
    events: tuple[Event, ...]
    reveal: bool = False
    invitation: tuple[int, int] | None = None
    flap_along: tuple[tuple[int, int], ...] = ()
    is_last: bool = False


def _normal(value: str) -> str:
    return " ".join(unicodedata.normalize("NFC", value).casefold().split())


def _said(text: str, phrase: str) -> bool:
    return f" {phrase} " in f" {' '.join(re.findall(r'[^\W_]+', _normal(text)))} "


def _counted(text: str, part: str) -> re.Match[str] | None:
    """The number said about this part: "hai cánh", "bốn cái chân"."""

    pattern = (
        rf"\b((?:một\s+)?đôi|mười\s+\w+|\w+\s+mươi(?:\s+\w+)?|{_NUMBER_WORD.pattern}|một|chín)"
        rf"\s+(?:(?:cái|chiếc|con)\s+)?{re.escape(part)}\b"
    )
    return re.search(pattern, text)


def _name_word(name: str) -> str:
    words = [word for word in _normal(name).split() if word not in _CLASSIFIERS]
    return words[0] if words else _normal(name)


def stacked(boxes: Sequence[Box]) -> bool:
    """Do the pieces lie one over another, each sharing at least half its width with every other?"""

    return len(boxes) > 1 and all(
        min(one[2], other[2]) - max(one[0], other[0])
        >= _STACKED * min(one[2] - one[0], other[2] - other[0])
        for index, one in enumerate(boxes)
        for other in boxes[index + 1 :]
    )


def _in_order(boxes: Sequence[Box]) -> tuple[Box, ...]:
    """How pieces are counted: from left to right, those that lie one over another from the top."""

    if stacked(boxes):
        return tuple(sorted(boxes, key=lambda box: box[1] + box[3]))
    return tuple(sorted(boxes, key=lambda box: (box[0] + box[2], box[1] + box[3])))


def _event_for(beat: Beat, subject: Subject, age_months: int) -> tuple[str, Event]:
    """The word that starts the picture and the picture itself (its times are set later)."""

    text = _normal(beat.text)
    number = largest_count(text)
    part = beat.part and _normal(beat.part)
    if beat.visible_part and part:
        # Older observation scripts stored whole phrases such as "bốn chân đứng thẳng".
        part = next((name for name in _LEGACY_COUNTED_PARTS if _counted(part, name)), part)
    if not part and number >= 2:
        part = next((name for name in subject.parts if _counted(text, _normal(name))), None)
    if not part and beat.kind == "PART":
        part = next((name for name in subject.parts if _said(text, _normal(name))), None)
    boxes = tuple(subject.parts.get(part, ())) if part else ()

    def made(template: str, trigger: str, **values: object) -> tuple[str, Event]:
        event = Event(template=template, start_ms=0, end_ms=0, **values)  # type: ignore[arg-type]
        return trigger, event

    def fallback(wanted: str, trigger: str) -> tuple[str, Event]:
        if boxes:
            return made("part", part or trigger, label=part, boxes=boxes, wanted=wanted)
        return made("name", trigger, label=subject.name, wanted=wanted)

    if part and (match := _counted(text, part)):
        trigger = match.group(1)
        if trigger.endswith("đôi"):
            number = 2 if beat.visible_part else 0
        else:
            number = largest_count(trigger) or {"một": 1, "chín": 9}.get(trigger, 0)
        limit = count_limit(age_months)
        within_limit = limit is None or number <= limit
        if number >= 2 and part in subject.countable and len(boxes) == number and within_limit:
            return made("count", trigger, label=part, boxes=_in_order(boxes), count=number)
        if beat.visible_part and beat.kind == "PART":
            if 1 <= number <= min(limit or 20, 20):
                return made("count", trigger, label=part, count=number)
            return made("part", part, label=part, boxes=boxes)
        if number >= 2:
            return fallback("count", trigger)
    if beat.kind == "PART" and part and (beat.visible_part or part in LESSON_PART_WORDS):
        return made("part", part, label=part, boxes=boxes)
    for template, phrases in (("change", _CHANGE_WORDS), ("compare", _COMPARE_WORDS)):
        phrase = next((phrase for phrase in phrases if _said(text, phrase)), None)
        if phrase:
            if template in subject.pictures:
                return made(template, phrase, label=subject.name)
            return fallback(template, phrase)
    moving = text
    for noun in _NOT_MOVING:
        moving = moving.replace(noun, " ")
    word = (
        "đi dạo" if beat.kind is None and _said(moving, "đi dạo")
        else next((word for word in _MOVE_WORDS if _said(moving, word)), None)
    )
    if word and (beat.kind in ("PART", "USE") or (beat.kind is None and word == "đi dạo")):
        return made("move", word, label=word, motion=_MOVE_WORDS[word])
    if beat.kind == "PART":
        if boxes:
            return made("part", part or "", label=part, boxes=boxes)
        return made("name", part or _name_word(subject.name), label=subject.name, wanted="part")
    if beat.kind == "USE":
        if "use" in subject.pictures:
            return made("use", "", label=subject.name)
        return made("name", "", label=subject.name, wanted="use")
    return made("name", _name_word(subject.name), label=subject.name)


def _trigger_ms(beat: Beat, trigger: str) -> int:
    """When the trigger word is spoken, taken as its place in the sentence."""

    text = _normal(beat.text)
    position = max(text.find(trigger), 0) if trigger else 0
    return beat.start_ms + round((beat.end_ms - beat.start_ms) * position / max(len(text), 1))


def _timed(events: Sequence[Event], duration_ms: int) -> tuple[Event, ...]:
    ordered = sorted(events, key=lambda event: event.start_ms)
    # Reserve room for later labels before deciding how long each may stay.
    # A count also needs the time its numbers take to come, one by one, before the total rests.
    minimums = [
        0 if event.template == "name"
        else 2000 + (_COUNT_IN_MS * (event.count - 1) if event.template == "count" else 0)
        for event in ordered
    ]
    latest = [duration_ms] * (len(ordered) + 1)
    for index in range(len(ordered) - 1, -1, -1):
        latest[index] = max(0, latest[index + 1] - minimums[index])

    timed = []
    previous_end = 0
    for index, event in enumerate(ordered):
        minimum = minimums[index]
        start = max(previous_end, min(event.start_ms, latest[index]))
        end = min(max(event.end_ms, start + minimum), latest[index + 1])
        if event.template == "name":
            following = ordered[index + 1].start_ms if index + 1 < len(ordered) else duration_ms
            end = min(end if event.end_ms else latest[index + 1], following)
        if start < end:
            timed.append(replace(event, start_ms=start, end_ms=end))
            previous_end = end
    return tuple(timed)


def plan_scene(
    *,
    beats: Sequence[Beat],
    subject: Subject,
    duration_ms: int,
    age_months: int,
    is_first: bool,
    is_last: bool,
) -> LayerScene:
    """One scene of the video: its events in speaking order, never two at the same time."""

    events = []
    for beat in beats:
        if beat.kind is None and not _said(beat.text, "đi dạo"):
            continue
        trigger, event = _event_for(beat, subject, age_months)
        start = min(_trigger_ms(beat, trigger), duration_ms)
        end = min(beat.end_ms, duration_ms)
        if start >= end:
            continue
        if event.template in ("part", "count") and not _said(beat.text, _normal(event.label)):
            continue
        if event.template != "name" and beat.sentence_end_ms is not None:
            end = min(beat.sentence_end_ms, duration_ms)
        spoken_end = None
        if event.template == "count":
            spoken_end = end
            # Begin during the sentence, even when the number is said near its end.
            start = max(beat.start_ms, min(start, end - 250 * event.count))
        events.append(replace(event, start_ms=start, end_ms=end, spoken_end_ms=spoken_end))
    if not events and is_first:
        events = [Event("name", min(_REVEAL_MS, duration_ms), 0, subject.name)]
    timed = _timed(events, duration_ms)
    # A part shown is put away before the next sentence is heard, so its mark is not still on
    # the subject when the words already tell it to do something else; never while the words
    # that name it are still being said.
    heard = sorted({beat.start_ms for beat in beats})
    put_away = []
    for event in timed:
        # The words that name it: the last ones begun by the time it is shown, or the first
        # ones when it is shown before any words begin (its mark may come up a little early).
        naming = max((start for start in heard if start <= event.start_ms),
                     default=heard[0] if heard else event.start_ms)
        following = next((start for start in heard if start > naming), None)
        said_until = max(
            (beat.end_ms for beat in beats if beat.start_ms <= naming), default=0,
        )
        if (event.template == "part" and following is not None
                and following - _PUT_AWAY_MS < event.end_ms):
            end = max(following - _PUT_AWAY_MS, min(said_until, event.end_ms), event.start_ms + 1)
            event = replace(event, end_ms=end)
        put_away.append(event)
    timed = tuple(put_away)
    return LayerScene(
        duration_ms=duration_ms,
        motion=subject.motion,
        effect=subject.effect,
        events=timed,
        reveal=is_first,
        is_last=is_last,
        flap_along=_flap_along(beats, duration_ms),
    )


_PUT_AWAY_MS: Final = 300  # a part's mark fades out over this long, gone when the next is heard
_FLAP_PAUSE_MS: Final = 4_000  # the longest the wings go on flapping after the invitation


def _flap_along(beats: Sequence[Beat], duration_ms: int) -> tuple[tuple[int, int], ...]:
    """When the wings flap with the child: while the invitation is spoken and through the pause
    left after it, in which the child flaps along. Without this the pause is a still picture.
    """

    spans = []
    ordered = sorted(beats, key=lambda beat: beat.start_ms)
    for number, beat in enumerate(ordered):
        if not _said(beat.text, "vỗ cánh") or not any(
            _said(beat.text, cue) for cue in ("cùng", "hãy", "thử", "nhé")
        ):
            continue
        spoken = min(beat.end_ms, duration_ms)
        following = min(
            (later.start_ms for later in ordered[number + 1:] if later.start_ms >= spoken),
            default=duration_ms,
        )
        until = min(following, spoken + _FLAP_PAUSE_MS)
        # Whole flaps of one second each, so that the wings are open again when it ends.
        until = beat.start_ms + (until - beat.start_ms) // 1000 * 1000
        spans.append((beat.start_ms, max(spoken, until)))
    return tuple(spans)


__all__ = [
    "Beat",
    "Box",
    "EFFECTS",
    "Event",
    "INVITATION_TEXT",
    "LayerScene",
    "MOTIONS",
    "Subject",
    "TEMPLATES",
    "plan_scene",
    "stacked",
]
