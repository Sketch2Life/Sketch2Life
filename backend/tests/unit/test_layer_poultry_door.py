"""A ground fowl going in at its home's door: its size at the sill lets all of its crouched
height pass under the lintel, and what is below the sill (still in front of the wall) shows.
"""

from __future__ import annotations

from types import SimpleNamespace

from PIL import Image

from sketch2life.infrastructure.story_video.layers.families.poultry.rendering import (
    _DOOR_CROUCH,
    _below_sill_seen,
    _crouch_share,
)
from sketch2life.infrastructure.story_video.layers.scene.set_pieces import (
    Doorway,
    _way_home,
    gone_home,
)

_DOOR = (190.0, 230.0, 250.0, 310.0)
_DOORWAY = Doorway(door=_DOOR, top=(222.0, 312.0), foot=(285.0, 410.0))


def _bird(height: int, leg: float) -> SimpleNamespace:
    return SimpleNamespace(
        _walking_bird=True,
        _subject=SimpleNamespace(height=height),
        _leg_length=lambda: leg,
    )


def test_a_bird_at_the_sill_goes_under_the_lintel_whole() -> None:
    height, leg = 220, 60.0
    share = _crouch_share(_bird(height, leg))  # type: ignore[arg-type]
    _points, sizes = _way_home((520.0, 400.0), _DOORWAY, (280, height), share)
    crouched = height * (1.0 - _DOOR_CROUCH * leg / height)
    # The planner's own slack (5 %) at most: not the top sixth of the bird cut by the lintel.
    assert sizes[2] * crouched <= 1.05 * (_DOOR[3] - _DOOR[1]) + 0.5


def test_no_crouch_is_planned_for_a_subject_that_does_not_walk_on_two_legs() -> None:
    subject = SimpleNamespace(_walking_bird=False, _subject=SimpleNamespace(height=200))
    assert _crouch_share(subject) == 0.0  # type: ignore[arg-type]


def test_below_the_sill_the_subject_on_the_ramp_is_seen_whole() -> None:
    layer = Image.new("RGBA", (200, 160), (200, 120, 60, 255))
    start = (480.0, 410.0)
    anchor = (100.0, 160.0)
    walked = 160.0  # up the ramp, its front past the near jamb
    shown, corner, _shadow = gone_home(layer, anchor, start, _DOORWAY, walked, (200, 160))
    seen = _below_sill_seen(shown, layer, corner, _DOOR, True)
    alpha, before = seen.getchannel("A"), shown.getchannel("A")
    sill = round(_DOOR[3]) - corner[1]
    jamb_far, jamb_near = round(_DOOR[0]) - corner[0], round(_DOOR[2]) - corner[0]
    assert 0 < sill < seen.height and jamb_near > 0
    column = min(jamb_near - 2, seen.width - 1)
    assert before.getpixel((column, sill + 1)) == 0  # cut off along the sill before
    assert alpha.getpixel((column, sill + 1)) == 255  # its breast shows below the sill
    if jamb_far > 0:
        assert alpha.getpixel((jamb_far - 1, sill + 1)) == 0  # not beside the door, inside
    # Above the sill nothing changes: there only the opening shows what has gone in.
    above = (0, 0, seen.width, sill)
    assert alpha.crop(above).tobytes() == before.crop(above).tobytes()
