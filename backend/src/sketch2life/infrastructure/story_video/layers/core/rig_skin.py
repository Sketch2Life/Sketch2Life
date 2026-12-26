"""A drawing posed from its fixed joints: the ink is shared out among the bones of the rig, each
share turns rigidly about its joint with the bones above it, and the shares are laid back in
depth order. Where a bone meets the bone it hangs from, it fades in over a solid underlay of the
upper bone, so a bent joint shows no gap and no seam.

Pure picture work: what each class's bones are and how they move is decided by the class reader.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Final

import numpy as np
from PIL import Image

_INK: Final = 8  # alpha above which a pixel is part of the drawing
Matrix = np.ndarray  # 3 x 3 affine, picture pixels of the still


@dataclass(frozen=True)
class Bone:
    """One bone: it turns about ``a`` (its joint with ``parent``) and reaches to ``b``.

    ``depth`` orders the bones back to front; ``weight`` scales the distance by which the ink is
    shared out (below 1 claims more ink: a broad body); ``reach`` (pixels, optional) is the
    farthest ink the bone may claim from its own line.
    """

    name: str
    parent: str | None
    a: tuple[float, float]
    b: tuple[float, float]
    depth: int
    weight: float = 1.0
    reach: float | None = None
    fixed: bool = False  # never claims ink by itself (a joint only)
    like_rim: bool = False  # a wheel: claims only ink of the colour of its own rim
    # Ink inside this mask (a picture-sized boolean array) is this bone's, and it claims no other.
    region: np.ndarray | None = field(default=None, compare=False, repr=False)
    # Under that region, behind the bone, the bone it hangs from keeps a plain patch of the
    # region's own colour, so a turned part leaves no hole (an ear lifting off a head).
    patch: bool = field(default=False, compare=False)


def _segment_distance(xs: np.ndarray, ys: np.ndarray, bone: Bone) -> np.ndarray:
    ax, ay = bone.a
    bx, by = bone.b
    vx, vy = bx - ax, by - ay
    length2 = vx * vx + vy * vy
    if length2 < 1e-6:
        return np.hypot(xs - ax, ys - ay)
    t = np.clip(((xs - ax) * vx + (ys - ay) * vy) / length2, 0.0, 1.0)
    return np.hypot(xs - (ax + t * vx), ys - (ay + t * vy))


def _along(xs: np.ndarray, ys: np.ndarray, bone: Bone) -> np.ndarray:
    """Signed distance, in pixels, past the bone's joint along the bone."""

    ax, ay = bone.a
    vx, vy = bone.b[0] - ax, bone.b[1] - ay
    length = max(math.hypot(vx, vy), 1e-6)
    return ((xs - ax) * vx + (ys - ay) * vy) / length


def _rim_coloured(
    picture: Image.Image, ink: np.ndarray, distance: np.ndarray, radius: float,
) -> np.ndarray:
    """The ink of a wheel's disc that has the colour of its rim (a frame drawn across the wheel
    in another colour stays with the body)."""

    colour = np.asarray(picture.convert("RGB"), dtype=np.float32)
    ring = ink & (distance > 0.7 * radius) & (distance <= radius)
    if not ring.any():
        return ink
    rim = np.median(colour[ring], axis=0)
    if (rim.max() - rim.min()) < 45:
        # A grey or black tyre: every grey mark of the disc turns with it.
        grey: np.ndarray = (colour.max(axis=2) - colour.min(axis=2)) < 45
        return grey
    near: np.ndarray = np.linalg.norm(colour - rim, axis=2) < 90
    return near


def centred(
    picture: Image.Image, centre: tuple[float, float], radius: float,
) -> tuple[float, float]:
    """The middle of a drawn wheel near ``centre``: the middle of its rim-coloured ink, so a wheel
    placed a little off turns about its own hub and does not wobble."""

    alpha = np.asarray(picture.convert("RGBA").getchannel("A")) > _INK
    height, width = alpha.shape
    ys, xs = np.mgrid[0:height, 0:width].astype(np.float32)
    distance = np.hypot(xs - centre[0], ys - centre[1])
    disc = alpha & (distance <= 1.1 * radius)
    if disc.sum() < 20:
        return centre
    rim = disc & _rim_coloured(picture, alpha, distance, radius)
    rows, columns = np.nonzero(rim)
    if len(rows) < 20:
        return centre
    found = ((columns.min() + columns.max() + 1) / 2, (rows.min() + rows.max() + 1) / 2)
    if math.dist(found, centre) > 0.35 * radius:
        return centre
    return float(found[0]), float(found[1])


