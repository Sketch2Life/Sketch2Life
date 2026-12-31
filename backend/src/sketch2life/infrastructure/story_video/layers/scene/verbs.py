"""The verbs the layers engine can show, and when a scene's words say the subject travels.

Two kinds. A travel verb takes the subject across the picture while it is spoken, at the pace of
the verb. An in-place verb is shown where the subject stands. A verb in neither list is not shown:
the subject then only rests, so the script should not use it. ``ENGINE_VERBS`` is the one list a
script writer mirrors. Pure code.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Sequence
from typing import Final

from sketch2life.domain.layer_scene import Beat

# The paces, slowest first: how far the subject goes in a second (a share of the picture's width)
# and how long one step of a walker takes (seconds).
PACES: Final = {"stroll": (0.07, 0.75), "walk": (0.11, 0.6), "run": (0.2, 0.4)}

# What is heard -> its pace. Vietnamese and English; a longer phrase wins over a shorter one in it,
# and one marked "-" is heard and is no travel ("bay lên" rises in place).
TRAVEL_VERBS: Final = {
    "đi dạo": "stroll", "dạo chơi": "stroll", "dạo quanh": "stroll", "bò đi": "stroll",
    "bơi chậm": "stroll", "bay chậm": "stroll", "lượn": "stroll",
    "đi bộ": "walk", "bước đi": "walk", "đi tới": "walk", "đi đến": "walk", "đi tiếp": "walk",
    "đi về phía": "walk", "đi qua": "walk", "đi ra": "walk", "đi vào": "walk", "đi tìm": "walk",
    "đi khắp": "walk", "tiến tới": "walk", "tiến đến": "walk", "lại gần": "walk",
    "đi về": "walk",
    "đi thật": "walk", "đi cẩn thận": "walk", "đi chậm": "walk", "đi từ từ": "walk",
    "đi thong thả": "walk", "đi nhẹ nhàng": "walk", "đi chầm chậm": "walk", "đi lên": "walk",
    "đi xuống": "walk", "đi theo": "walk", "đi dọc": "walk", "đi quanh": "walk",
    "đi vòng": "walk", "đi sang": "walk", "đi trên": "walk", "đi thẳng": "walk",
    "đi mãi": "walk", "bước tới": "walk", "bước ra": "walk", "bước vào": "walk",
    "bước qua": "walk", "bước lên": "walk", "rảo bước": "walk", "tìm đến": "walk",
    "bước vòng": "walk", "bơi": "walk", "bay": "walk", "lăn bánh": "walk",
    # whoever pedals is riding: the wheels go round from the first push on the pedal
    "đạp bàn đạp": "walk", "đạp xe": "walk", "pedals": "walk",
    "chạy": "run", "phóng": "run", "đi nhanh": "run", "bơi nhanh": "run", "bay nhanh": "run",
    "bay lên": "-", "máy bay": "-", "bể bơi": "-", "hồ bơi": "-", "áo bơi": "-", "đồ bơi": "-",
    "strolls": "stroll", "wanders": "stroll", "crawls": "stroll", "glides": "stroll",
    "walks": "walk", "walk": "walk", "steps": "walk", "goes": "walk", "swims": "walk",
    "flies": "walk", "drives": "walk", "rolls": "walk",
    "runs": "run", "run": "run", "races": "run", "dashes": "run", "hurries": "run",
    "gallops": "run", "trots": "run", "zooms": "run",
}
# Words beside a travel verb that change its pace by one step.
_SLOWER: Final = (
    "chậm", "nhẹ nhàng", "thong thả", "từ từ", "chầm chậm", "cẩn thận", "rón rén", "slowly",
    "gently", "carefully",
)
_FASTER: Final = ("nhanh", "vội", "thật nhanh", "quickly", "fast", "faster")
# Said with a travel verb, these mean the subject is not travelling now.
_NOT_TRAVELLING: Final = (
    "dừng", "đứng yên", "đứng lại", "ngừng", "không đi", "không chạy", "muốn", "thích", "sẽ",
    "đã đi", "đã chạy", "stops", "stopped", "wants to", "likes to", "will",
)
# Shown where the subject stands. The first word of each entry names the engine's own movement.
IN_PLACE_VERBS: Final = {
    "stay": ("đứng", "đứng yên", "dừng lại", "ngồi", "nhìn", "ngắm", "thấy", "nghỉ", "thở",
             "stands", "stops", "looks", "sees", "rests", "sits"),
    "wag": ("vẫy đuôi", "ngoe nguẩy", "wags"),
    "wave": ("vẫy tay", "giơ tay chào", "waves"),
    "bob": ("nhún nhảy", "lắc lư", "gật gù", "bobs", "nods", "sways"),
    "play": ("chơi", "đùa", "lăn bóng", "mổ", "plays", "pecks"),
    "land_on": ("đậu", "đáp xuống", "lands", "perches"),
    "rise": ("bay lên", "cất cánh", "ngoi lên", "rises", "takes off"),
}
# What the engine cannot show at all: the subject would only rest while these are spoken.
NOT_SHOWN: Final = (
    "nhảy", "leo", "trèo", "ăn", "uống", "ngủ", "nằm", "cười", "khóc", "hát", "sủa", "kêu",
    "đào", "cầm", "ôm", "ném", "mở", "đóng", "quay đầu", "jumps", "climbs", "eats", "drinks",
    "sleeps", "lies down", "sings", "barks", "digs", "holds", "throws", "turns round",
)
ENGINE_VERBS: Final = {
    "travel": tuple(verb for verb, pace in TRAVEL_VERBS.items() if pace in PACES),
    "in_place": tuple(verb for verbs in IN_PLACE_VERBS.values() for verb in verbs),
    "not_shown": NOT_SHOWN,
}
# The stage actions that a heard travel verb may turn into a way across the picture.
_STANDING_ACTIONS: Final = ("stay", "wag", "bob", "enter", "cross")
_SHORTEST_MS: Final = 600  # a shorter clause leaves no time for a step
_CLEAR_MS: Final = 400  # the subject stands this long before and after its part is pointed at

Span = tuple[int, int, str]  # from, to (milliseconds on the scene's clock) and the pace


def _normal(text: str) -> str:
    spoken = unicodedata.normalize("NFC", text).casefold()
    return f" {' '.join(re.findall(r'[^\W_]+', spoken))} "


def _said(text: str, phrases: Sequence[str]) -> bool:
    return any(f" {phrase} " in text for phrase in phrases)


# What is heard when the subject goes round a thing: it passes behind it and comes out beyond.
_ROUND: Final = (
    "đi quanh", "đi vòng quanh", "vòng quanh", "đi vòng", "vòng qua", "chạy quanh",
    "walks round", "walks around", "goes round", "goes around",
)


def goes_round(text: str) -> bool:
    """Whether ``text`` says the subject goes round something."""

    return _said(_normal(text), _ROUND)


def pace_of(text: str) -> str | None:
    """The pace at which ``text`` says the subject travels; ``None`` when it does not say so."""

    spoken = _normal(text)
    if _said(spoken, _NOT_TRAVELLING):
        return None
    heard: list[str] = []
    for phrase in sorted(TRAVEL_VERBS, key=len, reverse=True):
        while f" {phrase} " in spoken:
            spoken = spoken.replace(f" {phrase} ", "  ", 1)
            heard.append(TRAVEL_VERBS[phrase])
    paces = list(PACES)
    found = [paces.index(pace) for pace in heard if pace in PACES]
    if not found:
        return None
    at = max(found)
    spoken = _normal(text)
    if _said(spoken, _FASTER):
        at += 1
    elif _said(spoken, _SLOWER):
        at -= 1
    return paces[min(max(at, 0), len(paces) - 1)]


def travel_spans(beats: Sequence[Beat], duration_ms: int | None = None) -> tuple[Span, ...]:
    """When the spoken clauses of a scene say the subject travels, in order. A clause that
    points at a part is none, and a travel clause gives way to one beside it: the subject stands
    while its part is pointed at, and travels for the rest of what the travel clause leaves.
    """

    def until(beat: Beat) -> int:
        return beat.end_ms if beat.sentence_end_ms is None else max(
            beat.end_ms, beat.sentence_end_ms
        )

    def points(beat: Beat) -> bool:
        return beat.part is not None or beat.kind == "PART"

    taught = [
        (beat.start_ms - _CLEAR_MS, until(beat) + _CLEAR_MS) for beat in beats if points(beat)
    ]
    spans: list[Span] = []
    for beat in sorted(beats, key=lambda item: item.start_ms):
        if points(beat):
            continue
        pace = pace_of(beat.text)
        start = max(0, beat.start_ms)
        end = until(beat)
        if duration_ms is not None:
            end = min(end, duration_ms)
        # What a pointed-at part beside this clause leaves of it: the longest free stretch.
        free = [(start, end)]
        for low, high in taught:
            free = [
                piece for first, last in free
                for piece in ((first, min(last, low)), (max(first, high), last))
                if piece[1] > piece[0]
            ]
        if not free:
            continue
        start, end = max(free, key=lambda piece: piece[1] - piece[0])
        if spans and start < spans[-1][1]:
            start = spans[-1][1]
        if pace is None or end - start < _SHORTEST_MS:
            continue
        spans.append((start, end, pace))
    return tuple(spans)


def travels(action: str) -> bool:
    """Is ``action`` one that a heard travel verb may replace with a way across the picture?"""

    return action in _STANDING_ACTIONS


__all__ = [
    "ENGINE_VERBS", "IN_PLACE_VERBS", "NOT_SHOWN", "PACES", "TRAVEL_VERBS", "Span", "pace_of",
    "goes_round", "travel_spans", "travels",
]
