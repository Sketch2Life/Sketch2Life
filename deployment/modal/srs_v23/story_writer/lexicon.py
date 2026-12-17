"""One lexicon of the approved catalogue: the Vietnamese words that name a code and what is drawn.

Shared by the writer context, the checks and the scorecard. A parity test compares it with the
backend catalogue (``approved_catalogue.py``) and with the prop drawings (``layers/core/things.py``).
This module imports nothing of the writer, so every reader can use it.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Callable

# code -> the words a sentence may name it with, the main word first.
PROP_WORDS: dict[str, tuple[str, ...]] = {
    "flower": ("bông hoa", "đóa hoa", "đoá hoa", "hoa"),
    "flower_bush": ("khóm hoa", "bụi hoa"),
    "puddle": ("vũng nước", "vũng"),
    "dry_branch": ("cành khô", "cành cây khô", "nhánh cây khô", "nhánh khô"),
    "white_pebble": (
        "viên sỏi trắng", "sỏi trắng", "viên sỏi", "hòn sỏi", "sỏi", "viên đá", "hòn đá", "tảng đá",
    ),
    "perch_branch": ("cành cây", "cành thấp", "cành"),
    "seaweed": ("đám rong", "rong biển", "ngọn rong", "rong"),
    "fallen_leaves": ("đám lá rụng", "chiếc lá rơi", "lá rụng", "đám lá", "lá rơi", "lá khô", "chiếc lá"),
    "rainbow": ("cầu vồng",),
    "cloud": ("đám mây", "áng mây", "mây"),
    "raindrops": ("giọt mưa", "hạt mưa", "mưa"),
    "market_stall": ("gian hàng", "sạp hàng", "sạp"),
    "ball": ("quả bóng", "trái bóng"),
    "yarn_ball": ("cuộn len",),
    "chair": ("chiếc ghế", "cái ghế", "gầm ghế", "ghế"),
    "fence": ("hàng rào",),
    "vegetables": ("rau xanh", "bó rau", "rổ rau", "rau"),
}

# code -> the colours the one fixed picture of the code has (owner decision OD-1).
PROP_COLOURS: dict[str, tuple[str, ...]] = {
    "flower": ("vàng",),
    "flower_bush": ("hồng", "vàng", "xanh", "xanh lá"),
    "puddle": ("xanh", "xanh dương"),
    "dry_branch": ("nâu",),
    "white_pebble": ("trắng",),
    "perch_branch": ("nâu", "xanh", "xanh lá"),
    "seaweed": ("xanh", "xanh lá"),
    "fallen_leaves": ("cam", "vàng", "đỏ", "nâu"),
    "rainbow": ("đỏ", "cam", "vàng", "xanh", "xanh lá", "xanh dương", "tím"),
    "cloud": ("trắng", "xám"),
    "raindrops": ("xanh", "xanh dương"),
    "market_stall": ("đỏ", "trắng"),
    "ball": ("đỏ",),
    "yarn_ball": ("đỏ",),
    "chair": ("nâu",),
    "fence": ("trắng", "nâu"),
    "vegetables": ("xanh", "xanh lá"),
}

# place code -> the one description stored and painted for it. It names no separate object.
PLACE_DESCRIPTIONS: dict[str, str] = {
    "garden": "A sunny garden with green grass and a dry path under open air.",
    "garden_pond": "A pond in a quiet garden with green grass all around the water.",
    "garden_path": "A garden path with green grass on both sides in soft sunlight.",
    "meadow": "A wide green meadow with soft grass and gentle hills far away.",
    "yard": "A small yard with soft grass and a flat paved floor in sunlight.",
    "tree_branch": "A tree branch high above the ground in soft warm sunlight.",
    "sky_clouds": "A wide blue sky above rolling green hills in soft morning light.",
    "lake_bottom": "A clear lake with a smooth sandy bottom in soft blue light.",
    "lake_surface": "A calm lake surface with soft ripples and bright morning light.",
    "village_road": "A quiet village road between green fields in soft morning light.",
    "village_market": "A village market with a wide open square in bright morning light.",
    "classroom": "A bright classroom with pale walls and a clean wooden floor.",
    "beach": "A sunny beach with pale sand beside calm blue water.",
    "snowy_field": "A snowy field with soft white ground under pale daylight.",
    "mountain_meadow": "A mountain meadow with green grass on gentle slopes.",
    "living_room": "A cosy living room with warm walls and a clean wooden floor.",
    "kitchen": "A bright home kitchen with pale tiled walls and a clean floor.",
    "stream": "A shallow stream with clear water between soft green banks.",
    "airport": "A wide flat airport runway with green grass at the sides under a blue sky.",
    "hospital_room": "A calm hospital room with pale blue walls and a clean floor.",
    "police_station": "A police station with a plain pale building and a clean pavement in front.",
    "fire_station": "A fire station with a plain red building and a clean pavement in front.",
    "parking_lot": "A quiet parking lot with white lines on the ground and green grass at the sides.",
}

# place code -> the stage place of the renderer contract.
STAGE_PLACES: dict[str, str] = {
    "garden": "garden", "garden_pond": "pond", "garden_path": "garden", "meadow": "meadow",
    "yard": "farm", "tree_branch": "sky", "sky_clouds": "sky", "lake_bottom": "water",
    "lake_surface": "water", "village_road": "road", "village_market": "road", "classroom": "room",
    "beach": "beach", "snowy_field": "snow", "mountain_meadow": "mountain",
    "living_room": "room", "kitchen": "room", "stream": "pond", "airport": "road",
    "hospital_room": "room",
    "police_station": "road", "fire_station": "road", "parking_lot": "road",
}

# Place words, and the place codes on whose screen they may be said. The open sky and a way or
# path are seen in many places, so they are not listed.
PLACE_WORDS: dict[str, tuple[str, ...]] = {
    "vườn": ("garden", "garden_pond", "garden_path"),
    "bãi cỏ": ("meadow",),
    "đồng cỏ": ("meadow",),
    "cánh đồng": ("meadow",),
    "sân": ("yard",),
    "ao": ("garden_pond",),
    "hồ": ("lake_surface", "lake_bottom", "garden_pond"),
    "chợ": ("village_market",),
    "lớp học": ("classroom",),
    "bãi biển": ("beach",),
    "cánh đồng tuyết": ("snowy_field",),
    "đồi núi": ("mountain_meadow",),
    "phòng khách": ("living_room",),
    "nhà bếp": ("kitchen",),
    "gian bếp": ("kitchen",),
    "suối": ("stream",),
    "sân bay": ("airport",),
    "bệnh viện": ("hospital_room",),
    "phòng khám": ("hospital_room",),
    "đồn công an": ("police_station",),
    "trạm cứu hỏa": ("fire_station",),
    "bãi đỗ xe": ("parking_lot",),
    "bãi xe": ("parking_lot",),
}

COLOUR_NAMES = (
    "xanh lá cây", "xanh lá", "xanh dương", "xanh da trời", "xanh lam", "xanh", "đỏ", "vàng",
    "trắng", "hồng", "tím", "đen", "cam", "nâu", "xám",
)
_COLOUR_ALIASES = {"xanh lá cây": "xanh lá", "xanh da trời": "xanh dương", "xanh lam": "xanh dương"}

# Compounds that hold a lexicon word but name another thing, or say that the thing is gone.
_OTHER_MEANINGS = (
    "quả bóng bay", "trái bóng bay", "hoa văn", "pháo hoa", "hoa súng", "hoa tuyết", "hoa quả",
    "đồng hồ", "ao ước", "mái che", "mưa đã tạnh", "mưa tạnh", "tạnh mưa", "hết mưa",
)


def _alternatives(words: tuple[str, ...] | list[str]) -> str:
    return "|".join(re.escape(word) for word in sorted(set(words), key=len, reverse=True))


def _nfc(text: str) -> str:
    return unicodedata.normalize("NFC", text)


WORD_CODES: dict[str, str] = {word: code for code, words in PROP_WORDS.items() for word in words}
_THINGS = _alternatives(list(WORD_CODES))
_PROP = re.compile(rf"(?<!\w)(?:{_THINGS})(?!\w)")
_PLACE = re.compile(rf"(?<!\w)(?:{_alternatives(list(PLACE_WORDS))})(?!\w)")
_GOING = re.compile(
    r"(?<!\w)(?:đi|tới|đến|sang|ra|về|vào|muốn|tìm|mong|ước|bơi|bay|chạy|bước|lăn bánh|dẫn|"
    r"bên kia|phía xa|đằng xa)(?!\w)"
)


def spoken(line: str, name: str = "") -> str:
    """The lower-case sentence without the character's name and without other-meaning compounds.

    The name is removed as written, with its capitals: a character called "Mây" or "Bông Bông"
    does not hide the words "mây" or "bông hoa".
    """

    text = _nfc(line)
    if name:
        text = re.sub(rf"(?<!\w){re.escape(_nfc(name))}(?!\w)", " _ ", text)
    text = " ".join(text.casefold().split())
    return re.sub(rf"(?<!\w)(?:{_alternatives(_OTHER_MEANINGS)})(?!\w)", " _ ", text)


def named_props(line: str, name: str = "") -> list[tuple[str, str]]:
    """The (word, code) pairs of the catalogue things a sentence names."""

    return [(match[0], WORD_CODES[match[0]]) for match in _PROP.finditer(spoken(line, name))]


def names_a_prop(words: str) -> bool:
    return bool(_PROP.search(_nfc(words).casefold()))


def other_places(line: str, place: str, name: str = "") -> list[str]:
    """Place words of another place than the one shown, in a sentence that does not go there."""

    # A thing's own name may hold a place word.
    text = _PROP.sub(" _ ", spoken(line, name))
    if _GOING.search(text):
        return []
    return [match[0] for match in _PLACE.finditer(text) if place not in PLACE_WORDS[match[0]]]


_BETWEEN = r"(?:\s+(?:nhỏ xinh|xinh xắn|nhỏ|bé|to|xinh|tròn|ấy|kia|đó)(?!\w))*"
_LINK = r"(?P<said>\s+(?:có màu|mang màu|thật là|thật|rất))?(?P<kind>\s+màu)?"
_SHADE = (
    r"(?:\s+(?:thắm|tươi|rực rỡ|rực|chói|chót|mọng|nhạt|đậm|biếc|mướt|muốt|tinh|óng|ươm|ngắt|"
    r"um|rì|mát|hoe)(?!\w))*"
)
_ONE_COLOUR = rf"(?:{_alternatives(COLOUR_NAMES)})(?!\w)(?!\s+hào){_SHADE}"
_COLOUR_PHRASE = rf"(?P<colours>\s+{_ONE_COLOUR}(?:(?:\s+và|,)?(?:\s+màu)?\s+{_ONE_COLOUR})*)"
_COLOUR = re.compile(rf"(?<!\w)(?:{_alternatives(COLOUR_NAMES)})(?!\w)", re.IGNORECASE)


def colours_in(text: str) -> set[str]:
    return {_COLOUR_ALIASES.get(found.casefold(), found.casefold()) for found in _COLOUR.findall(_nfc(text))}


def _recolour(
    line: str, things: str, allowed_for: Callable[[str], set[str] | None],
    skip: tuple[tuple[int, int], ...],
) -> str:
    pattern = re.compile(
        rf"(?<!\w)(?P<thing>{things})(?!\w)(?P<between>{_BETWEEN}){_LINK}{_COLOUR_PHRASE}",
        re.IGNORECASE,
    )

    def repair(match: re.Match[str]) -> str:
        if any(start <= match.start("thing") < end for start, end in skip):
            return match[0]
        allowed = allowed_for(match["thing"])
        if allowed is None or colours_in(match["colours"]) <= allowed:
            return match[0]
        head = match["thing"] + match["between"]
        # "thật đỏ" or "có màu đỏ" cannot lose its last word: the colour gives way to "đẹp".
        if match["said"]:
            return f"{head}{match['said']}{match['kind'] or ''} đẹp"
        return head

    return pattern.sub(repair, line)


def repair_colours(line: str, *, name: str = "", subject: str = "", features: tuple[str, ...] = ()) -> str:
    """The sentence without a colour word that the screen does not show (a repair, not a fault).

    A prop is said only in a colour its fixed picture has; the character only in a colour of the
    drawing. Things the drawing itself names are left alone.
    """

    line = _nfc(line)
    evidence = _nfc(" ".join((subject, *features))).casefold()
    drawn = colours_in(evidence)

    def spans(pattern: str, without: str = "") -> tuple[tuple[int, int], ...]:
        return tuple(match.span() for match in re.finditer(rf"(?<!\w)(?:{pattern})(?!\w)", line, re.IGNORECASE)
                     if match[0].casefold() != without)

    def prop_colours(thing: str) -> set[str] | None:
        word = thing.casefold()
        if re.search(rf"(?<!\w){re.escape(word)}(?!\w)", evidence):
            return None  # the thing is part of the drawing, whatever its colour
        return set(PROP_COLOURS[WORD_CODES[word]])

    # A character called "Hoa" or "Mây" is not the thing of the same word.
    named = tuple(
        match.span() for match in re.finditer(rf"(?<!\w){re.escape(_nfc(name))}(?!\w)", line)
    ) if name else ()
    line = _recolour(line, _THINGS, prop_colours, named)
    core = re.sub(r"^(?:(?:con|chiếc|cái|chú|cô|bạn) )+", "", " ".join(_nfc(subject).casefold().split()))
    owners = [word for word in (_nfc(name), core) if word]
    if owners:
        # "cành cây" holds the word "cây": a longer prop word is not the character.
        line = _recolour(line, _alternatives(owners), lambda _: drawn, spans(_THINGS, core))
    return line


# Words about how the drawing was made. A video story speaks of the thing, not of the pencil.
_TOOL = (
    r"(?:(?:nét|bút) (?:chì màu|chì|sáp màu|sáp|dạ|mực|vẽ|màu(?= (?:sáp|nước|chì|dạ)))"
    r"(?: (?:sáp|nước|chì|dạ))?|bút màu|màu sáp|sáp màu|màu nước|chì màu|màu chì)"
)
_MEDIUM = tuple(re.compile(pattern, re.IGNORECASE) for pattern in (
    r"(?<!\w)(?:trên|trong) (?:(?:tờ|trang|mặt) )?(?:giấy|(?:bức )?tranh)(?!\w)",
    rf"(?<!\w)(?:(?:được )?(?:vẽ|tô)(?: bằng)? )?(?:bằng )?(?:(?:những|các) )?{_TOOL}(?!\w)",
    r"(?<!\w)(?:được )?(?:vẽ|tô)(?: bằng(?: nét)?)?(?!\w)",
    r"(?<!\w)bằng nét(?!\w)",
))


def without_medium_words(text: str) -> str:
    """The description without words about the drawing medium ("vẽ bằng nét chì")."""

    cleaned = _nfc(text)
    for pattern in _MEDIUM:
        cleaned = pattern.sub(" ", cleaned)
    return re.sub(r"\s+([.,;!])", r"\1", " ".join(cleaned.split()))


def prompt_words() -> str:
    """The lexicon as one line of writer data: code = main word (drawn colours)."""

    return "; ".join(
        f"{code} = {words[0]} ({', '.join(PROP_COLOURS[code])})" for code, words in PROP_WORDS.items()
    )
