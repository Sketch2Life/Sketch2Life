"""Scene directions and assembly of the existing video contract."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Any

import learning_story as ls
from story_lint import _THINGS

from story_writer.kinds import (
    APPROVED_PROPS,
    _plot_direction,
    _subject_kind,
    motion_family,
)
from story_writer.planned_length import story_voice_tempo

if TYPE_CHECKING:
    from story_writer.plan import _Plan


ALLOWED_MOVES = ("enter", "cross", "stay", "go_to", "bob", "wag")


_FALLBACK_MOVES = ("land_on", "rise", "descend", "leave", "wave")


_FLAGS = {
    "new_claim": "NEW_CLAIM", "age_unfit": "AGE", "mismatch": "PICTURE",
    "unsafe": "SAFETY", "unreviewed": "PICTURE",
}


_SHOWN = ("age_unfit", "mismatch", "new_claim", "unreviewed")  # doubts left to the adult


PLAIN_BACKGROUND = "A calm open meadow under a pale blue sky with flat ground below."


# Painted when the writer described no usable place: the scenery of the place the stage names.
PLACE_SCENERY = {
    "meadow": "A wide green meadow with small flowers and soft hills far away.",
    "road": "A quiet country road with grass at the sides and round trees.",
    "garden": "A sunny flower garden with round bushes and a wooden fence.",
    "water": "A calm blue lake with reeds along a grassy bank.",
    "sky": "A wide blue sky with soft white clouds above green hills.",
    "night": "A calm night sky with a round moon above dark hills.",
    "room": "A cosy room with a window, a rug and a wooden floor.",
    "forest": "A bright forest clearing with tall trees and soft grass.",
    "farm": "A farm yard with a red barn and a wooden fence.",
    "pond": "A small pond with reeds and lily pads beside green grass.",
    "beach": "A sunny sandy beach with small blue waves along the seashore.",
    "snow": "A snowy field with white snow and a few snowy pine trees.",
    "mountain": "A green hill meadow with soft mountains far away.",
}


# Words about the drawing itself: a background made of them paints no place.
_NOT_A_PLACE = re.compile(
    r"\b(crayons?|strokes?|paper|borders?|frame|canvas|texture)\b", re.IGNORECASE
)


# Scenery and sky belong to the background: cut out and pasted they look like scraps of paper.
_SCENERY = frozenset({
    "air", "cloud", "field", "floor", "forest", "garden", "grass", "ground", "hill", "lake",
    "light", "meadow", "moon", "mountain", "mud", "ocean", "path", "pond", "rain", "river", "road",
    "sand", "sea", "shadow", "sky", "snow", "soil", "star", "stream", "sun", "wall", "water",
    "wave", "wind", "window",
})


SIDES = ("left", "right", "middle")


SIZES = ("small", "medium", "large")


MOST_PROPS = 3


def _english(text: str) -> bool:
    return not any(ch.isalpha() and not ch.isascii() for ch in text)


def _paintable(text: str) -> bool:
    return _english(text) and not ls._PEOPLE_EN.search(text) and not ls._ANIMALS_EN.search(text)


def _shows_a_place(text: str) -> bool:
    return len(text.strip()) >= 8 and _paintable(text) and not _NOT_A_PLACE.search(text)


def _allowed_move(value: Any) -> str:
    return value if isinstance(value, str) and value in ALLOWED_MOVES else "stay"


def _scene_schema(free: int, room: int, most: int, moves: Sequence[str] = ALLOWED_MOVES) -> dict[str, Any]:
    # A tight length limit cuts the sentence in the middle: the word budget is asked for in words.
    from story_writer.plan import STORY_KEYS

    sentence = ls._string(most * ls.MAX_CHARS_PER_WORD, min(20, max(4, room // free) * 3))
    prop = ls._object(
        {
            "name_en": ls._string(40, 3),
            "side": {"type": "string", "enum": list(SIDES)},
            "size": {"type": "string", "enum": list(SIZES)},
        }
    )
    stage = ls._stage_schema()
    stage["properties"]["move"]["enum"] = list(moves)
    return ls._object(
        {
            "title": ls._string(40),
            **{key: dict(sentence) for key in STORY_KEYS[:free]},
            "key_term": ls._string(40),
            "background_en": ls._string(200, 8),
            "props": {"type": "array", "maxItems": MOST_PROPS, "items": prop},
            "stage": stage,
        }
    )


def _head(name: str) -> str:
    """The thing a name is about: its last word, without a plural "s"."""

    words = re.findall(r"[a-z]+", name.casefold())
    return words[-1].removesuffix("s") if words else ""


def _shows(background: str, name: str) -> bool:
    """Whether the background already names the thing a prop is about, in one or more."""

    thing = _head(name)
    return any(
        thing in (word, word.removesuffix("s"), word.removesuffix("es"))
        for word in re.findall(r"[a-z]+", background.casefold())
    )


def _scenery(name: str) -> bool:
    words = re.findall(r"[a-z]+", name.casefold())
    last = words[-1] if words else ""
    return bool({last, last.removesuffix("s"), last.removesuffix("es")} & _SCENERY)


def _props(scene: Mapping[str, Any], own: set[str], background: str) -> list[dict[str, str]]:
    """The props to paint: small things only, nothing that is the drawing's own subject or part, no
    picture frame, no scenery, and nothing the background shows already. In a ``coded`` scene an
    approved prop code is always painted: its background is painted from the place code alone.
    """

    listed = scene.get("props")
    codes = APPROVED_PROPS if scene.get("coded") else ()
    allowed = [
        {"name_en": " ".join(prop["name_en"].split()), "side": prop["side"], "size": prop["size"]}
        for prop in (listed if isinstance(listed, list) else [])
        if isinstance(prop, dict)
        and isinstance(prop.get("name_en"), str)
        and 3 <= len(prop["name_en"].strip()) <= 40
        and _paintable(prop["name_en"])
        and prop.get("side") in SIDES
        and prop.get("size") in SIZES
    ]
    kept: dict[str, dict[str, str]] = {}
    for prop in allowed:
        name = prop["name_en"].casefold()
        if _head(name) not in own | {"frame", "picture"} and name not in kept:
            kept[name] = prop
    new = [
        prop
        for prop in kept.values()
        if prop["name_en"] in codes
        or not _scenery(prop["name_en"]) and not _shows(background, prop["name_en"])
    ]
    return new[:MOST_PROPS]


_PLOT_PROPS = {
    **_THINGS, "cái bàn": "table", "cành khô": "fallen branch", "chiếc lá": "fallen leaf",
    "cành thấp": "tree branch", "cành cây": "tree branch", "nhà bà": "house",
}


# These story items may be staged implicitly when they come from the adult's goal.
_IDEA_PROPS = {"quả bóng": "ball", "bóng bay": "balloon", "quà": "gift", "nhà": "house"}



_COLOURS = {
    "v\u00e0ng": "yellow", "\u0111\u1ecf": "red", "xanh l\u00e1": "green",
    "xanh d\u01b0\u01a1ng": "blue", "h\u1ed3ng": "pink", "cam": "orange",
    "t\u00edm": "purple", "tr\u1eafng": "white", "\u0111en": "black", "n\u00e2u": "brown",
}


def _carry_prop_colours(props: list[dict[str, str]], text: str, colours: dict[str, str]) -> list[dict[str, str]]:
    # Bind a colour to a named object, never to an unrelated prop.
    for vietnamese, english in {**_PLOT_PROPS, **_IDEA_PROPS}.items():
        for word, colour in _COLOURS.items():
            if re.search(rf"(?<!\w){re.escape(vietnamese)}\s+{re.escape(word)}(?!\w)", text, re.IGNORECASE):
                colours[_head(english)] = colour
    colour_words = "|".join(_COLOURS.values())
    for match in re.finditer(rf"\b({colour_words})\s+([a-z]+)s?\b", text, re.IGNORECASE):
        colours[_head(match.group(2))] = match.group(1).casefold()
    result = []
    for prop in props:
        name = prop["name_en"]
        words = set(re.findall(r"[a-z]+", name.casefold()))
        colour = colours.get(_head(name))
        if colour and not words.intersection(_COLOURS.values()):
            prop = {**prop, "name_en": f"{colour} {name}"}
        result.append(prop)
    return result


def _story_place(written: Mapping[int, Mapping[str, Any]], problems: Mapping[int, Sequence[str]]) -> str:
    for n, scene in written.items():
        if "BACKGROUND" in problems.get(n, ()):
            continue
        background = str(scene.get("background_en") or "").casefold()
        for place in PLACE_SCENERY:
            if re.search(rf"\b{place}\b", background):
                return place
        stage = scene.get("stage")
        if isinstance(stage, Mapping) and stage.get("place") in PLACE_SCENERY:
            return str(stage["place"])
    for scene in written.values():
        stage = scene.get("stage")
        if isinstance(stage, Mapping) and stage.get("place") in PLACE_SCENERY:
            return str(stage["place"])
    return ""

def _plot_directions(
    plan: _Plan, n: int, row: Mapping[str, Any], default: Mapping[str, Any],
) -> dict[str, Any]:
    from story_writer.checks import _says
    from story_writer.plan import STORY_KEYS, _idea_text

    proposed = ls._stage(row.get("stage"))
    stage = {key: value for key, value in default["stage"].items() if key != "things"}
    stage.update(proposed)
    if stage["move"] not in _plot_direction(plan)[0]:
        stage["move"] = default["stage"]["move"]
    background = row.get("background_en")
    if not isinstance(background, str) or not _shows_a_place(background):
        background = PLACE_SCENERY[stage["place"]]
    props = _props(row, set(), background)
    narration = " ".join(str(row.get(key) or "") for key in STORY_KEYS)
    told = ls._normal(narration)
    kind = _subject_kind(plan.subject)
    # Fit clear on-screen cues even if the proposed move was wrong or missing.
    landing = re.sub(r"\b(?:chưa|không|để|muốn|tìm chỗ) (?:đậu|đáp)\b", "", told)
    if kind == "bird" and re.search(r"\b(?:đáp xuống|đậu yên|đậu lại|đậu trên)\b", landing):
        stage["move"] = "land_on"
    if kind == "person" and _says(told, "vẫy tay"):
        stage["move"] = "wave"
    if kind == "bird" and stage["move"] == "land_on":
        stage["things"] = ["branch"]
        if not any(_head(prop["name_en"]) == "branch" for prop in props) and not _shows(background, "branch"):
            props = [{"name_en": "tree branch", "side": "right", "size": "medium"}, *props[:MOST_PROPS - 1]]
    idea = _idea_text(plan)
    items = {**_PLOT_PROPS, **_IDEA_PROPS}
    for word, english in items.items():
        if word in _IDEA_PROPS and not _says(idea, word):
            continue
        if _says(plan.subject, word) or not _says(narration, word):
            continue
        if len(props) < MOST_PROPS and not _scenery(english) and not (
            _shows(background, english) or any(_head(prop["name_en"]) == _head(english) for prop in props)
        ):
            props.append({"name_en": english, "side": "right", "size": "small"})
    return {**row, "title": f"Cảnh {n}", "key_term": plan.subject,
            "background_en": background, "props": props, "stage": stage}


def _own_words(head: Mapping[str, Any]) -> set[str]:
    named = head.get("own_words_en")
    return {_head(name) for name in (named if isinstance(named, list) else [])
            if isinstance(name, str)} - {""}


def _assemble(
    plan: _Plan, title: str, written: Mapping[int, Mapping[str, Any]],
    problems: Mapping[int, Sequence[str]], own: set[str], narrations: list[str] | None = None,
    *, character_name: str = "",
) -> tuple[dict[str, Any], dict[str, Any]]:
    from story_writer.checks import (
        _DROPPED,
        _may_be_shown,
        _named,
        _narration,
        _picture_action,
        visual_findings,
    )
    from story_writer.fallback import log_fallback_usage

    place = _story_place(written, problems)
    code_told: set[int] = set()  # scenes of the director in which no drafted sentence survived
    facts = [fact for scene_facts in plan.assigned for fact in scene_facts]
    if narrations is None:
        subject_words = set(ls._words(plan.subject))
        seen = [
            subject_words | set(words)
            for fact in facts
            for words in (ls._words(fact["text"]), ls._fact_signature(fact["text"]).split())
        ]
        narrations = []
        earlier: list[str] = []
        fallback_reasons: dict[int, set[str]] = {}
        for n in plan.numbers:
            scene = written[n]
            if _DROPPED.intersection(problems.get(n, ())):
                if plan.observation:
                    raise ls.LearningStoryError("LEARNING_SCRIPT_INVALID")
                story = []
            else:
                background = scene.get("background_en")
                if "BACKGROUND" in problems.get(n, ()):
                    stage = ls._stage(scene.get("stage"))
                    background = PLACE_SCENERY.get(place, PLAIN_BACKGROUND)
                direction = {"background_en": background, "props": _props(scene, own, str(background))}
                story = []
                for sentence in plan.story_of(n, scene):
                    if (not _picture_action(sentence, scene, own)
                            and not visual_findings(plan, n, sentence, direction, [*earlier, *story])):
                        story.append(sentence)
            narrations.append(_narration(plan, n, story, seen, fallback_reasons))
            told = [sentence for sentence in story if sentence in narrations[-1]]
            if not told:
                code_told.add(n)
            earlier.extend(told)
        narrations = _named(plan, narrations, fallback_reasons)
        log_fallback_usage(fallback_reasons)
    scenes = []
    for n, narration in zip(plan.numbers, narrations, strict=True):
        scene = written[n]
        stage = scene.get("stage") if isinstance(scene.get("stage"), dict) else {}
        background = scene.get("background_en")
        if "BACKGROUND" in problems.get(n, ()):
            background = PLACE_SCENERY.get(place, PLAIN_BACKGROUND)
        asked_move = stage.get("move")
        move = asked_move if narrations is not None and asked_move in _FALLBACK_MOVES else _allowed_move(asked_move)
        stage = {**stage, "move": move}
        heading = str(scene.get("title") or "").strip()
        term = str(scene.get("key_term") or "").strip()
        scenes.append(
            {
                "title": heading if len(heading) <= 40 and _may_be_shown(heading) else f"Cảnh {n}",
                "narration": narration,
                "key_term": (
                    next((fact["part"] for fact in plan.assigned[n - 1] if fact["part"]), None)
                    if plan.plot else None
                ) or (term if len(term) <= 40 and _may_be_shown(term) else plan.subject[:60]),
                "action_en": f"The drawn subject moves gently: {move.replace('_', ' ')}.",
                "setting_en": " ".join(str(background).split()),
                "stage": stage,
            }
        )
    heading = " ".join(title.split())
    if not 3 <= len(heading) <= 70 or not _may_be_shown(heading):
        heading = f"{plan.subject[:1].upper()}{plan.subject[1:]} trong tranh"
    script = {"title": heading, "scenes": scenes}
    error = ls.check_script(
        script, plan.assigned, subject=plan.subject, max_words=plan.block["max_words"],
        character_name=character_name,
    )
    if error:
        raise ls.LearningStoryError(error)
    tempo = story_voice_tempo(
        motion_family(plan.subject), len(scenes), plan.block["scene_seconds"]
    )
    story, block = ls.assemble(
        script, plan.assigned, list(facts), source=plan.block["fact_source"], voice_tempo=tempo,
        seconds=plan.block["scene_seconds"], features=plan.data["visible_features"] or [plan.subject],
    )
    colours: dict[str, str] = {}
    for entry, scene, n in zip(block["scenes"], scenes, plan.numbers, strict=True):
        props = _props(written[n], own, scene["setting_en"])
        # A coded prop is one fixed picture: a colour word cannot change it.
        if not written[n].get("coded"):
            props = _carry_prop_colours(props, scene["narration"] + " " + scene["setting_en"], colours)
        entry["direction"] = {"background_en": scene["setting_en"], "props": props}
    # Stage S5: where each scene's narration came from. Metadata for the stored block only.
    # TEMPLATE is text no model wrote: an approved template row, or a beat built by code.
    sources = [
        "TEMPLATE" if written[n].get("approved_template") or n in code_told
        or written[n].get("code_built") == narration else "MODEL"
        for n, narration in zip(plan.numbers, (scene["narration"] for scene in scenes), strict=True)
    ]
    block["scene_sources"] = sources
    block["script_source"] = sources[0] if len(set(sources)) == 1 else "MIXED"
    if character_name:
        # Transient: the backend applies the naming rule with it and stores no name field.
        block["character_name"] = character_name
    block["review"] = {
        "scenes": [
            {"scene_index": n, "flags": sorted({_FLAGS[name] for name in doubts})}
            for n in plan.numbers
            if (doubts := [name for name in _SHOWN if name in problems.get(n, ())
                           and (plan.plot or name != "new_claim")])
        ]
    }
    return story, block
