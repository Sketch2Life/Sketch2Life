"""A long flexible limb on the head of a four-legged walker (an elephant's trunk), moving as its
own part: it sways as the animal walks, and reaches down, curls to the mouth or lifts up when the
words say so.

Nothing here knows which animal it is. The limb is found from the drawing: a part the reader
named ``trunk``; else a "leg" that hangs from the head and not from the body (a vision model can
take a hanging trunk for a fifth leg); else a long, thin piece of the head that sticks out of its
round. It is cut out of the still drawing and bent along its own middle line, so it keeps its
width and its drawn strokes; its root stays joined to the head. What it uncovers on the head and
the body is filled with the colouring around it, as for any moved part. Pure code and Pillow (and
numpy for the bend itself).
"""

from __future__ import annotations

import math
import re
import unicodedata
from collections import OrderedDict, deque
from collections.abc import Sequence
from dataclasses import dataclass, replace
from typing import Final

import numpy as np
from PIL import Image, ImageChops, ImageFilter

from sketch2life.domain.layer_rig import Walk
from sketch2life.domain.layer_scene import Beat
from sketch2life.infrastructure.story_video.layers.core.bend import Bend, BendingRig
from sketch2life.infrastructure.story_video.layers.core.cutout import fill_hidden, filled_in
from sketch2life.infrastructure.story_video.layers.core.parts import PartMask, binary

TRUNK: Final = "trunk"  # the concept of a found limb on the head, and the kind of its piece
_WORK: Final = 240  # the outline is read at this size at most
_LONG: Final = 1.8  # a limb is at least this many times as long as it is wide
_LONG_HEAD: Final = 0.45  # and at least this share of the head's width long
_FILLED: Final = 0.1  # and at least this share of the head's width wide: a tube, not a stroke
_OUT: Final = 0.3  # its end lies this share of the head's width below the head or ahead of it
_THICKS: Final = (0.5, 0.65, 0.8, 0.95)  # of the head's inscribed radius: thinner is a limb
_TIP: Final = 0.15  # of the limb's length: its free end
_TIP_HELD: Final = 0.3  # at most this share of the free end touches the body or a leg
_SPINE: Final = 28  # points along the middle line
_ROOT_BAND: Final = 0.12  # of the limb's length: the root that never moves (shared with the head)
_HOLD: Final = 0.22  # of the limb's length: over this much from the root a turn comes on
_EDGE: Final = 2.5  # pixels of soft stroke edge beyond the widest point that go with the limb
_GROW: Final = 2  # the limb's mask takes the soft edge of its strokes
_CONTACT: Final = 3  # work pixels: a leg this close to the head hangs from it
# The poses, as angles from the way the animal faces (degrees, up positive), root to tip.
_DOWN: Final = -80.0  # reaching for the ground, a little forward
_RAISED: Final = (-35.0, 100.0)  # lifted: forward at the root, up and back at the tip
_TO_MOUTH: Final = (-100.0, -250.0)  # curled back under the head to the mouth
_SWAY_WALK: Final = 9.0  # degrees at the tip, with every step
_SWAY_IDLE: Final = 4.0  # standing: a slow swing
_SWAY_WAVE: Final = 22.0  # waved, when the words say so
_SWAY_SECONDS: Final = 2.6  # one slow swing standing
_WAVE_SECONDS: Final = 0.9  # one swing when waved
_IN_MS: Final = 600
_OUT_MS: Final = 500
_SHORTEST_MS: Final = 500
_LAIN_FORWARD: Final = 0.45  # lying down, the limb is lifted this far: forward along the ground

# What is heard -> what the limb does. Longer phrases win; "-" is heard and is no gesture.
TRUNK_WORDS: Final = {
    "hút nước": "drink", "uống nước": "drink", "hút": "drink", "uống": "drink",
    "drinks": "drink", "sucks up": "drink",
    "phun nước": "spray", "phun": "spray", "tắm": "spray", "sprays": "spray",
    "vẫy vòi": "wave", "vẫy cái vòi": "wave", "đung đưa vòi": "wave", "lắc vòi": "wave",
    "ngoe nguẩy vòi": "wave", "ve vẩy vòi": "wave", "waves its trunk": "wave",
    "giơ vòi": "raise", "vươn vòi": "raise", "nâng vòi": "raise", "giơ cao vòi": "raise",
    "cong vòi": "raise", "rống": "raise", "kêu": "raise", "trumpets": "raise",
    "raises its trunk": "raise",
    "đưa vào miệng": "mouth", "đưa lên miệng": "mouth", "cho vào miệng": "mouth",
    "into its mouth": "mouth",
    "nước uống": "-", "đồ uống": "-",
}
_NOT_NOW: Final = ("không", "chưa", "chẳng", "muốn", "sẽ", "đừng")
_THIS_PART: Final = ("vòi", "trunk")

