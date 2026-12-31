"""Small things a four-legged subject does where it stands, while the words say so (FEAT-118).

The travel verbs take a subject across the picture (``verbs``). These are the rest of what a
story for a small child keeps saying: the animal lies down and sleeps, listens, calls, looks down,
feels its way. Each is shown with one movement of the whole drawing over its planted feet: the legs
fold and the body sinks, or the legs stretch and the body rises. No part is redrawn, so it works on
any drawing whose legs are at its bottom. Pure code and Pillow.
"""

from __future__ import annotations

import math
import re
import unicodedata
from collections.abc import Callable, Sequence
from typing import Final

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps

from sketch2life.domain.layer_scene import Beat

# What is heard -> the gesture. A longer phrase wins over a shorter one in it; one marked "-" is
# heard and is no gesture ("phòng ngủ" is a room, "buồn ngủ" is being sleepy).
GESTURE_WORDS: Final = {
    "nằm": "lie", "ngủ": "lie", "cuộn tròn": "lie", "thiếp đi": "lie", "nghỉ ngơi": "lie",
    "phòng ngủ": "-", "buồn ngủ": "-", "áo ngủ": "-", "giờ ngủ": "-",
    "lies down": "lie", "sleeps": "lie", "curls up": "lie", "naps": "lie",
    "lắng nghe": "listen", "nghe ngóng": "listen", "dỏng tai": "listen", "dỏng đôi tai": "listen",
    "vểnh tai": "listen", "vểnh đôi tai": "listen", "listens": "listen",
    # A sound it hears: it lifts its head to it.
    # A sound from behind it: it turns round to it, head up, and keeps facing it.
    "tiếng động": "heed", "có tiếng": "heed",
    "kêu": "call", "gọi": "call", "sủa": "call", "gáy": "call", "hót": "call", "hát": "call",
    "meo meo": "call", "gâu gâu": "call", "calls": "call", "meows": "call", "barks": "call",
    "sings": "call", "tu tu": "call",
    "dò đường": "creep", "dò dẫm": "creep", "rón rén": "creep", "đánh hơi": "creep",
    "ngửi": "creep", "sniffs": "creep", "creeps": "creep",
    "nhìn xuống": "look_down", "cúi đầu": "look_down", "cúi xuống": "look_down",
    "buồn": "look_down", "looks down": "look_down",
    "dí mũi": "nose_down", "chúi mũi": "nose_down", "gí mũi": "nose_down",
    "lần theo mùi": "nose_down", "lần theo dấu": "nose_down", "noses the ground": "nose_down",
    "hít hít": "nose_down", "khịt khịt": "nose_down",
    "ngó quanh": "look", "nhìn quanh": "look", "ngó nghiêng": "look", "nhìn ngó": "look",
    "ngó xung quanh": "look", "nhìn xung quanh": "look", "ngó trước ngó sau": "look",
    "looks around": "look",
    "vẫy đuôi": "wag", "vẫy cái đuôi": "wag", "vẫy vẫy cái đuôi": "wag", "ngoe nguẩy": "wag",
    "ve vẩy": "wag", "quẫy đuôi": "wag", "ngoáy đuôi": "wag", "ngoáy tít": "wag",
    "wags": "wag",
}
# Told of a bird that walks on its two legs, and of no other subject: it pecks, beats its wings,
# looks up at the sky. Where it sleeps is a fact about birds, not what this one does now.
BIRD_GESTURE_WORDS: Final = {
    "mổ": "peck", "pecks": "peck", "ăn thóc": "peck", "ăn hạt": "peck", "nhặt thóc": "peck",
    "nhặt hạt": "peck",
    "bới": "scratch", "cào đất": "scratch", "đào đất": "scratch", "scratches": "scratch",
    "tìm mồi": "look_down", "kiếm mồi": "look_down", "tìm giun": "look_down",
    "vỗ cánh": "flap", "vỗ đôi cánh": "flap", "đập cánh": "flap", "flaps": "flap",
    "ngẩng đầu": "look_up", "ngẩng cao đầu": "look_up", "ngước nhìn": "look_up",
    "ngắm mây": "look_up", "ngắm đám mây": "look_up", "ngắm bầu trời": "look_up",
    "ngắm cầu vồng": "look_up", "ngắm nhìn cầu vồng": "look_up",
    "nhìn trời": "look_up", "nhìn lên": "look_up", "vươn cổ": "look_up", "looks up": "look_up",
    "ngủ trong": "-",
}
# A subject moved by code from its own skeleton (the elephant) shows these with its ears and
# trunk: a flap of the ears, a greeting (trunk half up and waving, ears flapping), a lift.
TRUNK_GESTURE_WORDS: Final = {
    "phe phẩy": "ears", "quạt tai": "ears", "vẫy tai": "ears", "vỗ tai": "ears",
    "flaps its ears": "ears",
    "chào": "wave", "vẫy chào": "wave", "waves": "wave", "says hello": "wave",
    "ăn lá": "graze", "ăn cỏ": "graze", "lá và cỏ": "graze", "eats grass": "graze",
    "nhấc": "trunk", "giơ vòi": "trunk", "nâng": "trunk", "phun nước": "trunk", "lifts": "trunk",
}
# A person who is posed by its own skeleton (a chef, a teacher...) shows what its arm does where it
# stands: stirs, reaches down to pick, holds a thing up, writes, listens with a tube, greets, sings.
PERSON_GESTURE_WORDS: Final = {
    "khuấy": "stir", "đảo": "stir", "quấy": "stir",
    "hái": "pick", "nhặt": "pick", "cắm": "put", "chọn": "pick", "bỏ vào": "pick",
    "giơ lên": "hold", "giơ cao": "hold", "nâng": "hold", "cầm lên": "hold", "nhấc": "hold",
    "viết": "write", "ghi chép": "write",
    "nghe tim": "listen", "ống nghe": "listen", "nghe nhịp": "listen",
    # What a doctor says while the tube is on the patient: the arm is out to whoever is examined.
    "tim bạn đập": "examine", "hít thật sâu": "examine", "thở thật sâu": "examine",
    "hít vào thật sâu": "examine", "thở ra thật sâu": "examine",
    "vẫy tay": "wave", "giơ tay": "wave", "chào": "wave", "tạm biệt": "wave",
    "hát": "call", "ca hát": "call", "cất tiếng": "call",
    "phun nước": "spray", "phun": "spray", "dập lửa": "spray", "xịt": "spray",
    "đội mũ": "touch",
    "không có bé nào": "show", "không có ai": "show", "ở đằng kia": "show",
}
# Said just before the phrase, these mean it does not happen now.
_NOT_NOW: Final = ("không", "chưa", "chẳng", "muốn", "sẽ", "đừng")
# Somebody or something else does it: a thing named at the head of the clause ("Cành khô nằm chắn
# lối"), or a relative named alone right before the word ("Mẹ gọi bạn"). A title with a name after
# it ("Chú mèo nằm ngủ") is still the subject.
_THING_HEADS: Final = frozenset({
    "cành", "lá", "gió", "mưa", "mây", "nắng", "hòn", "viên", "quả", "chiếc", "cái", "cây",
    "bông", "khúc", "tảng",
})
_MOVED_BY_AIR: Final = frozenset({"gió", "lá", "cây", "cành", "mây"})
_RELATIVES: Final = frozenset({
    "mẹ", "bố", "ba", "má", "bà", "ông", "cô", "chú", "dì", "chị", "anh", "thầy",
})
_ADVERBS: Final = frozenset({"đang", "đã", "vẫn", "cũng", "lại", "liền", "bèn", "cứ", "mới"})
# When one clause says several, the one that changes the picture most is shown.
_FIRST: Final = (
    "lie", "call", "peck", "heed", "listen", "creep", "nose_down", "look_down", "look_up", "look",
    "wag", "flap",
)
# Shown with one part and not with the whole body: a clause may tell several, one after another.
_PART_GESTURES: Final = (
    "look", "wag", "flap", "ears", "wave", "trunk", "graze",
    "stir", "pick", "put", "hold", "write", "listen", "spray", "examine", "scratch",
    "touch", "show", "ready",
)
# What a bird does with its beak and its feet on the ground: shown also by a clause that points at
# the part it does it with ("Gà dùng mỏ nhọn để mổ hạt").
_GROUND_ACTS: Final = ("peck", "scratch")
# How far the body sinks at its back and its front end, as a share of the legs' length; below
# zero it rises.
_DROP: Final = {
    "lie": (0.78, 0.78), "look_down": (0.0, 0.30), "listen": (-0.10, -0.16),
    "heed": (-0.10, -0.18), "spot": (0.0, 0.0),
    "call": (-0.04, -0.16), "creep": (0.22, 0.34), "look": (0.0, 0.0), "wag": (0.0, 0.0),
    "nose_down": (0.0, 0.0),
    # A bird leans from its hips instead (see ``leaned``).
    "peck": (0.0, 0.0), "strike": (0.0, 0.0), "look_up": (0.0, 0.0), "flap": (0.0, 0.0),
    "scratch": (0.0, 0.0),
}
# A bird on two legs shows these by leaning from its hips (``leaned``), not by sinking over its
# feet; only lying down is shown as for any walker.
BIRD_LEANS: Final = tuple(name for name in _DROP if name != "lie")
# How far the head itself goes down about the neck, in degrees; below zero it goes up.
_NOD: Final = {
    "nose_down": 50.0, "look_down": 22.0, "creep": 9.0, "call": -30.0, "listen": -12.0,
    "heed": -14.0, "spot": 32.0,
}
# A nose put to the ground: at this turn the head is also lowered until it touches it.
NOSE_DOWN_DEGREES: Final = _NOD["nose_down"]
# Shown with the head alone, so also while the subject walks: it follows a scent as it goes.
# ("spot": it looks down at what it found as it reaches it.)
_WALKING_NODS: Final = ("nose_down", "call", "spot")
_LOOK_DEGREES: Final = 17.0  # the head turns this far to either side of how it was drawn
_LOOK_SECONDS: Final = 1.7  # one look to both sides
_NECK: Final = 0.3  # of the head's size: over this far around it the turn fades out
_IN_MS: Final = 520
_OUT_MS: Final = 420
_SHORTEST_MS: Final = 500
_HELD_ON_MS: Final = 1_200  # the same gesture told again this soon goes on without a break
_TURN_MS: Final = 260  # turning round to look the other way, and back
_MOST: Final = 0.85  # of the legs can fold away
_CELL: Final = 6

