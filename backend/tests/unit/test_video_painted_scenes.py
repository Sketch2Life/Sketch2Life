"""FEAT-101 P3 and P4: painted backgrounds and props, looked at before use and drawn into scenes."""

from __future__ import annotations

import threading
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from PIL import Image, ImageDraw
from test_video_layers_engine import Reader, job, png
from test_video_pipeline_orchestrator import _learning_source, _pipeline, _Prep

from sketch2life.application.video_pipeline.ports import PictureRequest, VideoPipelineError
from sketch2life.domain.layer_scene import LayerScene
from sketch2life.domain.layer_stage import SceneWords
from sketch2life.infrastructure.story_video.layers.core.painted import PictureStudio, _Wanted
from sketch2life.infrastructure.story_video.layers.core.picture_library import PictureLibrary
from sketch2life.infrastructure.story_video.layers.core.things import prop_picture
from sketch2life.infrastructure.story_video.layers.scene.engine import (
    LayersScenePreparation,
    setting_of,
    subject_of,
)

GREEN = (40, 160, 60)
RED = (200, 30, 40)
DIRECTION = {
    "background_en": "A sunny garden with round bushes.",
    "props": [{"name_en": "red flower", "side": "left", "size": "large"}],
}


def painting(colour: tuple[int, int, int]) -> bytes:
    return png(Image.new("RGB", (1280, 768), colour))


def prop_on_paper(colour: tuple[int, int, int] = RED) -> bytes:
    picture = Image.new("RGB", (768, 768), (255, 255, 255))
    ImageDraw.Draw(picture).ellipse((200, 150, 560, 700), fill=colour, outline=(0, 0, 0), width=8)
    return png(picture)


class Painter:
    def __init__(self, *, error: bool = False, prop: bytes | None = None) -> None:
        self.batches: list[list[PictureRequest]] = []
        self.ahead: list[list[PictureRequest]] = []
        self.error, self.prop = error, prop
        self._lock = threading.Lock()

    def paint(self, requests):
        with self._lock:
            self.batches.append(list(requests))
        if self.error:
            raise VideoPipelineError("VIDEO_PICTURE_PAINT_FAILED")
        return [
            painting(GREEN) if item.kind == "background" else (self.prop or prop_on_paper())
            for item in requests
        ]

    def paint_ahead(self, requests):
        self.ahead.append(list(requests))


class Check:
    """Rejects the first ``rejections`` pictures of a kind."""

    def __init__(self, rejections: dict[str, int] | None = None, error: bool = False) -> None:
        self.left, self.error, self.seen = dict(rejections or {}), error, []

    def check_picture(self, picture: bytes, kind: str, asked: str):
        self.seen.append((kind, asked))
        if self.error:
            raise VideoPipelineError("VIDEO_PICTURE_CHECK_FAILED")
        if self.left.get(kind, 0) > 0:
            self.left[kind] -= 1
            return ("PERSON",)
        return ()


# A library with no pictures at all: every background comes from the painter, and every prop is the
# stand-in the unit-test conftest answers with.
class _EmptyLibrary(PictureLibrary):
    def save(self, name: str, data: bytes) -> None:  # a painted picture is not kept here
        return None

    def for_subject(self, subject: str | None) -> PictureLibrary:
        return self


NO_BACKGROUNDS = _EmptyLibrary(Path("no_such_library_folder"))


def made(painter: Painter, check: Check, direction=DIRECTION, light="day"):
    return PictureStudio(painter, check, library=NO_BACKGROUNDS).scene("d" * 64, direction, light)


def painted_things(studio: PictureStudio, codes: tuple[str, ...] = ("flower",)):
    """A background and painted props asked for by approved code.

    A scene no longer asks for a painted prop (G3: the engine draws every approved code); the
    painter's look, cut and retry rules for a code are exercised here.
    """

    wanted = [
        _Wanted(("d" * 64, kind, code, "day"), code)
        for kind, code in (("background", "garden"), *(("prop", code) for code in codes))
    ]
    found = studio._pictures(wanted)
    return SimpleNamespace(
        background=found[wanted[0].key],
        props=tuple(
            SimpleNamespace(picture=found[item.key])
            for item in wanted[1:]
            if found[item.key] is not None
        ),
    )


