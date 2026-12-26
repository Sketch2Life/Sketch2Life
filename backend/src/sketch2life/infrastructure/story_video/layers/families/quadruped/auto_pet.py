"""A dog or a cat posed from a skeleton read off its own silhouette and bent as-rigid-as-possible,
like the elephant (``auto_quadruped``): the same mesh, the same diagonal steps on flat feet that
do not slide, but a pet's own parts: a head that nods, sniffs at the ground and lifts to bark or
to mew, and a tail, found along its own length however it curls, that sways and wags.

Nothing here is tuned to one board: the legs come from the silhouette under the belly, the head
from the side the upper mass leans to, the tail from the thin part behind the rump, followed
from its root to its tip through the ink itself.
"""

from __future__ import annotations

import math
from collections.abc import Iterable
from typing import Final

import numpy as np
from PIL import Image

from sketch2life.infrastructure.story_video.layers.core.arap import ARAP
from sketch2life.infrastructure.story_video.layers.families.quadruped.auto_quadruped import (
    _DUTY,
    _FAR_LEGS,
    _SWING,
    Affine,
    AutoQuadrupedRig,
    _apply,
    _join,
    _Mesh,
    _segment,
    _shift,
    _turn,
)
from sketch2life.infrastructure.story_video.layers.families.quadruped.auto_rig import (
    Point,
    find_legs,
)

_ALPHA: Final = 40  # alpha above which a pixel is part of the animal
_TAIL_LINKS: Final = 4  # the tail bends at this many places, from its root to its tip
_SNIFF: Final = 0.32  # radians the head dips to the ground to sniff, to eat, to drink
_NOSE_IN: Final = 0.12  # from the front of the muzzle to the middle of the head: the nose
_NOSE_DOWN: Final = 1.0  # radians the head goes down when the nose is put to the ground
_CALL: Final = 0.2  # radians the head lifts to bark or to mew
_LOOK: Final = 0.1  # radians it lifts to look up or to listen
_WAG: Final = 0.42  # radians each tail joint swings, at most, when the words tell it to wag
_WAG_HZ: Final = 3.2
_FLAT: Final = 0.85  # how much of the leg's turn the foot gives back, to stay flat on the ground
_IDLE_TAIL: Final = 0.1  # radians it sways on its own


def _geodesic(region: np.ndarray, seeds: np.ndarray) -> np.ndarray:
    """Steps from ``seeds`` to every pixel of ``region``, through the region only (-1: never)."""

    far = np.full(region.shape, -1, np.int64)
    front = seeds & region
    far[front] = 0
    step = 0
    while front.any():
        step += 1
        grown = front.copy()
        grown[1:] |= front[:-1]
        grown[:-1] |= front[1:]
        grown[:, 1:] |= front[:, :-1]
        grown[:, :-1] |= front[:, 1:]
        front = grown & region & (far < 0)
        far[front] = step
    return far


def _grown(mask: np.ndarray, times: int, *, shrink: bool = False) -> np.ndarray:
    """``mask`` grown (or shrunk) by ``times`` pixels, square by square."""

    out = mask.copy()
    for _ in range(times):
        edge = np.pad(out, 1, constant_values=False)
        parts = [edge[1 + dy:edge.shape[0] - 1 + dy, 1 + dx:edge.shape[1] - 1 + dx]
                 for dy in (-1, 0, 1) for dx in (-1, 0, 1)]
        out = np.logical_and.reduce(parts) if shrink else np.logical_or.reduce(parts)
    return out


