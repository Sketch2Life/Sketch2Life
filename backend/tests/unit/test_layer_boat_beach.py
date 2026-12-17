"""Boat stages and surface placement on beach and pond scenery."""

import pytest

from sketch2life.domain.layer_stage import Proposal, SceneWords, plan_stages
from sketch2life.infrastructure.story_video.layers.core.backdrop import drawn_backdrop
from sketch2life.infrastructure.story_video.layers.scene.renderer import _water_band_level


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


def test_beach_and_pond_have_surface_bands():
    beach = _water_band_level(drawn_backdrop("beach", (320, 180)))
    pond = _water_band_level(drawn_backdrop("pond", (320, 180)))
    assert beach is not None and .53 < beach < .70
    assert pond == .64


def test_boat_can_cross_between_pond_and_beach(monkeypatch):
    from test_layer_scene_push import prepare

    engine, jobs = prepare(monkeypatch, "boat", [
        drawn_backdrop("pond", (320, 180)).at(0),
        drawn_backdrop("beach", (320, 180)).at(0),
    ])
    prepared = engine._prepare_crossings(jobs)
    assert [job.layers.crossings for job in prepared] == [(False, True), (True, False)]
