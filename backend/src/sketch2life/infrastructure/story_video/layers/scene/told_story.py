"""A told journey a scene at a time, whatever makes it: the roles its scenes play, the step out
of the drawing, and walkers going across its way. ``ride_story`` adds what is a vehicle's; the
walking family adds its own in ``families/walker``. Neither imports the other."""

from __future__ import annotations

import math
from collections.abc import (
    Callable,
    Mapping,
)
from typing import (
    Any,
    Final,
    Protocol,
)

import numpy as np
from PIL import (
    Image,
    ImageDraw,
    ImageEnhance,
    ImageFilter,
)

from sketch2life.infrastructure.story_video.layers.core.ride_world import (
    GROUND,
    ROAD_TOP,
    X_TRAVELLER,
    H,
    RideWorld,
    W,
    glow,
    paste,
    smooth,
    star,
)
from sketch2life.infrastructure.story_video.layers.scene import turns


class Traveller(Protocol):
    """What the journey needs of whatever makes it, facing left."""

    width: float
    height: float
    base: float  # from the hindmost to the foremost point that touches the ground

    def has_view(self, name: str) -> bool: ...

    def view_width(self, name: str, tall: float) -> float: ...

    def draw(
        self, frame: Image.Image, x: float, ground: float, *, view: str = "side",
        travelled: float = 0.0, bob: float = 0.0, tall: float | None = None,
        head: float = 0.0, tail: float = 0.0, beam: bool = False, mirrored: bool = False,
    ) -> None: ...


INTRO: Final = "intro"
HELLO: Final = "hello"
STOP: Final = "stop"
BRIDGE: Final = "bridge"
CRUISE: Final = "cruise"
SUNSET: Final = "sunset"
ROLLS: Final = {INTRO: 260.0, HELLO: 320.0, STOP: 900.0, BRIDGE: 1_500.0, CRUISE: 700.0,
                 SUNSET: 700.0}
# (share of the scene, speed): only the shape counts, the way rolled is fixed by the role
_PACE: Final = {
    INTRO: ((0.0, 0.0), (0.5, 0.0), (0.62, 0.7), (0.86, 0.7), (1.0, 0.0)),  # rolls off
    HELLO: ((0.0, 0.0), (0.72, 0.0), (1.0, 1.0)),
    STOP: ((0.0, 0.8), (0.12, 1.0), (0.28, 0.0), (0.84, 0.0), (1.0, 1.0)),
    BRIDGE: ((0.0, 1.0), (0.22, 1.0), (0.4, 0.4), (0.74, 0.4), (1.0, 0.9)),
    CRUISE: ((0.0, 1.0), (1.0, 1.0)),
    SUNSET: ((0.0, 1.0), (1.0, 1.0)),
}
_DUCK_TALL: Final = 0.7  # the biggest walker in the way stands this tall beside the traveller
_YOUNG_TALL: Final = 0.5  # the little ones walking with it are half as tall
# Before the traveller stops, walkers go along the near grass the same way at this share of
# its speed, so the road rolls under them more slowly than under it; their feet step in time
# with the ground they cover, so they are seen walking, not carried. Then they cross away from
# us to the far verge, and once the traveller goes they stay there and roll away behind it.
_ALONG: Final = 0.42
_STRIDE: Final = 0.32  # ground covered by one step, a share of the walker's width
_ROW_GAP: Final = 0.1  # between walkers in the row, a share of the biggest one's width
_ROW_CLEAR: Final = 30.0  # the row ends this far ahead of the traveller's nose
_CROSS_EACH: Final = 0.08
_CROSS_LONG: Final = 0.28
_FIELD: Final = 484.0
_AWAY_LEFT: Final = 60.0
_BEHIND_PERSON: Final = 0.8  # of the biggest duck: how far a person's back is kept clear
_NEAR_GRASS: Final = 682.0  # where their feet are on the near grass, still wholly in the picture
_OUTLINE: Final = (104, 62, 30)  # the crayon line drawn round a walker
_INTRO_MS: Final = 4_000  # the step out of the drawing; the rest of the first scene is on the road
_PAPER_TOP: Final = 92


def roles_of(count: int) -> tuple[str, ...]:
    """One role per scene; a short story drops the greeting first, then the bridge."""

    if count <= 1:
        return (INTRO,)[:count]
    if count == 2:
        return (INTRO, SUNSET)
    if count == 3:
        return (INTRO, STOP, SUNSET)
    if count == 4:
        return (INTRO, STOP, BRIDGE, SUNSET)
    return (INTRO, HELLO, STOP, *(CRUISE,) * (count - 5), BRIDGE, SUNSET)


def _shares(role: str) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    share = np.linspace(0.0, 1.0, 961)
    keys, values = zip(*_PACE[role], strict=True)
    speed = np.interp(share, keys, values)
    done = np.concatenate([[0.0], np.cumsum((speed[1:] + speed[:-1]) / 2)])
    total = done[-1] or 1.0
    return share, done / total, speed / total * 960


def _way(role: str, share: float) -> float:
    at, done, _speed = _shares(role)
    return float(np.interp(share, at, done)) * ROLLS[role]


def _rate(role: str, share: float) -> float:
    """Road units per scene at this share."""

    at, _done, speed = _shares(role)
    return float(np.interp(share, at, speed)) * ROLLS[role]


