"""FEAT-099 Rev 9: what is behind the subject follows the words of each scene."""

from __future__ import annotations

import pytest

from sketch2life.domain.layer_places import PLACES
from sketch2life.domain.layer_stage import (
    ACTIONS,
    LIGHTS,
    THINGS,
    VIEWS,
    Proposal,
    SceneWords,
    Stage,
    checked_proposal,
    plan_stages,
    scene_words,
    things_named,
)

BEE = (
    SceneWords(1, "Đây là bạn ong trong bức tranh của con. Ong là một loài côn trùng nhỏ bé.",
               "A sunny meadow with soft grass.", "The bee flies in."),
    SceneWords(2, "Nhìn kìa, bạn ong có hai cánh mỏng. Cánh vỗ thật nhanh để đưa bạn lên cao.",
               "A garden under a blue sky.", "The wings move.", "cánh"),
    SceneWords(3, "Ong có sáu cái chân nhỏ xinh. Chân giúp bạn đậu thật chắc trên bông hoa.",
               "A flower garden.", "The bee rests on a flower.", "chân"),
    SceneWords(4, "Bạn ong đi hết bông hoa này đến bông hoa khác. Bạn tìm mật ngọt mang về tổ.",
               "A wide meadow full of flowers.", "The bee flies slowly."),
    SceneWords(5, "Ong giúp hoa kết trái. Nhờ vậy cây trong vườn cho chúng mình nhiều quả ngon.",
               "A fruit garden.", "The bee stays by the flowers."),
    SceneWords(6, "Bạn ong của con thật chăm chỉ. Chiều xuống, bạn bay về tổ để nghỉ ngơi.",
               "A tree with a beehive at sunset.", "The bee flies home."),
)


def bee_stages() -> tuple[Stage, ...]:
    return plan_stages(BEE, base_place="garden", family="wings", subject="con ong")


def test_the_new_places_are_known() -> None:
    assert {"forest", "farm", "pond"} <= set(PLACES)


def test_each_scene_of_the_story_gets_its_own_place_light_things_and_movement() -> None:
    stages = bee_stages()

    assert [stage.place for stage in stages] == [
        "meadow", "meadow", "meadow", "meadow", "garden", "garden"
    ]
    assert [stage.light for stage in stages] == ["day"] * 5 + ["evening"]
    assert "flower" in stages[2].things and stages[2].action == "land_on"
    assert stages[2].goal == "flower"
    assert stages[0].action == "enter" and stages[0].view == "wide"
    assert stages[3].action == "cross" and stages[3].view == "wide"


def test_going_home_ends_at_the_thing_called_home() -> None:
    last = bee_stages()[-1]

    assert "hive" in last.things and last.action == "go_to" and last.goal == "hive"
    assert last.view == "wide"


def test_part_scenes_are_near_and_the_second_comes_closer() -> None:
    stages = bee_stages()

    assert (stages[1].view, stages[2].view) == ("medium", "close")


def test_two_scenes_in_a_row_never_look_the_same() -> None:
    same = tuple(SceneWords(index, "Bạn ong ngồi chơi.", "A garden.", "") for index in range(1, 7))

    for stages in (bee_stages(), plan_stages(same, base_place="garden", family="wings",
                                             subject="con ong")):
        looks = [(stage.place, stage.view, stage.light) for stage in stages]
        assert all(one != other for one, other in zip(looks, looks[1:], strict=False)), looks


@pytest.mark.parametrize(
    "narration, family, base, place, wanted",
    [
        ("Cá bơi vào khu rừng rậm.", "swim", "water", "water", "forest"),
        ("Bạn chó lặn xuống dưới biển.", "legs", "meadow", "meadow", "water"),
        ("Bạn thỏ chơi quả bóng đỏ.", "legs", "meadow", "meadow", "ball"),
        ("Xe chạy qua cây cầu dài.", "wheels", "road", "road", "bridge"),
        ("Bạn rùa bơi trong ao nhỏ.", "swim", "water", "pond", None),
        ("Bạn bò đi dạo ở trang trại.", "legs", "meadow", "farm", None),
        ("Bạn voi sống trong rừng xanh.", "legs", "meadow", "forest", None),
    ],
)
def test_words_and_picture_agree_or_the_scene_stays_neutral(
    narration, family, base, place, wanted
) -> None:
    stage = plan_stages(
        (SceneWords(1, narration),), base_place=base, family=family, subject="con vật"
    )[0]

    assert stage.place == place
    assert (wanted in stage.wanted) if wanted else not stage.wanted


