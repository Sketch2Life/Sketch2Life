"""Which way a drawn person looks: a face drawn from the side shows one eye, and that eye sits
towards the front of the head. A face drawn from the front shows two, or one in its middle.

A person drawn from the side who walks the other way would walk backwards; the renderer turns
such a drawing round while it walks, as it does for an animal.
"""

from __future__ import annotations

from typing import Final

from PIL import Image, ImageChops, ImageFilter

from sketch2life.infrastructure.story_video.layers.core.cutout import _labelled, _measured
from sketch2life.infrastructure.story_video.layers.core.parts import binary

_DARK: Final = 125  # an eye is drawn darker than this in every colour
_SMALLEST: Final = 0.002  # an eye holds at least this share of the head's pixels
_LARGEST: Final = 0.04  # and at most this share: hair and a hat are larger
_ROUND: Final = (0.45, 2.2)  # an eye's box: width over height
_FULL: Final = 0.45  # an eye fills at least this share of its box
_ALONE: Final = 0.06  # around an eye is the face: at most this share of dark pixels
_ASIDE: Final = 0.1  # the one eye of a side view is this far from the middle (of the width)


def drawn_profile(subject: Image.Image, head: Image.Image) -> str | None:
    """``"left"`` or ``"right"`` when the head is drawn from the side, else ``None``.

    ``subject`` is the cut drawing and ``head`` the mask of its head, over the same box.
    """

    head = binary(head if head.size == subject.size else head.resize(subject.size))
    box = head.getbbox()
    if box is None:
        return None
    red, green, blue = subject.convert("RGB").split()
    lightest = ImageChops.lighter(ImageChops.lighter(red, green), blue)
    dark = ImageChops.darker(lightest.point([255] * _DARK + [0] * (256 - _DARK)), head)
    # A scribbled eye is one dot: the gaps between its strokes close.
    dark = dark.filter(ImageFilter.MaxFilter(5))
    whole = head.histogram()[255]
    eyes: list[float] = []
    for runs in _labelled(dark):
        blob = _measured(runs)
        left, top, right, bottom = blob.box
        wide, high = right - left, bottom - top
        if not _SMALLEST * whole <= blob.area <= _LARGEST * whole:
            continue
        if not _ROUND[0] <= wide / high <= _ROUND[1] or blob.area < _FULL * wide * high:
            continue
        # Hair and a hat break into dots too, but next to more hair; an eye lies alone.
        around = (left - wide, top - high, right + wide, bottom + high)
        near = dark.crop(around).histogram()[255] - dark.crop(blob.box).histogram()[255]
        if near > _ALONE * 8 * wide * high:
            continue
        eyes.append(blob.centre[0])
    if len(eyes) != 1:
        return None
    aside = (eyes[0] - (box[0] + box[2]) / 2) / (box[2] - box[0])
    if abs(aside) < _ASIDE:
        return None
    return "left" if aside < 0 else "right"


__all__ = ["drawn_profile"]