def turn_about(centre: tuple[float, float], angle: float) -> Matrix:
    """Turn by ``angle`` radians about ``centre`` (positive turns clockwise on the screen)."""

    cos, sin = math.cos(angle), math.sin(angle)
    cx, cy = centre
    return np.array([
        [cos, -sin, cx - cos * cx + sin * cy],
        [sin, cos, cy - sin * cx - cos * cy],
        [0.0, 0.0, 1.0],
    ])


def moved(dx: float, dy: float) -> Matrix:
    return np.array([[1.0, 0.0, dx], [0.0, 1.0, dy], [0.0, 0.0, 1.0]])


def apply(matrix: Matrix, point: tuple[float, float]) -> tuple[float, float]:
    x, y = point
    return (
        float(matrix[0, 0] * x + matrix[0, 1] * y + matrix[0, 2]),
        float(matrix[1, 0] * x + matrix[1, 1] * y + matrix[1, 2]),
    )


class Skin:
    """The ink of ``picture`` shared out among ``bones``, ready to be posed many times."""

    def __init__(
        self, picture: Image.Image, bones: Sequence[Bone], *, feather: float, margin: float,
    ) -> None:
        self.picture = picture.convert("RGBA")
        self.bones = {bone.name: bone for bone in bones}
        self.order = sorted(bones, key=lambda bone: bone.depth)
        width, height = self.picture.size
        self.margin = max(0, math.ceil(margin))
        alpha = np.asarray(self.picture.getchannel("A"))
        ink = alpha > _INK
        ys, xs = np.mgrid[0:height, 0:width].astype(np.float32)
        claimers = [bone for bone in bones if not bone.fixed]
        costs = []
        for bone in claimers:
            distance = _segment_distance(xs, ys, bone)
            cost = distance * bone.weight
            if bone.reach is not None:
                cost = np.where(distance <= bone.reach, cost, np.inf)
            if bone.like_rim and bone.reach:
                rim = _rim_coloured(self.picture, ink, distance, bone.reach)
                cost = np.where(rim, cost, np.inf)
            if bone.region is not None:
                cost = np.where(bone.region, -1.0, np.inf)  # this ink, and no other
            costs.append(cost)
        stacked = np.stack(costs)
        owner = np.argmin(stacked, axis=0)
        cells = {bone.name: ink & (owner == index) for index, bone in enumerate(claimers)}
        self.claimed = {name: int(cell.sum()) for name, cell in cells.items()}
        premultiplied = np.asarray(self.picture.convert("RGBa"), dtype=np.float32)
        layers: dict[str, Image.Image] = {}
        for bone in self.order:
            cell = cells.get(bone.name)
            if cell is None:
                continue
            weight = cell.astype(np.float32)
            # Under each bone that hangs from this one: a solid underlay past their joint.
            for child in bones:
                if (child.parent != bone.name or child.name not in cells
                        or math.dist(child.a, child.b) < 1e-6):
                    continue
                under = cells[child.name] & (_along(xs, ys, child) < feather)
                weight = np.maximum(weight, under.astype(np.float32))
            spinner = math.dist(bone.a, bone.b) < 1e-6
            if bone.parent is not None and bone.parent in cells and not spinner:
                # It fades in over its parent's underlay across its joint.
                along = _along(xs, ys, bone)
                ramp = np.clip((along + feather) / (2 * feather), 0.0, 1.0)
                ramp = ramp * ramp * (3 - 2 * ramp)
                into_parent = cells[bone.parent] & (along > -feather) & (
                    _segment_distance(xs, ys, bone) <= 2 * feather + (bone.reach or 0)
                )
                weight = np.maximum(weight, into_parent.astype(np.float32)) * ramp
            share = premultiplied * weight[..., None]
            layers[bone.name] = Image.fromarray(np.rint(share).astype(np.uint8), "RGBa")
        for bone in bones:
            if not bone.patch or bone.region is None or bone.parent not in layers:
                continue
            region = bone.region & ink
            if region.sum() < 30:
                continue
            tone = np.percentile(np.asarray(self.picture.convert("RGB"))[region], 70, axis=0)
            plain = np.zeros((height, width, 4), np.uint8)
            plain[region] = (*[int(v) for v in tone], 255)
            # Under the bone it hangs from and under that one's parent too: the patch stays
            # whole when either of them turns (a head nodding over the neck).
            holder: str | None = bone.parent
            while holder is not None and holder in layers:
                under = Image.fromarray(plain, "RGBA")
                under.alpha_composite(layers[holder].convert("RGBA"))
                layers[holder] = under.convert("RGBa")
                holder = self.bones[holder].parent
        self.layers = layers

    def worlds(self, turns: Mapping[str, float], shift: tuple[float, float] = (0.0, 0.0),
               extra: Mapping[str, Matrix] | None = None) -> dict[str, Matrix]:
        """Where each bone is: its own turn about its joint after the bones above it."""

        done: dict[str, Matrix] = {}

        def world(name: str) -> Matrix:
            if name in done:
                return done[name]
            bone = self.bones[name]
            local = turn_about(bone.a, turns.get(name, 0.0))
            if extra and name in extra:
                local = local @ extra[name]
            above = world(bone.parent) if bone.parent else moved(*shift)
            done[name] = above @ local
            return done[name]

        for name in self.bones:
            world(name)
        return done

    def posed(self, worlds: Mapping[str, Matrix]) -> Image.Image:
        """The drawing in this pose, larger by the margin on every side."""

        width, height = self.picture.size
        margin = self.margin
        size = (width + 2 * margin, height + 2 * margin)
        canvas = Image.new("RGBA", size, (0, 0, 0, 0))
        cover = np.zeros((size[1], size[0]), np.float32)  # what the bones' own alphas add up to
        colour = np.zeros((size[1], size[0], 3), np.float32)
        to_canvas = moved(margin, margin)
        for bone in self.order:
            layer = self.layers.get(bone.name)
            if layer is None:
                continue
            inverse = np.linalg.inv(to_canvas @ worlds[bone.name])
            data = tuple(float(v) for v in inverse[:2].reshape(-1))
            shown = layer.transform(
                size, Image.Transform.AFFINE, data, resample=Image.Resampling.BILINEAR,
            ).convert("RGBA")
            canvas.alpha_composite(shown)
            weight = np.asarray(shown.getchannel("A"), np.float32) / 255
            cover += weight
            colour += np.asarray(shown.convert("RGB"), np.float32) * weight[..., None]
        return _without_seams(canvas, cover, colour)


