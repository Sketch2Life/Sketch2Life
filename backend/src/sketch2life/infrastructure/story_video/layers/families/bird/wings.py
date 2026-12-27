"""A frontal pair of wings, hinged without cutting holes in the drawing."""

from __future__ import annotations

import math
from dataclasses import dataclass

from PIL import Image, ImageChops

from sketch2life.infrastructure.story_video.layers.core.art import paper_mask
from sketch2life.infrastructure.story_video.layers.core.cutout import binary, pieces_of


@dataclass(frozen=True)
class Wings:
    left: int
    right: int

    def teaching_masks(self, alpha: Image.Image) -> dict[str, Image.Image]:
        """Keep the lobes outside the hinges, excluding any paired feelers."""
        width, height = alpha.size
        lobes = binary(alpha)
        lobes.paste(0, (self.left, 0, self.right, height))
        masks = {"wing": lobes}
        middle = (self.left + self.right) // 2
        head = binary(alpha.crop((middle, 0, middle + 1, height))).getbbox()
        if not head or not 0.06 * height <= head[1] <= 0.35 * height:
            return masks

        # Only accept two thin, separate strokes rooted above the central body.
        top = head[1]
        feelers = []
        for piece in pieces_of(alpha.crop((0, 0, width, top)), 0.01):
            left, tip, right, base = piece.getbbox()
            if base != top or top - tip < height * 0.06:
                continue
            if piece.histogram()[255] > (base - tip) * width * 0.045:
                continue
            root = piece.crop((self.left, top - 1, self.right, top)).getbbox()
            if root and (right <= middle or left >= middle):
                feelers.append(piece)
        if len(feelers) == 2:
            pair = ImageChops.lighter(*feelers)
            left, _, right, _ = pair.getbbox()
            if left < middle < right:
                antennae = Image.new("L", alpha.size)
                antennae.paste(pair)
                masks["antenna"] = antennae
                masks["wing"] = ImageChops.subtract(lobes, antennae)
        return masks

    def lobes(self, wing: Image.Image) -> list[Image.Image] | None:
        """The four wings in reading order: upper left and right, then lower left and right.

        Each side is cut at the notch between its upper and lower wing. Without a clear
        notch on both sides there is no answer, so that a wrong count is never shown.
        """
        width, height = wing.size
        upper, lower, levels = [], [], []
        for start, end in ((0, self.left), (self.right, width)):
            side = Image.new("L", wing.size)
            side.paste(wing.crop((start, 0, end, height)), (start, 0))
            cut = _notch(side, mirrored=start != 0)
            if cut is None:
                return None
            levels.append(cut)
            top, bottom = side.copy(), side.copy()
            top.paste(0, (0, cut, width, height))
            bottom.paste(0, (0, 0, width, cut))
            upper.append(top)
            lower.append(bottom)
        if abs(levels[0] - levels[1]) > 0.18 * height:
            return None
        return upper + lower

    def flap(self, picture: Image.Image, fold: float) -> Image.Image:
        """Project the wings inward and tip them up, fixed along both body edges.

        The inverse maps meet exactly at the roots. Sampling the intact RGBA source
        keeps crayon across each join even at the narrowest point of the stroke.
        """
        if fold <= 0:
            return picture
        width, height = picture.size
        scale = math.cos(1.12 * fold)
        slope = math.tan(0.21 * fold)
        pad = math.ceil(max(self.left, width - self.right) * slope)
        bottom = height + 2 * pad

        def source(x: int, hinge: int | None) -> tuple[float, float]:
            if hinge is None:
                return x, -pad
            distance = (x - hinge) / scale
            return hinge + distance, abs(distance) * slope - pad

        mesh = []
        for start, end, root in (
            (0, self.left, self.left),
            (self.left, self.right, None),
            (self.right, width, self.right),
        ):
            x0, y0 = source(start, root)
            x1, y1 = source(end, root)
            mesh.append(((start, 0, end, bottom),
                         (x0, y0, x0, bottom + y0, x1, bottom + y1, x1, y1)))
        return picture.transform(
            (width, bottom), Image.Transform.MESH, mesh, Image.Resampling.BICUBIC,
        )


def _notch(side: Image.Image, *, mirrored: bool) -> int | None:
    """The row where one side draws in between its upper and lower wing."""

    box = side.getbbox()
    if not box:
        return None
    left, top, right, bottom = box
    tall, wide = bottom - top, right - left
    data = side.crop(box).tobytes()
    reach = []
    for row in range(tall):
        line = data[row * wide:(row + 1) * wide]
        if mirrored:
            reach.append(len(line.rstrip(b"\0")))
        else:
            reach.append(len(line.lstrip(b"\0")))
    window = max(1, round(tall * 0.015))
    smooth = [
        sum(part) / len(part)
        for row in range(tall)
        if (part := reach[max(0, row - window):row + window + 1])
    ]
    best: tuple[float, int] | None = None
    for row in range(round(tall * 0.3), round(tall * 0.8)):
        peak = min(max(smooth[:row]), max(smooth[row + 1:]))
        if peak > 0 and (best is None or smooth[row] / peak < best[0]):
            best = (smooth[row] / peak, row)
    if best is None or best[0] > 0.88:
        return None
    area = side.histogram()[255]
    above = side.crop((0, 0, side.width, top + best[1])).histogram()[255]
    if not 0.15 * area <= above <= 0.85 * area:
        return None
    return top + best[1]


