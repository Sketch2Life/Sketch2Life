from dataclasses import replace
from io import BytesIO

import pytest
from PIL import Image, ImageChops, ImageDraw

from sketch2life.application.video_pipeline.ports import SceneRenderJob
from sketch2life.application.video_pipeline.video_plan import ScenePlan
from sketch2life.domain.layer_scene import Event, LayerScene
from sketch2life.domain.layer_stage import Proposal, SceneWords
from sketch2life.infrastructure.story_video.layers.core.painted import PaintedProp, ScenePictures
from sketch2life.infrastructure.story_video.layers.families.bird.wings import (
    split_wings,
    stroke,
    tip_circles,
    wing_mask,
)
from sketch2life.infrastructure.story_video.layers.scene import renderer as rendering
from sketch2life.infrastructure.story_video.layers.scene import teaching
from sketch2life.infrastructure.story_video.layers.scene.engine import (
    LayersScenePreparation,
    LayersSceneRenderer,
    setting_of,
)

PINK = (255, 175, 219)
PURPLE = (116, 28, 175)
BROWN = (139, 70, 32)


def _drawing() -> Image.Image:
    image = Image.new("RGB", (220, 140), "white")
    pen = ImageDraw.Draw(image)
    pen.ellipse((10, 10, 110, 129), PINK)
    pen.ellipse((109, 10, 209, 129), PURPLE)
    pen.rectangle((104, 22, 115, 117), BROWN)
    return image


def test_pale_wing_survives_even_if_only_dark_pigment_was_selected() -> None:
    drawing = _drawing()
    dark = drawing.convert("L").point(lambda v: 255 if v < 130 else 0)
    assert not dark.getpixel((45, 50))
    mask = wing_mask(drawing, dark)
    assert mask is not None
    assert mask.getpixel((45, 50)) == 255
    assert mask.getpixel((0, 0)) == 0
    drawing.putalpha(mask)
    picture = drawing.crop(mask.getbbox())
    wings = split_wings(picture.getchannel("A"))
    assert wings is not None
    assert wings.flap(picture, 0).tobytes() == picture.tobytes()
    for fold in (0.25, 0.6, 1.0):
        frame = wings.flap(picture, fold)
        middle = frame.height // 2
        assert frame.getpixel((100, middle)) == (*BROWN, 255)
        assert frame.getpixel((70, middle)) == (*PINK, 255)
        assert frame.getpixel((130, middle)) == (*PURPLE, 255)
        alpha = frame.getchannel("A")
        assert all(alpha.getpixel((x, middle)) == 255 for x in range(70, 131))
    bounds = frame.getbbox()
    assert bounds is not None
    assert bounds[2] - bounds[0] < 0.6 * picture.width


def test_no_split_for_a_single_wing_or_a_symmetric_oval() -> None:
    alpha = Image.new("L", (200, 120))
    pen = ImageDraw.Draw(alpha)
    pen.ellipse((0, 0, 199, 119), 255)
    assert split_wings(alpha) is None
    pen.rectangle((110, 0, 199, 119), 0)
    assert split_wings(alpha) is None


@pytest.mark.parametrize("label", ["bird", "con bướm", "butterfly"])
def test_engine_recognises_the_pair_without_reading_parts(label: str) -> None:
    png = BytesIO()
    _drawing().save(png, "PNG")
    preparation = LayersScenePreparation(size=(480, 270), reader=object())
    assets, _ = preparation._made(png.getvalue(), "local", (1, 1, 19, 19), label)
    assert assets.family == "wings"
    assert assets.renderer.report.rig == "paired_wings"


def test_landing_slows_the_flap_without_a_phase_jump() -> None:
    def peaks(start: float) -> int:
        values = [stroke(start + i / 24, 3.6)[0] for i in range(73)]
        return sum(values[i - 1] < values[i] >= values[i + 1] for i in range(1, 72))

    assert peaks(0) == 7
    assert 1 <= peaks(4) <= 2
    assert stroke(4, 3.6)[1] == 0
    for t in (3.0, 3.6):
        assert abs(stroke(t - 0.001, 3.6)[0] - stroke(t + 0.001, 3.6)[0]) < 0.02


SIZE = (480, 270)