Gesture = tuple[int, int, str]  # from, to (milliseconds on the scene's clock) and its name


def _normal(text: str) -> str:
    spoken = unicodedata.normalize("NFC", text).casefold()
    return f" {' '.join(re.findall(r'[^\W_]+', spoken))} "


def _by_another(before: Sequence[str]) -> bool:
    """Whether the words of a clause before a gesture word say that another one does it."""

    actor = list(before)
    while actor and actor[-1] in _ADVERBS:
        actor.pop()
    if not actor:
        return False
    return actor[0] in _THING_HEADS or (len(actor) == 1 and actor[0] in _RELATIVES)


def _heard(
    text: str, bird: bool = False, trunk: bool = False, person: bool = False,
) -> dict[str, int]:
    """Every gesture a clause tells of its subject, with where in the clause it is first said.
    ``bird``: the subject is a bird on two legs, and its own gestures are heard too; ``trunk``:
    the subject shows the ear and trunk gestures of ``TRUNK_GESTURE_WORDS``; ``person``: the
    subject is a person, who shows only what ``PERSON_GESTURE_WORDS`` tell (and, being called
    "cô" or "chú", is not another relative).
    """

    words = {**GESTURE_WORDS, **BIRD_GESTURE_WORDS} if bird else dict(GESTURE_WORDS)
    if person:
        words = dict(PERSON_GESTURE_WORDS)
    if trunk:
        words |= TRUNK_GESTURE_WORDS
    heard: dict[str, int] = {}
    passed = 0
    for stretch in re.split(r"[,;:.!?…]+", text):
        spoken = _normal(stretch)
        for phrase in sorted(words, key=len, reverse=True):
            while (at := spoken.find(f" {phrase} ")) >= 0:
                before = spoken[:at].split()
                spoken = spoken[: at + 1] + "·" * len(phrase) + spoken[at + 1 + len(phrase):]
                if words[phrase] == "-" or (before and before[-1] in _NOT_NOW):
                    continue
                if person and words[phrase] in _ONE_REACH and before and before[-1] in _SETS_OUT:
                    continue  # "đi hái": it sets out to pick, it does not bend for it here
                # An elephant is often called by a name that is also a thing ("Bông"): its own
                # ear and trunk gestures are only someone else's after the wind or a plant.
                if person:
                    other = bool(before) and before[0] in _THING_HEADS
                else:
                    other = (_by_another(before) if phrase not in TRUNK_GESTURE_WORDS
                             else bool(before) and before[0] in _MOVED_BY_AIR)
                if not other:
                    name = words[phrase]
                    heard[name] = min(heard.get(name, passed + at), passed + at)
        passed += len(spoken)
    return heard


def gesture_of(text: str) -> str | None:
    """The gesture a clause tells of its subject, if any. Each stretch between punctuation marks
    is heard on its own, so who does it is looked for in that stretch only.
    """

    heard = _heard(text)
    return next((name for name in _FIRST if name in heard), None)


def gestures_of(
    text: str, bird: bool = False, trunk: bool = False, person: bool = False,
) -> tuple[str, ...]:
    """The gestures a clause tells, in the order they are said: at most one of the whole body
    (the one that changes the picture most), and every one a single part shows ("ngó quanh rồi
    ngoe nguẩy cái đuôi" is a look and then a wag).
    """

    heard = _heard(text, bird, trunk, person)
    if "scratch" in heard:
        heard.pop("look_down", None)  # it looks down at what it scratches up anyway
    body = next((name for name in _FIRST if name in heard and name not in _PART_GESTURES), None)
    told = [name for name in heard if name == body or name in _PART_GESTURES]
    return tuple(sorted(told, key=lambda name: heard[name]))


def gesture_spans(
    beats: Sequence[Beat], duration_ms: int, *, last_scene: bool = False, bird: bool = False,
    trunk: bool = False, person: bool = False,
) -> tuple[Gesture, ...]:
    """When the spoken clauses of a scene tell a gesture, in order. A clause that points at a part
    tells none, but what a bird does there on the ground (``_GROUND_ACTS``). Lying down lasts to
    the end of the scene (the subject does not jump up while the voice goes on); in the last
    scene of a video it is never left.
    """

    spans: list[Gesture] = []
    for beat in sorted(beats, key=lambda item: item.start_ms):
        names = gestures_of(beat.text, bird, trunk, person)
        if not person and (beat.part is not None or beat.kind == "PART"):
            # (a person shows what its hands do even while a part is pointed at)
            names = tuple(name for name in names if bird and name in _GROUND_ACTS)
        if not names:
            continue
        first = max(0, beat.start_ms)
        last = min(duration_ms, max(beat.end_ms, beat.sentence_end_ms or 0) + 300)
        share = (last - first) / len(names)
        for number, name in enumerate(names):
            # Several in one clause take turns over the time it is spoken.
            start = round(first + number * share)
            end = last if number == len(names) - 1 else round(first + (number + 1) * share)
            if name == "lie":
                end = duration_ms + (_OUT_MS if last_scene else 0)
            if person and name in _ONE_REACH:
                end = min(end, start + _REACH_MS)  # one bend down and up, however long the words
            if spans and spans[-1][2] == "lie":
                continue  # it stays down
            if spans and spans[-1][2] == name and start - spans[-1][1] <= _HELD_ON_MS:
                spans[-1] = (spans[-1][0], max(end, spans[-1][1]), name)  # it keeps at it
                continue
            if spans and start < spans[-1][1]:
                spans[-1] = (spans[-1][0], start, spans[-1][2])
            if end - start >= _SHORTEST_MS:
                spans.append((start, end, name))
    if bird:
        # A head that went down to the ground stays down until the pecking that follows begins.
        for at in range(len(spans) - 1):
            start, end, name = spans[at]
            after = spans[at + 1]
            if name == "look_down" and after[2] == "peck" and 0 <= after[0] - end <= _KEPT_DOWN_MS:
                spans[at] = (start, after[0] + _OUT_MS, name)
    return tuple(span for span in spans if span[1] - span[0] >= _SHORTEST_MS)


