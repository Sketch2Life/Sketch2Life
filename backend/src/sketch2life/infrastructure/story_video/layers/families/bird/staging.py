"""Flyer staging of the layers engine: a flyer at rest where a scene ends or begins."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from sketch2life.infrastructure.story_video.layers.core.setting import (
    Setting,
)

if TYPE_CHECKING:
    from sketch2life.infrastructure.story_video.layers.scene.engine import LayerAssets


_RESTING: Final = ("stay", "land_on", "wag", "wave", "bob")


def _rests(assets: LayerAssets, setting: Setting | None, *, end: bool) -> bool:
    """Whether a butterfly is at rest where this scene ends, or where it begins."""

    if setting is None or assets.family != "wings" or assets.renderer._bird:
        return False
    action, goal = setting.stage.action, setting.stage.goal
    if not end:
        return action in (*_RESTING, "leave")
    return action in _RESTING or (
        action == "go_to" and any(thing.name == goal for thing in setting.things)
    )
