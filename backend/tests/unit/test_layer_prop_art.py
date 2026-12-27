"""A thing is the library's picture, cut to its drawing; with none it is left out and reported,
never drawn in code."""

import pytest
from PIL import Image

from sketch2life.infrastructure.story_video.layers.core import things
from sketch2life.infrastructure.story_video.layers.core.picture_library import (
    PictureLibrary,
    clear_missing,
    missing,
    reading_as,
)

pytestmark = pytest.mark.real_library


@pytest.fixture
def folder(tmp_path, monkeypatch):
    monkeypatch.setattr(
        things, "PictureLibrary", lambda subject=None: PictureLibrary(tmp_path, subject),
    )
    things._art.clear()
    yield tmp_path
    things._art.clear()


def test_a_library_picture_is_fitted_to_the_height_asked(folder):
    (folder / "shared").mkdir()
    art = Image.new("RGBA", (200, 200), (0, 0, 0, 0))
    art.paste((10, 200, 10, 255), (50, 50, 150, 100))
    art.save(folder / "shared" / "prop.play_ball.png")
    picture = things.prop_picture("ball", 40)  # the code "ball" is kept as prop.play_ball
    assert picture is not None and picture.height == 40
    assert picture.getchannel("A").getbbox() == (0, 0, picture.width, 40)
    assert picture.getpixel((picture.width // 2, 20))[:3] == (10, 200, 10)


def test_a_subject_picture_is_read_only_for_that_subject(folder):
    (folder / "dog").mkdir()
    Image.new("RGBA", (20, 20), (9, 9, 9, 255)).save(folder / "dog" / "prop.gate.png")
    clear_missing()
    with reading_as("dog"):
        assert things.thing_picture("gate", 30) is not None
    with reading_as("cat"):
        assert things.thing_picture("gate", 30) is None
    assert things.thing_picture("gate", 30) is None
    assert missing() == ("cat/prop.gate", "shared/prop.gate")


def test_without_a_picture_nothing_is_drawn_and_the_gap_is_reported(folder):
    clear_missing()
    with reading_as("fish"):
        assert things.prop_picture("seaweed", 40) is None
        assert things.leaf_sprig(40) is None
        assert things.job_prop("fire", 40) is None
        assert things.perch_picture(80, 30) is None
    assert missing() == (
        "fish/prop.fire", "fish/prop.leaf_sprig", "fish/prop.perch_branch", "fish/prop.seaweed",
    )
