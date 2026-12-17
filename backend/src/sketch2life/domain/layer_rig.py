"""Which drawn parts may move on their own, and the steps of a walk (FEAT-099 S7).

A walk is planned from the feet: a foot that stands stays exactly where it is while the body passes
over it, then lifts and lands ahead. Boxes are shares of the subject's own box. Pure code: no files,
images, HTTP or model.
"""

from __future__ import annotations

import math
import re
import unicodedata
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Final

from sketch2life.domain.layer_scene import Box

STEP_SECONDS: Final = 1.2  # one stride of one leg
STANDING_SHARE: Final = 0.72  # the share of a stride a foot is on the ground
SWING: Final = math.radians(14.4)  # how far a leg leans each way at walking speed
SWING_LIMIT: Final = math.radians(24)  # no leg ever leans further than this
_RAMP_SECONDS: Final = 0.8  # the body speeds up and slows down this long
_SHORTEST_WALK: Final = 12.0  # pixels; less than this reads as a shake
# Of four side-view legs, the nearer leg need not occur in the same order at each end.
_PHASES: Final = {2: (0.0, 0.5), 4: (0.0, 0.5, 0.0, 0.5)}
_BODY_NAMES: Final = frozenset({"thân", "bụng", "lưng", "mai", "ngực", "đầu", "thân xe", "váy"})
_SAME_PIECE: Final = 0.3  # boxes sharing this much of the smaller one are strokes of one piece
_WITHIN: Final = 0.9  # a box this far inside a piece is a mark on it
_OFF_CENTRE: Final = 0.1  # a head this far from the middle says which way the animal looks
# family -> what the names of its moving parts start with
_PART_WORDS: Final = {
    "legs": ("chân",),
    "wheels": ("bánh",),
    "swim": ("đuôi", "vây"),
    "wings": ("cánh",),
}
_NOT_PARTS: Final = ("cánh hoa",)
# Animals drawn with a pair of feelers. Elsewhere "râu" also means a whisker, a beard or corn silk.
_FEELERS: Final = (
    "ong", "bướm", "kiến", "bọ rùa", "bọ ngựa", "bọ cánh cứng", "chuồn chuồn", "châu chấu",
    "cào cào", "gián", "dế", "ốc sên", "tôm",
    "bee", "butterfly", "ant", "beetle", "ladybug", "dragonfly", "grasshopper", "snail", "shrimp",
)
_FEELER_ABOVE: Final = 0.2  # a feeler ends this share of the body's height above its bottom
# What a part finder is asked for, in its own language, and the part name the rig knows it by.
PART_CONCEPTS: Final = {
    "leg": "chân",
    "wheel": "bánh xe",
    "wing": "cánh",
    "tail": "đuôi",
    "fin": "vây",
    "antenna": "râu",
    "head": "đầu",
    "body": "thân",
    "beak": "mỏ",
    "arm": "tay",
}
_FAMILY_CONCEPTS: Final = {
    "legs": ("leg", "body", "head"),
    "wheels": ("wheel",),
    "swim": ("tail", "fin", "body"),
    "wings": ("wing", "body"),
}


def concept_of_part(name: str) -> str | None:
    """The concept a part name of a drawing stands for, or ``None`` when no finder is asked for it.
    """

    if name == "đầu":
        return "head"
    if name in _BODY_NAMES:
        return "body"
    if name in _NOT_PARTS:
        return None
    for concept in ("leg", "wheel", "wing", "tail", "fin", "beak", "arm"):
        if name.startswith(PART_CONCEPTS[concept].split()[0]):
            return concept
    return None


def needed_concepts(family: str) -> tuple[str, ...]:
    """What has to be found on a drawing before this family of movement can use it."""

    return _FAMILY_CONCEPTS.get(family, ())


def _union(a: Box, b: Box) -> Box:
    return min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3])


def _same_piece(a: Box, b: Box) -> bool:
    shared = max(0.0, min(a[2], b[2]) - max(a[0], b[0])) * max(
        0.0, min(a[3], b[3]) - max(a[1], b[1])
    )
    smaller = min((a[2] - a[0]) * (a[3] - a[1]), (b[2] - b[0]) * (b[3] - b[1]))
    return smaller > 0 and shared >= _SAME_PIECE * smaller


