"""How the drawn subject stands out from its place: sizing, closed slits, a pale rim and backing where its crayon is close to the place's colour."""

from __future__ import annotations

import colorsys
from collections.abc import Sequence
from typing import Final

from PIL import Image, ImageChops, ImageFilter, ImageOps, ImageStat

from sketch2life.infrastructure.story_video.layers.core.art import SubjectArt
from sketch2life.infrastructure.story_video.layers.core.render_shared import _ease

_ALIKE_HUE: Final = 25.0  # degrees: a crayon nearer than this to the hue of its place sinks in
_SAME_HUE: Final = 12.0  # degrees: this near, it gets the whole pale edge
_COLOURED_PLACE: Final = 0.08  # saturation: a greyer place leaves every crayon colour standing out
_RIM_WIDTH: Final = 7  # pixels at 960 wide, both sides together: the pale edge's width
_RIM_STRENGTH: Final = 0.9
_SOFT_BACKING: Final = 0.3  # of the backing's strength, all round: a hint, no sticker edge
_THIN_BACKING: Final = 0.6
_MAX_WIDTH: Final = 0.52  # the subject's largest share of the frame
_MAX_HEIGHT: Final = 0.60
# A four-legged drawing that only stands still is never a still picture: its tail swings gently,
# it breathes, and now and then its head twitches, which moves the ears.
_SLIT: Final = 0.007  # of the frame's width: slits of paper this narrow stay paper
_BACKING_PAD: Final = 10  # room round the drawing for the pale backing
_RAMP_MS: Final = 300
_PAPER: Final = (255, 250, 236)  # the pale of the paper a drawing is parted from its place with


def _hue_alike(subject: Image.Image, place: Sequence[float]) -> float:
    """How much the crayon of a drawing has the hue of a clearly coloured place (a blue plane
    in a blue sky): 1 within ``_SAME_HUE`` degrees, 0 from ``_ALIKE_HUE`` degrees apart, and 0 for a
    grey place, on which a coloured drawing always shows."""

    drawn = subject.getchannel("A").point(lambda value: 255 if value > 128 else 0)
    rgb = subject.convert("RGB")
    spread = ImageChops.subtract(
        ImageChops.lighter(ImageChops.lighter(*rgb.split()[:2]), rgb.split()[2]),
        ImageChops.darker(ImageChops.darker(*rgb.split()[:2]), rgb.split()[2]),
    )
    crayon = ImageChops.darker(drawn, spread.point(lambda value: 255 if value > 40 else 0))
    if crayon.getbbox() is None:
        return 0.0
    hue_of = colorsys.rgb_to_hsv
    drawn_hue, _, _ = hue_of(*(c / 255 for c in ImageStat.Stat(rgb, crayon).median[:3]))
    place_hue, place_saturation, _ = hue_of(*(c / 255 for c in place[:3]))
    if place_saturation < _COLOURED_PLACE:
        return 0.0
    apart = abs(drawn_hue - place_hue) * 360
    apart = min(apart, 360 - apart)
    return min(max((_ALIKE_HUE - apart) / (_ALIKE_HUE - _SAME_HUE), 0.0), 1.0)


def _rim(alpha: Image.Image, strength: float, unit: float) -> Image.Image:
    """The mask of a pale edge, ``_BACKING_PAD`` wider than the drawing on each side, that
    parts a drawing from a place of its own colour: a crayon line of paper round it."""

    wide = ImageOps.expand(alpha, _BACKING_PAD, 0).point(lambda value: 255 if value > 128 else 0)
    grow = max(3, round(_RIM_WIDTH * unit)) | 1
    edge = wide.filter(ImageFilter.MaxFilter(grow)).filter(ImageFilter.GaussianBlur(unit))
    return edge.point(lambda value: round(value * strength * _RIM_STRENGTH))


_OWN_COLOUR: Final = 0.6  # of its crayon's colour in the pale under its body: never paper white


def _body_tint(subject: Image.Image) -> tuple[int, int, int]:
    """The pale colour laid under the drawing's own body where it gets a pale edge: paper with a
    share of the drawing's crayon in it, so a lightly hatched body keeps the child's colour and
    is not washed out to white."""

    drawn = subject.getchannel("A").point(lambda value: 255 if value > 128 else 0)
    if drawn.getbbox() is None:
        return _PAPER
    crayon = ImageStat.Stat(subject.convert("RGB"), drawn).median[:3]
    mixed = [round(p + (c - p) * _OWN_COLOUR) for p, c in zip(_PAPER, crayon, strict=True)]
    return (mixed[0], mixed[1], mixed[2])


