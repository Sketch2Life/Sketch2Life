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
from dataclasses import replace
from functools import lru_cache
from typing import Any, Final

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter

from sketch2life.infrastructure.story_video.layers.core import job_art, living, world_scale
from sketch2life.infrastructure.story_video.layers.core.backdrop import Backdrop, Layer
from sketch2life.infrastructure.story_video.layers.core.goals import said as props_said
from sketch2life.infrastructure.story_video.layers.core.picture_library import (
    PictureLibrary,
    current_subject,
    reading_as,
)
from sketch2life.infrastructure.story_video.layers.core.ride_world import (
    GROUND,
    X_TRAVELLER,
    H,
    W,
    evening_grade,
    glow,
    paste,
    smooth,
)
from sketch2life.infrastructure.story_video.layers.core.setting import Setting, graded
from sketch2life.infrastructure.story_video.layers.core.stage import draw_effect
from sketch2life.infrastructure.story_video.layers.core.things import (
    job_prop,
    prop_picture,
    stirred,
)
from sketch2life.infrastructure.story_video.layers.families import rig_motion
from sketch2life.infrastructure.story_video.layers.families.walker import company
from sketch2life.infrastructure.story_video.layers.families.walker.mover import (
    SHEET_WALK_SUBJECTS,
)
from sketch2life.infrastructure.story_video.layers.families.walker.snout import (
    muzzle,
    snout_of,
)
from sketch2life.infrastructure.story_video.layers.scene import label_crayon, told_story
from sketch2life.infrastructure.story_video.layers.scene.gestures import held_kind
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
# may pass to, in order, by subject (a subject not listed keeps the plate its story names). They
# all lie round one house, so that the story does not leap over the hills between two scenes.
# Pets whose drawn walk (the model's motion sheet) is played, and whose front view is theirs.
DRAWN_WALK_SUBJECTS: Final = frozenset({"dog", "cat"})
_OPEN_PLACES: Final = frozenset({"garden", "yard"})
_VARIETY: Final = {
    "dog": ("garden_path", "yellow_flower", "garden_pond", "meadow"),
    "cat": ("meadow", "garden_pond", "garden_path"),
}


# A subject that is not walked through a journey, and whose library folder holds several
# pictures of the open: its scenes set in one open place are shown one view each, in this order
# (only the views the folder holds), so the place changes with the story.
OWN_VIEWS: Final = {
    "chicken": ("garden_path", "yellow_flower", "forest", "pond", "meadow_sunset"),
}


def own_views(
    places: Sequence[str], said: Sequence[str], subject: str | None, held: Collection[str],
) -> list[str | None]:
    """The library view each scene is shown in, by scene; ``None`` where the scene keeps the
    picture its script names. A scene that goes on at the thing the scene before was at stays
    in that scene's view; once the views are used up the last one stays."""

    views = [view for view in OWN_VIEWS.get(subject or "", ()) if view in held]
    out: list[str | None] = []
    used = 0
    for number, place in enumerate(places):
        if not views or place not in _OPEN_PLACES:
            out.append(None)
            continue
        if number and out[-1] is not None and (
                used >= len(views) or _same_spot(said[number - 1], said[number])):
            out.append(out[-1])
            continue
        out.append(views[min(used, len(views) - 1)])
        used += 1
    return out


def _same_spot(before: str, words: str) -> bool:
    """Whether a scene's words go on at the very thing the scene before was at: the same pile
    of leaves, or what was hidden there and is now found."""

    return bool(_FOUND.search(words)) or any(
        lying.search(before) and lying.search(words) for lying in _LYING_THERE)


def _varied(
    names: list[str], known: Collection[str], subject: str | None,
    said: Mapping[int, str] | None = None,
) -> list[str]:
    """``names`` with each repeat of an open place replaced by the next plate of ``_VARIETY`` that
    the library holds, so no two scenes of a pet's story show the same picture. A scene that
    goes on at the thing the scene before was at stays in that scene's picture: the pile of
    leaves a ball is under is not in a meadow first and by a pond next."""

    others = [other for other in _VARIETY.get(subject or "", ()) if other in known]
    seen: set[str] = set()
    out: list[str] = []
    for number, name in enumerate(names, start=1):
        if out and said and _same_spot(said.get(number - 1, ""), said.get(number, "")):
            out.append(out[-1])
            continue
        if name in _OPEN_PLACES and name in seen:
            while others and others[0] in seen and others[0] != out[-1]:
                others.pop(0)
            name = others.pop(0) if others else name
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
# Words that tell of night, and of day come again: the time of day of the scenes before.
_NIGHT_WORDS: Final = re.compile(
    r"(?<!\w)(?:ban đêm|đêm|trời tối|buổi tối|ánh trăng|trăng)(?!\w)", re.IGNORECASE)
_MORNING_WORDS: Final = re.compile(
    r"(?<!\w)(?:ban ngày|trời sáng|buổi sáng|bình minh|sáng sớm)(?!\w)", re.IGNORECASE)
# Places the words name that the open ground the writer chose cannot show: the water an
# animal drinks from, the forest it lives in.
_LANDMARKS: Final = frozenset({"pond", "forest"})
_OPEN_GROUND: Final = frozenset({"meadow", "garden_path", "street"})
# Words that put the walker inside the room they name, here and now.
_IS_INSIDE: Final = re.compile(r"(lên|trong|vào|ở) lớp|cho cả lớp", re.IGNORECASE)


def _nose_in(
    layer: Image.Image, spot: tuple[float, float] | None,
) -> tuple[float, float] | None:
    """The point of ``layer`` that is at ``spot``, shares of what is drawn on it (not of the soft
    shadow under it); ``None`` when no rig says where the nose is."""

    if spot is None:
        return None
    box = layer.getchannel("A").point(lambda v: 255 if v > 90 else 0).getbbox()
    if box is None:
        return None
    return box[0] + spot[0] * (box[2] - box[0]), box[1] + spot[1] * (box[3] - box[1])


def _rolled(ball: Image.Image, x: float) -> Image.Image:
    """``ball`` turned as it is when it has rolled to ``x``, in its own size."""

    return ball.rotate(-math.degrees(2 * x / max(ball.width, 1)), Image.Resampling.BICUBIC)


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
    waits_at: str | None = None
    for index in range(1, count + 1):
        words = _WISHED.sub("", said.get(index, ""))
        told = next((name for pattern, name in _TOLD if pattern.search(words)), None)
        named = _written_place(where.get(index, ""), known)
        if told in _LANDMARKS and named in _OPEN_GROUND and (not known or told in known):
            named = told  # "bên hồ nước" in words the writer set on a meadow: the pond is seen
        if (told is not None and named in _OPEN_GROUND and _IS_INSIDE.search(words)
                and (not known or told in known)):
            named = told  # "khi lên lớp" in words the writer left on the way: the class is seen
        named = named or told
        if named is None and here is None:
            setting = where.get(index, "").lower()
            named = next((name for word, name in _SET_IN if word in setting), None)
        here = named or here
        if named is None and (_FALLS.search(words) or _IN_THE_WAY.search(words)) and (
            here not in _OUTSIDE
        ):
            here = "street"  # rain, a puddle or a branch are out of doors, where not told
        if waits_at is not None and _MOTHER.search(words):
            here = waits_at  # she comes to where they wait for her, not to another street
        waits_at = here if _WAITS_FOR_HER.search(words) else None
        if here in ("meadow", "street") and _DUSK_WORDS.search(words):
            found.append(f"{here}_sunset")
        else:
            found.append(here)
    return found


_EDGE: Final = (0.04, 0.03)  # of its width and height: a painted plate's pale paper rim
_HORIZON: Final = 500
_ZOOM: Final = 1.22  # a painted plate is this much larger than the frame: the room to pan in
_STILL_VIEW: Final = 0.5  # where in a painted plate the one fixed view looks, across
_TILE: Final = 2 * W  # the width of the drawn meadow before it repeats
_EVENING: Final = 0.5  # how warm the last scene turns
# How warm once "Chiều xuống" is heard: a plain day plate must then read as dusk.
_DUSK_TOLD: Final = 0.75
_DEEP: Final = 88  # pixels of water over the feet of a walker that wades to drink


