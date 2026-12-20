"""Where a person or an animal walks its told journey: places of its own, never a road.

The five scenes keep the roles of the ride story, but each stands in the place its own words
tell of, painted where a plate of that name is at hand and a meadow drawn by code where none is.
A narrated scene keeps its previous place until the words name a new one. A painted plate
is never repeated beside itself: the view pans across it once, enlarged.
"""

from __future__ import annotations

import math
import re
from collections.abc import Collection, Mapping, Sequence
from functools import lru_cache
from typing import Any, Final

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

from sketch2life.infrastructure.story_video.layers.core import world_scale
from sketch2life.infrastructure.story_video.layers.core.crayon import crayon, stroke
from sketch2life.infrastructure.story_video.layers.core.goals import said as props_said
from sketch2life.infrastructure.story_video.layers.core.picture_library import (
    PictureLibrary,
    current_subject,
)
from sketch2life.infrastructure.story_video.layers.core.ride_world import (
    GROUND,
    X_TRAVELLER,
    H,
    W,
    evening_grade,
    smooth,
)
from sketch2life.infrastructure.story_video.layers.core.setting import Setting, graded
from sketch2life.infrastructure.story_video.layers.core.stage import draw_effect
from sketch2life.infrastructure.story_video.layers.core.things import job_prop, prop_picture
from sketch2life.infrastructure.story_video.layers.families import rig_motion
from sketch2life.infrastructure.story_video.layers.families.walker import company
from sketch2life.infrastructure.story_video.layers.families.walker.mover import (
    SHEET_WALK_SUBJECTS,
)
from sketch2life.infrastructure.story_video.layers.scene import label_crayon, told_story
from sketch2life.infrastructure.story_video.typography import story_font, story_label_font

# The plates of each walking family, one per scene of its story, in scene order: an animal in
# the open (the pond goes with the hot day, the flower with the way to it), a person in town.
WALKER_PLACES: Final = {
    "legs": ("meadow", "pond", "garden_path", "yellow_flower", "meadow_sunset", "forest",
             "garden"),
    "person": ("street", "crossing", "station", "park", "street_sunset"),
}
_PLACE_OF_ROLE: Final = {
    told_story.INTRO: 0, told_story.HELLO: 1, told_story.STOP: 2, told_story.CRUISE: 3,
    told_story.BRIDGE: 3, told_story.SUNSET: 4,
}
WALKER_PLATE_NAMES: Final = (*WALKER_PLACES["legs"], *WALKER_PLACES["person"])
# The names the knowledge base gives to a place a walker's story already has a picture of.
_KNOWN_AS: Final = {"police_station": "station", "village_road": "street"}
# Places a pet's story is set in or may pass through, beyond the plates every animal has: used
# only when the library already holds a picture of them for the subject (nothing is painted).
LEG_EXTRA_PLACES: Final = (
    "front_gate", "yard", "living_room", "garden", "garden_pond", "meadow", "mountain_meadow",
    "stream",
)
# A pet's scenes that would repeat one open place are given a plate of their own: the places it
# may pass to, in order, by subject (a subject not listed keeps the plate its story names).
# Pets whose drawn walk (the model's motion sheet) is played, and whose front view is theirs.
DRAWN_WALK_SUBJECTS: Final = frozenset({"dog", "cat"})
_OPEN_PLACES: Final = frozenset({"garden", "yard"})
_VARIETY: Final = {
    "dog": ("garden_pond", "meadow", "mountain_meadow", "stream"),
    "cat": ("meadow", "garden_pond", "stream", "mountain_meadow"),
}


def _varied(names: list[str], known: Collection[str], subject: str | None) -> list[str]:
    """``names`` with each repeat of an open place replaced by the next plate of ``_VARIETY`` that
    the library holds, so no two scenes of a pet's story show the same picture."""

    others = _VARIETY.get(subject or "", ())
    seen: set[str] = set()
    out: list[str] = []
    for name in names:
        if name in _OPEN_PLACES and name in seen:
            name = next((other for other in others if other in known and other not in seen), name)
        seen.add(name)
        out.append(name)
    return out
# The place a scene's narration tells of; the first that fits wins. A flower counts once the
# words put the walker at it or show it, not while it is only wished for.
_TOLD: Final = tuple((re.compile(words, re.IGNORECASE), name) for words, name in (
    (r"bụi hoa|(?<!\w)(ra|ngoài|trong) sân(?!\w)", "garden"),  # a painted yard, never the road
    (r"(bên|phía|ngắm) (bông )?hoa(?! .*muốn)|hoa hiện ra", "yellow_flower"),
    (r"vạch|qua đường|sang đường|ngã (tư|ba)|đèn (đỏ|xanh|giao thông)", "crossing"),
    (r"đồn công an|trụ sở|đồn cảnh sát", "station"),
    (r"bệnh viện|phòng khám|khám bệnh", "hospital_room"),
    (r"lớp học|trong lớp|trường (mầm non|học)|dạy (hát|học)|kể chuyện", "classroom"),
    (r"(?<!đầu )(?<!\w)bếp(?!\w)|nấu (ăn|canh|món|cơm)|khuấy", "kitchen"),
    (r"(ở|về|tại) trạm|trạm cứu h", "fire_station"),
    (r"(?<!\w)chợ(?!\w)", "village_market"),
    (r"đường làng", "street"),
    (r"công viên", "park"),
    (r"(?<!\w)rừng(?!\w)", "forest"),
    (r"bờ ao|cái ao|hồ nước|tới bên ao", "pond"),  # heat alone is no pond
    (r"bãi cỏ|cỏ xanh|đồng cỏ", "meadow"),
    (r"vườn|lối đi|lá rụng|lối quen", "garden_path"),
    (r"đường phố|phố|vỉa hè", "street"),
))
_WISHED: Final = re.compile(
    # A flower only wished for, or a workplace only headed for, is not where the walker is.
    r"(muốn|tìm)[^.]*hoa|đi làm (ở|tại)[^.]*", re.IGNORECASE)
# What lies in the way of a walk (a puddle, a dry branch) lies out of doors.
_IN_THE_WAY: Final = re.compile(r"vũng nước|cành khô|chắn (lối|đường)", re.IGNORECASE)
_SET_IN: Final = (  # the writer's English line about the place, when the narration names none
    ("pond", "pond"), ("park", "park"), ("garden", "garden_path"), ("meadow", "meadow"),
    ("grass", "meadow"), ("street", "street"), ("town", "street"),
)
# The writer's English line about a scene's place, read before the narration's words; the first
# that fits and has a plate wins.
_WRITTEN_IN: Final = (
    ("front gate", "front_gate"), ("living room", "living_room"), ("yard", "yard"),
    ("market", "village_market"), ("kitchen", "kitchen"), ("classroom", "classroom"),
    ("school", "classroom"), ("hospital", "hospital_room"), ("clinic", "hospital_room"),
    ("fire station", "fire_station"), ("police", "station"), ("crossing", "crossing"),
    ("pond", "pond"), ("park", "park"), ("garden path", "garden_path"),
    ("flower", "yellow_flower"), ("garden", "garden"), ("yard", "garden"), ("yard", "street"),
    ("forest", "forest"), ("meadow", "meadow"), ("road", "street"), ("street", "street"),
    ("town", "street"),
)
_FALLS: Final = re.compile(  # the words say that it rains here and now
    r"(?<!tránh )\bmưa (rơi|to)|trời (bỗng |lại )?mưa|cơn mưa", re.IGNORECASE)
_OUTSIDE: Final = frozenset({
    "street", "crossing", "park", "garden", "garden_path", "meadow", "pond", "forest",
    "yellow_flower", "village_market",
})
_DUSK_WORDS: Final = re.compile(r"hoàng hôn|chiều|trời tối", re.IGNORECASE)
# Places the words name that the open ground the writer chose cannot show: the water an
# animal drinks from, the forest it lives in.
_LANDMARKS: Final = frozenset({"pond", "forest"})
_OPEN_GROUND: Final = frozenset({"meadow", "garden_path", "street"})


def _roll_ball(picture: Image.Image, to: float, ground: float, size: int, share: float) -> None:
    """A toy ball rolling in from the edge ahead of the walker, to rest at ``to``."""

    ball = prop_picture("ball", max(size, 8))
    if ball is None:  # no library picture of a ball: reported missing, none is drawn
        return
    at = -ball.width + (to + ball.width) * share
    turned = ball.rotate(-math.degrees(at / (ball.width / 2)), Image.Resampling.BICUBIC)
    picture.paste(turned, (round(at - ball.width / 2), round(ground - ball.height)), turned)


def job_way(places: Sequence[str]) -> tuple[str, ...]:
    """The places of a job's story in scene order: at work, and out for the way in the middle."""

    named = [_KNOWN_AS.get(place, place) for place in places]
    work, out = named[0], named[-1]
    return (work, work, work, out, work)


def _written_place(setting: str, known: Collection[str]) -> str | None:
    """The place the writer set the scene in, when a plate of it is at hand."""

    setting = setting.lower().replace("_", " ")
    return next(
        (name for word, name in _WRITTEN_IN if word in setting and name in known), None)


def told_places(
    said: Mapping[int, str], where: Mapping[int, str], count: int,
    known: Collection[str] = (),
) -> list[str | None]:
    """The plate of each scene by the story's own words; ``None`` where they name none. A scene
    that names none stays where the one before it was. The writer's own place for a scene wins
    over a guess from its words when a plate of it is ``known``: the narration, the picture and the
    props the writer chose for that scene then agree (a market for the vegetables, a garden for the
    flower)."""

    found: list[str | None] = []
    here: str | None = None
    for index in range(1, count + 1):
        words = _WISHED.sub("", said.get(index, ""))
        told = next((name for pattern, name in _TOLD if pattern.search(words)), None)
        named = _written_place(where.get(index, ""), known)
        if told in _LANDMARKS and named in _OPEN_GROUND and (not known or told in known):
            named = told  # "bên hồ nước" in words the writer set on a meadow: the pond is seen
        named = named or told
        if named is None and here is None:
            setting = where.get(index, "").lower()
            named = next((name for word, name in _SET_IN if word in setting), None)
        here = named or here
        if named is None and (_FALLS.search(words) or _IN_THE_WAY.search(words)) and (
            here not in _OUTSIDE
        ):
            here = "street"  # rain, a puddle or a branch are out of doors, where not told
        if here in ("meadow", "street") and _DUSK_WORDS.search(words):
            found.append(f"{here}_sunset")
        else:
            found.append(here)
    return found


_EDGE: Final = (0.04, 0.03)  # of its width and height: a painted plate's pale paper rim
_HORIZON: Final = 500
_ZOOM: Final = 1.22  # a painted plate is this much larger than the frame: the room to pan in
_TILE: Final = 2 * W  # the width of the drawn meadow before it repeats
_EVENING: Final = 0.5  # how warm the last scene turns
# How warm once "Chiều xuống" is heard: a plain day plate must then read as dusk.
_DUSK_TOLD: Final = 0.75
_DEEP: Final = 88  # pixels of water over the feet of a walker that wades to drink


def walk_light(plate: Image.Image, *, go: bool) -> Image.Image:
    """The painted crossing with the walkers' light in place of the cars' three lamps: a red
    standing figure over a green walking one, drawn by code, the one that says ``go`` lit. A
    plate with no red lamp where the library's one has it is given back as it is."""

    wide, high = plate.size
    across, top, _middle, _bottom = _LAMPS
    half_x, half_y = round(wide * _LAMP_HALF[0]), round(high * _LAMP_HALF[1])
    x, y = round(wide * across), round(high * top)
    red, green, _blue = plate.convert("RGB").crop(
        (x - half_x, y - half_y, x + half_x, y + half_y)).split()
    if ((np.asarray(red, int) - np.asarray(green, int)) > 80).mean() < 0.3:
        return plate
    lit = plate.convert("RGB")
    left, up, right, down = (round(v * s) for v, s in zip(_HOUSING, (wide, high) * 2, strict=True))
    aside = right - left + round(0.012 * wide)  # the clear sky beside the old light
    lit.paste(lit.crop((left - aside, up, right - aside, down)), (left, up))
    unit = wide / 1600
    ink = (52, 54, 58)
    stroke(lit, [(x, y + 150 * unit), (x, down + 8 * unit)], ink, 22 * unit)
    head = (x - 62 * unit, up + 4 * unit, x + 62 * unit, up + 252 * unit)
    crayon(lit, [(head[0], head[1]), (head[2], head[1]), (head[2], head[3]), (head[0], head[3])],
           (82, 84, 90), unit, seed=5)
    stroke(lit, [(head[0], head[1]), (head[2], head[1]), (head[2], head[3]), (head[0], head[3]),
                 (head[0], head[1])], ink, 8 * unit)
    pen = ImageDraw.Draw(lit)
    for number, figure in enumerate((_STANDING, _WALKING_MAN)):
        middle = up + (68 + 122 * number) * unit
        on = number == int(go)
        glass = ((150, 40, 36), (34, 112, 62))[number] if on else (40, 42, 46)
        pen.ellipse((x - 52 * unit, middle - 56 * unit, x + 52 * unit, middle + 56 * unit),
                    fill=glass, outline=ink, width=max(1, round(5 * unit)))
        colour = ((255, 86, 66), (110, 250, 130))[number] if on else (92, 94, 98)
        for line in figure:
            stroke(lit, [(x + dx * unit, middle + dy * unit) for dx, dy in line], colour,
                   12 * unit)
        pen.ellipse((x - 11 * unit, middle - 47 * unit, x + 11 * unit, middle - 25 * unit),
                    fill=colour)
    return lit


_HELD_SHRINK = 0.45  # how much smaller a branch is drawn while the trunk holds it up