def test_a_scene_gets_its_painted_background_and_its_drawn_props() -> None:
    painter, check = Painter(), Check()

    pictures = made(painter, check)

    assert pictures.background.getpixel((10, 10)) == GREEN
    (prop,) = pictures.props
    assert (prop.name, prop.side, prop.size) == ("flower", "left", "large")
    assert prop.picture.mode == "RGBA" and prop.picture.getchannel("A").getextrema() == (0, 255)
    assert prop.picture.tobytes() == prop_picture("flower", prop.picture.height).tobytes()
    assert [[(item.kind, item.text) for item in batch] for batch in painter.batches] == [
        [("background", "garden")]
    ]
    assert check.seen == [("background", "garden")]


def test_a_rejected_prop_is_painted_again_with_another_seed() -> None:
    painter = Painter()

    pictures = painted_things(PictureStudio(painter, Check({"prop": 1})))

    assert len(pictures.props) == 1 and len(painter.batches) == 2
    first, second = painter.batches[0][1], painter.batches[1][0]
    assert [item.kind for item in painter.batches[1]] == ["prop"]
    assert first.seed != second.seed and first.text == second.text == "flower"


def test_a_background_with_no_accepted_alternative_does_not_retry() -> None:
    painter = Painter()

    pictures = made(painter, Check({"background": 1}))

    assert pictures.background is None and len(pictures.props) == 1
    assert len(painter.batches) == 1


def test_a_refused_closing_background_reuses_accepted_paint_without_retrying() -> None:
    class RefusesTheCove(Check):
        def check_picture(self, picture, kind, asked):
            if asked == "lake_bottom":
                return ("OFF_REQUEST",)
            return super().check_picture(picture, kind, asked)

    painter = Painter()
    studio = PictureStudio(painter, RefusesTheCove())
    accepted, refused = studio.scenes([
        ("d" * 64, DIRECTION, "day"),
        ("d" * 64, {"background_en": "An underwater cove."}, "evening"),
    ])

    assert len(painter.batches) == 1
    assert accepted.background is not None and refused.background is accepted.background


@pytest.mark.parametrize(
    ("painter", "check"),
    [(Painter(error=True), Check()), (Painter(), Check(error=True))],
)
def test_without_a_painter_or_a_look_nothing_painted_is_used(painter, check) -> None:
    pictures = made(painter, check)

    assert pictures.background is None and [prop.name for prop in pictures.props] == ["flower"]
    assert len(painter.batches) == 1
    assert painted_things(PictureStudio(painter, check)).props == ()


def test_a_prop_that_cannot_be_cut_from_its_paper_is_left_out() -> None:
    painter = Painter(prop=painting((90, 90, 90)))

    pictures = painted_things(PictureStudio(painter, Check()))

    assert pictures.props == () and pictures.background is not None


def test_the_same_background_is_painted_and_looked_at_once_for_two_scenes() -> None:
    painter, check = Painter(), Check()
    studio = PictureStudio(painter, check)

    studio.scene("d" * 64, DIRECTION, "day")
    studio.scene("d" * 64, DIRECTION, "day")

    assert len(painter.batches) == 1 and check.seen == [("background", "garden")]


def test_another_light_or_drawing_paints_another_background() -> None:
    painter = Painter()
    studio = PictureStudio(painter, Check())

    studio.scene("d" * 64, DIRECTION, "day")
    studio.scene("d" * 64, DIRECTION, "night")
    studio.scene("e" * 64, DIRECTION, "day")

    backgrounds = [item for batch in painter.batches for item in batch if item.kind == "background"]
    assert len({(item.seed, item.light) for item in backgrounds}) == 3


def test_asking_ahead_asks_for_exactly_the_first_paintings() -> None:
    ahead, later = Painter(), Painter()

    PictureStudio(ahead, Check()).ahead("d" * 64, DIRECTION, "evening")
    made(later, Check(), light="evening")

    assert ahead.ahead == later.batches[:1] and ahead.batches == []


def prepared(painter: Painter | None, direction=DIRECTION, light: str = "day"):
    from dataclasses import replace

    studio = (
        None if painter is None else PictureStudio(painter, Check(), library=NO_BACKGROUNDS)
    )
    preparation = LayersScenePreparation(reader=Reader("none"), studio=studio)
    return preparation, preparation.prepare(replace(job(), direction=direction, light=light))


