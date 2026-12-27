"""Frames of a standing side view moved by its joints: the legs step, the tail wags and the eyes
blink. The joints are asked from an image model once per picture; code checks them and draws every
frame, so the same joints always give the same movement.
"""

from __future__ import annotations

import math
from typing import Any, Final

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

_SCALE: Final = 1000  # the joints are given on a 0..1000 grid of the picture
_FRAMES: Final = 8
_SWING: Final = math.radians(13)
_LIFT: Final = 0.10  # of the leg's length
_WAG: Final = math.radians(9)
_IDLE: Final = 32  # standing frames, four seconds at eight a second
_BLINKS: Final = (22, 23)
_PAD: Final = 0.08  # of the picture's height: room for a swinging foot or tail
# Legs counted from the left. Four step in diagonal pairs, two one after the other.
_TURNS: Final = {2: (0.0, 0.5), 4: (0.0, 0.5, 0.5, 0.0)}


def _point(value: Any, width: int, height: int) -> tuple[float, float]:
    x, y = float(value[0]), float(value[1])
    if not (0 <= x <= _SCALE and 0 <= y <= _SCALE):
        raise ValueError("a joint outside the picture")
    return x * width / _SCALE, y * height / _SCALE


def _below(
    solid: np.ndarray, hip: tuple[float, float], foot: tuple[float, float], cut: float,
    wide: float,
) -> np.ndarray:
    """The pixels of one leg: under the cut and near the line from the hip to the foot."""

    rows, columns = np.mgrid[0:solid.shape[0], 0:solid.shape[1]]
    along_x, along_y = foot[0] - hip[0], foot[1] - hip[1]
    share = (columns - hip[0]) * along_x + (rows - hip[1]) * along_y
    share = share / (along_x ** 2 + along_y ** 2)
    share = np.clip(share, 0.0, 1.0)
    far = np.hypot(columns - (hip[0] + share * along_x), rows - (hip[1] + share * along_y))
    shoe = np.hypot(columns - foot[0], rows - foot[1])
    return solid & (rows >= cut) & ((far <= 0.75 * wide) | (shoe <= 1.3 * wide))


def _unit(point: Any) -> tuple[float, float]:
    return (float(point[0]) / _SCALE, float(point[1]) / _SCALE)


def _face_joints(joints: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Any] | None]:
    """The optional ``ears`` and ``trunk`` of an elephant, as shares (0-1) of the picture. Keys
    that are absent, or malformed, give nothing: the old behaviour."""

    ears: list[dict[str, Any]] = []
    trunk: dict[str, Any] | None = None
    try:
        for ear in joints.get("ears") or ():
            outline = [_unit(at) for at in ear["outline"]]
            if len(outline) >= 3:
                ears.append({"root": _unit(ear["root"]), "outline": outline})
        found = joints.get("trunk")
        if found:
            outline = [_unit(at) for at in found["outline"]]
            if len(outline) >= 3:
                trunk = {"root": _unit(found["root"]), "tip": _unit(found["tip"]),
                         "mouth": _unit(found["mouth"]), "outline": outline}
    except (KeyError, IndexError, TypeError, ValueError):
        return [], None
    return ears, trunk