@pytest.mark.parametrize(
    "narration, subject, things",
    [
        ("Chim bay về tổ.", "con chim", ("nest",)),
        ("Ong bay về tổ.", "con ong", ("hive",)),
        ("Bạn ăn trái cây thật ngon.", "con khỉ", ()),
        ("Bạn chơi đá bóng.", "con chó", ()),
        ("Bạn trốn sau bụi cây.", "con thỏ", ("bush",)),
        ("Bạn ngồi trên tảng đá dưới gốc cây.", "con ếch", ("rock", "tree")),
        ("Bạn chó giữ nhà.", "con chó", ("house",)),
        ("Cả nhà cùng vui.", "con mèo", ()),
    ],
)
def test_a_thing_is_put_in_only_when_the_words_name_it(narration, subject, things) -> None:
    stage = plan_stages(
        (SceneWords(1, narration),), base_place="meadow", family="legs", subject=subject
    )[0]

    assert stage.things == things


def test_the_setting_sentence_decides_when_the_narration_names_no_place() -> None:
    stage = plan_stages(
        (SceneWords(1, "Bạn nghỉ ngơi.", "A quiet pond at night with the moon."),),
        base_place="meadow", family="legs", subject="con vịt",
    )[0]

    assert (stage.place, stage.light) == ("pond", "night")


def test_every_answer_comes_from_the_closed_lists() -> None:
    for stage in bee_stages():
        assert stage.place in PLACES and stage.light in LIGHTS and stage.view in VIEWS
        assert stage.action in ACTIONS and set(stage.things) <= set(THINGS)
        assert len(stage.things) <= 2 and (stage.goal is None or stage.goal in stage.things)


@pytest.mark.parametrize("narration", [
    "Con bướm bay về phía bức tranh.",
    "Ong bay về phía vườn hoa.",
    "Bạn bơi về hướng mặt trời.",
])
def test_going_toward_something_is_not_going_home(narration) -> None:
    proposal = Proposal(action="cross")

    stage = plan_stages(
        (SceneWords(1, narration, proposed=proposal),), base_place="garden", family="wings",
        subject="con ong",
    )[0]

    assert stage.action == "cross" and stage.goal is None


def test_going_home_after_going_toward_something_is_still_heard() -> None:
    stage = plan_stages(
        (SceneWords(1, "Ong bay về phía vườn rồi bay về tổ."),), base_place="garden",
        family="wings", subject="con ong",
    )[0]

    assert (stage.action, stage.goal) == ("go_to", "hive")


# ------------------------------------------------- what the writer proposes (P5)
def staged(words: SceneWords, family: str = "wings", base: str = "garden") -> Stage:
    return plan_stages((words,), base_place=base, family=family, subject="con ong")[0]


def test_the_writers_stage_is_used_where_the_words_say_nothing() -> None:
    proposal = Proposal("forest", "night", ("flower",), "close", "rise")

    stage = staged(SceneWords(1, "Bạn ong chơi.", "A sunny garden.", proposed=proposal))

    assert (stage.place, stage.light, stage.view) == ("forest", "night", "close")
    assert stage.things == ("flower",) and stage.action == "rise"


def test_what_the_child_hears_wins_over_the_writers_stage() -> None:
    proposal = Proposal("forest", "day", ("flower",), "close", "stay")

    stage = staged(SceneWords(1, "Chiều xuống, bạn bay về tổ.", proposed=proposal))

    assert stage.light == "evening" and (stage.action, stage.goal) == ("go_to", "hive")
    assert stage.place == "forest" and "hive" in stage.things