WORDS = (SceneWords(1, "Chú chó ra vườn hoa.", setting="a flower garden"),)


def still_of(result) -> Image.Image:
    assets = result.layers
    renderer = assets.renderer
    scene = LayerScene(1_000, assets.motion, assets.effect, ())
    return renderer.still(scene, 0, setting_of(assets, WORDS, 1, renderer.size))


def test_the_painted_background_and_prop_are_drawn_behind_the_child_drawing() -> None:
    _preparation, result = prepared(Painter())

    shown = still_of(result)
    _preparation, bare = prepared(Painter(), direction={**DIRECTION, "props": []})

    assert result.background == "AI"
    assert shown.getpixel((5, 5)) == GREEN
    opposite = (860, 200, 1280, 600)
    changed = sum(
        one != other
        for one, other in zip(
            shown.crop(opposite).getdata(), still_of(bare).crop(opposite).getdata(), strict=True
        )
    )
    assert changed > 2_000, "the prop stands opposite the subject"


def test_a_scene_without_a_direction_or_a_painter_keeps_its_drawn_place() -> None:
    _preparation, without_painter = prepared(None)
    painter = Painter()
    _preparation, without_direction = prepared(painter, direction=None)

    assert without_painter.background == without_direction.background == "SET"
    assert painter.batches == []
    assert still_of(without_painter).tobytes() == still_of(without_direction).tobytes()


def test_the_subject_is_prepared_once_for_scenes_with_different_pictures() -> None:
    from dataclasses import replace

    reader = Reader("none")
    preparation = LayersScenePreparation(reader=reader, studio=PictureStudio(Painter(), Check()))
    other = {"background_en": "A calm pond with lily pads.", "props": []}

    first = preparation.prepare(replace(job(), direction=DIRECTION))
    second = preparation.prepare(replace(job(), direction=other))

    assert len(reader.crops) == 1
    assert first.layers.art is second.layers.art
    assert first.layers.pictured != second.layers.pictured
    assert subject_of(first.layers) == subject_of(second.layers)


def test_preparing_ahead_sends_the_paintings_of_a_directed_scene() -> None:
    from dataclasses import replace

    painter = Painter()
    preparation = LayersScenePreparation(studio=PictureStudio(painter, Check()))

    preparation.prepare_ahead(replace(job(), direction=DIRECTION, light="night"))
    preparation.prepare_ahead(job())

    assert [[(item.kind, item.text, item.light) for item in batch] for batch in painter.ahead] == [
        [("background", "garden", "night")]
    ]


def test_painted_scenes_may_be_prepared_at_the_same_time() -> None:
    assert LayersScenePreparation(studio=PictureStudio(Painter(), Check())).parallel > 1
    assert LayersScenePreparation().parallel == 1


def directed_source():
    source = _learning_source()
    scenes = [dict(item) for item in source.learning["scenes"]]
    scenes[1] = {
        **scenes[1], "direction": DIRECTION, "stage": {"place": "garden", "light": "night"},
    }
    from dataclasses import replace

    return replace(source, learning={**source.learning, "scenes": scenes})


def test_the_pipeline_hands_each_scene_its_direction_and_light() -> None:
    jobs: list[Any] = []

    class Seen(_Prep):
        def prepare(self, job):
            jobs.append(job)
            return super().prepare(job)

    _pipeline(prep=Seen())[0].run(directed_source())

    by_index = {item.scene.index: item for item in jobs}
    assert (by_index[2].direction, by_index[2].light) == (DIRECTION, "night")
    assert (by_index[1].direction, by_index[1].light) == (None, "day")


def test_a_preparation_that_allows_it_works_on_scenes_at_the_same_time() -> None:
    together = threading.Barrier(2, timeout=5)

    class Parallel(_Prep):
        parallel = 3

        def prepare(self, job):
            if job.scene.index <= 2:
                together.wait()  # breaks when the scenes are prepared one after another
            return super().prepare(job)

    result = _pipeline(prep=Parallel())[0].run(_learning_source())

    assert result.video == b"MP4-5"