_SHOTS: Final = (0.0, 0.14, 0.05, 0.11)  # how much nearer the camera comes, scene after scene
_SHOT_IN: Final = (0.10, 0.32)  # the shares of a scene over which it comes nearer
_SHOT_OUT: Final = (0.76, 0.95)  # ... and goes back, so every cut finds the view as it left it
_SHOT_TURNS: Final = 0.6  # of the way to the traveller the nearer view turns towards it
_SHOT_HEAD: Final = 0.1  # of the height stays free over the traveller's head


def shot(number: int, count: int, share: float) -> float:
    """How much nearer than its usual view the camera is at ``share`` of scene ``number`` of
    ``count``: one scene is seen from nearer, the next from farther off, so a story is not one
    flat view. The first scene and the last are seen whole, and every scene begins and ends in
    its usual view."""

    if number <= 1 or number >= count:
        return 0.0
    near = _SHOTS[(number - 1) % len(_SHOTS)]
    return near * smooth(*_SHOT_IN, share) * (1.0 - smooth(*_SHOT_OUT, share))


def nearer(
    box: tuple[float, float, float, float], zoom: float, near: float, traveller: float,
    head: float, ground: float, size: tuple[int, int],
) -> tuple[float, float, float, float]:
    """The window ``box`` of a camera at ``zoom``, come ``near`` nearer: it turns towards the
    ``traveller`` (its middle, across) as it comes, keeps the ``ground`` row where it is, and
    comes no nearer than the traveller's ``head`` row leaves room for."""

    wide, high = size
    room = (ground - _SHOT_HEAD * high) / max(ground - head, 1.0)
    closer = max(zoom, min(zoom + near, room))
    if closer <= zoom + 1e-4:
        return box
    middle = (box[0] + box[2]) / 2
    aim = middle + _SHOT_TURNS * min(1.0, (closer - zoom) / _SHOTS[1]) * (traveller - middle)
    left = min(max(aim - wide / closer / 2, 0.0), wide - wide / closer)
    top = min(ground, float(high)) * (1 - 1 / closer)
    return left, top, left + wide / closer, top + high / closer


