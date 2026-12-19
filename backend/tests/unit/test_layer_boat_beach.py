"""Boat stages and surface placement on beach and pond scenery."""

import pytest

from sketch2life.domain.layer_stage import Proposal, SceneWords, plan_stages


@pytest.mark.parametrize("words", [
    SceneWords(1, "Chi?c thuy?n bu?m ?i t?i b?i bi?n."),
    SceneWords(1, "", "on the sea"),
    SceneWords(1, "Chi?c thuy?n tr?n bi?n."),
    SceneWords(1, "", proposed=Proposal(place="water")),
    SceneWords(1, ""),
])
def test_boat_sea_is_beach(words):
    stage = plan_stages((words,), base_place="water", family="boat", subject="thuy?n")[0]
    assert stage.place == "beach"


def test_fish_stays_underwater_and_boat_keeps_pond():
    fish = plan_stages((SceneWords(1, "C? b?i d??i bi?n."),), base_place="water",
                       family="swim", subject="c?")[0]
    boat = plan_stages((SceneWords(1, "Thuy?n tr?n ao."),), base_place="water",
                       family="boat", subject="thuy?n")[0]
    assert fish.place == "water"
    assert boat.place == "pond"
