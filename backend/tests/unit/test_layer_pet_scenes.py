"""Pets in a walk story: the walk to the prop the words name, the sound tag, the toy put down."""

from functools import partial
from types import SimpleNamespace

from PIL import Image

from sketch2life.infrastructure.story_video.layers.core.picture_library import reading_as
from sketch2life.infrastructure.story_video.layers.core.ride_world import W
from sketch2life.infrastructure.story_video.layers.families.walker import company
from sketch2life.infrastructure.story_video.layers.families.walker.journey import WalkStory


def _prop(name: str, left: int, *, carried: bool = False) -> SimpleNamespace:
    return SimpleNamespace(
        name=name, corner=(left, 400), picture=Image.new("RGBA", (200, 100)), carried=carried)


def _pet(things: list[SimpleNamespace], goal: str, *, said: str = "", name: str = "yard"):
    stage = SimpleNamespace(goal=goal)
    pet = SimpleNamespace(
        person=False, name=name, facing_right=False, said=said, role="hello",
        setting=SimpleNamespace(things=things, stage=stage, size=(W, 720)),
        traveller=SimpleNamespace(width=300, height=200), _walker_height=lambda: 200.0,
        _found_here=False, _pile_seen=lambda: None,
    )
    for own in ("_ball_prop", "_ball_walk", "_goal_stop", "_named_from", "_pickup_at",
                "_visitor_scene", "_ahead"):  # its own methods, on this stand-in
        setattr(pet, own, partial(getattr(WalkStory, own), pet))
    return pet


def test_a_pet_told_to_go_to_a_prop_walks_the_ground_up_to_it():
    pet = _pet([_prop("fallen_leaves", 100)], "fallen_leaves")
    with reading_as("cat"):
        start, stop = WalkStory._goal_stop(pet)
    assert start > stop + 300  # a long way, not a step
    assert 100 + 200 < stop < 100 + 200 + 300  # by the prop's near edge, nose first


def test_a_goal_prop_the_place_put_behind_the_pet_is_laid_ahead_of_it():
    pet = _pet([_prop("fallen_leaves", 1000)], "fallen_leaves")
    with reading_as("cat"):
        start, stop = WalkStory._goal_stop(pet)
    assert start > stop + 300  # the pile is moved to the pet's front, so it still walks to it


def test_sound_tag_is_up_only_while_the_sound_is_told():
    pet = _pet([], "ball", said="Bóng đây rồi! Mèo kêu meo meo. Cả nhà ngủ.")
    heard = [("Bóng đây rồi!", 0.0, 0.3), ("Mèo kêu meo meo.", 0.3, 0.6), ("Cả nhà ngủ.", 0.6, 1.0)]
    assert WalkStory._sounded(pet, 0.45, heard) > 0.9
    assert WalkStory._sounded(pet, 0.1, heard) == 0.0
    assert WalkStory._sounded(pet, 0.9, heard) == 0.0


def test_a_pet_with_its_toy_in_a_room_is_one_that_lays_it_down():
    toy = _prop("red_ball", 300, carried=True)
    room = _pet([toy], "red_ball", name="living_room")
    yard = _pet([toy], "red_ball", name="yard")
    with reading_as("cat"):
        assert WalkStory._brings_toy(room)
        assert not WalkStory._brings_toy(yard)


def test_a_dog_barks_at_a_visitor_only_when_the_words_tell_of_one():
    visit = _pet([], "", said="Chó giúp trông nhà, thấy người tới sẽ sủa báo.")
    plain = _pet([], "", said="Vàng mang xương về cổng nhà.")
    with reading_as("dog"):
        assert WalkStory._visitor_scene(visit)
        assert not WalkStory._visitor_scene(plain)


def test_a_pet_walks_to_the_ball_it_is_told_of_and_stands_by_it_after():
    ball = _prop("red_ball", 100)
    told = _pet([ball], "", said="Bóng đỏ đây rồi!")
    after = _pet([ball], "", said="Mèo kêu meo meo.")
    with reading_as("cat"):
        start, stop = WalkStory._ball_walk(told)
        assert start > stop + 300  # it comes up the ground to the ball
        assert WalkStory._ball_walk(after) == (stop, stop)  # then it is already there