# Calls that are made with an open mouth.
_SOUNDS: Final = ("g\u00e2u", "meo")


# A thing the words put in a person's hand: the book to read from, the flower picked, the vase it
# is put in. Each is held from the words that say it to the end of the scene.
_HOLDS_BOOK: Final = re.compile(r" (cầm|bưng|ôm|mang|đọc|mở)\b[^,;.!?]*\b(sách|truyện)\b")
_PICKS_FLOWER: Final = re.compile(r" (hái|nhặt)\b[^,;.!?]*\b(hoa|bông)\b")
_HOLDS_FLOWER: Final = re.compile(r" (cầm|ngắm|ôm)\b[^,;.!?]*\b(hoa|bông)\b")
_VASES_FLOWER: Final = re.compile(r" cắm\b[^,;.!?]*\b(hoa|lọ)\b|\blọ hoa\b")
_TELLS_STORY: Final = re.compile(r" (kể chuyện|đọc sách|đọc truyện)\b")  # the book is in the hand
# Going to pick: not yet in the hand.
_WILL_PICK: Final = re.compile(r" (đi|muốn|sẽ|để) (hái|nhặt)\b")
_AFTER_REACH_MS: Final = 900  # a picked flower is in the hand this long after the words begin
_ONE_REACH: Final = frozenset({"pick", "put"})
_SETS_OUT: Final = ("đi", "để")  # before a reach: what it goes to do, not what its hand does now
_REACH_MS: Final = 1_500
_ARRIVED_MS: Final = 1_700  # a walker that came in through the cut stands in the scene by then
# A thing in the hand is there this long past a scene's ends: no fade at a cut.
_CUT_MS: Final = 4_000
# Not in the hand: what stands where the hand comes to it. A flower grows in the ground until it
# is picked; a vase stands on a table, empty until the flower brought is put in it.
# A hose lies on the ground until the one who puts the fire out takes it up.
# A flower is in the ground, in the hand or in the vase, and passes from one to the other in the
# hand itself: never half in both, which would show it fading.
_AT_ONCE: Final = frozenset({"has_flower", "flower_grows", "vase_full"})
_STANDS: Final = frozenset({"flower_grows", "vase_stands", "vase_full", "hose_lies"})


def lets_go_at(spans: Sequence[Gesture]) -> float | None:
    """When the hand that picks a thing off a stall lets go of it over what it is put in: as its
    arm begins to come down. ``None`` when nothing is picked."""

    ends = [end for _start, end, name in spans if name == "pick"]
    return float(ends[-1] - _OUT_MS) if ends else None


def held_kind(text: str) -> str | None:
    """What the words put in a person's hand (``has_vase``, ``has_book``, ``has_flower``), or
    ``None`` when they put nothing there."""

    spoken = f" {' '.join(_normal(text).split())} "
    if _VASES_FLOWER.search(spoken):
        return "has_vase"
    if _HOLDS_BOOK.search(spoken) or _TELLS_STORY.search(spoken):
        return "has_book"
    if _PICKS_FLOWER.search(spoken) and not _WILL_PICK.search(spoken):
        return "has_flower"
    if _HOLDS_FLOWER.search(spoken):
        return "has_flower"
    return None


def held_spans(beats: Sequence[Beat], duration_ms: int) -> tuple[Gesture, ...]:
    """When the spoken clauses of a scene put a book, a flower or a vase in a person's hand."""

    spans: list[Gesture] = []
    for beat in sorted(beats, key=lambda item: item.start_ms):
        first = max(0, beat.start_ms)
        kind = held_kind(beat.text)
        picked = kind == "has_flower" and bool(_PICKS_FLOWER.search(
            f" {' '.join(_normal(beat.text).split())} "))
        start = first + (_AFTER_REACH_MS if picked else 0)
        if kind is None or duration_ms - start < _SHORTEST_MS:
            continue
        spans.append((start, duration_ms + _CUT_MS, kind))
        if picked and not any(name == "flower_grows" for _start, _end, name in spans):
            # It grew in the ground before the hand, and is seen there until the hand has it.
            spans.append((-_CUT_MS, start, "flower_grows"))
    return tuple(spans)


def vase_scene(told: Sequence[str]) -> int | None:
    """Which of the scenes ``told`` (their words, in order) puts a flower brought in the hand
    into a vase, or ``None``: the vase stands in that place from then on, the flower in it."""

    brought = False
    for index, words in enumerate(told):
        now = held_kind(words)
        if now == "has_vase" and brought:
            return index
        brought = brought or now == "has_flower"
    return None


def vase_kept(spans: Sequence[Gesture], duration_ms: int) -> tuple[Gesture, ...]:
    """A scene in the place where the flower was put in the vase: it still stands there."""

    whole = (-_CUT_MS, duration_ms + _CUT_MS)
    return tuple(sorted((*spans, (*whole, "vase_stands"), (*whole, "vase_full"))))


_HELD: Final = frozenset({"has_book", "has_flower", "has_vase"})
_CLOSING_FROM: Final = 0.72  # of the last scene: from here a person ends on something it does


def carried_on(
    spans: Sequence[Gesture], earlier: Sequence[str], duration_ms: int,
) -> tuple[Gesture, ...]:
    """What a person still has in its hand from the scenes ``earlier`` (their words, in order)
    stays there until the words of this scene put something else in it, or all the scene."""

    kind = None
    for told in earlier:
        now = held_kind(told)
        # A flower put in a vase is in no hand after: the vase stands where it was put.
        kind = None if now == "has_vase" and kind == "has_flower" else now or kind
    own = sorted(span for span in spans if span[2] in _HELD)
    first = own[0][0] if own else duration_ms
    if (own and own[0][2] == "has_vase" and vase_scene(earlier) is None
            and "has_flower" in map(held_kind, earlier)):
        kind = "has_flower"  # picked before she read from her book: she has it with her still
    if kind == "has_flower" and own and own[0][2] == "has_vase":
        # The flower it brings goes into the vase that stands there: it is in the hand until the
        # words put it in, and in the vase from then on. No vase is carried about.
        # It has walked in with the flower before its hand goes out to the vase.
        reach = min(max(own[0][0], _ARRIVED_MS), max(duration_ms - _REACH_MS, 0))
        put = min(reach + _AFTER_REACH_MS, duration_ms)
        rest = [s for s in spans if s is not own[0] and s[2] != "put"]
        rest = [s for s in rest if s[0] >= reach + _REACH_MS or s[1] <= reach]
        return tuple(sorted((
            *rest,
            (reach, reach + _REACH_MS, "put"),
            (-_CUT_MS, put, "has_flower"),
            (-_CUT_MS, duration_ms + _CUT_MS, "vase_stands"),
            (put, duration_ms + _CUT_MS, "vase_full"),
        )))
    if kind is None or first < _SHORTEST_MS:
        return tuple(spans)
    if own and own[0][2] == "has_flower":
        return tuple(spans)  # it goes to pick with its hands free: nothing is laid down midway
    if own:
        # The words of this scene put another thing in the hand: it holds that one from the
        # scene's start, never one thing and then another (a pop) inside one scene.
        return tuple(sorted((*(s for s in spans if s is not own[0]),
                             (-_CUT_MS, own[0][1], own[0][2]))))
    return tuple(sorted((*spans, (-_CUT_MS, first, kind))))