class ToldStory:
    """One scene of a told journey, whatever makes it."""

    def __init__(
        self, traveller: Traveller, plates: Mapping[str, Image.Image], *, key: str,
        index: int, count: int, duration_ms: int, start_ms: int = 0,
        card: Image.Image | None = None,
        card_box: tuple[float, float, float, float] = (0.2, 0.3, 0.8, 0.8),
        facing_right: bool = False, words: str = "", told: Mapping[int, str] | None = None,
    ) -> None:
        self.traveller, self.plates = traveller, plates
        self.roles = roles_of(count)
        self.role, self.count = self.roles[index - 1], count
        self.number = index  # which scene of the story this is, from 1
        self.duration_ms, self.start_ms = duration_ms, start_ms
        self.turn_views: dict[str, Image.Image] = {}  # seen as it steps out of the drawing
        self.card, self.card_box, self.facing_right = card, card_box, facing_right
        self.world: RideWorld = self._make_world(key)
        self._rubbed: Image.Image | None = None
        self.crossing = self.walkers_seen = False  # whether anything goes across its way
        self.stops_at = 0.0  # where along the way it stands for that
        self.offset = sum(ROLLS[role] for role in self.roles[: index - 1])
        self.box: tuple[int, int, int, int] = (0, 0, W, H)  # where the traveller was last drawn
        self._fitted: dict[str, Image.Image] = {}
        self._walkers: list[Image.Image] | None = None
        self._lying: Image.Image | None = None
        self._table: tuple[Image.Image, tuple[float, float, float, float]] | None = None
        self._home: tuple[float, float, float] | None = None
        self._drawn_box = (0.0, 0.0, 0.0, 0.0)  # the child's own, on the sheet
        self._sun: tuple[float, float] | None = None

    def _make_world(self, key: str) -> Any:
        """The place this scene rolls through."""

        raise NotImplementedError

    def _scene(self, share: float, ms: float, t: float) -> Image.Image:
        """The picture of this scene, facing left, once the drawing is on its way."""

        raise NotImplementedError

    def _cut_obstacle(self) -> Image.Image:
        """What goes across the traveller's way, cut from its picture."""

        raise NotImplementedError

    def _over(self, share: float, number: int, count: int) -> float:
        """How far the ``number``-th to cross has got: 0 on the near grass, 1 on the far verge,
        2 standing in the field beyond; more than 2: not in the picture (yet)."""

        raise NotImplementedError

    def travelled(self, share: float) -> float:
        return self.offset + _way(self.role, share)

    def speed(self, share: float) -> float:
        return _rate(self.role, share) / (self.duration_ms / 1000)

    def frame(self, ms: float) -> Image.Image:
        share = min(max(ms / self.duration_ms, 0.0), 1.0)
        t = (self.start_ms + ms) / 1000
        if self.role == INTRO and ms < min(_INTRO_MS, 0.5 * self.duration_ms):
            out = min(_INTRO_MS, 0.5 * self.duration_ms)
            return self._intro(ms / out, t).convert("RGB")
        picture = self._shot(self._scene(share, ms, t), share)
        if self.facing_right:  # the whole world runs the other way round
            picture = picture.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            self.box = (W - self.box[2], self.box[1], W - self.box[0], self.box[3])
        return picture.convert("RGB")

    def _shot(self, picture: Image.Image, share: float) -> Image.Image:
        """The scene as the camera of this scene sees it: from nearer in some scenes."""

        near = 0.0 if self.role == INTRO else shot(self.number, self.count, share)
        x0, y0, x1, y1 = self.box
        whole = (0.0, 0.0, float(W), float(H))
        window = nearer(whole, 1.0, near, (x0 + x1) / 2, y0, y1, (W, H))
        if window == whole:
            return picture
        left, top, right, _bottom = window
        zoom = W / (right - left)
        self.box = (
            round((x0 - left) * zoom), round((y0 - top) * zoom),
            round((x1 - left) * zoom), round((y1 - top) * zoom),
        )
        return picture.resize(picture.size, Image.Resampling.BICUBIC, box=window)

    def _boxed(self, x: float, ground: float, wide: float, tall: float) -> None:
        self.box = (round(x - wide / 2), round(ground - tall), round(x + wide / 2), round(ground))

    def _steps(self, moving: float, t: float, act: float = 0.0) -> dict[str, Any]:
        """What only a walking traveller is told: how full its stride is, and its greeting."""

        if not getattr(self.traveller, "walks", False):
            return {}
        return {"moving": moving, "seconds": t, "act": act}

    def _passing(
        self, frame: Image.Image, s: float, share: float, t: float,
        traveller: Callable[[], None],
    ) -> None:
        """The traveller drawn among any walkers: those beyond it first, the near ones after."""

        if not self.walkers_seen:
            traveller()
            return
        near = self._crossers(frame, s, share, t, None)
        traveller()
        self._crossers(frame, s, share, t, near)

    def _crossers(
        self, frame: Image.Image, s: float, share: float, t: float, near: list[int] | None,
    ) -> list[int]:
        """Walkers in the way. They are seen ahead from as the stop scene begins, walking the
        traveller's way along the near grass, the little ones in front and the biggest last;
        they stop in a row just ahead of its nose as it stands, and cross one after another,
        the biggest first, each straight over the road away from us to the far verge, whole in
        the picture. The traveller goes when the last one is off the road; they stay standing
        there and roll away behind it. Those beyond the traveller are drawn first (``near`` is
        ``None``) and the numbers kept back are drawn in front of it afterwards."""

        lane = getattr(self, "_lane", None) or _NEAR_GRASS  # a person's ducks keep behind it
        if self._walkers is None:
            self._walkers = _family(self._cut_obstacle(), _DUCK_TALL * self.traveller.height)
        walkers = self._walkers
        order = [*range(1, len(walkers)), 0]  # from the left: the little ones, then the biggest
        grown = 0.9 + 0.25 * (lane - ROAD_TOP - 8) / (H - ROAD_TOP - 8)
        gap = max(4.0, _ROW_GAP * walkers[0].width)
        row: dict[int, float] = {order[0]: 0.0}  # where each one stands, from the leftmost
        for prior, number in zip(order, order[1:], strict=False):
            row[number] = row[prior] + grown * (walkers[prior].width + walkers[number].width) / 2
            row[number] += gap
        verge = ROAD_TOP + 8.0
        # Where the row starts while the traveller stands: it ends just ahead of its nose.
        nose = X_TRAVELLER - self.traveller.width / 2 - _ROW_CLEAR
        first = nose - grown * walkers[0].width / 2 - row[0]
        if getattr(self.traveller, "walks", False) and getattr(self, "person", False):
            # A person who halts the traffic turns to it: the row passes clear of the back.
            first -= _BEHIND_PERSON * walkers[0].width
        before = max(self.stops_at - s, 0.0)  # road still to go to the stop
        moved = s - self.stops_at if before <= 0 else -(1 - _ALONG) * before
        later: list[int] = []
        for rank, number in enumerate((0, *reversed(order[:-1]))):  # the biggest crosses first
            walker = walkers[number]
            if near is not None and number not in near:
                continue
            gone = self._over(share, rank, len(walkers))
            over, away = min(gone, 1.0), max(gone - 1.0, 0.0)
            if gone > 2.0:  # not in the picture yet
                continue
            feet = lane + (verge - lane) * over - (verge - _FIELD) * away
            x = first + row[number] + moved - _AWAY_LEFT * away
            if near is None and feet > GROUND + 2:
                later.append(number)
                continue
            scale = 0.9 + 0.25 * min(max((feet - verge) / (H - verge), 0.0), 1.0)
            scale *= 1.0 - 0.3 * away
            if not -walker.width < x < W + walker.width:
                continue
            shown = walker.resize(
                (max(1, round(walker.width * scale)), max(1, round(walker.height * scale))),
                Image.Resampling.LANCZOS,
            )
            # The ground it has covered sets its steps: along the grass, then over the road.
            walked = _ALONG * before + (lane - verge) * (1 - over) + _AWAY_LEFT * away
            walked += (verge - _FIELD) * away
            stepping = before > 0 or 0.0 < over < 1.0 or 0.0 < away < 1.0
            if stepping:
                step = math.pi * walked / (_STRIDE * shown.width)
                shown = _stepping(shown, step)
                sway = 5.0 * math.sin(step)
                hop = abs(math.sin(step)) * 0.06 * shown.height
            else:
                sway, hop = 1.2 * math.sin(t * 2.4 + number), 0.0
            shown = shown.rotate(sway, Image.Resampling.BICUBIC, expand=True)
            glow(frame, x, feet - 2, shown.width * 0.38, 6, (30, 28, 24), 0.32, 5)
            paste(frame, shown, x - shown.width / 2, feet - shown.height + 6 - hop)
        return later

    def _paper(self) -> tuple[Image.Image, tuple[float, float, float, float]]:
        """The child's drawing on a table above the captions, and where the sheet lies."""

        assert self.card is not None
        if self._table is None:
            card = self.card.convert("RGB")
            cover = max(W / card.width, H / card.height)
            table = card.resize((math.ceil(card.width * cover), math.ceil(card.height * cover)),
                                Image.Resampling.BILINEAR).crop((0, 0, W, H))
            table = table.filter(ImageFilter.GaussianBlur(26)).point(lambda v: round(v * 0.55))
            top = _PAPER_TOP  # below the captions, which stand at the top of a told journey
            fit = min(W * 0.86 / card.width, (H - top - 14) / card.height)
            shown = card.resize((round(card.width * fit), round(card.height * fit)),
                                Image.Resampling.LANCZOS)
            left = (W - shown.width) // 2
            table.paste(shown, (left, top))
            self._table = (table, (left, top, left + shown.width, top + shown.height))
        return self._table

    def _drawn_place(self) -> tuple[float, float, float]:
        """Where the drawn traveller stands on the sheet and how wide: middle, ground, width.
        Its own colour is looked for inside its box, so the clean one lies right on it."""

        if self._home is None:
            table, sheet = self._paper()
            box = (sheet[0] + self.card_box[0] * (sheet[2] - sheet[0]),
                   sheet[1] + self.card_box[1] * (sheet[3] - sheet[1]),
                   sheet[0] + self.card_box[2] * (sheet[2] - sheet[0]),
                   sheet[1] + self.card_box[3] * (sheet[3] - sheet[1]))
            traveller = self.traveller
            aspect = traveller.width / traveller.height
            wide = min(box[2] - box[0], (box[3] - box[1]) * aspect)
            self._home = ((box[0] + box[2]) / 2, box[3], wide)
            self._drawn_box = box
            # Turned another way than it was drawn, only the height can be compared.
            turned = getattr(traveller, "redrawn_pose", False)
            clean = Image.new("RGBA", (W, H))
            traveller.draw(clean, W / 2, H - 100.0, mirrored=self.facing_right)
            pixels = np.asarray(clean)
            body = _own_colour(pixels[..., :3], pixels[..., 3] > 200, None)
            if body is not None:
                colour, ours = body
                whole = (round(box[0]), round(box[1]), round(box[2]), round(box[3]))
                drawn = np.asarray(table.crop(whole))
                found = _own_colour(drawn, np.ones(drawn.shape[:2], bool), colour)
                if found is not None:
                    theirs = found[1]
                    k = (theirs[3] - theirs[1]) / (ours[3] - ours[1])
                    if not turned:
                        k = (k + (theirs[2] - theirs[0]) / (ours[2] - ours[0])) / 2
                    # Grass drawn under it in its own colour is not it: the clean one is never
                    # laid taller than the box the drawn one was found in, nor below it.
                    k = min(k, (box[3] - box[1]) / max(traveller.height, 1.0))
                    x = whole[0] + (theirs[0] + theirs[2]) / 2 - ((ours[0] + ours[2]) / 2
                                                                    - W / 2) * k
                    ground = whole[1] + (theirs[1] + theirs[3]) / 2 - ((ours[1] + ours[3]) / 2
                                                                         - (H - 100.0)) * k
                    ground = min(max(ground, box[1] + traveller.height * k), box[3])
                    if 0.3 < traveller.width * k / max(wide, 1.0) < 1.4:
                        self._home = (x, ground, traveller.width * k)
        return self._home

    def _opened(self, t: float) -> Image.Image:
        """The world the drawing steps out into."""

        return self.world.behind(0.0, t)

    def _landing(self) -> tuple[float, float]:
        """Where its feet come to rest after the step off the paper, and how wide it is then."""

        return GROUND, self.traveller.width

    def _looking_round(
        self, target: Image.Image, share: float, swept: float, x: float, ground: float,
        **drawn: Any,
    ) -> None:
        """The traveller on ``target``; once it is wholly drawn clean it turns all round."""

        phase = (share - 0.43) / 0.53
        if swept < 1 or not 0.0 < phase < 1.0 or not self.turn_views:
            self.traveller.draw(target, x, ground, **drawn)
            return
        layer = Image.new("RGBA", target.size)
        self.traveller.draw(layer, x, ground, **drawn)
        seconds = 0.53 * min(_INTRO_MS, 0.5 * self.duration_ms) / 1000
        target.alpha_composite(turns.spun(
            layer, self.turn_views, phase, faces_right=self.facing_right, seconds=seconds,
        ).crop((0, 0, *target.size)))

    def _intro(self, share: float, t: float) -> Image.Image:
        world = self._opened(t)
        end_ground, end_wide = self._landing()
        if self.facing_right:
            world = world.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        traveller = self.traveller
        if self.card is None:
            traveller.draw(world, X_TRAVELLER, end_ground, mirrored=self.facing_right,
                           tall=end_wide * traveller.height / traveller.width)
            self._boxed(X_TRAVELLER, end_ground, end_wide,
                        end_wide * traveller.height / traveller.width)
            return world
        table, paper = self._paper()
        home_x, home_ground, start = self._drawn_place()
        aspect = traveller.width / traveller.height
        # One sweep from end to end rubs the drawn one out and leaves the clean one right where
        # it was: at no moment are two of them seen over each other.
        swept = smooth(0.2, 0.42, share)
        # Then the world opens from behind it while it comes down to the road: its size, its
        # place and the opening all follow one curve, so it is one move from paper to road.
        move = smooth(0.46, 0.97, share)
        wide = start + (end_wide - start) * move
        tall = wide / aspect
        x = home_x + (X_TRAVELLER - home_x) * move
        ground = home_ground + (end_ground - home_ground) * move - 26 * math.sin(math.pi * move)
        ground = max(ground, tall + _PAPER_TOP)  # the roof never leaves the picture
        picture = table.convert("RGBA")
        # Wheels turn a little as it sets off; feet step for the whole way it comes down.
        rolled = 60 * smooth(0.46, 0.6, share)
        if getattr(traveller, "walks", False):
            rolled = abs(x - home_x) + abs(ground - home_ground)
        if swept > 0:
            if self._rubbed is None:  # rubbing out is slow: done once
                half, high = start / 2 + 14, start / aspect + 14
                box = (home_x - half, home_ground - high, home_x + half, home_ground + 14)
                near = None
                turned = getattr(traveller, "redrawn_pose", False)
                if turned:
                    # Its arms or legs lie elsewhere than the clean one's: all of its box goes.
                    old = self._drawn_box
                    box = _rub_box((min(box[0], old[0]), min(box[1], old[1]),
                                    max(box[2], old[2]), max(box[3], old[3])))
                if getattr(traveller, "walks", False):  # spare what is drawn well clear of it
                    outline = Image.new("RGBA", (W, H))
                    traveller.draw(outline, home_x, home_ground, tall=start / aspect,
                                   mirrored=self.facing_right)
                    near = outline.getchannel("A").point(lambda v: 255 if v > 90 else 0)
                    near = near.filter(ImageFilter.MaxFilter(31))
                self._rubbed = _erased(table, box, near, turned=turned, sheet=paper,
                                       drawn=self._drawn_box)
            clean = self._rubbed.convert("RGBA")
            self._looking_round(clean, share, swept, x, ground, tall=tall,
                                mirrored=self.facing_right, travelled=rolled,
                                **self._steps(_bump(move) ** 0.5, t))
            if swept < 1:
                edge = home_x - start / 2 - 60 + (start + 120) * swept
                ramp = np.clip((edge - np.arange(W, dtype=np.float32)) / 36 + 0.5, 0, 1)
                mask = Image.fromarray(np.repeat((ramp[None, :] * 255).astype(np.uint8), H, 0))
                picture = Image.composite(clean, picture, mask)
                glow(picture, edge, home_ground - tall / 2, 16, tall * 0.62, (255, 244, 190),
                     0.55 * _bump(swept) ** 0.5, 12)
                for i in range(0 if getattr(traveller, "walks", False) else 9):
                    star(picture, edge + 22 * math.sin(i * 2.4 + t * 7),
                         home_ground - tall * ((i * 0.37 + t * 0.9) % 1), 5 + 7 * ((i * 0.61) % 1),
                         _bump(swept) ** 0.5)
            else:
                picture = clean
        if move > 0:
            sheet = table if self._rubbed is None else self._rubbed
            if getattr(traveller, "walks", False):  # no opening cut through round its body
                # The sheet's edges go first, so no outline of the paper is left over the place.
                inner = Image.new("L", (W, H), 0)
                ImageDraw.Draw(inner).rectangle(
                    (paper[0] + 60, paper[1] + 60, paper[2] - 60, paper[3] - 60), fill=255,
                )
                kept = np.asarray(inner.filter(ImageFilter.GaussianBlur(50)), np.float32) / 255
                # The place comes in fast, so the sheet is never seen lying over it.
                late = smooth(0.0, 0.3, move)
                opened = late * kept + min(2 * late, 1.0) * (1 - kept)
                picture = Image.composite(
                    world.convert("RGBA"), sheet.convert("RGBA"),
                    Image.fromarray((opened * 255).astype(np.uint8), "L"),
                )
            else:
                picture = _iris(sheet.convert("RGBA"), world, (x, ground - tall / 2),
                                move ** 1.5 * math.hypot(W, H), edge=False)
            layer = Image.new("RGBA", (W, H))
            self._looking_round(layer, share, swept, x, ground, tall=tall,
                                mirrored=self.facing_right, travelled=rolled,
                                **self._steps(_bump(move) ** 0.5, t))
            picture.alpha_composite(layer)
        sparks = smooth(0.4, 0.5, share) * (1 - smooth(0.62, 0.78, share))  # gone before the road
        for i in range(14):
            u = (t * 0.6 + i * 0.137) % 1
            angle = i * 2.399
            # Clear of the body: the stars rise round it, never lie on its feet or chest.
            star(picture, x + math.cos(angle) * (wide * 0.62 + u * 90),
                 ground - tall / 2 + math.sin(angle) * (tall * 0.62 + u * 70), 4 + 9 * (1 - u),
                 (1 - u) * sparks)
        self._boxed(x, ground, wide, tall)
        return picture