def test_tip_circles_use_relative_size_at_rest_and_fit_the_frame() -> None:
    pair = Image.new("L", (100, 100))
    pen = ImageDraw.Draw(pair)
    pen.line((30, 0, 45, 20), 255, 3)
    pen.line((70, 0, 55, 20), 255, 3)
    large = Image.new("L", pair.size, 255)
    small = Image.new("L", pair.size)
    small.paste(255, (20, 0, 80, 50))
    assert not tip_circles(pair, small, pair, (0, 10), pair.size)
    circles = tip_circles(pair, large, pair, (0, 10), pair.size)
    assert len(circles) == 2
    for tip, (left, top, right, bottom) in zip((30, 70), circles, strict=True):
        assert left < tip < right and top < 10 < bottom < 30
        assert right - left == bottom - top
    assert not tip_circles(pair, large, pair, (0, 0), pair.size)


@pytest.mark.parametrize("label", ["râu", "cánh"])
def test_teaching_outline_tracks_both_sides_and_preserves_ink(label: str, monkeypatch) -> None:
    drawing = _drawing()
    pen = ImageDraw.Draw(drawing)
    pen.line((93, 1, 106, 23), BROWN, 3)
    pen.line((126, 1, 113, 23), BROWN, 3)
    png = BytesIO()
    drawing.save(png, "PNG")
    assets, _ = LayersScenePreparation(size=SIZE)._made(
        png.getvalue(), "local", (1, 1, 19, 19), "butterfly",
    )
    renderer = assets.renderer
    event = Event("part", 0, 1800, label)
    scene, _ = renderer._ready(LayerScene(3000, "float", "none", (event,)), None)
    limit = renderer.report.motion_scale
    widths = []
    for ms in (830, 1040):
        layer, x, y, _ = renderer._pose(scene, ms, limit)
        frame = renderer._frame(scene, ms, limit).convert("RGB")
        with monkeypatch.context() as patch:
            patch.setattr(teaching, "tip_circles", lambda *_: [])
            outline = renderer._frame(scene, ms, limit).convert("RGB")
        extra = ImageChops.difference(frame, outline)
        assert bool(extra.getbbox()) == (label == "râu")
        extra = extra.crop((x, y, x + layer.width, y + layer.height))
        extra.paste(0, mask=layer.getchannel("A").point(lambda a: 0 if a else 255))
        assert extra.getbbox() is None
        left, top, right, bottom = layer.getbbox()
        widths.append(right - left)
        shown = frame.crop((x, y, x + layer.width, y + layer.height))
        changed = ImageChops.difference(shown, layer.convert("RGB"))
        changed.paste(0, mask=layer.getchannel("A").point(lambda a: 255 if a < 255 else 0))
        assert changed.getbbox() is None
        middle = layer.width // 2
        for edge in (left, right):
            start, end = sorted((middle, edge))
            region = frame.crop((x + start, y + top - 2, x + end, y + bottom))
            orange = [j for j in range(region.height) for i in range(region.width)
                      if region.getpixel((i, j)) == (214, 100, 0)]
            assert orange
            if label == "râu":
                assert max(orange) < layer.height * .35
            else:
                assert max(orange) > (bottom - top) * .7
    assert renderer.report.rings == 4
    assert widths[0] != widths[1]


def test_missing_antennae_get_no_ring(flyer) -> None:
    renderer = flyer.renderer
    event = Event("part", 0, 1500, "râu")
    scene, _ = renderer._ready(LayerScene(3000, "float", "none", (event,)), None)
    renderer._frame(scene, 700, renderer.report.motion_scale)
    assert renderer.report.rings == 0


@pytest.fixture
def flyer():
    png = BytesIO()
    _drawing().save(png, "PNG")
    assets, _ = LayersScenePreparation(size=SIZE, reader=object())._made(
        png.getvalue(), "local", (1, 1, 19, 19), "butterfly",
    )
    prop = PaintedProp("flower", "right", "medium", Image.new("RGBA", (50, 80), "red"))
    return replace(assets, pictured=ScenePictures(Image.new("RGB", SIZE, "white"), (prop,)))