def done_by_hand(spans: Sequence[Gesture]) -> tuple[Gesture, ...]:
    """What it does, without what it only has in its hand meanwhile."""

    return tuple(span for span in spans if span[2] not in _HELD and span[2] not in _STANDS)


def closing_act(spans: Sequence[Gesture], duration_ms: int, act: str) -> tuple[Gesture, ...]:
    """The last scene of a person's story ends on something it does (``act``): where its hands do
    nothing in the end of it and hold nothing, it does that then. A book it has only been
    holding is put away first: the story does not end on a still."""

    from_ms = round(_CLOSING_FROM * duration_ms)
    spans = tuple((start, min(end, from_ms) if name == "has_book" else end, name)
                  for start, end, name in spans
                  if name != "has_book" or start < from_ms)
    if any(end > from_ms and start < duration_ms - _SHORTEST_MS
           for start, end, name in spans if name not in _STANDS):
        return tuple(spans)
    return tuple(sorted((*spans, (from_ms, duration_ms, act))))


def sound_spans(beats: Sequence[Beat], duration_ms: int) -> tuple[tuple[int, int], ...]:
    """When the mouth opens: once for every spoken call ("gâu", "meo"), while that word is heard,
    and with every burst of a real call joined to a clause.
    The word's time is read from the voice where it is known; otherwise the clause's words are
    taken to share its time by their length. The mouth never moves without the voice.
    """

    spans: list[tuple[int, int]] = []
    for beat in sorted(beats, key=lambda item: item.start_ms):
        if beat.part is not None or beat.kind == "PART":
            continue
        text = unicodedata.normalize("NFC", beat.text).casefold()
        words = re.findall(r"[^\W_]+[,:.!?]*", text)
        heard = beat.words_ms if len(beat.words_ms) == len(words) else ()
        # A colon or comma is a breath: it takes about the time of a word.
        sizes = [len(word) + (4 if word[-1] in ",:" else 1) for word in words]
        first, last = max(0, beat.start_ms), min(duration_ms, beat.end_ms)
        at = 0
        for number, (word, size) in enumerate(zip(words, sizes, strict=True)):
            start = first + (last - first) * at / sum(sizes)
            at += size
            end = first + (last - first) * at / sum(sizes)
            if heard:
                start, end = beat.start_ms + heard[number][0], beat.start_ms + heard[number][1]
            if word.rstrip(",:.!?") in _SOUNDS and start < duration_ms:
                spans.append((round(start), round(min(end, duration_ms))))
        # A real call joined to the clause: the mouth opens with each of its bursts.
        spans.extend(
            (beat.start_ms + start, min(beat.start_ms + end, duration_ms))
            for start, end in beat.calls_ms if beat.start_ms + start < duration_ms
        )
    return tuple(spans)


def said_spans(
    beats: Sequence[Beat], duration_ms: int, phrase: Sequence[str], *, parts: bool = False,
) -> tuple[tuple[int, int], ...]:
    """When each word of ``phrase`` is heard, wherever a clause says the whole of it: "mổ" three
    times is three spans, "ò ó o" one for each of its notes. The times are read as for
    ``sound_spans``; a clause that points at a part is heard only with ``parts``.
    """

    spans: list[tuple[int, int]] = []
    for beat in sorted(beats, key=lambda item: item.start_ms):
        if not parts and (beat.part is not None or beat.kind == "PART"):
            continue
        text = unicodedata.normalize("NFC", beat.text).casefold()
        words = re.findall(r"[^\W_]+[,:.!?]*", text)
        bare = [word.rstrip(",:.!?") for word in words]
        heard = beat.words_ms if len(beat.words_ms) == len(words) else ()
        sizes = [len(word) + (4 if word[-1] in ",:" else 1) for word in words]
        first, last = max(0, beat.start_ms), min(duration_ms, beat.end_ms)
        starts = [first + (last - first) * sum(sizes[:number]) / sum(sizes)
                  for number in range(len(words) + 1)]
        for number in range(len(words) - len(phrase) + 1):
            if bare[number:number + len(phrase)] != list(phrase):
                continue
            for index in range(number, number + len(phrase)):
                start, end = starts[index], starts[index + 1]
                if heard:
                    start, end = beat.start_ms + heard[index][0], beat.start_ms + heard[index][1]
                if start < duration_ms:
                    spans.append((round(start), round(min(end, duration_ms))))
    return tuple(spans)


_STRIKE_BEFORE_MS: Final = 130  # the beak is on its way down before the word is heard
_STRIKE_MS: Final = 380  # one peck: down and up again
_PECKS_ON: Final = 4
_STRIKE_EVERY_MS: Final = 520
_FLAP_SECONDS: Final = 0.42  # one beat of the wings
_LEG_TOP_ROWS: Final = 4  # rows under the body in which the top of a leg is looked for
_KEPT_DOWN_MS: Final = 1_600  # the longest wait between looking down and pecking


def strike_spans(beats: Sequence[Beat], duration_ms: int) -> tuple[Gesture, ...]:
    """One peck for every "mổ" that is heard, the beak down as the word begins. Said only once
    in a scene, it goes on pecking (``_PECKS_ON`` times in all) while the scene lasts and nothing
    else is said: one dip of the head is too short to be seen as eating.
    """

    pecks: list[Gesture] = []
    said = said_spans(beats, duration_ms, ("mổ",), parts=True)
    for start, _end in said:
        begin = max(0, start - _STRIKE_BEFORE_MS)
        if pecks and begin < pecks[-1][1]:
            pecks[-1] = (pecks[-1][0], begin, "strike")
        pecks.append((begin, min(duration_ms, begin + _STRIKE_MS), "strike"))
    if len(said) == 1:
        until = min((beat.start_ms for beat in beats if beat.start_ms > said[0][0]),
                    default=duration_ms)
        for number in range(1, _PECKS_ON):
            begin = pecks[0][0] + number * _STRIKE_EVERY_MS
            if begin + _STRIKE_MS > until:
                break
            pecks.append((begin, begin + _STRIKE_MS, "strike"))
    return tuple(peck for peck in pecks if peck[1] - peck[0] >= 160)


def strike_at(spans: Sequence[Gesture], ms: float) -> float:
    """How far down a peck is at this moment: 0 not at all, 1 the beak at the ground."""

    return max(
        (math.sin(math.pi * (ms - start) / (end - start)) ** 1.5
         for start, end, name in spans if name == "strike" and start < ms < end),
        default=0.0,
    )


def flap_at(spans: Sequence[Gesture], ms: float) -> float:
    """How far up the wing is at this moment (0 folded as drawn, 1 up), beating while the words
    tell it; a little below zero it is pressed down between two beats.
    """

    for start, end, name in spans:
        if name == "flap" and start <= ms <= end:
            amount = _ease((ms - start) / 220) * _ease((end - ms) / 260)
            beats = max(2, round((end - start) / (1000 * _FLAP_SECONDS)))
            turn = math.sin(math.pi * beats * (ms - start) / (end - start)) ** 2
            return amount * (1.2 * turn - 0.2)
    return 0.0


def sound_at(spans: Sequence[tuple[int, int]], ms: float) -> float:
    """How far the mouth is open at this moment: 0 shut, 1 wide open."""

    return max(
        (math.sin(math.pi * (ms - start) / (end - start)) ** 0.5
         for start, end in spans if start < ms < end),
        default=0.0,
    )


def _ease(value: float) -> float:
    value = min(max(value, 0.0), 1.0)
    return value * value * (3 - 2 * value)


def reach_over(spans: Sequence[Gesture], ms: float) -> float | None:
    """When the one bend down and up (a picking, a putting down) that is under way at ``ms`` is
    over, or ``None`` when there is none: a person is up again before it walks on."""

    return max((float(end) for start, end, told in spans
                if told in _ONE_REACH and start < ms < end), default=None)


