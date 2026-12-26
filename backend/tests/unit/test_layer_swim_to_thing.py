"""A swimmer told to swim to a thing is seen to travel to it: the thing waits at the far edge,
the swimmer starts whole in the picture at the other side, goes gently while the words say so,
and stops with its nose just short of the thing. A way told over two scenes is shared."""

from __future__ import annotations

from dataclasses import replace

import pytest
from PIL import Image
from test_video_layers_engine import Cutter, Reader, prepared

from sketch2life.domain.layer_scene import LayerScene
from sketch2life.domain.layer_stage import Proposal, SceneWords
from sketch2life.infrastructure.story_video.layers.core.painted import PaintedProp, ScenePictures
from sketch2life.infrastructure.story_video.layers.core.things import prop_picture
from sketch2life.infrastructure.story_video.layers.scene import label_crayon
from sketch2life.infrastructure.story_video.layers.scene.engine import (
    _swim_beside,
    _swim_leg,
    _swim_told_to_go,
    setting_of,
)
from sketch2life.infrastructure.story_video.layers.scene.route import _NOSE_GAP, _ink

SIZE = (1280, 720)
FRAME = 1000 / 24


def _assets(facing: str = "right"):
    assets = prepared(Reader("swim"), Cutter()).layers
    return replace(assets, family="swim", facing=facing, pictured=ScenePictures(
        Image.new("RGB", SIZE, (150, 200, 110)),
        (PaintedProp("white_pebble", "right", "medium", prop_picture("white_pebble", 240)),),
    ))


def _told(*narrations: str) -> tuple[SceneWords, ...]:
    return tuple(
        SceneWords(index, narration, proposed=Proposal(action="go_to"), directed=True)
        for index, narration in enumerate(narrations, start=1)
    )


def _swum(assets, setting, ms: int = 4000) -> tuple[list[float], LayerScene]:
    renderer = assets.renderer
    scene, _ = renderer._ready(LayerScene(ms, "rest", "none", ()), setting)
    # The plain test picture has no painted water: give the swimmer its band of water.
    renderer._water_bounds, renderer._water_y = (.2, .8), .5
    frames = round(ms / FRAME)
    return [renderer._way(scene, frame * FRAME)[0] for frame in range(frames + 1)], scene


@pytest.mark.parametrize("facing", ["right", "left"])
def test_the_thing_waits_at_the_far_edge_and_the_camera_holds_still(facing) -> None:
    assets = _assets(facing)
    setting = setting_of(assets, _told("A fish swims."), 1, SIZE)
    pebble = next(thing for thing in setting.things if thing.name == "white_pebble")
    left, right = pebble.corner[0], pebble.corner[0] + pebble.picture.width
    near_edge = SIZE[0] - right if facing == "right" else left
    assert 0 <= near_edge <= .03 * SIZE[0]  # in the picture, and at its edge
    assert setting.shift(1.0) == setting.shift(0.0)


@pytest.mark.parametrize("facing", ["right", "left"])
def test_the_swimmer_travels_to_the_thing_and_stops_a_nose_short_of_it(facing) -> None:
    assets = _assets(facing)
    setting = setting_of(assets, _told("A fish swims."), 1, SIZE)
    places, _scene = _swum(assets, setting)
    way = 1 if facing == "right" else -1
    assert way * (places[-1] - places[0]) >= .08  # it is seen to travel
    steps = [way * (after - before) for before, after in zip(places, places[1:], strict=False)]
    assert min(steps) >= -1e-9  # never back
    assert max(steps) <= .012  # no jump from one frame to the next
    assert steps[0] <= .002 and steps[-1] <= .002  # it gathers way and slows down
    pebble = next(thing for thing in setting.things if thing.name == "white_pebble")
    ink = _ink(pebble.picture)
    body = _ink(assets.renderer._subject)
    half = assets.renderer._subject.width / 2
    if facing == "right":
        nose = places[-1] + (body[2] - half) / SIZE[0]
        gap = (pebble.corner[0] + ink[0]) / SIZE[0] - nose
    else:
        nose = places[-1] + (body[0] - half) / SIZE[0]
        gap = nose - (pebble.corner[0] + ink[2]) / SIZE[0]
    assert gap == pytest.approx(_NOSE_GAP, abs=.004)


