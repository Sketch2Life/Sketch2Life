"""Scenes told at the same place share one view: the same background, things and framing."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace
from typing import Final

from PIL import Image, ImageChops

from sketch2life.infrastructure.story_video.layers.core.setting import Placed, Setting, graded
from sketch2life.infrastructure.story_video.layers.families.poultry.staging import (
    _bird_things,
    _homes_of,
)

_BLOOM: Final = 0.62  # how much of that flower shows: the bloom, its stalk lost in the bush


@dataclass(frozen=True, slots=True)
class SharedView:
    """One view of a place for scenes that follow each other in it while the subject stays in
    the picture: the same things at the same places and the same framing.
    """

    things: tuple[Placed, ...]
    zoom: float
    pan: tuple[float, float]
    camera: float
    horizontal_inset: float


def _among(thing: Placed, things: Sequence[Placed]) -> Placed:
    """A thing that joins the things already standing. A flower that a flyer lands on grows in
    the bush that is there, as one of its flowers, not beside it as another thing.
    """

    bush = next((kept for kept in things if "bush" in kept.name.casefold()), None)
    if bush is None or not thing.front:
        return thing
    tall = max(8, bush.picture.height)
    wide = max(1, round(thing.picture.width * tall / thing.picture.height))
    whole = thing.picture.resize((wide, tall), Image.Resampling.LANCZOS)
    shown = max(4, round(tall * _BLOOM))
    bloom = whole.crop((0, 0, wide, shown))
    fade = Image.new("L", (1, shown), 255)
    start = round(shown * .8)
    for row in range(start, shown):
        fade.putpixel((0, row), round(255 * (shown - row) / (shown - start)))
    bloom.putalpha(ImageChops.multiply(bloom.getchannel("A"), fade.resize(bloom.size)))
    left = bush.corner[0] + (bush.picture.width - wide) // 2
    top = bush.corner[1] + round(bush.picture.height * .30)
    return replace(thing, picture=bloom, corner=(left, top), front=False)


def shared_views(
    settings: Sequence[Setting | None], joined: Sequence[bool],
) -> list[SharedView | None]:
    """The view each scene keeps from the scene before it. ``joined[i]`` says that the subject
    stays in the picture from scene ``i`` to the next, in the same place.

    Such scenes show the same background and the same things at the same places: a later
    scene may add a thing, it never swaps one. What a later scene adds is there from the
    first, so nothing appears at a cut either. Another time of day is the same view in that
    light.
    """

    views: list[SharedView | None] = [None] * len(settings)
    start = 0
    while start < len(joined):
        end = start
        while end < len(joined) and joined[end]:
            end += 1
        first = settings[start]
        if end > start and first is not None:
            things = list(first.things)
            for later in settings[start + 1:end + 1]:
                for thing in () if later is None else later.things:
                    if all(thing.name != kept.name for kept in things):
                        things.append(_among(thing, things))
            # Keep the whole cluster together and leave room for both open wings.
            bloom = next((t for t in things if t.name == "flower" and not t.front), None)
            if bloom and any("bush" in t.name for t in things):
                width, height = first.size
                x = bloom.corner[0] + bloom.picture.width / 2
                dx = round(min(max(x, .24 * width), .76 * width) - x)
                dy = max(0, round(.54 * height - bloom.picture.height / 2) - bloom.corner[1])
                things = [
                    replace(t, corner=(t.corner[0] + dx, t.corner[1] + dy), anchored=True)
                    if t is bloom or "bush" in t.name else t for t in things
                ]
            for index in range(start, end + 1):
                scene = settings[index]
                if scene is None:
                    continue
                light = scene.stage.light
                shown = tuple(things) if light == first.stage.light else tuple(
                    replace(thing, picture=graded(thing.picture, light)) for thing in things
                )
                # A thing is in the picture from the scene that first names it (its cue), at
                # the place the shared view gives it: never before the story comes to it.
                told = frozenset(
                    thing.name for earlier in settings[start:index + 1] if earlier is not None
                    for thing in earlier.things
                )
                shown = tuple(thing for thing in shown if thing.name in told)
                views[index] = SharedView(
                    shown, first.zoom, first.pan, first.camera, first.horizontal_inset,
                )
        start = end + 1
    return views


def _thing_names(setting: Setting | None) -> frozenset[str]:
    return frozenset() if setting is None else frozenset(t.name for t in setting.things)


def _held_views(
    settings: Sequence[Setting | None], held: Sequence[bool],
    goer: tuple[tuple[int, int], float] | None = None, *, bird: bool = False,
) -> list[SharedView | None]:
    """One view for scenes that follow each other with the same things in the same place while
    a walker stays among them: the things stand where the scene that goes to one of them puts
    them, and the picture behind does not move. Round a ``bird`` on its two legs the sky may
    change from scene to scene (``_bird_things``).
    """

    views: list[SharedView | None] = [None] * len(settings)
    start = 0
    while start < len(held):
        end = start
        while end < len(held) and held[end]:
            end += 1
        run = [scene for scene in settings[start:end + 1] if scene is not None]
        if end > start and len(run) == end - start + 1:
            placing = next(
                (scene for scene in run if scene.stage.goal in _thing_names(scene)), run[0],
            )
            framing = next((scene for scene in run if scene.pan[0] == scene.pan[1]), run[0])
            homes = _homes_of(run, goer)
            sky = _bird_things(run, goer) if bird else None
            for index in range(start, end + 1):
                views[index] = SharedView(
                    sky[index - start] if sky is not None
                    else placing.things if homes is None else homes, framing.zoom,
                    (framing.pan[0], framing.pan[0]),
                    # Among its home and food nothing changes size: the camera stays back.
                    run[index - start].camera if homes is None else 1.0,
                    framing.horizontal_inset,
                )
        start = end + 1
    return views