def merge_boxes(boxes: Sequence[Box]) -> tuple[Box, ...]:
    """One box for each drawn piece, from left to right."""

    merged: list[Box] = []
    for box in boxes:
        while True:
            other = next((item for item in merged if _same_piece(item, box)), None)
            if other is None:
                break
            merged.remove(other)
            box = _union(box, other)
        merged.append(box)
    return tuple(sorted(merged))


def part_boxes(family: str, parts: Mapping[str, Sequence[Box]]) -> tuple[Box, ...]:
    """The pieces of a drawing that this family of movement turns."""

    words = _PART_WORDS.get(family, ())
    boxes = [
        box
        for name, found in parts.items()
        if name.startswith(words) and name not in _NOT_PARTS
        for box in found
    ]
    return merge_boxes(boxes)


def body_boxes(parts: Mapping[str, Sequence[Box]]) -> tuple[Box, ...]:
    """The pieces that stay together while the others move."""

    return tuple(
        sorted(box for name, found in parts.items() if name in _BODY_NAMES for box in found)
    )


def crossing_boxes(
    family: str, parts: Mapping[str, Sequence[Box]], box: Box
) -> tuple[Box, ...]:
    """Other drawn things that reach into a moving piece and out of it again, like a wand held
    across a wing. A mark that lies within the piece belongs to it and moves with it.
    """

    words = _PART_WORDS.get(family, ())
    crossing = []
    for name, found in parts.items():
        if name in _BODY_NAMES or (name.startswith(words) and name not in _NOT_PARTS):
            continue
        for other in found:
            shared = max(0.0, min(box[2], other[2]) - max(box[0], other[0])) * max(
                0.0, min(box[3], other[3]) - max(box[1], other[1])
            )
            area = (other[2] - other[0]) * (other[3] - other[1])
            if shared > 0 and shared < _WITHIN * area:
                crossing.append(other)
    return tuple(crossing)


def facing_of(parts: Mapping[str, Sequence[Box]]) -> str | None:
    """``left`` or ``right`` as the head shows it; ``None`` when nothing says so."""

    heads = parts.get("đầu")
    if not heads:
        return None
    middle = (min(box[0] for box in heads) + max(box[2] for box in heads)) / 2
    if abs(middle - 0.5) < _OFF_CENTRE:
        return None
    return "right" if middle > 0.5 else "left"


def antennae_among(legs: Sequence[Box], body: Box, subject: str) -> tuple[int, ...]:
    """Which of the pieces a model called legs are the two feelers of an animal that has them.

    A feeler sticks out beside the body and ends well above its bottom, while at least two legs
    reach further down. Both are on one side; anything less clear stays a leg.
    """

    words = " ".join(re.findall(r"\w+", unicodedata.normalize("NFC", subject).lower()))
    if not any(f" {name} " in f" {words} " for name in _FEELERS):
        return ()
    level = body[3] - _FEELER_ABOVE * (body[3] - body[1])
    high = [
        index for index, box in enumerate(legs)
        if box[3] < level and (box[0] < body[0] or box[2] > body[2])
    ]
    middle = (body[0] + body[2]) / 2
    sides = {(legs[index][0] + legs[index][2]) / 2 > middle for index in high}
    lower = sum(box[3] >= level for box in legs)
    return tuple(high) if 1 <= len(high) <= 2 and len(sides) == 1 and lower >= 2 else ()


@dataclass(frozen=True, slots=True)
class _Step:
    lifts: float  # seconds
    lands: float
    start: float  # how far the foot has come when it lifts
    end: float


@dataclass(frozen=True, slots=True)
class Walk:
    """A walk of ``distance`` pixels. Offsets count forward from where the drawing stands."""

    distance: float
    speed: float
    moving_seconds: float  # the body moves from 0 to here
    ramp: float
    steps: tuple[tuple[_Step, ...], ...]  # for each leg

    def body(self, seconds: float) -> float:
        return _travelled(seconds, self.distance, self.speed, self.moving_seconds, self.ramp)

    def foot(self, leg: int, seconds: float) -> tuple[float, float]:
        """How far the foot has come and how high it is lifted (0 to 1)."""

        offset = 0.0
        for step in self.steps[leg]:
            if seconds <= step.lifts:
                break
            if seconds < step.lands:
                share = (seconds - step.lifts) / (step.lands - step.lifts)
                eased = 0.5 - 0.5 * math.cos(math.pi * share)
                return step.start + (step.end - step.start) * eased, math.sin(math.pi * share) ** 2
            offset = step.end
        return offset, 0.0

    def rise(self, seconds: float) -> float:
        """The body rises slightly as weight transfers to the planted feet."""
        return max(self.foot(leg, seconds)[1] for leg in range(len(self.steps)))

    def swings_between(self, leg: int, earlier: float, later: float) -> bool:
        return any(step.lifts < later and earlier < step.lands for step in self.steps[leg])