def test_a_png_of_the_wrong_shape_is_not_used() -> None:
    class Odd(Painter):
        def paint(self, requests):
            return [b"not a picture" for _item in requests]

    pictures = painted_things(PictureStudio(Odd(), Check()))

    assert pictures.background is None and pictures.props == ()


def test_a_prop_picture_that_is_a_whole_scene_is_left_out() -> None:
    full = Image.new("RGB", (768, 768), (255, 255, 255))
    ImageDraw.Draw(full).rectangle((4, 4, 763, 763), fill=(60, 90, 200))

    pictures = painted_things(PictureStudio(Painter(prop=png(full)), Check()))

    assert pictures.props == ()


def test_two_props_asked_for_the_same_side_do_not_stand_on_each_other() -> None:
    direction = {
        "background_en": DIRECTION["background_en"],
        "props": [
            {"name_en": "red flower", "side": "left", "size": "small"},
            {"name_en": "grey rock", "side": "left", "size": "small"},
        ],
    }
    _preparation, result = prepared(Painter(), direction=direction)
    assets = result.layers

    setting = setting_of(assets, WORDS, 1, assets.renderer.size)

    assert [thing.name for thing in setting.things] == ["flower", "white_pebble"]
    first, second = setting.things
    assert abs(first.corner[0] - second.corner[0]) > first.picture.width


# ------------------------------------------------------------------------ props cut by SAM 3
GREY = (90, 90, 90)


def prop_on_grey() -> bytes:
    """A thing on paper that is not white: the paper cut cannot separate it."""

    picture = Image.new("RGB", (768, 768), GREY)
    for step in range(0, 768, 8):  # uneven grey everywhere, so no single paper colour fits
        ImageDraw.Draw(picture).line((0, step, 767, step), fill=(190, 190, 190), width=4)
    ImageDraw.Draw(picture).ellipse((200, 150, 560, 700), fill=RED)
    return png(picture)


def oval(box=(200, 150, 560, 700), size=(768, 768)) -> Image.Image:
    mask = Image.new("L", size, 0)
    ImageDraw.Draw(mask).ellipse(box, fill=255)
    return mask


class Cutter:
    def __init__(self, mask: Image.Image | None = None, error: bool = False) -> None:
        self.mask, self.error, self.calls = mask, error, []

    def cut_things(self, items):
        self.calls.append([name for _png, name in items])
        if self.error:
            raise VideoPipelineError("VIDEO_PICTURE_CUT_FAILED")
        return [self.mask for _item in items]


def cut_by(cutter: Cutter, picture: bytes, codes: tuple[str, ...] = ("flower",)):
    painter = Painter(prop=picture)
    return painter, painted_things(PictureStudio(painter, Check(), cutter), codes)


def opaque(image: Image.Image) -> int:
    return image.getchannel("A").histogram()[255]


def test_a_prop_the_paper_cannot_separate_is_cut_by_name() -> None:
    cutter = Cutter(oval())

    _painter, pictures = cut_by(cutter, prop_on_grey())

    (prop,) = pictures.props
    assert prop.picture.size == (361, 551) and cutter.calls == [["flower"]]
    assert 150_000 < opaque(prop.picture) < 160_000


def test_all_props_of_a_scene_are_cut_in_one_call_and_no_background() -> None:
    cutter = Cutter(oval())

    _painter, pictures = cut_by(cutter, prop_on_paper(), ("flower", "white_pebble"))

    assert cutter.calls == [["flower", "white_pebble"]] and len(pictures.props) == 2


@pytest.mark.parametrize(
    "cutter",
    [
        Cutter(None),
        Cutter(error=True),
        Cutter(oval((300, 200, 360, 260))),  # only a small piece of the thing
        Cutter(oval((200, 150, 560, 535))),  # the head of a flower without its stem (P0a)
        Cutter(Image.new("L", (768, 768), 255)),  # the whole frame
        Cutter(oval(size=(10, 10), box=(1, 1, 8, 8))),  # another size
    ],
)
def test_when_the_named_cut_is_no_good_the_paper_cut_is_used(cutter: Cutter) -> None:
    _painter, pictures = cut_by(cutter, prop_on_paper())

    (prop,) = pictures.props
    assert prop.picture.size == (361, 551)  # the whole drawn oval, as the paper gives it