@pytest.mark.parametrize(
    "family, base, proposal, place, action",
    [
        ("swim", "water", Proposal(place="road"), "water", "enter"),
        ("legs", "meadow", Proposal(place="sky", action="rise"), "meadow", "enter"),
        ("legs", "meadow", Proposal(action="go_to"), "meadow", "enter"),
        ("legs", "meadow", Proposal(action="land_on", things=("rock",)), "meadow", "land_on"),
        ("wings", "garden", Proposal(action="go_to", things=("tree",)), "garden", "go_to"),
    ],
)
def test_a_proposal_that_does_not_suit_the_subject_is_left_out(
    family, base, proposal, place, action
) -> None:
    stage = staged(SceneWords(1, "Bạn nhỏ vui.", proposed=proposal), family, base)

    assert (stage.place, stage.action) == (place, action)
    if action in ("go_to", "land_on"):
        assert stage.goal == stage.things[0]


def test_a_scene_that_teaches_a_part_is_never_seen_from_far() -> None:
    words = SceneWords(1, "Bạn ong có hai cánh.", part="cánh", proposed=Proposal(view="wide"))

    assert staged(words).view == "medium"


def test_only_listed_answers_are_kept_from_a_stored_script() -> None:
    raw = {"place": "farm", "light": "dawn", "view": "wide", "move": "fly",
           "things": ["hive", "car", "hive", "tree", "nest"]}

    assert checked_proposal(raw) == Proposal("farm", None, ("hive", "tree"), "wide", None)
    assert checked_proposal({"place": 3}) is None and checked_proposal("farm") is None
    words = scene_words({"scenes": [
        {"scene_index": 1, "narration": "Chào.", "stage": raw},
        {"scene_index": 2, "narration": "Chào."},
    ]})
    assert words[0].proposed == checked_proposal(raw) and words[1].proposed is None


def test_scenes_without_a_number_are_numbered_by_their_place() -> None:
    words = scene_words({"scenes": [{"narration": "Xin chào."}, {"narration": "Tạm biệt."}]})

    assert [item.index for item in words] == [1, 2]


def test_boat_keeps_its_place_until_narration_names_another() -> None:
    narrations = (
        "Chiếc thuyền buồm dừng lại trên mặt hồ.",
        "Đám mây xám trôi ngang qua.",
        "Chiếc thuyền buồm đi qua đám mây.",
        "Chiếc thuyền buồm đi tới bãi biển.",
        "Thân thuyền màu xanh dương đứng yên cạnh viên sỏi trắng.",
    )
    scenes = tuple(
        SceneWords(i + 1, text, "on a lake" if i % 2 == 0 else "on the sea",
                   proposed=Proposal(place="pond" if i % 2 == 0 else "water"))
        for i, text in enumerate(narrations)
    )
    stages = plan_stages(scenes, base_place="beach", family="boat", subject="thuyền")
    assert [stage.place for stage in stages] == ["pond", "pond", "pond", "beach", "beach"]


def test_only_first_scene_uses_proposed_place_without_narration() -> None:
    scenes = (
        SceneWords(1, "Hello.", proposed=Proposal(place="pond")),
        SceneWords(2, "Hello.", proposed=Proposal(place="water"), directed=True),
    )
    stages = plan_stages(scenes, base_place="beach", family="boat", subject="boat")
    assert [stage.place for stage in stages] == ["pond", "pond"]


def test_directed_boat_scenes_follow_spoken_place_changes() -> None:
    narrations = (
        "Chiếc thuyền buồm dừng lại trên mặt hồ.",
        "Giọt mưa rơi lộp bộp xuống mặt nước.",
        "Thuyền buồm tiến tới giữa những giọt mưa.",
        "Thuyền đi tới bãi biển.",
        "Cầu vồng hiện lên trên bãi biển.",
    )
    scenes = tuple(SceneWords(i + 1, text, proposed=Proposal(place=place), directed=True)
                   for i, (text, place) in enumerate(zip(
                       narrations, ("pond", "beach", "beach", "beach", "beach"), strict=True)))
    stages = plan_stages(scenes, base_place="beach", family="boat", subject="boat")
    assert [stage.place for stage in stages] == ["pond", "pond", "pond", "beach", "beach"]


def test_a_dry_branch_lies_on_the_ground_and_is_no_hanging_branch() -> None:
    assert things_named("Cốm bước qua cành khô.") == ()
    assert things_named("Chim đậu trên cành cây.") == ("branch",)
