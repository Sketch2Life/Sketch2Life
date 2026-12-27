"""A person stands while one place gives way to another, and no picture slides in a rush."""

from __future__ import annotations

from dataclasses import replace

from motion_drawings import girl_drawing
from PIL import Image, ImageChops
from test_layer_bend import PAPER, animal
from test_video_layers_engine import Reader, job

from sketch2life.application.video_pipeline.age_profile import FPS
from sketch2life.application.video_pipeline.ports import SceneRenderJob
from sketch2life.application.video_pipeline.video_plan import ScenePlan
from sketch2life.domain.layer_scene import LayerScene
from sketch2life.domain.layer_stage import Proposal, SceneWords, Stage
from sketch2life.infrastructure.story_video.layers.core.art import SubjectArt
from sketch2life.infrastructure.story_video.layers.core.painted import (
    ScenePictures,
)
from sketch2life.infrastructure.story_video.layers.core.setting import setting_for
from sketch2life.infrastructure.story_video.layers.scene.engine import (
    LayersScenePreparation,
    LayersSceneRenderer,
)
from sketch2life.infrastructure.story_video.layers.scene.renderer import LayerRenderer
from sketch2life.infrastructure.story_video.layers.scene.transitions import overlap, passing

SIZE = (640, 360)
_ROAD, _ROOM = (250, 250, 250), (240, 225, 180)


class FrontReader(Reader):
    def read(self, crop):
        return replace(super().read(crop), facing="front")


def _marked(width: int, at: int, colour: str) -> Image.Image:
    picture = Image.new("RGB", (width, 40), "black")
    picture.paste(colour, (at, 0, at + 4, 40))
    return picture


def _column(picture: Image.Image, band: int) -> int:
    box = picture.getchannel(band).point(lambda v: 255 if v > 200 else 0).getbbox()
    assert box is not None
    return box[0]


def test_a_steady_passing_goes_at_one_speed_and_does_not_jump_at_the_cut() -> None:
    width = 400
    old, new = _marked(width, 300, "red"), _marked(width, 60, "blue")
    way = width - overlap(width)
    for share in (0.1, 0.3, 0.5):
        shown, _ = passing(old, new, 1, share, keep="old", steady=True)
        assert _column(shown, 0) == 300 - round(share * way)
    for share in (0.5, 0.7, 0.9):
        shown, _ = passing(old, new, 1, share, keep="new", steady=True)
        assert _column(shown, 2) == way - round(share * way) + 60
    # The scene before the cut keeps its own picture and the one after it keeps its own: at the
    # cut both show the same view.
    before, _ = passing(old, new, 1, 0.5, keep="old", steady=True)
    after, _ = passing(old, new, 1, 0.5, keep="new", steady=True)
    assert _column(before, 0) == _column(after, 0)
    assert _column(before, 2) == _column(after, 2)
    assert passing(old, new, 1, 0.0, steady=True)[0] is old
    assert passing(old, new, 1, 1.0, steady=True)[0] is new


def _travelling(spans: tuple[tuple[int, int, str], ...], duration: int = 6_000):
    sketch = animal()
    size = (1280, 720)
    renderer = LayerRenderer(
        SubjectArt(sketch.image, paper=PAPER), family="legs", masks=sketch.parts, size=size,
        fps=FPS, facing="right", subject_scale=0.68,
    )
    setting = replace(
        setting_for(Stage("garden", action="cross"), 1, size, key="dog", facing="right"),
        travel=spans,
    )
    scene, count = renderer._ready(LayerScene(duration, "travel", "none", ()), setting)
    return renderer, scene, setting, count


def test_a_travel_verb_said_in_a_moment_does_not_make_the_picture_jump() -> None:
    renderer, scene, setting, count = _travelling(((3_400, 3_900, "walk"),))
    far = abs(setting.shift(1.0))
    assert far > 0.05 * renderer.size[0]  # the picture has a real way to go in this scene
    told = [setting.shift(renderer._spoken_share(i * 1000 / FPS)) for i in range(count)]
    shown = [setting.shift(renderer._picture_share(scene, i * 1000 / FPS)) for i in range(count)]
    most = 0.7 * renderer.size[0] / FPS
    assert max(abs(b - a) for a, b in zip(told, told[1:], strict=False)) > 1.5 * most
    assert max(abs(b - a) for a, b in zip(shown, shown[1:], strict=False)) <= most + 2
    assert shown[0] == 0 and abs(shown[-1]) == far  # it still goes the whole way
    assert all(abs(b) >= abs(a) for a, b in zip(shown, shown[1:], strict=False))


def test_an_unhurried_way_of_the_picture_is_left_as_the_words_tell_it() -> None:
    renderer, scene, _setting, _count = _travelling(((1_000, 3_000, "walk"),))
    assert renderer._pan_shares(scene) is None
    assert renderer._picture_share(scene, 2_000) == renderer._spoken_share(2_000)


