"""A fish posed from a skeleton read off its own silhouette (``auto_rig``), the whole drawing bent
softly about the bones: every pixel follows the bones near it by smooth weights, so no piece of the
picture is cut out and no seam shows. The body's spine is a chain of five bones and two for the
tail fin, bending in a wave that runs from the head to the tail (the body keeps its length, since
bones only turn); the back and belly fins follow the chain and pitch with the wave; the head is
rigid (its eye and mouth are never bent) and the fish bobs gently.

Same surface as the other automatic rigs: ``told``, ``skin.margin`` and
``frame(seconds, distance, calm)``.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Final

import numpy as np
from PIL import Image

from sketch2life.infrastructure.story_video.layers.families.swimmer import rig_swim
from sketch2life.infrastructure.story_video.layers.families.swimmer.auto_rig import fit_fish

_ROOM: Final = 0.30  # margin around the picture, of its height (and 0.12 of its width, at least)
_SPINE: Final = 5  # bones from the mouth to the tail root
_BEAT_HZ: Final = 1.5  # tail beats per second
_TRAVEL: Final = 0.5  # extra wave cycles per body length swum
_WAVELENGTH: Final = 1.25  # of the body's length (mouth to tail root)
_SWING: Final = 0.095  # the tail end's sideways swing, of the body's length
_HEAD_STILL: Final = 0.30  # of the body's length from the mouth: the head is rigid out to here
_HEAD_BLEND: Final = 0.22  # ...and blends into the body over this much more
_FIN_PITCH: Final = 0.20  # radians the back and belly fins pitch at most
_BOB: Final = 0.012  # of the body's length
_BOB_HZ: Final = 0.55


@dataclass(frozen=True)
class _Bone:
    parent: str | None
    a: np.ndarray
    b: np.ndarray


@dataclass(frozen=True)
class _Skin:
    margin: int


def _smooth_all(x: np.ndarray) -> np.ndarray:
    x = np.clip(x, 0.0, 1.0)
    out: np.ndarray = x * x * (3 - 2 * x)
    return out


class AutoFishRig:
    def __init__(self, picture: Image.Image, joints: dict[str, Any]) -> None:
        self.picture = rig_swim.filled(picture.convert("RGBA"))
        width, height = self.picture.size
        self.size = (width, height)
        self.skin = _Skin(margin=int(math.ceil(max(_ROOM * height, 0.12 * width))))
        self.told: dict[str, float] = {}
        mouth = np.array(joints["mouth"], float)
        root = np.array(joints["root"], float)
        tip = np.array(joints["tip"], float)
        self._body = float(np.hypot(*(root - mouth)))
        self._tail = float(np.hypot(*(tip - root)))
        axis = (root - mouth) / max(self._body, 1.0)
        self._axis = axis
        nodes = [mouth + (root - mouth) * k / _SPINE for k in range(_SPINE + 1)]
        mid = root + 0.5 * (tip - root)
        bones: dict[str, _Bone] = {}
        previous: str | None = None
        for k in range(_SPINE):
            bones[f"s{k}"] = _Bone(previous, nodes[k], nodes[k + 1])
            previous = f"s{k}"
        bones["f1"] = _Bone(previous, root, mid)
        bones["f2"] = _Bone("f1", mid, tip)
        self._chain = [f"s{k}" for k in range(_SPINE)] + ["f1", "f2"]
        half = float(joints["half"])
        self._extra: dict[str, tuple[np.ndarray, np.ndarray, str]] = {}
        for name, key in (("dorsal", "dorsal"), ("pectoral", "pectoral")):
            fin = joints.get(key)
            if fin is None:
                continue
            fin_root, fin_tip = (np.array(p, float) for p in fin)
            along = float((fin_root - mouth) @ axis)
            owner = self._chain[int(min(max(along / self._body * _SPINE, 0), _SPINE - 1))]
            bones[name] = _Bone(owner, fin_root, fin_tip)
            self._extra[name] = (fin_root, fin_tip, owner)
        self.bones = bones
        self.names = list(bones)
        self._mouth, self._root, self._tip = mouth, root, tip
        self._pin = nodes[2]

        alpha = np.asarray(self.picture.getchannel("A"))
        ys, xs = np.nonzero(alpha > 8)
        self._xs, self._ys = xs.astype(np.float32), ys.astype(np.float32)
        self._colour = np.asarray(self.picture)[ys, xs]
        grid = np.full((height + 1, width + 1), -1, np.int64)
        grid[ys, xs] = np.arange(len(xs))
        self._right, self._below = grid[ys, xs + 1], grid[ys + 1, xs]
        # Where each pixel is along the fish (0 at the mouth, 1 at the tail root) and how far
        # to the side of its axis.
        px, py = self._xs - mouth[0], self._ys - mouth[1]
        self._s = (px * axis[0] + py * axis[1]) / self._body
        normal = np.array([-axis[1], axis[0]])
        self._side = (px * normal[0] + py * normal[1]) / half
        weights = self._weights_of(half, mouth, axis, normal)
        self._weights = weights.astype(np.float32)
        dominant = weights.argmax(0)
        behind = {self.names.index(n) for n in ("f1", "f2", "dorsal", "pectoral")
                  if n in self.names}
        self._order = np.argsort(np.where(np.isin(dominant, list(behind)), 0, 1), kind="stable")

    def _weights_of(
        self, half: float, mouth: np.ndarray, axis: np.ndarray, normal: np.ndarray,
    ) -> np.ndarray:
        s = self._s
        count = len(self.names)
        chain_ix = [self.names.index(n) for n in self._chain]
        centres = [
            float(((self.bones[n].a + self.bones[n].b) / 2 - mouth) @ axis) / self._body
            for n in self._chain
        ]
        w = np.zeros((count, len(s)), np.float64)
        w[chain_ix[0]] = (s <= centres[0]).astype(float)
        w[chain_ix[-1]] = (s >= centres[-1]).astype(float)
        for j in range(len(centres) - 1):
            inside = (s > centres[j]) & (s < centres[j + 1])
            f = _smooth_all((s - centres[j]) / (centres[j + 1] - centres[j]))
            w[chain_ix[j]] += np.where(inside, 1 - f, 0.0)
            w[chain_ix[j + 1]] += np.where(inside, f, 0.0)
        # The head is rigid: its eye and its mouth are never bent.
        gate = 1 - _smooth_all((s - _HEAD_STILL) / _HEAD_BLEND)
        w *= (1 - gate)[None, :]
        w[chain_ix[0]] += gate
        # The back and belly fins follow their own bone once well out of the body.
        for name, (fin_root, _fin_tip, _owner) in self._extra.items():
            index = self.names.index(name)
            outward = 1.0 if float((_fin_tip - mouth) @ normal) >= 0 else -1.0
            up = self._side * outward
            at = float((fin_root - mouth) @ axis) / self._body
            beyond = _smooth_all((up - 1.05) / 0.4)
            lengthwise = 1 - _smooth_all((np.abs(s - at) - 0.14) / 0.12)
            g = beyond * lengthwise * (s < 0.97)
            w *= (1 - g)[None, :]
            w[index] += g
        total = w.sum(0, keepdims=True)
        w = np.where(total > 1e-9, w / np.maximum(total, 1e-9), 0.0)
        w[chain_ix[0]] += (total[0] <= 1e-9)
        return w

    # -- pose ---------------------------------------------------------------------------------
    def _angles(self, seconds: float, travel: float, amount: float) -> dict[str, float]:
        phase = 2 * math.pi * (_BEAT_HZ * seconds + _TRAVEL * travel / self._body)
        body, tail = self._body, self._tail
        total = body + tail

        def lateral(x: float) -> float:
            u = x / total
            amp = _SWING * body * (0.06 + 0.94 * u * u) * amount
            return amp * math.sin(2 * math.pi * x / (_WAVELENGTH * body) - phase)

        centres = []
        for name in self._chain:
            bone = self.bones[name]
            centres.append(float(((bone.a + bone.b) / 2 - self._mouth) @ self._axis))
        slopes = []
        for c in centres:
            d = 0.01 * body
            slopes.append(math.atan((lateral(c + d) - lateral(c - d)) / (2 * d)))
        angles: dict[str, float] = {}
        before = 0.0
        for name, slope in zip(self._chain, slopes, strict=True):
            angles[name] = slope - before
            before = slope
        # The tail fin flexes a little more than the bones' wave alone: it is the softest part.
        angles["f2"] = angles["f2"] * 1.1
        wag = max(self.told.get("wag", 0.0), 0.0)
        if wag:
            angles["f1"] += 0.07 * wag * math.sin(phase * 1.5 - 0.6)
            angles["f2"] += 0.09 * wag * math.sin(phase * 1.5 - 1.0)
        for name, lag in (("dorsal", 1.1), ("pectoral", 2.0)):
            angles[name] = _FIN_PITCH * (0.35 + 0.65 * amount) * math.sin(phase - lag)
        return angles

    def _worlds(self, angles: dict[str, float]) -> dict[str, np.ndarray]:
        worlds: dict[str, np.ndarray] = {}
        for name, bone in self.bones.items():
            c, s = math.cos(angles.get(name, 0.0)), math.sin(angles.get(name, 0.0))
            turn = np.eye(3)
            turn[:2, :2] = [[c, -s], [s, c]]
            turn[:2, 2] = bone.a - turn[:2, :2] @ bone.a
            worlds[name] = turn if bone.parent is None else worlds[bone.parent] @ turn
        return worlds

    def frame(self, seconds: float, distance: float, calm: float = 1.0) -> Image.Image:
        calm = min(max(calm, 0.0), 1.0)
        amount = calm * (0.85 + 0.3 * min(self.told.get("wag", 0.0), 1.0))
        angles = self._angles(seconds, abs(distance), amount)
        worlds = self._worlds(angles)
        new_x = np.zeros_like(self._xs)
        new_y = np.zeros_like(self._ys)
        turn = np.zeros((4, len(self._xs)), np.float32)
        for index, name in enumerate(self.names):
            m = worlds[name]
            w = self._weights[index]
            new_x += w * (m[0, 0] * self._xs + m[0, 1] * self._ys + m[0, 2])
            new_y += w * (m[1, 0] * self._xs + m[1, 1] * self._ys + m[1, 2])
            turn += w[None, :] * np.array([[m[0, 0]], [m[0, 1]], [m[1, 0]], [m[1, 1]]], np.float32)
        # The body's middle stays where it was drawn, whatever the wave does; the whole fish
        # bobs gently.
        mine = worlds["s2"]
        pinned = mine[:2, :2] @ self._pin + mine[:2, 2]
        new_x += float(self._pin[0] - pinned[0])
        new_y += float(self._pin[1] - pinned[1])
        new_y += _BOB * self._body * calm * math.sin(2 * math.pi * _BOB_HZ * seconds)
        return self._splat(new_x, new_y, self._stretch(new_x, new_y, turn))

    def _stretch(self, new_x: np.ndarray, new_y: np.ndarray, turn: np.ndarray) -> np.ndarray:
        """Each pixel's stretch: the bones' own, or how far its neighbours really went apart
        where the pull of two bones blends (an ear spreading from the head), whichever is wider."""

        stretch = turn.copy()
        for column, near in ((0, self._right), (1, self._below)):
            has = near >= 0
            moved = np.stack([new_x[near[has]] - new_x[has], new_y[near[has]] - new_y[has]])
            own = stretch[[column, column + 2]][:, has]
            wider = np.hypot(*moved) > np.hypot(*own)
            own[:, wider] = moved[:, wider]
            stretch[column, has] = own[0]
            stretch[column + 2, has] = own[1]
        return stretch

    def _splat(self, new_x: np.ndarray, new_y: np.ndarray, turn: np.ndarray) -> Image.Image:
        """Every pixel laid down where it went, as four quarter pixels on a canvas twice as fine
        (a stretched part leaves no pinholes), the nearer parts over the farther, then brought
        back to the picture's own scale with soft edges."""

        width, height = self.size
        margin = self.skin.margin
        size = (2 * (width + 2 * margin), 2 * (height + 2 * margin))
        order = self._order
        xs, ys = new_x[order] + margin, new_y[order] + margin
        turned = turn[:, order]
        # Enough points per pixel that even the most stretched part leaves no gap on the canvas.
        widest = float(np.percentile(np.maximum(np.hypot(turned[0], turned[2]),
                                                np.hypot(turned[1], turned[3])), 99.5))
        samples = int(min(4, max(2, math.ceil(2.2 * widest))))
        offsets = (np.arange(samples, dtype=np.float32) + 0.5) / samples - 0.5
        quarters = np.array([(u, v) for v in offsets for u in offsets], np.float32)
        px = xs[:, None] + turned[0][:, None] * quarters[:, 0] + turned[1][:, None] * quarters[:, 1]
        py = ys[:, None] + turned[2][:, None] * quarters[:, 0] + turned[3][:, None] * quarters[:, 1]
        ix = np.floor(2 * px).astype(np.int64).ravel()
        iy = np.floor(2 * py).astype(np.int64).ravel()
        colour = np.repeat(self._colour[order].astype(np.float32), len(quarters), axis=0)
        ok = (ix >= 0) & (ix < size[0]) & (iy >= 0) & (iy < size[1])
        ix, iy, colour = ix[ok], iy[ok], colour[ok]
        if not len(ix):
            return Image.new("RGBA", (size[0] // 2, size[1] // 2))
        # Only the box round what was laid down is worked on (on even pixels, to halve it).
        x0, y0 = max(0, (int(ix.min()) - 4) & ~1), max(0, (int(iy.min()) - 4) & ~1)
        x1, y1 = min(size[0], (int(ix.max()) + 6) & ~1), min(size[1], (int(iy.max()) + 6) & ~1)
        canvas = np.zeros((y1 - y0, x1 - x0, 4), np.float32)
        covered = np.zeros((y1 - y0, x1 - x0), bool)
        canvas[iy - y0, ix - x0] = colour
        covered[iy - y0, ix - x0] = True
        steps = [(dy, dx) for dy in (-1, 0, 1) for dx in (-1, 0, 1) if dy or dx]
        for _ in range(6):  # close what pinholes and slits are left, from the pixels round each
            padded = np.pad(covered, 1)
            count = np.zeros(covered.shape, np.uint8)
            for dy, dx in steps:
                count += padded[1 + dy:padded.shape[0] - 1 + dy, 1 + dx:padded.shape[1] - 1 + dx]
            hy, hx = np.nonzero(~covered & (count >= 5))
            if not len(hy):
                break
            near = np.zeros((len(hy), 4), np.float32)
            for dy, dx in steps:
                y = np.clip(hy + dy, 0, covered.shape[0] - 1)
                x = np.clip(hx + dx, 0, covered.shape[1] - 1)
                near += canvas[y, x] * covered[y, x][:, None]
            canvas[hy, hx] = near / count[hy, hx][:, None]
            covered[hy, hx] = True
        alpha = canvas[..., 3:4] / 255.0
        lit = np.concatenate([canvas[..., :3] * alpha, alpha], axis=2)
        rows, cols = (y1 - y0) // 2, (x1 - x0) // 2
        small = lit[:2 * rows, :2 * cols].reshape(rows, 2, cols, 2, 4).mean(axis=(1, 3))
        cover = small[..., 3:4]
        rgb = np.where(cover > 1e-4, small[..., :3] / np.maximum(cover, 1e-4), 0.0)
        out = np.concatenate([rgb, cover * 255.0], axis=2)
        picture = Image.new("RGBA", (size[0] // 2, size[1] // 2))
        picture.paste(Image.fromarray(np.clip(np.rint(out), 0, 255).astype(np.uint8), "RGBA"),
                      (x0 // 2, y0 // 2))
        return picture


def build(picture: Image.Image, head: str | None = None) -> AutoFishRig | None:
    """The skeleton read off ``picture``'s own silhouette, or ``None`` (then the old motion)."""

    joints = fit_fish(picture, head)
    if joints is None:
        return None
    return AutoFishRig(picture, joints)