class Rig:
    """The joints of one picture in its own pixels. ``ValueError``/``KeyError``/``TypeError``
    for joints that do not fit it."""

    def __init__(self, still: Image.Image, joints: dict[str, Any]) -> None:
        figure = still.convert("RGBA")
        width, height = figure.size
        solid = np.asarray(figure.getchannel("A")) > 127
        legs = joints["legs"]
        if len(legs) not in _TURNS:
            raise ValueError("two or four legs")
        found = []
        for leg in legs:
            hip, foot = _point(leg["hip"], width, height), _point(leg["foot"], width, height)
            wide = float(leg["width"]) * width / _SCALE
            if not (foot[1] - hip[1] > 0.04 * height and 0 < wide < 0.4 * width):
                raise ValueError("a foot is under its hip")
            hem = leg.get("hem")
            cut = hip[1] if hem is None else max(hip[1], _point(hem, width, height)[1])
            mask = _below(solid, hip, foot, cut, wide)
            if mask.sum() < 0.3 * wide * max(1.0, foot[1] - cut):
                raise ValueError("no leg is drawn there")
            found.append((hip, foot, cut, mask))
        found.sort(key=lambda item: item[1][0])
        # Legs that only show under clothing overlap as shoes, which these cuts would break.
        self.covered = all(leg.get("hem") is not None for leg in legs)

        self._pad = round(_PAD * height)
        self.size = (width + 2 * self._pad, height + self._pad)
        pixels = np.asarray(figure).copy()
        overlap = max(2, height // 40)  # the leg reaches up under the body, so no gap opens
        self._legs: list[tuple[Image.Image, tuple[float, float], float]] = []
        taken = np.zeros(solid.shape, bool)
        for hip, foot, cut, mask in found:
            row = min(height - 1, round(cut))
            whole = mask & ~taken
            top = np.flatnonzero(mask[row:row + 3].any(axis=0))
            for up in range(max(0, row - overlap), row):
                whole[up, top] = solid[up, top]
            pivot_x = float(top.mean()) if top.size else hip[0]
            self._legs.append((
                self._layer(pixels, whole), (pivot_x + self._pad, cut + self._pad), foot[1] - cut,
            ))
            taken |= mask

        self._tail: tuple[Image.Image, tuple[float, float]] | None = None
        tail = joints.get("tail")
        if tail:
            base = _point(tail["base"], width, height)
            outline = [_point(at, width, height) for at in tail["outline"]]
            drawn = Image.new("L", figure.size)
            ImageDraw.Draw(drawn).polygon(outline, fill=255)
            # A little wider than said, so no edge of the tail stays behind on the body.
            drawn = drawn.filter(ImageFilter.MaxFilter(max(3, height // 40) | 1))
            mask = (np.asarray(drawn) > 127) & solid & ~taken
            if len(outline) >= 3 and 0 < mask.sum() < 0.3 * solid.sum():
                self._tail = (
                    self._layer(pixels, mask), (base[0] + self._pad, base[1] + self._pad),
                )
                rows, columns = np.mgrid[0:height, 0:width]
                root = np.hypot(columns - base[0], rows - base[1]) <= overlap * 2
                taken |= mask & ~root
        pixels[..., 3] = np.where(taken, 0, pixels[..., 3])
        self._body = self._placed(pixels)
        self.ears, self.trunk = _face_joints(joints)
        self._eyes = []
        for eye in joints.get("eyes") or ():
            centre = _point(eye["centre"], width, height)
            radius = float(eye["radius"]) * width / _SCALE
            if 0 < radius < 0.08 * width:
                self._eyes.append(((centre[0] + self._pad, centre[1] + self._pad), radius))

    def _placed(self, pixels: np.ndarray) -> Image.Image:
        canvas = Image.new("RGBA", self.size)
        canvas.paste(Image.fromarray(pixels), (self._pad, self._pad))
        return canvas

    def _layer(self, pixels: np.ndarray, mask: np.ndarray) -> Image.Image:
        part = pixels.copy()
        part[..., 3] = np.where(mask, part[..., 3], 0)
        return self._placed(part).convert("RGBa")

    def _wagged(self, angle: float) -> Image.Image:
        frame = Image.new("RGBA", self.size)
        if self._tail is not None:
            layer, base = self._tail
            frame.alpha_composite(layer.rotate(
                math.degrees(angle), Image.Resampling.BICUBIC, center=base,
            ).convert("RGBA"))
        return frame

    def _blinked(self, frame: Image.Image) -> Image.Image:
        pixels = np.asarray(frame).copy()
        rows, columns = np.mgrid[0:pixels.shape[0], 0:pixels.shape[1]]
        lids = []
        for (x, y), radius in self._eyes:
            far = np.hypot(columns - x, rows - y)
            around = (far > 1.6 * radius) & (far <= 2.4 * radius) & (pixels[..., 3] > 127)
            inside = (far <= 1.35 * radius) & (pixels[..., 3] > 127)
            if not around.any() or not inside.any():
                continue
            skin = np.median(pixels[around][:, :3], axis=0)
            dark = pixels[inside][:, :3]
            lid = np.median(dark[dark.sum(axis=1) <= np.percentile(dark.sum(axis=1), 25)], axis=0)
            pixels[inside, :3] = skin.astype(np.uint8)
            lids.append((x, y, radius, tuple(int(v) for v in lid)))
        shut = Image.fromarray(pixels)
        draw = ImageDraw.Draw(shut)
        for x, y, radius, colour in lids:
            draw.arc(
                (x - radius, y - radius, x + radius, y + 0.6 * radius), 20, 160,
                fill=(*colour, 255), width=max(2, round(radius / 3)),
            )
        return shut

    def walk(self) -> list[Image.Image]:
        """The stepping frames; none for covered legs, which are left to the straight walk."""

        if self.covered:
            return []
        frames = []
        for number in range(_FRAMES):
            frame = self._wagged(_WAG * math.sin(2 * math.pi * number / _FRAMES))
            for (layer, pivot, length), turn in reversed(list(zip(
                self._legs, _TURNS[len(self._legs)], strict=True,
            ))):
                phase = 2 * math.pi * (number / _FRAMES + turn)
                frame.alpha_composite(layer.rotate(
                    math.degrees(_SWING) * math.sin(phase), Image.Resampling.BICUBIC,
                    center=pivot, translate=(0, -_LIFT * length * max(0.0, math.cos(phase))),
                ).convert("RGBA"))
            frame.alpha_composite(self._body)
            frames.append(frame)
        return frames

    def idle(self) -> list[Image.Image]:
        """Standing: the tail sways twice in four seconds and the eyes shut once."""

        frames = []
        for number in range(_IDLE):
            frame = self._wagged(_WAG * math.sin(4 * math.pi * number / _IDLE))
            for layer, _pivot, _length in reversed(self._legs):
                frame.alpha_composite(layer.convert("RGBA"))
            frame.alpha_composite(self._body)
            frames.append(self._blinked(frame) if number in _BLINKS else frame)
        return frames

    def onto(self, frames: list[Image.Image], at: tuple[int, int], size: tuple[int, int],
             ) -> list[Image.Image]:
        """The frames on a canvas where the unpadded picture's corner lies at ``at``."""

        grown = (size[0] + 2 * self._pad, size[1] + self._pad)
        placed = []
        for frame in frames:
            canvas = Image.new("RGBA", grown)
            canvas.paste(frame, at)
            placed.append(canvas)
        return placed


__all__ = ["Rig"]