def _figure(frame: Image.Image) -> tuple[int, int, int, int] | None:
    """The drawn child: its dark ink, which no plain picture behind it has."""

    dark = frame.convert("L").point(lambda v: 255 if v < 110 else 0)
    return dark.getbbox()


def test_a_person_stands_while_one_place_gives_way_to_another() -> None:
    assets = LayersScenePreparation(reader=FrontReader(), size=SIZE).prepare(
        job(label="girl", drawing=girl_drawing())
    ).layers
    assert assets.family == "person"
    told = (("Bạn nhỏ đi trên đường.", "road", _ROAD), ("Bạn nhỏ vào lớp học.", "room", _ROOM))
    words = tuple(
        SceneWords(i, text, proposed=Proposal(place=place, action="stay"), directed=True)
        for i, (text, place, _colour) in enumerate(told, 1)
    )
    jobs = [
        SceneRenderJob(
            ScenePlan(i, str(i), (i - 1) * 4 * FPS, 4 * FPS, 0, i, "", "", "", (), (), (), ()),
            b"", scene_count=len(words), words=words, beats=(),
            layers=replace(assets, pictured=ScenePictures(Image.new("RGB", SIZE, colour), ())),
        )
        for i, (_text, _place, colour) in enumerate(told, 1)
    ]
    engine = LayersSceneRenderer()
    frames: list[Image.Image] = []
    cut = 0
    for prepared in engine._prepare_crossings(jobs):
        renderer, scene_frames = engine.frames_of(prepared)
        scene_frames = list(scene_frames)
        if not frames:
            cut = len(scene_frames)
            leaving = renderer._pushes[1]
            # Another place: nothing slides across a seam of two places; a walker is cut
            # clean, the way it is in a place of its own (it walks out and in by the edges).
            assert leaving is None
        frames.extend(scene_frames)
    near = frames[cut - FPS // 2:cut + FPS // 2]
    boxes = [_figure(frame) for frame in near]
    assert all(boxes)  # the picture is never left without the child
    middles = [(box[0] + box[2]) / 2 for box in boxes if box]
    steps = [abs(b - a) for a, b in zip(middles, middles[1:], strict=False)]
    assert max(steps) <= 0.03 * SIZE[0]  # it stands where it stood: no dash out and in again
    # The picture is never two places side by side: one gives way to the other all over.
    at_cut = frames[cut].resize((8, 1), Image.Resampling.BOX)
    left, right = at_cut.getpixel((0, 0)), at_cut.getpixel((7, 0))
    assert ImageChops.difference(
        Image.new("RGB", (1, 1), left), Image.new("RGB", (1, 1), right),
    ).getbbox() is None


def test_the_rain_thins_out_before_a_blend_to_a_scene_without_rain() -> None:
    renderer, scene, setting, _count = _travelling(((1_000, 3_000, "walk"),))
    renderer._ready(scene, replace(setting, rain=True))
    wet = renderer.scene_edge(scene, replace(setting, rain=True), end=True)
    dry = renderer.scene_edge(scene, replace(setting, rain=True), end=True, dry=True)
    assert wet.rain and not dry.rain
    assert ImageChops.difference(wet.scenery, dry.scenery).getbbox() is not None
    last = renderer._last_ms(scene)
    renderer._exit_start = last - 1_000
    renderer._pushes = (None, replace(dry, joined=False))
    assert renderer._rain_left(scene, last - 1_500) == 1.0
    assert 0.4 < renderer._rain_left(scene, last - 500) < 0.6
    assert renderer._rain_left(scene, last) == 0.0
    # It rains on in the next scene, or the picture only goes by: the rain stays as it is.
    renderer._pushes = (None, wet)
    assert renderer._rain_left(scene, last) == 1.0
    renderer._pushes = (None, replace(dry, joined=True))
    assert renderer._rain_left(scene, last) == 1.0


def test_another_place_comes_in_at_one_narrow_line_with_nothing_seen_through() -> None:
    old = Image.new("RGB", (960, 540), (250, 0, 0))
    new = Image.new("RGB", (960, 540), (0, 0, 250))
    assert overlap(960, soft=True) <= round(960 * 0.02)
    for way in (1, -1):
        shown, _own = passing(old, new, way, 0.5, keep="old", steady=True, soft=True)
        reds = [shown.getpixel((x, 270))[0] for x in range(960)]
        assert {reds[0], reds[-1]} == {250, 0}
        mixed = [x for x, red in enumerate(reds) if 0 < red < 250]
        # One place is never seen through the other: they mix only in a strip a few dots wide.
        assert mixed and max(mixed) - min(mixed) < overlap(960, soft=True)
