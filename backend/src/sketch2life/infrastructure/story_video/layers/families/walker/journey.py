"""Where a person or an animal walks its told journey: places of its own, never a road.

The five scenes keep the roles of the ride story, but each stands in the place its own words
tell of, painted where a plate of that name is at hand and a meadow drawn by code where none is.
A story that names no place takes the places of the walker's kind, one per scene. A painted
plate is never repeated beside itself: the view pans across it once, enlarged. There is no road,
bridge, fallen branch or drive into the sunset.
"""

from __future__ import annotations

import random
import re
from collections.abc import Mapping, Sequence
from typing import Any, Final

import numpy as np
from PIL import Image, ImageDraw

from sketch2life.infrastructure.story_video.layers.core.crayon import crayon
from sketch2life.infrastructure.story_video.layers.core.ride_world import (
    GROUND,
    X_TRAVELLER,
    H,
    Strip,
    W,
    evening_grade,
    smooth,
    sun_rays,
)
from sketch2life.infrastructure.story_video.layers.scene import ride_story

# The plates of each walking family, one per scene of its story, in scene order: an animal in
# the open (the pond goes with the hot day, the flower with the way to it), a person in town.
WALKER_PLACES: Final = {
    "legs": ("meadow", "pond", "garden_path", "yellow_flower", "meadow_sunset"),
    "person": ("street", "crossing", "station", "park", "street_sunset"),
}
_PLACE_OF_ROLE: Final = {
    ride_story.INTRO: 0, ride_story.HELLO: 1, ride_story.STOP: 2, ride_story.CRUISE: 3,
    ride_story.BRIDGE: 3, ride_story.SUNSET: 4,
}
WALKER_PLATE_NAMES: Final = (*WALKER_PLACES["legs"], *WALKER_PLACES["person"])
# The place a scene's narration tells of; the first that fits wins. A flower counts once the
# words put the walker at it or show it, not while it is only wished for.
_TOLD: Final = tuple((re.compile(words, re.IGNORECASE), name) for words, name in (
    (r"(bên|phía|ngắm) (bông )?hoa(?! .*muốn)|hoa hiện ra", "yellow_flower"),
    (r"vạch|qua đường|sang đường", "crossing"),
    (r"đồn công an|trụ sở|đồn cảnh sát", "station"),
    (r"công viên", "park"),
    (r"bờ ao|cái ao|hồ nước|trời nóng", "pond"),
    (r"bãi cỏ|cỏ xanh|đồng cỏ", "meadow"),
    (r"vườn|lối đi|lá rụng|lối quen", "garden_path"),
    (r"đường phố|phố|vỉa hè", "street"),
))
_WISHED: Final = re.compile(r"(muốn|tìm)[^.]*hoa", re.IGNORECASE)
_SET_IN: Final = (  # the writer's English line about the place, when the narration names none
    ("pond", "pond"), ("park", "park"), ("garden", "garden_path"), ("meadow", "meadow"),
    ("grass", "meadow"), ("street", "street"), ("town", "street"),
)
_DUSK_WORDS: Final = re.compile(r"hoàng hôn|chiều|trời tối", re.IGNORECASE)


def told_places(said: Mapping[int, str], where: Mapping[int, str], count: int) -> list[str | None]:
    """The plate of each scene by the story's own words; ``None`` where they name none. A scene
    that names none stays where the one before it was."""

    found: list[str | None] = []
    here: str | None = None
    for index in range(1, count + 1):
        words = _WISHED.sub("", said.get(index, ""))
        named = next((name for pattern, name in _TOLD if pattern.search(words)), None)
        if named is None and here is None:
            setting = where.get(index, "").lower()
            named = next((name for word, name in _SET_IN if word in setting), None)
        here = named or here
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