def test_the_swimmer_swims_all_through_the_scene_and_stays_beside_the_thing() -> None:
    assets = _assets()
    setting = replace(
        setting_of(assets, _told("A fish swims."), 1, SIZE), travel=((2000, 3000, "walk"),),
    )
    places, _scene = _swum(assets, setting)
    at = [round(ms / FRAME) for ms in (0, 2000, 3000, 4000)]
    # The way is spread over the scene (the words only set how much of it is told), so the
    # swimmer never hangs still on the far side until a word comes.
    assert places[at[1]] - places[at[0]] >= .04
    assert places[at[2]] - places[at[1]] >= .04
    assert places[at[3]] == pytest.approx(places[-1], abs=1e-6)  # and stays beside the thing


def test_a_way_told_over_two_scenes_is_shared_between_them() -> None:
    assets = _assets()
    words = _told(
        "Cá bơi tới hòn đá trắng.", "Bơ bơi tới bên hòn đá trắng.", "Hòn đá trắng nằm yên.",
    )
    first = setting_of(assets, words, 1, SIZE)
    second = setting_of(assets, words, 2, SIZE)
    assert (first.leg, second.leg) == ((1, 2), (2, 2))
    assert _swim_leg(first, words, 3) == (1, 1)  # no travel is told there
    before, _ = _swum(assets, first)
    after, _ = _swum(assets, second)
    assert after[0] == pytest.approx(before[-1], abs=1e-6)  # it goes on where it stopped
    assert before[-1] - before[0] == pytest.approx(after[-1] - after[0], abs=.01)
    assert before[-1] - before[0] >= .04


def test_a_label_is_a_paper_tag_with_a_wobbly_crayon_edge() -> None:
    paper, mask = label_crayon.tag("đuôi", (120, 48), 4.0)
    assert paper.size == mask.size == (120, 48)
    assert mask.getpixel((60, 24)) == 255  # the paper is whole under the word
    red, green, blue = paper.getpixel((60, 24))
    assert red > 225 and green > 215 and blue > 170 and red > blue  # warm paper, not white
    # The outline is drawn by hand: the edge does not run along one straight row or column.
    tops = {next(y for y in range(48) if mask.getpixel((x, y)) > 127) for x in range(20, 100)}
    assert len(tops) >= 2
    assert label_crayon.tag("đuôi", (120, 48), 4.0)[1].tobytes() == mask.tobytes()  # steady



def test_a_purpose_clause_that_names_the_thing_sends_a_standing_swimmer_there() -> None:
    from sketch2life.domain.layer_stage import Stage

    standing = Stage(place="water", things=("white_pebble",), action="stay")

    sent = _swim_told_to_go(standing, "Cá lặn xuống để bơi tới hòn đá trắng.")
    assert (sent.action, sent.goal) == ("go_to", "white_pebble")
    assert _swim_told_to_go(standing, "Hòn đá trắng nằm yên.") is standing  # no swim told
    assert _swim_told_to_go(standing, "Cá bơi quanh.") is standing  # no thing named


def test_a_swimmer_stays_beside_the_thing_the_scene_before_sent_it_to() -> None:
    from sketch2life.domain.layer_stage import Stage

    assets = _assets()
    words = _told("Cá bơi tới hòn đá trắng.", "Cá nghỉ bên hòn đá trắng.")
    stages = (
        Stage(place="water", things=("white_pebble",), action="go_to", goal="white_pebble"),
        Stage(place="water", things=("white_pebble",), action="stay"),
    )
    setting = replace(setting_of(assets, words, 2, SIZE), stage=stages[1])

    assert _swim_beside(stages, words, 2, setting) == "white_pebble"
    assert _swim_beside(stages, words, 1, setting) is None  # nothing before the first scene
    sent_again = replace(setting, stage=replace(stages[1], action="go_to"))
    assert _swim_beside(stages, words, 2, sent_again) is None  # a new swim, not a rest
    rest = replace(setting, beside="white_pebble")
    places, _scene = _swum(assets, rest)
    first = setting_of(assets, words, 1, SIZE)
    swum, _ = _swum(assets, first)
    assert places[0] == pytest.approx(swum[-1], abs=.005)  # it rests where the swim ended
    assert max(places) - min(places) <= .01  # and does not drift away