def _travelled(seconds: float, distance: float, speed: float, moving: float, ramp: float) -> float:
    if seconds <= 0:
        return 0.0
    if seconds >= moving:
        return distance
    if seconds < ramp:
        return speed * seconds * seconds / (2 * ramp)
    if seconds <= moving - ramp:
        return speed * (seconds - ramp / 2)
    return distance - speed * (moving - seconds) ** 2 / (2 * ramp)


def plan_walk(
    *, distance: float, duration: float, legs: int, leg_length: float,
    step_seconds: float = STEP_SECONDS,
) -> Walk | None:
    """The longest comfortable walk up to ``distance`` that ends within ``duration`` seconds.

    ``None`` when there is no room or no time for a step.
    """

    moving = duration - step_seconds  # every foot still steps under the body after it stops
    ramp = _RAMP_SECONDS
    if legs not in _PHASES or leg_length <= 0 or step_seconds <= 0 or moving < 2 * ramp:
        return None
    comfortable = 1.85 * leg_length * math.tan(SWING) / (STANDING_SHARE * step_seconds)
    # A short way takes fewer steps, with the remaining time spent at rest.
    moving = min(moving, max(2 * ramp, distance / comfortable + ramp))
    speed = min(comfortable, distance / (moving - ramp))
    walked = speed * (moving - ramp)
    if walked < _SHORTEST_WALK:
        return None
    return _steps(walked, speed, moving, ramp, legs, step_seconds)


def plan_crossing(
    *, distance: float, duration: float, legs: int, leg_length: float,
    standing: float = STANDING_SHARE, least_step: float = 0.10,
) -> Walk:
    """Cover an edge crossing in full, using shorter strides as the required speed rises.

    ``standing`` is the share of a stride a foot is on the ground and ``least_step`` the
    shortest stride in seconds: a quick small walker (a bird) keeps its feet in the air long
    enough to be seen stepping.
    """
    # Leave time for the last planted foot to catch up before handing off to the scene.
    ramp = duration * 0.16
    reach = 1.55 * leg_length * math.tan(SWING) / standing
    step = min(0.42, duration * 0.25, reach * duration * 0.59 / distance)
    # An unusually short leg or shot can require steps that are below frame resolution.
    step = max(min(least_step, duration * 0.25), step)
    moving = duration - step
    speed = distance / (moving - ramp)
    return _steps(distance, speed, moving, ramp, legs, step, standing)


def _steps(
    walked: float, speed: float, moving: float, ramp: float, legs: int, step_seconds: float,
    standing: float = STANDING_SHARE,
) -> Walk:
    swing = (1 - standing) * step_seconds
    ahead = standing * step_seconds / 2  # a foot lands where the body is mid-stand
    steps: list[tuple[_Step, ...]] = []
    for phase in _PHASES[legs]:
        taken: list[_Step] = []
        offset, number = 0.0, 0
        while offset < walked - 1e-6:
            lifts = step_seconds * (phase + number)
            lands = lifts + swing
            target = _travelled(lands + ahead, walked, speed, moving, ramp)
            taken.append(_Step(lifts, lands, offset, target))
            offset, number = target, number + 1
        steps.append(tuple(taken))
    return Walk(walked, speed, moving, ramp, tuple(steps))


__all__ = [
    "STANDING_SHARE",
    "STEP_SECONDS",
    "SWING",
    "SWING_LIMIT",
    "Walk",
    "antennae_among",
    "body_boxes",
    "crossing_boxes",
    "facing_of",
    "merge_boxes",
    "part_boxes",
    "plan_crossing",
    "plan_walk",
]