def walk_light(plate: Image.Image, *, go: bool) -> Image.Image:
    """The painted crossing with one lamp of its light lit, the red one or (``go``) the green
    one, and the others dark. A plate with no lit red lamp where the library's one has it is
    given back as it is."""

    wide, high = plate.size
    across, *rows = _LAMPS
    half = _LAMP_HALF * wide
    x, top = wide * across, high * rows[0]
    red, green, _blue = plate.convert("RGB").crop(
        (round(x - half), round(top - half), round(x + half), round(top + half))).split()
    if ((np.asarray(red, int) - np.asarray(green, int)) > 80).mean() < 0.3:
        return plate
    lit = plate.convert("RGB")
    size = 4 * round(2.6 * half)
    disc = Image.new("L", (size, size), 0)
    ImageDraw.Draw(disc).ellipse([size / 2 - 4 * half, size / 2 - 4 * half,
                                  size / 2 + 4 * half, size / 2 + 4 * half], fill=255)
    disc = disc.resize((size // 4, size // 4), Image.Resampling.LANCZOS)
    for number, share in enumerate(rows):
        if number == (2 if go else 0):
            continue
        corner = (round(x - disc.width / 2), round(high * share - disc.height / 2))
        lamp = lit.crop((*corner, corner[0] + disc.width, corner[1] + disc.height))
        lit.paste(ImageEnhance.Brightness(lamp).enhance(_LAMP_OUT), corner, disc)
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
        life: str | None = None, place: str | None = None, feet: float = GROUND,
    ) -> None:
        """``place`` and ``feet`` (the row of the frame the walker stands on) let the painted
        picture live: its sky goes by, its trees lean, its water ripples."""

        self._start, self._roll, self._span = start, roll, span
        self._lived: Backdrop | None = None
        self._life = life  # what stirs in the place: falling leaves, or birds going over
        self._painted: Image.Image | None = None
        self.down = 0.5  # how far down the plate the view looks
        self.travel = _TRAVEL  # pixels the ground of a place in layers goes back in this scene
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
            self._painted = living.graded(painted.resize(
                (round(W * zoom), round(H * zoom)), Image.Resampling.LANCZOS,
            ))
            if place is not None:
                tall = self._painted.height
                still = Backdrop(
                    place, (feet + (tall - H) * self.down) / tall, self._painted.size,
                    (Layer(self._painted),),
                )
                lived = living.alive(still)
                self._lived = lived if lived.moves else None
                # A place the library keeps in layers goes by as the walker travels.
                self._layered = living.layered(place, (W, H), feet)
                # What stands before the walker here, in the lower corners of the frame.
                # In a room a corner of a table that stays put reads as stuck on the glass.
                self.near = None if place in living.ROOMS else PictureLibrary(
                    subject=current_subject(),
                ).foreground(place, green=place in living.GREEN)

    def rise(self, p: float) -> float:
        return 0.0

    @property
    def tells_hours(self) -> bool:
        """Whether its painted place shows the time of day itself: its own sun goes down, and
        evening and night come over its sky and land."""

        return (getattr(self, "_layered", None) is None and self._lived is not None
                and getattr(self._lived, "day", None) is not None)

    def behind(
        self, s: float, t: float, dusk: float = 0.0, tod: float | None = None,
    ) -> Image.Image:
        assert self._painted is not None
        layered: Any = getattr(self, "_layered", None)
        if layered is not None:
            # The view travels on with every scene and with the way the walker has come in
            # this one; the walker's own camera (``look``) is part of the same way.
            # The ground goes back as the walker strides on (``scroll``), scene after scene.
            gone = getattr(self, "gone", None)
            if gone is None:
                gone = _TRAVEL * (getattr(self, "way", 1) - 1)
            view: Image.Image = layered.at(gone - self.scroll(s), t)
            if tod and self.name not in _INDOORS:  # an hour the story tells
                view = living.lit(view.convert("RGB"), tod).convert("RGBA")
            if self._life:
                view.alpha_composite(_stirring(self._life, t))
            return view
        left = self._left(s)
        top = round((self._painted.height - H) * self.down)
        box = (left, top, left + W, top + H)
        if self._lived is not None:
            # (``look``: how far the camera that follows the walker has gone to the side)
            look = (box[0] + box[2]) / 2 - self._painted.width / 2 + getattr(self, "look", 0.0)
            view = self._lived.at(  # type: ignore[call-arg]
                t, look, tod).crop(box).convert("RGBA")
        else:
            view = self._painted.crop(box)
        if self._life:
            view.alpha_composite(_stirring(self._life, t))
        near = getattr(self, "near", None)
        if near is not None:
            # What grows or stands at the near edge of the place. The walker stands low in
            # the frame, so it is drawn before the walker and never over its feet.
            view = living.fronted(view, near, 0.0, t, way=getattr(self, "way", 0))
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
        if getattr(self, "_layered", None) is not None:
            # A place in layers: its ground goes back this far as the walker comes on.
            return -round(self.travel * max((s - self._start) / max(self._roll, 1.0), 0.0))
        return self._left(s)

    def behind_its_end(self, s: float) -> int:
        """How far to the left of where they end up the things standing here are seen."""

        if self._painted is None:
            return 0
        if getattr(self, "_layered", None) is not None:
            return self.scroll(s) - self.scroll(self._start + self._roll)
        return self._left(s) - self._left(self._start + self._roll)


class WalkStory(told_story.ToldStory):
    """One scene of a walker's journey."""

    def __init__(
        self, traveller: told_story.Traveller, plates: Mapping[str, Image.Image], *,
        places: tuple[str, ...], said: Mapping[int, str] | None = None,
        where: Mapping[int, str] | None = None, moves: Mapping[int, str | None] | None = None,
        beats: Sequence[Any] = (), companions: Mapping[str, Any] | None = None,
        setting: Setting | None = None, brought: Collection[str] = (),
        before: Sequence[Any] = (),
        **told: Any,
    ) -> None:
        self.places = places
        # Every thing the script itself lays out in some scene of the story.
        self._brought = frozenset(brought)
        # What the scene before laid out: the pile a ball is found in, the bush gone round.
        self._things_before = tuple(before)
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
        self._said_all = dict(said or {})
        self._scene_no = int(told["index"])
        self.move = (moves or {}).get(told["index"])
        super().__init__(traveller, plates, **told)
        self.calls = _calls(beats)
        self.lifts = _lifts(beats, self.calls)
        story = told_places(said or {}, where or {}, self.count, known=plates.keys())
        names = [found or places[0] for found in story] if any((said or {}).values()) else [
            places[_PLACE_OF_ROLE[role]] for role in self.roles
        ]
        names = _varied(names, plates.keys(), current_subject(), said)
        at = told["index"] - 1
        self.name = names[at]
        # Frames are painted on other threads, which do not know whose library is read.
        self._library_subject = current_subject()
        # A ball found where the scene before left the pet: under the leaves it went to.
        self._found_here = (
            at > 0 and names[at] == names[at - 1] and bool(_FOUND.search(self.said))
            and "fallen_leaves" in self._brought
        )
        # Where the story is before and after this scene: a walker leaves the picture by its
        # edge when the place changes, and walks into the next one by the other edge.
        # A cut between two scenes of one place stays a cut of the picture; the walker still
        # does not jump across it when one of the two scenes has it on the move.
        def moving(index: int) -> bool:
            role = self.roles[index]
            move = (moves or {}).get(index + 1) or _USUAL_MOVE[role]
            return (role == told_story.INTRO or move in ("enter", "cross", "go_to")
                    or (move == "stay" and places[0] in WALKER_PLACES["legs"]
                        and names[index] in _WAYS and role == told_story.HELLO))

        # Two scenes at one lying thing are one stay: no way out of the picture between them.
        def stays(index: int) -> bool:
            return (0 < index < len(names) and names[index - 1] == names[index] and _same_spot(
                (said or {}).get(index, ""), (said or {}).get(index + 1, "")))

        self._same_before = stays(at)
        same_after = stays(at + 1)
        self._same_after = same_after
        self._names, self._moves_all = tuple(names), dict(moves or {})
        # A cut within one place is a plain cut; only a change of place is softened.
        if self._same_before and self.setting is not None:
            # What stood there in the scene before stands there still.
            stood = {prop.name: prop for prop in self._things_before
                     if prop.name in _BIG_SCENERY and not prop.carried}
            if any(prop.name in stood for prop in self.setting.things):
                self.setting = replace(self.setting, _kept={}, things=tuple(
                    stood.get(prop.name, prop) for prop in self.setting.things))
        self._place_before = at > 0 and names[at - 1] != self.name
        self._place_after = at + 1 < len(names) and names[at + 1] != self.name
        # The next scene of a stay walks on to what lies here: it still lies that way off.
        self._still_off = _TRAVEL if same_after and (
            (moves or {}).get(at + 2) or _USUAL_MOVE[self.roles[at + 1]]) != "stay" else 0.0
        # How far the view of a place in layers has gone by when this scene begins: a stay goes
        # on from the very view the scene before ended on (an ambling pet's went three times).
        view_gone = 0.0
        for index in range(1, at + 1):
            move = (moves or {}).get(index) or _USUAL_MOVE[self.roles[index - 1]]
            ambled = (places[0] in WALKER_PLACES["legs"] and names[index - 1] in _WAYS
                      and self.roles[index - 1] == told_story.HELLO and move == "stay")
            view_gone = (view_gone + _TRAVEL * (3.0 if ambled else 1.0) if stays(index)
                         else _TRAVEL * index)
        self._cut_before = at > 0 and not self._same_before and (
            names[at - 1] != self.name or moving(at - 1) or moving(at))
        # A later scene of this very place has a car drive up and stop: none waits here before.
        self._car_comes_later = any(
            names[later] == self.name and company.DUCKS.search((said or {}).get(later + 1, ""))
            and _HALTS_TRAFFIC.search((said or {}).get(later + 1, ""))
            for later in range(at + 1, len(names)))
        self._cut_after = at + 1 < len(names) and not same_after and (
            names[at + 1] != self.name or moving(at) or moving(at + 1))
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
        # Where the pet's nose is in this frame, as shares of ``box`` when it looks left.
        self.nose_share: tuple[float, float] | None = None
        self._carried: Any = None
        if self._family_picture is not None:  # their own size, not a share of the walker's
            self._walkers = told_story._family(self._family_picture, _MOTHER_DUCK)
            if self._crosses_before_a_car():  # the mother leads, her young come after her
                self._walkers.sort(key=lambda walker: -walker.width)
        self.crossing = False
        laid: dict[str, Any] = {
            "start": self.offset, "roll": told_story.ROLLS[self.role],
            # The place stands still: the walker goes across the picture and the scenery never
            # slides along with it. Scenes in a row at one place show the very same view.
            "span": (_STILL_VIEW, _STILL_VIEW),
            "zoom": max(_ZOOM_AT.get(self.name, _ZOOM),
                        _PAN_ZOOM if self.person and self.name != "crossing" else 1.0),
            "life": _LIFE.get(self.name) if self.person else None,
            "place": self.name if plate is not None else None, "feet": self.ground,
        }
        self.world = PlaceWorld(plate, total, **laid)  # type: ignore[assignment]
        self.world.way = self._scene_no  # type: ignore[attr-defined]
        self.world.gone = view_gone  # type: ignore[attr-defined]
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
            return 3.0  # not in the picture before the words of their crossing
        each = min(told_story._CROSS_EACH, 0.24 / max(count - 1, 1))
        start = share - self._go_at - each * number
        crossed = smooth(0.0, 1.0, start / told_story._CROSS_LONG)
        return crossed  # it stays on the far verge, whole, until the scene changes

    def _crosses_before_a_car(self) -> bool:
        """The family crosses the road before the car a person has halted for it."""

        return bool(self.person and self.ducking and self.name in _WAYS
                    and _HALTS_TRAFFIC.search(self.said))

    def _crossers(
        self, frame: Image.Image, s: float, share: float, t: float, near: list[int] | None,
    ) -> list[int]:
        """Before a halted car the family is seen to cross: it waits in a row at the near kerb,
        walks one behind the other past the car's nose, on along the road and out of the picture,
        each a little smaller the farther off it is."""

        if not self._crosses_before_a_car() or not self._walkers:
            return super()._crossers(frame, s, share, t, near)
        later: list[int] = []
        whole = _DUCK_WAY[-1]
        done = smooth(self._go_at, _DUCKS_OVER, share)
        done = 0.5 * done + 0.5 * min(max(
            (share - self._go_at) / max(_DUCKS_OVER - self._go_at, 1e-3), 0.0), 1.0)
        long = float(whole[2])
        behind = 0.0
        placed: list[tuple[int, float, float, float, float]] = []
        for number, walker in enumerate(self._walkers):
            along = _DUCK_ROW - behind + (long - _DUCK_ROW) * done
            x, feet, heading = _on_the_way(along)
            placed.append((number, x, feet, heading, along))
            behind += 0.55 * walker.width + 0.55 * (
                self._walkers[number + 1].width if number + 1 < len(self._walkers) else 0.0)
        for number, x, feet, heading, along in sorted(placed, key=lambda one: one[2]):
            if near is not None and number not in near:
                continue
            if near is None and feet > self.ground - 4:
                later.append(number)  # nearer than the person: drawn in front afterwards
                continue
            walker = self._walkers[number]
            scale = 0.62 + 0.5 * min(max((feet - 390.0) / 300.0, 0.0), 1.0)
            shown = walker.resize((max(1, round(walker.width * scale)),
                                   max(1, round(walker.height * scale))),
                                  Image.Resampling.LANCZOS)
            if heading < 0:
                shown = shown.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            hop, sway = 0.0, 1.2 * math.sin(t * 2.4 + number)
            if self._go_at < share < _DUCKS_OVER:
                step = math.pi * along / (0.42 * shown.width)
                shown = told_story._stepping(shown, step)
                sway, hop = 4.0 * math.sin(step), abs(math.sin(step)) * 0.05 * shown.height
            shown = shown.rotate(sway, Image.Resampling.BICUBIC, expand=True)
            glow(
                frame, x, feet - 2, shown.width * 0.38, 6 * scale, (30, 28, 24), 0.32, 5)
            paste(frame, shown, x - shown.width / 2, feet - shown.height + 6 - hop)
        return later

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
        if self._crosses_before_a_car():
            over = _DUCKS_OVER  # the palm stays up until the last one is off the road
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

        world: Any = self.world  # (a place's world takes the hour; the road of a ride has none)
        picture = world.behind(self.offset, t, tod=self._hour(0.0, None)).convert("RGBA")
        # A busy painted place steps back a little, so the drawing stays the thing to look at.
        return Image.blend(picture, Image.new("RGBA", picture.size, _PALE), _VEIL)

    def _hour(
        self, share: float, heard: list[tuple[str, float, float]] | None,
    ) -> float | None:
        """The time of day the place is shown at (0 day, 1 evening, 2 night), where the story
        tells one and the place can show it; else nothing, and the day goes on by itself.

        Evening or night comes as the sentence that tells of it is heard, from the time of day
        the scenes before had come to; a scene the story has left in that light stays in it.
        """

        if not getattr(self.world, "tells_hours", False):
            return None
        if self.name.endswith("_sunset") and self.name in self.plates:
            return 0.0  # the evening is painted: nothing is added to it
        light = self.setting.stage.light if self.setting is not None else "day"
        dusk, night = _DUSK_WORDS.search(self.said), _NIGHT_WORDS.search(self.said)
        if light == "night" or (night and not dusk):
            goal, told = 2.0, _NIGHT_WORDS if night else None
        elif light == "evening" or dusk:
            goal, told = 1.0, _DUSK_WORDS if dusk else None
        else:
            return None
        if told is None:
            return goal
        before = 0.0
        for index in sorted(self._said_all):
            if index >= self._scene_no:
                break
            words = self._said_all[index]
            if _NIGHT_WORDS.search(words) and not _DUSK_WORDS.search(words):
                before = 2.0
            elif _DUSK_WORDS.search(words):
                before = 1.0
            elif _MORNING_WORDS.search(words):
                before = 0.0
        return before + (goal - before) * _fallen(self.said, heard, share, told)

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
        # A pet that steps up to the bone lying at its nose covers no ground worth a camera move.
        fetches = getattr(self, "_fetch_end", lambda: None)() is not None
        self.world.travel = 0.0 if fetches else _TRAVEL
        _, distance, _ = self._way(1.0, length, heard)
        gone = min(max(walked / distance, 0.0), 1.0) if abs(distance) > 1 else 0.0
        roll = self._roll() * getattr(self, "_slow_roll", 1.0)
        s = self.offset + roll * gone
        shift = float(self.world.behind_its_end(s))
        # What lies or stands on the ground is part of the place: it goes back with the ground
        # as the walker comes on, and is where the place put it once the walker has arrived
        # (the end of this scene's own walk, which an ambling pet takes further than the roll).
        lying = float(self.world.scroll(s) - self.world.scroll(self.offset + roll))
        if getattr(self.world, "_layered", None) is not None:
            lying += self._still_off
        self._behind = lying
        # A stride covers both the on-screen path and the ground passing under it.
        walked += self.world.scroll(self.offset) - self.world.scroll(s)
        x, walked, moving = self._at_the_edges(ms - opening, length, heard, tall, x, walked, moving)
        ground += self._round_the_bush(x, tall)
        hour = self._hour(share, heard)
        place: Any = self.world
        picture = place.behind(s, t, tod=hour).convert("RGBA")
        picture = Image.blend(picture, Image.new("RGBA", picture.size, _PALE), _VEIL)
        light = self.setting.stage.light if self.setting is not None else "day"
        dusk_told = bool(_DUSK_WORDS.search(self.said))
        evening = light == "evening" or dusk_told
        if hour is not None:
            pass  # the place has taken the light of that hour itself, sky and land
        elif evening and not (self.name.endswith("_sunset") and self.name in self.plates):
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
        self.nose_share = None
        ball_at: tuple[Image.Image, int, int] | None = None
        if self.setting is not None:
            bushy = any(prop.name in _BIG_SCENERY and shows_prop(self.name, prop.name)
                        for prop in self.setting.things)
            for prop in self.setting.things:
                had.append(prop.name)
                if prop.name in _PATIENT_PROPS and self.name in _PATIENT_AT:
                    self._patient = prop.picture  # drawn once, as the one the job is for
                    continue
                if not shows_prop(self.name, prop.name, fire=fire):
                    continue
                if prop.name == "flower" and bushy:
                    continue  # the bush is the flowers of the words: no loose bunch beside it
                named = self._named_from(prop.name, heard)
                if named is not None and share < named - 0.02 and not (
                        self._same_before and prop.name in _STANDS_ON):
                    continue  # a thing the words name is not there before they do
                sx, sy = W / self.setting.size[0], H / self.setting.size[1]
                art = prop.picture.resize(
                    (max(1, round(prop.picture.width * sx)),
                     max(1, round(prop.picture.height * sy))),
                    Image.Resampling.LANCZOS,
                )
                left = round(prop.corner[0] * sx)
                if self.facing_right:
                    left = W - left - art.width
                left = self._ahead(prop.name, left, art.width)
                if not prop.carried:
                    left -= round(lying)
                if (prop.name == "fallen_leaves" and not self.person and _SOUGHT.search(self.said)
                        and self._ball_hidden_by(prop, share)):
                    hidden = self._ball_under(art, left, ground, tall, share)
                    if hidden is not None:
                        picture.alpha_composite(hidden[0], hidden[1])
                top = round(self.ground + (prop.corner[1] - self.setting.backdrop.ground_y
                                           * self.setting.size[1]) * sy)
                if prop.carried and not self.person:
                    # What the words have the pet carry home goes along in its mouth.
                    self._mouthed = (art, left, top, 1.0)
                    continue
                if prop.name == "red_ball" and not self.person and not self.facing_right:
                    # The toy lies ahead of the pet's nose, never under it: it is nudged on.
                    wide = self.traveller.width * tall / self.traveller.height
                    left = min(left, round(x - wide / 2 - art.width - 0.05 * tall))
                    there = self._pile_seen()
                    if there is not None and "fallen_leaves" not in had:
                        # It comes out of the pile that hid it, which lies on where it lay.
                        pile, lies, high = there
                        picture.alpha_composite(pile, (max(0, lies), high))
                        left = lies + round(0.12 * pile.width)
                    elif self._found_here and "fallen_leaves" not in had:
                        # It comes out of the pile that hid it, which still lies where it lay.
                        with reading_as(self._library_subject):
                            pile = prop_picture(
                                "fallen_leaves", max(8, round(_PILE_TALL * art.height)))
                        if pile is not None:
                            # Lying flat, as it lay.
                            pile = pile.resize(
                                (round(_PILE_WIDE * art.width), pile.height),
                                Image.Resampling.LANCZOS)
                            # Where the scene before left it: at the pet's front paws. The
                            # ball lies in the far side of the leaves that hid it.
                            lies = max(0, round(x - _PILE_AT * wide - pile.width))
                            picture.alpha_composite(
                                pile, (lies, round(top + art.height - 0.85 * pile.height)))
                            left = lies + round(0.12 * pile.width)
                    ball_at = (art, left, top)  # laid over the other things of the place
                    continue
                if prop.name in _FETCHED and not self.person:
                    if self._fetch_end() is not None:
                        # Where the pet comes to stand (clear of what its plate paints) the bone
                        # lies right under its lowered nose: it never flies up to the mouth.
                        wide = self.traveller.width * tall / self.traveller.height
                        stop = self._way(1.0, length, heard)[0]
                        left = max(left, round(stop - _NOSE_DOWN * wide - 0.8 * art.width))
                    self._mouthed = (art, left, top, self._carry(share, heard))
                    continue  # drawn at its mouth, or lying where it is, once the walker is
                aside = self._aside(prop.name, share, heard)
                if 0.02 < aside < 0.999 and not self.person:
                    # Held up by the trunk's end, then laid down by the way's side.
                    far = _aside_far(left, art.width)
                    if art.width < _CARRIED_WIDE * tall:  # what a trunk lifts is read at a glance
                        grown = _CARRIED_WIDE * tall / art.width
                        big = art.resize((round(art.width * grown), round(art.height * grown)),
                                         Image.Resampling.LANCZOS)
                        top -= big.height - art.height
                        art = big
                    self._carried = (art, left, top, far, aside)
                    continue
                if aside > 0:  # lifted off the way and laid down by its side
                    left += round(_aside_far(left, art.width) * aside)
                    top -= round(_LAID_BACK * H * aside + 0.16 * H * math.sin(math.pi * aside))
                picture.alpha_composite(*stirred(art, (left, top), prop.name, t))
            if ball_at is not None:
                picture.alpha_composite(ball_at[0], (ball_at[1], ball_at[2]))
        end_x = self._stops_at_x() - shift
        before_car = picture.copy() if self.person and self.name == "crossing" else None
        if self.ducking and _HALTS_TRAFFIC.search(self.said):
            _stopped_car(picture, ground, share, self._go_at, tall)
        elif (self.person and self.name == "crossing" and not self.ducking
              and not self._car_comes_later):
            _passing_car(picture, ground, ms / 1000, tall, end_x)  # waits clear of the officer
        if before_car is not None:
            _pole_in_front(picture, before_car)
        if self.person:
            self._job_things(picture, end_x, ground, tall, had, share, heard)
        self._child(layer, x, ground, tall, moving, t, share, shift, heard)
        self._others(layer, x, ground, tall, moving, t, share, shift)
        visit = Image.new("RGBA", layer.size)  # kept apart: the bone and the tag follow the dog
        self._visitor(visit, self._stops_at_x() - shift, ground, tall, share, t, heard)
        if self.person:
            # A patient stands by where the walker is once it stands, so both stay in the picture.
            self._helped(layer, x if moving < 0.05 else end_x, ground, tall, t, share, fire)
        acts = _gestures(self.said, share, heard)
        if self._tends():
            first = next((begin for sentence, begin, _last in _spans(self.said, heard)
                          if _ACTS["examine"].search(sentence)), None)
            if first is not None:  # the tube stays on the chest until the listening is over
                acts["examine"] = max(
                    acts.get("examine", 0.0), smooth(first - 0.03, first + 0.04, share))
            acts["examine"] = self._listens(share, acts.get("examine", 0.0), heard)
        walker.patient_at = (
            (_EXAMINED_AT - _CHEST_NEARER, 0.5 * company._CHILD_TALL) if self._tends() else None)
        self._signals(acts, moving, t, share, length, heard)
        if self.ducking and "giơ tay" in self.said.lower():  # up until the last duck is over
            acts["wave"] = max(acts.get("wave", 0.0), self._holding(share))
        if self.person and _HALTS_TRAFFIC.search(self.said):
            acts["stop"] = acts.get("wave", 0.0)  # a hand put up to halt a car, not to greet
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
        if (not self.person and self._carried is None
                and current_subject() in rig_motion.TRUNK_SUBJECTS):  # it swings up, and down again
            raised = max((smooth(first, first + _TRUNK_SWINGS_MS, ms)
                          * (1 - smooth(last, last + _TRUNK_SWINGS_MS, ms))
                          for first, last in [*self.calls, *self.lifts]), default=0.0)
            raised = max(raised, min(1.0, 2.5 * water))
            if raised > 0.01:
                acts |= {"call": raised, "trunk": raised}
            else:
                acts.pop("call", None)
                acts.pop("trunk", None)
        lifting = self._trunk_lifts(share, heard)
        if lifting is not None:  # down to the thing, up with it, down again to lay it aside
            acts |= {"call": lifting, "trunk": lifting}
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
        fronts = None
        if self.person and current_subject() in rig_motion.PROFESSIONS:
            # A posed profession keeps its side view, where its own arm acts. Only to greet it
            # turns to us, when its sheet draws it greeting from the front.
            fronts = self._greets_in_front(walker, acts, ms, share, length, heard)
            turn = 0.0 if fronts is None else fronts[0]
        if not self.person and current_subject() not in DRAWN_WALK_SUBJECTS:
            turn = 0.0  # its front redraw is another elephant: it greets with its side's ears
        if turn > 0.01 and not self.person:
            # Turning to us it calls from its front (``_pet_acts``): its side view does not throw
            # the head up first, to be swapped for the next view a few frames later.
            for held in ("call", "trunk"):
                acts.pop(held, None)
        away: float = 0.0
        self._away: float = 0.0
        if self._looks_away():  # at the end of its story it looks away, to the house
            away = smooth(_LOOKS_AWAY, 0.88, share)
        # It turns standing, never on the move: while it still walks it keeps its side, the one
        # view that steps, and it turns as it comes to rest.
        turn, away = _turned_at_rest(turn, moving), _turned_at_rest(away, moving)
        self._away = away
        self._turn: float = turn
        if turn > 0.3 or away > 0.3:
            moving = 0.0  # the views turned to us and away from us have no step
        self._holds(acts, ms, share, heard)
        self._ends_on_act(acts, share, heard)
        if fronts is not None:
            acts.pop("wave", None)  # its hand goes up once it faces us, not on its side before
        # Who stops a car stands turned to it, the palm held up to its driver: the car comes up
        # the road behind the way the walker came (see ``_stopped_car``).
        to_car = self.person and self.ducking and bool(_HALTS_TRAFFIC.search(self.said))
        own = Image.new("RGBA", layer.size) if to_car else layer
        _draw_turning(
            walker, own, x, ground, turn, travelled=walked, moving=moving, seconds=t,
            away=away, tall=tall, gestures=acts, soften=not self.person,
            raised=acts.get("wave", 0.0) * min(1.0, 1.5 * turn) if self.person else 0.0,
            greeting=0.0 if fronts is None else fronts[1] * smooth(0.9, 1.0, turn),
        )
        if to_car:
            layer.alpha_composite(_mirrored_at(own, x))
        nose = _nose_in(own, getattr(walker, "nose_spot", None)) if turn < 0.3 else None
        sounded = self._sounded(share, heard) if current_subject() in DRAWN_WALK_SUBJECTS else 0.0
        self._laid = 0.0
        self._drops: tuple[float, float] | None = None
        if self._brings_toy():  # it lays the toy down by its feet once it is in the room
            self._laid = smooth(0.52, 0.64, share)
        elif self._visitor_scene() and self._mouthed is not None:
            # It sets the bone down before it barks, standing: never while it still walks,
            # when the bone would go on ahead of it by itself. It falls from the mouth, in the
            # time a thing takes to fall, to one spot before its feet.
            # Its time as it is (not eased): the height below goes by its square, as things fall.
            falls = min(0.12, _FALLS_MS / max(length, 1.0))
            self._laid = min(max((share - _LAYS_AT) / falls, 0.0), 1.0)
            self._drops = (x, ground + _BEFORE_FEET * tall)
        if not self.person and current_subject() in DRAWN_WALK_SUBJECTS:
            self._pet_acts(
                layer, t, tall, barks, _told_over(self.said, share, heard, _WAGS),
                still=moving < 0.05, sniff=_told_over(self.said, share, heard, _SNIFFS),
                calling=sounded,
            )
        if self._carried is not None:
            self._hold_up(picture, layer, getattr(walker, "trunk_spot", None))
        if self._mouthed is not None:
            self._to_mouth(layer, nose)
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
        if end is not None and x - walker.width * tall / walker.height / 2 > 0:
            company.sip(picture, end, level + 4 if behind is not None else ground,
                        self._water(share, heard, company.SIP), t)
        if fire:  # under where the water from the nozzle comes down, so it lands on it
            self._fire(picture, company.hose_end(layer), end_x, ground, tall, share, heard)
        tip = None
        if water > 0:
            spot = getattr(walker, "trunk_spot", None)
            if self.person:
                tip = company.hose_end(layer)
            elif spot is not None:
                tip = (round(spot[0]), round(spot[1]))
            elif acts.get("call", 0.0) > 0.5:  # a trunk that is not up yet sprays nothing
                tip = company.trunk_tip(layer)
            # Walking out of the picture it takes its water along: none comes from the edge.
            front = x - walker.width * tall / walker.height / 2
            water *= 1.0 - smooth(0.0, _SPRAY_OUT * W, -front)
        if tip is not None and water > 0:
            company.spray(picture, tip, water, t, forward=self.person,
                          onto=None if self.person else company.back_of(layer))
        self._boxed(x, ground, walker.width * tall / walker.height, tall)
        if nose is not None:
            left, top, right, bottom = self.box
            self.nose_share = ((nose[0] - left) / max(right - left, 1),
                               (nose[1] - top) / max(bottom - top, 1))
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
            self._caption(picture, layer, sounded, t, visit)
        if self.role != told_story.INTRO:  # a slow push in, so a still place is not frozen
            picture = self._pushed_in(picture, x, ground, share)
        if self.facing_right:  # the whole world runs the other way round
            picture = picture.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            self.box = (W - self.box[2], self.box[1], W - self.box[0], self.box[3])
        return _dipped(
            picture.convert("RGB"), ms, self.duration_ms,
            opening=self._place_before, closing=self._place_after,
        )

    def _closing(self) -> bool:
        """Whether this is the last scene of a posed profession's story, which ends on an act."""

        return (self.person and current_subject() in rig_motion.PROFESSIONS
                and self._scene_no >= self.count)

    def _acts_from(self, heard: list[tuple[str, float, float]] | None) -> float | None:
        """The share of the scene at which the person stops walking to act: where the words
        first tell of an act of the hands. The last scene of a profession's story ends on one
        even when the words tell none: a wave goodbye with its last sentence."""

        spans = _spans(self.said, heard)
        told = next((first for sentence, first, _last in spans if any(
            _ACTS[name].search(sentence) for name in _HAND_ACTS)), None)
        if told is None and self._closing():
            told = spans[-1][1] if len(spans) > 1 else 0.7
        return told

    def _ends_on_act(
        self, acts: dict[str, float], share: float, heard: list[tuple[str, float, float]] | None,
    ) -> None:
        """The last scene keeps its last act up to the end (the cook stirs on, the doctor waves
        on), where the words tell none it waves goodbye: the story never ends on idling."""

        if not self._closing():
            return
        spans = _spans(self.said, heard)
        last = next(((name, first) for sentence, first, _last in reversed(spans)
                     for name in _HAND_ACTS if _ACTS[name].search(sentence)), None)
        if last is None and any(acts.get(kind, 0.0) > 0.5 for kind in _HELD_KINDS):
            return  # it holds its book: telling the story is the act
        name, first = last if last is not None else ("wave", self._acts_from(heard) or 0.7)
        acts[name] = max(acts.get(name, 0.0), smooth(first - 0.03, first + 0.04, share))

    def _greets_in_front(
        self, walker: Any, acts: Mapping[str, float], ms: float, share: float, length: float,
        heard: list[tuple[str, float, float]] | None,
    ) -> tuple[float, float] | None:
        """How far a posed profession is turned to us to greet, and how far its hand is up
        there: it turns first, greets, and at the end of the greeting lowers the hand before it
        turns back. ``None`` when it greets on its side as before: its sheet draws no figure
        greeting from the front, a hand held up to the traffic is no greeting, and with a
        thing in its hand it would lose the thing."""

        if not (getattr(walker, "has_view", None) and walker.has_view("front")
                and walker.has_view("front_wave")):
            return None
        if self.ducking or _HALTS_TRAFFIC.search(self.said):
            return None
        officer = current_subject() == "police_officer"
        if officer and self.name == "crossing":
            return None
        spans = _spans(self.said, heard)
        if (self._carried_in() is not None
                or any(_TELLS_STORY.search(sentence) for sentence, _first, _last in spans)
                or any(name in _HELD_KINDS for _start, _end, name in (
                    self.setting.gestures if self.setting else ()))):
            return None
        told = [[name for name in _HAND_ACTS if _ACTS[name].search(sentence)]
                for sentence, _first, _last in spans]
        stays = self._closing() or (officer and self.name == "street")
        greetings = [
            (first, 2.0 if stays and not any(told[at + 1:]) else last + 0.04)
            for at, (_sentence, first, last) in enumerate(spans) if told[at] == ["wave"]
        ]
        if not greetings and self._closing() and not any(told):
            greetings = [(self._acts_from(heard) or 0.7, 2.0)]  # it waves goodbye
        turns, rises = _GREET_TURN_MS / length, _GREET_UP_MS / length
        turned = max((smooth(first, first + turns, share)
                      * (1 - smooth(last + rises, last + rises + turns, share))
                      for first, last in greetings), default=0.0)
        raised = max((smooth(first + turns, first + turns + rises, share)
                      * (1 - smooth(last, last + rises, share))
                      for first, last in greetings), default=0.0)
        busy = max((weight for name, weight in acts.items()
                    if name in _BUSY_HANDS), default=0.0)
        free = 1 - smooth(0.0, 0.3, busy)  # a hand at its work does not greet
        return turned * free, raised * free

    def _signals(
        self, acts: dict[str, float], moving: float, t: float, share: float, length: float,
        heard: list[tuple[str, float, float]] | None,
    ) -> None:
        """A police officer's hand at its work. Standing at the crossing it signals the traffic:
        the palm goes up and down all the while it stands (only once it stands: a waving walker
        would be played by the code-bent frames). Saying goodbye in the street it keeps waving
        to the end of the scene, not standing idle. The hand comes up over a moment: it is not
        up for the one frame of a cut, where the officer stands too before it sets off, and it
        does not jump to where its waving is."""

        if not self.person or current_subject() != "police_officer":
            return
        stood = (1 - smooth(0.0, 0.05, moving)) * 0.5 * (1 + math.sin(2 * math.pi * t / 2.6))
        rise = _PALM_MS / length
        if self.name == "crossing" and not self.ducking:
            acts["wave"] = max(acts.get("wave", 0.0), stood * smooth(0.0, rise, share))
        if self.name == "street":
            first = next((begin for sentence, begin, _last in _spans(self.said, heard)
                          if _ACTS["wave"].search(sentence)), None)
            if first is not None:
                waves = stood * smooth(first, first + rise, share)
                acts["wave"] = max(acts.get("wave", 0.0), waves)

    def _picked_at(self, heard: list[tuple[str, float, float]] | None) -> float:
        """The share of the scene at which the words have the vegetables picked and put in."""

        return next((first + 0.5 * (last - first) for sentence, first, last in _spans(
            self.said, heard) if _ACTS["pick"].search(sentence)), 0.5)

    def _carried_in(self) -> str | None:
        """What the person already holds as this scene begins: what the earlier scenes' words put
        in its hand last (a book told of stays in the hand through the scenes after it)."""

        kind = None
        for number in sorted(self._said_all):
            if number >= self._scene_no:
                break
            kind = _holds(self._said_all[number]) or kind
        return kind

    def _holds(
        self, acts: dict[str, float], ms: float, share: float,
        heard: list[tuple[str, float, float]] | None,
    ) -> None:
        """A person posed by its own skeleton keeps in its hand what the words put there, from
        the words to the end of the story, or until the words put something else there."""

        if not (self.person and current_subject() in rig_motion.PROFESSIONS):
            return
        now = {kind: max((smooth(start, start + _HOLD_IN_MS, ms)
                          for start, _end, name in (self.setting.gestures if self.setting else ())
                          if name == kind), default=0.0) for kind in _HELD_KINDS}
        for sentence, first, _last in _spans(self.said, heard):
            if _TELLS_STORY.search(sentence) and not _holds(sentence):
                now["has_book"] = max(now["has_book"], smooth(first, first + 0.04, share))
        before = self._carried_in()
        replaced = max(now.values())
        for kind in _HELD_KINDS:
            acts[kind] = max(now[kind], (1.0 - replaced) if kind == before else 0.0)

    def _trunk_lifts(
        self, share: float, heard: list[tuple[str, float, float]] | None,
    ) -> float | None:
        """How high a trunk is that moves a thing out of the way: low until it has hold of the
        thing, and low again as it lays it down. ``None`` in a scene in which it moves none."""

        if (self.person or current_subject() not in rig_motion.TRUNK_SUBJECTS
                or not _MOVED.search(self.said) or self.setting is None):
            return None
        name = next((prop.name for prop in self.setting.things if prop.name in _MOVABLE), None)
        return None if name is None else trunk_height(self._aside(name, share, heard))

    def _hold_up(
        self, picture: Image.Image, layer: Image.Image,
        spot: tuple[float, float] | None = None,
    ) -> None:
        """The thing in the way: taken up at the trunk's end (``spot``, where that is known),
        carried hanging from it, and laid down aside."""

        art, left, top, far, aside = self._carried  # type: ignore[misc]
        tip = company.trunk_tip(layer) if spot is None else (round(spot[0]), round(spot[1]))
        high = trunk_height(aside)
        low = (company.trunk_end(layer, _TRUNK_HANGS)
               if spot is None and current_subject() in rig_motion.TRUNK_SUBJECTS
               and high < _TRUNK_LEVEL[1] else None)
        if tip is not None and low is not None:  # hanging, its end is not the highest point ahead
            lifted = smooth(*_TRUNK_LEVEL, high)
            box = layer.getchannel("A").getbbox() or (0, 0, *layer.size)
            if low[1] < box[1] + _TRUNK_UP * (box[3] - box[1]):
                lifted = 1.0  # drawn raised already: nothing of it hangs so low any more
            tip = (round(low[0] + (tip[0] - low[0]) * lifted),
                   round(low[1] - 12 + (tip[1] - low[1] + 12) * lifted))
        grip = round(0.82 * art.width)  # the thick end is the one the trunk holds
        home = (left + grip, top + art.height // 2)
        laid = (home[0] + far, home[1] - round(_LAID_BACK * H))
        if tip is None:
            picture.alpha_composite(art, (round(left + far * aside), top))
            return
        held = (tip[0], tip[1] + 8)
        code = current_subject() in rig_motion.TRUNK_SUBJECTS
        # A trunk takes hold while it is still low (``trunk_height``) and lets go once it is again.
        up = smooth(0.02, 0.12, aside) if code else smooth(0.02, 0.16, aside)
        down = smooth(0.84, 0.98, aside) if code else smooth(0.8, 0.98, aside)
        x = home[0] + (held[0] - home[0]) * up
        y = home[1] + (held[1] - home[1]) * up - 0.06 * H * math.sin(math.pi * up)
        x += (laid[0] - held[0]) * down
        y += (laid[1] - held[1]) * down - 0.06 * H * math.sin(math.pi * down)
        # Held by a trunk it hangs down in front of the tusks, its thin end low.
        hangs = 60.0 * trunk_height(aside) if code else 8.0
        angle = hangs * up * (1 - down) + 3.0 * math.sin(6.0 * aside) * up * (1 - down)
        # Held up it is drawn smaller, so its free end does not reach over the scene behind it.
        # A trunk's thing stays the very sprite lying on the way: as thick, as solid.
        shrink = 1.0 if code else 1.0 - _HELD_SHRINK * up * (1 - down)
        if shrink < 0.999:
            art = art.resize(
                (max(2, round(art.width * shrink)), max(2, round(art.height * shrink))),
                Image.Resampling.LANCZOS)
            grip = round(0.82 * art.width)
        span = 2 * art.width
        board = Image.new("RGBA", (2 * span, 2 * span))
        board.paste(art, (span - grip, span - art.height // 2))
        board = board.rotate(angle, Image.Resampling.BICUBIC, center=(span, span))
        if code:
            # Kept whole inside the picture: the held thing is moved in from an edge, as far as
            # it is still in the trunk (one that walks out of the picture takes it along).
            seen = board.getbbox()
            if seen is not None:
                inside = min(max(x, span - seen[0] + 4), W - 4 - (seen[2] - span))
                x = min(max(inside, x - _GRIP_SLIPS * W), x + _GRIP_SLIPS * W)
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
        share: float = 0.0, heard: list[tuple[str, float, float]] | None = None,
    ) -> None:
        """The things of the job its words tell of here (a pot on the stove, the vegetables,
        the pupils of a class), standing on the ground ahead of where the walker stops."""

        for number, name in enumerate(job_things(self.name, self.said, had)):
            high = max(8, round(_JOB_TALL[name] * tall))
            art = prop_picture(name, high) if name in ("vegetables", "pupils") else job_prop(
                name, high)
            if art is None and name == "basket" and share >= self._picked_at(heard):
                art = job_art.drawn("basket_full", high)  # the picked vegetables are in it
            if art is None:  # no library picture: drawn in code where this module draws it
                art = job_art.drawn(name, high)
            if art is None:  # nothing to draw: reported missing, not drawn
                continue
            middle = end_x - (_JOB_AHEAD.get(name, 0.78) + _JOB_APART * number) * tall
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
        art = next((found for found in (
            job_prop(name, max(8, round(_FIRE_TALL * tall))) for name in (*_FIRES, "fire"))
            if found is not None), None)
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

        told = _patient_of_the_words(self.name, self.said, getattr(self, "_brought", ()))
        if told or self._patient is not None:
            child = self._patient or self._figure("lost_child")
            if child is not None:
                # One the script has put in the room waits within reach in each of its scenes:
                # nearer only for the words of the examining, it would jump at the cuts.
                examined = self._patient is not None or _ACTS["examine"].search(self.said)
                near = _EXAMINED_AT if examined else 0.55
                # A drawn figure looks the walker's way and is turned round to face it. The
                # library's own picture of a patient looks the other way already, until a place
                # laid out for a walker that looks left turns its things over with it.
                turned = self._patient is None or bool(self.setting and self.setting.mirrored)
                company.stand_child(layer, child, end_x - near * tall, ground, tall, 0.0, t,
                                    turned=turned,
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
        # Close from the first frame on, so the view goes along with the walker all the way:
        # what is near goes by, and the far land (``PlaceWorld.look``) goes by more slowly.
        # (a place in layers goes by under the walker's own steps: no slow move of the view
        # besides, which would creep on after it has stopped)
        steady = getattr(self.world, "_layered", None) is not None
        if self._scene_no >= self.count:
            # The story ends on the whole place: the camera goes back as the last words come.
            push *= 1.0 - smooth(_PULLS_BACK[0], _PULLS_BACK[1], share)
        zoom = 1 + push * (1.0 if steady else 1.0 + smooth(0.0, 1.0, share))
        left = (0.5 * W if steady else min(max(x, 0.0), float(W))) * (1 - 1 / zoom)
        behind = _FAR_BEHIND * (left - 0.5 * W * (1 - 1 / zoom))
        self.world.look = behind  # type: ignore[attr-defined]
        wide, high = picture.size
        top = min(ground, float(high)) * (1 - 1 / zoom)
        # One scene is seen from nearer and the next from farther off (``told_story.shot``): a
        # view of the picture as drawn, which leaves the far land's own place as it is.
        x0, y0, x1, y1 = self.box
        left, top, right, _bottom = told_story.nearer(
            (left, top, left + wide / zoom, top + high / zoom), zoom,
            min(told_story.shot(self._scene_no, self.count, share), max(0.0, _NEAREST - zoom)),
            x, float(y0), ground,
            (wide, high),
        )
        zoom = wide / (right - left)
        near = picture.resize(
            picture.size, Image.Resampling.BICUBIC,
            box=(left, top, left + wide / zoom, top + high / zoom),
        )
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
            return smooth(at + 0.03, at + 0.12, share)
        return 0.0

    def _pickup_at(self, heard: list[tuple[str, float, float]] | None) -> float:
        spans = _spans(self.said, heard)
        # As soon as it has said it sees it: the bone lies just ahead of its nose, a step away.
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
        if self._turn > 0.5 and self._away < 0.3:
            # Looking at us it is alive too: it breathes and tilts its head a little.
            box = layer.getchannel("A").point(lambda v: 255 if v > 90 else 0).getbbox()
            if box is not None:
                full = smooth(0.5, 1.0, self._turn)
                up = 1 + 0.014 * full * math.sin(2 * math.pi * 0.7 * seconds)
                lean = 0.035 * full * math.sin(2 * math.pi * 0.45 * seconds)
                layer.paste(layer.transform(
                    layer.size, Image.Transform.AFFINE,
                    (1, lean, -lean * box[3], 0, 1 / up, box[3] - box[3] / up),
                    Image.Resampling.BICUBIC))
        if (barks and self._turn > 0.5) or calling > 0.5:
            lift = round(0.045 * tall * max(0.0, math.sin(2 * math.pi * 2.4 * seconds)))
            if lift:
                moved = Image.new("RGBA", layer.size, (0, 0, 0, 0))
                moved.alpha_composite(layer, (0, 0), (0, lift))
                layer.paste(moved)

    def _to_mouth(self, layer: Image.Image, nose: tuple[float, float] | None = None) -> None:
        """The bone between the pet's teeth: it follows the head, so it is drawn on the layer,
        and between where it lay and the mouth while it is being taken up."""

        art, left, top, carry = self._mouthed  # type: ignore[misc]
        box = layer.getchannel("A").point(lambda v: 255 if v > 90 else 0).getbbox()
        if box is None:
            return
        drops = getattr(self, "_drops", None)
        if self._away > 0.3:  # it has looked away: the bone lies by its feet
            lies = (box[0] - art.width // 2, box[3] - art.height) if drops is None else (
                round(drops[0] - art.width / 2), round(drops[1] - art.height))
            layer.alpha_composite(art, (max(lies[0], 0), max(lies[1], 0)))
            return
        wide, high = box[2] - box[0], box[3] - box[1]
        # Facing us (a narrow drawing, not the cross-fade of two views) it holds it across.
        front = smooth(0.4, 0.9, getattr(self, "_turn", 0.0)) * min(
            max((1.3 - wide / max(high, 1)) / 0.4, 0.0), 1.0)
        size = max(art.width, round((0.3 + front * (0.48 * high / max(wide, 1) - 0.3)) * wide))
        # A round toy (a ball) is no bone: it keeps its own size and stays out of the mouth.
        roundish = art.height > 0.7 * art.width
        if roundish:
            size = art.width
        bone = art.resize((size, round(art.height * size / art.width)), Image.Resampling.LANCZOS)
        side = box[0] - 0.4 * size
        mouth = (side + front * (box[0] + wide / 2 - size / 2 - side),
                 box[1] + 0.40 * high - bone.height / 2)
        if nose is not None and not roundish and front <= 0.0:
            # Its rig says where the nose is: the teeth are just under it, up or down.
            mouth = nose[0] - 0.55 * size, nose[1] + 0.05 * high - bone.height / 2
        rise = math.sin(math.pi * carry) * 0.06 * high
        held = None if roundish else snout_of(layer, nose)
        if held is not None:
            # Its own nose, seen from any side: the bone is across the mouth right under it, as
            # far ahead of the head as the nose is at its edge.
            size = max(art.width, round(0.3 * max(wide, 0.62 * high)))
            bone = art.resize((size, round(art.height * size / art.width)),
                              Image.Resampling.LANCZOS)
            half = max((held.right - held.left) / 2, 1.0)
            edge = 1.0 - min(max((held.x - held.left) / half, 0.0), 1.0)
            mouth = (held.x - size / 2 - _OUT_OF_MOUTH * edge * size,
                     held.y + 0.75 * held.high - 0.1 * bone.height)
        if roundish:
            # No mouth holds a ball as big as its head: it pushes it along the ground before its
            # paws, and the ball rolls as far as it goes.
            mouth, rise = (box[0] - 1.02 * size, float(box[3] - bone.height)), 0.0
            bone = _rolled(bone, left + (mouth[0] - left) * carry)
        at = (round(left + (mouth[0] - left) * carry), round(top + (mouth[1] - top) * carry - rise))
        laid = getattr(self, "_laid", 0.0)
        if laid > 0.0 and drops is not None:
            # Let go: it falls, faster and faster, and lies in its own size where it fell,
            # whichever way the pet turns after.
            wide_now = round(bone.width + (art.width - bone.width) * laid)
            bone = art.resize((wide_now, max(1, round(art.height * wide_now / art.width))),
                              Image.Resampling.LANCZOS)
            lying = (drops[0] - bone.width / 2, drops[1] - bone.height)
            at = (round(at[0] + (lying[0] - at[0]) * laid),
                  round(at[1] + (lying[1] - at[1]) * laid * laid))
        elif laid > 0.0:  # put down: from its mouth to the floor ahead of its nose
            lying = (box[0] - 0.9 * bone.width, box[3] - bone.height)
            at = (round(at[0] + (lying[0] - at[0]) * laid),
                  round(at[1] + (lying[1] - at[1]) * laid - 0.05 * high * math.sin(math.pi * laid)))
        lip = muzzle(layer, held) if held is not None and carry >= 1.0 and laid <= 0.0 else None
        layer.alpha_composite(bone, (max(at[0], 0), max(at[1], 0)))
        if lip is not None:
            layer.alpha_composite(lip)

    def _ambles(self) -> bool:
        move = self.move or _USUAL_MOVE[self.role]
        return (move == "stay" and not self.person and self.name in _WAYS
                and self.role == told_story.HELLO)

    def _listens(
        self, share: float, told: float, heard: list[tuple[str, float, float]] | None,
    ) -> float:
        """How far the tube is out to the patient: from when the doctor has come up to the one it
        came to examine, and, when the words say the listening is done, only at the start of that
        scene and again for the deep breath; else as ``told``."""

        if self.move == "go_to" and _PATIENT.search(self.said):
            whole = max(self.duration_ms, 1.0)
            stop = self._stops_at_x()
            came = next((step / 40 for step in range(41)
                         if abs(self._way(step / 40, whole)[0] - stop) < 2.0), 1.0)
            return max(told, smooth(came, came + 0.08, share))
        if not _HEARD_ALL.search(self.said):
            return told
        breath = next((first for sentence, first, _last in _spans(self.said, heard)
                       if _DEEP_BREATH.search(sentence)), None)
        again = 0.0 if breath is None else smooth(breath - 0.03, breath + 0.04, share)
        return max(1.0 - smooth(_HEARD_BY, _HEARD_BY + 0.07, share), again)

    def _tends(self) -> bool:
        """Whether a patient waits in this scene's place for the person to look after."""

        return (self.person and self.name in _PATIENT_AT and self.setting is not None
                and any(prop.name in _PATIENT_PROPS for prop in self.setting.things))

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
                takes = 0.42 if current_subject() in rig_motion.TRUNK_SUBJECTS else 0.22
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

    def footfalls(self) -> list[int]:
        """When a foot comes down in this scene, in ms from its start: at each half stride of the
        way it goes, the on-screen path and the ground passing under it, as ``frame`` strides."""

        opening = min(_REVEAL_MS, 0.5 * self.duration_ms) if self.role == told_story.INTRO else 0.0
        length = max(self.duration_ms - opening, 1.0)
        heard = self._heard(opening, length)
        self._go_at = self._ducks_set_off(heard)
        walker: Any = self.traveller
        stride = float(walker._stride()) * self._walker_height() / max(float(walker.height), 1e-6)
        if stride <= 1.0:
            return []
        _, distance, _ = self._way(1.0, length, heard)
        roll = told_story.ROLLS[self.role] * (3.0 if self._ambles() else 1.0)
        falls: list[int] = []
        before: int | None = None
        for ms in range(round(opening), round(self.duration_ms), _FOOT_MS):
            share = min(max((ms - opening) / length, 0.0), 1.0)
            _x, walked, moving = self._way(share, length, heard)
            gone = min(max(walked / distance, 0.0), 1.0) if abs(distance) > 1 else 0.0
            walked += self.world.scroll(self.offset) - self.world.scroll(self.offset + roll * gone)
            feet = int(2 * abs(walked) / stride)
            if before is not None and feet != before and moving > 0.3:
                falls.append(ms)
            before = feet
        return falls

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
            if not shows_prop(self.name, prop.name, fire=self.person and bool(
                    company.SPRAY.search(self.said)) and self.name not in _INDOORS):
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

    def _round_the_bush(self, x: float, tall: float) -> float:
        """How far down the picture a pet steps while it passes a bush of the place: it goes
        round it on the near side, its feet on the grass before the bush's foot, instead of
        wading through the leaves with its legs lost in them."""

        if self.person or self.setting is None or current_subject() not in DRAWN_WALK_SUBJECTS:
            return 0.0
        half = 0.5 * self.traveller.width * tall / self.traveller.height
        sx, sy = W / self.setting.size[0], H / self.setting.size[1]
        down = 0.0
        for prop in self.setting.things:
            if prop.name not in _BIG_SCENERY or prop.carried or not shows_prop(
                    self.name, prop.name):
                continue
            wide = prop.picture.width * sx
            left = prop.corner[0] * sx
            if self.facing_right:
                left = W - left - wide
            left = self._ahead(prop.name, round(left), round(wide))
            left -= round(getattr(self, "_behind", 0.0))
            over = min(left + wide, x + half) - max(left, x - half)
            foot = (prop.corner[1] - self.setting.backdrop.ground_y * self.setting.size[1]
                    + prop.picture.height) * sy
            step = max(foot, 0.0) + _BEFORE_BUSH * H
            down = max(down, step * smooth(0.0, 0.5 * half, over))
        return down

    def _named_from(self, name: str, heard: list[tuple[str, float, float]] | None) -> float | None:
        """The share of the scene at which the words first name the prop ``name``, or ``None``
        when they never do (the prop is then there the whole scene, as the script put it)."""

        return next((first for sentence, first, _last in _spans(self.said, heard)
                     if props_said(name, sentence)), None)

    def _ahead(self, name: str, left: float, wide: float) -> int:
        """Where a thing a pet goes to lies: always ahead of it. The pet faces left as drawn, so
        what the place put on the right (behind it) is laid on the left side instead."""

        if ((not self.person and name in _AHEAD_PROPS) or (self.person and name in _FIRES)
                ) and left + wide / 2 > W / 2:
            left = W - left - wide
        return round(left)

    def _off_the_pile(self) -> float | None:
        """Where a pet stands that looks at the pile of leaves lying ahead of it: clear of the
        pile, never on it, so the walk to it that the words tell of next has ground to cover."""

        if self.person or self.setting is None or current_subject() not in DRAWN_WALK_SUBJECTS:
            return None
        for prop in self.setting.things:
            if prop.name != "fallen_leaves" or prop.carried:
                continue
            sx = W / self.setting.size[0]
            left, wide = prop.corner[0] * sx, prop.picture.width * sx
            if self.facing_right:
                left = W - left - wide
            left = self._ahead(prop.name, left, wide)
            own = self.traveller.width * self._walker_height() / self.traveller.height
            return min(left + wide + _OFF_PILE * own, W - 0.45 * own)
        return None

    def _pile_seen(self) -> tuple[Image.Image, int, int] | None:
        """The pile a found ball lies in, just as the scene before showed it (picture, left
        edge, top), or ``None`` when that scene laid out none."""

        prop = next((prop for prop in getattr(self, "_things_before", ())
                     if prop.name == "fallen_leaves" and not prop.carried), None)
        if prop is None or not self._found_here or self.setting is None:
            return None
        sx, sy = W / self.setting.size[0], H / self.setting.size[1]
        art = prop.picture.resize(
            (max(1, round(prop.picture.width * sx)),
                     max(1, round(prop.picture.height * sy))),
            Image.Resampling.LANCZOS)
        left = prop.corner[0] * sx
        if self.facing_right:
            left = W - left - art.width
        top = self.ground + (prop.corner[1] - self.setting.backdrop.ground_y
                             * self.setting.size[1]) * sy
        return art, self._ahead("fallen_leaves", left, art.width), round(top)

    def _ball_hidden_by(self, prop: Any, share: float) -> bool:
        return prop is not None and share < 0.7

    def _ball_under(
        self, pile: Image.Image, left: int, ground: float, tall: float, share: float,
    ) -> tuple[Image.Image, tuple[int, int]] | None:
        """The ball the leaves come down on: seen first, then covered as the pile settles."""

        seen = 1.0 - smooth(0.15, 0.55, share)
        if seen <= 0.02:
            return None
        with reading_as(self._library_subject):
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
        there = self._pile_seen()
        if there is not None:  # it stands where the scene before brought it, by the pile
            own = self.traveller.width * self._walker_height() / self.traveller.height
            at = there[1] + there[0].width + 0.42 * own
            return at, at
        if self._found_here:  # it already stands by the pile the ball was under
            return (stop[1], stop[1])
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
        beside: Image.Image | None = None,
    ) -> None:
        """The sound it makes ("meo meo", "gâu gâu") on a crayon tag above its head, as the labels
        of the scenes are, since the drawings have no open mouth for it. ``beside`` is whoever
        stands with it (the visitor it barks at): the tag is the pet's word, so it keeps clear
        of that one's face and stays on the pet's side."""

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
        other = None if beside is None else beside.getchannel("A").getbbox()
        if other is not None and x < other[2] and x + tag.width > other[0]:
            # Over the pet, on the side away from the one it calls to.
            if (other[0] + other[2]) / 2 <= (box[0] + box[2]) / 2:
                x = min(max(x, other[2] + 4), W - tag.width - 4)
            else:
                x = max(min(x, other[0] - tag.width - 4), 4)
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
                            high / tall, turned=True, steps=self.steps.get("father"))

    def _clear_of_scenery(self, x: float) -> float:
        """``x``, or the nearest place to its right where an animal does not reach into the big
        thing its plate paints on the left (the garden shed): its raised trunk and head stand
        clear of it, never over it."""

        edge = _PLATE_LEFT_EDGE.get(self.name)
        if edge is None or self.person:
            return x
        wide = self.traveller.width * self._walker_height() / self.traveller.height
        return max(x, edge * W + 0.58 * wide)

    def _at_the_edges(
        self, local: float, length: float, heard: list[tuple[str, float, float]] | None,
        tall: float, x: float, walked: float, moving: float,
    ) -> tuple[float, float, float]:
        """Where a walker is as the place changes: it walks in over the edge of the still
        picture as a scene begins, and walks out over the other edge as it ends, so a cut never
        finds it standing and never makes it appear. Its steps follow the ground it covers."""

        # (the patient is taken from the place as a frame is painted, after this: the first
        # frame of its scene asks the place itself, or the person would be out for that frame)
        if self._patient is not None or self.ducking or self._tends():
            return x, walked, moving
        if self.person and bool(company.SPRAY.search(self.said)):
            return x, walked, moving  # it stays with the job it is told of
        wide = self.traveller.width * tall / self.traveller.height
        pace = _PACE.get(current_subject() or "", _WALK_PACE) if not self.person else _WALK_PACE
        if pace < _WALK_PACE:
            # A slow walker has one walk, at its own pace (``_way`` starts it at the edge): a
            # way in or out laid over that walk would add to its speed, and it would run.
            return x, walked, moving
        speed = pace * tall / 1000.0  # pixels in a millisecond: a walking pace for its size
        longest = 1800.0 * _WALK_PACE / pace  # a slow walker is given as much longer
        base = x
        # (a pet that finds its bone is by it as the scene begins: the bone lies a step
        # ahead of its nose, not a walk away)
        came_in = (self.role != told_story.INTRO and self._cut_before
                   and not self._joined(after=False)
                   and getattr(self, "_fetch_end", lambda: None)() is None)
        if came_in:
            # (an animal's head is in the picture as the scene begins: a wide one that starts
            # further out leaves the place empty for the first moments)
            edge = W + (_PERSON_EDGE if self.person else _ANIMAL_EDGE) * wide
            first = self._way(0.0, length, heard)[0]
            window = min(max((edge - first) / speed, 700.0), longest)
            if pace < _WALK_PACE:  # it starts nearer, never comes in faster than it walks
                edge = min(edge, first + speed * window)
            if edge > first and local < window:
                u = local / window
                x = base + (edge - first) * (1 - u) ** 2
                moving = max(moving, 1.0 - smooth(0.8, 1.0, u))
        if self._cut_after and not self._joined(after=True):
            edge = -(_PERSON_EDGE if self.person else 0.6) * wide
            last = self._way(1.0, length, heard)[0]
            window = min(max((last - edge) / speed, 700.0), longest)
            # Turned to us it stands: it sets off once it is on its side again, and stays to the
            # cut when its words leave it no time to go.
            left = length * (1.0 - self._faces_us_until(heard))
            if left < window:
                # A slow walker never hurries: with no time for its way out, it stays.
                window = left if left >= _LEAST_LEAVE_MS and pace >= _WALK_PACE else 0.0
            if self._stays_with_the_child() or _short_of_bush(self, -1e6) > -1e6:
                window = 0.0  # (a pet that has stopped at a bush stays by it: never over it)
            if not self.person and company.SPRAY.search(self.said):
                # The trunk is up and the water falls: it has no step for that, it would slide.
                # It goes only when the words leave it the whole of its way out.
                done = max((last_ for sentence, _first, last_ in _spans(self.said, heard)
                            if company.SPRAY.search(sentence)), default=1.0)
                if length * (1.0 - done) < window:
                    window = 0.0
            if window > 0 and last > edge and local > length - window:
                u = (local - (length - window)) / window
                x = base + (edge - last) * u * u
                moving = max(moving, smooth(0.0, 0.15, u))
        return x, walked + (base - x), moving

    def _stays_with_the_child(self) -> bool:
        """Whether a person has come to a child that waits ahead of it (one that is lost, or a
        patient the words alone put there): it stays with the child to the cut, and never walks
        on through it and out of the picture."""

        if not self.person:
            return False
        if company.CHILD.search(self.said) and not company.LED.search(self.said):
            return True
        if company.CHILD.search(self.said) and _WAITS_FOR_HER.search(self.said):
            return True  # brought there to wait for its mother: they wait, they do not walk on
        return _patient_of_the_words(self.name, self.said, getattr(self, "_brought", ()))

    def _faces_us_until(self, heard: list[tuple[str, float, float]] | None) -> float:
        """The share of its scene from which the walker is on its side for good (0 for one that
        never turns to us: a posed profession and a pet without a drawn front keep their side)."""

        if self.person and current_subject() in rig_motion.PROFESSIONS:
            return 0.0
        if not self.person and current_subject() not in DRAWN_WALK_SUBJECTS:
            return 0.0
        return _turned_until(self.said, heard)

    def _faces_us_at(self, heard: list[tuple[str, float, float]] | None) -> list[float]:
        """The shares of its scene at which the walker begins to turn to us (none for one that
        never does, as in ``_faces_us_until``)."""

        if self._faces_us_until(heard) <= 0.0:
            return []
        return _turns_to_us_at(self.said, heard)

    def _looks_away(self) -> bool:
        """Whether a pet looks away, to the house, at the end of its story."""

        return (not self.person and current_subject() in DRAWN_WALK_SUBJECTS
                and self.role == told_story.SUNSET and self.name != "living_room"
                and not _CARRIES.search(self.said) and not _VISITOR.search(self.said)
                and not _SOUNDS.search(self.said))

    def _joined(self, *, after: bool) -> bool:
        """Whether the scene after (or before) this one is in this very place, seen the same:
        a person in a room, or in a place whose view does not go by, is then still where the
        cut left it. It does not walk out by one edge and in again by the other."""

        at = self._scene_no - 1
        other = at + 1 if after else at - 1
        names = getattr(self, "_names", ())
        if not self.person or not 0 <= other < len(names) or names[other] != self.name:
            return False
        if self._same_after if after else self._same_before:
            return False  # one stay at a lying thing has its own way
        world = getattr(self, "world", None)
        return self.name in living.ROOMS or getattr(world, "_layered", None) is None

    def _rough_end(self, at: int) -> float:
        """About where the walker stands as scene ``at`` (from 0) of this place ends."""

        role = self.roles[at]
        move = self._moves_all.get(at + 1) or _USUAL_MOVE[role]
        if role == told_story.INTRO:
            end = X_TRAVELLER - 330.0
        elif move == "enter":
            end = X_TRAVELLER + 60.0
        elif move == "cross":
            end = X_TRAVELLER - 290.0
        elif move == "go_to":
            end = X_TRAVELLER + _BY_PATIENT
        else:
            end = X_TRAVELLER + _STAND_AT[role]
        return float(_STOP_BY.get(self.name, end))

    def _roll(self) -> float:
        """How far the place rolls by in this scene, in road units."""

        return float(told_story.ROLLS[self.role] * (3.0 if self._ambles() else 1.0))

    def _rolled(self) -> float:
        """The ground, in pixels, that goes by under the walker as the place rolls its whole
        way in this scene."""

        world = getattr(self, "world", None)
        if not isinstance(world, PlaceWorld):
            return 0.0
        return float(abs(world.scroll(self.offset) - world.scroll(self.offset + self._roll())))

    def _way(
        self, share: float, length: float, heard: list[tuple[str, float, float]] | None = None,
    ) -> tuple[float, float, float]:
        """Where it stands, how far it has walked in this scene, how full its step is."""

        move = self.move or _USUAL_MOVE[self.role]
        if self._tends() and self.role != told_story.INTRO and move in ("stay", "cross"):
            # By its patient it stays where it came to stand: no cut parts the two, and it
            # does not walk in again to the one it is already with.
            return self._clear_of_scenery(X_TRAVELLER + _BY_PATIENT), 0.0, 0.0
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
            aside = _BY_PATIENT if self.person else -40.0
            start, end = X_TRAVELLER + 390.0, X_TRAVELLER + aside
            goal_way = self._goal_stop()
            if goal_way is not None:  # a pet walks the ground to the prop the words go to
                start, end = goal_way
                off = self._off_the_pile() if self._same_before else None
                if off is not None:  # from where the scene before left it looking at the pile
                    start = max(end, off)
                elif self._same_before:  # or with its nose at the bush it now goes round
                    start = max(end, _nose_at_bush(self) or start)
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
        elif self._off_the_pile() is not None:
            # It comes up to the pile of leaves and stops clear of it, looking: never onto it.
            end = float(self._off_the_pile())  # type: ignore[arg-type]
            start = end + 330.0
        elif self._ball_walk() is not None:
            start, end = self._ball_walk()  # type: ignore[misc]
        elif self._fetch_end() is not None:
            # A pet that is told of its bone walks up to it, nose first, then takes it.
            end = float(self._fetch_end())  # type: ignore[arg-type]
            start = min(X_TRAVELLER + 260.0, end + _TO_THE_BONE)  # a short way: no long wait
        elif self._ambles():
            # An animal does not stand still on its way: it ambles on while the place rolls by.
            start, end = X_TRAVELLER + 200.0, X_TRAVELLER - 200.0
            if current_subject() == "elephant" and self.name == "meadow":
                end = X_TRAVELLER - 70.0  # it halts clear of the tree at the meadow's edge
        else:  # it stands
            off = self._off_the_pile()
            if off is not None:
                return off, 0.0, 0.0
            return self._clear_of_scenery(
                _STOP_BY.get(self.name, X_TRAVELLER + _STAND_AT[self.role])), 0.0, 0.0
        end = _past_the_bush(self, _short_of_bush(
            self, self._clear_of_scenery(_STOP_BY.get(self.name, end))))
        if company.CHILD.search(self.said) and not company.LED.search(self.said):
            end = max(end, X_TRAVELLER + 130.0)  # room for the child it comes to
        if _meets_mother(self.said, self.person):  # room for the mother
            tall = self._walker_height()
            end = max(end, _MOTHER_ROOM * tall + 70.0)
        if self.others:  # room ahead of it for the people who come
            tall = self._walker_height()
            child = bool(company.CHILD.search(self.said))
            room = _BY_OTHERS + _APART * len(self.others) + 0.9 * child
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
        if self.person:  # nobody waves, stirs or picks on the march: it stands still for it
            waves = self._acts_from(heard)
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
        # It turns to us, or away to the house, standing: it has come to where it stops before
        # then, for a view drawn from the front has no step and would slide over the ground.
        turns = [*self._faces_us_at(heard), *((_LOOKS_AWAY,) if self._looks_away() else ())]
        rests = [at - _TURNS_AT_REST for at in turns if at - _TURNS_AT_REST >= _WALKS_FIRST]
        if rests and min(rests) < until:
            to_a_thing = (move == "go_to" or self.name in _STOP_BY
                          or self._ball_walk() is not None or self._fetch_end() is not None)
            if not to_a_thing:  # a shorter way rather than a rush; to a thing it still gets there
                end = start + (end - start) * min(1.0, _NO_RUSH * min(rests) / until)
            until = min(rests)
        go = 0.0
        if self.name == "crossing" and _RED.search(self.said):  # nobody steps out on red
            go = self._turns(heard) if self._green_world is not None else 1.0
            until = 0.95
        if not self.person and current_subject() in rig_motion.TRUNK_SUBJECTS:
            # Its trunk goes up standing (the drawing of the raised trunk has no step): told of
            # as the scene begins it shows it first and walks after, told of later it has
            # stopped by then.
            for sentence, first, last in _spans(self.said, heard):
                if not _ACTS["trunk"].search(sentence) or _DRINKS.search(sentence):
                    continue
                if first <= _WALKS_FIRST:
                    go = max(go, min(last + 0.1, 1.0))
                else:
                    until = min(until, max(first - 0.03, go))
        if not self.person and start != end and not go:
            # Told later in the scene that it goes somewhere ("rồi đi thật khẽ tới đống lá"), an
            # animal stands until those words and walks while they are said: it has not got
            # there before it is told to go.
            spans = _spans(self.said, heard)
            for at, (sentence, first, last) in enumerate(spans):
                if not _SETS_OFF.search(sentence):
                    continue
                if at and first > _WALKS_FIRST:
                    go = first - 0.02
                    until = max(until, min(max(last + 0.1, go + 0.2), 0.95))
                break
        pace = _PACE.get(current_subject() or "", _WALK_PACE)
        self._slow_roll = 1.0
        if not self.person and pace < _WALK_PACE:  # a shorter way, never a hurried one
            tall = self._walker_height()
            far = pace * tall * max(until - go, 0.0) * length / 1000.0
            # The ground that goes by under it as the place rolls is walked too: the place rolls
            # less for a slow walker, and its own way takes what is left of its pace.
            rolled = self._rolled()
            if rolled > 0.5 * far:
                self._slow_roll = 0.5 * far / rolled
                rolled = 0.5 * far
            far = max(far - rolled, 0.0)
            if (self.role != told_story.INTRO and self._cut_before and start > end
                    and move != "stay"):
                # It comes in over the edge of the picture when its pace gives it the time.
                wide = self.traveller.width * tall / self.traveller.height
                start = max(start, W + _ANIMAL_EDGE * wide)
            if abs(start - end) > far:
                if self.role == told_story.INTRO:  # it sets off where it left the paper
                    end = start - math.copysign(far, start - end)
                else:
                    start = end + math.copysign(far, start - end)
        if start > end:
            at = self._scene_no - 1
            if self._joined(after=True):
                # It does not walk on past where the next scene of this place has it.
                end = min(start, max(end, self._rough_end(at + 1)))
            if self._joined(after=False):
                # It goes on from where the scene before left it.
                start = max(end, min(start, max(self._rough_end(at - 1), self._rough_end(at))))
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
    inner = columns[0] + 2 - left  # (a thin pole has no light middle: its shaft is one column)
    ImageDraw.Draw(shaft).rectangle(
        (inner, 0, max(columns[-1] - 2 - left, inner), old.height), fill=255,
    )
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
            spot = (round(x - turned.width / 2), round(y - turned.height / 2))
            layer.alpha_composite(turned, spot)
        return layer
    poses = living.flyer(tag, 40)  # a row of poses: its wings beat as it goes
    for i in range(3):
        small = poses[int(t * 8 + 1.7 * i) % len(poses)]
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
_HAND: Final = 0.32  # of the walker's height: a led child walks this far ahead of it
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
# The way a duck family goes over the road before a halted car: (x, row of the feet, how far
# along), from the near kerb past the car's nose and on along the road behind the person, out of
# the picture. It goes up by no more than a duck's height: a row climbing the picture to the far
# houses would look like birds on the wing beside a person's hand.
_DUCK_STOPS: Final = ((1330.0, 692.0), (760.0, 692.0), (690.0, 676.0), (620.0, 654.0),
                      (520.0, 640.0), (390.0, 632.0), (215.0, 626.0), (-330.0, 620.0))
_DUCK_ROW: Final = 520.0  # where on that way the first one waits
_DUCKS_OVER: Final = 0.97  # of the scene: the first one is at the end of the way


def _measured(stops: tuple[tuple[float, float], ...]) -> tuple[tuple[float, float, float], ...]:
    found, gone = [(*stops[0], 0.0)], 0.0
    for (ax, ay), (bx, by) in zip(stops, stops[1:], strict=False):
        gone += math.hypot(bx - ax, by - ay)
        found.append((bx, by, gone))
    return tuple(found)


_DUCK_WAY: Final = _measured(_DUCK_STOPS)


def _on_the_way(along: float) -> tuple[float, float, float]:
    """Where a duck is that has gone ``along`` the way, and which way it heads (-1 left)."""

    along = max(along, 0.0)
    for (ax, ay, a), (bx, by, b) in zip(_DUCK_WAY, _DUCK_WAY[1:], strict=False):
        if along <= b:
            share = (along - a) / max(b - a, 1e-6)
            return ax + (bx - ax) * share, ay + (by - ay) * share, -1.0 if bx < ax else 1.0
    return _DUCK_WAY[-1][0], _DUCK_WAY[-1][1], -1.0


_DUCKS_GO: Final = 0.14  # the share of the scene at which the first one sets off: while the
# words of their crossing are still heard, not after them
_BIG: Final = 1.2  # the drawing is the thing to look at, so it stands large in the picture
# How tall a person stands, as shares of the frame, wherever its scene is: a street's door
# kept it at 0.4 there while a park let it fill 0.8, so it seemed to grow and shrink.
_PERSON_SHARE: Final = (0.5, 0.62)
# An animal on the countryside way, with a house far behind: never so small that the ducks
# crossing before it (``_MOTHER_DUCK`` tall) look as big as it is.
_ANIMAL_ON_WAY: Final = 0.45  # as tall as the same animal stands in a painted garden
# The child is brought somewhere to wait for its mother: they stay there until she comes.
_WAITS_FOR_HER: Final = re.compile(r"(chờ|đợi) mẹ", re.IGNORECASE)
_MOTHER: Final = re.compile(r"(đón|gặp) mẹ|mẹ (chạy |vội )?(đón|đến|ôm)", re.IGNORECASE)
_PUSH: Final = 0.08  # how far the view moves in over a scene
_PULLS_BACK: Final = (0.7, 0.96)  # the shares of the last scene over which it moves out again
_NEAREST: Final = 1.22  # the nearest view of all: the sky and the roofs of the place stay in it
_LAYS_AT: Final = 0.56  # of its scene: when a pet lets go of what it brought to bark
_FALLS_MS: Final = 560.0  # what it lets go of is on the ground this soon
_BEFORE_FEET: Final = 0.03  # of its height: a thing let fall lies this far nearer us than its feet
# Of the bone: its middle is this far ahead of the nose, held in the teeth.
_OUT_OF_MOUTH: Final = 0.12
_TRAVEL: Final = 260.0  # pixels the ground of a place in layers goes back in one scene
_FAR_BEHIND: Final = 1.4  # the far land is left behind this many times the view's own way
_REVEAL_MS: Final = 3_000.0  # the step off the paper, as the journey tells it
_PALM_MS: Final = 500.0  # an officer's signalling or waving hand comes up over this long
_VEIL: Final = 0.16
_DIP: Final = 0.18  # how pale a scene turns where it meets the next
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
_TO_THE_BONE: Final = 130.0  # pixels: the farthest a pet starts from the bone it walks up to
_PICKUP_FROM: Final = 0.14  # of the scene: the earliest a pet takes up the bone it walks to
_NOSE_DOWN: Final = 0.42  # of its width: how far ahead of its middle a lowered nose is
_BEFORE_BUSH: Final = 0.065  # of the picture's height: how far before a bush's foot it passes
_ANIMAL_EDGE: Final = 0.3  # of its width past the edge: its head is seen as a scene begins
_WALK_PACE: Final = 1.3  # of its height in a second: how a walker comes in and goes out
# The subjects that walk slower than that, whatever the drawing: a heavy animal's skeleton
# stepping at a quick pace pumps its legs.
_PACE: Final = {"elephant": 0.6}
def _short_of_bush(walker: Any, end: float) -> float:
    """``end``, or where a pet stops with its nose at the bush that stands in its way: it does
    not walk on over it, unless the words send it round the bush."""

    setting = getattr(walker, "setting", None)
    if walker.person or setting is None or _ROUND_IT.search(walker.said):
        return end
    mine = walker.traveller.width * walker._walker_height() / walker.traveller.height
    sx = W / setting.size[0]
    for prop in setting.things:
        if prop.name not in _BIG_SCENERY or prop.carried or not shows_prop(
                walker.name, prop.name):
            continue
        wide = prop.picture.width * sx
        left = prop.corner[0] * sx
        if walker.facing_right:
            left = W - left - wide
        right = walker._ahead(prop.name, round(left), round(wide)) + wide
        if end - 0.5 * mine < right:
            end = max(end, min(right + 0.42 * mine, W - 0.6 * mine))
    return end


def _nose_at_bush(walker: Any) -> float | None:
    """Where a pet stood in the scene before, short of the bush this scene sends it round."""

    setting = walker.setting
    if walker.person or setting is None:
        return None
    mine = walker.traveller.width * walker._walker_height() / walker.traveller.height
    sx = W / setting.size[0]
    for prop in setting.things:
        if prop.name in _BIG_SCENERY and not prop.carried and shows_prop(walker.name, prop.name):
            wide = prop.picture.width * sx
            left = prop.corner[0] * sx
            if walker.facing_right:
                left = W - left - wide
            right = walker._ahead(prop.name, round(left), round(wide)) + wide
            return float(min(right + 0.42 * mine, W - 0.6 * mine))
    return None


def _past_the_bush(walker: Any, end: float) -> float:
    """``end``, or where a pet sent round a bush comes out on its far side: it passes before
    the bush and stops clear of it, not standing in its leaves."""

    setting = getattr(walker, "setting", None)
    if walker.person or setting is None or not _ROUND_IT.search(walker.said):
        return end
    mine = walker.traveller.width * walker._walker_height() / walker.traveller.height
    sx = W / setting.size[0]
    for prop in setting.things:
        if prop.name not in _BIG_SCENERY or prop.carried or not shows_prop(
                walker.name, prop.name):
            continue
        wide = prop.picture.width * sx
        left = prop.corner[0] * sx
        if walker.facing_right:
            left = W - left - wide
        left = walker._ahead(prop.name, round(left), round(wide))
        if left - 0.5 * mine < end < left + wide + 0.5 * mine:
            end = max(left - 0.5 * mine, 0.6 * mine)
    return end


_ROUND_IT: Final = re.compile(r"(?<!\w)(quanh|vòng qua)(?!\w)", re.IGNORECASE)
_BIG_SCENERY: Final = frozenset({"flower_bush"})  # taller than the pet: it goes up to, not into
# What the scene before already showed is there before this one's words name it.
_STANDS_ON: Final = _BIG_SCENERY | {"fallen_leaves"}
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
# The light of the library's crossing, as shares of the plate: across, then down its three lamps.
_LAMPS: Final = (0.6384, 0.2361, 0.2611, 0.2856)
_LAMP_HALF: Final = 0.0062  # of the width: half a lamp
_LAMP_OUT: Final = 0.34  # how bright a lamp that is not lit is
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
    # What a doctor says with the tube on the patient: the arm is out to the one examined.
    "examine": re.compile(r"tim bạn đập|(hít|thở)( vào| ra)? thật sâu", re.IGNORECASE),
    "pick": re.compile(r"hái|nhặt|cắm|cúi xuống|chọn|bỏ vào"),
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
# What was looked for is found: the story is still where the scene before left it.
_FOUND: Final = re.compile(r"đây rồi|tìm (thấy|ra|được)|thấy (quả |trái )?bóng", re.IGNORECASE)
# A thing lying on the ground that two scenes in a row can both be at.
# (a scent it has caught is followed on from where it was caught)
_LYING_THERE: Final = (
    re.compile(r"đống lá|lá (rụng|khô)", re.IGNORECASE),
    re.compile(r"đánh hơi|(?<!\w)mùi(?!\w)|(?<!\w)ngửi(?!\w)", re.IGNORECASE),
)
_PILE_TALL: Final = 0.85  # the pile a found ball lies in, of the ball's height
_PILE_WIDE: Final = 2.6  # and of its width
_PILE_AT: Final = 0.1  # of the pet's width: the found pile's near edge, ahead of its middle
_OFF_PILE: Final = 0.75  # of its own width: how far from a pile's edge a pet stands to look
_BALL: Final = re.compile(r"(?<!bong )(?<!\w)bóng(?!\w)(?! bay| râm| đá| tối)", re.IGNORECASE)
_HALTS: Final = re.compile(r"đứng|dừng")
# the words that send a walker somewhere: "đi thật khẽ tới đống lá", "chạy về nhà"
_SETS_OFF: Final = re.compile(
    r"\b(đi|bước|chạy|rón rén|lon ton|tiến)\b[^.!?,]*\b(tới|đến|về|ra|vào|lại gần|theo)\b",
    re.IGNORECASE)
# A thing in the way that the walker moves off it, and the words that move it.
_HALTS_TRAFFIC: Final = re.compile(r"xe (dừng|đứng lại)|cho xe", re.IGNORECASE)
_DUCK_WORDS: Final = re.compile(r"(?<!\w)vịt(?!\w)", re.IGNORECASE)
_CARRIED_WIDE: Final = 0.5  # of the walker's height: the least width of a thing it lifts aside
_MOVABLE: Final = frozenset({"dry_branch", "branch", "log", "stone", "rock"})
# Laid aside, a thing is put back from the way (farther from us, so higher in the picture) and
# never out of the picture: the walker that goes on passes in front of it, it does not walk
# over it, also where the thing lay so near an edge that there is no room to its side.
_LAID_BACK: Final = 0.075  # of the picture's height


_TRUNK_HANGS: Final = 0.22  # of a walker's width: its hanging trunk is in front of its legs here
_SPRAY_OUT: Final = 0.12  # of the picture's width: gone out this far, its trunk sprays no more
_GRIP_SLIPS: Final = 0.02  # of the picture's width: a held thing moves no further in the grip
_TRUNK_SWINGS_MS: Final = 380.0  # how long a trunk takes to swing up, or down again
_TRUNK_UP: Final = 0.72  # of its height: a trunk that ends no lower than this is raised
_TRUNK_LEVEL: Final = (0.35, 0.65)  # lifted this far it goes from hanging to raised


def trunk_height(aside: float) -> float:
    """How high a trunk holds a thing that has gone ``aside`` of its way off the path."""

    return smooth(0.12, 0.36, aside) * (1 - smooth(0.6, 0.84, aside))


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
    ("basket", frozenset({"kitchen", "village_market"}), re.compile(r"(?<!\w)(giỏ|rổ)(?!\w)")),
    ("pupils", frozenset({"classroom"}), re.compile(r"")),
)
_JOB_TALL: Final = {
    "cooking_pot": 0.62, "vegetables": 0.34, "basket": 0.2, "pupils": 0.62,
}  # of the walker
# of the walker's height: from it to the first thing of its job (a stove stands right under the
# hand that stirs it, a crate within an arm's reach)
# The pupils stand beyond what the teacher has put down before her (the vase on its table).
_JOB_AHEAD: Final = {"cooking_pot": 0.5, "vegetables": 0.62, "basket": 0.62, "pupils": 1.3}
_JOB_APART: Final = 0.62  # and from one of them to the next
# Someone the walker's job is for: a patient at the hospital.
_PATIENT_PROPS: Final = frozenset({"sick_child", "patient"})
_PATIENT: Final = re.compile(r"khám|(?<!\w)bệnh(?!\w)(?! viện)|chữa", re.IGNORECASE)
_PATIENT_AT: Final = frozenset({"hospital_room"})
_BY_PATIENT: Final = 110.0  # where a person stands by the one it tends, from the middle
_HEARD_ALL: Final = re.compile(r"nghe xong", re.IGNORECASE)
_DEEP_BREATH: Final = re.compile(r"thật sâu", re.IGNORECASE)
_HEARD_BY: Final = 0.13  # of the scene: 'Nghe xong' is said, the tube comes down
_CHEST_NEARER: Final = 0.05  # of its height: a patient's chest is this much nearer than its middle
_EXAMINED_AT: Final = 0.43  # of its height: how near the patient is while the arm is out to it
_PERSON_EDGE: Final = -0.35  # of its width past the edge: a person is still seen at a cut
_FIRE_TALL: Final = 0.62  # of the walker's height: the fire a person sprays at, before any water
_SPRAY_REACH: Final = 330.0  # where the water from a held nozzle comes down, ahead of it
_ONLOOKERS: Final = ("grandmother", "father")  # the people a fire is put out for
_HELPS: Final = re.compile(r"giúp (mọi người|người dân|cả xóm)|cứu người", re.IGNORECASE)
_ONLOOKERS_BEHIND: Final = 0.75  # of the walker's height: they wait behind it, then each next


def shows_prop(place: str, name: str, *, fire: bool = False) -> bool:
    """Whether a walker's scene draws a thing of its setting at ``place``: not one its painted
    plate already shows, not the rain drops (the rain is drawn) or a ball (it rolls in by the
    words), and not a puddle where the
    water a person sprays puts out a fire, and not the hose of the place where the person holds
    the hose itself (its own nozzle and water)."""

    if name in _NOT_DRAWN or name in _PLATE_SHOWS.get(place, ()):
        return False
    return not (fire and name in ("puddle", "hose_water", *_FIRES))


def job_things(place: str, said: str, have: Collection[str] = ()) -> tuple[str, ...]:
    """The things of a job a walker's scene at ``place`` shows by its words, in order, leaving
    out those its setting ``have`` already."""

    words = said.lower()
    return tuple(
        name for name, places, told in _JOB_THINGS
        if place in places and told.search(words) and name not in have
    )


def _patient_of_the_words(place: str, said: str, brought: Collection[str] = ()) -> bool:
    """Whether the words alone put someone before the walker at ``place`` to be looked after.
    Not in a story whose script lays a patient out itself in some scene (``brought``): in its
    other scenes words that only speak of the work show none, who would be another child."""

    return has_patient(place, said) and _PATIENT_PROPS.isdisjoint(brought)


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


_FIRES: Final = ("small_fire",)  # the fire of a place: lit where the person runs to, put out there
# what a hand does
_HAND_ACTS: Final = ("wave", "stir", "write", "hold", "listen", "examine", "pick")
_HELD_KINDS: Final = ("has_book", "has_flower", "has_vase")
_BUSY_HANDS: Final = ("stir", "write", "hold", "listen", "examine", "pick", "stop", "reach")
_FOOT_MS: Final = 20  # how finely the way is read for a foot coming down
_GREET_TURN_MS: Final = 500.0  # a person turns to us to greet over this long
_GREET_UP_MS: Final = 350.0  # and its hand comes up, once it faces us, over this long
_HOLD_IN_MS: Final = 300.0  # a thing is taken into the hand over this long
_TELLS_STORY: Final = re.compile(r"kể chuyện|đọc (sách|truyện)", re.IGNORECASE)


def _holds(said: str) -> str | None:
    """What the words of a scene leave in the person's hand: a vase, a book or a flower."""

    return held_kind(said) or ("has_book" if _TELLS_STORY.search(said) else None)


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

    return _fallen(said, heard, share, _DUSK_WORDS)


def _fallen(
    said: str, heard: list[tuple[str, float, float]] | None, share: float,
    told: re.Pattern[str],
) -> float:
    """How far the time of day ``told`` of has come: over the first part of the sentence that
    tells of it."""

    for sentence, first, last in _spans(said, heard):
        if told.search(sentence):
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


_TURN_BACK: Final = 0.13  # of its scene: by then a walker turned to us is on its side again
_LOOKS_AWAY: Final = 0.76  # of its last scene: from then a pet looks away, to the house
_TURNS_AT_REST: Final = 0.02  # of its scene: a walk is over this long before the walker turns
_WALKS_FIRST: Final = 0.2  # of its scene: the least a walk is given before a turn ends it
_NO_RUSH: Final = 1.5  # a walk that a turn cuts short goes at most this much faster to be there
_LEAST_LEAVE_MS: Final = 700.0  # a walker with less time than this does not set off for the edge
_TURNS_TO_US: Final = re.compile(
    r"đây là|giơ tay|hỏi bé|vẫy tay chào|vẫy tai chào|chào|dừng xe|cho xe dừng|đồng phục"
    r"|cùng kêu|cùng nghe|sủa|meo meo nào", re.IGNORECASE)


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
                       * (1 - smooth(last + 0.01, last + _TURN_BACK, share)))
    return turn