Point = tuple[float, float]
Gesture = tuple[int, int, str]


# ----------------------------------------------------------------- what the words say
def _normal(text: str) -> str:
    spoken = unicodedata.normalize("NFC", text).casefold()
    return f" {' '.join(re.findall(r'[^\W_]+', spoken))} "


def trunk_gestures_of(text: str) -> tuple[str, ...]:
    """What a clause says the limb does, in the order it is said ("hút nước bằng vòi rồi đưa
    vào miệng": it drinks, then brings the water to its mouth)."""

    spoken = _normal(text)
    heard: list[tuple[int, str]] = []
    for phrase in sorted(TRUNK_WORDS, key=len, reverse=True):
        while (at := spoken.find(f" {phrase} ")) >= 0:
            before = spoken[:at].split()
            spoken = spoken[: at + 1] + "·" * len(phrase) + spoken[at + 1 + len(phrase):]
            if TRUNK_WORDS[phrase] == "-" or (before and before[-1] in _NOT_NOW):
                continue
            heard.append((at, TRUNK_WORDS[phrase]))
    told: list[str] = []
    for _at, name in sorted(heard):
        if not told or told[-1] != name:
            told.append(name)
    return tuple(told)


def trunk_spans(beats: Sequence[Beat], duration_ms: int) -> tuple[Gesture, ...]:
    """When the spoken clauses tell what the limb does. A clause that points at another part
    tells nothing here (its mark must stay on a still drawing); one about the limb itself does:
    what it does is what is taught.
    """

    spans: list[Gesture] = []
    for beat in sorted(beats, key=lambda item: item.start_ms):
        if beat.part is not None and beat.part.casefold() not in _THIS_PART:
            continue
        told = trunk_gestures_of(beat.text)
        # Drinking ends at the mouth already: "hút nước ... rồi đưa vào miệng" is one movement.
        names = tuple(
            name for at, name in enumerate(told)
            if not (name == "mouth" and at and told[at - 1] == "drink")
        )
        if not names:
            continue
        first = max(0, beat.start_ms)
        last = min(duration_ms, max(beat.end_ms, beat.sentence_end_ms or 0) + 300)
        share = (last - first) / len(names)
        for number, name in enumerate(names):
            start = round(first + number * share)
            end = last if number == len(names) - 1 else round(first + (number + 1) * share)
            if spans and spans[-1][2] == name and start - spans[-1][1] <= 1_200:
                spans[-1] = (spans[-1][0], max(end, spans[-1][1]), name)
                continue
            if end - start >= _SHORTEST_MS:
                spans.append((start, end, name))
    return tuple(spans)


def _ease(value: float) -> float:
    value = min(max(value, 0.0), 1.0)
    return value * value * (3 - 2 * value)


@dataclass(frozen=True, slots=True)
class TrunkPose:
    """How the limb is held: ``down`` reaches for the ground, ``raised`` lifts it up and back,
    ``mouth`` curls it under the head (each 0 as drawn to 1 wholly); ``sway`` turns it about its
    root (degrees at the tip) on top of that."""

    down: float = 0.0
    raised: float = 0.0
    mouth: float = 0.0
    sway: float = 0.0

    def key(self) -> tuple[int, int, int, int]:
        return (round(self.down * 40), round(self.raised * 40), round(self.mouth * 40),
                round(self.sway * 4))


