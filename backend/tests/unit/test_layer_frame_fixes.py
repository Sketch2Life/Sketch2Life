"""Offline checks for the paper opening and the train, boat and plane silhouettes."""

from __future__ import annotations

import io

import pytest
from PIL import Image, ImageDraw
from test_layer_narration_alignment import job
from test_layer_renderer import _scene

from sketch2life.infrastructure.story_video.layers.families.vehicle.airplane import (
    add_gear,
    altitude,
    bare_belly,
    plane_stage,
)
from sketch2life.infrastructure.story_video.layers.families.vehicle.tracks import (
    has_wagons,
    wagon_art,
)
from sketch2life.infrastructure.story_video.layers.families.vehicle.vessel import (
    cargo_of,
    has_sail,
    wind_in_sail,
)
from sketch2life.infrastructure.story_video.layers.scene.engine import (
    LayersScenePreparation,
    ride_of,
)

SIZE = (320, 180)


@pytest.mark.parametrize("name", [
    "boat", "fish", "train", "airplane", "bird", "cat", "chicken", "tree", "person",
])
def test_opening_keeps_the_original_card_and_finishes_at_the_scene_pose(name):
    assets = LayersScenePreparation(size=SIZE).prepare(job(name)).layers
    scene = _scene(duration=6_000, motion=assets.motion)
    ride, _ = ride_of(assets, scene, None, 1, 2, None)
    assert ride is not None and ride.card is assets.card
    assert ride.intro_ms == 5_000
    assert ride_of(assets, scene, None, 2, 2, None)[0] is None
    world = Image.new("RGB", SIZE, "gray")
    layer = Image.new("RGBA", (70, 33), "blue")
    first = ride.intro(world, layer, 104, 81, 0)
    assert first[0].tobytes() != world.tobytes()
    assert first[1].getbbox() is None
    picture, sprite, x, y = ride.intro(world, layer, 104, 81, ride.intro_ms)
    assert picture.tobytes() == world.tobytes()
    assert sprite.tobytes() == layer.tobytes()
    assert (x, y) == (104, 81)


def test_apron_takeoff_and_touchdown_and_the_bare_plane_gear():
    assert plane_stage("airport", "it runs fast on the runway") == ("airport", "cross")
    assert plane_stage("airport", "it takes off") == ("sky", "rise")
    assert plane_stage("sky", "the airport is below") == ("airport", "descend")
    assert plane_stage("sky", "it lands on the runway") == ("airport", "descend")
    assert altitude("airport", "rise", 0, 2_000) == 0
    assert altitude("airport", "rise", 2_000, 2_000) == 1
    assert altitude("airport", "descend", 2_000, 2_000) == 0
    body = Image.new("RGBA", (128, 70))
    draw = ImageDraw.Draw(body)
    draw.ellipse((4, 19, 120, 43), fill="blue")
    assert bare_belly(body)
    equipped = add_gear(body)
    assert equipped.getbbox()[3] > body.getbbox()[3]
    draw.rectangle((64, 35, 70, 62), fill="blue")
    assert not bare_belly(body)


def test_boat_kind_and_wind_come_from_the_drawing():
    sailboat = Image.new("RGBA", (144, 120))
    draw = ImageDraw.Draw(sailboat)
    draw.polygon([(4, 83), (140, 83), (115, 116), (33, 116)], fill="brown")
    motorboat = sailboat.copy()
    ImageDraw.Draw(motorboat).rectangle((66, 66, 82, 83), fill="black")
    draw.polygon([(79, 14), (79, 83), (20, 81)], fill="orange")
    draw.rectangle((80, 4, 105, 10), fill="red")
    assert has_sail(sailboat) and not has_sail(motorboat)
    assert wind_in_sail(sailboat, .1, 1).tobytes() != wind_in_sail(sailboat, .6, 1).tobytes()
    assert cargo_of("passengers and cargo at the dock") == (True, True, True)
    assert cargo_of("wind fills its sail") == (False, False, False)


class FakeWagonDesigner:
    def __init__(self, picture: bytes):
        self.picture = picture
        self.requests: list[tuple[bytes, str]] = []

    def wagon(self, cut_png, *, kind, accept):
        self.requests.append((cut_png, kind))
        return self.picture if accept(self.picture) else None


def test_train_wagon_uses_the_cut_and_falls_back_to_saved_kind():
    painted = Image.new("RGB", (180, 100), "white")
    draw = ImageDraw.Draw(painted)
    draw.rectangle((15, 32, 164, 71), fill="green")
    draw.ellipse((34, 61, 53, 84), fill="black")
    draw.ellipse((126, 61, 145, 84), fill="black")
    encoded = io.BytesIO()
    painted.save(encoded, "PNG")
    designer = FakeWagonDesigner(encoded.getvalue())
    sprite = wagon_art(b"locomotive cut", "high_speed_train", designer)
    assert designer.requests == [(b"locomotive cut", "high_speed_train")]
    assert sprite is not None and sprite.mode == "RGBA"
    assert (0, 128, 0, 255) in sprite.get_flattened_data()
    assert wagon_art(b"cut", "train", FakeWagonDesigner(b"invalid PNG")) is not None
    assert wagon_art(b"cut", "high_speed_train", None) is not None


def test_child_carriage_is_detected_even_with_a_coupler():
    train = Image.new("RGBA", (210, 105))
    draw = ImageDraw.Draw(train)
    draw.rectangle((5, 24, 95, 77), fill="brown")
    for x in (24, 72):
        draw.ellipse((x, 76, x + 17, 94), fill="black")
    assert not has_wagons(train, ())
    draw.rectangle((95, 75, 111, 78), fill="black")
    draw.rectangle((111, 43, 204, 77), fill="green")
    for x in (130, 175):
        draw.ellipse((x, 76, x + 16, 94), fill="black")
    assert has_wagons(train, ())