def amount_at(spans: Sequence[Gesture], ms: float, name: str) -> float:
    """How fully the gesture ``name`` is shown at this moment: 0 not at all, 1 wholly."""

    if name in _AT_ONCE:
        return float(any(told == name and start <= ms < end for start, end, told in spans))
    return max(
        (_ease((ms - start) / _IN_MS) * _ease((end - ms) / _OUT_MS)
         for start, end, told in spans if told == name and start <= ms <= end),
        default=0.0,
    )


_DOUSE_LAG_MS: Final = 1_200  # the water reaches the fire this long after the hose is raised
_DOUSE_MS: Final = 1_800  # ... and it dies down over this long
_TAKES_HOSE_MS: Final = 1_250  # the hose is taken up this long before the scene ends
_SPRAY_REST_MS: Final = 500  # the hose comes down this long before the scene ends


def fire_left(spans: Sequence[Gesture], ms: float, since: float = 0.0) -> float:
    """How much of a fire is still burning at this moment (1 whole, 0 out): it burns until the
    hose is on it, then dies down and stays out. With no spraying told, it burns on. ``since``
    is when the one with the hose stands before it: told to spray while it still walks in, its
    hose is on the fire no sooner."""

    sprayed = [(start, end) for start, end, told in spans if told == "spray"]
    if not sprayed:
        return 1.0
    start = max(min(first for first, _last in sprayed), since)
    # A long spraying puts it out as it ends, not at once with the hose still on a dead fire.
    takes = max(_DOUSE_MS, max(last for _first, last in sprayed) - start - _DOUSE_LAG_MS)
    return 1.0 - _ease((ms - start - _DOUSE_LAG_MS) / takes)


def sprayed_on(spans: Sequence[Gesture], duration_ms: int) -> tuple[Gesture, ...]:
    """A fire is not out with the first words: the hose stays on it for the rest of its scene
    while the hands are told nothing else, and the person does not stand idle before it."""

    last = max((span for span in spans if span[2] == "spray"), default=None)
    until = duration_ms - _SPRAY_REST_MS
    if last is None or last[1] >= until or any(
            start >= last[1] and name in _PART_GESTURES for start, _end, name in spans):
        return tuple(spans)
    return tuple(sorted((*(span for span in spans if span != last), (last[0], until, "spray"))))


def hose_taken(
    spans: Sequence[Gesture], duration_ms: int, *, next_sprays: bool, had: bool,
) -> tuple[Gesture, ...]:
    """The hose of a fire comes from somewhere: in the scene before the water (``next_sprays``,
    in the same place) it lies on the ground, and is taken up, dry, as that scene ends; where
    the hands ``had`` it at the cut, they hold it from the scene's first frame, and to its end."""

    out = list(spans)
    if next_sprays and not any(name in ("spray", "ready") for _start, _end, name in spans):
        up = max(duration_ms - _TAKES_HOSE_MS, 0)
        out = [(start, min(end, up - _OUT_MS), name) if name in _PART_GESTURES else
               (start, end, name) for start, end, name in out if start < up - _OUT_MS]
        out += [(-_CUT_MS, up + _IN_MS, "hose_lies"), (up, duration_ms + _CUT_MS, "ready")]
    sprays = sorted(span for span in out if span[2] == "spray")
    if had and sprays:
        out = [span for span in out if span[2] != "spray"]
        out += [(-_CUT_MS, duration_ms + _CUT_MS, "ready"), *sprays]
    return tuple(sorted(out))


def lying_at(spans: Sequence[Gesture], ms: float) -> float:
    """How far the subject has lain down at this moment (0 stands, 1 lies), breathing slowly."""

    for start, end, name in spans:
        if name == "lie" and start <= ms <= end:
            amount = _ease((ms - start) / _IN_MS) * _ease((end - ms) / _OUT_MS)
            settled = _ease((ms - start - _IN_MS) / 600)
            seconds = (ms - start) / 1000
            return amount * (
                1 - 0.045 * settled * (0.5 - 0.5 * math.cos(2 * math.pi * seconds / 3.4))
            )
    return 0.0


def look_at(spans: Sequence[Gesture], ms: float) -> float:
    """How far the head is turned at this moment, in degrees: to one side, then to the other."""

    for start, end, name in spans:
        if name == "look" and start <= ms <= end:
            amount = _ease((ms - start) / _IN_MS) * _ease((end - ms) / _OUT_MS)
            turns = max(1, round((end - start) / (1000 * _LOOK_SECONDS)))
            return _LOOK_DEGREES * amount * math.sin(
                2 * math.pi * turns * (ms - start) / (end - start)
            )
    return 0.0


def turned_at(spans: Sequence[Gesture], ms: float, until: float | None = None) -> float:
    """How far the subject has turned round to look the other way: 0 as drawn, 1 the other
    way. It turns once a look has begun, looks that way, and turns back before it ends. Turned
    to a sound ("heed"), it keeps facing it to ``until`` (the end of the scene), then turns
    back, so the next scene begins as drawn.
    """

    for start, _end, name in spans:
        if name != "heed" or ms < start or until is None:
            continue
        back = until - 2 * _TURN_MS
        if ms >= back:
            return 1.0 - _ease((ms - back) / _TURN_MS)
        return _ease((ms - start) / _TURN_MS)
    for start, end, name in spans:
        if name != "look" or not start <= ms <= end or end - start < 4 * _TURN_MS:
            continue
        away, back = start + 0.25 * (end - start), start + 0.7 * (end - start)
        if ms < away:
            return 0.0
        if ms < away + _TURN_MS:
            return _ease((ms - away) / _TURN_MS)
        if ms < back:
            return 1.0
        return 1.0 - _ease((ms - back) / _TURN_MS)
    return 0.0