def fit_pet(picture: Image.Image) -> dict[str, list[Point]] | None:
    """Joints, in pixels of ``picture``: ``leg0..leg3`` (hip, knee, ankle, toe; left to right),
    ``spine`` (shoulder, middle, rump), ``head`` (neck, middle, tip of the muzzle), ``tail`` (root
    to tip, ``_TAIL_LINKS + 1`` points; empty when it has none to speak of) and ``facing`` (one
    point: -1 or 1, the side its head is on)."""

    mask = np.asarray(picture.convert("RGBA").getchannel("A")) > _ALPHA
    if not mask.any():
        return None
    top = int(np.flatnonzero(mask.any(axis=1))[0])
    found = find_legs(mask, (0.05, 0.95))
    if found is None:
        return None
    joints, belly = found
    legs = [joints[f"leg{i}"] for i in range(4)]
    outer_left, outer_right = legs[0][0][0], legs[3][0][0]
    # The head is on the side more of the upper body hangs out over the legs (a tail is thin).
    upper = mask[:belly]
    beyond_left = int(upper[:, :max(int(outer_left), 0)].sum())
    beyond_right = int(upper[:, int(outer_right) + 1:].sum())
    forward = -1.0 if beyond_left >= beyond_right else 1.0
    front = legs[:2] if forward < 0 else legs[2:]
    back = legs[2:] if forward < 0 else legs[:2]
    shoulder_x = float(np.mean([leg[0][0] for leg in front]))
    rump_x = float(np.mean([leg[0][0] for leg in back]))
    middle_x = (shoulder_x + rump_x) / 2
    column = np.flatnonzero(mask[:, int(round(middle_x))])
    back_top = float(column[0]) if len(column) else float(top)
    spine_y = back_top + 0.45 * (belly - back_top)
    joints["spine"] = [(shoulder_x, spine_y), (middle_x, spine_y), (rump_x, spine_y)]

    # The head: what rises above the back in front of the shoulder.
    xs_all = np.arange(mask.shape[1])[None, :]
    ys_all = np.arange(mask.shape[0])[:, None]
    ahead = (xs_all - shoulder_x) * forward > 0
    head = mask & ahead & (ys_all < back_top + 0.25 * (belly - back_top))
    hy, hx = np.nonzero(head)
    if len(hy) < 50:
        return None
    centre = (float(hx.mean()), float(hy.mean()))
    reach = (hx - shoulder_x) * forward
    tip_at = int(np.argmax(reach))
    neck = (shoulder_x, back_top + 0.2 * (belly - back_top))
    joints["head"] = [neck, centre, (float(hx[tip_at]), float(hy[tip_at]))]

    # The tail: the thin ink behind the shoulder above the belly that is left when the thick
    # body is taken away (opened: eroded, then grown back), followed from where it leaves the
    # body to its tip, however it curls.
    radius = max(2, round(0.2 * (belly - back_top)))
    body = _grown(_grown(mask, radius, shrink=True), radius + 1)
    behind = mask & ~body & ((xs_all - shoulder_x) * forward < 0) & (ys_all < belly)
    seeds = behind & _grown(body, 2)
    far = _geodesic(behind, seeds)
    joints["tail"] = []
    length = int(far.max())
    if length > 0.1 * abs(rump_x - shoulder_x):
        tip = np.unravel_index(int(np.argmax(far)), far.shape)
        tip_seed = np.zeros_like(behind)
        tip_seed[tip] = True
        own = _geodesic(behind, tip_seed) >= 0  # the tail itself, not a speck beside it
        ty, tx = np.nonzero(own & (far >= 0))
        steps = far[ty, tx]
        chain: list[Point] = []
        for k in range(_TAIL_LINKS + 1):
            at = length * k / _TAIL_LINKS
            band = np.abs(steps - at) <= max(2, length // 25)
            if not band.any():
                break
            chain.append((float(tx[band].mean()), float(ty[band].mean())))
        if len(chain) == _TAIL_LINKS + 1:
            joints["tail"] = chain
    joints["facing"] = [(forward, 0.0)]
    return joints


class AutoPetRig(AutoQuadrupedRig):
    """A dog or a cat: the elephant's mesh, steps and drawing, a pet's head and tail."""

    def _read_skeleton(self, joints: dict[str, list[Point]]) -> None:
        def pts(name: str) -> list[np.ndarray]:
            return [np.array(p, float) for p in joints[name]]

        self._forward = float(joints["facing"][0][0])
        self._spine = pts("spine")
        self._legs = [pts(f"leg{i}") for i in range(4)]
        self._tail = pts("tail")
        neck, centre, tip = pts("head")
        self._neck = neck
        self._head_centre = centre
        self._head_tip = tip
        self._leg_length = [max(float(np.hypot(*(leg[3] - leg[0]))), 1.0) for leg in self._legs]
        self._reach = float(np.mean(self._leg_length)) * math.sin(_SWING)
        self._cycle = 2 * self._reach / _DUTY
        self._floor = float(max(leg[3][1] for leg in self._legs))
        self._head_now: Affine = _shift(np.array([0.0, 0.0]))
        # Where its nose is now, as shares of its box when it faces left (``None``: not posed yet).
        self.nose_spot: tuple[float, float] | None = None

    def posed(self, seconds: float, travel: float, walk: float) -> Image.Image:
        image = super().posed(seconds, travel, walk)
        box = image.getchannel("A").getbbox()
        if box is not None:
            # A little inside the front of the muzzle, so a mark there is on the nose itself.
            inside = self._head_tip + _NOSE_IN * (self._head_centre - self._head_tip)
            nose = _apply(self._head_now, inside) + self.skin.margin
            across = float(nose[0] - box[0]) / (box[2] - box[0])
            self.nose_spot = (
                across if self._forward < 0 else 1.0 - across,
                float(nose[1] - box[1]) / (box[3] - box[1]),
            )
        return image

    def _bones(self) -> dict[str, tuple[np.ndarray, np.ndarray]]:
        bones: dict[str, tuple[np.ndarray, np.ndarray]] = {
            "body": (self._spine[0], self._spine[2]),
            "head": (self._neck, self._head_tip),
            "head ": (self._head_centre, self._head_tip),
        }
        for i, (hip, knee, _ankle, toe) in enumerate(self._legs):
            bones[f"u{i}"] = (hip, knee)
            bones[f"l{i}"] = (knee, toe)
        for k, (a, b) in enumerate(zip(self._tail, self._tail[1:], strict=False)):
            bones[f"tl{k}"] = (a, b)
        return bones

    def _nearest_part(self, points: np.ndarray) -> list[str]:
        bones = self._bones()
        names = list(bones)
        weight = {"body": 2.2, "head": 1.4, "head ": 1.4}
        gaps = np.stack([_segment(points, *bones[n])[0] * weight.get(n, 1.0) for n in names])
        part = [names[i].strip() for i in gaps.argmin(0)]
        # In front of the neck it is all head (the muzzle, the ears, the chin).
        ahead = (points[:, 0] - self._neck[0]) * self._forward > 0
        above = points[:, 1] < self._spine[0][1]
        return ["head" if a and up and not p.startswith(("u", "l")) else p
                for p, a, up in zip(part, ahead, above, strict=True)]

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
        tail_width = 1.2 * step
        for k, (a, b) in enumerate(zip(self._tail, self._tail[1:], strict=False)):
            gap, t = _segment(rest, a, b)
            pin(np.flatnonzero((gap < tail_width) & (t > 0.25)), f"tl{k}")
        part = self._nearest_part(rest)
        free_near = [self._neck, *[leg[0] for leg in self._legs]]
        if len(self._tail):
            free_near.append(self._tail[0])
        clear = np.min([np.hypot(*(rest - p).T) for p in free_near], axis=0)
        for v, name in enumerate(part):
            if name not in ("body", "head") or v in pins or clear[v] < 1.6 * step:
                continue
            if np.hypot(*(rest[v] - self._neck)) < 3.0 * step:
                continue  # the neck bends softly between the head and the body
            if name == "head" and (rest[v, 0] - self._neck[0]) * self._forward < 2.0 * step:
                continue  # what of the head lies over the back (an ear) follows it softly
            pins[v] = name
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
        """Each triangle's layer: the tail and the far legs behind, the body, the near legs."""

        part = self._nearest_part(mesh.centres)
        layer = []
        for name in part:
            if name[0] in "ul" and name[1:].isdigit():
                layer.append(0 if int(name[1:]) in _FAR_LEGS else 2)
            elif name.startswith("tl"):
                layer.append(0)
            else:
                layer.append(1)
        self._layers = np.array(layer, np.int64)[mesh.quad]
        self._passes = [np.flatnonzero((self._layers == layer) & (mesh.rank[mesh.quad] == rank))
                        for layer in range(4) for rank in range(int(mesh.rank.max()) + 1)]

    @staticmethod
    def _lower_and_foot(upper: Affine, hip_turn: float, knee_turn: float, knee: np.ndarray,
                        ankle: np.ndarray) -> tuple[Affine, Affine]:
        """The lower leg and the foot of a leg hung from ``upper``. The foot turns about the
        ankle against the leg, most of the way back to flat."""

        lower = upper @ _turn(knee_turn, knee)
        return lower, lower @ _turn(-_FLAT * (hip_turn + knee_turn), ankle)

    def _fold_to_lift(self, upper: Affine, hip_turn: float, knee: np.ndarray, ankle: np.ndarray,
                      toe: np.ndarray, up: float, knee_turn: float) -> float:
        """The knee turn (folding back, at most a little past the gait's own) that brings the
        toe of the leg hung from ``upper`` up to ``up`` above the floor.

        A slanted leg lifts its foot far more than the gait's fixed fold assumes; the foot was then
        put back on the floor by hand and the leg stretched. Folding only as far as needed keeps
        the leg its own length."""

        turns = np.linspace(0.0, 1.6 * knee_turn, 33)
        heights = np.array([
            _apply(self._lower_and_foot(upper, hip_turn, a, knee, ankle)[1], toe)[1]
            for a in turns])
        return float(turns[int(np.abs(heights - (self._floor - up)).argmin())])

    def _poses(self, seconds: float, travel: float, walk: float) -> dict[str, Affine]:
        told = self._ease(seconds)
        phase = 2 * math.pi * travel / self._cycle
        height = self.size[1]
        bob = 0.008 * height * walk * math.cos(2 * phase)
        body = _shift(np.array([0.0, bob]))
        poses: dict[str, Affine] = {"body": body}

        # The head: down to the ground to sniff or eat, up to bark or to look; it nods with the
        # steps and never stands quite still.
        down = max(told.get("nose_down", 0.0), told.get("drink", 0.0), told.get("graze", 0.0),
                   told.get("nod", 0.0), told.get("creep", 0.0))
        call = told.get("call", 0.0)
        look = max(told.get("look", 0.0), told.get("listen", 0.0))
        snuffle = 0.05 * down * math.sin(2 * math.pi * 2.2 * seconds)
        bark = 0.06 * call * max(0.0, math.sin(2 * math.pi * 2.4 * seconds))
        # Its nose put to the ground goes further down than a nod to eat or to drink does.
        nosing = told.get("nose_down", 0.0)
        lift = (-(_SNIFF * down + (_NOSE_DOWN - _SNIFF) * nosing) + _CALL * call
                + _LOOK * look * (1 - down)
                + 0.03 * math.sin(phase) * walk + 0.025 * math.sin(1.1 * seconds) + snuffle
                + bark)
        # Turned with y down, a positive angle turns clockwise: the head goes down on its side.
        head = body @ _turn(-self._forward * lift, self._neck)
        poses["head"] = self._head_now = head

        for i, ((hip_turn, knee_turn, up), (hip, knee, ankle, toe)) in enumerate(
                zip(self._gait(travel, walk), self._legs, strict=True)):
            upper = body @ _turn(hip_turn, hip)
            if up > 0.0:
                knee_turn = self._fold_to_lift(upper, hip_turn, knee, ankle, toe, up, knee_turn)
            lower, foot = self._lower_and_foot(upper, hip_turn, knee_turn, knee, ankle)
            poses[f"u{i}"], poses[f"l{i}"] = upper, lower
            # The foot hangs from the ankle and turns about it, so it stays on the lower leg; a
            # foot pulled away from the folded leg would stretch it. Only a few pixels of ground
            # contact are left to take up.
            reach = 0.03 * self._leg_length[i]
            drop = min(max(self._floor - up - _apply(foot, toe)[1], -reach), reach)
            poses[f"f{i}"] = _shift(np.array([0.0, drop])) @ foot

        # The tail: each joint turns a little more than the one before, so it waves along its
        # length; wide and quick when the words tell it to wag.
        wag = told.get("wag", 0.0)
        tail = body
        for k in range(len(self._tail) - 1):
            share = (k + 1) / max(len(self._tail) - 1, 1)
            idle = _IDLE_TAIL * (math.sin(1.4 * seconds - 0.6 * k) + 0.8 * walk * math.sin(phase))
            wagging = _WAG * wag * math.sin(2 * math.pi * _WAG_HZ * seconds - 0.9 * k)
            tail = tail @ _turn((idle + wagging) * (0.6 + 0.4 * share), self._tail[k])
            poses[f"tl{k}"] = tail
        return poses


def build(picture: Image.Image) -> AutoPetRig | None:
    """The skeleton read off ``picture``'s own silhouette, or ``None`` (then the old motion)."""

    joints = fit_pet(picture)
    if joints is None:
        return None
    return AutoPetRig(picture, joints)
