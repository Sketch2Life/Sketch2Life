"""A four-legged animal (the elephant first) posed from a skeleton read off its own silhouette
(``auto_rig``) and bent as-rigid-as-possible (``core.arap``, after Meta's AnimatedDrawings): the
drawing is laid on a mesh of small squares cut along its own silhouette (two parts the gap
between them keeps apart are never joined), points of the mesh are pinned to the bones, and every
other point is placed so that each little square keeps its shape as well as it can. Nothing is
cut out, so no seam shows and no piece is left behind.

All the motion is worked out here, from the distance walked and from what the words tell
(``told``), never from a drawn motion sheet: the feet step in diagonal pairs and stand still on
the ground while they carry the body (no sliding), the knees fold as a foot swings; the trunk
lifts as one smooth arc that keeps its length, from below the tusks, so the face and the tusks
stay as drawn; the near ear swings about its root; the tail sways.

Same surface as ``QuadrupedRig``: ``told``, ``skin.margin`` and ``frame(seconds, distance, calm)``.
"""

from __future__ import annotations

import math
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Final

import numpy as np
from PIL import Image, ImageDraw

from sketch2life.infrastructure.story_video.layers.core.arap import ARAP
from sketch2life.infrastructure.story_video.layers.families.quadruped.auto_rig import (
    Point,
    fit_quadruped,
)

_ROOM: Final = 0.4  # margin around the picture, of its height: a trunk lifted high needs it
_CELLS: Final = 1100  # about how many squares the mesh has (its fineness)
_SWING: Final = 0.3  # radians the legs swing to either side of straight down at the hips
_DUTY: Final = 0.62  # the share of a step cycle a foot stands on the ground
_STEP_UP: Final = 0.09  # how high a swinging foot is lifted, of its leg's length
_KNEE: Final = 0.6  # radians the lower leg folds back at most while it swings
# Where in its cycle each leg is (legs left to right: the two front, then the two hind): the
# diagonal pairs (0 with 3, 1 with 2) step nearly together, the hind one a little first.
_PHASES: Final = (0.1, 0.6, 0.5, 0.0)
_FULL_SPEED: Final = 0.12  # picture widths per second at which the gait is full
_TRUNK_JOINTS: Final = 6  # the trunk bends at this many places, from below the tusks to its tip
_LIFT: Final = 1.8  # radians the whole trunk curls in under, reaching to the mouth
# Lifted, its root piece points this far round from straight down (forward and a little up) and
# its end this far (straight up), whatever the curve it is drawn with; the pieces between fan out
# evenly, so it stands up in front of the face as one smooth arc.
_RAISED_ROOT: Final = math.radians(105)
_RAISED_END: Final = math.radians(180)
_WAVE_LIFT: Final = 1.0  # how far the trunk is up while it greets: all the way
_PIVOT: Final = 0.3  # where the trunk first bends, of the way from its root to its first third
_EAR_SWING: Final = 0.07  # radians the near ear swings back about its root, idle
_EAR_TOLD: Final = 0.55  # how far it swings when the words tell it to flap (about 35 degrees)
_EASE: Final = 0.35  # seconds a told movement takes to come on or go off: never a jump
_BIAS: Final = {"body": 2.4, "head": 1.6}  # a broad part claims more of the mesh
_FAR_LEGS: Final = (1, 3)  # drawn behind the body (the other two in front of it)

Affine = np.ndarray  # 3x3


def _smooth(x: float) -> float:
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


def _turn(angle: float, about: np.ndarray) -> Affine:
    c, s = math.cos(angle), math.sin(angle)
    out = np.eye(3)
    out[:2, :2] = [[c, -s], [s, c]]
    out[:2, 2] = about - out[:2, :2] @ about
    return out


def _shift(by: np.ndarray) -> Affine:
    out = np.eye(3)
    out[:2, 2] = by
    return out


def _apply(m: Affine, p: np.ndarray) -> np.ndarray:
    out: np.ndarray = m[:2, :2] @ p + m[:2, 2]
    return out


