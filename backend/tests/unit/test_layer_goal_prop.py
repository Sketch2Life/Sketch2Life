"""The thing a story sets out to find is not in the picture while it is wished for, and stands
beside the subject, large, from the scene whose words say it is there."""

from __future__ import annotations

from dataclasses import replace

import pytest
from PIL import Image
from test_video_layers_engine import Cutter, Reader, job, prepared

from sketch2life.application.video_pipeline.ports import PictureRequest
from sketch2life.domain.layer_stage import Proposal, SceneWords
from sketch2life.infrastructure.story_video.layers.scene.engine import (
    LayersScenePreparation,
    setting_of,
)
from sketch2life.infrastructure.story_video.layers.core.goals import goal_of, props_for
from sketch2life.infrastructure.story_video.layers.core.painted import (
    PaintedProp,
    PictureStudio,
    ScenePictures,
)

SIZE = (1280, 720)
STORY = (
    ("Chú chó Na muốn tìm một bông hoa. Nắng sớm trải khắp vườn.", "enter"),
    ("Chó dừng bên vũng nước. Nước ngập giữa lối đi.", "stay"),
    ("Na đi ra đường bên vườn. Na đi thật cẩn thận.", "cross"),
    ("Chó đi tới bãi cỏ. Hoa vàng nở trên bãi cỏ.", "go_to"),
    ("Na đã đến bên bông hoa vàng. Cánh hoa rung nhẹ trong nắng.", "stay"),
)


def _words(story=STORY) -> tuple[SceneWords, ...]:
    return tuple(
        SceneWords(index, narration, proposed=Proposal(action=action), directed=True)
        for index, (narration, action) in enumerate(story, start=1)
    )


def _prop(name: str = "flower", size: str = "medium", colour=(240, 200, 30)) -> PaintedProp:
    return PaintedProp(name, "right", size, Image.new("RGBA", (90, 140), (*colour, 255)))


def _ground() -> Image.Image:
    return Image.new("RGB", SIZE, (150, 200, 110))


def _names(setting) -> list[str]:
    return [thing.name for thing in setting.things]


def test_the_goal_is_the_thing_first_wished_for_and_it_is_there_when_the_words_say_so() -> None:
    goal = goal_of(_words())

    assert goal is not None and (goal.thing, goal.wished_in, goal.there_from) == ("flower", 1, 4)


@pytest.mark.parametrize("index", [1, 2, 3])
def test_the_goal_is_not_shown_while_it_is_only_wished_for(index) -> None:
    assets = replace(
        prepared(Reader(), Cutter()).layers,
        pictured=ScenePictures(_ground(), (_prop("yellow flower", "large"), _prop("rock"))),
    )

    setting = setting_of(assets, _words(), index, SIZE)

    assert _names(setting) == ["rock"]  # what the words do not wish for stays


@pytest.mark.parametrize("index", [4, 5])
def test_the_goal_stands_large_ahead_of_the_subject_once_the_words_reach_it(index) -> None:
    assets = replace(
        prepared(Reader(), Cutter()).layers, pictured=ScenePictures(_ground(), (_prop(),)),
    )

    setting = setting_of(assets, _words(), index, SIZE)

    flower = next(thing for thing in setting.things if thing.name == "flower")
    assert flower.picture.height >= 0.3 * SIZE[1]  # large enough to be known for what it is
    ahead = flower.corner[0] + flower.picture.width / 2 > SIZE[0] / 2
    assert ahead != setting.mirrored  # on the side the subject faces


def test_a_goal_painted_for_another_scene_is_shown_where_it_is_reached() -> None:
    assets = replace(
        prepared(Reader(), Cutter()).layers,
        pictured=ScenePictures(_ground(), (), reserve=(_prop("big yellow flower", "large"),)),
    )

    assert "big yellow flower" in _names(setting_of(assets, _words(), 5, SIZE))
    assert _names(setting_of(assets, _words(), 2, SIZE)) == []


def test_a_goal_nobody_painted_is_drawn_by_the_engine_where_it_is_reached() -> None:
    assets = replace(prepared(Reader(), Cutter()).layers, pictured=ScenePictures(_ground(), ()))

    setting = setting_of(assets, _words(), 5, SIZE)

    flower = next(thing for thing in setting.things if thing.name == "flower")
    red, green, blue, _alpha = flower.picture.resize((1, 1), Image.Resampling.BOX).getpixel((0, 0))
    assert flower.picture.height >= 0.3 * SIZE[1]
    assert red > blue and green > blue  # a yellow flower, as the words say
    assert _names(setting_of(assets, _words(), 1, SIZE)) == []


def test_a_thing_the_story_does_not_wish_for_is_left_where_the_script_put_it() -> None:
    story = (
        ("Chú chó Na ngắm bông hoa trong vườn.", "stay"),
        ("Na đi dạo quanh vườn.", "cross"),
        ("Na vẫy đuôi bên bông hoa.", "wag"),
    )
    props = (_prop(),)

    for index in (1, 2, 3):
        shown, goal, missing = props_for(_words(story), index, props)
        assert (shown, goal, missing) == (props, None, False)


def test_a_wish_that_never_comes_true_keeps_the_thing_out_of_the_wishing_scene_only() -> None:
    story = (
        ("Chú chó Na muốn tìm một bông hoa.", "enter"),
        ("Na đi dạo quanh vườn.", "cross"),
    )

    assert props_for(_words(story), 1, (_prop(),))[0] == ()
    assert [prop.name for prop in props_for(_words(story), 2, (_prop(),))[0]] == ["flower"]


class _Painter:
    def paint(self, requests: list[PictureRequest]) -> list[bytes]:
        import io

        made = []
        for request in requests:
            picture = Image.new("RGB", (256, 256), "white")
            if request.kind == "prop":
                picture.paste((240, 200, 30), (90, 60, 170, 200))
            else:
                picture = Image.new("RGB", (256, 144), (150, 200, 110))
            buffer = io.BytesIO()
            picture.save(buffer, "PNG")
            made.append(buffer.getvalue())
        return made

    def paint_ahead(self, requests: list[PictureRequest]) -> None:
        return None


class _Checker:
    def check_picture(self, png: bytes, kind: str, asked: str) -> tuple[str, ...]:
        return ()


def test_preparation_lets_every_scene_know_the_props_painted_for_the_others() -> None:
    preparation = LayersScenePreparation(
        reader=Reader(), cutter=Cutter(), studio=PictureStudio(_Painter(), _Checker()),
    )
    with_flower = {"background_en": "A meadow.", "props": [
        {"name_en": "yellow flower", "side": "right", "size": "medium"},
    ]}
    without = {"background_en": "A garden.", "props": []}

    first, last = preparation.prepare_many([
        replace(job(), direction=with_flower), replace(job(), direction=without),
    ])

    assert [prop.name for prop in last.layers.pictured.props] == []
    assert [prop.name for prop in last.layers.pictured.reserve] == ["flower"]
    assert [prop.name for prop in first.layers.pictured.reserve] == ["flower"]