def _own_colour(
    rgb: np.ndarray, inside: np.ndarray, like: np.ndarray | None,
) -> tuple[np.ndarray, tuple[int, int, int, int]] | None:
    """The main strong colour of a picture and the box of what is painted in it; with ``like``
    the box of what is painted in that colour. ``None`` when too little is."""

    pixels = rgb.astype(np.float32)
    grey = pixels.mean(axis=2, keepdims=True)
    strong = inside & (pixels.max(axis=2) - pixels.min(axis=2) > 55)
    if like is None:
        if strong.sum() < 0.15 * max(int(inside.sum()), 1):
            return None
        # The colour most of it is painted in: the middle one of its strong pixels' hues.
        chroma = (pixels - grey)[strong]
        like = np.median(chroma, axis=0)
        like = np.median(chroma[(chroma @ like) > 0], axis=0)
    tone = pixels - grey
    along = (tone @ like) / (np.linalg.norm(tone, axis=2) * np.linalg.norm(like) + 1e-6)
    same = strong & (along > 0.9)
    if same.sum() < 400:
        return None
    cols, rows = same.sum(axis=0), same.sum(axis=1)
    xs = np.flatnonzero(cols >= 0.12 * cols.max())
    ys = np.flatnonzero(rows >= 0.12 * rows.max())
    return like, (int(xs[0]), int(ys[0]), int(xs[-1]) + 1, int(ys[-1]) + 1)


