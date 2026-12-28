"""What a walking bird is told to do on the ground, and what stays in its view meanwhile."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from PIL import Image

from sketch2life.domain.layer_scene import Beat
from sketch2life.domain.layer_stage import Stage
from sketch2life.infrastructure.story_video.layers.core import picture_library
from sketch2life.infrastructure.story_video.layers.core.setting import (
    Placed,
    Setting,
    seen_through,
    setting_for,
)
from sketch2life.infrastructure.story_video.layers.families.poultry import staging
from sketch2life.infrastructure.story_video.layers.scene import gestures
from sketch2life.infrastructure.story_video.layers.scene.renderer import _blown_out

_LIBRARY = Path(picture_library.__file__).parents[4] / "resources/picture_library/shared"


def _told(text: str, *, part: str | None = None, bird: bool = True) -> set[str]:
    beat = Beat(text, 0, 2500, kind="PART" if part else None, part=part)
    return {name for _start, _end, name in gestures.gesture_spans((beat,), 4000, bird=bird)}


def test_a_bird_scratches_and_pecks_in_whatever_words_say_it() -> None:
    for words in ("Cốm dùng chân bới đất tìm mồi.", "Gà cào đất.", "The hen scratches."):
        assert "scratch" in _told(words)
    for words in ("Gà mổ hạt.", "Cốm nhặt thóc.", "Cốm ăn hạt."):
        assert "peck" in _told(words)


def test_a_clause_that_points_at_the_part_shows_what_it_does_on_the_ground() -> None:
    assert _told("Chân có móng giúp gà bới đất tìm mồi.", part="leg") == {"scratch"}
    assert _told("Gà dùng mỏ nhọn để mổ hạt.", part="beak") == {"peck"}
    assert _told("Gà vỗ cánh.", part="wing") == set()
    assert "scratch" not in _told("Chó bới đất.", part="leg", bird=False)


def test_one_told_peck_goes_on_until_something_else_is_said() -> None:
    pecks = gestures.strike_spans((Beat("Gà mổ hạt.", 0, 1200, part="beak"),), 6000)
    assert len(pecks) > 2
    cut = gestures.strike_spans(
        (Beat("Gà mổ hạt.", 0, 1200), Beat("Cốm rất vui.", 1300, 2500)), 6000)
    assert 1 <= len(cut) < len(pecks)
    assert all(end <= 1300 for _start, end, _name in cut[1:])


def _scene(*names: str, **changes: object) -> Setting:
    setting = setting_for(Stage("garden", action="stay"), 1, (640, 360), key="told")
    assert setting is not None
    picture = Image.new("RGBA", (60, 40), (90, 90, 200, 255))
    return replace(setting, things=tuple(Placed(name, picture, (40, 20)) for name in names),
                   duration_ms=5000, **changes)


def test_a_cloud_stays_one_cloud_until_the_wind_takes_it_and_a_rainbow_comes_softly() -> None:
    shown = staging._bird_things([
        _scene("cloud"), _scene(), _scene("cloud", blown=(500, 3000)), _scene("rainbow")])
    assert shown is not None
    assert [[thing.name for thing in things] for things in shown] == [
        ["cloud"], ["cloud"], ["cloud"], ["rainbow"]]
    drifts = [things[0].drift for things in shown[:3]]
    assert drifts[0][1] == drifts[1][0] and drifts[1][1] == drifts[2][0]
    assert shown[2][0].goes is None  # the wind takes it: it does not fade as well
    assert shown[3][0].comes is not None


def test_a_bird_does_not_stay_through_scenes_with_other_things_on_the_ground() -> None:
    assert staging._bird_things([_scene("cloud"), _scene("ball")]) is None


def test_what_comes_into_view_is_clear_first_and_whole_after() -> None:
    thing = Placed("rainbow", Image.new("RGBA", (4, 4), (255, 0, 0, 255)), (0, 0), comes=(0, 700))
    seen = [seen_through(thing.picture, thing, ms).getpixel((1, 1))[3] for ms in (0, 350, 700)]
    assert seen[0] == 0 < seen[1] < seen[2] == 255


def test_a_blown_cloud_leaves_the_picture_at_its_nearer_side() -> None:
    cloud = Image.new("RGBA", (100, 50))
    assert _blown_out(cloud, 80, 640, (1000, 3000), 900) == 80
    assert _blown_out(cloud, 80, 640, (1000, 3000), 3000) <= -100
    assert _blown_out(cloud, 480, 640, (1000, 3000), 3000) >= 640


def test_no_shared_place_is_one_flat_colour() -> None:
    plates = sorted(_LIBRARY.glob("background.*.png"))
    assert plates
    for plate in plates:
        with Image.open(plate) as picture:
            colours = picture.convert("RGB").resize((64, 36)).getcolors(64 * 36) or []
        assert len(colours) > 50, plate.name
