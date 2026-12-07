"""What each scene of a video is set in (FEAT-099 Rev 9): a place, a light, the things the words
name, how near the camera is and where the subject goes. Read from the words of the learning script,
filled in from what its writer proposed; every answer comes from a closed list.

Words and picture agree: a place or thing is shown only when it is named, and what cannot be shown
(or would not suit the subject) leaves the scene neutral and is recorded in ``wanted``. Pure code:
no files, images, HTTP or model.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Any, Final

from sketch2life.domain.layer_places import PLACES

LIGHTS: Final = ("day", "evening", "night")
VIEWS: Final = ("wide", "medium", "close")
THINGS: Final = ("flower", "hive", "branch", "tree", "nest", "house", "rock", "bush")
ACTIONS: Final = (
    "stay", "enter", "leave", "go_to", "land_on", "cross", "rise", "descend", "bob", "wag", "wave",
)
_MOST_THINGS: Final = 2
_WATERS: Final = ("water", "pond")
_HIVE_DWELLERS: Final = ("ong",)
_HOMES: Final = ("hive", "nest", "house")

# Phrases in order of preference within one text; the longest match at a place wins. A value
# beginning with "-" is read and ignored, so that "trái cây" is not a tree.
_PLACE_WORDS: Final = {
    "bãi biển": "beach", "bờ biển": "beach", "bãi cát": "beach",
    "tuyết": "snow", "mùa đông": "snow", "băng tuyết": "snow",
    "ngọn núi": "mountain", "núi": "mountain", "đồi": "mountain", "sườn đồi": "mountain",
    "beach": "beach", "seashore": "beach", "seaside": "beach", "sandy shore": "beach",
    "snow": "snow", "snowy": "snow", "winter": "snow",
    "mountain": "mountain", "mountains": "mountain", "hill": "mountain", "hills": "mountain",
    "dưới biển": "water", "đại dương": "water", "biển": "water", "dưới nước": "water",
    "ao": "pond", "hồ": "pond", "đầm": "pond",
    "rừng": "forest", "trang trại": "farm", "nông trại": "farm", "sân": "farm",
    "vườn": "garden", "đồng cỏ": "meadow", "cánh đồng": "meadow", "bãi cỏ": "meadow",
    "con đường": "road", "đường phố": "road", "phố": "road", "mặt đường": "road",
    "bầu trời": "sky", "trong phòng": "room", "trong nhà": "room", "căn phòng": "room",
    "underwater": "water", "ocean": "water", "sea": "water",
    "pond": "pond", "lake": "pond", "forest": "forest", "woods": "forest",
    "farm": "farm", "farmyard": "farm", "barn": "farm", "yard": "farm",
    "garden": "garden", "meadow": "meadow", "field": "meadow", "grassland": "meadow",
    "road": "road", "street": "road", "sky": "sky", "room": "room", "indoors": "room",
}
_LIGHT_WORDS: Final = {
    "ban đêm": "night", "đêm": "night", "trời tối": "night", "buổi tối": "night",
    "ánh trăng": "night", "trăng": "night",
    "chiều xuống": "evening", "buổi chiều": "evening", "chiều tà": "evening",
    "hoàng hôn": "evening", "mặt trời lặn": "evening",
    "night": "night", "moon": "night", "moonlight": "night", "stars": "night",
    "sunset": "evening", "evening": "evening", "dusk": "evening",
}
# "home" is the subject's own: a hive for a bee, a nest for others.
_THING_WORDS: Final = {
    "bông hoa": "flower", "khóm hoa": "flower", "hoa": "flower", "hoa quả": "-",
    "tổ ong": "hive", "tổ chim": "nest", "tổ rơm": "nest", "về tổ": "home", "trong tổ": "home",
    "bên tổ": "home", "cành cây": "branch", "cành": "branch", "bụi cây": "bush",
    "trái cây": "-", "cây cầu": "-", "gốc cây": "tree", "bóng cây": "tree", "cái cây": "tree",
    "trên cây": "tree", "cây to": "tree", "hàng cây": "tree",
    "ngôi nhà": "house", "căn nhà": "house", "về nhà": "house", "giữ nhà": "house",
    "tảng đá": "rock", "hòn đá": "rock", "đá bóng": "-",
    "flower": "flower", "flowers": "flower", "beehive": "hive", "hive": "hive", "nest": "nest",
    "branch": "branch", "bush": "bush", "tree": "tree", "house": "house", "cottage": "house",
    "rock": "rock", "stone": "rock",
}
_LACKING: Final = {
    "quả bóng": "ball", "cây cầu": "bridge", "con thuyền": "boat",
    "cái bàn": "table", "cái ghế": "chair", "cái giường": "bed",
}
# Going there, not "mang về tổ" (bringing something home later).
_GOING_HOME: Final = ("trở về", "bay về", "đi về", "bơi về", "chạy về")
_TOWARD: Final = re.compile(r" về (?:phía|hướng) ")  # says which way, not home
_LANDING: Final = ("đậu", "đáp xuống", "ngồi trên", "nằm trên", "ngồi chơi trên")
_RISING: Final = ("bay lên", "cất cánh", "lên cao", "ngoi lên", "bay vút")
_CROSSING: Final = (
    "đi đến", "bay đến", "bơi đến", "chạy đến", "đi tìm", "đi hết", "đi khắp", "bay khắp",
    "đi dạo", "chạy", "bay từ", "bơi từ", "lăn bánh", "bơi đi", "bay đi",
)
_LEAVING: Final = ("tạm biệt", "rời đi", "đi xa")
_ENTERING: Final = ("bay vào", "đi vào", "chạy vào", "bơi vào", "xuất hiện")


@dataclass(frozen=True, slots=True)
class Proposal:
    """What the writer of the script proposes for a scene; any answer may be missing."""

    place: str | None = None
    light: str | None = None
    things: tuple[str, ...] = ()
    view: str | None = None
    action: str | None = None


@dataclass(frozen=True, slots=True)
class SceneWords:
    index: int
    narration: str  # what the child hears (Vietnamese)
    setting: str = ""  # the writer's English line about the place
    action: str = ""  # and about the movement
    part: str | None = None  # the part this scene teaches
    proposed: Proposal | None = None
    directed: bool = False


@dataclass(frozen=True, slots=True)
class Stage:
    place: str
    light: str = "day"
    view: str = "medium"
    things: tuple[str, ...] = ()
    action: str = "stay"
    goal: str | None = None  # the thing the movement ends at
    wanted: tuple[str, ...] = ()  # named by the words, not shown


def checked_proposal(value: Any) -> Proposal | None:
    """A stored or received stage with only its listed answers; nothing when none is left."""

    if not isinstance(value, Mapping):
        return None

    def one(key: str, allowed: tuple[str, ...]) -> str | None:
        found = value.get(key)
        return found if isinstance(found, str) and found in allowed else None

    things = value.get("things")
    listed = things if isinstance(things, (list, tuple)) else ()
    kept = dict.fromkeys(item for item in listed if isinstance(item, str) and item in THINGS)
    proposal = Proposal(
        one("place", PLACES), one("light", LIGHTS), tuple(kept)[:_MOST_THINGS],
        one("view", VIEWS), one("move", ACTIONS),
    )
    return None if proposal == Proposal() else proposal


def proposal_record(proposal: Proposal) -> dict[str, Any]:
    """A proposal as it is stored with the script."""

    record = {
        "place": proposal.place, "light": proposal.light, "view": proposal.view,
        "things": list(proposal.things), "move": proposal.action,
    }
    return {key: value for key, value in record.items() if value}


def scene_words(learning: Mapping[str, Any]) -> tuple[SceneWords, ...]:
    """What every scene of a stored learning script says, in order."""

    return tuple(
        SceneWords(
            int(scene.get("scene_index") or place),
            str(scene.get("narration") or ""),
            str(scene.get("setting_en") or ""),
            str(scene.get("action_en") or ""),
            str(scene.get("part") or "").strip() or None,
            checked_proposal(scene.get("stage")),
            bool(scene.get("direction")),
        )
        for place, scene in enumerate(learning.get("scenes", ()), start=1)
    )


def _normal(value: str) -> str:
    spoken = unicodedata.normalize("NFC", value).casefold()
    return f" {' '.join(re.findall(r'[^\W_]+', spoken))} "


def _found(text: str, words: dict[str, str]) -> list[str]:
    """What the phrases of ``text`` stand for, in the order they are said; a longer phrase takes its
    words, so a shorter one inside it is not found again.
    """

    rest = _normal(text)
    hits: list[tuple[int, str]] = []
    for phrase in sorted(words, key=len, reverse=True):
        while (at := rest.find(f" {phrase} ")) >= 0:
            hits.append((at, words[phrase]))
            rest = rest[: at + 1] + "·" * len(phrase) + rest[at + 1 + len(phrase) :]
    return [value for _at, value in sorted(hits) if value != "-"]


def _said(text: str, phrases: Sequence[str]) -> bool:
    spoken = _normal(text)
    return any(f" {phrase} " in spoken for phrase in phrases)


def things_named(text: str) -> tuple[str, ...]:
    """The things of the closed list that ``text`` names, in the order they are said ("home" for
    the subject's own nest or hive).
    """

    return tuple(dict.fromkeys(_found(text, _THING_WORDS)))


def _home_of(subject: str) -> str:
    return "hive" if _said(subject, _HIVE_DWELLERS) else "nest"


def _suits(place: str, family: str | None) -> bool:
    if family == "boat":
        return place in (*_WATERS, "beach")
    if family == "swim":
        return place in _WATERS
    if place == "water":
        return False
    return place != "sky" or family == "wings"


def _place(
    words: SceneWords, base: str, family: str | None, wanted: list[str], previous: str | None
) -> str:
    """The heard place, previous place, or a suitable proposed or described place."""

    heard = _found(words.narration, _PLACE_WORDS)
    suited = [place for place in heard if place in PLACES and _suits(place, family)]
    if suited:
        if family == "boat" and suited[0] == "water" and previous in _WATERS:
            return previous
        return suited[0]
    wanted.extend(heard)
    if previous is not None:
        return previous
    proposed = words.proposed.place if words.proposed else None
    for place in ([proposed] if proposed else []) + _found(words.setting, _PLACE_WORDS):
        if place in PLACES and _suits(place, family):
            return place
    return base


def _light(words: SceneWords) -> str:
    heard = _found(words.narration, _LIGHT_WORDS)
    if heard:
        return heard[0]
    if words.proposed and words.proposed.light:
        return words.proposed.light
    return next(iter(_found(words.setting, _LIGHT_WORDS)), "day")


def light_of(words: SceneWords) -> str:
    """The light a scene is shown in, from its words alone."""

    return _light(words)


def _things(words: SceneWords, subject: str, place: str) -> tuple[str, ...]:
    def listed(found: Sequence[str]) -> list[str]:
        home = _home_of(subject)
        return list(dict.fromkeys(home if thing == "home" else thing for thing in found))

    named = listed(_found(words.narration, _THING_WORDS))  # what the child hears wins
    if not named and words.proposed:
        named = list(words.proposed.things)
    if not named:
        named = listed(_found(words.setting, _THING_WORDS))
    if place in _WATERS:
        named = [thing for thing in named if thing in ("rock", "house")]
    return tuple(named)


def _heard_movement(
    words: SceneWords, things: tuple[str, ...], family: str | None, subject: str
) -> tuple[str, str | None, tuple[str, ...]] | None:
    """The movement the narration tells, the thing it ends at, and the things with it first."""

    spoken = words.narration
    flies = family == "wings"
    if family == "person":
        if _said(spoken, ("vẫy tay", "giơ tay chào", "waves", "waves hello")):
            return "wave", None, things
        if _said(spoken, ("bước đi", "đi bộ", "walks", "steps")):
            return "cross", None, things
    if _said(_TOWARD.sub(" ", _normal(spoken)), _GOING_HOME):
        home = next((item for item in things if item in _HOMES), None)
        if home is None and _said(spoken, ("về tổ",)):
            home = _home_of(subject)
        if home is not None:
            return "go_to", home, (home, *(item for item in things if item != home))
        return "leave", None, things
    if _said(spoken, _LANDING):
        if things:
            return "land_on", things[0], things
        return ("descend" if flies else "stay"), None, things
    if words.part is None:
        for phrases, action in (
            (_LEAVING, "leave"), (_RISING, "rise"), (_CROSSING, "cross"), (_ENTERING, "enter")
        ):
            if _said(spoken, phrases):
                return action, None, things
    return None


def _movement(
    words: SceneWords, things: tuple[str, ...], family: str | None, subject: str, first: bool
) -> tuple[str, str | None, tuple[str, ...]]:
    """What the narration tells, else what the writer proposes if it can be shown, else a start."""

    proposed = words.proposed.action if words.proposed else None
    if proposed == "wave" and family == "person":
        return "wave", None, things
    if words.directed and proposed in ("rise", "descend") and family in ("wings", "swim"):
        return proposed, None, things
    if words.directed and proposed in ("enter", "cross", "stay", "go_to", "bob", "wag"):
        return proposed, None, things
    if proposed in ("bob", "wag"):
        return proposed, None, things
    heard = _heard_movement(words, things, family, subject)
    if heard is not None:
        return heard
    action = proposed
    if action in ("go_to", "land_on") and things:
        goal = next((item for item in things if item in _HOMES), things[0])
        return action, goal, (goal, *(item for item in things if item != goal))
    if action in ("stay", "enter", "leave", "cross"):
        return action, None, things
    if action in ("rise", "descend") and family in ("wings", "swim"):
        return action, None, things
    return ("enter" if first and words.part is None else "stay"), None, things


def _view(words: SceneWords, action: str, first: bool) -> str:
    proposed = words.proposed.view if words.proposed else None
    if words.part is not None:  # near enough to see the part; the next such scene comes closer
        return proposed if proposed in ("medium", "close") else "medium"
    if proposed:
        return proposed
    return "wide" if first or action in ("go_to", "leave", "cross", "enter") else "medium"


def _unlike(stage: Stage, before: Stage, teaches: bool) -> Stage:
    """``stage`` seen from another distance when it would look like the scene before."""

    if (stage.place, stage.view, stage.light) != (before.place, before.view, before.light):
        return stage
    choices = ("medium", "close") if teaches else ("wide", "medium", "close")
    return replace(stage, view=next(view for view in choices if view != stage.view))


def plan_stages(
    words: Sequence[SceneWords], *, base_place: str, family: str | None, subject: str
) -> tuple[Stage, ...]:
    """The stage of every scene, in order. ``base_place`` suits the subject and is used when the
    words name no place it can be shown in.
    """

    stages: list[Stage] = []
    for number, scene in enumerate(words):
        wanted = _found(scene.narration, _LACKING)
        place = _place(scene, base_place, family, wanted, stages[-1].place if stages else None)
        if family == "boat" and place == "water":
            place = "beach"
        named = _things(scene, subject, place)
        action, goal, named = _movement(scene, named, family, subject, number == 0)
        things = named[:_MOST_THINGS]
        stage = Stage(
            place=place,
            light=_light(scene),
            view=_view(scene, action, number == 0),
            things=things,
            action=action,
            goal=goal if goal in things else None,
            wanted=tuple(dict.fromkeys(wanted)),
        )
        directed_view = scene.directed and scene.proposed and scene.proposed.view
        if stages and not directed_view:
            stage = _unlike(stage, stages[-1], scene.part is not None)
        stages.append(stage)
    return tuple(stages)


__all__ = [
    "ACTIONS", "LIGHTS", "THINGS", "VIEWS", "Proposal", "SceneWords", "Stage", "checked_proposal",
    "light_of", "plan_stages", "proposal_record", "scene_words", "things_named",
]
