"""Holding traits of the layer renderer: things held in a hand or mouth, picked up and carried."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING, Final

from PIL import Image, ImageFilter

from sketch2life.domain.layer_moves import HOME_X
from sketch2life.domain.layer_scene import LayerScene
from sketch2life.infrastructure.story_video.layers.core.picture_library import current_subject
from sketch2life.infrastructure.story_video.layers.core.setting import Placed
from sketch2life.infrastructure.story_video.layers.families.person import held, poses
from sketch2life.infrastructure.story_video.layers.scene.gestures import (
    amount_at,
    lets_go_at,
)

if TYPE_CHECKING:
    from sketch2life.infrastructure.story_video.layers.families.person.auto_person import (
        AutoPersonRig,
    )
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
_BEFORE: Final = ("vase_stands", held.CARROT)  # drawn over the person, not behind it
_CONTAINERS: Final = ("basket", "vegetables")  # what a thing picked is put in, if it stands there
_FALLS_MS: Final = 340.0  # a thing let go of is in it this long after
_HOP: Final = 0.05  # of a person's height: how far it goes up first
_SUNK: Final = 0.42  # of the container's height from its top: as deep the thing comes to lie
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


def _stood_anchor(
    self: LayerRenderer, scene: LayerScene, limit: float, driver: AutoPersonRig | None,
) -> None:
    """Where the things a person's hand comes to stand in this scene (a flower that grows until
    it is picked, the vase a flower is put in): at the hand, as it will be when it takes or puts.
    Worked out once for a scene by posing the person at that moment, before the frame is drawn;
    its walk is left as it was. A vase put down in a scene before stands where a person at home
    in the picture reaches, which is where it was put."""

    setting = self._setting
    if setting is None or getattr(self, "_stood_for", None) is setting:
        return
    self._stood_for = setting
    self._stood = {}
    if driver is None:
        return
    spans = {name: (start, end) for start, end, name in setting.gestures}
    # The frame draws a walker no taller than its walk's height: the hand is where that puts it.
    small = 1.0
    walks_tall: float | None = getattr(self, "_walker_height", None)
    if walks_tall is not None:
        small = min(1.0, walks_tall / max(1, self._subject.height))
    wanted: dict[str, float] = {}
    if "flower_grows" in spans:
        wanted["flower_grows"] = spans["flower_grows"][1]  # the hand is down at it
    if "hose_lies" in spans:
        wanted["hose_lies"] = spans["hose_lies"][1]  # where it stands when the hose is up
    if "vase_stands" in spans:
        put = spans.get("vase_full", (0, 0))[0]
        if put > 0:
            wanted["vase_stands"] = put
        else:
            kept, told = driver.walk_state, driver.told
            driver.told = {"put": 1.0}
            layer = driver.frame(0.0, 0.0)
            driver.walk_state, driver.told = kept, told
            box = layer.getchannel("A").getbbox() or (0, 0, *layer.size)
            side = -1.0 if self._turned(scene, 0.0) else 1.0
            home = (1.0 - HOME_X if setting.mirrored else HOME_X) * self.size[0]
            floor = setting.backdrop.ground_y * self.size[1]
            self._stood["vase_stands"] = (
                home + side * (driver.hand[0] - layer.width / 2) * small,
                floor - (box[3] - driver.hand[1]) * small, floor, float(driver.size[1]) * small,
            )
    let_go = lets_go_at(setting.gestures)
    if let_go is not None and self._put_in() is not None:
        wanted[held.CARROT] = let_go
    for name, at_ms in wanted.items():
        kept = driver.walk_state
        layer, x, y, _corner = self._pose(scene, float(at_ms), limit)
        driver.walk_state = kept
        box = layer.getchannel("A").getbbox() or (0, 0, *layer.size)
        hand = driver.hand
        centre, sole = x + layer.width / 2, float(y + box[3])
        self._stood[name] = (
            centre + (hand[0] - layer.width / 2) * small, sole - (box[3] - hand[1]) * small,
            sole, float(driver.size[1]) * small,
        )


def _put_in(self: LayerRenderer) -> Placed | None:
    """The thing of this place that what a person picks standing is put in, or ``None``."""

    setting = self._setting
    if setting is None or not poses.picks_standing(current_subject()):
        return None
    return next((thing for name in _CONTAINERS for thing in setting.things
                 if thing.name == name and not thing.carried), None)


def _let_go(self: LayerRenderer, ms: float) -> float:
    """1 from when the hand has let go of what it picked, over what that is put in."""

    setting = self._setting
    at = None if setting is None else lets_go_at(setting.gestures)
    return float(at is not None and ms >= at and self._put_in() is not None)


def _falls_in(
    self: LayerRenderer, picture: Image.Image, since: float,
    hand: tuple[float, float], tall: float,
) -> None:
    """The thing let go of ``since`` milliseconds ago: it goes in a small bow from the hand into
    the container and lies there, its lower part behind the rim."""

    box = self._put_in()
    setting = self._setting
    if box is None or setting is None or since < 0:
        return
    thing, grip = held.picture(held.CARROT, tall)
    if not setting.mirrored:
        thing = thing.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        grip = (thing.width - grip[0], grip[1])
    share = min(since / _FALLS_MS, 1.0)
    rim = box.corner[1] + _SUNK * box.picture.height
    ends = (box.corner[0] + box.picture.width / 2 - thing.width / 2, rim - 0.55 * thing.height)
    begins = (hand[0] - grip[0], hand[1] - grip[1])
    left = begins[0] + (ends[0] - begins[0]) * share
    top = begins[1] + (ends[1] - begins[1]) * share**2 - 4 * _HOP * tall * share * (1 - share)
    seen = thing.height if share < 0.6 else min(thing.height, max(0, round(rim - top)))
    if seen > 0:
        thing = thing.crop((0, 0, thing.width, seen))
        picture.paste(thing, (round(left), round(top)), thing)


def _stood_drawn(
    self: LayerRenderer, picture: Image.Image, ms: float, *, before: bool = False,
) -> None:
    """Draw what stands where the person's hand comes to it (``_stood_anchor``): under the
    person the flower in the ground until it is picked, and ``before`` it the vase on its table,
    so nothing the person holds hides the flower that was put in it."""

    setting = self._setting
    if setting is None:
        return
    for name, (hand_x, hand_y, floor, tall) in getattr(self, "_stood", {}).items():
        if before != (name in _BEFORE):
            continue
        up = max(0.0, floor - hand_y)
        if name == held.CARROT:
            self._falls_in(picture, ms - (lets_go_at(setting.gestures) or 0.0),
                           (hand_x, hand_y), tall)
            continue
        if name == "hose_lies":
            if amount_at(setting.gestures, ms, "ready") < poses.STARTED:  # not in the hands yet
                held.lay_hose(picture, hand_x, floor, tall, -1 if setting.mirrored else 1)
            continue
        if name == "flower_grows":
            shown = amount_at(setting.gestures, ms, name)
            if shown <= 0.02:
                continue
            thing, grip = held.growing(tall, up)
            if shown < 1.0:
                thing.putalpha(thing.getchannel("A").point(
                    lambda v, share=shown: round(v * share)))
        else:
            thing, grip = held.vase_on_table(tall, up, amount_at(setting.gestures, ms, "vase_full"))
        if not setting.mirrored:
            thing = thing.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            grip = (thing.width - grip[0], grip[1])
        picture.paste(thing, (round(hand_x - grip[0]), round(hand_y - grip[1])), thing)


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