def _without_seams(canvas: Image.Image, cover: np.ndarray, colour: np.ndarray) -> Image.Image:
    """``canvas`` with the thin see-through lines closed where two bones' feathered edges meet:
    two layers that are half there each, laid one over the other, leave a quarter of the
    background showing. The alpha is raised to what the layers add up to (never above 1)."""

    pixels = np.asarray(canvas, np.uint8).copy()
    alpha = pixels[..., 3].astype(np.float32)
    want = np.clip(cover, 0.0, 1.0) * 255
    low = want > alpha + 2
    if not low.any():
        return canvas
    blank = low & (alpha < 10)  # nothing was laid here: the layers' own mean colour
    mean = colour / np.maximum(cover, 1e-3)[..., None]
    pixels[..., :3] = np.where(blank[..., None], np.clip(mean, 0, 255), pixels[..., :3]).astype(
        np.uint8)
    pixels[..., 3] = np.where(low, want, alpha).astype(np.uint8)
    return Image.fromarray(pixels, "RGBA")


def lowest(skin: Skin, worlds: Mapping[str, Matrix], names: Sequence[str]) -> float:
    """The lowest point (largest y) of the ends of the named bones in this pose."""

    found = -math.inf
    for name in names:
        bone = skin.bones.get(name)
        if bone is None:
            continue
        for point in (bone.a, bone.b):
            found = max(found, apply(worlds[name], point)[1])
    return found