def _segment(points: np.ndarray, a: np.ndarray, b: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Each point's distance to the segment ``a``-``b`` and where along it it falls (0-1)."""

    ab = b - a
    t = np.clip(((points - a) @ ab) / max(float(ab @ ab), 1e-6), 0, 1)
    gap: np.ndarray = np.hypot(*(points - (a + t[:, None] * ab)).T)
    return gap, t


def _join(count: int, pairs: np.ndarray) -> np.ndarray:
    """The smallest member of each group that ``pairs`` (2 x M) join, for every one of ``count``."""

    label = np.arange(count)
    if not pairs.size:
        return label
    a, b = pairs
    while True:
        la, lb = label[a], label[b]
        if np.array_equal(la, lb):
            return label
        low = np.minimum(la, lb)
        # both ends and the groups they point to take the smaller (minimum.at: a point named
        # twice keeps the smallest, not the last written)
        for ends in (a, b, la, lb):
            np.minimum.at(label, ends, low)
        label = label[label]


@dataclass(frozen=True)
class _Mesh:
    vertices: np.ndarray  # [V, 2] rest places, in pixels
    triangles: np.ndarray  # [T, 3]
    quad: np.ndarray  # [T] the square each triangle halves
    centres: np.ndarray  # [Q, 2] the middle of each square's own ink
    pixel_quad: np.ndarray  # [H, W] the square each inked pixel is on (-1: none)
    allowed: np.ndarray  # [Q, K] the squares whose ink a square may show (-2: none)
    rank: np.ndarray  # [Q] 0 for a square's first part, 1 for a second part on the same square


def _grid_mesh(solid: np.ndarray, step: int) -> _Mesh:
    """Squares of ``step`` pixels over the inked pixels. A square holding two parts that do not
    touch inside it (two legs side by side) is two squares, and squares are joined at their
    corners only where their ink touches, so the mesh never bridges a gap of the drawing."""

    height, width = solid.shape
    columns = (width + step - 1) // step
    index = np.arange(height * width).reshape(height, width)
    cell = (np.arange(height) // step)[:, None] * columns + (np.arange(width) // step)[None, :]
    inner, across = [], []
    for dy, dx in ((0, 1), (1, 0), (1, 1), (1, -1)):
        here = (slice(0, height - dy), slice(max(0, -dx), width - max(0, dx)))
        there = (slice(dy, height), slice(max(0, dx), width - max(0, -dx)))
        both = solid[here] & solid[there]
        a, b = index[here][both], index[there][both]
        same = cell[here][both] == cell[there][both]
        inner.append(np.stack([a[same], b[same]]))
        across.append(np.stack([a[~same], b[~same]]))
    root = _join(height * width, np.concatenate(inner, 1))
    ys, xs = np.nonzero(solid)
    roots, quad_of = np.unique(root[ys * width + xs], return_inverse=True)
    pixel_quad = np.full((height, width), -1, np.int64)
    pixel_quad[ys, xs] = quad_of
    count = len(roots)
    weight = np.bincount(quad_of, minlength=count).astype(float)
    centres = np.stack([np.bincount(quad_of, xs + 0.5, count),
                        np.bincount(quad_of, ys + 0.5, count)], axis=1) / weight[:, None]
    flat = pixel_quad.ravel()
    links = np.concatenate(across, 1)
    pairs = np.unique(np.sort(np.stack([flat[links[0]], flat[links[1]]]), axis=0), axis=1)
    pairs = pairs[:, pairs[0] != pairs[1]]

    # The corners: four per square, the same corner of two touching squares made one.
    home = cell.ravel()[roots]
    order = np.lexsort((roots, home))
    rank = np.zeros(count, np.int64)
    sorted_home = home[order]
    starts = np.r_[0, np.flatnonzero(np.diff(sorted_home)) + 1]
    rank[order] = np.arange(count) - np.repeat(starts, np.diff(np.r_[starts, count]))
    row, col = home // columns, home % columns
    corner_rows = np.stack([row, row, row + 1, row + 1], axis=1)
    corner_cols = np.stack([col, col + 1, col + 1, col], axis=1)
    keys = corner_rows * (columns + 1) + corner_cols
    ka, kb = keys[pairs[0]], keys[pairs[1]]
    hit = np.nonzero(ka[:, :, None] == kb[:, None, :])
    same_corner = np.stack([4 * pairs[0][hit[0]] + hit[1], 4 * pairs[1][hit[0]] + hit[2]])
    corner = _join(4 * count, same_corner)
    ids, vertex_of = np.unique(corner, return_inverse=True)
    first = keys.ravel()[ids]
    vertices = np.stack([(first % (columns + 1)) * step, (first // (columns + 1)) * step],
                        axis=1).astype(float)
    v = vertex_of.reshape(count, 4)
    triangles = np.concatenate([v[:, [0, 1, 2]], v[:, [0, 2, 3]]])
    quad = np.concatenate([np.arange(count), np.arange(count)])

    neighbours: list[list[int]] = [[q] for q in range(count)]
    for qa, qb in pairs.T.tolist():
        neighbours[qa].append(qb)
        neighbours[qb].append(qa)
    widest = max(len(n) for n in neighbours)
    allowed = np.full((count, widest), -2, np.int64)
    for q, near in enumerate(neighbours):
        allowed[q, :len(near)] = near
    return _Mesh(vertices, triangles, quad, centres, pixel_quad, allowed, rank)


@dataclass(frozen=True)
class _Skin:
    margin: int


class AutoQuadrupedRig:
    def __init__(self, picture: Image.Image, joints: dict[str, list[Point]]) -> None:
        self.picture = picture.convert("RGBA")
        width, height = self.picture.size
        self.size = (width, height)
        self.skin = _Skin(margin=int(math.ceil(_ROOM * height)))
        self.told: dict[str, float] = {}
        self._eased: dict[str, float] = {}  # the told movements, eased in time
        self._speeds: dict[str, float] = {}
        self._eased_at: float | None = None
        self._last: tuple[float, float] | None = None
        self._walk = 0.0

        rgba = np.asarray(self.picture)
        solid = rgba[..., 3] > 8
        step = max(6, int(round(math.sqrt(max(int(solid.sum()), 1) / _CELLS))))
        self._step = step
        mesh = _grid_mesh(solid, step)
        self._mesh = mesh
        self._rest = mesh.vertices
        alpha = rgba[..., 3:4].astype(np.float32) / 255.0
        self._texture = np.concatenate([rgba[..., :3] * alpha, alpha * 255.0], axis=2).astype(
            np.float32)
        self._read_skeleton(joints)
        self._pin_all(mesh)
        self._layer_all(mesh)

    # -- skeleton -----------------------------------------------------------------------------
    def _read_skeleton(self, joints: dict[str, list[Point]]) -> None:
        width = self.size[0]

        def pts(name: str) -> list[np.ndarray]:
            return [np.array(p, float) for p in joints[name]]

        self._spine = pts("spine")
        self._legs = [pts(f"leg{i}") for i in range(4)]  # hip, knee, ankle, toe
        self._tail = pts("tail")
        trunk = pts("trunk")
        pivot = trunk[0] + _PIVOT * (trunk[1] - trunk[0])
        line = [pivot, trunk[1], trunk[2], trunk[3]]
        lengths = [float(np.hypot(*(b - a))) for a, b in zip(line, line[1:], strict=False)]
        along = np.linspace(0, sum(lengths), _TRUNK_JOINTS + 1)
        places = []
        for d in along:
            for k, piece in enumerate(lengths):
                if d <= piece + 1e-6 or k == len(lengths) - 1:
                    places.append(line[k] + (line[k + 1] - line[k]) * min(d / max(piece, 1e-6), 1))
                    break
                d -= piece
        self._trunk = places  # from below the tusks to the tip, evenly spaced
        self._trunk_root = trunk[0]
        # How far round each joint is turned when the trunk is lifted: the pieces end up fanned
        # evenly from the root's own direction to the raised end's, so the trunk rises as one
        # smooth arc and its end points up, whichever way the drawn trunk curls.
        forward = 1.0 if trunk[0][0] < float(np.mean([p[0] for p in self._spine])) else -1.0
        pieces = zip(places, places[1:], strict=False)
        drawn = np.unwrap([math.atan2(*(b - a)[::-1]) for a, b in pieces])
        drawn += 2 * math.pi * round((math.pi / 2 - drawn[0]) / (2 * math.pi))
        root = math.pi / 2 + forward * _RAISED_ROOT
        end = math.pi / 2 + forward * _RAISED_END
        aimed = root + (end - root) * np.arange(_TRUNK_JOINTS) / (_TRUNK_JOINTS - 1)
        self._raised_turns = aimed - drawn
        ear = pts("ear")
        edges = joints.get("ear_edges") or [(ear[1][0] - 0.05 * width, ear[1][1]),
                                            (ear[1][0] + 0.05 * width, ear[1][1])]
        back = float(edges[1][0])
        front = float(ear[1][0] - 0.6 * (back - ear[1][0]))
        top, bottom = float(ear[0][1]), float(ear[2][1])
        self._ear_box = (front, top, back, bottom)
        self._ear_root = np.array([front + 0.2 * (back - front), top + 0.25 * (bottom - top)])
        self._neck = self._spine[0]
        self._head_tip = np.array([trunk[0][0] + 0.06 * width, trunk[0][1]])
        self._leg_length = [max(float(np.hypot(*(leg[3] - leg[0]))), 1.0) for leg in self._legs]
        self._reach = float(np.mean(self._leg_length)) * math.sin(_SWING)
        # One step cycle: the ground goes by under a standing foot as fast as the foot goes back.
        self._cycle = 2 * self._reach / _DUTY
        self._floor = float(max(leg[3][1] for leg in self._legs))

    def _nearest_part(self, points: np.ndarray) -> list[str]:
        """Which part each point belongs to: the bone nearest it (broad parts weigh more)."""

        bones: dict[str, tuple[np.ndarray, np.ndarray]] = {
            "body": (self._spine[0], self._spine[2]),
            "head": (self._neck, self._head_tip),
        }
        for i, (hip, knee, _ankle, toe) in enumerate(self._legs):
            bones[f"u{i}"] = (hip, knee)
            bones[f"l{i}"] = (knee, toe)
        for k, (a, b) in enumerate(zip(self._trunk, self._trunk[1:], strict=False)):
            bones[f"t{k}"] = (a, b)
        for k, (a, b) in enumerate(zip(self._tail, self._tail[1:], strict=False)):
            bones[f"tl{k}"] = (a, b)
        names = list(bones)
        gaps = np.stack([_segment(points, *bones[n])[0] * _BIAS.get(n, 1.0) for n in names])
        part = [names[i] for i in gaps.argmin(0)]
        # Above where the trunk first bends it is the face (the tusks, the mouth): the head's.
        pivot_y = self._trunk[0][1]
        return ["head" if p.startswith("t") and not p.startswith("tl") and y < pivot_y else p
                for p, y in zip(part, points[:, 1], strict=True)]

    # -- pins ---------------------------------------------------------------------------------
    def _pin_all(self, mesh: _Mesh) -> None:
        rest = self._rest
        step = self._step
        near = 0.62 * step
        pins: dict[int, str] = {}

        def pin(where: Iterable[int], key: str) -> None:
            for v in where:
                pins.setdefault(int(v), key)

        for i, (hip, knee, ankle, toe) in enumerate(self._legs):
            gap, t = _segment(rest, ankle, toe)
            pin(np.flatnonzero(gap < near), f"f{i}")
            gap, t = _segment(rest, knee, ankle)
            pin(np.flatnonzero((gap < near) & (t > 0.3)), f"l{i}")
            gap, t = _segment(rest, hip, knee)
            pin(np.flatnonzero((gap < near) & (t > 0.35) & (t < 0.8)), f"u{i}")
        for k, place in enumerate(self._trunk[1:], start=1):
            gap = np.hypot(*(rest - place).T)
            pin(np.flatnonzero(gap < 0.8 * step), f"t{k}")
        for k, (a, b) in enumerate(zip(self._tail[1:], self._tail[2:], strict=False), start=1):
            gap, _t = _segment(rest, a, b)
            pin(np.flatnonzero(gap < near), f"tl{k}")
        # The near ear: its lower, back part swings about its root on the head.
        front, top, back, bottom = self._ear_box
        centre = np.array([(front + back) / 2, (top + bottom) / 2])
        radii = np.array([(back - front) / 2, (bottom - top) / 2])
        inside = np.hypot(*((rest - centre) / radii).T)
        root_gap = np.hypot(*(rest - self._ear_root).T)
        pin(np.flatnonzero((inside < 0.72) & (rest[:, 1] > self._ear_root[1] + step)
                           & (root_gap > 2.5 * step)), "ear")
        # The body and the head keep their shape: their inner points, away from the joints.
        part = self._nearest_part(rest)
        free_near = [self._trunk[0], self._tail[0], *[leg[0] for leg in self._legs]]
        clear = np.min([np.hypot(*(rest - p).T) for p in free_near], axis=0)
        for v, name in enumerate(part):
            if name not in ("body", "head") or v in pins:
                continue
            if inside[v] < 1.15 and root_gap[v] > step:
                continue  # round the ear, free to give way to its swing
            if clear[v] < 1.6 * step:
                continue
            if name == "head" and abs(rest[v, 1] - self._trunk[0][1]) < 1.2 * step:
                continue
            pins[v] = name
        # A crumb of the mesh no pin reaches goes with the part it is nearest.
        islands = _join(len(rest), np.concatenate(
            [mesh.triangles[:, [0, 1]].T, mesh.triangles[:, [1, 2]].T], 1))
        held = {int(islands[v]) for v in pins}
        for v in range(len(rest)):
            if int(islands[v]) not in held:
                pins[v] = part[v] if part[v] in ("body", "head") else "body"
        self._pin_vertex = np.array(list(pins), np.int64)
        self._pin_key = list(pins.values())
        self._arap = ARAP(rest, mesh.triangles, [([v], [1.0]) for v in self._pin_vertex])

    def _layer_all(self, mesh: _Mesh) -> None:
        """Each triangle's layer: the far legs, the body, the near legs, the trunk (in front)."""

        part = self._nearest_part(mesh.centres)
        layer = []
        for name in part:
            if name[0] in "ul" and name[1:].isdigit():
                layer.append(0 if int(name[1:]) in _FAR_LEGS else 2)
            elif name.startswith("t") and not name.startswith("tl"):
                layer.append(3)
            else:
                layer.append(1)
        self._layers = np.array(layer, np.int64)[mesh.quad]
        # Two parts on one square cover the same place at rest: each is drawn in its own pass.
        passes = [np.flatnonzero((self._layers == layer) & (mesh.rank[mesh.quad] == rank))
                  for layer in range(4) for rank in range(int(mesh.rank.max()) + 1)]
        # Within a pass the triangle drawn last is the one seen. A square only partly its own
        # ink (an edge of the drawing, or a part that shares its square with another) is empty
        # elsewhere: drawn over a neighbour a moving limb has brought there, it would cut a hole
        # in it. So the fuller a square is, the later it is drawn.
        owned = np.bincount(mesh.pixel_quad[mesh.pixel_quad >= 0], minlength=len(mesh.centres))
        self._passes = [chosen[np.argsort(owned[mesh.quad[chosen]], kind="stable")]
                        for chosen in passes]

    # -- pose ---------------------------------------------------------------------------------
    def _gait(self, travel: float, walk: float) -> list[tuple[float, float, float]]:
        """Each leg's hip turn, knee fold and foot lift for a walk ``travel`` pixels along. A
        standing foot moves back under the hip exactly as fast as the ground goes by, so it does
        not slide; then it swings forward, lifted, the knee folded, to its next step."""

        out = []
        for index, offset in enumerate(_PHASES):
            p = (travel / self._cycle + offset) % 1.0
            length = self._leg_length[index]
            if p < _DUTY:  # on the ground: the foot goes from in front of the hip to behind it
                x = self._reach * (1 - 2 * p / _DUTY)
                lift = 0.0
            else:  # in the air: forward again, eased, lifted in the middle
                q = (p - _DUTY) / (1 - _DUTY)
                x = self._reach * (-1 + 2 * _smooth(q))
                lift = math.sin(math.pi * q)
            hip = walk * math.asin(max(-0.95, min(0.95, x / length)))
            out.append((hip, -_KNEE * walk * lift, _STEP_UP * length * walk * lift))
        return out

    def _ease(self, seconds: float) -> dict[str, float]:
        """The told movements, each followed by a critically damped spring, so a lift or a flap
        starts slowly, speeds up and settles: never a jump between two frames."""

        if self._eased_at is None or seconds < self._eased_at - 1e-6:  # a new scene
            self._eased = {name: value for name, value in self.told.items()}
            self._speeds = {}
        else:
            rate = 2.0 / _EASE
            left = seconds - self._eased_at
            while left > 1e-9:
                dt = min(left, 1 / 120)
                left -= dt
                for name in set(self.told) | set(self._eased):
                    goal = self.told.get(name, 0.0)
                    value = self._eased.get(name, 0.0)
                    speed = self._speeds.get(name, 0.0)
                    speed += (rate * rate * (goal - value) - 2 * rate * speed) * dt
                    self._eased[name] = value + speed * dt
                    self._speeds[name] = speed
        self._eased_at = seconds
        return {name: min(max(value, 0.0), 1.0) for name, value in self._eased.items()}

    def _poses(self, seconds: float, travel: float, walk: float) -> dict[str, Affine]:
        told = self._ease(seconds)
        phase = 2 * math.pi * travel / self._cycle
        height = self.size[1]
        bob = 0.006 * height * walk * math.cos(2 * phase)
        body = _shift(np.array([0.0, bob]))
        reach = max(told.get("drink", 0.0), told.get("nod", 0.0), told.get("graze", 0.0))
        nod = 0.02 * math.sin(phase) * walk + 0.06 * reach
        head = body @ _turn(nod, self._neck)
        poses: dict[str, Affine] = {"body": body, "head": head}

        for i, ((hip_turn, knee_turn, lift), (hip, knee, _ankle, toe)) in enumerate(
                zip(self._gait(travel, walk), self._legs, strict=True)):
            upper = body @ _turn(hip_turn, hip)
            lower = upper @ _turn(knee_turn, knee)
            poses[f"u{i}"], poses[f"l{i}"] = upper, lower
            # The foot stays flat; standing, it is on the ground, swinging, lifted off it.
            to = _apply(lower, toe)
            foot = _shift(np.array([to[0] - toe[0], self._floor - lift - toe[1]]))
            poses[f"f{i}"] = foot @ _turn(0.5 * (hip_turn + knee_turn) * min(lift, 1.0), toe)

        # The trunk: one chain of equal pieces from below the tusks, each joint turning a share
        # of the lift, so it rises as one smooth arc and keeps its length.
        # Greeting, it raises the trunk half way and waves its end to and fro.
        wave = told.get("wave", 0.0)
        lift = max(told.get("trunk", 0.0), told.get("call", 0.0), _WAVE_LIFT * wave)
        curl = lift * (0.5 + 0.5 * math.sin(2 * math.pi * seconds / 1.6))
        # Hanging, it swings slowly from side to side with the steps and on its own.
        sway = ((0.14 * math.sin(phase * 0.5) * walk + 0.1 * math.sin(seconds * 1.3))
                * (1 - min(lift, 1.0)) + 0.06 * wave * math.sin(2 * math.pi * seconds * 1.1))
        shares = np.linspace(1.1, 0.9, _TRUNK_JOINTS)  # near even: one smooth arc
        shares = shares / shares.sum()
        # Lifted (to call, to greet, to hold a thing up) it swings forward and up in front of
        # the tusks, its end pointing up; reaching down to drink it curls a little more.
        raised = lift * self._raised_turns
        turns = [float(up) + _LIFT * 0.6 * reach * share
                 for share, up in zip(shares, np.diff(raised, prepend=0.0), strict=True)]
        turns = [turn + sway + 0.08 * curl * k / _TRUNK_JOINTS for k, turn in enumerate(turns)]
        place = _apply(head, self._trunk[0])
        angle = nod
        poses["t0"] = head
        for k in range(_TRUNK_JOINTS):
            angle += turns[k]
            a, b = self._trunk[k], self._trunk[k + 1]
            place = place + _apply(_turn(angle, np.zeros(2)), b - a)
            # at a joint the trunk points halfway between the pieces on either side
            facing = angle + turns[k + 1] / 2 if k + 1 < _TRUNK_JOINTS else angle
            poses[f"t{k + 1}"] = _shift(place) @ _turn(facing, np.zeros(2)) @ _shift(-b)

        # The near ear swings back about its root (and comes back): wide when told to flap.
        ears = min(1.0, max(told.get("ears", 0.0), told.get("flap", 0.0), wave))
        swing = _EAR_SWING * (1 + 0.6 * walk) + _EAR_TOLD * ears
        beat = 0.5 - 0.5 * math.cos(2 * math.pi * seconds * (0.7 + 0.6 * ears))
        poses["ear"] = head @ _turn(-swing * beat, self._ear_root)

        tail = body
        for k, (a, wave) in enumerate(zip(self._tail[:3], (0.22, 0.3, 0.34), strict=True)):
            angle_k = (wave * math.sin(phase + 1 + 0.8 * k) * walk
                       + 0.7 * wave * math.sin(seconds * 2.2 + 0.7 * k))
            tail = tail @ _turn(angle_k, a)
            poses[f"tl{k + 1}"] = tail
        return poses

    def frame(self, seconds: float, distance: float, calm: float = 1.0) -> Image.Image:
        width, _height = self.size
        if self._last is not None and seconds > self._last[0] + 1e-6:
            speed = abs(distance - self._last[1]) / (seconds - self._last[0]) / width
            target = _smooth(speed / _FULL_SPEED)
            self._walk += (target - self._walk) * 0.5
        self._last = (seconds, distance)
        walk = min(max(self._walk, 0.0), 1.0) * min(max(calm, 0.0), 1.0)
        return self.posed(seconds, abs(distance), walk)

    def posed(self, seconds: float, travel: float, walk: float) -> Image.Image:
        """The drawing at ``seconds``, ``travel`` pixels into its walk, ``walk`` (0-1) of a full
        gait."""

        poses = self._poses(seconds, travel, walk)
        rest = self._rest[self._pin_vertex]
        targets = np.empty_like(rest)
        for key in set(self._pin_key):
            rows = [i for i, k in enumerate(self._pin_key) if k == key]
            m = poses[key]
            targets[rows] = rest[rows] @ m[:2, :2].T + m[:2, 2]
        return self._draw(self._arap.solve(targets))

    # -- drawing ------------------------------------------------------------------------------
    def _draw(self, placed: np.ndarray) -> Image.Image:
        """Each triangle filled with the ink of the square it came from, layer over layer."""

        width, height = self.size
        margin = self.skin.margin
        size = (width + 2 * margin, height + 2 * margin)
        tri = self._mesh.triangles
        at = placed[tri] + margin  # [T, 3, 2] where each corner went, on the canvas
        was = self._rest[tri]
        new_edges = np.stack([at[:, 1] - at[:, 0], at[:, 2] - at[:, 0]], axis=2)  # [T, 2, 2]
        old_edges = np.stack([was[:, 1] - was[:, 0], was[:, 2] - was[:, 0]], axis=2)
        det = new_edges[:, 0, 0] * new_edges[:, 1, 1] - new_edges[:, 0, 1] * new_edges[:, 1, 0]
        good = np.abs(det) > 1e-6
        inverse = np.zeros_like(new_edges)
        inverse[good, 0, 0] = new_edges[good, 1, 1] / det[good]
        inverse[good, 0, 1] = -new_edges[good, 0, 1] / det[good]
        inverse[good, 1, 0] = -new_edges[good, 1, 0] / det[good]
        inverse[good, 1, 1] = new_edges[good, 0, 0] / det[good]
        back = old_edges @ inverse  # canvas offset -> picture offset, per triangle
        x0 = max(0, int(np.floor(at[..., 0].min())) - 2)
        y0 = max(0, int(np.floor(at[..., 1].min())) - 2)
        x1 = min(size[0], int(np.ceil(at[..., 0].max())) + 3)
        y1 = min(size[1], int(np.ceil(at[..., 1].max())) + 3)
        canvas = np.zeros((max(y1 - y0, 1), max(x1 - x0, 1), 4), np.float32)
        for chosen in self._passes:
            if not len(chosen):
                continue
            ids = Image.new("I", canvas.shape[1::-1], 0)
            pen = ImageDraw.Draw(ids)
            for t in chosen.tolist():
                corners = [(float(x - x0), float(y - y0)) for x, y in at[t]]
                pen.polygon(corners, fill=t + 1, outline=t + 1)
            found = np.asarray(ids, np.int64)
            ys, xs = np.nonzero(found)
            if not len(ys):
                continue
            hit = found[ys, xs] - 1
            offset = np.stack([xs + x0 + 0.5, ys + y0 + 0.5], axis=1) - at[hit, 0]
            source = was[hit, 0] + np.einsum("nij,nj->ni", back[hit], offset)
            ink = self._sample(source, self._mesh.quad[hit])
            seen = ink[:, 3:4] / 255.0
            canvas[ys, xs] = ink + canvas[ys, xs] * (1 - seen)
        cover = canvas[..., 3:4] / 255.0
        rgb = np.where(cover > 1e-4, canvas[..., :3] / np.maximum(cover, 1e-4), 0.0)
        out = np.concatenate([rgb, canvas[..., 3:4]], axis=2)
        picture = Image.new("RGBA", size)
        picture.paste(Image.fromarray(np.clip(np.rint(out), 0, 255).astype(np.uint8), "RGBA"),
                      (x0, y0))
        return picture

    def _sample(self, source: np.ndarray, quad: np.ndarray) -> np.ndarray:
        """The picture's ink at ``source`` (premultiplied, bilinear), only from the square
        ``quad`` and the squares it touches: never from a part across a gap."""

        height, width = self.size[1], self.size[0]
        u, v = source[:, 0] - 0.5, source[:, 1] - 0.5
        left, top = np.floor(u).astype(np.int64), np.floor(v).astype(np.int64)
        fx, fy = (u - left)[:, None], (v - top)[:, None]
        allowed = self._mesh.allowed[quad]
        out = np.zeros((len(source), 4), np.float32)
        for dy, dx, w in ((0, 0, (1 - fx) * (1 - fy)), (0, 1, fx * (1 - fy)),
                          (1, 0, (1 - fx) * fy), (1, 1, fx * fy)):
            y, x = top + dy, left + dx
            inside = (y >= 0) & (y < height) & (x >= 0) & (x < width)
            yc, xc = np.clip(y, 0, height - 1), np.clip(x, 0, width - 1)
            owner = self._mesh.pixel_quad[yc, xc]
            mine = inside & (owner >= 0) & (allowed == owner[:, None]).any(axis=1)
            out += self._texture[yc, xc] * (w * mine[:, None]).astype(np.float32)
        return out


def build(picture: Image.Image) -> AutoQuadrupedRig | None:
    """The skeleton read off ``picture``'s own silhouette, or ``None`` (then the old motion)."""

    joints = fit_quadruped(picture)
    if joints is None:
        return None
    return AutoQuadrupedRig(picture, joints)
