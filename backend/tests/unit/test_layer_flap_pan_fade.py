"""A flyer flaps along with the child through the pause after the invitation, the picture slides
to the next view of a place instead of swapping under it, and the story's last picture fades slowly.
"""

from __future__ import annotations

from PIL import Image

from sketch2life.domain.layer_scene import Beat, _flap_along
from sketch2life.infrastructure.story_video.layers.scene import renderer as rendering
from sketch2life.infrastructure.story_video.layers.scene.renderer import SceneEdge, slid


def test_the_wings_flap_through_the_pause_after_the_invitation() -> None:
    beats = (
        Beat("Phấp đậu lên bông hoa, hút mật ngọt lịm.", 250, 2208),
        Beat("Mình cùng vỗ cánh như bướm Phấp nhé!", 2508, 3997),
    )
    # Four whole flaps of a second each: the wings are open again when it ends.
    assert _flap_along(beats, 7080) == ((2508, 6508),)


def test_the_flapping_stops_where_the_next_clause_starts_and_never_lasts_too_long() -> None:
    invitation = Beat("Mình cùng vỗ cánh nhé!", 500, 2000)
    assert _flap_along((invitation, Beat("Phấp bay tiếp.", 4500, 6000)), 9000) == ((500, 4500),)
    assert _flap_along((invitation,), 12_000) == ((500, 5500),)
    assert _flap_along((Beat("Phấp vỗ bốn cái cánh bay tiếp.", 500, 2000),), 6000) == ()


def test_the_last_picture_goes_dark_slowly() -> None:
    assert 700 <= rendering._CLOSING_FADE_MS <= 1000


def _flat(colour: tuple[int, int, int]) -> Image.Image:
    return Image.new("RGB", (320, 180), colour)


def test_a_sliding_picture_shows_the_old_place_leaving_by_one_side() -> None:
    old, new = _flat((200, 40, 40)), _flat((40, 40, 200))
    assert slid(old, new, 1, 0.0) is old and slid(old, new, 1, 1.0) is new
    half = slid(old, new, 1, 0.5)
    # The new place comes in from the right; a soft seam joins them, nothing black between.
    assert half.getpixel((20, 90)) == (200, 40, 40) and half.getpixel((300, 90)) == (40, 40, 200)
    assert all(sum(half.getpixel((x, 90))) > 200 for x in range(320))
    other = slid(old, new, -1, 0.5)
    assert other.getpixel((20, 90)) == (40, 40, 200) and other.getpixel((300, 90)) == (200, 40, 40)
    # It goes on the same way: more of the new place at every step.
    shares = [
        sum(1 for x in range(320) if slid(old, new, 1, share).getpixel((x, 90))[2] > 120)
        for share in (0.2, 0.4, 0.6, 0.8)
    ]
    assert shares == sorted(shares) and shares[0] < shares[-1]


def test_a_scene_edge_does_not_slide_unless_it_is_told_to() -> None:
    assert SceneEdge(_flat((0, 0, 0)), (0.0, 0.0), (1, 1)).pan == 0