def test_flyer_is_out_of_the_picture_while_the_sky_changes_at_a_cut(flyer) -> None:
    words = (
        SceneWords(1, "", proposed=Proposal(action="cross")),
        SceneWords(2, "", proposed=Proposal(action="enter")),
    )
    jobs = [
        SceneRenderJob(
            ScenePlan(i, str(i), 0, 72, 0, i, "", "", "", (), (), (), ()),
            b"", scene_count=2, words=words,
            layers=replace(flyer, pictured=ScenePictures(Image.new("RGB", SIZE, color))),
        )
        for i, color in enumerate(("red", "blue"), 1)
    ]
    engine = LayersSceneRenderer()
    before, after = engine._prepare_crossings(jobs)
    way = before.layers.pushes[1].direction
    assert way and way == after.layers.pushes[0].direction
    leaving = list(engine.frames_of(before)[1])
    entering = list(engine.frames_of(after)[1])
    # Hidden on both sides of the cut, where the two skies meet halfway.
    assert leaving[-1].crop((0, 0, 480, 5)).getcolors() == [(2400, (127, 0, 127))]
    assert leaving[-1].tobytes() == entering[0].tobytes()
    assert leaving[-1].convert("RGB").getchannel("G").getbbox() is None
    # The sky is its own for as long as any of the flyer shows.
    for frames, own in ((leaving, (255, 0, 0)), (entering, (0, 0, 255))):
        for frame in frames:
            if frame.convert("RGB").getchannel("G").getbbox() is not None:
                assert frame.convert("RGB").getpixel((2, 2)) == own
    # Whole before it goes and after it has come, and it crosses the cut one way.
    wide = flyer.renderer._subject.width * .95
    for frame in (leaving[40], entering[30]):
        ink = frame.convert("RGB").getchannel("G").getbbox()
        assert ink is not None and 0 < ink[0] < ink[2] < SIZE[0] and ink[2] - ink[0] >= wide
    centres = [
        (ink[0] + ink[2]) / 2 for frame in leaving[40:] + entering[:30]
        if (ink := frame.convert("RGB").getchannel("G").getbbox()) is not None
    ]
    gone = max(range(1, len(centres)), key=lambda i: abs(centres[i] - centres[i - 1]))
    for part in (centres[:gone], centres[gone:]):
        assert all((b - a) * way > -4 for a, b in zip(part, part[1:], strict=False))
    assert (centres[gone] - centres[gone - 1]) * way < 0  # it comes back by the other edge


def test_directed_stop_reaches_the_named_prop_and_dips_twice(flyer) -> None:
    words = (SceneWords(1, "Bay qua hòn đá rồi dừng lại trên một đóa hoa.",
                        directed=True, proposed=Proposal(action="stay")),)
    setting = setting_of(flyer, words, 1, SIZE)
    assert setting is not None and setting.stage.action == "land_on"
    prop = next(t for t in setting.things if t.name == "flower")
    renderer = flyer.renderer
    scene, _ = renderer._ready(LayerScene(5000, "float", "none", ()), setting)
    target = prop.corner[0] + prop.picture.width / 2
    assert abs(renderer._way(scene, 0)[0] * SIZE[0] - target) > 100
    feet = []
    for ms in (1400, 1875, 2350, 2825, 3300):  # down by 1.4 s, then a dip every 0.95 s
        layer, x, y, _ = renderer._pose(scene, ms, 1)
        assert abs(x + layer.width / 2 - target) < 2
        assert prop.corner[1] <= y + layer.height < prop.corner[1] + prop.picture.height / 2
        # The middle of the drawing: the picture's own height changes as the wings fold.
        feet.append(y + layer.height / 2)
    assert min(feet[1::2]) > max(feet[::2]) + 2


def test_stop_requires_a_matching_visible_prop(flyer) -> None:
    words = (SceneWords(1, "Đậu trên hòn đá.", directed=True, proposed=Proposal(action="stay")),)
    setting = setting_of(flyer, words, 1, SIZE)
    assert setting is not None and setting.stage.action == "stay"
    assert setting.stage.goal is None


def test_stay_keeps_flapping_and_leave_waves_before_flying_out_of_the_picture(flyer) -> None:
    renderer = flyer.renderer
    for action in ("stay", "leave"):
        words = (SceneWords(1, "", proposed=Proposal(action=action)),)
        setting = setting_of(flyer, words, 1, SIZE)
        assert setting is not None and setting.stage.action == action
        scene, _ = renderer._ready(LayerScene(4000, "float", "none", ()), setting)
        widths, heights = [], []
        for ms in range(800, 2400, 50):
            layer, x, y, _ = renderer._pose(scene, ms, 1)
            bounds = layer.getbbox()
            assert bounds
            widths.append(bounds[2] - bounds[0])
            heights.append(y + layer.height / 2)
            assert .25 < (x + layer.width / 2) / SIZE[0] < .75
        assert max(widths) - min(widths) > .15 * renderer._subject.width
        assert max(heights) - min(heights) > 3
    layer, x, y, _ = renderer._pose(scene, 3800, 1)
    assert layer.width < .6 * renderer._subject.width
    assert x >= SIZE[0] and y < .2 * SIZE[1]
