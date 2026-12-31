"""The sounds a scene's own words tell of, heard as the words are said.

A story says what is heard in it ("mổ, mổ, mổ", "phun nước", "chuông reo"). Each such word gives
one short effect at the moment it is spoken, so a subject with no library call still has a scene
that sounds. Nothing here knows a subject: only the words decide.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Sequence
from typing import Final

from sketch2life.domain.layer_scene import Beat

# (the effect, the words that tell of it). The first that fits a place in the words wins it.
_TOLD: Final = tuple(
    (kind, re.compile(words)) for kind, words in (
        ("siren", r"ò e\b|hú còi|còi hú"),
        ("alarm", r"chuông (?:reo|kêu|báo)"),
        ("ring", r"bấm chuông|kính coong|reng reng"),
        ("toot", r"tu tu|tút tút"),
        ("whistle", r"tuýt|thổi còi|cho xe dừng"),
        ("heart", r"nghe tim|tim (?:\w+ )?đập"),
        ("breath", r"hít vào|hít thở|thở ra"),
        ("water", r"phun nước|hút nước|té nước|sóng (?:nhấp nhô|vỗ)|cập bến|lướt trên"),
        ("bubble", r"quẫy đuôi|lặn xuống"),
        ("whoosh", r"gió thổi|vù vù|bay lên|hạ cánh|lao (?:đi|tới)"),
        ("peck", r"\bmổ\b"),
        ("flap", r"vỗ (?:\w+ )?cánh|phành phạch|phe phẩy|vẫy tai"),
        ("rustle", r"sột soạt|lá rụng|đống lá"),
        ("sniff", r"đánh hơi|dí mũi|\bngửi\b"),
        ("stir", r"\bkhuấy\b"),
        ("pop", r"\bhái\b|\bnhặt\b"),
        ("twinkle", r"\bhát\b"),
        ("page", r"quyển sách|lật (?:trang|sách)|kể chuyện"),
        ("tick", r"đạp bàn đạp|bánh sau quay"),
        ("roll", r"lăn (?:bánh|êm)|chạy chậm lại"),
        ("thump", r"\bnhấc\b|đặt xuống|bỏ vào"),
        ("puff", r"dừng lại|\bđỗ\b"),
    )
)
_APART_MS: Final = 320  # two effects never start closer than this
_AGAIN_MS: Final = 1_600  # the same effect is not heard again sooner, but for a word said again
_END_MS: Final = 250  # an effect starts at least this long before its scene ends
# Words before a sound that make it a wish or a use, not a thing done now ("đi hái", "để mổ").
_NOT_YET: Final = re.compile(r"(?:\bmuốn|\bsẽ|\bđi|\bđể)\s$")
_SAME_MS: Final = 2_500  # a staged sound of this kind about then makes the told one needless


def heard(beats: Sequence[Beat], duration_ms: int) -> list[tuple[str, int]]:
    """``(effect, ms on the scene's clock)`` for each sound the spoken clauses tell of."""

    found: list[tuple[int, str, bool]] = []
    for beat in beats:
        text = unicodedata.normalize("NFC", beat.text).casefold()
        taken: list[tuple[int, int]] = []
        for kind, words in _TOLD:
            before = None
            for told in words.finditer(text):
                if any(told.start() < end and start < told.end() for start, end in taken):
                    continue
                if _NOT_YET.search(text[:told.start()]):
                    continue
                at = beat.start_ms + _said_at(beat, text, told.start())
                if _by_a_call(beat, at):
                    continue  # the real call is heard there
                taken.append(told.span())
                found.append((at, kind, before == kind))
                before = kind
    out: list[tuple[str, int]] = []
    for at, kind, again in sorted(found):
        if not 0 <= at < duration_ms - _END_MS:
            continue
        if out and at - out[-1][1] < (_APART_MS if not again else _APART_MS // 2):
            continue
        if not again and any(k == kind and at - when < _AGAIN_MS for k, when in out):
            continue
        out.append((kind, at))
    return out


def joined(
    staged: Sequence[tuple[str, int]], told: Sequence[tuple[str, int]],
) -> list[tuple[str, int]]:
    """``staged`` with the ``told`` sounds it does not already make at the same moment."""

    return [*staged, *(
        (kind, at) for kind, at in told
        if not any(k == kind and abs(at - when) < _SAME_MS for k, when in staged)
    )]


def _said_at(beat: Beat, text: str, place: int) -> int:
    """How long after the clause begins the word at ``place`` is said."""

    number = len(text[:place].split())
    if number < len(beat.words_ms) and len(beat.words_ms) == len(text.split()):
        return beat.words_ms[number][0]
    return round((beat.end_ms - beat.start_ms) * place / max(len(text), 1))


def _by_a_call(beat: Beat, at: int) -> bool:
    """Whether the subject's real call, joined to this clause, is still to end at ``at``."""

    return any(at <= beat.start_ms + last + 200 for _first, last in beat.calls_ms)


__all__ = ["heard", "joined"]
