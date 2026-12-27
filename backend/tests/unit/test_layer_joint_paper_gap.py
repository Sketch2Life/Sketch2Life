from PIL import Image, ImageDraw
from test_video_layers_engine import Reader, job

from sketch2life.infrastructure.story_video.layers.core.cutout import fill_joint_gaps, joint_gaps
from sketch2life.infrastructure.story_video.layers.scene.engine import LayersScenePreparation

_PAPER, _BROWN, _LINE = (232, 232, 236), (150, 82, 45), (20, 20, 20)
_WEDGE = (140, 150, 200, 210)  # the bare triangle between the head and the back
_EYE = (85, 85, 115, 115)
_PATCH = (390, 290, 450, 345)  # paper the crayon left bare inside the body


def _animal() -> Image.Image:
    """A brown animal whose neck was left bare: the head, a line from the head down to the back
    and the body enclose a pointed piece of paper. It has a round white eye.
    """

    paper = Image.new("RGB", (640, 480), _PAPER)
    draw = ImageDraw.Draw(paper)
    draw.ellipse((150, 200, 560, 380), fill=_BROWN, outline=_LINE, width=7)
    draw.ellipse((40, 40, 220, 220), fill=_BROWN, outline=_LINE, width=7)
    draw.polygon(((165, 160), (250, 205), (162, 230)), fill=_PAPER, outline=_LINE, width=7)
    draw.ellipse(_EYE, fill=_PAPER, outline=_LINE, width=5)
    draw.ellipse(_PATCH, fill=_PAPER)
    return paper


def _subject() -> Image.Image:
    picture = _animal().convert("RGBA")
    mask = Image.new("L", picture.size, 0)
    draw = ImageDraw.Draw(mask)
    draw.ellipse((150, 200, 560, 380), fill=255)
    draw.ellipse((40, 40, 220, 220), fill=255)
    draw.polygon(((165, 160), (250, 205), (162, 230)), fill=255)
    picture.putalpha(mask)
    return picture


def _bare(picture: Image.Image, box: tuple[int, int, int, int]) -> int:
    return sum(
        1 for r, g, b, a in picture.crop(box).getdata()
        if a >= 128 and abs(r - _PAPER[0]) + abs(g - _PAPER[1]) + abs(b - _PAPER[2]) < 45
    )


def _wedge_box(picture: Image.Image) -> tuple[int, int, int, int]:
    """The middle of the bare neck in a cut-out of the animal (its box moves with the crop)."""

    width, height = picture.size
    return (round(0.26 * width), round(0.44 * height), round(0.32 * width), round(0.49 * height))


def test_bare_paper_enclosed_between_head_and_body_is_found():
    found = joint_gaps(_subject(), _PAPER)
    box = found.getbbox()
    assert box is not None
    assert box[0] >= 160 and box[2] <= 275 and box[1] >= 145 and box[3] <= 240


def test_no_paper_shows_at_the_joint_after_it_is_filled():
    before = _subject()
    after = fill_joint_gaps(before, _PAPER)
    assert _bare(before, (175, 172, 235, 222)) > 800
    assert _bare(after, (165, 150, 270, 235)) == 0
    assert after.getchannel("A").tobytes() == before.getchannel("A").tobytes()


def test_the_joint_is_filled_with_the_crayon_colour_beside_it():
    after = fill_joint_gaps(_subject(), _PAPER)
    red, green, blue, _alpha = after.getpixel((200, 198))
    assert abs(red - _BROWN[0]) + abs(green - _BROWN[1]) + abs(blue - _BROWN[2]) < 60


def test_a_round_eye_and_a_bare_patch_of_colouring_keep_their_paper():
    before = _subject()
    after = fill_joint_gaps(before, _PAPER)
    assert _bare(after, _EYE) == _bare(before, _EYE) > 300
    assert _bare(after, _PATCH) == _bare(before, _PATCH) > 1500


def test_an_outline_drawing_without_colouring_is_left_as_it_is():
    paper = Image.new("RGB", (640, 480), _PAPER)
    draw = ImageDraw.Draw(paper)
    draw.ellipse((150, 200, 560, 380), outline=_LINE, width=7)
    draw.ellipse((40, 40, 220, 220), outline=_LINE, width=7)
    draw.polygon(((165, 160), (250, 205), (162, 230)), outline=_LINE, width=7)
    picture = paper.convert("RGBA")
    picture.putalpha(_subject().getchannel("A"))
    assert joint_gaps(picture, _PAPER).getbbox() is None
    assert fill_joint_gaps(picture, _PAPER).tobytes() == picture.tobytes()


def test_the_prepared_subject_has_no_paper_at_its_neck_joint():
    art = LayersScenePreparation(reader=Reader("none"), size=(640, 360)).prepare(
        job(label="dog", drawing=_animal())
    ).layers.art.image
    assert _bare(art, _wedge_box(art)) == 0
