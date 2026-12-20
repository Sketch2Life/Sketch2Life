"""A small BVH reader and the side-view angles of a mocap clip.

Only text is parsed (the clips are data, nothing in them is ever run). A clip gives the bones of
a person as directions in the plane the camera sees from the side: for each bone the angle, in
radians, that its direction makes with straight down (or straight up for the spine) towards the
way the person faces. ``auto_person`` lays those angles on the skeleton read off a drawing; the
lengths and the drawing stay the drawing's own.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Final

import numpy as np

_RESOURCES: Final = Path(__file__).resolve().parents[5] / "resources" / "third_party"
CLIPS: Final = {
    "walk": _RESOURCES / "cmu_mocap" / "02_01.bvh",
    "walk2": _RESOURCES / "cmu_mocap" / "16_15.bvh",
    "run": _RESOURCES / "cmu_mocap" / "16_55.bvh",
    "wave": _RESOURCES / "animated_drawings" / "bvh" / "wave_hello.bvh",
}
# The bones read off a clip: name -> (joint it starts at, joint it ends at, up). ``up`` bones hang
# upwards (spine, neck), the others downwards.
_BONES: Final = {
    "torso": ("Hips", "Neck", True),
    "head": ("Neck", "Head", True),
    "thigh_a": ("LeftUpLeg", "LeftLeg", False),
    "shin_a": ("LeftLeg", "LeftFoot", False),
    "thigh_b": ("RightUpLeg", "RightLeg", False),
    "shin_b": ("RightLeg", "RightFoot", False),
    "upper_a": ("LeftArm", "LeftForeArm", False),
    "fore_a": ("LeftForeArm", "LeftHand", False),
    "upper_b": ("RightArm", "RightForeArm", False),
    "fore_b": ("RightForeArm", "RightHand", False),
}
_MIN_CYCLE_SECONDS: Final = 0.45
# The greeting clip lifts its arm, waves it, and lowers it: the waving is this stretch of it,
# in seconds, and a beat of it lasts at least this long and at most this.
_WAVING: Final = (3.45, 4.75)
_BEAT_SECONDS: Final = (0.45, 1.25)
_MAX_CYCLE_SECONDS: Final = 1.8
_AXES: Final = {"X": 0, "Y": 1, "Z": 2}


class BvhError(ValueError):
    """The file is not a BVH clip this reader understands."""


@dataclass(frozen=True)
class _Joint:
    name: str
    parent: int
    offset: np.ndarray
    channels: tuple[str, ...]
    first: int  # the column of its first channel in a frame


@dataclass(frozen=True)
class Clip:
    """A clip as side-view angles, one row per frame.

    ``angle`` is the bone's angle from straight down (up for the spine) towards the front;
    ``elevation`` is how far an arm is lifted from hanging, whichever side it goes (a greeting
    lifts the arm sideways, which a side view shows as forward). ``cycle`` is the distance the
    body goes in one loop of a gait clip, in the clip's own units, and ``leg`` is how high the
    hips stand over the planted foot."""

    names: tuple[str, ...]
    angle: np.ndarray  # (frames, bones)
    elevation: np.ndarray  # (frames, arms) in order upper_a, fore_a, upper_b, fore_b
    rate: float  # frames a second
    cycle: float
    leg: float
    arm: str = "a"  # the arm a greeting clip waves: ``a`` (the left) or ``b``

    @property
    def frames(self) -> int:
        return int(self.angle.shape[0])

    @property
    def seconds(self) -> float:
        return self.frames / self.rate

    def at(self, phase: float) -> tuple[dict[str, float], dict[str, float]]:
        """The angles at ``phase`` (0 to 1 over the loop, wrapping), blended between frames."""

        position = (phase % 1.0) * self.frames
        low = int(math.floor(position)) % self.frames
        high = (low + 1) % self.frames
        share = position - math.floor(position)
        row = (1 - share) * self.angle[low] + share * self.angle[high]
        lifted = (1 - share) * self.elevation[low] + share * self.elevation[high]
        arms = ("upper_a", "fore_a", "upper_b", "fore_b")
        return (
            {name: float(row[index]) for index, name in enumerate(self.names)},
            {name: float(lifted[index]) for index, name in enumerate(arms)},
        )


def _turn(axis: str, degrees: np.ndarray) -> np.ndarray:
    """The rotation matrices (one per frame) about ``axis`` by ``degrees``."""

    radians = np.radians(degrees)
    c, s = np.cos(radians), np.sin(radians)
    one, zero = np.ones_like(c), np.zeros_like(c)
    if axis == "X":
        rows = [[one, zero, zero], [zero, c, -s], [zero, s, c]]
    elif axis == "Y":
        rows = [[c, zero, s], [zero, one, zero], [-s, zero, c]]
    else:
        rows = [[c, -s, zero], [s, c, zero], [zero, zero, one]]
    return np.stack([np.stack(row, -1) for row in rows], -2)


def parse(text: str) -> tuple[list[_Joint], np.ndarray, float]:
    """The joints, the frames (rows of channel values) and the frame time of a BVH text."""

    tokens = text.replace("{", " { ").replace("}", " } ").split()
    joints: list[_Joint] = []
    stack: list[int] = []
    column = 0
    at = 0
    pending: tuple[str, int] | None = None
    try:
        while at < len(tokens):
            word = tokens[at]
            if word in ("ROOT", "JOINT"):
                pending = (tokens[at + 1], stack[-1] if stack else -1)
                at += 2
            elif word == "End":  # an End Site: no channels, nothing to keep
                depth = 0
                at += 2
                while True:
                    depth += tokens[at] == "{"
                    depth -= tokens[at] == "}"
                    at += 1
                    if depth == 0:
                        break
            elif word == "OFFSET":
                offset = np.array([float(v) for v in tokens[at + 1:at + 4]])
                channels_at = at + 4
                if tokens[channels_at] != "CHANNELS":
                    raise BvhError("OFFSET without CHANNELS")
                count = int(tokens[channels_at + 1])
                names = tuple(tokens[channels_at + 2:channels_at + 2 + count])
                if pending is None:
                    raise BvhError("a joint with no name")
                joints.append(_Joint(pending[0], pending[1], offset, names, column))
                stack.append(len(joints) - 1)
                column += count
                at = channels_at + 2 + count
            elif word == "}":
                stack.pop()
                at += 1
            elif word == "MOTION":
                break
            else:
                at += 1
        frames = int(tokens[at + 2])
        frame_time = float(tokens[at + 5])
        values = np.array([float(v) for v in tokens[at + 6:at + 6 + frames * column]])
    except (IndexError, ValueError) as error:
        raise BvhError(str(error)) from error
    if not joints or values.size != frames * column or frame_time <= 0:
        raise BvhError("the motion does not match the skeleton")
    return joints, values.reshape(frames, column), frame_time


def _positions(joints: list[_Joint], data: np.ndarray) -> dict[str, np.ndarray]:
    """The world position of every joint in every frame, ``(frames, 3)`` each."""

    count = data.shape[0]
    rotations: list[np.ndarray] = []
    positions: dict[str, np.ndarray] = {}
    kept: list[np.ndarray] = []
    for joint in joints:
        turn = np.tile(np.eye(3), (count, 1, 1))
        shift = np.zeros((count, 3))
        for index, channel in enumerate(joint.channels):
            values = data[:, joint.first + index]
            axis = _AXES[channel[0]]
            if channel.endswith("position"):
                shift[:, axis] = values
            else:
                turn = turn @ _turn(channel[0], values)
        if joint.parent < 0:
            world = turn
            place = joint.offset[None, :] + shift
        else:
            world = rotations[joint.parent] @ turn
            place = kept[joint.parent] + (rotations[joint.parent] @ joint.offset[:, None])[..., 0]
            place = place + shift
        rotations.append(world)
        kept.append(place)
        positions[joint.name] = place
    return positions


def _unwrapped(values: np.ndarray) -> np.ndarray:
    result: np.ndarray = np.unwrap(values, axis=0)
    return result


def _loop(
    feature: np.ndarray, rate: float, shortest: float = _MIN_CYCLE_SECONDS,
    longest: float = _MAX_CYCLE_SECONDS,
) -> tuple[int, int]:
    """Where one cycle starts and how long it is, in frames: the stretch whose two ends are the
    same pose, so it can be played round and round."""

    low = max(2, int(shortest * rate))
    high = min(int(longest * rate), feature.shape[0] - 3)
    best = (math.inf, 0, low)
    for length in range(low, high + 1):
        starts = np.arange(0, feature.shape[0] - length, 2)
        if starts.size == 0:
            continue
        gap = np.linalg.norm(feature[starts] - feature[starts + length], axis=1)
        # A cycle that repeats the pose an earlier, shorter one already repeats is not preferred.
        index = int(gap.argmin())
        cost = float(gap[index]) + 0.0004 * length
        if cost < best[0]:
            best = (cost, int(starts[index]), length)
    return best[1], best[2]


def read(path: Path, *, loops: bool) -> Clip:
    """The clip at ``path``; ``loops`` cuts one gait cycle out of it (a walk or a run)."""

    joints, data, frame_time = parse(path.read_text(encoding="utf-8"))
    place = _positions(joints, data)
    needed = {joint for pair in _BONES.values() for joint in pair[:2]}
    needed |= {"LeftToeBase", "RightToeBase"}
    missing = sorted(name for name in needed if name not in place)
    if missing:
        raise BvhError(f"missing joints {missing}")
    up_axis = np.zeros(3)
    spine = (place["Neck"] - place["Hips"]).mean(0)
    up_axis[int(np.abs(spine).argmax())] = math.copysign(1.0, spine[int(np.abs(spine).argmax())])
    side = (place["LeftUpLeg"] - place["RightUpLeg"]).mean(0)
    side -= up_axis * float(side @ up_axis)
    front = np.cross(side / max(float(np.linalg.norm(side)), 1e-9), up_axis)
    travelled = (place["Hips"][-1] - place["Hips"][0])
    travelled -= up_axis * float(travelled @ up_axis)
    if loops and float(travelled @ front) < 0:
        front = -front  # a gait goes the way it faces
    columns: list[np.ndarray] = []
    for start, end, hangs_up in _BONES.values():
        vector = place[end] - place[start]
        ahead = vector @ front
        above = vector @ up_axis
        columns.append(np.arctan2(ahead, above if hangs_up else -above))
    angle = _unwrapped(np.stack(columns, 1))
    lifted: list[np.ndarray] = []
    for name in ("upper_a", "fore_a", "upper_b", "fore_b"):
        start, end, _ = _BONES[name]
        vector = place[end] - place[start]
        norm = np.maximum(np.linalg.norm(vector, axis=1), 1e-9)
        lifted.append(np.arccos(np.clip(-(vector @ up_axis) / norm, -1.0, 1.0)))
    elevation = np.stack(lifted, 1)
    rate = 1.0 / frame_time
    # How high the hips stand over the foot that is down: the length the gait is scaled by.
    ground = np.minimum(place["LeftToeBase"] @ up_axis, place["RightToeBase"] @ up_axis)
    height = float(np.median(place["Hips"] @ up_axis - ground))
    cycle = 0.0
    waving = "a"
    if loops:
        feature = angle[:, [2, 3, 4, 5, 6, 8]]
        first, length = _loop(feature, rate)
        last = first + length
        ramp = np.linspace(0.0, 1.0, length + 1)[:length, None]
        angle = angle[first:last] - ramp * (angle[last] - angle[first])
        elevation = elevation[first:last] - ramp * (elevation[last] - elevation[first])
        cycle = abs(float((place["Hips"][last] - place["Hips"][first]) @ front))
    else:  # the stretch of a greeting where the arm is up and waving, cut into one beat
        begin, stop = int(_WAVING[0] * rate), int(_WAVING[1] * rate)
        angle, elevation = angle[begin:stop], elevation[begin:stop]
        spread = elevation.max(0) - elevation.min(0)
        waving = "a" if spread[0] + spread[1] >= spread[2] + spread[3] else "b"
        pair = [0, 1] if waving == "a" else [2, 3]
        first, length = _loop(elevation[:, pair], rate, *_BEAT_SECONDS)
        last = first + length
        ramp = np.linspace(0.0, 1.0, length + 1)[:length, None]
        angle = angle[first:last] - ramp * (angle[last] - angle[first])
        elevation = elevation[first:last] - ramp * (elevation[last] - elevation[first])
    return Clip(tuple(_BONES), angle, elevation, rate, cycle, height, waving)


@lru_cache(maxsize=8)
def clip(kind: str) -> Clip | None:
    """The clip called ``kind`` (``walk``, ``run``, ``wave``), or ``None`` if it cannot be read:
    the caller then keeps its own code-made motion."""

    path = CLIPS.get(kind)
    if path is None or not path.is_file():
        return None
    try:
        return read(path, loops=kind != "wave")
    except (BvhError, OSError, KeyError, ValueError, np.linalg.LinAlgError):
        return None
