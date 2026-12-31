"""Fixtures shared by the unit tests."""

import pytest


@pytest.fixture(scope="module")
def without_opening():
    """Start every story in its first scene: for tests of the scene's own motion, which would
    otherwise sample the drawing on its paper (the opening has its own tests)."""

    from sketch2life.infrastructure.story_video.layers.core.opening import DrawingOpening
    from sketch2life.infrastructure.story_video.layers.scene import told_story

    made = told_story.ToldStory.__init__

    def no_card(self, *args, **kwargs):
        kwargs["card"] = None
        made(self, *args, **kwargs)

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(DrawingOpening, "intro_ms", property(lambda self: 0.0))
        patch.setattr(told_story.ToldStory, "__init__", no_card)
        yield


@pytest.fixture(scope="module")
def in_a_still_world():
    """Keep the camera on the whole plate and the place and its air unmoving: for tests that
    measure the character alone, frame by frame (camera, living places and the small effects
    have their own tests)."""

    from sketch2life.infrastructure.story_video.layers.core import living
    from sketch2life.infrastructure.story_video.layers.scene import stagecraft

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(stagecraft, "view", lambda *args, **kwargs: stagecraft.View())
        patch.setattr(stagecraft, "air", lambda picture, *args, **kwargs: picture)
        patch.setattr(stagecraft, "sparkled", lambda picture, *args, **kwargs: picture)
        patch.setattr(living, "alive", lambda backdrop, **kwargs: backdrop)
        patch.setattr(living, "standing", lambda backdrop, *args, **kwargs: backdrop)
        yield


@pytest.fixture(autouse=True)
def stand_in_library_pictures(request, monkeypatch):
    """The picture library holds only approved art, and no scene draws a missing thing in code.
    Tests of layout and motion need *a* picture of each prop, so every library lookup that finds
    nothing is answered with a plain coloured stand-in, unless the test is marked
    ``real_library`` (the tests of the library itself)."""

    from sketch2life.infrastructure.story_video.layers.core import things

    if request.node.get_closest_marker("real_library"):
        things._art.clear()  # no stand-in an earlier test left: only what the library holds
        return
    from PIL import Image

    from sketch2life.infrastructure.story_video.layers.core.picture_library import PictureLibrary

    real = PictureLibrary.prop

    def prop(self, code):
        found = real(self, code)
        if found is not None:
            return found
        from PIL import ImageDraw

        flat = code in {"white_pebble", "fallen_leaves", "dry_branch", "puddle"}
        high = 20 if flat else 60
        stand_in = Image.new("RGBA", (120, high), (0, 0, 0, 0))
        ImageDraw.Draw(stand_in).ellipse((0, 0, 119, high - 1), fill=(235, 225, 215, 255))
        return stand_in

    monkeypatch.setattr(PictureLibrary, "prop", prop)
    things._art.clear()


def pytest_configure(config):
    config.addinivalue_line(
        "markers", "real_library: read the picture library as it is, with no stand-in pictures",
    )