def trunk_pose(
    spans: Sequence[Gesture], ms: float, *, seconds: float, step: float | None = None,
    calm: float = 1.0, lain: float = 0.0, still: float = 1.0,
) -> TrunkPose:
    """The pose at ``ms`` on the scene's clock. ``step``: how far through its stride a walk is
    (its seconds), when it walks; ``calm`` (0 to 1) fades the told gestures in and out at a cut;
    ``lain`` (0 to 1): how far the animal has lain down, its limb then laid forward on the ground;
    ``still`` (0 to 1): how far it stands; drinking and lifting wait for it, a wave does not.
    """

    down = raised = mouth = 0.0
    waved = 0.0
    for start, end, name in spans:
        if not start <= ms <= end:
            continue
        amount = _ease((ms - start) / _IN_MS) * _ease((end - ms) / _OUT_MS) * calm
        through = (ms - start) / max(end - start, 1)
        if name == "drink":
            # Down to the water, a sip held there, then up to the mouth.
            down += amount * (1 - _ease((through - 0.6) / 0.3))
            mouth += amount * _ease((through - 0.62) / 0.3)
        elif name == "mouth":
            mouth += amount
        elif name in ("raise", "spray"):
            raised += amount
        elif name == "wave":
            waved += amount
    down, raised, mouth = (value * still for value in (down, raised, mouth))
    raised += _LAIN_FORWARD * min(max(lain, 0.0), 1.0)
    down, raised, mouth = (min(value, 1.0) for value in (down, raised, mouth))
    if step is not None:
        sway = _SWAY_WALK * math.sin(2 * math.pi * step / 1.2)
    else:
        sway = _SWAY_IDLE * math.sin(2 * math.pi * seconds / _SWAY_SECONDS)
    sway *= 1 - 0.7 * max(down, raised, mouth)
    sway += _SWAY_WAVE * min(waved, 1.0) * math.sin(2 * math.pi * seconds / _WAVE_SECONDS)
    return TrunkPose(down, raised, mouth, sway)


# ----------------------------------------------------------------- finding the limb
def _scaled(mask: Image.Image, size: tuple[int, int]) -> Image.Image:
    return binary(mask.resize(size, Image.Resampling.BILINEAR)) if mask.size != size else mask


def _count(mask: Image.Image) -> int:
    return mask.histogram()[255]


def _wider(mask: Image.Image, reach: int) -> Image.Image:
    return mask.filter(ImageFilter.MaxFilter(2 * reach + 1)) if reach > 0 else mask


def _union(masks: Sequence[Image.Image], size: tuple[int, int]) -> Image.Image:
    every = Image.new("L", size, 0)
    for mask in masks:
        every = ImageChops.lighter(every, mask)
    return every


def _inscribed(mask: Image.Image) -> int:
    """How many 3x3 erosions the mask lives through: its inscribed radius, in pixels."""

    steps, left = 0, mask
    while left.getbbox() is not None and steps < 200:
        left = left.filter(ImageFilter.MinFilter(3))
        steps += 1
    return steps


def head_limb_relabelled(subject: Image.Image, masks: Sequence[PartMask]) -> list[PartMask]:
    """The masks as the walking rig takes them: a found limb on the head (``trunk``) is part of
    the head there, and so is a "leg" that hangs from the head and not from the body (a trunk a
    model took for a fifth leg). The limb is taken out of the rig's still drawing afterwards
    (``rig_without_trunk``)."""

    return [
        PartMask("head", part.mask, part.hidden) if part.concept == TRUNK else part
        for part in _hanging_leg_to_head(subject, masks)
    ]


def _hanging_leg_to_head(subject: Image.Image, masks: Sequence[PartMask]) -> list[PartMask]:
    """The masks with the one "leg" that hangs from the head given to the head. Only an odd count
    of legs is looked at (a walker has two or four); nothing changes when no leg hangs from the
    head, or when more than one seems to (then nothing is clear)."""

    heads = [part.mask for part in masks if part.concept == "head"]
    bodies = [part.mask for part in masks if part.concept == "body"]
    legs = [(index, part) for index, part in enumerate(masks) if part.concept == "leg"]
    if not heads or not bodies or len(legs) not in (3, 5):
        return list(masks)
    size = subject.size
    scale = min(1.0, _WORK / max(size))
    work = (max(1, round(size[0] * scale)), max(1, round(size[1] * scale)))
    head = _wider(_union([_scaled(m, work) for m in heads], work), _CONTACT)
    body = _wider(_union([_scaled(m, work) for m in bodies], work), _CONTACT)
    hanging = []
    for index, part in legs:
        leg = _scaled(part.mask, work)
        on_head = _count(ImageChops.darker(leg, head))
        on_body = _count(ImageChops.darker(leg, body))
        if on_head > 0 and on_head > 2 * on_body:
            hanging.append(index)
    if len(hanging) != 1:
        return list(masks)
    return [
        PartMask("head", part.mask, part.hidden) if index == hanging[0] else part
        for index, part in enumerate(masks)
    ]


