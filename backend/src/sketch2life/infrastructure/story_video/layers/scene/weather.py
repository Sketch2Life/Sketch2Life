"""What the words of a story tell of the sky: rain that starts and ends, a cloud the wind blows
away, a rainbow that is there and one that is only wished for.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from sketch2life.domain.layer_scene import Beat

SKY_THINGS: Final = frozenset({"cloud", "rainbow", "raindrops"})  # they stand on no ground
RAIN_GROWS_MS: Final = 700  # from the first drops to the whole shower, and back again
_CLOUD_LEAVES_MS: Final = 2_600  # the least time a blown cloud takes to go out of the picture

_WISH: Final = r"(?:muốn|mong|ước|chờ|đợi|hy vọng|hi vọng|khi nào|wish\w*|hop(?:e|es|ing)|wait\w*)"
_BLOWN: Final = (
    r"gió[^.!?]*?(?:đẩy|thổi|cuốn|xua)[^.!?]*?mây"
    r"|mây[^.!?]*?(?:bị (?:gió )?(?:thổi|đẩy|cuốn)|bay đi|trôi đi|tan (?:đi|dần|hết|biến))"
    r"|wind[^.!?]*?(?:blows?|push(?:es)?)[^.!?]*?clouds?"
)
# Words that always end the rain, wherever else in the scene the rain is named.
_ENDED: Final = (
    r"trời quang|tạnh mưa|hết mưa|cầu vồng hiện|rain stopped|stops raining|rainbow appears"
)
# Words that end it unless the rain is told of after them.
_CLEARING: Final = (
    r"mưa (?:\w+ )?(?:tạnh|ngừng|dứt|ngớt)|trời (?:\w+ )?tạnh"
    r"|nắng (?:\w+ )?(?:lên|hửng)"
    r"|(?:vệt sáng|tia nắng|ánh nắng|vệt nắng|mặt trời)[^.!?]{0,24}?\b(?:hé|ló|chiếu|hiện)"
    r"|cầu vồng[^.!?]{0,24}?\b(?:hiện|xuất hiện|mọc)"
    rf"|{_BLOWN}"
)
_RAIN: Final = r"\b(?:mưa|rain|raining)\b"


def _told(text: str) -> str:
    """``text`` without the sentences that only wish for something."""

    return " ".join(
        part for part in re.split(r"(?<=[.!?])\s+", text.casefold())
        if not re.search(rf"\b{_WISH}\b", part)
    )


def dries_up(text: str) -> bool:
    """Whether the words end the rain: they say so, or tell of the sky clearing (the sun comes
    out, a rainbow stands, the wind blows the clouds away) with no rain told of after it."""

    spoken = text.casefold()
    if re.search(rf"\b(?:{_ENDED})\b", _told(spoken)):
        return True
    clearing = [found.end() for found in re.finditer(rf"\b(?:{_CLEARING})\b", _told(spoken))]
    if not clearing:
        return False
    after = re.sub(r"\bsau (?:cơn |trận )?mưa\b", "", _told(spoken)[clearing[-1]:])
    return not re.search(_RAIN, after)


def rains_now(spoken: str, place: str, *, raining: bool, rained_at: str | None) -> bool:
    """Whether it rains in a scene: from the words that start or end the rain, else as before,
    but not at a new place the rain was never told of (the shower was where its words were)."""

    if dries_up(spoken):
        return False
    if re.search(_RAIN, spoken.casefold()):
        return True
    return raining and (rained_at is None or place == rained_at)


def rain_stops_at(beats: Sequence[Beat]) -> int | None:
    """When the words that end the rain begin (ms on the scene's clock)."""

    return next((beat.start_ms for beat in sorted(beats, key=lambda item: item.start_ms)
                 if dries_up(beat.text)), None)


def cloud_blown(beats: Sequence[Beat], duration_ms: int) -> tuple[int, int] | None:
    """From when to when the wind blows the cloud out of the picture, if the words say so."""

    for beat in sorted(beats, key=lambda item: item.start_ms):
        if re.search(rf"\b(?:{_BLOWN})\b", _told(beat.text)):
            end = max(beat.end_ms, beat.start_ms + _CLOUD_LEAVES_MS)
            return beat.start_ms, max(min(end, duration_ms), beat.start_ms + 1)
    return None


def only_wished(narration: str, pattern: str) -> bool:
    """Whether a thing (``pattern``) is named only in sentences that wish for it."""

    named = rf"(?<!\w)(?:{pattern})(?!\w)"
    return bool(re.search(named, narration.casefold())) and not re.search(
        named, _told(narration))


__all__ = [
    "RAIN_GROWS_MS", "SKY_THINGS", "cloud_blown", "dries_up", "only_wished", "rain_stops_at",
    "rains_now",
]