def flower_with_stem() -> bytes:
    picture = Image.new("RGB", (768, 768), (255, 255, 255))
    draw = ImageDraw.Draw(picture)
    draw.ellipse((200, 100, 560, 460), fill=RED, outline=(0, 0, 0), width=8)
    draw.rectangle((365, 460, 400, 700), fill=GREEN)
    return png(picture)


def test_a_drawn_part_the_named_cut_left_out_is_kept() -> None:
    head = Cutter(oval((200, 100, 560, 460)))

    _painter, pictures = cut_by(head, flower_with_stem())

    (prop,) = pictures.props
    assert prop.picture.size[1] >= 598  # down to the end of the stem


def test_a_speck_away_from_the_named_thing_is_not_taken_along() -> None:
    picture = Image.new("RGB", (768, 768), (255, 255, 255))
    draw = ImageDraw.Draw(picture)
    draw.ellipse((200, 150, 560, 700), fill=RED, outline=(0, 0, 0), width=8)
    draw.rectangle((20, 20, 28, 28), fill=RED)

    _painter, pictures = cut_by(Cutter(oval()), png(picture))

    (prop,) = pictures.props
    assert prop.picture.width < 380 and prop.picture.height < 570


def fence() -> bytes:
    """Two rails between two posts: white paper shut in between them."""

    picture = Image.new("RGB", (768, 768), (255, 255, 255))
    draw = ImageDraw.Draw(picture)
    for box in ((100, 250, 170, 560), (600, 250, 670, 560), (100, 280, 670, 340),
                (100, 460, 670, 520)):
        draw.rectangle(box, fill=RED)
    return png(picture)


def test_paper_shut_inside_a_thing_is_clear_where_the_named_cut_leaves_it_out() -> None:
    named = Image.new("L", (768, 768), 0)
    draw = ImageDraw.Draw(named)
    for box in ((100, 250, 170, 560), (600, 250, 670, 560), (100, 280, 670, 340),
                (100, 460, 670, 520)):
        draw.rectangle(box, fill=255)

    _painter, pictures = cut_by(Cutter(named), fence())

    (prop,) = pictures.props
    middle = (prop.picture.width // 2, prop.picture.height // 2)
    assert prop.picture.getchannel("A").getpixel(middle) == 0


def test_white_the_named_cut_marks_stays() -> None:
    jar = Image.new("RGB", (768, 768), (255, 255, 255))
    ImageDraw.Draw(jar).ellipse((200, 150, 560, 700), outline=RED, width=40)

    _painter, pictures = cut_by(Cutter(oval()), png(jar))

    (prop,) = pictures.props
    middle = (prop.picture.width // 2, prop.picture.height // 2)
    assert prop.picture.getchannel("A").getpixel(middle) == 255


def test_a_prop_neither_cut_can_separate_is_painted_again_then_left_out() -> None:
    painter, pictures = cut_by(Cutter(None), prop_on_grey())

    assert pictures.props == () and pictures.background is not None
    assert len(painter.batches) == 3


def test_every_scene_of_the_longest_video_is_prepared_at_once() -> None:
    from sketch2life.application.video_pipeline.age_profile import MAX_SCENES

    assert LayersScenePreparation(studio=PictureStudio(Painter(), Check())).parallel >= MAX_SCENES


def test_picture_check_failure_stops_other_checks_and_rejected_prop_retries():
    class FailingSecond(Check):
        def check_picture(self, picture, kind, asked):
            self.seen.append((kind, asked))
            if len(self.seen) == 1:
                return ("OFF_REQUEST",)
            raise VideoPipelineError("VIDEO_PICTURE_CHECK_FAILED")

    painter, check = Painter(), FailingSecond()
    painted_things(PictureStudio(painter, check), ("flower", "flower_bush"))
    assert len(check.seen) == 2
    assert len(painter.batches) == 1


def test_failed_part_reader_does_not_start_painter_or_picture_check_for_batch():
    from dataclasses import replace

    reader, painter, check = Reader(error=True), Painter(), Check()
    preparation = LayersScenePreparation(reader=reader, studio=PictureStudio(painter, check))
    result = preparation.prepare_many([replace(job(), direction=DIRECTION)])
    assert result[0].background == "SET"
    assert len(reader.crops) == 1
    assert painter.batches == [] and check.seen == []