def _turned_until(said: str, heard: list[tuple[str, float, float]] | None = None) -> float:
    """The share of its scene from which a walker that turns to us is on its side for good."""

    ends = [last for sentence, _first, last in _spans(said, heard)
            if _TURNS_TO_US.search(sentence) and not re.search(r"hỏi", sentence, re.IGNORECASE)]
    return max(ends) + _TURN_BACK if ends else 0.0


def _turns_to_us_at(
    said: str, heard: list[tuple[str, float, float]] | None = None,
) -> list[float]:
    """The shares of its scene at which a walker begins to turn to us, in order."""

    return sorted(first for sentence, first, _last in _spans(said, heard)
                  if _TURNS_TO_US.search(sentence)
                  and not re.search(r"hỏi", sentence, re.IGNORECASE))


def _turned_at_rest(turn: float, moving: float) -> float:
    """``turn`` for a walker at ``moving`` of its pace: it keeps its side, the one view that
    steps, while it walks, and it turns as it comes to rest."""

    return turn * (1.0 - smooth(0.05, 0.35, moving))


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


_SWAP_NEAR: Final = 0.25  # of a step of the turn: this near its swap a view is pressed narrow
_SWAP_PRESS: Final = 0.3  # ... by this much of its width at the swap itself


def _draw_turning(
    walker: Any, layer: Image.Image, x: float, ground: float, turn: float, *,
    soften: bool = False, raised: float = 0.0, away: float = 0.0, greeting: float = 0.0,
    **drawn: Any,
) -> None:
    """The walker's side picture, or - while ``turn`` is above zero - its side turning through
    the three-quarter view to the front, one turnaround view swapped for the next.
    Turned to us, ``greeting`` is how far it is towards its own drawn figure with a hand up."""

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
    if soften:
        _draw_pet_turning(walker, layer, x, ground, min(turn, 1.0), ("side", *steps), **drawn)
        return
    position = min(turn, 1.0) * len(steps)
    index = min(int(position), len(steps) - 1)
    mix = position - index
    before = "side" if index == 0 else steps[index - 1]
    after = steps[index]
    here = Image.new("RGBA", layer.size)
    there = Image.new("RGBA", layer.size)
    walker.draw(here, x, ground, view=before, **drawn)
    walker.draw(there, x, ground, view=after, **drawn)
    if after == "front":
        there = _mirrored_at(there, x)  # the hand that goes up is the one towards the others
    # Swapped at once, never faded: two views seen through each other are two bodies.
    if greeting >= 0.5 and after == "front" and walker.has_view("front_wave"):
        there = Image.new("RGBA", layer.size)
        walker.draw(there, x, ground, view="front_wave", **drawn)
        there = _mirrored_at(there, x)
    if raised >= 0.4 and after == "front" and mix > 0.9:
        # The hand goes up as the sheet's own drawn waving figure, arm and hand and all.
        there = Image.new("RGBA", layer.size)
        walker.draw(there, x, ground, **{**drawn, "moving": 0.0, "gestures": {"wave": 1.0}})
        there = _mirrored_at(there, x)
    # Pressed narrow towards the swap, which hides it as a turn of the body.
    near = max(0.0, 1.0 - abs(mix - 0.5) / _SWAP_NEAR)
    layer.alpha_composite(_pressed(here if mix < 0.5 else there, x, 1.0 - _SWAP_PRESS * near))


