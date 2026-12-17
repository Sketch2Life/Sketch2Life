"""Dressing a scene's setting from its words: things revealed or carried, the goal, green leaves."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from typing import TYPE_CHECKING, Final

from PIL import ImageOps

from sketch2life.domain.layer_scene import Beat
from sketch2life.domain.layer_stage import SceneWords
from sketch2life.infrastructure.story_video.layers.core.goals import props_for
from sketch2life.infrastructure.story_video.layers.core.painted import PaintedProp, ScenePictures
from sketch2life.infrastructure.story_video.layers.core.setting import (
    Placed,
    Setting,
    _standing,
    laid_out_width,
)
from sketch2life.infrastructure.story_video.layers.core.things import (
    leaf_sprig,
    prop_picture,
    thing_picture,
)
from sketch2life.infrastructure.story_video.layers.scene.carrying import (
    goes_home_with,
    revealed_in,
    said_at,
)
from sketch2life.infrastructure.story_video.layers.scene.set_pieces import kind_of

if TYPE_CHECKING:
    from sketch2life.infrastructure.story_video.layers.scene.engine import LayerAssets

_EMERGE_MS: Final = 900  # how long a hidden thing takes to come out
_HOUSE_EDGE: Final = 0.03  # of its width, from the frame's edge where the way ends
_HOUSE_FOOT: Final = 0.02  # its foot, this far in front of the ground line
_HOUSE_TALL: Final = 0.5  # of the frame's height
_OUT_BEYOND: Final = 0.7  # of its width: how far past the cover's edge its middle ends
_UNDER_DOWN: Final = 0.25  # of its height: how much lower it lies while it is under the cover


def _revealed(
    setting: Setting, assets: LayerAssets, words: Sequence[SceneWords], index: int,
    beats: Sequence[Beat], size: tuple[int, int],
) -> Setting:
    """A thing the words hid under another comes out from under it in the scene where it is
    found (``revealed_in``): the cover lies there too, and the thing rolls out of it
    toward the subject as the words name it.
    """

    names = [thing.name for thing in setting.things]
    for thing in setting.things:
        found = revealed_in(words, thing.name)
        if found is None or found[0] != index or found[1] in names:
            continue
        cover = found[1]
        try:
            art = prop_picture(cover, size[1] // 3)
        except KeyError:
            continue
        stage = replace(setting.stage, action="stay", goal=None)
        width = laid_out_width(
            assets.renderer._subject.width, stage.view, assets.family == "wheels",
        )
        laid, _ = _standing(
            (PaintedProp(cover, "left", "medium", art),), stage, size,
            setting.backdrop.ground_y, setting.mirrored, width,
        )
        if not laid:
            continue
        pile = laid[0]
        wide = pile.picture.width
        ball_wide, ball_tall = thing.picture.size
        # The cover lies where the thing was put; the thing comes out of it on the subject's side
        # (it faces the thing) and ends clear of it.
        toward = 1 if setting.mirrored else -1
        left = min(max(round(thing.corner[0] + ball_wide / 2 - wide / 2), 0), size[0] - wide)
        pile = replace(pile, corner=(left, pile.corner[1]))
        centre = left + wide / 2
        middle = min(max(centre + toward * (wide / 2 + ball_wide * _OUT_BEYOND), ball_wide / 2),
                     size[0] - ball_wide / 2)
        told = said_at(beats, thing.name)
        start = float(told.start_ms if told is not None else 0)
        out = replace(
            thing, corner=(round(middle - ball_wide / 2), thing.corner[1]),
            emerges=(start, start + _EMERGE_MS, round(centre - middle),
                     round(ball_tall * _UNDER_DOWN)),
        )
        things: list[Placed] = []
        for item in setting.things:
            things.extend((out, pile) if item is thing else (item,))
        return replace(setting, things=tuple(things))
    return setting


def _carrying(setting: Setting, load: str, narration: str) -> Setting:
    """``load`` goes along with the subject; taken home, it is taken to a house that stands where
    the way across the picture ends (the engine's own drawing, when the place has none).
    """

    things = [replace(thing, carried=True) if thing.name == load else thing
              for thing in setting.things]
    if goes_home_with(narration) and not any(kind_of(t.name) == "home" for t in things):
        width, height = setting.size
        tall = round(height * _HOUSE_TALL)
        house = thing_picture("house", tall)
        if setting.mirrored:
            house = ImageOps.mirror(house)
        edge = round(width * _HOUSE_EDGE)
        end = edge if setting.mirrored else width - edge - house.width
        top = round(height * (setting.backdrop.ground_y + _HOUSE_FOOT)) - house.height
        things.insert(0, Placed("house", house, (end - setting.shift(1.0), top)))

    return replace(setting, things=tuple(things))


def _is_raindrops(name: str) -> bool:
    words = name.casefold().replace("_", " ")
    return ("raindrop" in words or "giọt mưa" in words) and "rainbow" not in words


def _with_goal(
    assets: LayerAssets, words: Sequence[SceneWords], index: int, size: tuple[int, int],
) -> ScenePictures | None:
    """What was painted for a scene, with the thing the story sets out to find kept out of it
    until the words say it is there, and standing in it from then on (see ``goals``). When no
    painting of it was made, one drawn by the engine stands in.
    """

    pictures = assets.pictured
    # Props the engine draws itself stand in a scene whose background could not be painted too.
    if pictures is None or (
        pictures.background is None and not pictures.props and not pictures.reserve
    ):
        return pictures
    props, goal, missing = props_for(words, index, pictures.props, pictures.reserve)
    if missing and goal is not None:
        told = " ".join(
            scene.narration.casefold() for scene in words
            if goal.there_from is not None and scene.index >= goal.there_from
        )
        yellow = goal.thing == "flower" and any(word in told for word in ("vàng", "yellow"))
        painted = None if yellow else (assets.things or {}).get(goal.thing)
        try:
            picture = painted.convert("RGBA") if painted is not None else thing_picture(
                "yellow flower" if yellow else goal.thing, round(size[1] * 0.45),
            )
        except KeyError:  # a thing the engine cannot draw: the scene goes without it
            picture = None
        if picture is not None:
            props = (PaintedProp(goal.thing, "right", "large", picture), *props)
    return replace(pictures, props=props)


def _with_green_leaves(
    pictures: ScenePictures | None, narration: str, size: tuple[int, int],
) -> ScenePictures | None:
    """A scene that speaks of green leaves shows some. The approved "fallen_leaves" are dry ones
    lying on the ground, so the engine's own green stalks stand in their place, or beside the
    other things.
    """

    if pictures is None or not any(
        word in narration.casefold() for word in ("lá xanh", "green leaves")
    ):
        return pictures
    kept = tuple(p for p in pictures.props if p.name != "fallen_leaves")[:2]
    leaves = PaintedProp("green leaves", "left", "large", leaf_sprig(round(size[1] * .45)))
    return replace(pictures, props=(*kept, leaves))