def tip_circles(
    mask: Image.Image, subject: Image.Image, projected: Image.Image,
    origin: tuple[int, int], frame: tuple[int, int],
) -> list[tuple[int, int, int, int]]:
    """Classify at rest, then locate the two tips in the moving silhouette."""
    bounds = mask.getbbox()
    ink = subject.getbbox()
    pair = projected.getbbox()
    if not bounds or not ink or not pair:
        return []
    w, h = bounds[2] - bounds[0], bounds[3] - bounds[1]
    if w * h > 0.12 * (ink[2] - ink[0]) * (ink[3] - ink[1]):
        return []

    left, top, right, bottom = pair
    middle = (left + right) // 2
    ox, oy = origin
    circles = []
    for start, end in ((left, middle), (middle, right)):
        half = projected.crop((start, top, end, bottom))
        side = half.getbbox()
        if not side:
            continue
        # Centre on the upper quarter, keeping the lower arc clear of the roots.
        height = side[3] - side[1]
        depth = max(1, round(height / 4))
        tip = half.crop((0, side[1], half.width, side[1] + depth)).getbbox()
        x = ox + start + (tip[0] + tip[2]) // 2
        y = oy + top + side[1] + depth // 2
        radius = min(round(height * 0.38), x - 1, y - 1, frame[0] - x - 2,
                     frame[1] - y - 2, abs(x - ox - middle) - 1)
        if radius >= max(4, depth):
            circles.append((x - radius, y - radius, x + radius, y + radius))
    return circles


def split_wings(alpha: Image.Image) -> Wings | None:
    """Require mirrored lobes with a narrower shoulder and a connected central body."""
    width, height = alpha.size
    if width < 40 or height < 24 or width < height * 1.05:
        return None
    sample = alpha.resize((80, 60), Image.Resampling.BOX).point(lambda v: 255 if v >= 128 else 0)
    rows = sample.tobytes()
    columns = [rows[x::80] for x in range(80)]
    area = rows.count(255)
    if area < 800:
        return None

    # Each occupied byte contributes eight set bits to the reflected intersection.
    bits = [int.from_bytes(column, "little") for column in columns]

    def overlap(axis: int) -> int:
        return sum(
            (bits[axis - i - 1] & bits[axis + i]).bit_count()
            for i in range(min(axis, 80 - axis))
        ) // 8

    axis = max(range(34, 47), key=overlap)
    if 2 * overlap(axis) < 0.76 * area:
        return None
    heights = [column.count(255) for column in columns]
    if max(heights[axis - 3:axis + 3]) < 28 or not any(
        rows[y * 80 + axis - 8:y * 80 + axis + 8] == b"\xff" * 16 for y in range(60)
    ):
        return None
    for side in (-1, 1):
        spans = [heights[axis + side * i] for i in range(1, 31)]
        if max(spans[11:]) < min(spans[2:10]) + 5:
            return None
        if sum(spans[11:]) < 350:
            return None
    # Reserve the middle eighth for the body and the bases of the antennae.
    return Wings(round(width * (axis - 5) / 80), round(width * (axis + 5) / 80))


def stroke(seconds: float, landing: float | None) -> tuple[float, float]:
    """Integrate a linear slowdown to resting pace so landing never resets phase."""
    ramp = 0.6
    elapsed = 0.0 if landing is None else max(0.0, seconds - landing + ramp)
    settled = min(elapsed / ramp, 1.0)
    fast_time = seconds - elapsed + ramp * settled * (1 - settled / 2)
    if landing == 0:
        fast_time = 0.0
    phase = math.tau * (0.48 * seconds + 1.92 * fast_time)
    fold = (1 - math.cos(phase)) / 2
    # At rest the wings still open and close slowly, wide enough to be seen.
    return fold * (1 - 0.45 * settled), 1 - settled


def wing_mask(drawing: Image.Image, fallback: Image.Image) -> Image.Image | None:
    """Recover pale lobes on plain paper only if they form a pair around the body."""
    from sketch2life.infrastructure.story_video.layers.core.cutout import (
        _labelled,
        _measured,
        _painted,
    )

    sample = drawing.convert("RGB")
    sample.thumbnail((600, 600))
    # Closing raw pigment before filling preserves pale pink even where blurring
    # the crayon with paper would push it below the colour threshold.
    pieces = _labelled(paper_mask(sample))
    if not pieces:
        return None
    main = max(pieces, key=lambda runs: _measured(runs).area)
    mask = _painted(sample.size, main)
    support = fallback.resize(sample.size, Image.Resampling.BOX)
    overlap = sum(ImageChops.darker(mask, support).histogram()[128:])
    if overlap < 0.65 * sum(support.histogram()[128:]):
        return None
    if split_wings(mask.crop(_measured(main).box)) is None:
        return None
    return mask.resize(drawing.size, Image.Resampling.BILINEAR)