def _from_around(rgb: np.ndarray, known: np.ndarray) -> np.ndarray:
    """Every unknown pixel as the mean of the known ones nearest it: halve the picture until
    nothing is unknown, then carry the means back up."""

    weight = known.astype(np.float32)
    levels = [(rgb * weight[..., None], weight)]
    while levels[-1][1].min() <= 0 and min(levels[-1][1].shape) > 1:
        total, share = levels[-1]
        tall, wide = share.shape[0] + share.shape[0] % 2, share.shape[1] + share.shape[1] % 2
        pad = ((0, tall - share.shape[0]), (0, wide - share.shape[1]))
        total = np.pad(total, (*pad, (0, 0))).reshape(tall // 2, 2, wide // 2, 2, 3)
        share = np.pad(share, pad).reshape(tall // 2, 2, wide // 2, 2)
        levels.append((total.sum(axis=(1, 3)), share.sum(axis=(1, 3))))
    total, share = levels.pop()
    mean = total / np.maximum(share, 1e-6)[..., None]
    for total, share in reversed(levels):
        wider = np.dstack([
            np.asarray(Image.fromarray(mean[..., i]).resize(
                (share.shape[1], share.shape[0]), Image.Resampling.BILINEAR
            ))
            for i in range(3)
        ])
        mean = np.where(share[..., None] > 0, total / np.maximum(share, 1e-6)[..., None], wider)
    return np.asarray(mean, np.float32)


_RUB_SPARE: Final = 0.08  # of the box: a drawn one's hair, hand or hem that lies just outside it


def _rub_box(box: tuple[float, float, float, float]) -> tuple[float, float, float, float]:
    """The box of a drawn traveller that a redraw in another pose replaces, widened a little: the
    outline the cut was made on misses a wisp of hair or a fingertip, and a stray bit left on
    the sheet after the figure lifts off reads as a mistake."""

    wide, high = box[2] - box[0], box[3] - box[1]
    return (box[0] - _RUB_SPARE * wide, box[1] - _RUB_SPARE * high,
            box[2] + _RUB_SPARE * wide, box[3] + _RUB_SPARE * high)


def _erased(
    table: Image.Image, box: tuple[float, float, float, float], near: Image.Image | None = None,
    *, turned: bool = False, sheet: tuple[float, float, float, float] | None = None,
    drawn: tuple[float, float, float, float] | None = None,
) -> Image.Image:
    """The paper with the drawn traveller rubbed out: its strokes inside ``box`` are filled from
    the paper round them, so the sheet stays a sheet and shows no hole. With ``near`` only what
    lies on that mask, or in the lower part of the box (its legs), goes. When the clean one is
    ``turned`` another way, a stroke that stays within the box goes too (an arm held out), and
    so does every stroke that runs on from what goes, a little beyond the box (an ear, a tail).
    Only the ``sheet`` is rubbed: the table round it is not paper and is never filled."""

    rgb = np.asarray(table, np.float32)
    ink = rgb.max(axis=2) - rgb.min(axis=2) > 16
    ink |= rgb.max(axis=2) < 165
    inside = Image.new("L", table.size)
    ImageDraw.Draw(inside).rectangle(
        (box[0] - 10, box[1] - 10, box[2] + 10, box[3] + 10), fill=255
    )
    grown = Image.fromarray(ink.astype(np.uint8) * 255).filter(ImageFilter.MaxFilter(17))
    hole = (np.asarray(grown) > 0) & (np.asarray(inside) > 0)
    if near is not None:
        feet = np.zeros(hole.shape, bool)
        feet[max(round(box[1] + 0.55 * (box[3] - box[1])), 0):] = True
        ours = (np.asarray(near) > 0) | feet
        if turned:
            ours |= ~_reaching(np.asarray(grown) > 0, np.asarray(inside) > 0, ours)
        hole &= ours
        if turned:
            hole |= _running_on(np.asarray(grown) > 0, hole, box)
        elif drawn is not None:
            # The child's head, ear or tail that stands out past the clean one's outline is part
            # of the same drawing: it goes with it, or a ghost of it stays on the sheet.
            wide = (min(box[0], drawn[0]), min(box[1], drawn[1]),
                    max(box[2], drawn[2]), max(box[3], drawn[3]))
            own = np.zeros(hole.shape, bool)  # only inside the child's own box: a sun stays
            own[max(round(drawn[1]) - 6, 0):round(drawn[3]) + 6,
                max(round(drawn[0]) - 6, 0):round(drawn[2]) + 6] = True
            hole |= _running_on(np.asarray(grown) > 0, hole, wide) & own
    if sheet is not None:
        on_sheet = np.zeros(hole.shape, bool)
        top, left, bottom, right = (round(v) for v in (sheet[1], sheet[0], sheet[3], sheet[2]))
        on_sheet[top + 2:bottom - 2, left + 2:right - 2] = True
        hole &= on_sheet
    known = ~ink & ~hole
    fill = _from_around(rgb, known) + _paper_grain(rgb, known, hole)
    soft = Image.fromarray(hole.astype(np.uint8) * 255).filter(ImageFilter.GaussianBlur(6))
    share = np.asarray(soft, np.float32)[..., None] / 255
    out = rgb * (1 - share) + fill * share
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))