def _hills(chance: random.Random) -> np.ndarray:
    """Sky and two rows of hills."""

    share = np.linspace(0.0, 1.0, H)[:, None, None]
    sky = np.array((150.0, 206.0, 242.0)) * (1 - share) + np.array((222.0, 240.0, 250.0)) * share
    picture = Image.fromarray(np.tile(sky, (1, _TILE, 1)).astype(np.uint8)).convert("RGBA")
    for number, (colour, top) in enumerate((((168, 208, 140), 360), ((134, 190, 112), 430))):
        for x in range(-200, _TILE + 200, 420):
            high = top + chance.randint(-35, 35)
            crayon(picture, [(x - 320, H), (x - 170, high + 45), (x, high), (x + 170, high + 45),
                             (x + 320, H)], colour, 1.0, seed=number * 40 + x // 420)
    return np.asarray(picture)


def _grass(chance: random.Random) -> np.ndarray:
    """The near ground with tufts and flowers; clear above the horizon."""

    picture = Image.new("RGBA", (_TILE, H))
    crayon(picture, [(-40, _HORIZON), (_TILE + 40, _HORIZON), (_TILE + 40, H + 40), (-40, H + 40)],
           (150, 200, 96), 1.0, seed=3)
    draw = ImageDraw.Draw(picture)
    for _ in range(260):
        x, y = chance.randrange(_TILE), chance.randrange(_HORIZON + 14, H)
        for lean in (-7, 0, 7):
            draw.line((x, y, x + lean, y - 16), fill=(92, 150, 66), width=3)
    for _ in range(46):
        x, y = chance.randrange(_TILE), chance.choice((chance.randrange(512, 560),
                                                       chance.randrange(650, 710)))
        petal = chance.choice(((244, 200, 60), (232, 112, 120), (250, 250, 244), (150, 140, 232)))
        for dx, dy in ((-7, 0), (7, 0), (0, -7), (0, 7)):
            draw.ellipse((x + dx - 5, y + dy - 5, x + dx + 5, y + dy + 5), fill=petal)
        draw.ellipse((x - 4, y - 4, x + 4, y + 4), fill=(240, 160, 40))
    return np.asarray(picture)


class PlaceWorld:
    """One place going by as the walker goes: a painted plate, or the drawn meadow.

    A painted plate is shown once: as the walker covers ``roll`` road units from ``start`` the
    view pans over ``span`` of it, from the right towards the left, ahead of the walker.
    """

    def __init__(
        self, plate: Image.Image | None, total: float, *, start: float = 0.0,
        roll: float = 0.0, span: tuple[float, float] = (0.0, 1.0), zoom: float = _ZOOM,
    ) -> None:
        self._start, self._roll, self._span = start, roll, span
        self._painted: Image.Image | None = None
        if plate is None:
            chance = random.Random(11)
            self._layers = [Strip(_hills(chance), 0.32, total), Strip(_grass(chance), 1.0, total)]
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
        if self._painted is not None:
            gone = min(max((s - self._start) / max(self._roll, 1.0), 0.0), 1.0)
            share = self._span[0] + (self._span[1] - self._span[0]) * gone
            left = round((self._painted.width - W) * (1.0 - share))
            top = (self._painted.height - H) // 2
            return self._painted.crop((left, top, left + W, top + H))
        frame = Image.fromarray(np.ascontiguousarray(self._layers[0].window(s)), "RGBA")
        sun_rays(frame, (1090.0, 110.0), 46, t)
        for layer in self._layers[1:]:
            frame.alpha_composite(Image.fromarray(np.ascontiguousarray(layer.window(s)), "RGBA"))
        return frame

    def over(self, frame: Image.Image, s: float) -> None:
        """Nothing of these places stands in front of the walker."""


class WalkStory(ride_story.RideStory):
    """One scene of a walker's journey."""

    def __init__(
        self, traveller: ride_story.Traveller, plates: Mapping[str, Image.Image], *,
        places: tuple[str, ...], said: Mapping[int, str] | None = None,
        where: Mapping[int, str] | None = None, moves: Mapping[int, str | None] | None = None,
        beats: Sequence[Any] = (), **told: Any,
    ) -> None:
        self.places = places
        # The clauses as they are heard, on the scene's clock: what the walker acts out, and when.
        self.heard = [(str(beat.text).lower(), beat.start_ms, beat.end_ms) for beat in beats]
        self.said = (said or {}).get(told["index"], "")
        self.move = (moves or {}).get(told["index"])
        super().__init__(traveller, plates, **told)
        story = told_places(said or {}, where or {}, self.count)
        names = [
            found if found in plates else places[_PLACE_OF_ROLE[role]]
            for found, role in zip(story, self.roles, strict=True)
        ]
        at = told["index"] - 1
        self.name = names[at]
        plate = plates.get(self.name)
        if plate is not None and self.name in _MIRRORED:
            plate = plate.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        self.ground = _GROUND_AT.get(self.name, GROUND) if plate is not None else GROUND
        # Scenes in a row at one place share one pan, so the view never jumps back.
        first, last = at, at
        while first > 0 and names[first - 1] == self.name:
            first -= 1
        while last + 1 < len(names) and names[last + 1] == self.name:
            last += 1
        length = last - first + 1
        total = sum(ride_story.ROLLS[role] for role in self.roles)
        self.world = PlaceWorld(  # type: ignore[assignment]  # asked the same things
            plate, total, start=self.offset, roll=ride_story.ROLLS[self.role],
            span=((at - first) / length, (at - first + 1) / length),
            zoom=_ZOOM_AT.get(self.name, _ZOOM),
        )
        self.crossing = self.walkers_seen = False  # no company crosses in front of a walker

    def _make_world(self, key: str) -> Any:
        return None  # its own place is laid once the way before this scene is known

    def _opened(self, t: float) -> Image.Image:
        """The same still view, at the same strength, as the walk that follows the reveal."""

        picture = self.world.behind(
            self.offset + ride_story.ROLLS[self.role] / 2, t
        ).convert("RGBA")
        # A busy painted place steps back a little, so the drawing stays the thing to look at.
        return Image.blend(picture, Image.new("RGBA", picture.size, _PALE), _VEIL)

    def _landing(self) -> tuple[float, float]:
        return self.ground, self.traveller.width * _NEAR.get(self.name, 1.0)

    def frame(self, ms: float) -> Image.Image:
        """The place held still while the walker comes, stops and acts out the words."""

        opening = min(_REVEAL_MS, 0.5 * self.duration_ms) if self.role == ride_story.INTRO else 0.0
        if ms < opening:
            return super().frame(ms)
        walker: Any = self.traveller
        t = (self.start_ms + ms) / 1000
        length = max(self.duration_ms - opening, 1.0)
        share = min(max((ms - opening) / length, 0.0), 1.0)
        heard = self._heard(opening, length)
        x, walked, moving = self._way(share, length, heard)
        ground = self.ground
        tall = walker.height * _NEAR.get(self.name, 1.0)
        picture = self._opened(t)
        layer = Image.new("RGBA", picture.size)
        walker.draw(
            layer, x, ground, travelled=walked, moving=moving, seconds=t, tall=tall,
            gestures=_gestures(self.said, share, heard),
        )
        if self.role == ride_story.SUNSET:  # the evening light falls on the walker too
            layer = _warmed(layer, 0.28 * smooth(0.0, 0.4, share))
        picture.alpha_composite(layer)
        self._boxed(x, ground, walker.width * tall / walker.height, tall)
        if self.facing_right:  # the whole world runs the other way round
            picture = picture.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            self.box = (W - self.box[2], self.box[1], W - self.box[0], self.box[3])
        return _dipped(
            picture.convert("RGB"), ms, self.duration_ms,
            opening=self.role != ride_story.INTRO, closing=self.role != ride_story.SUNSET,
        )

    def _heard(self, opening: float, length: float) -> list[tuple[str, float, float]] | None:
        """Each heard clause and the shares of the walking time it starts and ends at."""

        if not self.heard:
            return None
        return [
            (text, (start - opening) / length, (end - opening) / length)
            for text, start, end in self.heard
        ]

    def _way(
        self, share: float, length: float, heard: list[tuple[str, float, float]] | None = None,
    ) -> tuple[float, float, float]:
        """Where it stands, how far it has walked in this scene, how full its step is."""

        move = self.move or _USUAL_MOVE[self.role]
        if self.role == ride_story.INTRO:  # it has just stepped off the paper, in the middle
            start, end = X_TRAVELLER, X_TRAVELLER - 330.0
        elif move == "enter":
            start, end = W + 0.6 * self.traveller.width, X_TRAVELLER + 60.0
        elif move == "cross":
            start, end = X_TRAVELLER + 330.0, X_TRAVELLER - 290.0
        elif move == "go_to":
            # A person stops to the side of what stands in the middle of the place.
            aside = 110.0 if self.places[0] == "street" else -40.0
            start, end = X_TRAVELLER + 390.0, X_TRAVELLER + aside
        else:  # it stands
            return _STOP_BY.get(self.name, X_TRAVELLER + _STAND_AT[self.role]), 0.0, 0.0
        end = _STOP_BY.get(self.name, end)
        # A walk ends when the words stop it or give it something else to do.
        until = 0.92 if move == "cross" else _halt(self.said, heard)
        if self.role == ride_story.INTRO:  # it walks on to the end of its first scene
            until = 0.92
        if move == "cross" and _TO_THE_DOOR.search(self.said.lower()):
            end, until = X_TRAVELLER, 0.7
        ramp = min(350.0 / length, until / 3)
        gone = min(max(share / until, 0.0), 1.0)
        moving = smooth(0.0, ramp, share) * (1 - smooth(until - ramp, until, share))
        return start + (end - start) * gone, (start - end) * gone, moving

    def _stop(self, share: float, ms: float, t: float) -> Image.Image:
        s = self.travelled(share)
        frame = self.world.behind(s, t)
        name, across = self.view(ms, ride_story.WAIT_TURNS)
        self._on_road(frame, s, t, self.speed(share), view=name, across=across)
        return frame

    def _bridge(self, share: float, ms: float, t: float) -> Image.Image:
        return self._cruise(share, ms, t)

    def _sunset(self, share: float, ms: float, t: float) -> Image.Image:
        frame = self._cruise(share, ms, t)
        if self.name.endswith("_sunset") and self.name in self.plates:  # painted as evening
            return frame
        return evening_grade(frame, _EVENING * smooth(0.0, 0.6, share))


_REVEAL_MS: Final = 3_000.0  # the step off the paper, as the journey tells it
_VEIL: Final = 0.16
_DIP: Final = 0.45  # how pale a scene turns where it meets the next
_PALE: Final = (250, 246, 236, 255)
_TO_THE_DOOR: Final = re.compile(r"(tới|đến) (cửa|bên)")
_DIP_MS: Final = 200.0  # one place fades out and the next fades in
_USUAL_MOVE: Final = {
    ride_story.INTRO: "enter", ride_story.HELLO: "stay", ride_story.STOP: "go_to",
    ride_story.BRIDGE: "cross", ride_story.CRUISE: "cross", ride_story.SUNSET: "stay",
}
# Where the feet stand on a painted place: on its grass or its path, clear of its water.
_GROUND_AT: Final = {
    "pond": 684, "garden_path": 668, "yellow_flower": 692, "meadow_sunset": 640,
    "street": 692, "street_sunset": 692, "crossing": 692, "station": 698, "park": 664,
}
# Where a walker stops at a place that has one thing to come to: the sunflower stands on the left
# third of its plate, so the walker stops right beside its head, facing it.
_STOP_BY: Final = {"yellow_flower": X_TRAVELLER + 30.0}
# A place painted the other way round is turned, so the walker faces what it has come to: the
# crossing lies on the right of its plate, and a walker looks to the left.
_MIRRORED: Final = frozenset({"crossing"})
# A place shown whole, not enlarged, so its one big thing is not taller than the walker by far;
# and the walker, nearer to us there, drawn this much larger.
_ZOOM_AT: Final = {"yellow_flower": 1.0, "park": 1.0}
# A person is a head shorter than the doors and lamps of the close street plates.
_NEAR: Final = {
    "yellow_flower": 1.1, "street": 0.92, "street_sunset": 0.92, "crossing": 0.92,
    "station": 0.92, "park": 0.92,
}
_STAND_AT: Final = {
    ride_story.INTRO: 0.0, ride_story.HELLO: 60.0, ride_story.STOP: -40.0,
    ride_story.BRIDGE: 0.0, ride_story.CRUISE: 0.0, ride_story.SUNSET: 0.0,
}
# What the words ask the walker to do, by the sentence that says it.
_ACTS: Final = {
    "wave": re.compile(r"(vẫy|giơ) tay|tạm biệt|chào"),
    "ears": re.compile(r"(vẫy|quạt|phe phẩy)[^.]*tai|tai[^.]*(vẫy|quạt)"),
    "trunk": re.compile(r"vòi"),
    "nod": re.compile(r"gật"),
    "look": re.compile(r"ngắm|nhìn(?! quanh)"),
    "around": re.compile(r"nhìn quanh|quan sát"),
    "smile": re.compile(r"cười"),
}
_HALTS: Final = re.compile(r"đứng|dừng")


def _warmed(layer: Image.Image, share: float) -> Image.Image:
    """The walker in the warm light of evening, by ``share``."""

    if share <= 0:
        return layer
    pixels = np.asarray(layer).astype(np.float32)
    pixels[..., :3] *= 1 - share + share * np.array([1.08, 0.9, 0.7], np.float32)
    return Image.fromarray(np.clip(pixels, 0, 255).astype(np.uint8), "RGBA")


def _sentences(said: str) -> list[str]:
    return [part for part in re.split(r"[.!?…]+", said.lower()) if part.strip()]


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


def _halt(said: str, heard: list[tuple[str, float, float]] | None = None) -> float:
    """The share of the scene at which a walk ends."""

    for at, (sentence, first, _last) in enumerate(_spans(said, heard)):
        acts = any(found.search(sentence) for name, found in _ACTS.items() if name != "nod")
        if at and (_HALTS.search(sentence) or acts):
            return min(max(first, 0.2), 0.95)
    return 0.7


def _gestures(
    said: str, share: float, heard: list[tuple[str, float, float]] | None = None,
) -> dict[str, float]:
    """How far into each movement the walker is while its sentence is heard."""

    found: dict[str, float] = {}
    for sentence, first, last in _spans(said, heard):
        weight = smooth(first, first + 0.08, share) * (1 - smooth(last - 0.04, last + 0.04, share))
        for name, pattern in _ACTS.items():
            if pattern.search(sentence):
                found[name] = max(found.get(name, 0.0), weight)
    return found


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
    return Image.blend(picture, Image.new("RGB", picture.size, (250, 244, 232)), _DIP * share)


__all__ = ["WALKER_PLACES", "WALKER_PLATE_NAMES", "PlaceWorld", "WalkStory", "told_places"]