def _pressed(layer: Image.Image, x: float, across: float) -> Image.Image:
    """``layer`` drawn in to ``across`` of its width about the column ``x``."""

    if across >= 0.999:
        return layer
    return layer.transform(
        layer.size, Image.Transform.AFFINE,
        (1 / across, 0.0, x - x / across, 0.0, 1.0, 0.0), Image.Resampling.BICUBIC)


def _draw_pet_turning(
    walker: Any, layer: Image.Image, x: float, ground: float, turn: float,
    views: tuple[str, ...], **drawn: Any,
) -> None:
    """An animal part of the way round to us. Its views differ in size and shape, so they swap
    at once, never one seen through the other; towards a swap each view is drawn in to the
    width, height and middle halfway between the two, so the body swings round, not jumps."""

    count = len(views) - 1
    part = 1.0 / (2 * count)  # a swap is in the middle of each step of the turn
    index = min(int(turn * count + 0.5), count)
    shown = Image.new("RGBA", layer.size)
    walker.draw(shown, x, ground, view=views[index], **drawn)
    shown = _softened(shown, views[index])
    ahead = turn > index / count
    other = index + 1 if ahead else index - 1
    near = 0.0
    if 0 <= other <= count:
        near = smooth(0.0, 1.0, 1.0 - abs(turn - (index + other) / (2 * count)) / part)
    if near > 0.0:
        beside = Image.new("RGBA", layer.size)
        walker.draw(beside, x, ground, view=views[other], **drawn)
        beside = _softened(beside, views[other])
        mine, theirs = _marks(shown, ground), _marks(beside, ground)
        if mine is not None and theirs is not None and abs(
                _nose_high(mine) - _nose_high(theirs)) < _LEVEL:
            # Both show a nose about as high up: each is drawn in until its edges, its nose and
            # its top are halfway between the two, so the head swings round and at the swap the
            # one stands just where the other stood.
            shown = _set_on(shown, mine, _part_way(mine, theirs, 0.5 * near))
        else:
            shown = _drawn_in(shown, beside, ground, near)
    layer.alpha_composite(shown)