_GRAIN_BLUR: Final = 18.0  # the paper's creases and grain lie finer than this (pixels)


def _blurred(plane: np.ndarray, sigma: float) -> np.ndarray:
    """``plane`` softened (three box passes per axis, close to a Gaussian of ``sigma``)."""

    reach = max(1, round(sigma * 0.9))
    out = plane.astype(np.float32)
    for axis in (0, 1):
        for _ in range(3):
            padded = np.pad(out, [(reach, reach) if a == axis else (0, 0) for a in (0, 1)],
                            mode="edge")
            total = np.cumsum(padded, axis=axis, dtype=np.float64)
            total = np.concatenate([np.zeros_like(np.take(total, [0], axis=axis)), total], axis)
            size = out.shape[axis]
            out = ((np.take(total, range(2 * reach + 1, 2 * reach + 1 + size), axis=axis)
                    - np.take(total, range(0, size), axis=axis)) / (2 * reach + 1)
                   ).astype(np.float32)
    return out


def _paper_grain(rgb: np.ndarray, known: np.ndarray, hole: np.ndarray) -> np.ndarray:
    """The creases and grain of the paper, laid over the mean that fills a rubbed-out place: a
    flat fill is a bright, smooth patch beside the crumpled sheet. They are copied from a clean
    stretch of the sheet beside the hole (the one that is clean over most of it)."""

    weight = known.astype(np.float32)
    base = np.dstack([
        _blurred(rgb[..., i] * weight, _GRAIN_BLUR)
        / np.maximum(_blurred(weight, _GRAIN_BLUR), 1e-3)
        for i in range(3)
    ])
    detail = np.where(known[..., None], rgb - base, 0.0).astype(np.float32)
    ys, xs = np.nonzero(hole)
    if ys.size == 0:
        return np.zeros_like(rgb, np.float32)
    tall, wide = int(ys.max() - ys.min()) + 30, int(xs.max() - xs.min()) + 30
    shifts = tuple(
        (round(tall * up), round(wide * across))
        for up, across in (
            (0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (-1, -1), (1, -1), (-1, 1),
            (0, 2), (0, -2), (2, 0), (-2, 0), (0, .5), (0, -.5), (.5, 0), (-.5, 0),
            (0, 1.5), (0, -1.5), (1.5, 0), (-1.5, 0), (0, .25), (0, -.25), (.25, 0), (-.25, 0),
        )
    )
    by_share = sorted(shifts, key=lambda s: -float(np.roll(known, s, axis=(0, 1))[hole].mean()))
    grain = np.zeros_like(rgb, np.float32)
    left = hole.copy()
    for shift in by_share:  # each stretch of the hole takes the first clean copy that covers it
        covered = left & np.roll(known, shift, axis=(0, 1))
        grain[covered] = np.roll(detail, shift, axis=(0, 1))[covered]
        left &= ~covered
    return grain


_RUN_ON_X: Final = 0.3  # of the box's width: how far past it a stroke that runs on is followed
_RUN_ON_Y: Final = 0.2  # of the box's height


def _running_on(
    grown: np.ndarray, hole: np.ndarray, box: tuple[float, float, float, float],
) -> np.ndarray:
    """The strokes (``grown``) that run on from ``hole`` into a margin round ``box``: the tail or
    ear of a figure whose redraw stands wider than the child's drawing was."""

    pad_x, pad_y = _RUN_ON_X * (box[2] - box[0]), _RUN_ON_Y * (box[3] - box[1])
    reach = np.zeros(grown.shape, bool)
    reach[max(round(box[1] - pad_y), 0):round(box[3] + pad_y),
          max(round(box[0] - pad_x), 0):round(box[2] + pad_x)] = True
    size = (grown.shape[1] // 4, grown.shape[0] // 4)

    def small(mask: np.ndarray) -> np.ndarray:
        shown = Image.fromarray(mask.astype(np.uint8) * 255)
        return np.asarray(shown.resize(size, Image.Resampling.BILINEAR)) > 60

    open_ = small(grown & reach)
    found = small(hole) & open_
    while True:
        wider = Image.fromarray(found.astype(np.uint8) * 255).filter(ImageFilter.MaxFilter(3))
        next_ = (np.asarray(wider) > 0) & open_
        if (next_ == found).all():
            break
        found = next_
    whole = Image.fromarray(found.astype(np.uint8) * 255).filter(ImageFilter.MaxFilter(3))
    return (np.asarray(whole.resize((grown.shape[1], grown.shape[0]))) > 0) & grown & reach


def _reaching(ink: np.ndarray, inside: np.ndarray, ours: np.ndarray) -> np.ndarray:
    """The strokes that run on from outside the box without passing through what is ours: a
    sun or a flower that only dips into it."""

    size = (ink.shape[1] // 4, ink.shape[0] // 4)

    def small(mask: np.ndarray) -> np.ndarray:
        shown = Image.fromarray(mask.astype(np.uint8) * 255)
        return np.asarray(shown.resize(size, Image.Resampling.BILINEAR)) > 60

    open_ = small(ink & ~ours)
    found = open_ & ~small(inside)
    while True:
        grown = Image.fromarray(found.astype(np.uint8) * 255).filter(ImageFilter.MaxFilter(3))
        next_ = (np.asarray(grown) > 0) & open_
        if (next_ == found).all():
            break
        found = next_
    whole = Image.fromarray(found.astype(np.uint8) * 255).filter(ImageFilter.MaxFilter(3))
    return np.asarray(whole.resize((ink.shape[1], ink.shape[0]))) > 0


def _stepping(walker: Image.Image, step: float) -> Image.Image:
    """The walker with its feet in step: the lowest part is cut in two, and each foot in turn
    is lifted and set forward (to the left) while the other pushes back."""

    wide, tall = walker.size
    top = round(tall * 0.74)
    alpha = np.asarray(walker.getchannel("A"))[round(tall * 0.88):] > 60
    cols = np.flatnonzero(alpha.any(axis=0))
    if cols.size < 4:
        return walker
    middle = round((cols[0] + cols[-1]) / 2)
    reach, lift = 0.05 * wide, 0.06 * tall
    out = Image.new("RGBA", walker.size)
    for left, right, swing in ((0, middle, math.sin(step)), (middle, wide, -math.sin(step))):
        foot = walker.crop((left, top, right, tall))
        out.alpha_composite(foot, (round(left - reach * swing), round(top - lift * max(swing, 0))))
    body = np.asarray(walker).copy()
    body[round(tall * 0.84):, :, 3] = 0  # the body keeps the tops of the legs
    out.alpha_composite(Image.fromarray(body))
    return out


def _bump(share: float) -> float:
    """0 at both ends and 1 in the middle."""

    return math.sin(math.pi * min(max(share, 0.0), 1.0)) ** 2


def _iris(
    under: Image.Image, over: Image.Image, centre: tuple[float, float], radius: float,
    *, edge: bool = True,
) -> Image.Image:
    """``over`` seen in a circle that opens on ``under``, with a golden edge or a soft one."""

    if radius <= 0:
        return under.copy()
    mask = Image.new("L", under.size)
    around = (centre[0] - radius, centre[1] - radius, centre[0] + radius, centre[1] + radius)
    ImageDraw.Draw(mask).ellipse(around, fill=255)
    picture = Image.composite(over, under, mask.filter(ImageFilter.GaussianBlur(4 if edge else 24)))
    if edge and radius < math.hypot(*under.size):
        ImageDraw.Draw(picture).ellipse(around, outline=(255, 214, 70, 255), width=9)
    return picture


def _family(sprite: Image.Image, tall: float) -> list[Image.Image]:
    """A group cut from one picture (a mother and her young), each one apart and in the order
    they stand: the biggest ``tall`` high, each little one half as tall, every one with a crayon
    line round it and its colours pressed harder, so none reads as a pale dot."""

    alpha = np.asarray(sprite.getchannel("A")) > 40
    used = alpha.any(axis=0)
    parts: list[tuple[int, int]] = []
    start = None
    for col, on in enumerate([*used, False]):
        if on and start is None:
            start = col
        elif not on and start is not None:
            if col - start > 4:
                parts.append((start, col))
            start = None
    pieces = []
    for a, b in parts or [(0, sprite.width)]:
        rows = np.nonzero(alpha[:, a:b].any(axis=1))[0]
        pieces.append(sprite.crop((a, int(rows[0]), b, int(rows[-1]) + 1)))
    biggest = max(piece.height for piece in pieces)
    walkers = []
    for piece in pieces:
        high = tall if piece.height == biggest else tall * _YOUNG_TALL
        k = high / piece.height
        sized = piece.resize(
            (max(1, round(piece.width * k)), max(1, round(piece.height * k))),
            Image.Resampling.LANCZOS,
        )
        sized = ImageEnhance.Color(sized).enhance(1.35)
        line = max(3, round(high * 0.035)) | 1
        padded = Image.new("RGBA", (sized.width + 2 * line, sized.height + 2 * line))
        padded.alpha_composite(sized, (line, line))
        solid = padded.getchannel("A").point(lambda v: 255 if v > 90 else 0)
        drawn = Image.new("RGBA", padded.size, (*_OUTLINE, 0))
        drawn.putalpha(solid.filter(ImageFilter.MaxFilter(line)).filter(
            ImageFilter.GaussianBlur(0.7)))
        drawn.alpha_composite(padded)
        walkers.append(drawn)
    return walkers


__all__ = ["ROLLS", "ToldStory", "Traveller", "roles_of"]
