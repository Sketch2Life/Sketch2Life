"""The child's drawing opening into the scene behind it."""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Final

from PIL import Image, ImageChops, ImageDraw, ImageFilter

INTRO_MS: Final = 5_000
_PAPER: Final = (252, 250, 244)
_ROOM: Final = 24.0  # round the drawn subject, so none of its edge is left on the paper
_TOP_ROOM: Final = 0.03  # the flying subject keeps this much of the height clear above it


def _ease(value: float) -> float:
    value = min(max(value, 0.0), 1.0)
    return value * value * (3.0 - 2.0 * value)


@dataclass
class DrawingOpening:
    duration_ms: int
    card: Image.Image | None = None
    card_box: tuple[float, float, float, float] = (0.2, 0.3, 0.8, 0.8)
    _card_plate: tuple[Image.Image, tuple[float, float, float, float]] | None = field(
        default=None, init=False,
        repr=False,
    )

    @property
    def intro_ms(self) -> float:
        return 0.0 if self.card is None else min(INTRO_MS, self.duration_ms * 0.84)

    def introducing(self, ms: float) -> bool:
        return ms < self.intro_ms

    # -- the drawing comes to life -----------------------------------------------------------

    def _plate(
        self, size: tuple[int, int]
    ) -> tuple[Image.Image, tuple[float, float, float, float]]:
        """The child's drawing on a table, and where its subject lies on the frame."""

        if self._card_plate is None:
            assert self.card is not None
            width, height = size
            card = self.card.convert("RGB")
            cover = max(width / card.width, height / card.height)
            table = (
                card.resize(
                    (math.ceil(card.width * cover), math.ceil(card.height * cover)),
                    Image.Resampling.BILINEAR,
                )
                .crop((0, 0, width, height))
                .filter(ImageFilter.GaussianBlur(26))
            )
            table = table.point(lambda value: round(value * 0.6))
            fit = min(width * 0.86 / card.width, height * 0.9 / card.height)
            shown = card.resize(
                (max(1, round(card.width * fit)), max(1, round(card.height * fit))),
                Image.Resampling.LANCZOS,
            )
            left, top = (width - shown.width) // 2, (height - shown.height) // 2
            table.paste(shown, (left, top))
            box = self.card_box
            self._card_plate = (
                table,
                (
                    left + box[0] * shown.width,
                    top + box[1] * shown.height,
                    left + box[2] * shown.width,
                    top + box[3] * shown.height,
                ),
            )
        return self._card_plate

    def _rubbed_out(self, size: tuple[int, int], swept: float) -> Image.Image:
        """The plate with the drawn subject gone to paper above the line ``swept`` down to."""

        plate, box = self._plate(size)
        if swept <= 0:
            return plate.copy()
        left, top, right, bottom = box
        top, bottom = top - _ROOM, bottom + _ROOM
        mask = Image.new("L", size, 0)
        ImageDraw.Draw(mask).rounded_rectangle(
            (left - _ROOM, top, right + _ROOM, bottom), radius=30, fill=255)
        mask = mask.filter(ImageFilter.GaussianBlur(14))
        if swept < 1:  # a hard edge: below it the drawing is whole, above it there is only paper
            line = max(0, round(top + (bottom - top) * swept))
            mask.paste(0, (0, line, size[0], size[1]))
        return Image.composite(Image.new("RGB", size, _PAPER), plate, mask)

    def intro(
        self,
        world: Image.Image,
        layer: Image.Image,
        x: int,
        y: int,
        ms: float,
        *,
        grounded: bool = False,
        turn: Callable[[Image.Image, float], Image.Image] | None = None,
    ) -> tuple[Image.Image, Image.Image, int, int]:
        """The picture and the subject at one moment of the opening.

        The world opens in a circle round the subject, so the paper never lies over the scene as
        a see-through sheet. A ``grounded`` subject (a train on its rails) has come down to its
        place before the world opens, so it stands there from the first frame of the scene.
        """

        size = world.size
        total = self.intro_ms
        share = ms / total
        _plate, box = self._plate(size)
        fly = _ease((share - 0.3) / 0.2) if grounded else _ease((share - 0.5) / 0.5)
        opening = _ease((share - 0.5) / 0.42)
        swept = _ease((share - 0.23) / 0.15)
        picture = self._rubbed_out(size, swept)
        solid = layer.getchannel("A").getbbox() or (0, 0, layer.width, layer.height)
        drawn = layer.crop(solid)
        home_w, home_h = box[2] - box[0], box[3] - box[1]
        start_wide = min(home_w, home_h * drawn.width / max(drawn.height, 1))
        wide = start_wide + (drawn.width - start_wide) * fly
        tall = wide * drawn.height / max(drawn.width, 1)
        start = ((box[0] + box[2]) / 2, box[3] - (start_wide * drawn.height / drawn.width) / 2)
        end = (x + (solid[0] + solid[2]) / 2, y + (solid[1] + solid[3]) / 2)
        cx = start[0] + (end[0] - start[0]) * fly
        hop = 0.0 if grounded else 0.16
        cy = start[1] + (end[1] - start[1]) * fly - size[1] * hop * math.sin(math.pi * fly)
        if opening > 0:
            radius = opening * math.hypot(*size)
            mask = Image.new("L", size, 0)
            ImageDraw.Draw(mask).ellipse(
                (cx - radius, cy - radius, cx + radius, cy + radius), fill=255
            )
            picture = Image.composite(world, picture, mask.filter(ImageFilter.GaussianBlur(4)))
            if opening < 1:
                ImageDraw.Draw(picture).ellipse(
                    (cx - radius, cy - radius, cx + radius, cy + radius),
                    outline=(255, 214, 70),
                    width=10,
                )
        moved = drawn.resize((max(1, round(wide)), max(1, round(tall))), Image.Resampling.BICUBIC)
        if turn is not None:  # it looks round as it comes down to its place
            moved = turn(moved, (share - 0.36) / 0.58)
        # The arc never lifts a tall subject (a rider on a bicycle) out over the top edge.
        cy = max(cy, _TOP_ROOM * size[1] + moved.height / 2)
        left, top = round(cx - moved.width / 2), round(cy - moved.height / 2)
        # A wipe, never a fade: the new figure shows only where the drawing has already gone,
        # so the two are never seen through each other.
        if swept < 1:
            line = round(box[1] - _ROOM + (box[3] - box[1] + 2 * _ROOM) * swept)
            alpha = moved.getchannel("A")
            alpha.paste(0, (0, max(0, min(moved.height, line - top)), moved.width, moved.height))
            moved.putalpha(alpha)
            if swept > 0:
                ImageDraw.Draw(picture).line(
                    (box[0] - _ROOM, line, box[2] + _ROOM, line), fill=(255, 214, 70), width=8)
        glow = _ease((share - 0.15) / 0.2) * (1.0 - _ease((share - 0.7) / 0.25))
        if glow > 0:
            beat = 0.8 + 0.2 * math.sin(ms / 90)
            halo = Image.new("L", size, 0)
            halo.paste(moved.getchannel("A"), (left, top))
            halo = halo.filter(ImageFilter.MaxFilter(15)).filter(ImageFilter.GaussianBlur(18))
            inside = Image.new("L", size, 0)
            inside.paste(moved.getchannel("A"), (left, top))
            # A glow round the subject, not over it: its colours stay seen.
            halo = ImageChops.subtract(halo, inside.point(lambda value: round(value * 0.8)))
            halo = halo.point(lambda value: min(255, round(value * 1.6 * glow * beat)))
            picture.paste((255, 214, 60), (0, 0), halo)
            _sparks(picture, (cx, cy), (moved.width, moved.height), ms, glow)
        return picture, moved, left, top

def _sparks(
    picture: Image.Image,
    centre: tuple[float, float],
    size: tuple[int, int],
    ms: float,
    strength: float,
) -> None:
    draw = ImageDraw.Draw(picture)
    for index in range(14):
        life = (ms / 1400 + index / 14) % 1.0
        angle = index * 2.4
        x = centre[0] + math.cos(angle) * (size[0] * 0.55 + life * 90)
        y = centre[1] + math.sin(angle) * (size[1] * 0.6 + life * 70)
        radius = 11 * (1.0 - life) * strength + 2
        points = []
        for point in range(10):
            turn = -math.pi / 2 + point * math.pi / 5
            reach = radius if point % 2 == 0 else radius * 0.42
            points.append((x + reach * math.cos(turn), y + reach * math.sin(turn)))
        draw.polygon(points, fill=(255, 214, 70))