class PlaceWorld:
    """One place going by as the walker goes: a painted plate, or the drawn meadow.

    A painted plate is shown once: as the walker covers ``roll`` road units from ``start`` the
    view pans over ``span`` of it, from the right towards the left, ahead of the walker.
    """

    def __init__(
        self, plate: Image.Image | None, total: float, *, start: float = 0.0,
        roll: float = 0.0, span: tuple[float, float] = (0.0, 1.0), zoom: float = _ZOOM,
        life: str | None = None,
    ) -> None:
        self._start, self._roll, self._span = start, roll, span
        self._life = life  # what stirs in the place: falling leaves, or birds going over
        self._painted: Image.Image | None = None
        self.down = 0.5  # how far down the plate the view looks
        if plate is None:
            # No picture of this place: plain paper, and the library is told it lacks one.
            PictureLibrary(subject=current_subject()).note_missing("background.walker_place")
            self._painted = Image.new(
                "RGBA", (round(W * zoom), round(H * zoom)), (247, 243, 232, 255),
            )
        else:
            wide, high = plate.size
            left, top = round(wide * _EDGE[0]), round(high * _EDGE[1])
            painted = plate.convert("RGBA").crop((left, top, wide - left, high - top))
            self._painted = painted.resize(
                (round(W * zoom), round(H * zoom)), Image.Resampling.LANCZOS,
            )

    def rise(self, p: float) -> float:
        return 0.0

    def behind(self, s: float, t: float, dusk: float = 0.0) -> Image.Image:
        assert self._painted is not None
        left = self._left(s)
        top = round((self._painted.height - H) * self.down)
        view = self._painted.crop((left, top, left + W, top + H))
        if self._life:
            view.alpha_composite(_stirring(self._life, t))
        return view

    def over(self, frame: Image.Image, s: float) -> None:
        """Nothing of these places stands in front of the walker."""

    def _left(self, s: float) -> int:
        assert self._painted is not None
        gone = min(max((s - self._start) / max(self._roll, 1.0), 0.0), 1.0)
        share = self._span[0] + (self._span[1] - self._span[0]) * gone
        return round((self._painted.width - W) * (1.0 - share))

    def scroll(self, s: float) -> int:
        """Horizontal position of the painted plate or the near ground strip."""
        return self._left(s) if self._painted is not None else self._layers[-1].start(s)

    def behind_its_end(self, s: float) -> int:
        """How far to the left of where they end up the things standing here are seen."""

        if self._painted is None:
            return 0
        return self._left(s) - self._left(self._start + self._roll)