_LEVEL: Final = 0.12  # of the figure's height: more, and one of the two has its head up or down
_Marks = tuple[tuple[float, float, float], tuple[float, float, float]]


def _marks(shown: Image.Image, ground: float) -> _Marks | None:
    """The left edge, nose and right edge of a drawn animal, and its top, nose and ground;
    ``None`` when no nose is told from the rest of it, or it is at an edge."""

    box = shown.getchannel("A").point(lambda v: 255 if v > 90 else 0).getbbox()
    nose = snout_of(shown)
    if box is None or nose is None:
        return None
    left, right = min(float(box[0]), nose.x - nose.wide / 2), float(box[2])
    if right - nose.x < 4 or nose.x - left < 4 or nose.y - box[1] < 4 or ground - nose.y < 4:
        return None
    return (left, nose.x, right), (float(box[1]), nose.y, ground)


def _nose_high(marks: _Marks) -> float:
    """How far under the top of the figure its nose is, as a share of its height."""

    top, nose, ground = marks[1]
    return (nose - top) / (ground - top)


def _part_way(one: _Marks, two: _Marks, share: float) -> _Marks:
    across, down = (
        (a[0] + (b[0] - a[0]) * share, a[1] + (b[1] - a[1]) * share, a[2] + (b[2] - a[2]) * share)
        for a, b in zip(one, two, strict=True))
    return across, down


