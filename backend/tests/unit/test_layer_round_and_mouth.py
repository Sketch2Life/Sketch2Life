"""A walker goes round a thing behind it, and a call opens the mouth the child drew."""

from __future__ import annotations

from PIL import Image, ImageChops, ImageDraw
from test_layer_prop_gap import SIZE, _flower, _prop_box
from test_layer_renderer import _art, _scene

from sketch2life.domain.layer_stage import Stage
from sketch2life.infrastructure.story_video.layers.core.mouth import find_mouth, open_mouth
from sketch2life.infrastructure.story_video.layers.core.painted import PaintedProp, ScenePictures
from sketch2life.infrastructure.story_video.layers.core.setting import setting_for
from sketch2life.infrastructure.story_video.layers.scene.renderer import LayerRenderer
from sketch2life.infrastructure.story_video.layers.scene.verbs import goes_round


def _round(round_goal: bool):
    props = (PaintedProp("flower right", "right", "medium", _flower()),)
    painted = ScenePictures(Image.new("RGB", (1280, 768), (90, 150, 90)), props)
    stage = Stage("garden", action="go_to", goal=props[0].name)
    renderer = LayerRenderer(_art(), size=SIZE, fps=12)
    setting = setting_for(
        stage, 1, SIZE, key="drawing", facing=None, painted=painted, round_goal=round_goal,
    )
    frames = [frame.copy() for frame in renderer.frames(
        _scene(duration=5_000, motion="travel"), setting,
    )]
    return renderer, setting, frames


def test_the_words_that_send_a_walker_round_a_thing_are_heard() -> None:
    assert goes_round("Vàng lần theo mùi đi quanh bụi hoa.")
    assert goes_round("Chú chó chạy vòng qua gốc cây")
    assert not goes_round("Vàng đi tới bụi hoa")


def test_a_walker_sent_round_a_thing_passes_behind_it_and_comes_out_beyond() -> None:
    renderer, setting, frames = _round(True)
    thing = setting.gone_round()
    assert thing is not None and thing.over
    prop = _prop_box(thing)
    boxes = renderer.report.subject_boxes

    assert boxes[0][2] <= prop[0] or boxes[0][0] >= prop[2]  # it begins beside the thing
    before = boxes[0][0] < prop[0]
    assert (boxes[-1][0] >= prop[0]) if before else (boxes[-1][2] <= prop[2])  # and ends past it
    crossing = [at for at, box in enumerate(boxes) if box[0] < prop[2] and box[2] > prop[0]]
    assert crossing  # passing it on the way
    # The thing is whole in every frame: the subject never covers a pixel of it.
    solid = thing.picture.getchannel("A").point(lambda value: 255 if value == 255 else 0)
    shown = Image.new("RGB", SIZE)
    shown.paste(thing.picture.convert("RGB"), thing.corner)
    mask = Image.new("L", SIZE)
    mask.paste(solid, thing.corner)
    for at in crossing:
        apart = ImageChops.difference(frames[at].convert("RGB"), shown).convert("L")
        assert ImageChops.multiply(apart, mask).getextrema()[1] <= 2


def test_a_walker_not_sent_round_stops_beside_the_thing_as_before() -> None:
    _renderer, setting, _frames = _round(False)

    assert setting.gone_round() is None
    assert not any(thing.over for thing in setting.things)


def _face() -> tuple[Image.Image, tuple[float, float, float, float]]:
    face = Image.new("RGBA", (200, 200), (0, 0, 0, 0))
    draw = ImageDraw.Draw(face)
    draw.ellipse((10, 10, 190, 190), fill=(200, 140, 90, 255))
    draw.ellipse((88, 70, 112, 94), fill=(20, 20, 20, 255))  # the nose
    draw.arc((60, 90, 140, 150), 20, 160, fill=(40, 30, 30, 255), width=4)  # the smile
    return face, (0.0, 0.0, 1.0, 1.0)


def test_an_open_mouth_is_the_drawn_line_dropped_with_only_a_dark_gap_added() -> None:
    face, head = _face()
    mouth = find_mouth(face, head)
    assert mouth is not None
    box = (0.0, 0.0, 200.0, 200.0)

    assert open_mouth(face, box, mouth, 0.0) is face  # shut: the drawing as it is
    opened = open_mouth(face, box, mouth, 1.0)
    half = open_mouth(face, box, mouth, 0.5)

    def changed(picture: Image.Image) -> tuple[int, int, int, int]:
        return ImageChops.difference(picture.convert("RGB"), face.convert("RGB")).getbbox()

    wide, some = changed(opened), changed(half)
    left = min(x for x, _ in mouth.line) * 200
    right = max(x for x, _ in mouth.line) * 200
    assert left - 2 <= wide[0] and wide[2] <= right + 3  # nothing beside the mouth changes
    assert wide[1] >= 100  # nor anything above the line

    def gap(picture: Image.Image) -> int:
        # How far the line has dropped under itself, in the middle of the mouth.
        x = round((left + right) / 2)
        seen = picture.convert("RGBA").load()
        dark = [y for y in range(101, 200) if seen[x, y][3] and sum(seen[x, y][:3]) < 300]
        return dark[-1] - dark[0]

    assert gap(opened) > gap(half) > gap(face)  # the jaw drops further the wider the call
    assert some is not None
    # No colour that is not the child's or the dark inside: nothing red or bright is painted.
    drawn = set(face.convert("RGB").getdata())
    brightest = max(sum(colour) for colour in drawn)
    for red, green, blue, alpha in opened.getdata():
        if alpha:
            assert red + green + blue <= brightest + 3
            assert red <= max(colour[0] for colour in drawn) + 1
    # The line the child drew is still there as the upper lip.
    line = [(round(x * 200), round(y * 200)) for x, y in mouth.line][1:-1]
    assert all(sum(opened.getpixel(point)[:3]) < 300 for point in line)