class WalkStory(told_story.ToldStory):
    """One scene of a walker's journey."""

    def __init__(
        self, traveller: told_story.Traveller, plates: Mapping[str, Image.Image], *,
        places: tuple[str, ...], said: Mapping[int, str] | None = None,
        where: Mapping[int, str] | None = None, moves: Mapping[int, str | None] | None = None,
        beats: Sequence[Any] = (), companions: Mapping[str, Any] | None = None,
        setting: Setting | None = None, **told: Any,
    ) -> None:
        self.places = places
        # The drawn steps of whoever shares the story, read once for the scene.
        given = companions or {}
        self.steps = {
            code: given[code][1] if code in given else company.walk_frames(code)
            for code in company.COMPANIONS
        }
        self.stills = {code: still for code, (still, _) in given.items()}
        # The clauses as they are heard, on the scene's clock: what the walker acts out, and when.
        self.heard = [(str(beat.text).lower(), beat.start_ms, beat.end_ms) for beat in beats]
        self.setting = setting
        self.said = (said or {}).get(told["index"], "")
        self.move = (moves or {}).get(told["index"])
        super().__init__(traveller, plates, **told)
        self.calls = _calls(beats)
        self.lifts = _lifts(beats, self.calls)
        story = told_places(said or {}, where or {}, self.count, known=plates.keys())
        names = [found or places[0] for found in story] if any((said or {}).values()) else [
            places[_PLACE_OF_ROLE[role]] for role in self.roles
        ]
        names = _varied(names, plates.keys(), current_subject())
        at = told["index"] - 1
        self.name = names[at]
        plate = plates.get(self.name)
        # The light is green while the words cross; after a red one it turns as they do.
        green = None
        self._green_world: PlaceWorld | None = None
        if plate is not None and self.name == "crossing":
            plate, green = walk_light(plate, go=False), walk_light(plate, go=True)
            if not _GO.search(self.said):
                green = None
            elif not _RED.search(self.said):
                plate, green = green, None
        if plate is not None and self.name in _MIRRORED:
            plate = plate.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            if green is not None:
                green = green.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        self.ground = _GROUND_AT.get(self.name, GROUND) if plate is not None else GROUND
        # Scenes in a row at one place share one pan, so the view never jumps back.
        first, last = at, at
        while first > 0 and names[first - 1] == self.name:
            first -= 1
        while last + 1 < len(names) and names[last + 1] == self.name:
            last += 1
        length = last - first + 1
        total = sum(told_story.ROLLS[role] for role in self.roles)
        # A way is a world going by, as a vehicle's is; a landmark is a painted place.
        self.others = company.mentioned(self.said)
        if _ON_FOOT.search(self.said):  # the words send it walking, whatever was staged
            self.move = "cross"
        self.ducking = bool(company.DUCKS.search(self.said))
        self.person = places[0] not in WALKER_PLACES["legs"]
        # The road's world is the countryside of the vehicles and animals: a person keeps to
        # the painted streets, and is given that road only to let the ducks across.
        # No walker rides a road world: a car's road plates belong to the car alone. A walker
        # stands in the plate of its own place, and the ducks cross it where they are.
        self.rolling = False
        if self.person and plate is not None:  # on its pavement, not on the road before it
            self.ground = _PERSON_GROUND.get(self.name, self.ground)
        self._door_height: float | None = None
        self.stops_at = self.offset
        self._family_picture = company.ducks() if self.ducking and self.name in _WAYS else None
        self._lane = min(self.ground - 8.0, 604.0) if self.person and self.ducking else None
        self.walkers_seen = self._family_picture is not None
        self._go_at = _DUCKS_GO
        self._patient: Image.Image | None = None
        self._carried: Any = None
        if self._family_picture is not None:  # their own size, not a share of the walker's
            self._walkers = told_story._family(self._family_picture, _MOTHER_DUCK)
        self.crossing = False
        laid: dict[str, Any] = {
            "start": self.offset, "roll": told_story.ROLLS[self.role],
            "span": ((at - first) / length, (at - first + 1) / length),
            "zoom": max(_ZOOM_AT.get(self.name, _ZOOM),
                        _PAN_ZOOM if self.person and self.name != "crossing" else 1.0),
            "life": _LIFE.get(self.name) if self.person else None,
        }
        self.world = PlaceWorld(plate, total, **laid)  # type: ignore[assignment]
        self._red_world = self.world
        if self.name == "pond" and company.SIP.search(self.said):
            self.world.down = 0.0  # type: ignore[attr-defined]  # the water comes to its feet
        if green is not None:
            self._green_world = PlaceWorld(green, total, **laid)
        if plate is not None and self.name in _BUILT_PLACES:
            # A painted place has no separate house sprite or door mask.
            self._door_height = 0.17 * H * laid["zoom"]

    def _walker_height(self) -> float:
        subject = current_subject()
        scaled = world_scale.height_px(subject or "", subject, self.name, frame_height=H)
        if scaled is not None:  # the one world scale: this subject on this plate, nothing else
            return float(scaled)
        height = self.traveller.height * _BIG * _NEAR.get(self.name, 1.0)
        if self._door_height is not None:
            by_door = self._door_height * (0.95 if self.person else 0.75)
            # A house drawn far off must not shrink who the story is about to a speck.
            height = min(height, max(by_door, H * (0.4 if self.person else _ANIMAL_ON_WAY)))
        if self.person:  # one size from scene to scene: not small on a street, huge in a park
            height = min(max(height, _PERSON_SHARE[0] * H), _PERSON_SHARE[1] * H)
        return height

    def _make_world(self, key: str) -> Any:
        return None  # its own place is laid once the way before this scene is known

    def _cut_obstacle(self) -> Image.Image:
        """What is in a walker's way is the duck family, each duck walking as it does for
        a vehicle."""

        assert self._family_picture is not None
        return self._family_picture

    def _over(self, share: float, number: int, count: int) -> float:
        """The family crosses one by one once the walker has stopped for them."""

        if share < self._go_at - 0.06:
            return 2.0  # not in the picture before the words of their crossing
        each = min(told_story._CROSS_EACH, 0.24 / max(count - 1, 1))
        start = share - self._go_at - each * number
        crossed = smooth(0.0, 1.0, start / told_story._CROSS_LONG)
        return crossed  # it stays on the far verge, whole, until the scene changes

    def _ducks_set_off(self, heard: list[tuple[str, float, float]] | None) -> float:
        """When the first duck steps off: as the words of their crossing begin, and early
        enough that the last one is over before the scene ends."""

        count = len(self._walkers or ())
        span = min(told_story._CROSS_EACH * max(count - 1, 0), 0.24) + told_story._CROSS_LONG
        told = next((first for sentence, first, _last in _spans(self.said, heard)
                     if _DUCK_WORDS.search(sentence)), _DUCKS_GO)
        return max(0.0, min(told, 0.96 - span))

    def _holding(self, share: float) -> float:
        """How high the hand that stops the traffic is while the family crosses."""

        count = len(self._walkers or ())
        over = self._go_at + min(told_story._CROSS_EACH * max(count - 1, 0), 0.24)
        over += told_story._CROSS_LONG
        return smooth(self._go_at - 0.08, self._go_at, share) * (
            1 - smooth(over, over + 0.05, share))

    def _approaches(self) -> bool:
        said = self.said.lower()
        return bool(
            _COMES_UP.search(said) and company.CHILD.search(said) and not company.LED.search(said))

    def _approached(
        self, share: float, heard: list[tuple[str, float, float]] | None,
    ) -> float:
        """How much of the last steps up to the child it has taken: after it has looked round."""

        if not self._approaches():
            return 0.0
        for sentence, first, last in _spans(self.said, heard):
            if _COMES_UP.search(sentence):
                begin = min(first + 0.65 * (last - first), 0.78)
                return smooth(begin, min(last + 0.12, 0.95), share)
        return 0.0

    def _opened(self, t: float) -> Image.Image:
        """The same still view, at the same strength, as the walk that follows the reveal."""

        picture = self.world.behind(
            self.offset, t
        ).convert("RGBA")
        # A busy painted place steps back a little, so the drawing stays the thing to look at.
        return Image.blend(picture, Image.new("RGBA", picture.size, _PALE), _VEIL)

    def _landing(self) -> tuple[float, float]:
        return self.ground, self.traveller.width * self._walker_height() / self.traveller.height

    def frame(self, ms: float) -> Image.Image:
        """The place held still while the walker comes, stops and acts out the words."""

        opening = min(_REVEAL_MS, 0.5 * self.duration_ms) if self.role == told_story.INTRO else 0.0
        if ms < opening:
            return super().frame(ms)
        walker: Any = self.traveller
        t = (self.start_ms + ms) / 1000
        length = max(self.duration_ms - opening, 1.0)
        share = min(max((ms - opening) / length, 0.0), 1.0)
        heard = self._heard(opening, length)
        self._go_at = self._ducks_set_off(heard)
        wading = self.name == "pond" and bool(company.SIP.search(self.said))
        into = self._into(share, heard) if wading else 0.0
        if wading:  # on the bank the view looks higher; it tips down as the walker steps in
            self.world.down = 0.5 * (1 - into)  # type: ignore[attr-defined]
        if self._green_world is not None:
            self.world = (  # type: ignore[assignment]
                self._green_world if share >= self._turns(heard) else self._red_world)
        x, walked, moving = self._way(share, length, heard)
        ground = self.ground
        tall = self._walker_height()
        # The ducks that cross stand where the walker stopped: the place does not roll by them.
        road = self.stops_at
        assert isinstance(self.world, PlaceWorld)
        _, distance, _ = self._way(1.0, length, heard)
        gone = min(max(walked / distance, 0.0), 1.0) if abs(distance) > 1 else 0.0
        roll = told_story.ROLLS[self.role] * (3.0 if self._ambles() else 1.0)
        s = self.offset + roll * gone
        shift = float(self.world.behind_its_end(s))
        # A stride covers both the on-screen path and the ground passing under it.
        walked += self.world.scroll(self.offset) - self.world.scroll(s)
        picture = self.world.behind(s, t).convert("RGBA")
        picture = Image.blend(picture, Image.new("RGBA", picture.size, _PALE), _VEIL)
        light = self.setting.stage.light if self.setting is not None else "day"
        dusk_told = bool(_DUSK_WORDS.search(self.said))
        evening = light == "evening" or dusk_told
        if evening and not (self.name.endswith("_sunset") and self.name in self.plates):
            dusk = _DUSK_TOLD * dusk_at(self.said, heard, share) if dusk_told else _EVENING
            picture = evening_grade(picture, dusk).convert("RGBA")
        elif light == "night":
            picture = graded(picture, "night").convert("RGBA")
        layer = Image.new("RGBA", picture.size)
        fire = self.person and bool(company.SPRAY.search(self.said)) and self.name not in _INDOORS
        had: list[str] = []
        self._patient = None
        self._carried = None
        self._mouthed: tuple[Image.Image, int, int, float] | None = None
        ball_at: tuple[Image.Image, int, int] | None = None
        if self.setting is not None:
            for prop in self.setting.things:
                had.append(prop.name)
                if prop.name in _PATIENT_PROPS and self.name in _PATIENT_AT:
                    self._patient = prop.picture  # drawn once, as the one the job is for
                    continue
                if not shows_prop(self.name, prop.name, fire=fire):
                    continue
                named = self._named_from(prop.name, heard)
                if named is not None and share < named - 0.02:
                    continue  # a thing the words name is not there before they do
                sx, sy = W / self.setting.size[0], H / self.setting.size[1]
                art = prop.picture.resize(
                    (max(1, round(prop.picture.width * sx)), max(1, round(prop.picture.height * sy))),
                    Image.Resampling.LANCZOS,
                )
                left = round(prop.corner[0] * sx)
                if self.facing_right:
                    left = W - left - art.width
                left = self._ahead(prop.name, left, art.width)
                if (prop.name == "fallen_leaves" and not self.person and _SOUGHT.search(self.said)
                        and self._ball_hidden_by(prop, share)):
                    hidden = self._ball_under(art, left, ground, tall, share)
                    if hidden is not None:
                        picture.alpha_composite(hidden[0], hidden[1])
                top = round(ground + (prop.corner[1] - self.setting.backdrop.ground_y
                                      * self.setting.size[1]) * sy)
                if prop.carried and not self.person:
                    # What the words have the pet carry home goes along in its mouth.
                    self._mouthed = (art, left, top, 1.0)
                    continue
                if prop.name == "red_ball" and not self.person and not self.facing_right:
                    # The toy lies ahead of the pet's nose, never under it: it is nudged on.
                    wide = self.traveller.width * tall / self.traveller.height
                    left = min(left, round(x - wide / 2 - art.width - 0.05 * tall))
                    ball_at = (art, left, top)  # laid over the other things of the place
                    continue
                if prop.name in _FETCHED and not self.person:
                    self._mouthed = (art, left, top, self._carry(share, heard))
                    continue  # drawn at its mouth, or lying where it is, once the walker is
                aside = self._aside(prop.name, share, heard)
                if 0.02 < aside < 0.999 and not self.person:
                    # Held up by the trunk's end, then laid down by the way's side.
                    far = _aside_far(left, art.width)
                    if art.width < _CARRIED_WIDE * tall:  # a thing a trunk lifts is read at a glance
                        grown = _CARRIED_WIDE * tall / art.width
                        big = art.resize((round(art.width * grown), round(art.height * grown)),
                                         Image.Resampling.LANCZOS)
                        top -= big.height - art.height
                        art = big
                    self._carried = (art, left, top, far, aside)
                    continue
                if aside > 0:  # lifted off the way and laid down by its side
                    left += round(_aside_far(left, art.width) * aside)
                    top += round(_LAID_NEARER * H * aside - 0.16 * H * math.sin(math.pi * aside))
                picture.alpha_composite(art, (left, top))
            if ball_at is not None:
                picture.alpha_composite(ball_at[0], (ball_at[1], ball_at[2]))
        end_x = self._stops_at_x() - shift
        before_car = picture.copy() if self.person and self.name == "crossing" else None
        if self.ducking and _HALTS_TRAFFIC.search(self.said):
            _stopped_car(picture, ground, share, self._go_at, tall)
        elif self.person and self.name == "crossing" and not self.ducking:
            _passing_car(picture, ground, ms / 1000, tall, end_x)  # waits clear of the officer
        if before_car is not None:
            _pole_in_front(picture, before_car)
        if self.person:
            self._job_things(picture, end_x, ground, tall, had)
        self._child(layer, x, ground, tall, moving, t, share, shift, heard)
        self._others(layer, x, ground, tall, moving, t, share, shift)
        visit = Image.new("RGBA", layer.size)  # kept apart: the bone and the tag follow the dog
        self._visitor(visit, self._stops_at_x() - shift, ground, tall, share, t, heard)
        if self.person:
            # A patient stands by where the walker is once it stands, so both stay in the picture.
            self._helped(layer, x if moving < 0.05 else end_x, ground, tall, t, share, fire)
        acts = _gestures(self.said, share, heard)
        if (self.person and self.name == "crossing" and not self.ducking
                and current_subject() == "police_officer"):
            # Standing at the crossing the officer signals the traffic: the palm goes up and
            # down all the while it stands.
            # (only once it stands: a waving walker would be played by the code-bent frames)
            acts["wave"] = max(acts.get("wave", 0.0), (1 - smooth(0.0, 0.05, moving)) * 0.5 * (
                1 + math.sin(2 * math.pi * t / 2.6)))
        if self.person and self.name == "street" and current_subject() == "police_officer":
            # Saying goodbye, the officer keeps waving to the end of the scene, not standing idle.
            first = next((begin for sentence, begin, _last in _spans(self.said, heard)
                          if _ACTS["wave"].search(sentence)), None)
            if first is not None and share >= first:
                acts["wave"] = max(acts.get("wave", 0.0), (1 - smooth(0.0, 0.05, moving)) * 0.5 * (
                    1 + math.sin(2 * math.pi * t / 2.6)))
        if self.ducking and "giơ tay" in self.said.lower():  # up until the last duck is over
            acts["wave"] = max(acts.get("wave", 0.0), self._holding(share))
        # It turns from its side through its three-quarter view to its front and back with a
        # short crossfade (``_draw_turning``), so no other drawing pops in.
        acts.pop("around", None)
        barks = any(first <= ms <= last for first, last in self.calls)
        if barks and not (not self.person and current_subject() in _NO_HEAD_UP):
            acts |= {"call": 1.0, "trunk": 1.0}  # an animal lifts its trunk or head to call
        if self._carried is not None:
            acts |= {"call": 1.0, "trunk": 1.0}  # the trunk is up for as long as it holds it
        water = self._water(share, heard)
        if water > 0 or any(first <= ms <= last for first, last in self.lifts):
            acts |= {"call": 1.0, "trunk": 1.0}  # held up, not beating, until it is done
        drinking = self._drinking(share, heard) if water <= 0 else 0.0
        if drinking > 0.5 and "drink" in getattr(getattr(walker, "frames", None), "states", ()):
            acts["drink"] = drinking
        elif (not self.person and moving < 0.05 and water <= 0
              and "drink" in getattr(getattr(walker, "frames", None), "states", ())):
            # Standing and sniffing, its nose goes down in the pose of its drinking drawing.
            sniffing = _told_over(self.said, share, heard, _SNIFFS)
            if sniffing > 0.05:
                acts["drink"] = sniffing
        if (not self.person and moving < 0.05 and water <= 0
                and "drink" in getattr(getattr(walker, "frames", None), "states", ())):
            dip = self._pickup_dip(share, heard)
            if dip > 0.05:  # nose down to the bone, then up with it in its mouth
                acts["drink"] = max(acts.get("drink", 0.0), dip)
        if not self.person and current_subject() == "elephant" and moving < 0.05 and water <= 0:
            eating = _told_over(self.said, share, heard, _GRAZES)
            if eating > 0.05:  # it reaches down for the leaves and grass the words tell of
                acts["nod"] = max(acts.get("nod", 0.0), eating)
                if "drink" in getattr(getattr(walker, "frames", None), "states", ()):
                    acts["drink"] = max(acts.get("drink", 0.0), eating)
        rigged = not self.person and current_subject() in rig_motion.PET_RIG_SUBJECTS
        if rigged:
            # A pet posed by code from its own skeleton: the words move its head and tail.
            still = moving < 0.05 and water <= 0
            # It follows a scent with its nose down, walking or standing.
            down = max(drinking if water <= 0 else 0.0,
                       _told_over(self.said, share, heard, _SNIFFS) if water <= 0 else 0.0,
                       self._pickup_dip(share, heard) if still else 0.0,
                       _told_over(self.said, share, heard, _GRAZES) if still else 0.0)
            acts["nose_down"] = max(acts.get("nose_down", 0.0), down)
            acts["wag"] = max(acts.get("wag", 0.0), _told_over(self.said, share, heard, _WAGS))
            acts["call"] = max(acts.get("call", 0.0), self._sounded(share, heard))
            acts.pop("trunk", None)
        elif not self.person and current_subject() in _NO_HEAD_UP:
            for held in ("call", "trunk"):  # its head-up redraw is not the same dog
                acts.pop(held, None)
        turn = _turned(self.said, share, heard)
        if self.ducking and "giơ tay" in self.said.lower():
            turn = max(turn, self._holding(share))
        if self.person and current_subject() in rig_motion.PROFESSIONS:
            turn = 0.0  # a posed profession keeps its side view: its own arm greets
        if not self.person and current_subject() not in DRAWN_WALK_SUBJECTS:
            turn = 0.0  # its front redraw is another elephant: it greets with its side's ears
        away = 0.0
        self._away = 0.0
        if (not self.person and current_subject() in DRAWN_WALK_SUBJECTS
                and self.role == told_story.SUNSET and self.name != "living_room"
                and not _CARRIES.search(self.said) and not _VISITOR.search(self.said)
                and not _SOUNDS.search(self.said)):
            away = smooth(0.76, 0.88, share)  # at the end of its story it looks away, to the house
        self._away = away
        self._turn = turn
        if turn > 0.3 or away > 0.3:
            moving = 0.0  # it turns to us standing, never on the move
        _draw_turning(
            walker, layer, x, ground, turn, travelled=walked, moving=moving, seconds=t,
            away=away, tall=tall, gestures=acts, soften=not self.person,
            raised=acts.get("wave", 0.0) * min(1.0, 1.5 * turn) if self.person else 0.0,
        )
        sounded = self._sounded(share, heard) if current_subject() in DRAWN_WALK_SUBJECTS else 0.0
        self._laid = 0.0
        if self._brings_toy():  # it lays the toy down by its feet once it is in the room
            self._laid = smooth(0.52, 0.64, share)
        elif self._visitor_scene() and self._mouthed is not None:
            self._laid = smooth(0.3, 0.42, share)  # it sets the bone down before it barks
        if not self.person and current_subject() in DRAWN_WALK_SUBJECTS:
            self._pet_acts(
                layer, t, tall, barks, _told_over(self.said, share, heard, _WAGS),
                still=moving < 0.05, sniff=_told_over(self.said, share, heard, _SNIFFS),
                calling=sounded,
            )
        if self._carried is not None:
            self._hold_up(picture, layer)
        if self._mouthed is not None:
            self._to_mouth(layer)
        if evening:
            warm = dusk_at(self.said, heard, share) if dusk_told else 1.0
            layer = _warmed(layer, 0.28 * warm)
            visit = _warmed(visit, 0.28 * warm)
        behind = picture.copy() if into > 0.02 else None

        def lay() -> None:
            picture.alpha_composite(visit)  # the visitor stands behind the pet
            picture.alpha_composite(layer)

        self._passing(picture, road, share, t, lay)
        end = None
        if company.SIP.search(self.said) and "drink" not in acts:
            end = company.trunk_end(layer)
        level = ground - _DEEP * into
        if behind is not None:  # the feet and a hanging trunk's end are under the pond
            company.wade(picture, behind, layer, level, t)
            if end is not None and end[1] < level - 30:  # held up: it draws nothing now
                end = None
        if end is not None:
            company.sip(picture, end, level + 4 if behind is not None else ground,
                        self._water(share, heard, company.SIP), t)
        if fire:  # under where the water from the nozzle comes down, so it lands on it
            self._fire(picture, company.hose_end(layer), end_x, ground, tall, share, heard)
        tip = None
        if water > 0:
            tip = company.hose_end(layer) if self.person else company.trunk_tip(layer)
        if tip is not None:
            company.spray(picture, tip, water, t, forward=self.person)
        self._boxed(x, ground, walker.width * tall / walker.height, tall)
        if (_BALL.search(self.said) and not _SOUGHT.search(self.said)
                and self._ball_prop() is None
                and self._mouthed is None):  # the ball of the place, or the one it carries, is
            # there: no second one
            wide = walker.width * tall / walker.height
            _roll_ball(picture, x - 0.5 * wide - 0.3 * tall, ground, round(0.2 * tall),
                       smooth(0.0, 0.55, share))
        raining = self.setting.rain if self.setting is not None else _RAINS.search(self.said)
        if raining and self.name not in _INDOORS:
            draw_effect(ImageDraw.Draw(picture), "rain", t, picture.size, 1.0)
        if sounded > 0.05:
            self._caption(picture, layer, sounded, t)
        if self.role != told_story.INTRO:  # a slow push in, so a still place is not frozen
            picture = self._pushed_in(picture, x, ground, share)
        if self.facing_right:  # the whole world runs the other way round
            picture = picture.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            self.box = (W - self.box[2], self.box[1], W - self.box[0], self.box[3])
        return _dipped(
            picture.convert("RGB"), ms, self.duration_ms,
            opening=self.role != told_story.INTRO, closing=self.role != told_story.SUNSET,
        )

    def _hold_up(self, picture: Image.Image, layer: Image.Image) -> None:
        """The thing in the way: taken up at the trunk's end, carried hanging from it, and laid
        down aside."""

        art, left, top, far, aside = self._carried  # type: ignore[misc]
        tip = company.trunk_tip(layer)
        grip = round(0.82 * art.width)  # the thick end is the one the trunk holds
        home = (left + grip, top + art.height // 2)
        laid = (home[0] + far, home[1] + round(_LAID_NEARER * H))
        if tip is None:
            picture.alpha_composite(art, (round(left + far * aside), top))
            return
        held = (tip[0], tip[1] + 8)
        up = smooth(0.02, 0.16, aside)
        down = smooth(0.8, 0.98, aside)
        x = home[0] + (held[0] - home[0]) * up
        y = home[1] + (held[1] - home[1]) * up - 0.06 * H * math.sin(math.pi * up)
        x += (laid[0] - held[0]) * down
        y += (laid[1] - held[1]) * down - 0.06 * H * math.sin(math.pi * down)
        # Held by a trunk it hangs down in front of the tusks, its thin end low.
        hangs = 60.0 if current_subject() in rig_motion.TRUNK_SUBJECTS else 8.0
        angle = hangs * up * (1 - down) + 3.0 * math.sin(6.0 * aside) * up * (1 - down)
        # Held up it is drawn smaller, so its free end does not reach over the scene behind it.
        code = current_subject() in rig_motion.TRUNK_SUBJECTS
        # A trunk's thing stays the very sprite lying on the way: as thick, as solid.
        shrink = 1.0 if code else 1.0 - _HELD_SHRINK * up * (1 - down)
        if shrink < 0.999:
            art = art.resize((max(2, round(art.width * shrink)), max(2, round(art.height * shrink))),
                             Image.Resampling.LANCZOS)
            grip = round(0.82 * art.width)
        span = 2 * art.width
        board = Image.new("RGBA", (2 * span, 2 * span))
        board.paste(art, (span - grip, span - art.height // 2))
        board = board.rotate(angle, Image.Resampling.BICUBIC, center=(span, span))
        if code:
            # Kept whole inside the picture: the held thing is moved in from an edge.
            seen = board.getbbox()
            if seen is not None:
                x = min(max(x, span - seen[0] + 4), W - 4 - (seen[2] - span))
                y = min(max(y, span - seen[1] + 4), H - 4 - (seen[3] - span))
        if code and up > 0.05 and down < 0.95:
            # Held, it hangs behind the trunk's end, so the end is seen wrapped round it.
            under = Image.new("RGBA", layer.size)
            under.alpha_composite(board, (round(x) - span, round(y) - span))
            under.alpha_composite(layer)
            layer.paste(under)
            return
        layer.alpha_composite(board, (round(x) - span, round(y) - span))

    def _job_things(
        self, picture: Image.Image, end_x: float, ground: float, tall: float, had: list[str],
    ) -> None:
        """The things of the job its words tell of here (a pot on the stove, the vegetables,
        the pupils of a class), standing on the ground ahead of where the walker stops."""

        for number, name in enumerate(job_things(self.name, self.said, had)):
            high = max(8, round(_JOB_TALL[name] * tall))
            art = prop_picture(name, high) if name in ("vegetables", "pupils") else job_prop(
                name, high)
            if art is None:  # no library picture: reported missing, not drawn
                continue
            middle = end_x - (_JOB_AHEAD + _JOB_APART * number) * tall
            middle = min(max(middle, 0.5 * art.width + 8), W - 0.5 * art.width - 8)
            picture.alpha_composite(art, (round(middle - art.width / 2), round(ground - high)))

    def _fire(
        self, picture: Image.Image, nozzle: tuple[int, int] | None, end_x: float, ground: float,
        tall: float, share: float, heard: list[tuple[str, float, float]] | None,
    ) -> None:
        """The fire a person puts out: burning where the water from the nozzle comes down, and
        dying down as the water falls on it."""

        left = fire_left(share, _spans(self.said, heard))
        high = round(_FIRE_TALL * tall * left)
        if high < 6:
            return
        art = job_prop("fire", max(8, round(_FIRE_TALL * tall)))
        if art is None:  # no library picture of the fire: reported missing, not drawn
            return
        flicker = 1 + 0.06 * math.sin(2 * math.pi * 3.1 * share * self.duration_ms / 1000)
        art = art.resize((art.width, max(6, round(high * flicker))), Image.Resampling.LANCZOS)
        if nozzle is not None:
            middle = water_lands_x(nozzle, ground)
        else:
            width = self.traveller.width * tall / self.traveller.height
            middle = end_x - 0.5 * width - _SPRAY_REACH
        middle = max(middle, 0.5 * art.width + 8)
        picture.alpha_composite(art, (round(middle - art.width / 2), round(ground - art.height)))

    def _helped(
        self, layer: Image.Image, end_x: float, ground: float, tall: float, t: float,
        share: float, fire: bool,
    ) -> None:
        """Who the job is for: a patient waiting ahead and facing the walker, or the people a
        fire is put out for, come to watch from behind it."""

        if has_patient(self.name, self.said) or self._patient is not None:
            child = self._patient or self._figure("lost_child")
            if child is not None:
                company.stand_child(layer, child, end_x - 0.55 * tall, ground, tall, 0.0, t,
                                    turned=True,
                                    steps=None if self._patient else self.steps.get("lost_child"))
        if not (fire and _HELPS.search(self.said)):
            return
        come = smooth(0.1, 0.4, share)
        for number, code in enumerate(_ONLOOKERS):
            still = self._figure(code)
            if still is None:
                continue
            at = end_x + (_ONLOOKERS_BEHIND + _APART * number) * tall
            at += (1 - come) * (W + 0.6 * tall - at)  # from wholly off the picture
            company.stand_child(layer, still, at, ground, tall, 4 * come * (1 - come), t, 0.92,
                                steps=self.steps.get(code))

    def _figure(self, code: str) -> Image.Image | None:
        return self.stills.get(code) or company.figure(code)

    def _others(
        self, layer: Image.Image, x: float, ground: float, tall: float, moving: float, t: float,
        share: float, shift: float,
    ) -> None:
        """The other people the words speak of walk in and stand facing the walker; one it
        takes along walks ahead of it, the same way."""

        come = smooth(0.05, 0.35, share)
        first = _BY_OTHERS + (0.9 if company.CHILD.search(self.said) else 0.0)
        led = company.led_along(self.said, self.others)
        standing = [code for code in self.others if code != led]
        along = self.stills.get(led) or company.figure(led) if led else None
        if led and along is not None:
            company.stand_child(
                layer, along, x - _LED_AHEAD * tall, ground, tall, moving, t, 0.92,
                steps=self.steps[led],
            )
        for place, code in enumerate(standing):
            still = self.stills.get(code) or company.figure(code)
            if still is None:
                continue
            at = self._stops_at_x() - (first + _APART * place) * tall - shift
            at -= (1 - come) * (at + 0.6 * tall)  # from wholly off the picture
            company.stand_child(
                layer, still, at, ground, tall, 4 * come * (1 - come), t, 0.92,
                turned=True, steps=self.steps[code],
            )

    def _child(
        self, layer: Image.Image, x: float, ground: float, tall: float, moving: float, t: float,
        share: float, shift: float, heard: list[tuple[str, float, float]] | None,
    ) -> None:
        """A child the words tell of: led along ahead of the walker, or waiting where it
        stops. ``shift`` is how far the view still has to go."""

        embraced = self.person and _embraces(self.said)
        if not (company.CHILD.search(self.said) or embraced):
            return
        child = self._figure("lost_child")
        if child is None:
            return
        led = company.LED.search(self.said)
        mother = self._figure("mother") if embraced or _MOTHER.search(self.said) else None
        if led:
            at = x - _HAND * tall
        elif self._approaches():  # it stands where the walker ends up, not where it first stops
            at = self._stops_at_x() - _BY_THE_CHILD * tall - shift
        else:
            at = self._stops_at_x() - 0.62 * tall - shift
        if led:
            hers = self._stops_at_x() - _MOTHERS * tall - shift
        else:
            hers = at - (_EMBRACE if embraced else 0.3) * tall
        walking = moving if led else 0.0
        holding = bool(led)  # hand in hand with the walker until the child runs to its mother
        turned = not led  # waiting, it looks at the one who comes to it
        if mother is not None:
            stepping = 0.0
            if led or embraced:  # she comes from the side as she is told of
                told = self._mother_sets_out(heard)
                come = smooth(told, told + 0.26, share)
                hers -= (1 - come) * (hers + 0.6 * tall)  # from wholly off the picture
                stepping = 4 * come * (1 - come)
                arrived = told + 0.26
                if led:  # and the child goes to her
                    over = smooth(told + 0.24, told + 0.46, share)
                    walking = max(walking, 4 * over * (1 - over))
                    holding = over < 0.01
                    at += (hers + _EMBRACE * tall - at) * over
                    arrived = told + 0.46
                turned = turned and come < 0.5
                if embraced and company.hug() is not None:
                    low = smooth(arrived - 0.12, arrived + 0.08, share)  # she kneels to the child
                    met = smooth(arrived + 0.06, arrived + 0.068, share)  # a quick swap, no ghosts
                    if met > 0:
                        self._embrace(layer, child, mother, at, hers, ground, tall, t, low, met)
                        return
                    mother, down = _lowered(mother, low)
                else:
                    down = 1.0
            else:
                down = 1.0
            company.stand_child(
                layer, mother, hers, ground, tall, stepping, t, 0.92 * down,
                steps=self.steps["mother"],
            )
        company.stand_child(
            layer, child, at, ground, tall, walking, t,
            crying=not led and not embraced and "khóc" in self.said,
            turned=turned,
            steps=self.steps["lost_child"],
        )
        if holding:
            self._hands(layer, at, x, ground, tall)

    def _hands(self, layer: Image.Image, child_x: float, x: float, ground: float, tall: float) -> None:
        """The child's arm reaching back to the walker's hand: they hold hands as they go."""

        skin, line = (236, 184, 156, 255), (150, 92, 72, 255)
        wide = max(3, round(tall * 0.014))
        start = (child_x + 0.05 * tall, ground - 0.27 * tall)  # the child's hand, low at its side
        end = (x - 0.075 * tall, ground - 0.35 * tall)  # the walker's hand
        draw = ImageDraw.Draw(layer)
        draw.line([start, end], fill=line, width=wide + 2)
        draw.line([start, end], fill=skin, width=wide)
        radius = wide * 0.9
        draw.ellipse((end[0] - radius, end[1] - radius, end[0] + radius, end[1] + radius),
                     fill=skin, outline=line, width=1)

    def _embrace(
        self, layer: Image.Image, child: Image.Image, mother: Image.Image, at: float,
        hers: float, ground: float, tall: float, t: float, low: float, met: float,
    ) -> None:
        """The two standing apart turn into the one drawing of them, over a short while."""

        together = company.hug()
        assert together is not None
        hugging = Image.new("RGBA", layer.size)
        company.stand_child(
            hugging, together, hers + _HUG_MIDDLE * tall, ground, tall, 0.0, t, company.HUG_TALL,
        )
        apart = Image.new("RGBA", layer.size)
        if met < 1:
            bent, down = _lowered(mother, low)
            company.stand_child(apart, bent, hers, ground, tall, 0.0, t, 0.92 * down)
            company.stand_child(apart, child, at, ground, tall, 0.0, t)
        both = Image.blend(apart.convert("RGBa"), hugging.convert("RGBa"), met)
        layer.alpha_composite(both.convert("RGBA"))

    def _mother_sets_out(self, heard: list[tuple[str, float, float]] | None) -> float:
        told = next((first for sentence, first, _last in _spans(self.said, heard)
                     if _MOTHER.search(sentence) or _embraces(sentence)), 0.0)
        return min(told, _MOTHER_BY)  # early enough to meet before the scene ends

    def _pushed_in(
        self, picture: Image.Image, x: float, ground: float, share: float,
    ) -> Image.Image:
        # A plate with a house on it is already close: it moves in only a little.
        push = _PUSH * (0.4 if self.name == "front_gate" else 1.0)
        zoom = 1 + push * smooth(0.0, 1.0, share)
        left = min(max(x, 0.0), float(W)) * (1 - 1 / zoom)
        top = ground * (1 - 1 / zoom)
        wide, high = picture.size
        near = picture.resize(
            picture.size, Image.Resampling.BICUBIC,
            box=(left, top, left + wide / zoom, top + high / zoom),
        )
        x0, y0, x1, y1 = self.box
        self.box = (
            round((x0 - left) * zoom), round((y0 - top) * zoom),
            round((x1 - left) * zoom), round((y1 - top) * zoom),
        )
        return near

    def _bone_left(self) -> tuple[float, float] | None:
        """Where this scene's bone lies on the screen (left edge, width), or ``None``."""

        if self.person or self.setting is None:
            return None
        for prop in self.setting.things:
            if prop.name in _FETCHED and shows_prop(self.name, prop.name):
                sx = W / self.setting.size[0]
                left = prop.corner[0] * sx
                wide = prop.picture.width * sx
                left = W - left - wide if self.facing_right else left
                return self._ahead(prop.name, left, wide), wide
        return None

    def _fetch_end(self) -> float | None:
        """Where a pet stops to take up the bone it is told of: its nose at the bone."""

        found = self._bone_left()
        if found is None or not _FOUND_BONE.search(self.said) or _CARRIES.search(self.said):
            return None
        wide = self.traveller.width * self._walker_height() / self.traveller.height
        return min(max(found[0] + found[1] + 0.42 * wide, 0.6 * wide), W - 0.6 * wide)

    def _carry(self, share: float, heard: list[tuple[str, float, float]] | None) -> float:
        """How far the bone is in the pet's mouth: all the scene when it is told to carry it,
        from the second sentence when it has just found it, else not at all."""

        if _CARRIES.search(self.said):
            return 1.0
        if _FOUND_BONE.search(self.said):
            at = self._pickup_at(heard)
            return smooth(at + 0.06, at + 0.2, share)
        return 0.0

    def _pickup_at(self, heard: list[tuple[str, float, float]] | None) -> float:
        spans = _spans(self.said, heard)
        # Not before it has walked up to the bone: the walk takes the first half of the scene.
        return max(spans[1][1] if len(spans) > 1 else 0.7, _PICKUP_FROM)

    def _pickup_dip(self, share: float, heard: list[tuple[str, float, float]] | None) -> float:
        """1 while the pet bends its head down to take the bone up: the bone is lifted with it."""

        if _CARRIES.search(self.said) or not _FOUND_BONE.search(self.said):
            return 0.0
        at = self._pickup_at(heard)
        return smooth(at - 0.01, at + 0.03, share) * (1 - smooth(at + 0.12, at + 0.2, share))

    def _pet_acts(
        self, layer: Image.Image, seconds: float, tall: float, barks: bool, wag: float,
        *, still: bool = False, sniff: float = 0.0, calling: float = 0.0,
    ) -> None:
        """What a drawn pet does that its sheets do not draw: the tail wags while the words tell
        of it, and the whole pet hops with each bark. Done on the layer, from the pet's own
        drawing."""

        rigged = current_subject() in rig_motion.PET_RIG_SUBJECTS  # its rig wags and sniffs
        if wag > 0.02 and self._turn < 0.3 and self._away < 0.3 and not rigged:
            _wag_tail(layer, wag * math.sin(2 * math.pi * 2.6 * seconds), False)
        if still and self._turn < 0.3 and self._away < 0.3 and not barks and not rigged:
            # Standing, it never freezes: it breathes, and nods its nose to the ground while it
            # sniffs (turned on the layer about the middle of its feet).
            box = layer.getchannel("A").point(lambda v: 255 if v > 90 else 0).getbbox()
            if box is not None:
                swing = (1.4 + 2.6 * sniff) * math.sin(2 * math.pi * 0.8 * seconds)
                layer.paste(layer.rotate(  # drawn facing left: the world is flipped at the end
                    swing + 0.8 * sniff, resample=Image.Resampling.BICUBIC,
                    center=((box[0] + box[2]) / 2, box[3])))
        if (barks and self._turn > 0.5) or calling > 0.5:
            lift = round(0.045 * tall * max(0.0, math.sin(2 * math.pi * 2.4 * seconds)))
            if lift:
                moved = Image.new("RGBA", layer.size, (0, 0, 0, 0))
                moved.alpha_composite(layer, (0, 0), (0, lift))
                layer.paste(moved)

    def _to_mouth(self, layer: Image.Image) -> None:
        """The bone between the pet's teeth: it follows the head, so it is drawn on the layer,
        and between where it lay and the mouth while it is being taken up."""

        art, left, top, carry = self._mouthed  # type: ignore[misc]
        box = layer.getchannel("A").point(lambda v: 255 if v > 90 else 0).getbbox()
        if box is None:
            return
        if self._away > 0.3:  # it has looked away: the bone lies by its feet
            layer.alpha_composite(art, (max(box[0] - art.width // 2, 0), max(box[3] - art.height, 0)))
            return
        wide, high = box[2] - box[0], box[3] - box[1]
        # Facing us (a narrow drawing, not the cross-fade of two views) it holds it across.
        front = smooth(0.4, 0.9, getattr(self, "_turn", 0.0)) * min(
            max((1.3 - wide / max(high, 1)) / 0.4, 0.0), 1.0)
        size = max(art.width, round((0.3 + front * (0.48 * high / max(wide, 1) - 0.3)) * wide))
        # A round toy (a ball) is no bone: smaller than the head, and held out in front of the
        # muzzle, not laid over the face.  The cap holds only when the head is small beside it.
        roundish = art.height > 0.7 * art.width
        if roundish:
            size = min(size, max(8, round(0.3 * wide)))
        bone = art.resize((size, round(art.height * size / art.width)), Image.Resampling.LANCZOS)
        side = box[0] - (1.0 if roundish else 0.4) * size  # a ball clear of the teeth
        mouth = (side + front * (box[0] + wide / 2 - size / 2 - side),
                 box[1] + (0.46 if roundish else 0.40) * high - bone.height / 2)
        rise = math.sin(math.pi * carry) * 0.06 * high
        at = (round(left + (mouth[0] - left) * carry), round(top + (mouth[1] - top) * carry - rise))
        laid = getattr(self, "_laid", 0.0)
        if laid > 0.0:  # put down: from its mouth to the floor ahead of its nose
            lying = (box[0] - 0.9 * bone.width, box[3] - bone.height)
            at = (round(at[0] + (lying[0] - at[0]) * laid),
                  round(at[1] + (lying[1] - at[1]) * laid - 0.05 * high * math.sin(math.pi * laid)))
        layer.alpha_composite(bone, (max(at[0], 0), max(at[1], 0)))

    def _ambles(self) -> bool:
        move = self.move or _USUAL_MOVE[self.role]
        return (move == "stay" and not self.person and self.name in _WAYS
                and self.role == told_story.HELLO)

    def _stops_at_x(self) -> float:
        return self._way(1.0, max(self.duration_ms, 1.0))[0]

    def _water(
        self, share: float, heard: list[tuple[str, float, float]] | None,
        told: re.Pattern[str] = company.SPRAY,
    ) -> float:
        """How full the water at the trunk is, while the words tell of it."""

        for sentence, first, last in _spans(self.said, heard):
            found = told.search(sentence)
            if found:  # from its own word: "hút nước ... rồi phun" draws the water up first
                at = first + (last - first) * found.start() / max(len(sentence), 1)
                return smooth(at, at + 0.12, share) * (
                    1 - smooth(last + 0.1, last + 0.18, share))
        return 0.0

    def _aside(
        self, name: str, share: float, heard: list[tuple[str, float, float]] | None,
    ) -> float:
        """How far a thing in the way has been moved off it, from the words that move it."""

        if name not in _MOVABLE:
            return 0.0
        for sentence, first, last in _spans(self.said, heard):
            found = _MOVED.search(sentence)
            if found:
                at = first + (last - first) * found.start() / max(len(sentence), 1)
                # A trunk takes its time: it grips, lifts, carries and lays the thing down.
                takes = 0.5 if current_subject() in rig_motion.TRUNK_SUBJECTS else 0.22
                return smooth(at, at + takes, share)
        return 0.0

    def _into(self, share: float, heard: list[tuple[str, float, float]] | None) -> float:
        """How far into the pond the walker is: all the way, unless it is first told of on
        the bank; then it steps in as the words of the drawing up begin."""

        on_bank = False
        for sentence, first, _last in _spans(self.said, heard):
            if company.SIP.search(sentence):
                return smooth(first - 0.09, first + 0.02, share) if on_bank else 1.0
            on_bank = on_bank or bool(_BANK.search(sentence))
        return 1.0

    def _drinking(
        self, share: float, heard: list[tuple[str, float, float]] | None,
    ) -> float:
        """How far the elephant has its trunk in its mouth: from the words that put the water
        there to the end of their sentence."""

        if not _TRUNKED.search(self.said):
            return 0.0
        for sentence, first, last in _spans(self.said, heard):
            found = _TO_MOUTH.search(sentence)
            if found:  # after whatever the sentence does first, such as drawing the water up
                at = first + (last - first) * found.start() / len(sentence)
                return smooth(at - 0.02, at + 0.02, share) * (
                    1 - smooth(last + 0.08, last + 0.12, share))
        return 0.0

    def _heard(self, opening: float, length: float) -> list[tuple[str, float, float]] | None:
        """Each heard clause and the shares of the walking time it starts and ends at."""

        if not self.heard:
            return None
        return [
            (text, (start - opening) / length, (end - opening) / length)
            for text, start, end in self.heard
        ]

    def _turns(self, heard: list[tuple[str, float, float]] | None) -> float:
        """When the light goes green: as the words that cross begin."""

        return next((first for sentence, first, _last in _spans(self.said, heard)
                     if _GO.search(sentence) and not _RED.search(sentence)), 0.5)

    def _goal_stop(self) -> tuple[float, float] | None:
        """Where a pet told to go to a prop starts and stops: it comes in from the far side and
        halts with its nose by the prop, so the ground it covers is the ground the words say."""

        if self.person or self.setting is None or current_subject() not in DRAWN_WALK_SUBJECTS:
            return None
        goal = self.setting.stage.goal or (
            "red_ball" if self._ball_prop() is not None and not _SOUGHT.search(self.said) else None)
        scenery = False
        if not goal:  # a thing of the place that the words name ("quanh bụi hoa")
            goal = next((prop.name for prop in self.setting.things
                         if prop.name in _BIG_SCENERY and not prop.carried
                         and props_said(prop.name, self.said)), None)
            scenery = goal is not None
        for prop in self.setting.things:
            if not goal or prop.name != goal or prop.name in _FETCHED or prop.carried:
                continue
            if not shows_prop(self.name, prop.name):
                continue
            sx = W / self.setting.size[0]
            left = prop.corner[0] * sx
            wide = prop.picture.width * sx
            if self.facing_right:
                left = W - left - wide
            left = self._ahead(prop.name, left, wide)
            own = self.traveller.width * self._walker_height() / self.traveller.height
            # A bush is not walked into: the pet halts clear of its edge, its nose short of it.
            stop = left + wide + (0.62 if scenery else 0.42) * own
            if stop > X_TRAVELLER + (320.0 if scenery else 160.0) or stop < 0.6 * own:
                return None  # the prop is not ahead of it, or too far in the corner
            return min(stop + 440.0, W + 0.3 * own), stop
        return None

    def _named_from(self, name: str, heard: list[tuple[str, float, float]] | None) -> float | None:
        """The share of the scene at which the words first name the prop ``name``, or ``None``
        when they never do (the prop is then there the whole scene, as the script put it)."""

        return next((first for sentence, first, _last in _spans(self.said, heard)
                     if props_said(name, sentence)), None)

    def _ahead(self, name: str, left: float, wide: float) -> int:
        """Where a thing a pet goes to lies: always ahead of it. The pet faces left as drawn, so
        what the place put on the right (behind it) is laid on the left side instead."""

        if not self.person and name in _AHEAD_PROPS and left + wide / 2 > W / 2:
            left = W - left - wide
        return round(left)

    def _ball_hidden_by(self, prop: Any, share: float) -> bool:
        return prop is not None and share < 0.7

    def _ball_under(
        self, pile: Image.Image, left: int, ground: float, tall: float, share: float,
    ) -> tuple[Image.Image, tuple[int, int]] | None:
        """The ball the leaves come down on: seen first, then covered as the pile settles."""

        seen = 1.0 - smooth(0.15, 0.55, share)
        if seen <= 0.02:
            return None
        ball = prop_picture("red_ball", max(10, round(0.22 * tall)))
        if ball is None:
            return None
        ball = ball.copy()
        ball.putalpha(ball.getchannel("A").point(lambda v: round(v * seen)))
        return ball, (left + max(0, (pile.width - ball.width) // 2), round(ground - ball.height))

    def _ball_prop(self) -> Any | None:
        """The toy ball this scene's place shows lying on the ground, if any."""

        if self.person or self.setting is None or current_subject() not in DRAWN_WALK_SUBJECTS:
            return None
        return next((prop for prop in self.setting.things
                     if prop.name == "red_ball" and not prop.carried), None)

    def _ball_walk(self) -> tuple[float, float] | None:
        """Where a pet walks to the ball it is told of (``start``, ``stop``), or stands by it
        (both the same) in the scene after, when the words no longer name it."""

        stop = self._goal_stop() if self._ball_prop() is not None else None
        if stop is None or self.setting.stage.goal or self.role == told_story.INTRO:  # type: ignore[union-attr]
            return None
        return stop if _BALL.search(self.said) else (stop[1], stop[1])

    def _brings_toy(self) -> bool:
        """A pet that comes into a room with its toy in its mouth."""

        return (not self.person and self.name in _INDOORS and self.setting is not None
                and current_subject() in DRAWN_WALK_SUBJECTS
                and any(prop.carried and prop.name not in _FETCHED for prop in self.setting.things))

    def _visitor_scene(self) -> bool:
        return (not self.person and current_subject() == "dog" and self.setting is not None
                and bool(_VISITOR.search(self.said)))

    def _sounded(self, share: float, heard: list[tuple[str, float, float]] | None) -> float:
        """1 while the pet is told to make its sound (its caption is up), easing in and out;
        with a visitor it is the second half of the words, once the visitor has come."""

        best = 0.0
        for sentence, first, last in _spans(self.said, heard):
            if not _SOUNDS.search(sentence):
                continue
            if _VISITOR.search(sentence):
                first = first + 0.5 * (last - first)
            heard_now = smooth(first, first + 0.03, share) * (1 - smooth(last - 0.03, last, share))
            best = max(best, heard_now)
        return best

    def _caption(
        self, picture: Image.Image, layer: Image.Image, sounded: float, seconds: float,
    ) -> None:
        """The sound it makes ("meo meo", "gâu gâu") on a crayon tag above its head, as the labels
        of the scenes are, since the drawings have no open mouth for it."""

        word = _PET_SOUND.get(current_subject())
        if word is None or sounded < 0.05 or self.person:
            return
        box = layer.getchannel("A").point(lambda v: 255 if v > 90 else 0).getbbox()
        if box is None:
            return
        unit = max(1.0, H / 240)
        font = _tag_font(max(16, round(0.046 * H)))
        # The ink's box from the pen's own corner (the default anchor): the word is drawn from
        # that corner too, so the tag is as high as the word and the word sits inside it.
        left, top, right, bottom = font.getbbox(word)
        pad = round(1.6 * unit)
        size = (right - left + 8 * pad, bottom - top + 4 * pad)
        paper, shape = label_crayon.tag(word, size, unit)
        ink = ImageDraw.Draw(paper)
        ink.text((4 * pad - left, 2 * pad - top), word, font=font, fill=label_crayon.CRAYON)
        tag = paper.convert("RGBA")
        tag.putalpha(shape)
        if self.facing_right:  # the world is turned over at the end: so the tag is turned first
            tag = tag.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        grow = 0.9 + 0.1 * math.sin(2 * math.pi * 3.0 * seconds)
        tag = tag.resize((max(2, round(tag.width * grow)), max(2, round(tag.height * grow))),
                         Image.Resampling.LANCZOS)
        tag = _faded(tag, min(1.0, sounded))
        head = box[0] + 0.12 * (box[2] - box[0])  # drawn facing left: the head is on the left
        x = min(max(round(head - tag.width / 2), 4), W - tag.width - 4)
        y = max(round(box[1] - tag.height - 0.02 * H - 0.012 * H * math.sin(
            2 * math.pi * 3.0 * seconds)), 4)
        picture.alpha_composite(tag, (x, y))

    def _visitor(
        self, layer: Image.Image, end_x: float, ground: float, tall: float, share: float,
        t: float, heard: list[tuple[str, float, float]] | None,
    ) -> None:
        """The person the words tell the dog will bark at: a library figure that walks in from
        the side the dog faces and stops before it."""

        if not self._visitor_scene():
            return
        span = next(((first, last) for sentence, first, last in _spans(self.said, heard)
                     if _VISITOR.search(sentence)), None)
        still = company.figure("father")
        if span is None or still is None:
            return
        come = smooth(span[0], span[0] + 0.55 * (span[1] - span[0]), share)
        if come <= 0.0:
            return
        high = min(_VISITOR_TALL * tall, 0.72 * H)
        wide = still.width * high / still.height
        own = self.traveller.width * tall / self.traveller.height
        stand = max(end_x - 0.5 * own - 0.12 * tall - 0.5 * wide, 0.5 * wide + 10)
        at = stand - (1 - come) * (stand + 0.6 * wide)  # from wholly off the picture
        company.stand_child(layer, still, at, ground, tall, 4 * come * (1 - come), t,
                            high / tall, turned=True)

    def _clear_of_scenery(self, x: float) -> float:
        """``x``, or the nearest place to its right where an animal does not reach into the big
        thing its plate paints on the left (the garden shed): its raised trunk and head stand
        clear of it, never over it."""

        edge = _PLATE_LEFT_EDGE.get(self.name)
        if edge is None or self.person:
            return x
        wide = self.traveller.width * self._walker_height() / self.traveller.height
        return max(x, edge * W + 0.58 * wide)

    def _way(
        self, share: float, length: float, heard: list[tuple[str, float, float]] | None = None,
    ) -> tuple[float, float, float]:
        """Where it stands, how far it has walked in this scene, how full its step is."""

        move = self.move or _USUAL_MOVE[self.role]
        if self.role == told_story.INTRO:  # it has just stepped off the paper, in the middle
            start, end = X_TRAVELLER, X_TRAVELLER - 330.0
        elif move == "enter":
            start, end = W + 0.6 * self.traveller.width, X_TRAVELLER + 60.0
        elif move == "cross":
            start, end = X_TRAVELLER + 330.0, X_TRAVELLER - 290.0
            if (self.name == "front_gate" and not self.person
                    and current_subject() in DRAWN_WALK_SUBJECTS):
                # Only a short walk to the gate's opening: no long way over the pots at its sides.
                start, end = X_TRAVELLER + 0.16 * W, X_TRAVELLER
            elif (self.name == "living_room" and not self.person
                    and current_subject() in DRAWN_WALK_SUBJECTS):
                # A pet crossing the living room comes to the middle of the rug and stays there.
                start, end = X_TRAVELLER + 330.0, X_TRAVELLER + 16.0
        elif move == "go_to":
            # A person stops to the side of what stands in the middle of the place.
            aside = 110.0 if self.person else -40.0
            start, end = X_TRAVELLER + 390.0, X_TRAVELLER + aside
            goal_way = self._goal_stop()
            if goal_way is not None:  # a pet walks the ground to the prop the words go to
                start, end = goal_way
        elif (self.person and self.name == "crossing" and not self.ducking
              and current_subject() == "police_officer" and self.role != told_story.INTRO):
            # The officer walks up to its corner and stands there: it is not found standing.
            stand = _STOP_BY.get(self.name, X_TRAVELLER + _STAND_AT[self.role])
            start, end = stand + 330.0, stand
        elif company.LED.search(self.said) and company.CHILD.search(self.said):
            # "dắt bé về": it walks in with the child beside it, not found standing there.
            start, end = X_TRAVELLER + 420.0, X_TRAVELLER
        elif _STOPS_AT.search(self.said.lower()) and self.name in _STOP_BY:
            # It walks up to where the words say it stops.
            start, end = _STOP_BY[self.name] + 420.0, _STOP_BY[self.name]
        elif self._ball_walk() is not None:
            start, end = self._ball_walk()  # type: ignore[misc]
        elif self._fetch_end() is not None:
            # A pet that is told of its bone walks up to it, nose first, then takes it.
            start, end = X_TRAVELLER + 260.0, float(self._fetch_end())  # type: ignore[arg-type]
        elif self._ambles():
            # An animal does not stand still on its way: it ambles on while the place rolls by.
            start, end = X_TRAVELLER + 200.0, X_TRAVELLER - 200.0
            if current_subject() == "elephant" and self.name == "meadow":
                end = X_TRAVELLER - 70.0  # it halts clear of the tree at the meadow's edge
        else:  # it stands
            return self._clear_of_scenery(
                _STOP_BY.get(self.name, X_TRAVELLER + _STAND_AT[self.role])), 0.0, 0.0
        end = self._clear_of_scenery(_STOP_BY.get(self.name, end))
        if company.CHILD.search(self.said) and not company.LED.search(self.said):
            end = max(end, X_TRAVELLER + 130.0)  # room for the child it comes to
        if _meets_mother(self.said, self.person):  # room for the mother
            tall = self._walker_height()
            end = max(end, _MOTHER_ROOM * tall + 70.0)
        if self.others:  # room ahead of it for the people who come
            tall = self._walker_height()
            room = _BY_OTHERS + _APART * len(self.others) + 0.9 * bool(company.CHILD.search(self.said))
            end = max(end, room * tall + 40.0)
        if company.DUCKS.search(self.said):  # room ahead of it for the ducks to go across
            tall = self._walker_height()
            wide = self.traveller.width * tall / self.traveller.height
            end = max(end, _DUCK_ROOM + wide / 2)
        # A walk ends when the words stop it or give it something else to do.
        passing = move == "cross" and not _ACTS["nod"].search(self.said.lower())
        until = 0.92 if passing else _halt(self.said, heard)
        if self.role == told_story.INTRO:  # it walks on to the end of its first scene
            until = 0.92
        if (self.person and self.name == "crossing" and not self.ducking
                and current_subject() == "police_officer" and self.role != told_story.INTRO):
            until = min(until, 0.3)  # it is at its corner early, and then it stands and speaks
        if not self.person and current_subject() == "elephant":
            ears = next((first for sentence, first, _last in _spans(self.said, heard)
                         if _ACTS["ears"].search(sentence)), None)
            if ears is not None:  # it stops to swing its ears, it does not do it on the march
                until = min(until, max(ears - 0.03, 0.15))
                end = start + (end - start) * min(1.0, until / 0.7)  # a shorter walk, not a rush
        if self.person:  # nobody waves on the march: it stands still for it
            waves = next((first for sentence, first, _last in _spans(self.said, heard)
                          if _ACTS["wave"].search(sentence)), None)
            if waves is not None:
                until = min(until, max(waves - 0.03, 0.2))
        if _meets_mother(self.said, self.person):
            # It has brought the child: it stops as the mother comes, and watches them meet.
            until = min(until, self._mother_sets_out(heard) + 0.08)
        if move == "cross" and _TO_THE_DOOR.search(self.said.lower()):
            end, until = X_TRAVELLER, 0.7
        if self.calls:  # it has stopped by the time it calls
            until = min(until, max((self.calls[0][0] - (self.duration_ms - length)) / length, 0.2))
        if company.DUCKS.search(self.said):  # it is at the kerb before the ducks set off
            until = min(until, 0.25)
        if ((move == "go_to" or self._ball_walk() is not None) and not self.person
                and current_subject() in DRAWN_WALK_SUBJECTS):
            until = 0.92  # a pet goes up to what it is told of at its own pace, not in a rush
            if _SNIFFS.search(self.said):
                until = 0.45  # it is there in time to sniff about
        if self._fetch_end() is not None:  # it has walked up to the bone before it bends to it
            until = min(until, max(self._pickup_at(heard) - 0.04, 0.2))
        if self._brings_toy() or self._visitor_scene():
            until = min(until, 0.5)  # in the room, at the gate: it stops, then lays it down / barks
        go = 0.0
        if self.name == "crossing" and _RED.search(self.said):  # nobody steps out on red
            go = self._turns(heard) if self._green_world is not None else 1.0
            until = 0.95
        gone, moving = _walk_progress(share, go, until, length)
        x, walked = start + (end - start) * gone, (start - end) * gone
        if self._approaches():  # it stops short, looks round, then walks up
            tall = self._walker_height()
            more = _LAST_STEPS * tall
            start, end = W + 0.3 * self.traveller.width, end - 100.0 + more
            taken = self._approached(share, heard)
            x = start + (end - start) * gone - more * taken
            walked = (start - end) * gone + more * taken
            moving = max(moving, min(1.0, 6 * taken * (1 - taken)))
        return x, walked, moving


def _walk_progress(share: float, start: float, end: float, length: float) -> tuple[float, float]:
    """Integrated distance and pace for a walk with short acceleration and braking ramps."""
    span = end - start
    if span <= 0:
        return 0.0, 0.0
    elapsed = min(max(share - start, 0.0), span)
    ramp = min(350.0 / length, span / 3)
    if elapsed < ramp:
        pace = elapsed / ramp
        return 0.5 * elapsed * pace / (span - ramp), pace
    remaining = span - elapsed
    if remaining < ramp:
        pace = remaining / ramp
        return 1 - 0.5 * remaining * pace / (span - ramp), pace
    return (elapsed - 0.5 * ramp) / (span - ramp), 1.0


def _stopped_car(
    picture: Image.Image, ground: float, share: float, halt: float, officer: float,
) -> None:
    """A car from the library that drives up the road and stops before the crossing as the
    hand goes up; a missing picture is noted for the library, never drawn by code."""

    library = PictureLibrary(subject=current_subject())
    sprite = library.prop("car")
    if sprite is None:
        library.note_missing("prop.car")
        return
    tall = round(0.85 * officer)  # a car stands about as high as a person, and is much longer
    come = smooth(max(halt - 0.3, 0.0), halt, share)
    x = round(W + 40 - (W + 40 - 0.5 * W) * come)
    art = _rolling_car(sprite, tall, W + 40 - x)
    picture.alpha_composite(art, (x, round(ground - 0.1 * H - tall)))


# The wheels of the library's car (prop.car.png, 2688 x 1496): centres and radius in its pixels.
_CAR_WHEELS: Final = ((744.0, 1128.0), (1945.0, 1128.0))
_CAR_WHEEL_R: Final = 184.0


def _rolling_car(sprite: Image.Image, tall: int, rolled: float) -> Image.Image:
    """The car resized to ``tall``, its two wheels cut out as discs and turned by the road
    ``rolled`` (in picture pixels) it has covered, with a small bounce of the body."""

    k = tall / sprite.height
    art = sprite.resize((max(1, round(sprite.width * k)), tall), Image.Resampling.LANCZOS)
    radius = _CAR_WHEEL_R * k
    angle = math.degrees(rolled / max(radius, 1.0))  # moving left: wheels turn counter-clockwise
    for cx, cy in _CAR_WHEELS:
        cx, cy = cx * k, cy * k
        box = (round(cx - radius), round(cy - radius), round(cx + radius) + 1,
               round(cy + radius) + 1)
        disc = art.crop(box)
        size = disc.size
        mask = Image.new("L", size, 0)
        ImageDraw.Draw(mask).ellipse((1, 1, size[0] - 2, size[1] - 2), fill=255)
        marks = ImageDraw.Draw(disc)
        mid = (size[0] / 2, size[1] / 2)
        for spoke in range(5):  # the marks on the hub that show it turn
            a = math.radians(72 * spoke)
            marks.line(
                (mid[0] + 0.2 * radius * math.cos(a), mid[1] + 0.2 * radius * math.sin(a),
                 mid[0] + 0.56 * radius * math.cos(a), mid[1] + 0.56 * radius * math.sin(a)),
                fill=(70, 70, 74, 255), width=max(2, round(radius * 0.05)),
            )
        marks.ellipse((mid[0] + 0.78 * radius - 3, mid[1] - 3, mid[0] + 0.78 * radius + 3,
                       mid[1] + 3), fill=(235, 235, 225, 255))  # a pale mark on the tyre
        turned = disc.rotate(angle, Image.Resampling.BICUBIC)
        art.paste(turned, box[:2], mask.rotate(0))
    edge = art.getchannel("A").filter(ImageFilter.MinFilter(5))  # the sprite's white halo off
    art.putalpha(edge.filter(ImageFilter.GaussianBlur(0.8)))
    bounce = round(1.2 * math.sin(rolled / 40.0))
    if bounce:
        art = ImageChops.offset(art, 0, bounce)
    return art


def _pole_in_front(picture: Image.Image, before: Image.Image) -> None:
    """The traffic light's pole stands nearer than the road: where the painted pole is dark
    the plate as it was before the car is put back, so the car goes behind it."""

    wide, high = before.size
    band = before.crop((0, round(0.45 * high), round(0.3 * wide), round(0.85 * high)))
    grey = np.asarray(band.convert("L"), dtype=float)
    dark = grey < 96
    columns = np.flatnonzero(dark.mean(axis=0) > 0.55)
    if columns.size == 0:
        return
    left, right = max(columns[0] - 4, 0), columns[-1] + 5
    box = (left, round(0.3 * high), right, round(0.85 * high))
    old = before.crop(box)
    mask = old.convert("L").point(lambda v: 255 if v < 120 else 0)
    # The shaft is put back whole, its light middle too, or only its outline stands over the car.
    shaft = Image.new("L", old.size, 0)
    ImageDraw.Draw(shaft).rectangle((columns[0] + 2 - left, 0, columns[-1] - 2 - left, old.height), fill=255)
    picture.paste(old, box[:2], ImageChops.lighter(mask, shaft))


def _passing_car(
    picture: Image.Image, ground: float, seconds: float, officer: float, stand_x: float,
) -> None:
    """A library car that drives in from the left along the far lane and waits there, clear of
    the walker who stands to the right of it."""

    library = PictureLibrary(subject=current_subject())
    sprite = library.prop("car")
    if sprite is None:
        library.note_missing("prop.car")
        return
    tall = round(0.6 * officer)  # on the far lane: smaller and higher, clear of the walker
    wide = round(tall * sprite.width / sprite.height)
    stop = max(0.06 * W, stand_x - 0.5 * officer - wide - 0.25 * officer)
    start = -wide - 20.0
    come = smooth(0.0, 3.2, seconds)
    x = round(start + (stop - start) * (1 - (1 - come) ** 2))
    art = _rolling_car(sprite, tall, x - start)
    picture.alpha_composite(art.transpose(Image.Transpose.FLIP_LEFT_RIGHT),
                            (x, round(ground - 0.17 * H - tall)))


def _stirring(life: str, t: float) -> Image.Image:
    """Leaves falling from the trees, or birds going over: library sprites, moved by time."""

    layer = Image.new("RGBA", (W, H))
    tag = "falling_leaf" if life == "leaves" else "flying_bird"
    library = PictureLibrary(subject=current_subject())
    sprite = library.prop(tag)
    if sprite is None:
        library.note_missing(f"prop.{tag}")
        return layer
    if life == "leaves":
        small = sprite.resize((36, max(1, round(36 * sprite.height / sprite.width))))
        for i in range(9):
            fall = (t * (0.07 + 0.012 * (i % 3)) + i * 0.37) % 1.0
            x = (i * 157 + 90) % W + 46 * math.sin(2.1 * t + i)
            y = 40 + fall * 600
            turned = small.rotate(math.degrees(2.6 * t + i), Image.Resampling.BICUBIC, expand=True)
            layer.alpha_composite(turned, (round(x - turned.width / 2), round(y - turned.height / 2)))
        return layer
    small = sprite.resize((64, max(1, round(64 * sprite.height / sprite.width))))
    for i in range(3):
        x = (t * (58 + 9 * i) + i * 430) % (W + 160) - 80
        y = 70 + 46 * i + 10 * math.sin(1.7 * t + i)
        layer.alpha_composite(small, (round(x - small.width / 2), round(y - small.height / 2)))
    return layer


_WAYS: Final = frozenset({"meadow", "garden_path", "street", "crossing"})
_STREETS: Final = frozenset({"street", "crossing"})  # where a person keeps off the road
_PERSON_GROUND: Final = {"station": 582}
_BUILT_PLACES: Final = _STREETS | {
    "street_sunset", "station", "fire_station", "village_market",
}
_PAN_ZOOM: Final = 1.15  # room for the view to go along at a painted place
_LIFE: Final = {"park": "leaves", "station": "birds"}
_HAND: Final = 0.2  # of the walker's height: a led child walks this far ahead of it
_MOTHERS: Final = 1.05  # and the mother waits this far ahead of where it stops
_ON_FOOT: Final = re.compile(r"đi (tuần|dạo)|tản bộ", re.IGNORECASE)
_BY_OTHERS: Final = 0.7  # of the walker's height, to the first other person
_APART: Final = 0.55  # and between one of them and the next
_LED_AHEAD: Final = 0.62  # of the walker's height: hand in hand, a step ahead of it
_MOTHER_BY: Final = 0.34  # the latest share of the scene at which the mother sets out
_EMBRACE: Final = 0.26  # of the walker's height: how close to her the child comes
_HUG_MIDDLE: Final = 0.1  # and from where she stands to the middle of the drawing of both
_BENT: Final = 0.86  # of her standing height, as she bends down to the child
# The words of a mother and her child coming into each other's arms; waiting for her is not one.
_EMBRACES: Final = re.compile(
    r"mẹ (chạy |vội )?(đến |tới )?(đón|ôm)|(ôm|gặp) (lại |lấy |chầm )?mẹ", re.IGNORECASE)
_MOTHER_ROOM: Final = 1.3  # of the walker's height: the mother's place ahead of it
_COMES_UP: Final = re.compile(r"(đi|bước) (tới|đến|lại)(?! (cửa|bên))")
_LAST_STEPS: Final = 0.45  # of the walker's height: what is left to the child after it looks round
_BY_THE_CHILD: Final = 0.38  # and how far from the child it then stands
_MOTHER_DUCK: Final = 84.0  # how tall the biggest stands, its young half as tall
_DUCKS_GO: Final = 0.14  # the share of the scene at which the first one sets off: while the
# words of their crossing are still heard, not after them
_BIG: Final = 1.2  # the drawing is the thing to look at, so it stands large in the picture
# How tall a person stands, as shares of the frame, wherever its scene is: a street's door
# kept it at 0.4 there while a park let it fill 0.8, so it seemed to grow and shrink.
_PERSON_SHARE: Final = (0.5, 0.62)
# An animal on the countryside way, with a house far behind: never so small that the ducks
# crossing before it (``_MOTHER_DUCK`` tall) look as big as it is.
_ANIMAL_ON_WAY: Final = 0.45  # as tall as the same animal stands in a painted garden
_MOTHER: Final = re.compile(r"(đón|gặp) mẹ|mẹ (chạy |vội )?(đón|đến|ôm)", re.IGNORECASE)
_PUSH: Final = 0.08  # how far the view moves in over a scene
_REVEAL_MS: Final = 3_000.0  # the step off the paper, as the journey tells it
_VEIL: Final = 0.16
_DIP: Final = 0.45  # how pale a scene turns where it meets the next
_PALE: Final = (250, 246, 236, 255)
_TO_THE_DOOR: Final = re.compile(r"(tới|đến) (cửa|bên)")
_DIP_MS: Final = 200.0  # one place fades out and the next fades in
_LIFT_MS: Final = 200  # the trunk is up this long before the call is heard
_ONE_LIFT_MS: Final = 900.0  # a shorter gap between two lifts is not put down
_NO_HEAD_UP: Final = frozenset({"dog"})  # its head-up redraw is not the same dog
_SNIFFS: Final = re.compile(r"dí mũi|ngửi|đánh hơi|hít|sột soạt|thật khẽ", re.IGNORECASE)
# What a pet goes to: it lies ahead of the pet.
_AHEAD_PROPS: Final = frozenset({"red_ball", "fallen_leaves", "bone", "dry_branch"})
_GRAZES: Final = re.compile(r"(ăn|gặm|nhai)[^.]*(lá|cỏ)|nhiều lá và cỏ|lá và cỏ", re.IGNORECASE)
_WAGS: Final = re.compile(r"vẫy đuôi|quẫy đuôi|vẫy|wag", re.IGNORECASE)
_FETCHED: Final = frozenset({"bone"})  # what a pet carries in its mouth
_VISITOR_TALL: Final = 1.45  # of the pet's height: the person it barks at is not a giant
_PICKUP_FROM: Final = 0.5  # of the scene: the earliest a pet takes up the bone it walks to
_BIG_SCENERY: Final = frozenset({"flower_bush"})  # taller than the pet: it goes up to, not into
_SOUNDS: Final = re.compile(r"meo meo|gâu gâu|sủa", re.IGNORECASE)  # what a pet is told to say
_VISITOR: Final = re.compile(r"người (lạ |khách )?(tới|đến)|khách (tới|đến)", re.IGNORECASE)
_PET_SOUND: Final = {"cat": "meo meo", "dog": "gâu gâu"}
_FOUND_BONE: Final = re.compile(r"thấy (khúc )?xương|tìm (thấy )?xương", re.IGNORECASE)
_CARRIES: Final = re.compile(r"mang (khúc )?xương|ngậm|tha (khúc )?xương", re.IGNORECASE)
_USUAL_MOVE: Final = {
    told_story.INTRO: "enter", told_story.HELLO: "stay", told_story.STOP: "go_to",
    told_story.BRIDGE: "cross", told_story.CRUISE: "cross", told_story.SUNSET: "stay",
}
# Where the feet stand on a painted place: on its grass or its path, clear of its water.
_GROUND_AT: Final = {
    "front_gate": 690, "yard": 640, "garden_pond": 664, "meadow": 650, "mountain_meadow": 650,
    "stream": 676,
    "pond": 684, "garden_path": 668, "yellow_flower": 692, "meadow_sunset": 640, "forest": 684,
    "street": 692, "street_sunset": 692, "crossing": 712, "station": 698, "park": 664,
    "classroom": 668, "hospital_room": 668, "kitchen": 668, "living_room": 668,
    "fire_station": 668, "village_market": 682,
}
# Where a walker stops at a place that has one thing to come to: the sunflower stands on the left
# third of its plate, so the walker stops right beside its head, facing it, and the zebra
# crossing on the left, so it stops at the kerb beside it.
# The right edge, as a share of the frame's width, of what a plate paints at its left that a
# walker must not stand under or overlap (the garden path's shed, roof and eaves included).
_PLATE_LEFT_EDGE: Final = {"garden_path": 0.31}
_STOP_BY: Final = {"yellow_flower": X_TRAVELLER + 30.0, "crossing": 470.0}
_DUCK_ROOM: Final = 370.0  # from the edge of the picture to the front of a walker that waits
_CROSS_RISE: Final = {"crossing": 195.0}  # how far back the other side of a road lies
_PATH_RISE: Final = 125.0  # and of a garden path
_STOPS_AT: Final = re.compile(r"dừng (lại )?(trước|bên)")
# A place painted the other way round is turned, so the walker faces what it has come to: the
# crossing lies on the right of its plate, and a walker looks to the left.
_MIRRORED: Final = frozenset({"crossing"})
_GO: Final = re.compile(r"qua (đường|vạch)|sang đường|đèn xanh", re.IGNORECASE)
_RED: Final = re.compile(r"đèn đỏ", re.IGNORECASE)
# The library crossing's lamps, as shares of its plate: across, then down to each of three.
_LAMPS: Final = (0.8644, 0.1967, 0.2978, 0.3944)
_LAMP_HALF: Final = (0.0262, 0.0466)
# The cars' light on that plate, as shares of it: left, top, right, bottom of its three lamps.
_HOUSING: Final = (0.822, 0.118, 0.910, 0.464)
# The two figures of the walkers' light, as strokes round the middle of their lamp.
_STANDING: Final = (((0, -20), (0, 14)), ((-16, 6), (0, -18), (16, 6)), ((-8, 44), (0, 12), (8, 44)))
_WALKING_MAN: Final = (
    ((3, -20), (-3, 14)), ((-24, 2), (1, -14), (22, -2)), ((-22, 42), (-3, 14), (13, 24), (19, 44)),
)
# A place shown whole, not enlarged, so its one big thing is not taller than the walker by far;
# and the walker, nearer to us there, drawn this much larger.
_ZOOM_AT: Final = {
    "front_gate": 1.0,
    "yellow_flower": 1.0, "park": 1.0, "crossing": 1.0, "classroom": 1.0, "hospital_room": 1.0,
    "kitchen": 1.0, "living_room": 1.0, "fire_station": 1.0, "village_market": 1.0,
}
# A person is a head shorter than the doors and lamps of the close street plates.
_NEAR: Final = {
    "yellow_flower": 1.1, "street": 0.92, "street_sunset": 0.92, "crossing": 0.92,
    "station": 0.92, "park": 0.92, "garden": 0.72,
}
_STAND_AT: Final = {
    told_story.INTRO: 0.0, told_story.HELLO: 60.0, told_story.STOP: -40.0,
    told_story.BRIDGE: 0.0, told_story.CRUISE: 0.0, told_story.SUNSET: 0.0,
}
# What the words ask the walker to do, by the sentence that says it.
_ACTS: Final = {
    "wave": re.compile(r"(vẫy|giơ) tay|tạm biệt|chào"),
    "ears": re.compile(r"(vẫy|quạt|phe phẩy)[^.]*tai|tai[^.]*(vẫy|quạt|phe phẩy)"),
    "trunk": re.compile(r"vòi"),
    "nod": re.compile(r"gật"),
    # A trunk reaches down to the grass and leaves it eats.
    "graze": re.compile(r"lá và cỏ|ăn (lá|cỏ)|gặm cỏ"),
    "look": re.compile(r"ngắm|nhìn(?! quanh)"),
    "around": re.compile(r"nhìn quanh|quan sát"),
    "smile": re.compile(r"cười|nhé(?!\w)"),  # it turns to us when it speaks to the child
    # What a person's arm does where the words say so (the skeleton-posed professions show them).
    "stir": re.compile(r"khuấy|đảo"),
    "write": re.compile(r"viết|ghi chép|(?<!\w)vẽ(?!\w)"),
    "hold": re.compile(r"giơ (lên|cao)|nâng|cầm lên|nhấc"),
    "listen": re.compile(r"nghe tim|ống nghe|nghe nhịp|áp tai"),
    "pick": re.compile(r"hái|nhặt|cắm"),
}
_DRINKS: Final = re.compile(r"(?<!\w)(hút|uống)(?!\w)|vào miệng")
_TO_MOUTH: Final = re.compile(r"(đưa (nước )?)?vào miệng|(?<!\w)uống(?!\w)")
_BANK: Final = re.compile(r"(?<!\w)bờ(?!\w)")
_TRUNKED: Final = re.compile(r"(?<!\w)(voi|vòi)(?!\w)", re.IGNORECASE)
_RAINS: Final = re.compile(r"trời (đổ )?mưa|mưa (rơi|to|nhỏ|phùn|rào|xuống|lộp|rồi)", re.IGNORECASE)
_INDOORS: Final = frozenset({"classroom", "hospital_room", "kitchen", "living_room"})
# A ball still being looked for is not in the picture.
_SOUGHT: Final = re.compile(  # "che mất bóng": the leaves hide it
    r"tìm[^.!?]*bóng|bóng[^.!?]*(mất|đâu)|(che|mất)( mất)? (quả |trái )?bóng", re.IGNORECASE)
_BALL: Final = re.compile(r"(?<!bong )(?<!\w)bóng(?!\w)(?! bay| râm| đá| tối)", re.IGNORECASE)
_HALTS: Final = re.compile(r"đứng|dừng")
# A thing in the way that the walker moves off it, and the words that move it.
_HALTS_TRAFFIC: Final = re.compile(r"xe (dừng|đứng lại)|cho xe", re.IGNORECASE)
_DUCK_WORDS: Final = re.compile(r"(?<!\w)vịt(?!\w)", re.IGNORECASE)
_CARRIED_WIDE: Final = 0.5  # of the walker's height: the least width of a thing it lifts aside
_MOVABLE: Final = frozenset({"dry_branch", "branch", "log", "stone", "rock"})
# Laid aside, a thing is put a little nearer us than the way, and never out of the picture.
_LAID_NEARER: Final = 0.05  # of the picture's height


def _aside_far(left: int, wide: int) -> int:
    """How far sideways a thing in the way is laid: away from the middle, still in the picture."""

    if left < W / 2:
        return -min(round(0.22 * W), max(0, left - 8))
    return min(round(0.22 * W), max(0, W - 8 - left - wide))


_MOVED: Final = re.compile(r"(nhấc|dời|gạt|đẩy|kéo)[^.]*(sang bên|ra|đi)", re.IGNORECASE)


# Things the plate of a place is painted with already: drawn again they stand there twice.
_PLATE_SHOWS: Final = {"village_market": frozenset({"market_stall"})}
# The rain falls as the scene's own effect; a ball rolls in by the words (``_roll_ball``), so
# the setting's own one would be a second ball lying there before it is found.
_NOT_DRAWN: Final = frozenset({"raindrops", "ball"})
# What a job's place shows beside the walker while its words tell of it: (thing, the places it
# belongs in, the words). A pot is on the stove of a kitchen, never out in the street; a class is
# never empty.
_JOB_THINGS: Final = (
    ("cooking_pot", frozenset({"kitchen"}), re.compile(r"nấu|khuấy|(?<!\w)nồi(?!\w)|canh")),
    ("vegetables", frozenset({"kitchen", "village_market"}), re.compile(r"(?<!\w)rau(?!\w)")),
    ("pupils", frozenset({"classroom"}), re.compile(r"")),
)
_JOB_TALL: Final = {"cooking_pot": 0.34, "vegetables": 0.3, "pupils": 0.62}  # of the walker
_JOB_AHEAD: Final = 0.78  # of the walker's height: from it to the first thing of its job
_JOB_APART: Final = 0.62  # and from one of them to the next
# Someone the walker's job is for: a patient at the hospital.
_PATIENT_PROPS: Final = frozenset({"sick_child", "patient"})
_PATIENT: Final = re.compile(r"khám|(?<!\w)bệnh(?!\w)(?! viện)|chữa", re.IGNORECASE)
_PATIENT_AT: Final = frozenset({"hospital_room"})
_FIRE_TALL: Final = 0.62  # of the walker's height: the fire a person sprays at, before any water
_SPRAY_REACH: Final = 330.0  # where the water from a held nozzle comes down, ahead of it
_ONLOOKERS: Final = ("grandmother", "father")  # the people a fire is put out for
_HELPS: Final = re.compile(r"giúp (mọi người|người dân|cả xóm)|cứu người", re.IGNORECASE)
_ONLOOKERS_BEHIND: Final = 0.75  # of the walker's height: they wait behind it, then each next


def shows_prop(place: str, name: str, *, fire: bool = False) -> bool:
    """Whether a walker's scene draws a thing of its setting at ``place``: not one its painted
    plate already shows, not the rain drops (the rain is drawn) or a ball (it rolls in by the
    words), and not a puddle where the
    water a person sprays puts out a fire."""

    if name in _NOT_DRAWN or name in _PLATE_SHOWS.get(place, ()):
        return False
    return not (fire and name == "puddle")


def job_things(place: str, said: str, have: Collection[str] = ()) -> tuple[str, ...]:
    """The things of a job a walker's scene at ``place`` shows by its words, in order, leaving
    out those its setting ``have`` already."""

    words = said.lower()
    return tuple(
        name for name, places, told in _JOB_THINGS
        if place in places and told.search(words) and name not in have
    )


def has_patient(place: str, said: str) -> bool:
    """Whether someone waits at ``place`` to be looked after, as the words tell."""

    return place in _PATIENT_AT and bool(_PATIENT.search(said))


def fire_left(share: float, spans: Sequence[tuple[str, float, float]]) -> float:
    """How much of the fire is still burning: whole until the words of spraying begin, then
    dying down under the water until shortly after they end; ``1`` with no spraying told."""

    for sentence, first, last in spans:
        if company.SPRAY.search(sentence):
            return 1.0 - smooth(first + 0.04, min(last + 0.1, 1.0), share)
    return 1.0


def water_lands_x(nozzle: tuple[int, int], ground: float) -> float:
    """Where the middle of the water shot ahead from a nozzle facing left comes down on the
    ground (or ends, when it falls short of it): the path ``company.spray`` draws, with its
    average spread of one, solved for the ground."""

    drop = max(0.0, ground - nozzle[1])
    # 150 u^2 - 60 * 4 u (1 - u) = drop, the height the drops fall below the nozzle
    u = (240 + math.sqrt(240 * 240 + 4 * 390 * drop)) / (2 * 390)
    return nozzle[0] - _SPRAY_REACH * min(u, 1.0)


def _embraces(said: str) -> bool:
    return bool(_EMBRACES.search(said) and re.search(r"(?<!\w)bé(?!\w)", said, re.IGNORECASE))


def _meets_mother(said: str, person: bool) -> bool:
    """Whether the mother comes into the scene: to the child the walker brings, or to hold it."""

    return bool((company.LED.search(said) and _MOTHER.search(said))
                or (person and _embraces(said)))


def _lowered(mother: Image.Image, share: float) -> tuple[Image.Image, float]:
    """Her picture pressed down by ``share`` of the way to bent, as wide as before, and the
    share of her standing height it has."""

    down = 1 - (1 - _BENT) * share
    if share <= 0:
        return mother, 1.0
    return mother.resize((mother.width, max(1, round(mother.height * down)))), down


def _warmed(layer: Image.Image, share: float) -> Image.Image:
    """The walker in the warm light of evening, by ``share``."""

    if share <= 0:
        return layer
    pixels = np.asarray(layer).astype(np.float32)
    pixels[..., :3] *= 1 - share + share * np.array([1.08, 0.9, 0.7], np.float32)
    return Image.fromarray(np.clip(pixels, 0, 255).astype(np.uint8), "RGBA")


def _sentences(said: str) -> list[str]:
    return [part for part in re.split(r"[.!?…]+", said.lower()) if part.strip()]


def dusk_at(said: str, heard: list[tuple[str, float, float]] | None, share: float) -> float:
    """How far evening has come: none while the words before "Chiều xuống" are heard (the
    forest in daylight), then it falls over the first part of that sentence."""

    for sentence, first, last in _spans(said, heard):
        if _DUSK_WORDS.search(sentence):
            return smooth(first, first + 0.6 * (last - first), share)
    return smooth(0.0, 0.6, share)


def _spans(
    said: str, heard: list[tuple[str, float, float]] | None,
) -> list[tuple[str, float, float]]:
    """Each sentence with the shares it is heard over: when it is heard if that is known, else
    the scene split evenly between them."""

    if heard:
        return heard
    sentences = _sentences(said)
    return [
        (sentence, at / len(sentences), (at + 1) / len(sentences))
        for at, sentence in enumerate(sentences)
    ]


def _told_over(
    said: str, share: float, heard: list[tuple[str, float, float]] | None, found: re.Pattern[str],
) -> float:
    """1 while the sentence that tells of something is heard, easing in and out."""

    for sentence, first, last in _spans(said, heard):
        if found.search(sentence):
            return smooth(first, first + 0.03, share) * (1 - smooth(last - 0.03, last, share))
    return 0.0


def _wag_tail(layer: Image.Image, swing: float, facing_right: bool) -> None:
    """Swing the tail of a side-view pet about its root: the tail is the top corner at the end
    away from the head, turned on the layer."""

    box = layer.getchannel("A").point(lambda v: 255 if v > 90 else 0).getbbox()
    if box is None or abs(swing) < 0.01:
        return
    wide, high = box[2] - box[0], box[3] - box[1]
    cut_w, cut_h = round(0.28 * wide), round(0.4 * high)
    left = box[0] if facing_right else box[2] - cut_w
    top = box[1]
    tail = layer.crop((left, top, left + cut_w, top + cut_h))
    pad = cut_w
    canvas = Image.new("RGBA", (cut_w + 2 * pad, cut_h + 2 * pad), (0, 0, 0, 0))
    canvas.paste(tail, (pad, pad))
    root = (pad + (0.85 * cut_w if facing_right else 0.15 * cut_w), pad + cut_h)
    turned = canvas.rotate(
        math.degrees(0.5 * swing), resample=Image.Resampling.BICUBIC, center=root)
    layer.paste((0, 0, 0, 0), (left, top, left + cut_w, top + cut_h))
    layer.alpha_composite(turned, (max(left - pad, 0), max(top - pad, 0)),
                          (max(pad - left, 0), max(pad - top, 0)))


def _halt(said: str, heard: list[tuple[str, float, float]] | None = None) -> float:
    """The share of the scene at which a walk ends."""

    for at, (sentence, first, _last) in enumerate(_spans(said, heard)):
        acts = any(found.search(sentence) for found in _ACTS.values())
        if at and (_HALTS.search(sentence) or acts):
            return min(max(first, 0.2), 0.95)
    return 0.7


def _gestures(
    said: str, share: float, heard: list[tuple[str, float, float]] | None = None,
) -> dict[str, float]:
    """How far into each movement the walker is while its sentence is heard."""

    found: dict[str, float] = {}
    spans = _spans(said, heard)
    for at, (sentence, first, last) in enumerate(spans):
        # A movement starts with its words and is still seen a moment after them.
        weight = smooth(first - 0.03, first + 0.04, share) * (
            1 - smooth(last + 0.04, last + 0.1, share))
        # A subject moved by code keeps greeting until its next sentence begins.
        greets = (current_subject() in rig_motion.TRUNK_SUBJECTS
                  and _ACTS["wave"].search(sentence))
        until = spans[at + 1][1] if at + 1 < len(spans) else 1.2
        for name, pattern in _ACTS.items():
            if greets and name in ("wave", "ears"):
                held = smooth(first - 0.03, first + 0.04, share) * (
                    1 - smooth(until - 0.02, until + 0.06, share))
                found[name] = max(found.get(name, 0.0), held)
                continue
            if name == "trunk" and _DRINKS.search(sentence):
                continue  # it drinks with the trunk down
            if pattern.search(sentence):
                found[name] = max(found.get(name, 0.0), weight)
    return found


_TURNS_TO_US: Final = re.compile(
    r"đây là|giơ tay|hỏi bé|vẫy tay chào|vẫy tai chào|chào|dừng xe|cho xe dừng|đồng phục"
    r"|cùng kêu|sủa|meo meo nào", re.IGNORECASE)


def _turned(
    said: str, share: float, heard: list[tuple[str, float, float]] | None = None,
) -> float:
    """How far (0 side, 1 front) the walker has turned to us while its sentence is heard."""

    turn = 0.0
    for sentence, first, last in _spans(said, heard):
        if _TURNS_TO_US.search(sentence):
            # Asking the child it keeps its side view, already facing the child: the sheet's
            # three-quarter figure is drawn with a head too big for the body beside the child.
            cap = 0.0 if re.search(r"hỏi", sentence, re.IGNORECASE) else 1.0
            turn = max(turn, cap * smooth(first - 0.01, first + 0.12, share)
                       * (1 - smooth(last + 0.01, last + 0.13, share)))
    return turn


def _softened(layer: Image.Image, view: str) -> Image.Image:
    """A turnaround view is drawn with darker lines than the walker's side sketch: pull it
    towards the paper so the crossfade does not change the line weight."""

    if view == "side" or current_subject() in SHEET_WALK_SUBJECTS:
        return layer  # a sheet's views are all drawn in one style: none is paled
    pale = Image.blend(layer.convert("RGB"), Image.new("RGB", layer.size, (236, 236, 232)), 0.4)
    pale.putalpha(layer.getchannel("A"))
    return pale


def _faded(layer: Image.Image, share: float) -> Image.Image:
    layer = layer.copy()
    alpha = layer.getchannel("A").point(lambda value: round(value * share))
    layer.putalpha(alpha)
    return layer


def _mirrored_at(layer: Image.Image, x: float) -> Image.Image:
    """``layer`` flipped left to right about the vertical line at ``x``."""

    return layer.transform(
        layer.size, Image.Transform.AFFINE, (-1, 0, 2 * x, 0, 1, 0), Image.Resampling.BICUBIC,
    )


def _draw_turning(
    walker: Any, layer: Image.Image, x: float, ground: float, turn: float, *,
    soften: bool = False, raised: float = 0.0, away: float = 0.0, **drawn: Any,
) -> None:
    """The walker's side picture, or - while ``turn`` is above zero - its side turning through
    the three-quarter view to the front, each step a short crossfade of the turnaround views."""

    if away > 0.01 and hasattr(walker, "has_view") and walker.has_view("rear"):
        # Its back view (the turnaround's rear figure) fades in over its side picture.
        here, there = Image.new("RGBA", layer.size), Image.new("RGBA", layer.size)
        walker.draw(here, x, ground, view="side", **drawn)
        walker.draw(there, x, ground, view="rear", **drawn)
        layer.alpha_composite(_faded(_softened(here, "side") if soften else here, 1 - away))
        layer.alpha_composite(_faded(_softened(there, "rear") if soften else there, away))
        return
    steps = [name for name in ("three_quarter_front", "front")
             if hasattr(walker, "has_view") and walker.has_view(name)]
    if turn <= 0.01 or not steps:
        walker.draw(layer, x, ground, view="side", **drawn)
        return
    # an animal's turn is quick
    sharp = smooth(0.4, 0.6, min(turn, 1.0)) if soften else min(turn, 1.0)
    position = sharp * len(steps)
    index = min(int(position), len(steps) - 1)
    mix = position - index
    before = "side" if index == 0 else steps[index - 1]
    after = steps[index]
    here = Image.new("RGBA", layer.size)
    there = Image.new("RGBA", layer.size)
    walker.draw(here, x, ground, view=before, **drawn)
    walker.draw(there, x, ground, view=after, **drawn)
    if not soften and after == "front":
        there = _mirrored_at(there, x)  # the hand that goes up is the one towards the others
    if raised > 0.02 and after == "front" and mix > 0.9:
        # The hand goes up as the sheet's own drawn waving figure, arm and hand and all.
        waving = Image.new("RGBA", layer.size)
        walker.draw(waving, x, ground, **{**drawn, "moving": 0.0, "gestures": {"wave": 1.0}})
        waving = _mirrored_at(waving, x)
        up = smooth(0.3, 0.5, raised)
        there = _faded(there, 1.0 - smooth(0.4, 0.5, raised))
        there.alpha_composite(_faded(waving, up))
    # The new view fades in over the old one, which only leaves once the new is nearly solid,
    # so no half-see-through figure is ever left in between.
    # An animal's views differ in size and shape: they swap at once, never one seen through the
    # other as a double image.
    old = 1 - smooth(0.55, 0.85, mix)
    new = smooth(0.15, 0.5, mix)
    if soften:
        old, new = (1.0, 0.0) if mix < 0.5 else (0.0, 1.0)
    layer.alpha_composite(_faded(_softened(here, before) if soften else here, old))
    layer.alpha_composite(_faded(_softened(there, after) if soften else there, new))


@lru_cache(maxsize=4)
def _tag_font(size: int) -> Any:
    return story_label_font(story_font(), size)


def _calls(beats: Sequence[Any]) -> list[tuple[float, float]]:
    """When each library call is heard on the scene's clock."""

    found = []
    for beat in beats:
        bursts = getattr(beat, "calls_ms", ())
        if bursts:  # one lift over all the bursts of one call
            found.append((beat.start_ms + bursts[0][0] - _LIFT_MS, beat.start_ms + bursts[-1][1]))
    return sorted(found)


def _lifts(beats: Sequence[Any], calls: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """When the trunk stays up: a call and the words of the trunk that follow or lead it closely
    are one lift, so it never drops for a blink between them."""

    words = [(float(beat.start_ms), float(beat.end_ms)) for beat in beats
             if _ACTS["trunk"].search(str(beat.text).lower())
             and not _DRINKS.search(str(beat.text).lower())]
    merged: list[tuple[float, float]] = []
    for first, last in sorted([*calls, *words]):
        if merged and first - merged[-1][1] <= _ONE_LIFT_MS:
            merged[-1] = (merged[-1][0], max(merged[-1][1], last))
        else:
            merged.append((first, last))
    return merged


def _dipped(
    picture: Image.Image, ms: float, duration_ms: float, *, opening: bool, closing: bool,
) -> Image.Image:
    share = 0.0
    if opening:
        share = max(share, 1 - min(ms / _DIP_MS, 1.0))
    if closing:
        share = max(share, 1 - min((duration_ms - ms) / _DIP_MS, 1.0))
    if share <= 0:
        return picture
    gentle = 0.4 if current_subject() == "elephant" else 1.0  # a pale body is not washed out
    return Image.blend(picture, Image.new("RGB", picture.size, (250, 244, 232)),
                       _DIP * gentle * share)


__all__ = [
    "WALKER_PLACES", "WALKER_PLATE_NAMES", "PlaceWorld", "WalkStory", "job_way", "told_places",
]