def test_a_pet_does_not_go_to_a_ball_it_only_looks_for():
    seeking = _pet([_prop("red_ball", 100)], "", said="Mướp đi tìm quả bóng đỏ.")
    with reading_as("cat"):
        assert WalkStory._ball_walk(seeking) is None


def test_a_pet_halts_clear_of_the_bush_the_words_send_it_round():
    bush = _pet([_prop("flower_bush", 100)], "", said="Vàng dí mũi xuống đất, đi quanh bụi hoa.")
    with reading_as("dog"):
        start, stop = WalkStory._goal_stop(bush)
    assert stop > 100 + 200 + 0.6 * 300 - 1  # its middle is a good way off the bush's edge
    assert start > stop


def test_a_thing_the_words_name_later_is_not_there_before_they_do():
    said = "Mướp nghe tiếng sột soạt. Mướp đi tới đống lá."
    pet = _pet([_prop("fallen_leaves", 100)], "", said=said)
    assert WalkStory._named_from(pet, "fallen_leaves", None) == 0.5
    assert WalkStory._named_from(pet, "flower_bush", None) is None  # never named: always there


def test_a_pet_takes_up_the_bone_as_soon_as_it_has_said_it_sees_it():
    pet = _pet([_prop("bone", 100)], "", said="Thấy xương rồi! Vàng vẫy đuôi.")
    # Not at the scene's first frame (it steps up to it), and not after a long wait.
    assert 0.14 <= WalkStory._pickup_at(pet, None) <= 0.6


def test_the_sound_tag_holds_its_whole_word():
    pet = _pet([], "", said="Mèo kêu meo meo.")
    picture = Image.new("RGBA", (1280, 720))
    layer = Image.new("RGBA", (1280, 720))
    layer.paste((200, 120, 60, 255), (500, 300, 700, 600))
    with reading_as("dog"):
        WalkStory._caption(pet, picture, layer, 1.0, 0.0)
    box = picture.getchannel("A").getbbox()
    assert box is not None and box[3] - box[1] >= 26  # as high as the word, not a bar
    ink = [p for p in picture.crop(box).getdata() if p[3] > 200 and sum(p[:3]) < 330]
    assert len(ink) > 150  # the dark crayon of the letters is on it


def test_the_visitor_is_no_giant_beside_the_pet(monkeypatch):
    man = Image.new("RGBA", (100, 300), (30, 60, 200, 255))
    monkeypatch.setattr(company, "figure", lambda _name: man)
    pet = _pet([], "", said="Chó giúp trông nhà, thấy người tới sẽ sủa báo.")
    pet.traveller = SimpleNamespace(width=200, height=200)
    pet.steps = {}
    layer = Image.new("RGBA", (1280, 720))
    with reading_as("dog"):
        WalkStory._visitor(pet, layer, 900.0, 650.0, 200.0, 1.0, 1.0, None)
    box = layer.getchannel("A").point(lambda v: 255 if v > 200 else 0).getbbox()
    assert box is not None and box[3] - box[1] <= 1.5 * 200 + 8
    assert box[0] >= 0  # and it does not stand cut off at the edge


def test_the_visitor_walks_in_on_its_drawn_steps(monkeypatch):
    """Coming up to the pet it is seen stepping, not slid along in its standing picture."""

    man = Image.new("RGBA", (100, 300), (30, 60, 200, 255))
    stride = Image.new("RGBA", (160, 300), (200, 60, 30, 255))
    monkeypatch.setattr(company, "figure", lambda _name: man)
    pet = _pet([], "", said="Chó giúp trông nhà, thấy người tới sẽ sủa báo.")
    pet.traveller = SimpleNamespace(width=200, height=200)
    pet.steps = {"father": [stride, stride]}

    def shown(share: float) -> tuple[int, ...]:
        layer = Image.new("RGBA", (1280, 720))
        with reading_as("dog"):
            WalkStory._visitor(pet, layer, 900.0, 650.0, 200.0, share, 1.0, None)
        box = layer.getchannel("A").point(lambda v: 255 if v > 200 else 0).getbbox()
        assert box is not None
        middle = layer.getpixel(((box[0] + box[2]) // 2, (box[1] + box[3]) // 2))
        return middle[:3] if isinstance(middle, tuple) else (0, 0, 0)

    assert shown(0.3) == (200, 60, 30)  # on its way: one of its drawn steps
    assert shown(1.0) == (30, 60, 200)  # come up to the pet: it stands