def turned_round(layer: Image.Image, amount: float) -> Image.Image:
    """``layer`` turned round about its middle by ``amount`` (0 as drawn, 1 mirrored): the very
    cut-out, seen edge on half way."""

    if amount <= 1e-3:
        return layer
    if amount >= 1 - 1e-3:
        return ImageOps.mirror(layer)
    across = math.cos(math.pi * amount)
    wide = max(1, round(layer.width * abs(across)))
    shown = layer if across > 0 else ImageOps.mirror(layer)
    narrow = shown.resize((wide, layer.height), Image.Resampling.BILINEAR)
    turned = Image.new("RGBA", layer.size)
    turned.paste(narrow, ((layer.width - wide) // 2, 0))
    return turned


def nod_at(spans: Sequence[Gesture], ms: float, *, walking: bool = False) -> float:
    """How far the head is down about the neck at this moment, in degrees; below zero it is up.
    ``walking`` asks only for what is also shown while the subject walks.
    """

    down = 0.0
    for start, end, name in spans:
        if name not in _NOD or not start <= ms <= end:
            continue
        if walking and name not in _WALKING_NODS:
            continue
        amount = _ease((ms - start) / _IN_MS) * _ease((end - ms) / _OUT_MS)
        seconds = (ms - start) / 1000
        if name == "call":  # the head is thrown up with every call
            amount *= math.sin(math.pi * seconds / 0.42) ** 2
        elif name == "nose_down":  # it sniffs: the nose dabs at the ground
            amount *= 0.84 + 0.16 * math.sin(2 * math.pi * seconds / 0.5)
        down += amount * _NOD[name]
    return down


def drops_at(
    spans: Sequence[Gesture], ms: float, *, without: Sequence[str] = (),
) -> tuple[float, float]:
    """How far the back and the front of the body are down at this moment, in leg lengths.
    A gesture named in ``without`` is shown another way and lowers nothing here.
    """

    back = front = 0.0
    for start, end, name in spans:
        if not start <= ms <= end or name in without:
            continue
        amount = _ease((ms - start) / _IN_MS) * _ease((end - ms) / _OUT_MS)
        low_back, low_front = _DROP[name]
        seconds = (ms - start) / 1000
        if name == "call":  # the head goes up with every call
            amount *= 0.35 + 0.65 * math.sin(math.pi * seconds / 0.42) ** 2
        elif name == "creep":  # feeling the way: down, a little up, down again
            amount *= 0.72 + 0.28 * math.sin(2 * math.pi * seconds / 1.1)
        elif name == "lie":  # asleep: a slow breath
            settled = _ease((ms - start - _IN_MS) / 600)
            amount *= 1 - 0.045 * settled * (0.5 - 0.5 * math.cos(2 * math.pi * seconds / 3.4))
        back += amount * low_back
        front += amount * low_front
    return back, front


def posed(
    layer: Image.Image, legs: float, back: float, front: float, facing: str | None,
) -> Image.Image:
    """``layer`` with its body ``back`` and ``front`` leg lengths lower at its two ends, the feet
    where they were. ``legs`` is the length of the legs in pixels. The picture grows by the same
    margin above and below, so its middle stays where it was.
    """

    bounds = layer.getchannel("A").getbbox()
    if bounds is None or legs < 4 or (abs(back) < 1e-3 and abs(front) < 1e-3):
        return layer
    left, _top, right, sole = bounds
    legs = min(legs, 0.6 * (sole - bounds[1]))
    hip = sole - legs
    if facing == "left":
        back, front = front, back
    low = min(back, front, 0.0)
    margin = math.ceil(-low * legs) + 2
    wide = max(right - left, 1)

    def source(x: float, y: float) -> tuple[float, float]:
        y -= margin
        share = min(max((x - left) / wide, 0.0), 1.0)
        down = min(back + (front - back) * share, _MOST) * legs
        if y <= hip + down:
            return x, y - down
        if y >= sole:
            return x, y
        return x, hip + (y - hip - down) * legs / (legs - down)

    width, height = layer.width, layer.height + 2 * margin
    columns = [*range(0, width, _CELL * 2), width]
    rows = sorted({*range(0, height, _CELL), height, min(height, sole + margin)})
    corners = {(x, y): source(x, y) for y in rows for x in columns}
    mesh = [
        (
            (x0, y0, x1, y1),
            (*corners[x0, y0], *corners[x0, y1], *corners[x1, y1], *corners[x1, y0]),
        )
        for y0, y1 in zip(rows, rows[1:], strict=False)
        for x0, x1 in zip(columns, columns[1:], strict=False)
    ]
    return layer.convert("RGBa").transform(
        (width, height), Image.Transform.MESH, mesh, Image.Resampling.BILINEAR
    ).convert("RGBA")


def _neck(
    bounds: tuple[int, int, int, int], head: tuple[float, float, float, float],
    low: bool = False,
) -> tuple[float, float, float, float, float, float, float]:
    """The box that turns with a head (its nose or beak and the tops of its ears included), the
    neck it turns about, and how far around the box the turn fades out. ``low``: the neck is at
    the foot of the head, where it meets the body, so the head can swing right down.
    """

    left, top, right, bottom = head
    wide, tall = right - left, bottom - top
    # The neck is on the side of the head where the rest of the body is.
    towards_right = (bounds[0] + bounds[2]) / 2 >= (left + right) / 2
    # A nose or beak can stick out past the head's box: it has to turn whole with the head.
    left, right = (left - 0.2 * wide, right) if towards_right else (left, right + 0.2 * wide)
    # So can the top of an ear or of the head: the whole of it turns, nothing is left behind.
    top -= 0.4 * tall
    pivot_x = right - 0.2 * wide if towards_right else left + 0.2 * wide
    pivot_y = top + 0.75 * tall
    if low:
        pivot_x = right - 0.1 * wide if towards_right else left + 0.1 * wide
        pivot_y = bottom
        # Swung about the foot of the neck, an ear on the body's side goes a long way: all of
        # it goes with the head.
        left, right = (left, right + 0.15 * wide) if towards_right else (left - 0.15 * wide, right)
    fade = max(2.0, _NECK * min(wide, tall))
    return left, top, right, bottom, pivot_x, pivot_y, fade


def head_lowest(
    layer: Image.Image, head: tuple[float, float, float, float], degrees: float,
    *, low: bool = False,
) -> float | None:
    """How far down (``y`` in the layer) the drawn head reaches once it is turned by
    ``degrees``: the lowest dot of the drawing in its box, turned."""

    alpha = layer.getchannel("A")
    bounds = alpha.getbbox()
    if bounds is None:
        return None
    _left, _top, _right, _bottom, pivot_x, pivot_y, _fade = _neck(bounds, head, low)
    radians = math.radians(degrees)
    box = tuple(round(value) for value in head)
    seen = alpha.crop(box)
    step = 3
    lowest = None
    for y in range(0, seen.height, step):
        for x in range(0, seen.width, step):
            if seen.getpixel((x, y)) > 127:
                u, v = box[0] + x - pivot_x, box[1] + y - pivot_y
                turned = pivot_y + math.sin(radians) * u + math.cos(radians) * v
                lowest = turned if lowest is None else max(lowest, turned)
    return lowest


def head_turned(
    layer: Image.Image, head: tuple[float, float, float, float], degrees: float,
    *, floor: float | None = None, down: float = 0.0, low: bool = False,
    shape: Image.Image | None = None, swing: bool = False, neck: float | None = None,
) -> Image.Image:
    """``layer`` with its head turned by ``degrees`` about the neck and then ``down`` pixels
    lower. ``head`` is the head's box in the layer. The head moves whole; the move fades out
    around its box, so the neck bends and stretches and nothing tears. The picture grows by the
    same margin on every side, so its middle stays where it was.
    ``floor`` is where the legs begin in the layer: nothing outside the head below it is moved,
    so a head lowered near the front legs leaves them whole and straight; they stay in front of
    it. ``low``: it turns about the foot of the neck (see ``_neck``) and goes as one piece:
    ``shape`` ("L", the layer's size) is the drawn head, else its box is taken. ``swing``: it
    turns about the foot of the neck too, but the neck bends and stretches as above, so no edge
    is cut through the body. ``neck``: how far around the head's box (a share of its size)
    the turn fades out, when not the usual.
    """

    bounds = layer.getchannel("A").getbbox()
    wide, tall = head[2] - head[0], head[3] - head[1]
    if bounds is None or (abs(degrees) < 0.05 and down < 0.5) or wide < 4 or tall < 4:
        return layer
    left, top, right, bottom, pivot_x, pivot_y, fade = _neck(bounds, head, low or swing)
    if neck is not None:
        fade = max(2.0, neck * min(wide, tall))
    far = max(math.hypot(x - pivot_x, y - pivot_y) for x in (left, right) for y in (top, bottom))
    margin = math.ceil(math.radians(abs(degrees)) * far + max(down, 0.0)) + 2
    legs = None
    if floor is not None:
        # The legs stay where they are, under the turn: no part of them is pulled along.
        cut = max(0, min(layer.height, math.ceil(floor)))
        layer = layer.convert("RGBA")
        legs = Image.new("RGBA", layer.size)
        legs.paste(layer.crop((0, cut, layer.width, layer.height)), (0, cut))
        layer = layer.copy()
        layer.paste((0, 0, 0, 0), (0, cut, layer.width, layer.height))
    alone = None
    if low:
        # Swung this far, the head goes as one piece: what is left where it was is the body
        # alone, whose edge by the head stretches into the neck. Nothing of it stays behind.
        layer = layer.convert("RGBA")
        cut_out = Image.new("L", layer.size, 0)
        if shape is not None and shape.size == layer.size and shape.getbbox() is not None:
            cut_out = shape.filter(ImageFilter.MaxFilter(13))
        else:
            cut_out.paste(255, (round(left), round(top), round(right), round(bottom)))
        cut_out = cut_out.filter(ImageFilter.GaussianBlur(1.2))
        alone = layer.copy()
        alone.putalpha(ImageChops.multiply(layer.getchannel("A"), cut_out))
        layer = layer.copy()
        layer.putalpha(ImageChops.multiply(layer.getchannel("A"), ImageOps.invert(cut_out)))
    grown = ImageOps.expand(layer.convert("RGBa"), border=margin)
    radians = math.radians(degrees)

    def whole_turn(x: float, y: float) -> tuple[float, float]:
        x, y = x - margin, y - margin
        u, v = x - pivot_x, y - down - pivot_y
        return (
            pivot_x + math.cos(radians) * u + math.sin(radians) * v + margin,
            pivot_y - math.sin(radians) * u + math.cos(radians) * v + margin,
        )

    def source(x: float, y: float) -> tuple[float, float]:
        x, y = x - margin, y - margin
        # How far outside the head the dot shown here was drawn: asking where it is shown would
        # leave part of a turned nose behind and squash it.
        u, v = x - pivot_x, y - down - pivot_y
        from_x = pivot_x + math.cos(radians) * u + math.sin(radians) * v
        from_y = pivot_y - math.sin(radians) * u + math.cos(radians) * v
        outside = math.hypot(
            max(left - from_x, 0.0, from_x - right), max(top - from_y, 0.0, from_y - bottom),
        )
        whole = _ease(1 - outside / fade)
        if floor is not None and outside > 0:
            whole *= _ease((floor - from_y) / fade)
        angle = radians * whole
        cos, sin = math.cos(angle), math.sin(angle)
        u, v = x - pivot_x, y - down * whole - pivot_y
        return pivot_x + cos * u + sin * v + margin, pivot_y - sin * u + cos * v + margin

    reach = math.ceil(fade) + margin
    x0, y0 = max(0, math.floor(left) + margin - reach), max(0, math.floor(top) + margin - reach)
    x1 = min(grown.width, math.ceil(right) + margin + reach)
    y1 = min(grown.height, math.ceil(bottom) + margin + reach)
    columns = [*range(x0, x1, _CELL), x1]
    rows = [*range(y0, y1, _CELL), y1]
    corners = {(x, y): source(x, y) for y in rows for x in columns}
    mesh = [
        (
            (xa - x0, ya - y0, xb - x0, yb - y0),
            (*corners[xa, ya], *corners[xa, yb], *corners[xb, yb], *corners[xb, ya]),
        )
        for ya, yb in zip(rows, rows[1:], strict=False)
        for xa, xb in zip(columns, columns[1:], strict=False)
    ]
    if alone is None:
        turned = grown.transform(
            (x1 - x0, y1 - y0), Image.Transform.MESH, mesh, Image.Resampling.BILINEAR
        )
        grown.paste(turned, (x0, y0))
    shown = grown.convert("RGBA")
    if alone is not None:
        # The body stays as drawn; the head, turned whole, lies over its front.
        rigid = {(x, y): whole_turn(x, y) for y in rows for x in columns}
        head_mesh = [
            (
                (xa - x0, ya - y0, xb - x0, yb - y0),
                (*rigid[xa, ya], *rigid[xa, yb], *rigid[xb, yb], *rigid[xb, ya]),
            )
            for ya, yb in zip(rows, rows[1:], strict=False)
            for xa, xb in zip(columns, columns[1:], strict=False)
        ]
        moved = ImageOps.expand(alone.convert("RGBa"), border=margin).transform(
            (x1 - x0, y1 - y0), Image.Transform.MESH, head_mesh, Image.Resampling.BILINEAR
        ).convert("RGBA")
        shown.alpha_composite(moved, (x0, y0))
    if legs is not None:
        shown.alpha_composite(ImageOps.expand(legs, border=margin))
    return shown


def _warped(
    picture: Image.Image, box: tuple[int, int, int, int],
    source: Callable[[float, float], tuple[float, float]],
) -> Image.Image:
    """``picture`` (premultiplied) with ``box`` of it redrawn from where ``source`` says."""

    x0, y0, x1, y1 = box
    if x1 <= x0 or y1 <= y0:
        return picture
    columns = [*range(x0, x1, _CELL), x1]
    rows = [*range(y0, y1, _CELL), y1]
    corners = {(x, y): source(x, y) for y in rows for x in columns}
    mesh = [
        (
            (xa - x0, ya - y0, xb - x0, yb - y0),
            (*corners[xa, ya], *corners[xa, yb], *corners[xb, yb], *corners[xb, ya]),
        )
        for ya, yb in zip(rows, rows[1:], strict=False)
        for xa, xb in zip(columns, columns[1:], strict=False)
    ]
    turned = picture.transform(
        (x1 - x0, y1 - y0), Image.Transform.MESH, mesh, Image.Resampling.BILINEAR
    )
    picture.paste(turned, (x0, y0))
    return picture


def leaned(
    layer: Image.Image, hips: tuple[float, float], collar: float, sole: float, degrees: float,
    down: float = 0.0, legs: Sequence[float] = (),
) -> Image.Image:
    """``layer`` with a two-legged bird's body tipped forward by ``degrees`` about its ``hips``
    (below zero: back) and ``down`` pixels lower. A positive turn lowers the left side. The feet
    stay where they are: what is drawn above the ``collar`` row turns as one piece, and each leg
    (one about each of the ``legs`` columns) keeps its top on the body and its width, and is
    planted from the ``sole`` row down, so it is only made longer or shorter and leans. The
    picture grows by the same margin on every side, so its middle stays where it was.
    """

    bounds = layer.getchannel("A").getbbox()
    if bounds is None or (abs(degrees) < 0.05 and abs(down) < 0.3) or sole - collar < 4:
        return layer
    px, py = hips
    far = max(math.hypot(x - px, y - py) for x in bounds[0::2] for y in bounds[1::2])
    margin = math.ceil(math.radians(abs(degrees)) * far + abs(down)) + 2
    grown = ImageOps.expand(layer.convert("RGBa"), border=margin)
    cos, sin = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    wide, tall = grown.size
    cut = min(max(round(collar) + margin, 0), tall)
    clear = (0, 0, 0, 0)

    def turned(x: float, y: float) -> tuple[float, float]:
        u, v = x - margin - px, y - margin - down - py
        return px + cos * u - sin * v + margin, py + sin * u + cos * v + margin

    body = grown.copy()
    body.paste(clear, (0, cut, wide, tall))
    shown = _warped(body, (0, 0, wide, tall), turned).convert("RGBA")
    axes = sorted(legs)
    edges = [0, *(round((a + b) / 2) + margin for a, b in zip(axes, axes[1:], strict=False)), wide]
    drawn = layer.getchannel("A")
    for number, axis in enumerate(axes):
        # The leg is where it is drawn under the body, which need not be the column given.
        low, high = edges[number] - margin, edges[number + 1] - margin
        joint = drawn.crop((low, cut - margin, high, cut - margin + _LEG_TOP_ROWS)).getbbox()
        if joint is not None:
            axis = low + (joint[0] + joint[2]) / 2
        leg = grown.copy()
        leg.paste(clear, (0, 0, wide, cut))
        leg.paste(clear, (0, 0, edges[number], tall))
        leg.paste(clear, (edges[number + 1], 0, wide, tall))
        # Where the top of this leg is once the body has turned.
        a, b = axis - px, collar - py
        top_x, top_y = px + cos * a + sin * b, py - sin * a + cos * b + down
        if sole - top_y < 2:
            continue
        shift = top_x - axis

        def bent(
            x: float, y: float, *, top_y: float = top_y, shift: float = shift,
        ) -> tuple[float, float]:
            share = (y - margin - top_y) / (sole - top_y)
            if share >= 1:
                return x, y
            return x - (1 - max(share, 0.0)) * shift, collar + share * (sole - collar) + margin

        shown = Image.alpha_composite(
            _warped(leg, (0, 0, wide, tall), bent).convert("RGBA"), shown,
        )
    if not axes:
        rest = grown.copy()
        rest.paste(clear, (0, 0, wide, cut))
        shown = Image.alpha_composite(rest.convert("RGBA"), shown)
    return shown


def part_turned(
    layer: Image.Image, part: tuple[float, float, float, float], pivot: tuple[float, float],
    degrees: float, fade: float,
) -> Image.Image:
    """``layer`` with what is drawn in the box ``part`` turned by ``degrees`` about ``pivot``
    (a positive turn lifts what lies to the left of the pivot). The turn fades out over ``fade``
    pixels around the box, so what is drawn around the part bends with it and nothing tears.
    The picture grows by the same margin on every side, so its middle stays where it was.
    """

    left, top, right, bottom = part
    if layer.getchannel("A").getbbox() is None or abs(degrees) < 0.05 or right - left < 4:
        return layer
    pivot_x, pivot_y = pivot
    fade = max(2.0, fade)
    far = max(math.hypot(x - pivot_x, y - pivot_y) for x in (left, right) for y in (top, bottom))
    margin = math.ceil(math.radians(abs(degrees)) * far) + 2
    grown = ImageOps.expand(layer.convert("RGBa"), border=margin)
    radians = math.radians(degrees)

    def source(x: float, y: float) -> tuple[float, float]:
        x, y = x - margin, y - margin
        u, v = x - pivot_x, y - pivot_y
        from_x = pivot_x + math.cos(radians) * u + math.sin(radians) * v
        from_y = pivot_y - math.sin(radians) * u + math.cos(radians) * v
        outside = math.hypot(
            max(left - from_x, 0.0, from_x - right), max(top - from_y, 0.0, from_y - bottom),
        )
        angle = radians * _ease(1 - outside / fade)
        cos, sin = math.cos(angle), math.sin(angle)
        return pivot_x + cos * u + sin * v + margin, pivot_y - sin * u + cos * v + margin

    reach = math.ceil(fade) + margin
    box = (
        max(0, math.floor(left) + margin - reach), max(0, math.floor(top) + margin - reach),
        min(grown.width, math.ceil(right) + margin + reach),
        min(grown.height, math.ceil(bottom) + margin + reach),
    )
    # What the turn bends away from the outline stays as drawn underneath: no hole opens.
    return Image.alpha_composite(grown.convert("RGBA"), _warped(grown, box, source).convert("RGBA"))


def wing_raised(
    layer: Image.Image, wing: Image.Image, at: tuple[int, int], shoulder: tuple[float, float],
    degrees: float,
) -> Image.Image:
    """``layer`` with a copy of the wing (``wing``: its mask, cornered at ``at``) turned by
    ``degrees`` about the ``shoulder`` (a positive turn lifts what lies right of it) and laid
    over the body, so that a lifted wing stands out over the back as it beats; the wing as drawn
    stays on the body below it, as the other wing would. Nothing else is moved.
    """

    if abs(degrees) < 0.5 or wing.getbbox() is None:
        return layer
    held = Image.new("L", layer.size)
    held.paste(wing.filter(ImageFilter.GaussianBlur(0.8)), at)
    piece = layer.convert("RGBA").copy()
    piece.putalpha(ImageChops.multiply(piece.getchannel("A"), held))
    box = held.getbbox()
    assert box is not None
    far = max(math.hypot(x - shoulder[0], y - shoulder[1]) for x in box[0::2] for y in box[1::2])
    margin = math.ceil(far) + 2
    grown = ImageOps.expand(layer.convert("RGBA"), border=margin)
    turned = ImageOps.expand(piece, border=margin).convert("RGBa").rotate(
        degrees, resample=Image.Resampling.BICUBIC,
        center=(shoulder[0] + margin, shoulder[1] + margin),
    ).convert("RGBA")
    grown.alpha_composite(turned)
    return grown


def beak_opened(
    layer: Image.Image, beak: Image.Image, at: tuple[int, int], facing: str | None,
    opening: float,
) -> Image.Image:
    """``layer`` with a bird's beak opened: its upper half turned up and its lower half turned
    down about where the beak meets the head, so that the sky shows between them. ``beak`` is
    the mask of the beak and ``at`` where its corner lies in the layer; ``opening`` is 0 shut
    to 1 wide open. Nothing but the beak is moved.
    """

    bounds = beak.getbbox()
    if bounds is None or opening < 0.02 or facing not in ("left", "right"):
        return layer
    left, top, right, bottom = bounds
    wide, tall = right - left, bottom - top
    if wide < 6 or tall < 3:
        return layer
    # The line between the two halves runs from the middle of the beak's root to its tip.
    def middle(x0: int, x1: int) -> float:
        strip = beak.crop((left + x0, top, left + x1, bottom))
        rows = strip.resize((1, tall), Image.Resampling.BOX).tobytes()
        total = sum(rows)
        return top + (sum(y * v for y, v in enumerate(rows)) / total if total else tall / 2)

    end = max(2, wide // 5)
    tip, root = (
        ((0, end), (wide - end, wide)) if facing == "left" else ((wide - end, wide), (0, end))
    )
    root_x = at[0] + (right if facing == "left" else left)
    tip_x = at[0] + (left if facing == "left" else right)
    root_y, tip_y = at[1] + middle(*root), at[1] + middle(*tip)
    slope = (tip_y - root_y) / (tip_x - root_x)
    reach = abs(tip_x - root_x)
    upper, lower = math.radians(13.0 * opening), math.radians(21.0 * opening)
    margin = math.ceil(math.sin(lower) * math.hypot(wide, tall)) + 3
    box = (
        max(0, at[0] + left - margin), max(0, at[1] + top - margin),
        min(layer.width, at[0] + right + margin), min(layer.height, at[1] + bottom + margin),
    )
    whole = layer.convert("RGBa")
    held = Image.new("L", layer.size)
    held.paste(beak, at)
    jaws = Image.new("RGBa", layer.size)
    jaws.paste(whole, (0, 0), held)
    rest = whole.copy()
    rest.paste((0, 0, 0, 0), (0, 0), held)
    sign = 1.0 if facing == "left" else -1.0

    def half(above: bool) -> Image.Image:
        angle = sign * (upper if above else -lower)

        def source(x: float, y: float) -> tuple[float, float]:
            # The turn grows from nothing at the root to its whole at a third of the beak.
            share = _ease(abs(x - root_x) / (0.35 * reach))
            cos, sin = math.cos(angle * share), math.sin(angle * share)
            u, v = x - root_x, y - root_y
            return root_x + cos * u + sin * v, root_y - sin * u + cos * v

        # Its own half of the beak only: what lies on the other side of the line is left out.
        edge = -4 * layer.height if above else 5 * layer.height
        kept = Image.new("L", layer.size)
        ImageDraw.Draw(kept).polygon([
            (-layer.width, root_y + slope * (-layer.width - root_x)),
            (2 * layer.width, root_y + slope * (2 * layer.width - root_x)),
            (2 * layer.width, edge), (-layer.width, edge),
        ], fill=255)
        side = Image.new("RGBa", layer.size)
        side.paste(jaws, (0, 0), kept)
        return _warped(side, box, source)

    shown = rest.convert("RGBA")
    shown.alpha_composite(half(False).convert("RGBA"))
    shown.alpha_composite(half(True).convert("RGBA"))
    return shown


__all__ = [
    "BIRD_GESTURE_WORDS", "BIRD_LEANS", "GESTURE_WORDS", "NOSE_DOWN_DEGREES",
    "PERSON_GESTURE_WORDS", "Gesture", "carried_on", "closing_act", "held_kind", "held_spans",
    "reach_over",
    "vase_kept", "vase_scene",
    "amount_at", "beak_opened", "done_by_hand", "drops_at", "fire_left", "flap_at", "gesture_of",
    "hose_taken",
    "gesture_spans",
    "sprayed_on",
    "gestures_of", "head_lowest", "head_turned", "leaned", "look_at",
    "lying_at", "nod_at", "part_turned", "posed", "said_spans", "strike_at", "strike_spans",
    "turned_at", "turned_round", "wing_raised",
]