def _body_of(rim: Image.Image, alpha: Image.Image, unit: float) -> Image.Image:
    """The part of ``rim`` that lies under the drawing's body (its hatching closed), not round
    it."""

    reach = max(3, round(_RIM_WIDTH * unit)) | 1
    wide = ImageOps.expand(alpha, _BACKING_PAD, 0).point(lambda value: 255 if value > 128 else 0)
    body = wide.filter(ImageFilter.MaxFilter(reach)).filter(ImageFilter.MinFilter(reach))
    return ImageChops.darker(rim, body.filter(ImageFilter.GaussianBlur(unit)))


def _pale_backing(alpha: Image.Image, strength: float, unit: float) -> Image.Image:
    """The mask of the pale backing under a drawing, ``_BACKING_PAD`` wider than it on each side:
    barely there round all of it, and clearer only round thin strokes that stand apart from the
    body, such as antennae.
    """

    wide = ImageOps.expand(alpha, _BACKING_PAD, 0)
    soft = wide.filter(ImageFilter.MaxFilter(5)).filter(
        ImageFilter.GaussianBlur(max(2.0, 4 * unit))
    ).point(lambda value: round(min(255, value * 1.6) * strength * _SOFT_BACKING))
    # A scribbled area is one body: close its gaps, then keep what is broad.
    body = wide.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.MinFilter(9))
    broad = body.filter(ImageFilter.MinFilter(9)).filter(ImageFilter.MaxFilter(13))
    thin = ImageChops.subtract(wide, broad).filter(ImageFilter.MaxFilter(5)).filter(
        ImageFilter.GaussianBlur(max(1.0, 1.5 * unit))
    ).point(lambda value: round(min(255, value * 1.5) * _THIN_BACKING))
    return ImageChops.lighter(soft, thin)


def _window(ms: float, start: int, end: int, ramp: int = _RAMP_MS) -> float:
    """0 outside a time window, 1 inside it, eased over ``ramp`` at both ends."""

    return _ease((ms - start + ramp) / ramp) * _ease((end + ramp - ms) / ramp)


def _held(low: float, high: float, least: float, most: float) -> int:
    """The shift that brings the span ``low..high`` inside ``least..most`` (centred if too long)."""

    if high - low > most - least:
        return round((least + most) / 2 - (low + high) / 2)
    return round(max(least - low, 0) + min(most - high, 0))


def sized_subject(art: SubjectArt, size: tuple[int, int], scale: float = 1.0) -> Image.Image:
    width, height = size
    scale *= min(width * _MAX_WIDTH / art.image.width, height * _MAX_HEIGHT / art.image.height)
    shown = art.image.resize(
        (max(1, round(art.image.width * scale)), max(1, round(art.image.height * scale))),
        Image.Resampling.LANCZOS,
    )
    return shown


def _gaps_closed(subject: Image.Image, frame_width: int) -> Image.Image:
    """``subject`` with the narrow slits between its drawn parts (between an ear and the head,
    say) closed in the colours round them: cut out, the picture behind would show through them
    in bits, and paper there would be a white speck."""

    reach = max(3, round(_SLIT * frame_width)) | 1
    solid = subject.getchannel("A").point(lambda value: 255 if value >= 128 else 0)
    closed = solid.filter(ImageFilter.MaxFilter(reach)).filter(ImageFilter.MinFilter(reach))
    # Only a slit deep inside the shape: a shallow notch along the outline stays as drawn.
    inner = closed.filter(ImageFilter.MinFilter(reach))
    slits = ImageChops.darker(ImageChops.subtract(closed, solid), inner)
    if slits.getbbox() is None:
        return subject
    # The crayon round the slit, not its dark outline: the slit takes the colour of the fill.
    crayon = subject.copy()
    crayon.putalpha(ImageChops.darker(
        subject.getchannel("A"), subject.convert("L").point(lambda value: 255 if value >= 90 else 0)
    ))
    near = crayon.convert("RGBa").filter(ImageFilter.BoxBlur(reach)).convert("RGBA")
    near.putalpha(255)
    filled = subject.copy()
    filled.paste(near, (0, 0), slits)
    return filled
