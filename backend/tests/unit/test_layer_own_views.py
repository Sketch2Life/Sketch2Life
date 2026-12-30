"""A subject whose library folder holds several views of the open is shown one per scene."""

from __future__ import annotations

from sketch2life.infrastructure.story_video.layers.families.walker.journey import (
    OWN_VIEWS,
    own_views,
)

HELD = ("garden_path", "yellow_flower", "forest", "pond", "meadow_sunset")
SAID = ("Gà đứng trong vườn.", "Mưa rơi xuống.", "Gà bới đất.", "Gió đẩy mây đi.", "Cầu vồng hiện.")


def test_each_scene_in_the_open_gets_the_next_view_the_folder_holds():
    views = own_views(["garden"] * 5, SAID, "chicken", HELD)

    assert views == list(OWN_VIEWS["chicken"])


def test_only_views_the_folder_holds_are_shown_and_the_last_one_stays():
    views = own_views(["garden"] * 4, SAID[:4], "chicken", ("garden_path", "pond"))

    assert views == ["garden_path", "pond", "pond", "pond"]


def test_a_scene_set_indoors_keeps_the_picture_its_script_names():
    views = own_views(["garden", "kitchen", "garden"], SAID[:3], "chicken", HELD)

    assert views == ["garden_path", None, "yellow_flower"]


def test_a_scene_that_goes_on_at_the_same_thing_stays_in_the_same_view():
    said = ("Gà thấy đống lá.", "Quả bóng nằm dưới đống lá.", "Trời tạnh mưa.")

    views = own_views(["garden"] * 3, said, "chicken", HELD)

    assert views[0] == views[1] == "garden_path"
    assert views[2] == "yellow_flower"


def test_a_subject_without_views_of_its_own_keeps_its_scripted_pictures():
    assert own_views(["garden"] * 3, SAID[:3], "dog", HELD) == [None, None, None]
    assert own_views(["garden"] * 3, SAID[:3], "chicken", ()) == [None, None, None]
