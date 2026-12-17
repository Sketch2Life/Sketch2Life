from PIL import Image

from sketch2life.infrastructure.story_video.layers.core.painted import PaintedProp, ScenePictures
from sketch2life.infrastructure.story_video.layers.scene import engine as eng
from sketch2life.infrastructure.story_video.layers.scene.renderer import _BACKING_PAD, _pale_backing

SIZE = (480, 270)


def _pictures(*names: str) -> ScenePictures:
    picture = Image.new("RGBA", (40, 40), "red")
    props = tuple(PaintedProp(name, "right", "medium", picture) for name in names)
    return ScenePictures(Image.new("RGB", SIZE, "white"), props)


def test_a_scene_that_speaks_of_green_leaves_shows_green_leaves() -> None:
    told = eng._with_green_leaves(
        _pictures("flower", "fallen_leaves"), "Bay qua những chiếc lá xanh.", SIZE,
    )
    assert told is not None
    assert [p.name for p in told.props] == ["flower", "green leaves"]
    leaves = told.props[-1].picture
    red, green, blue, alpha = leaves.getpixel(
        max((x, y) for x in range(leaves.width) for y in range(leaves.height)
            if leaves.getpixel((x, y))[3] == 255)
    )
    assert alpha == 255 and green > red and green > blue


def test_dry_leaves_stay_when_no_green_ones_are_named() -> None:
    pictures = _pictures("fallen_leaves")
    assert eng._with_green_leaves(pictures, "Lá rụng đầy sân.", SIZE) is pictures


def test_thin_strokes_get_a_stronger_backing_than_their_blur_alone() -> None:
    alpha = Image.new("L", (60, 60))
    alpha.paste(255, (29, 0, 31, 40))  # an antenna reaching the top edge
    glow = _pale_backing(alpha, 0.1, 1.0)
    assert glow.size == (60 + 2 * _BACKING_PAD, 60 + 2 * _BACKING_PAD)
    assert glow.getpixel((_BACKING_PAD + 33, _BACKING_PAD + 20)) > 60
    assert glow.getpixel((_BACKING_PAD + 29, _BACKING_PAD - 2)) > 60  # beyond the drawing