def _geodesic(mask: Image.Image, seeds: Image.Image) -> dict[tuple[int, int], int]:
    """Steps from ``seeds`` to every pixel of ``mask``, inside it."""

    width = mask.width
    inside = mask.tobytes()
    starts = seeds.tobytes()
    far: dict[tuple[int, int], int] = {}
    queue: deque[tuple[int, int]] = deque()
    for index, value in enumerate(starts):
        if value and inside[index]:
            point = (index % width, index // width)
            far[point] = 0
            queue.append(point)
    while queue:
        x, y = queue.popleft()
        step = far[x, y] + 1
        for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if 0 <= nx < width and 0 <= ny < mask.height and (nx, ny) not in far \
                    and inside[ny * width + nx]:
                far[nx, ny] = step
                queue.append((nx, ny))
    return far


def _spine(far: dict[tuple[int, int], int]) -> list[Point]:
    """The middle line, root to tip: where the pixels at each distance from the root are."""

    longest = max(far.values())
    bins = max(4, min(_SPINE, longest))
    sums: list[list[float]] = [[0.0, 0.0, 0.0] for _ in range(bins)]
    for (x, y), step in far.items():
        at = min(bins - 1, step * bins // (longest + 1))
        sums[at][0] += x
        sums[at][1] += y
        sums[at][2] += 1
    line = [(sx / n, sy / n) for sx, sy, n in sums if n]
    smooth = [line[0]]
    for index in range(1, len(line) - 1):
        a, b, c = line[index - 1], line[index], line[index + 1]
        smooth.append(((a[0] + 2 * b[0] + c[0]) / 4, (a[1] + 2 * b[1] + c[1]) / 4))
    smooth.append(line[-1])
    return smooth


@dataclass(frozen=True, slots=True)
class _Found:
    mask: Image.Image  # the limb's own pixels, the subject's size
    spine: tuple[Point, ...]  # root to tip, in the subject's pixels


def _limb_of_head(
    region: Image.Image, held_by: Image.Image, facing: str | None,
) -> tuple[Image.Image, Image.Image] | None:
    """The limb of a head (``region``: the head and the ink joined to it that no other part
    claims) and the head it hangs from, or ``None``. The head is what stays of ``region`` when
    everything thinner than a share of the head's own width is taken away; a limb is a piece taken
    away that is long, filled (not a strip of outline), free at its far end (not held by the body
    or a leg) and that reaches well below the head or ahead of it (an ear stays beside it).
    Shares from the narrowest up are tried: a thin trunk comes away clean at the first, while a
    child's trunk can be almost as wide as the head and comes away only at a wider one.
    """

    radius = _inscribed(region)
    if radius < 3:
        return None
    across = 2.0 * radius  # how wide the head is
    ahead = -1 if facing == "left" else 1
    touching = held_by.load()
    assert touching is not None
    for share in _THICKS:
        size_of = 2 * max(1, round(share * radius)) + 1
        thick = region.filter(ImageFilter.MinFilter(size_of)).filter(ImageFilter.MaxFilter(size_of))
        thin = ImageChops.subtract(region, _wider(thick, 1))
        anchor = _wider(thick, 2)
        best: tuple[float, Image.Image, Image.Image] | None = None
        for piece in _pieces(thin):
            seeds = ImageChops.darker(piece, anchor)
            if seeds.getbbox() is None:
                continue
            far = _geodesic(piece, _wider(seeds, 1))
            if not far:
                continue
            length = max(far.values())
            wide = len(far) / max(length, 1)
            if length < _LONG * wide or length < _LONG_HEAD * across or wide < _FILLED * across:
                continue
            tip = [point for point, step in far.items() if step >= (1 - _TIP) * length]
            if sum(1 for x, y in tip if touching[x, y]) > _TIP_HELD * len(tip):
                continue
            core = _piece_with(thick, _wider(piece, 2))
            core_box = None if core is None else core.getbbox()
            if core_box is None:
                continue
            end_x = sum(x for x, _y in tip) / len(tip)
            end_y = sum(y for _x, y in tip) / len(tip)
            below = end_y - core_box[3]
            front = core_box[0] - end_x if ahead < 0 else end_x - core_box[2]
            if max(below, front) < _OUT * across:
                continue
            if best is None or length > best[0]:
                best = (float(length), piece, anchor)
        if best is not None:
            return best[1], best[2]
    return None


def _found_limb(
    subject: Image.Image, masks: Sequence[PartMask], facing: str | None,
) -> _Found | None:
    size = subject.size
    scale = min(1.0, _WORK / max(size))
    work = (max(1, round(size[0] * scale)), max(1, round(size[1] * scale)))
    solid = binary(subject.getchannel("A").resize(work, Image.Resampling.BILINEAR))

    def of(*concepts: str) -> Image.Image:
        return _union(
            [_scaled(part.mask, work) for part in masks if part.concept in concepts], work,
        )

    head = ImageChops.darker(of("head"), solid)
    named = ImageChops.darker(of(TRUNK), solid)
    if named.getbbox() is not None:
        # A named limb's box often runs up into the head: the head keeps what lies in it.
        outside = ImageChops.subtract(named, head)
        limb = outside if _count(outside) >= 0.5 * _count(named) else named
        limb = _piece_with(limb, limb) or limb
        anchor = _wider(ImageChops.lighter(head, of("body")), 2)
    else:
        if head.getbbox() is None:
            return None
        # The head and what no other part claims around it: the limb may lie outside its box.
        others = _wider(of("body", "leg", "tail", "wing", "fin", "arm", "wheel"), 1)
        held_by = _wider(others, 2)
        free = ImageChops.subtract(solid, others)
        region = _piece_with(free, head)
        if region is None:
            return None
        found = _limb_of_head(region, held_by, facing)
        if found is None:
            return None
        limb, anchor = found
    seeds = ImageChops.darker(limb, anchor)
    if seeds.getbbox() is None:
        seeds = _nearest_end(limb, head if head.getbbox() else of("body"))
    far = _geodesic(limb, seeds)
    if len(far) < 8 or max(far.values()) < 4:
        return None
    spine = _spine(far)
    back = 1 / scale
    full = binary(limb.resize(size, Image.Resampling.BILINEAR))
    full = ImageChops.darker(full, binary(subject.getchannel("A")))
    del facing  # the poses are told from the facing later; finding needs none
    return _Found(full, tuple(((x + 0.5) * back, (y + 0.5) * back) for x, y in spine))


def _pieces(mask: Image.Image) -> list[Image.Image]:
    """The connected pieces of ``mask``, largest first."""

    width, height = mask.size
    data = bytearray(mask.tobytes())
    found: list[tuple[int, Image.Image]] = []
    for start in range(len(data)):
        if not data[start]:
            continue
        piece = Image.new("L", mask.size, 0)
        pixels = piece.load()
        assert pixels is not None
        queue = deque([start])
        data[start] = 0
        count = 0
        while queue:
            index = queue.popleft()
            x, y = index % width, index // width
            pixels[x, y] = 255
            count += 1
            for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if 0 <= nx < width and 0 <= ny < height and data[ny * width + nx]:
                    data[ny * width + nx] = 0
                    queue.append(ny * width + nx)
        found.append((count, piece))
    return [piece for _count_of, piece in sorted(found, key=lambda item: -item[0])]


def _piece_with(mask: Image.Image, inside: Image.Image) -> Image.Image | None:
    """The piece of ``mask`` that holds most of ``inside``."""

    best = max(
        _pieces(mask), key=lambda piece: _count(ImageChops.darker(piece, inside)), default=None,
    )
    if best is None or _count(ImageChops.darker(best, inside)) == 0:
        return None
    return best


def _nearest_end(limb: Image.Image, to: Image.Image) -> Image.Image:
    """A seed at the limb's pixel nearest to ``to`` (its root, when it touches nothing)."""

    box = to.getbbox() or (0, 0, *to.size)
    centre = ((box[0] + box[2]) / 2, (box[1] + box[3]) / 2)
    width = limb.width
    points = [(i % width, i // width) for i, value in enumerate(limb.tobytes()) if value]
    x, y = min(points, key=lambda p: math.dist(p, centre))
    seed = Image.new("L", limb.size, 0)
    seed.putpixel((x, y), 255)
    return seed


# ----------------------------------------------------------------- the limb and its bend
@dataclass(frozen=True)
class Trunk:
    """The cut-out limb: its pixels, its middle line and how wide it is around it."""

    image: np.ndarray  # premultiplied RGBA floats, the subject's size, only the limb's pixels
    mask: Image.Image  # "L", the pixels taken from the still drawing
    spine: np.ndarray  # (n, 2) root to tip
    reach: float  # pixels from the middle line to the limb's outer edge
    forward: float  # +1 when the animal faces right, -1 when left
    sole: float  # the ground line, in the subject's pixels

    @property
    def root(self) -> Point:
        return float(self.spine[0, 0]), float(self.spine[0, 1])

    @property
    def length(self) -> float:
        return float(np.sum(np.hypot(*np.diff(self.spine, axis=0).T)))

    @property
    def room(self) -> int:
        """Half the side of the square around the root that every pose stays inside."""

        return math.ceil(self.length + self.reach + 3)

    def _angles(self) -> np.ndarray:
        """Each segment's direction as an angle from the way the animal faces, up positive,
        unwrapped from root to tip."""

        steps = np.diff(self.spine, axis=0)
        angles = np.degrees(np.arctan2(-steps[:, 1], self.forward * steps[:, 0]))
        return np.degrees(np.unwrap(np.radians(angles)))

    def bent_spine(self, pose: TrunkPose) -> np.ndarray:
        steps = np.diff(self.spine, axis=0)
        lengths = np.hypot(steps[:, 0], steps[:, 1])
        drawn = self._angles()
        share = (np.cumsum(lengths) - lengths / 2) / max(float(lengths.sum()), 1.0)
        onset = np.array([_ease((u - _ROOT_BAND) / (_HOLD - _ROOT_BAND)) for u in share])
        # Each target is reached from the side the limb already points to.
        angles = drawn.copy()
        if pose.down > 1e-3:
            down = np.full_like(drawn, self._reaching_down(lengths))
            angles = angles + pose.down * onset * (down - angles)
        if pose.mouth > 1e-3:
            curl = _TO_MOUTH[0] + (_TO_MOUTH[1] - _TO_MOUTH[0]) * share ** 1.2
            curl = curl + 360.0 * np.round((angles[0] - curl[0]) / 360.0)
            angles = angles + pose.mouth * onset * (curl - angles)
        if pose.raised > 1e-3:
            lift = _RAISED[0] + (_RAISED[1] - _RAISED[0]) * share
            # From hanging down, up means turning forward: never back through the body.
            while lift[0] < angles[0] - 180:
                lift = lift + 360.0
            while lift[0] > angles[0] + 180:
                lift = lift - 360.0
            angles = angles + pose.raised * onset * (lift - angles)
        if abs(pose.sway) > 1e-3:
            # The turn grows along the limb, so it swings from its root and bends as it goes.
            angles = angles + pose.sway * np.array([_ease(u / 0.7) for u in share])
        radians = np.radians(angles)
        moves = np.stack(
            [self.forward * np.cos(radians) * lengths, -np.sin(radians) * lengths], axis=1,
        )
        return np.vstack([self.spine[:1], self.spine[:1] + np.cumsum(moves, axis=0)])

    def _reaching_down(self, lengths: np.ndarray) -> float:
        """The angle at which the straightened limb points down without going below the
        ground: straight down when it is short enough, else further forward."""

        room = self.sole - self.root[1] - self.reach
        whole = float(lengths.sum())
        if whole <= 1 or room >= whole * math.sin(math.radians(-_DOWN)):
            return _DOWN
        return -math.degrees(math.asin(max(0.0, min(1.0, room / whole))))

    def drawn(self, pose: TrunkPose) -> tuple[Image.Image, tuple[int, int]]:
        """The limb in ``pose``: a picture ("RGBa") and where its corner lies in the subject.
        The picture is always the same size, a square around the root."""

        room = self.room
        rx, ry = self.root
        corner = (round(rx) - room, round(ry) - room)
        side = 2 * room
        bent = self.bent_spine(pose)
        lo = np.floor(bent.min(axis=0) - self.reach - 2)
        hi = np.ceil(bent.max(axis=0) + self.reach + 2)
        x0 = int(max(corner[0], lo[0]))
        y0 = int(max(corner[1], lo[1]))
        x1 = int(min(corner[0] + side, hi[0]))
        y1 = int(min(corner[1] + side, hi[1]))
        out = np.zeros((side, side, 4), np.float32)
        if x1 > x0 and y1 > y0:
            xs, ys = np.meshgrid(np.arange(x0, x1) + 0.5, np.arange(y0, y1) + 0.5)
            sx, sy, inside = self._source(bent, xs.ravel(), ys.ravel())
            sampled = _bilinear(self.image, sx, sy) * inside[:, None]
            out[y0 - corner[1]:y1 - corner[1], x0 - corner[0]:x1 - corner[0]] = sampled.reshape(
                y1 - y0, x1 - x0, 4,
            )
        picture = Image.fromarray(np.clip(out + 0.5, 0, 255).astype(np.uint8), "RGBa")
        return picture, corner

    def _source(
        self, bent: np.ndarray, xs: np.ndarray, ys: np.ndarray,
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Where each shown pixel was drawn: the same distance along the middle line and the
        same distance across it."""

        start, end = bent[:-1], bent[1:]
        along = end - start
        lengths = np.maximum(np.hypot(along[:, 0], along[:, 1]), 1e-6)
        units = along / lengths[:, None]
        px = xs[:, None] - start[None, :, 0]
        py = ys[:, None] - start[None, :, 1]
        raw = px * units[None, :, 0] + py * units[None, :, 1]
        t = np.clip(raw, 0.0, lengths[None, :])
        dx, dy = px - t * units[None, :, 0], py - t * units[None, :, 1]
        nearest = np.argmin(dx * dx + dy * dy, axis=1)
        rows = np.arange(len(xs))
        last = len(lengths) - 1
        tt = t[rows, nearest]
        # Beyond either end the line goes on straight: the rounded tip and the root.
        tt = np.where(nearest == last, np.maximum(raw[rows, nearest], 0.0), tt)
        tt = np.where(nearest == 0, np.minimum(raw[rows, nearest], lengths[0]), tt)
        ux, uy = units[nearest, 0], units[nearest, 1]
        across = (xs - start[nearest, 0]) * -uy + (ys - start[nearest, 1]) * ux
        drawn_start = self.spine[:-1]
        drawn_along = np.diff(self.spine, axis=0)
        drawn_lengths = np.maximum(np.hypot(drawn_along[:, 0], drawn_along[:, 1]), 1e-6)
        dux = drawn_along[nearest, 0] / drawn_lengths[nearest]
        duy = drawn_along[nearest, 1] / drawn_lengths[nearest]
        sx = drawn_start[nearest, 0] + tt * dux - across * duy
        sy = drawn_start[nearest, 1] + tt * duy + across * dux
        inside = (np.abs(across) <= self.reach + 1.0) & (tt <= lengths[nearest] + self.reach + 1)
        return sx, sy, inside.astype(np.float32)


def _bilinear(image: np.ndarray, xs: np.ndarray, ys: np.ndarray) -> np.ndarray:
    height, width = image.shape[:2]
    fx, fy = xs - 0.5, ys - 0.5
    x0, y0 = np.floor(fx).astype(int), np.floor(fy).astype(int)
    ax, ay = (fx - x0)[:, None], (fy - y0)[:, None]

    def at(x: np.ndarray, y: np.ndarray) -> np.ndarray:
        ok = (x >= 0) & (x < width) & (y >= 0) & (y < height)
        values = image[np.clip(y, 0, height - 1), np.clip(x, 0, width - 1)]
        return np.asarray(values * ok[:, None], np.float32)

    return np.asarray(
        at(x0, y0) * (1 - ax) * (1 - ay) + at(x0 + 1, y0) * ax * (1 - ay)
        + at(x0, y0 + 1) * (1 - ax) * ay + at(x0 + 1, y0 + 1) * ax * ay,
        np.float32,
    )


def trunk_of(
    subject: Image.Image, masks: Sequence[PartMask], facing: str | None,
) -> Trunk | None:
    """The limb on the head of a walker facing left or right, or ``None`` when there is none
    that is plainly one."""

    if facing not in ("left", "right"):
        return None
    subject = subject.convert("RGBA")
    found = _found_limb(subject, _hanging_leg_to_head(subject, masks), facing)
    if found is None:
        return None
    alpha = subject.getchannel("A")
    there = alpha.point([0] + [255] * 255)
    mask = ImageChops.darker(_wider(found.mask, _GROW), there)
    spine = np.array(found.spine, np.float64)
    points = np.argwhere(np.asarray(found.mask) > 127)[:, ::-1] + 0.5
    if len(points) < 12:
        return None
    gaps = []
    for chunk in np.array_split(points, max(1, len(points) // 4000 + 1)):
        dx = chunk[:, None, 0] - spine[None, :, 0]
        dy = chunk[:, None, 1] - spine[None, :, 1]
        gaps.append(np.sqrt((dx * dx + dy * dy).min(axis=1)))
    reach = float(np.percentile(np.concatenate(gaps), 98)) + _EDGE
    sole_box = alpha.getbbox()
    sole = float(sole_box[3]) if sole_box else float(subject.height)
    held = subject.copy()
    held.putalpha(ImageChops.darker(alpha, mask))
    image = np.asarray(held.convert("RGBa"), np.float32)
    return Trunk(image, mask, spine, reach, 1.0 if facing == "right" else -1.0, sole)


# ----------------------------------------------------------------- on the rig
def rig_without_trunk(rig: BendingRig, trunk: Trunk, body: Image.Image | None) -> BendingRig:
    """``rig`` with the limb taken out of its still drawing (what it uncovered on the body
    filled with the colouring around it), with room around it for every pose, and the limb as
    drawn as its last piece, in front."""

    base = rig.base.copy()
    base.putalpha(ImageChops.subtract(base.getchannel("A"), trunk.mask))
    if body is not None:
        behind = ImageChops.darker(trunk.mask, filled_in(binary(body)))
        base = fill_hidden(base, behind)
    rx, ry = trunk.root
    width, height = rig.size
    room = trunk.room
    need = max(0, math.ceil(room - min(rx, ry, width - rx, height - ry)))
    stripped = replace(rig, base=base, pad=max(rig.pad, need + 2))
    return with_trunk_pose(stripped, trunk, TrunkPose())


def with_trunk_pose(rig: BendingRig, trunk: Trunk, pose: TrunkPose) -> BendingRig:
    """``rig`` (one ``rig_without_trunk`` made) with its limb in ``pose``."""

    picture, corner = trunk.drawn(pose)
    piece = Bend(TRUNK, picture, corner, trunk.root, length=trunk.length)
    pieces = tuple(p for p in rig.pieces if p.kind != TRUNK)
    return replace(rig, pieces=(*pieces, piece))


_KEPT_POSES: Final = 96  # bent limbs kept for reuse; a sway repeats the same few poses


class LimbOnRig:
    """A walker's rig with its limb taken out, and the limb put back in the pose of each instant.
    The renderer keeps one per drawing and asks it for the rig of every frame."""

    def __init__(self, trunk: Trunk, rig: BendingRig) -> None:
        self.trunk = trunk
        self.rig = rig  # the limb as drawn: what the renderer measures its rest by
        self._kept: OrderedDict[tuple[int, int, int, int], BendingRig] = OrderedDict()

    def at(
        self, spans: Sequence[Gesture], ms: float, *, seconds: float,
        walking: tuple[Walk, float] | None, calm: float = 1.0, lain: float = 0.0,
    ) -> BendingRig:
        """The rig at ``ms``: ``walking`` is the walk and how far into it, when there is one;
        what the words tell plays only while the animal stands (``calm`` fades it at a cut)."""

        step = None
        if walking is not None:
            walk, gone = walking
            if walk.speed > 0 and gone < walk.moving_seconds:
                step = gone
        pose = trunk_pose(
            spans, ms, seconds=seconds, step=step, calm=calm, lain=lain,
            still=0.0 if step is not None else 1.0,
        )
        key = pose.key()
        rig = self._kept.get(key)
        if rig is None:
            rig = with_trunk_pose(self.rig, self.trunk, pose)
            self._kept[key] = rig
            if len(self._kept) > _KEPT_POSES:
                self._kept.popitem(last=False)
        else:
            self._kept.move_to_end(key)
        return rig


def limb_on_rig(
    subject: Image.Image, masks: Sequence[PartMask], rig: BendingRig,
) -> LimbOnRig | None:
    """The limb on the head of a walker whose ``rig`` was built from ``head_limb_relabelled``
    masks, or ``None`` (then nothing changes: the rig is used as it is)."""

    if rig.family != "legs" or rig.facing not in ("left", "right"):
        return None
    trunk = trunk_of(subject, masks, rig.facing)
    if trunk is None:
        return None
    body = _union(
        [_scaled(part.mask, subject.size) for part in masks if part.concept == "body"],
        subject.size,
    )
    stripped = rig_without_trunk(rig, trunk, body if body.getbbox() is not None else None)
    return LimbOnRig(trunk, stripped)


__all__ = [
    "LimbOnRig", "limb_on_rig",
    "TRUNK", "TRUNK_WORDS", "Trunk", "TrunkPose", "head_limb_relabelled", "rig_without_trunk",
    "trunk_gestures_of", "trunk_of", "trunk_pose", "trunk_spans", "with_trunk_pose",
]
