"""What the words hide under another thing, and what the subject carries home.

"Lá rụng che mất bóng" hides the ball under the leaves: the scene where the ball is next shown
has the leaves there too, and the ball comes out from under them. "Mướp đưa bóng về nhà" has the
subject carry the ball: it goes along at the mouth, not lying on the ground. Only the approved
prop codes are read, by the words that name them. Pure code.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Sequence
from typing import Final

from sketch2life.domain.layer_scene import Beat
from sketch2life.domain.layer_stage import SceneWords

# The words that name each approved prop code; a longer one is tried first.
_PROP_WORDS: Final = {
    "ball": ("quả bóng", "trái bóng", "bóng", "ball"),
    "yarn_ball": ("cuộn len", "yarn"),
    "red_ball": ("quả bóng", "trái bóng", "bóng", "ball"),
    "bone": ("khúc xương", "cục xương", "xương", "bone"),
    "fallen_leaves": ("đống lá", "lá rụng", "lá khô", "lá", "leaves", "leaf"),
    "flower_bush": ("bụi hoa", "bụi cây", "bụi", "bush"),
    "dry_branch": ("cành khô", "cành cây", "cành", "branch", "stick"),
    "white_pebble": ("viên sỏi", "hòn sỏi", "sỏi", "pebble", "stone"),
    "vegetables": ("rau", "vegetables"),
    "chair": ("ghế", "chair"),
}
_COVERING: Final = ("che mất", "che", "phủ", "vùi", "giấu", "lấp", "covers", "hides", "buries")
_CARRYING: Final = ("đưa", "mang", "tha", "ngậm", "carries", "brings")
_PASSIVE: Final = ("bị", "is covered", "is hidden")
_HOMEWARD: Final = ("về", "home", "back")
_HOME: Final = ("về nhà", "home")


def _spoken(text: str) -> str:
    words = unicodedata.normalize("NFC", text).casefold()
    return f" {' '.join(re.findall(r'[^\W_]+', words))} "


def _sentences(text: str) -> list[str]:
    return [piece for piece in re.split(r"[.!?;]+", text) if piece.strip()]


def _at(spoken: str, words: Sequence[str]) -> int | None:
    found = [spoken.find(f" {word} ") for word in words]
    return min((place for place in found if place >= 0), default=None)


def _named(sentence: str, codes: Sequence[str]) -> list[str]:
    """The codes a sentence names, in the order it says them."""

    spoken = _spoken(sentence)
    said = [
        (place, code) for code in codes
        if (place := _at(spoken, _PROP_WORDS.get(code, (code.replace("_", " "),)))) is not None
    ]
    return [code for _, code in sorted(said)]


def hidden_under(words: Sequence[SceneWords], thing: str) -> tuple[int, str] | None:
    """The scene whose words say something covers ``thing``, and what covers it."""

    codes = tuple(_PROP_WORDS)
    for scene in words:
        for sentence in _sentences(scene.narration):
            spoken = _spoken(sentence)
            verb = _at(spoken, _COVERING)
            if verb is None:
                continue
            # "lá che bóng": what covers is said before the verb, what is hidden after it;
            # "bóng bị lá che" turns them round.
            passive = _at(spoken, _PASSIVE) is not None and _at(spoken, _PASSIVE) < verb
            before = _named(spoken[:verb], codes)
            after = _named(spoken[verb:], codes)
            covers, hidden = (after, before) if passive else (before, after)
            if passive and not covers:
                covers = list(before[1:])
                hidden = before[:1]
            if thing in hidden and covers and covers[0] != thing:
                return scene.index, covers[0]
    return None


def revealed_in(words: Sequence[SceneWords], thing: str) -> tuple[int, str] | None:
    """The scene in which a hidden ``thing`` is found (the first after the one that hides it
    whose words name it), and what it comes out from under.
    """

    hidden = hidden_under(words, thing)
    if hidden is None:
        return None
    told_in, cover = hidden
    found = next(
        (scene.index for scene in words
         if scene.index > told_in and thing in _named(scene.narration, (thing,))),
        None,
    )
    return None if found is None else (found, cover)


def carried(narration: str, codes: Sequence[str]) -> str | None:
    """The thing (one of ``codes``) the words say the subject carries back home."""

    for sentence in _sentences(narration):
        spoken = _spoken(sentence)
        verb = _at(spoken, _CARRYING)
        back = _at(spoken, _HOMEWARD)
        if verb is None or back is None or back < verb:
            continue
        said = _named(sentence, codes)
        if said:
            return said[0]
    return None


def goes_home_with(narration: str) -> bool:
    """Whether the sentence that carries a thing says it is taken home."""

    return any(_at(_spoken(sentence), _HOME) is not None for sentence in _sentences(narration))


def said_at(beats: Sequence[Beat], code: str) -> Beat | None:
    """The first spoken clause that names ``code``."""

    return next(
        (beat for beat in sorted(beats, key=lambda item: item.start_ms)
         if _named(beat.text, (code,))),
        None,
    )


__all__ = ["carried", "goes_home_with", "hidden_under", "revealed_in", "said_at"]
