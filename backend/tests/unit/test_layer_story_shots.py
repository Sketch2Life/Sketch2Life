"""The camera of a told story: one scene is seen from nearer and the next from farther off,
and every scene begins and ends in its usual view, so no cut finds the view moved."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from PIL import Image, ImageDraw

from sketch2life.infrastructure.story_video.layers.scene import told_story
from sketch2life.infrastructure.story_video.layers.scene.told_story import nearer, shot

_SIZE = (1280, 720)
_WHOLE = (0.0, 0.0, 1280.0, 720.0)


def test_the_first_and_the_last_scene_are_seen_whole() -> None:
    assert all(shot(1, 5, share / 10) == 0.0 for share in range(11))
    assert all(shot(5, 5, share / 10) == 0.0 for share in range(11))


def test_a_scene_between_begins_and_ends_in_its_usual_view() -> None:
    for number in (2, 3, 4):
        assert shot(number, 5, 0.0) == 0.0
        assert shot(number, 5, 1.0) == 0.0
        assert shot(number, 5, 0.5) > 0.03


def test_the_scenes_are_not_all_seen_from_the_same_distance() -> None:
    near = [round(shot(number, 5, 0.5), 3) for number in (2, 3, 4)]
    assert len(set(near)) == 3
    assert max(near) >= 0.1  # one of them is plainly a nearer view


def test_the_camera_comes_and_goes_without_a_step() -> None:
    steps = [shot(2, 5, n / 720) for n in range(721)]  # a 30 second scene, frame by frame
    assert max(abs(b - a) for a, b in zip(steps, steps[1:], strict=False)) < 0.002


def test_a_nearer_view_keeps_the_ground_row_and_the_traveller_in_it() -> None:
    left, top, right, bottom = nearer(_WHOLE, 1.0, 0.14, 300.0, 300.0, 570.0, _SIZE)
    zoom = 1280 / (right - left)
    assert zoom == pytest.approx(1.14)
    assert (570.0 - top) * zoom == pytest.approx(570.0)  # the feet stay on their row
    assert 0.0 <= left and right <= 1280.0 and bottom <= 720.0
    assert left <= 300.0 - 120 and 300.0 + 120 <= right  # the traveller is whole in it
    assert (left + right) / 2 < 640.0  # and the view has turned towards it


def test_no_nearer_view_without_a_nearer_shot_or_room_over_the_head() -> None:
    assert nearer(_WHOLE, 1.0, 0.0, 300.0, 300.0, 570.0, _SIZE) == _WHOLE
    tall = nearer(_WHOLE, 1.0, 0.14, 640.0, 60.0, 570.0, _SIZE)  # a head near the top
    assert tall == _WHOLE


def test_a_told_scene_is_shown_through_its_shot_and_knows_where_the_traveller_is() -> None:
    picture = Image.new("RGB", _SIZE, (200, 220, 240))
    ImageDraw.Draw(picture).rectangle((500, 300, 700, 570), fill=(200, 30, 30))
    scene = SimpleNamespace(role="road", number=2, count=5, box=(500, 300, 700, 570))

    shown = told_story.ToldStory._shot(scene, picture, 0.5)  # type: ignore[arg-type]

    x0, y0, x1, y1 = scene.box
    assert x1 - x0 > 200 and y1 == 570  # nearer, its feet where they were
    assert shown.getpixel(((x0 + x1) // 2, (y0 + y1) // 2)) == (200, 30, 30)
    assert shown.getpixel((x0 - 6, (y0 + y1) // 2)) == (200, 220, 240)
    whole = SimpleNamespace(role="road", number=5, count=5, box=(500, 300, 700, 570))
    assert told_story.ToldStory._shot(whole, picture, 0.5) is picture  # type: ignore[arg-type]
