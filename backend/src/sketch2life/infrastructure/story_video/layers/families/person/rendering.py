"""Holding traits of the layer renderer: things held in a hand or mouth, picked up and carried."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING, Final

from PIL import Image, ImageFilter

from sketch2life.infrastructure.story_video.layers.core.setting import Placed

if TYPE_CHECKING:
    from sketch2life.infrastructure.story_video.layers.scene.renderer import LayerRenderer



# Under each foot on the ground a spot this dark (alpha); gone when the foot is this many
# pixels up.
_MOUTH_BAND: Final = 0.15  # of the subject's width, at its front: where its mouth is
_MOUTH_LOW: Final = 0.6  # of its height from the top: the mouth is no lower than this
_CARRIED_TALL: Final = 0.25  # of its height: what it carries is no taller
_HAND_TALL: Final = 0.2  # of a person's height: what it carries in a hand is no smaller
_HAND_MOST: Final = 0.3  # nor taller than this, however large its head is drawn
_HELD_OUT: Final = -0.3  # of the thing's width past the face front; below zero: between the jaws
_HELD_UP: Final = 0.2  # of the thing's height, above the chin: it is held in the mouth
_HAND_LOW: Final = 0.55  # of a person's height from the top: where the hanging hands are
_HAND_OVER: Final = 0.35  # of the thing's width it lies over the side of the body (in the hand)


def _mouth_at(
    self: LayerRenderer, layer: Image.Image, at: tuple[int, int],
) -> tuple[float, float] | None:
    """Where the subject's mouth is in the frame: the front of its body without whiskers and
    other thin strokes, as low as its chin.
    """

    setting = self._setting
    assert setting is not None
    solid = layer.getchannel("A").point(lambda value: 255 if value > 128 else 0)
    solid = solid.filter(ImageFilter.MinFilter(5)).filter(ImageFilter.MaxFilter(5))
    box = solid.getbbox()
    if box is None:
        return None
    left, top, right, bottom = box
    band = max(1, round(_MOUTH_BAND * (right - left)))
    leftward = setting.mirrored
    front = (left, top, left + band, bottom) if leftward else (right - band, top, right, bottom)
    face = solid.crop(front).getbbox()
    chin = min(top + (face[3] if face else 0), top + round(_MOUTH_LOW * (bottom - top)))
    return at[0] + (left if leftward else right), at[1] + chin


def _held_of(self: LayerRenderer, thing: Placed, layer: Image.Image) -> Image.Image:
    """``thing`` at the size the subject carries it: no taller than a share of the subject.
    Kept once worked out, so it is the same size on the ground and in the mouth.
    """

    held = self._held.get(thing.name)
    if held is None:
        box = layer.getchannel("A").point(lambda value: 255 if value > 128 else 0).filter(
            ImageFilter.MinFilter(5)
        ).filter(ImageFilter.MaxFilter(5)).getbbox()
        prop = thing.picture
        tall = max(8, round(_CARRIED_TALL * (box[3] - box[1]))) if box else prop.height
        person = self._family == "person"
        if box and person:
            # Held in the hand, what is drawn of it (not its empty margin) is big enough to
            # read: as tall as the person's own head where the drawing tells it, and never
            # less than a share of the person.
            seen = prop.getchannel("A").getbbox() or (0, 0, *prop.size)
            share = prop.height / (seen[3] - seen[1])
            high = box[3] - box[1]
            hand = _HAND_TALL * high
            head = self._head_box(layer)
            if head is not None:
                hand = min(max(head[3] - head[1], hand), _HAND_MOST * high)
            tall = max(8, round(hand * share))
        if prop.height != tall and (prop.height > tall or person):
            prop = prop.resize(
                (max(1, round(prop.width * tall / prop.height)), tall),
                Image.Resampling.LANCZOS,
            )
        held = self._held[thing.name] = prop
    return held


def _lying_as_held(self: LayerRenderer, thing: Placed, layer: Image.Image) -> Placed:
    """A thing the subject picks up, lying at the size it will be carried at, its foot and
    middle where they were.
    """

    held = self._held_of(thing, layer)
    if held.size == thing.picture.size:
        return thing
    corner = (round(thing.corner[0] + (thing.picture.width - held.width) / 2),
              thing.corner[1] + thing.picture.height - held.height)
    return replace(thing, picture=held, corner=corner)


def _picked_up(
    self: LayerRenderer, thing: Placed, middle: float, layer: Image.Image, at: tuple[int, int],
) -> bool:
    """Whether the subject's mouth (its pose ``layer`` drawn at ``at``) has come to
    ``middle``, the middle of ``thing``: from then on it carries it (decided anew for each
    frame, so a frame shown alone is drawn as in the whole video).
    """

    setting = self._setting
    assert setting is not None
    mouth = self._mouth_at(layer, at)
    if mouth is None:
        return False
    reached = mouth[0] <= middle if setting.mirrored else mouth[0] >= middle
    if reached:
        self._taken.add(thing.name)
    else:
        self._taken.discard(thing.name)
    return reached


def _carried(
    self: LayerRenderer, picture: Image.Image, layer: Image.Image, at: tuple[int, int],
) -> None:
    """What the subject carries, held at its mouth: the front of its body, as low as its
    chin. Whiskers and other thin strokes do not count as the front.
    """

    setting = self._setting
    assert setting is not None
    solid = layer.getchannel("A").point(lambda value: 255 if value > 128 else 0)
    solid = solid.filter(ImageFilter.MinFilter(5)).filter(ImageFilter.MaxFilter(5))
    box = solid.getbbox()
    if box is None:
        return
    left, top, right, bottom = box
    band = max(1, round(_MOUTH_BAND * (right - left)))
    leftward = setting.mirrored
    front = (left, top, left + band, bottom) if leftward else (right - band, top, right, bottom)
    face = solid.crop(front).getbbox()
    chin = top + (face[3] if face else 0)
    chin = min(chin, top + round(_MOUTH_LOW * (bottom - top)))
    edge = left if leftward else right
    outward = -1 if leftward else 1
    person = self._family == "person"
    for thing in setting.things:
        if not (thing.carried or (thing.picked and thing.name in self._taken)):
            continue
        held = self._held_of(thing, layer)
        if person:
            # A person holds it in the hand that hangs at the side, not at the mouth.
            centre = (at[0] + edge + outward * (0.5 - _HAND_OVER) * held.width,
                      at[1] + top + _HAND_LOW * (bottom - top))
        else:
            centre = (at[0] + edge + outward * _HELD_OUT * held.width,
                      at[1] + chin - _HELD_UP * held.height)
        picture.paste(
            held, (round(centre[0] - held.width / 2), round(centre[1] - held.height / 2)), held,
        )
