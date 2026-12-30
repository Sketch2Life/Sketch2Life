"""Things made of the library's own painted wood: a piece of plank, and the small table that a
cook's pot stands on so that what stirs it dips in behind its front wall."""

from __future__ import annotations

from typing import Final

from PIL import Image, ImageDraw

from sketch2life.infrastructure.story_video.layers.core.picture_library import PictureLibrary

_INK: Final = (38, 32, 34, 255)
_CLEAR_FROM: Final = 0.8  # of the painted counter's width: nothing stands on it from here on
# The library's pot, in shares of its picture: its opening (left, top, right, bottom).
_OPENING: Final = (0.165, 0.03, 0.87, 0.165)
_TABLE_WIDE: Final = 1.42  # of the pot's width
_BOARD: Final = 0.085  # of the pot's height
_LEGS: Final = 0.2


def planks(size: tuple[int, int], *, upright: bool = False) -> Image.Image | None:
    """A piece of the painted wood of the kitchen counter's clear end, or ``None``."""

    counter = PictureLibrary().foreground("kitchen")
    if counter is None:
        return None
    left = round(_CLEAR_FROM * counter.width)
    box = counter.getchannel("A").crop((left, 0, counter.width, counter.height)).getbbox()
    if box is None or box[2] - box[0] < 12 or box[3] - box[1] < 12:
        return None
    wood = counter.crop((left + box[0] + 4, box[1] + 4, left + box[2] - 4, box[3] - 4))
    if upright:
        wood = wood.rotate(90, expand=True)
    return wood.resize(size, Image.Resampling.LANCZOS)


def pot_on_table(pot: Image.Image) -> tuple[Image.Image, Image.Image, tuple[int, int]] | None:
    """``pot`` on a small wooden table: the whole of it, the part in front of what is in the pot,
    and where the pot's own corner lies on them. ``None`` when the library has no wood."""

    wide, tall = round(pot.width * _TABLE_WIDE), pot.height
    board, long = max(4, round(_BOARD * tall)), max(4, round(_LEGS * tall))
    leg = max(4, round(0.09 * tall))
    top, post = planks((wide, board)), planks((leg, long), upright=True)
    if top is None or post is None:
        return None
    whole = Image.new("RGBA", (wide, tall + board + long), (0, 0, 0, 0))
    draw = ImageDraw.Draw(whole)
    rests = tall - max(1, round(0.02 * tall))  # the stove's feet stand on the board, not over it
    for x in (round(0.07 * wide), round(0.93 * wide) - leg):
        whole.alpha_composite(post, (x, rests + board))
        draw.rectangle((x, rests + board, x + leg - 1, rests + board + long - 1), outline=_INK)
    whole.alpha_composite(top, (0, rests))
    draw.rectangle((0, rests, wide - 1, rests + board - 1), outline=_INK)
    corner = ((wide - pot.width) // 2, 0)
    whole.alpha_composite(pot, corner)
    # Before what is in the pot: all but the opening and the far rim over it.
    scale = 4
    clear = Image.new("L", (pot.width * scale, tall * scale), 0)
    left, high, right, low = (
        share * side * scale for share, side in zip(
            _OPENING, (pot.width, tall, pot.width, tall), strict=True))
    shape = ImageDraw.Draw(clear)
    shape.ellipse((left, high, right, low), fill=255)
    shape.rectangle((left, 0, right, (high + low) / 2), fill=255)
    before = whole.copy()
    gone = clear.resize(pot.size, Image.Resampling.LANCZOS)
    before.paste((0, 0, 0, 0), corner, gone)
    return whole, before, corner


__all__ = ["planks", "pot_on_table"]