def _set_on(shown: Image.Image, marks: _Marks, to: _Marks) -> Image.Image:
    """``shown`` with its ``marks`` brought to those of ``to``, what is between them stretched
    evenly; what lies past them (its shadow, its feet) goes along with the nearest part."""

    past = 60.0

    def line(own: tuple[float, float, float], new: tuple[float, float, float],
             ) -> tuple[list[float], list[float]]:
        first = (own[1] - own[0]) / max(new[1] - new[0], 1.0)
        last = (own[2] - own[1]) / max(new[2] - new[1], 1.0)
        return ([own[0] - past * first, *own, own[2] + past * last],
                [new[0] - past, *new, new[2] + past])

    from_x, to_x = line(marks[0], to[0])
    from_y, to_y = line(marks[1], to[1])
    out = [[round(at) for at in side] for side in (to_x, to_y)]
    mesh = []
    for a in range(4):
        for b in range(4):
            box = (out[0][a], out[1][b], out[0][a + 1], out[1][b + 1])
            if box[2] <= box[0] or box[3] <= box[1]:
                continue
            left, right, top, foot = from_x[a], from_x[a + 1], from_y[b], from_y[b + 1]
            mesh.append((box, (left, top, left, foot, right, foot, right, top)))
    return shown.convert("RGBa").transform(
        shown.size, Image.Transform.MESH, mesh, Image.Resampling.BICUBIC).convert("RGBA")


def _drawn_in(
    shown: Image.Image, other: Image.Image, ground: float, near: float,
) -> Image.Image:
    """``shown`` brought ``near`` (0 not at all, 1 fully) to the size and middle halfway between
    its own and those of ``other``, its feet kept on the ``ground``."""

    mine, theirs = shown.getchannel("A").getbbox(), other.getchannel("A").getbbox()
    if mine is None or theirs is None or mine[1] >= ground or theirs[1] >= ground:
        return shown
    across = (((theirs[2] - theirs[0]) / (mine[2] - mine[0])) ** 0.5) ** near
    up = (((ground - theirs[1]) / (ground - mine[1])) ** 0.5) ** near
    middle = (mine[0] + mine[2]) / 2
    to = middle + near * ((theirs[0] + theirs[2]) / 2 - middle) / 2
    return shown.transform(
        shown.size, Image.Transform.AFFINE,
        (1 / across, 0, middle - to / across, 0, 1 / up, ground - ground / up),
        Image.Resampling.BICUBIC,
    )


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
