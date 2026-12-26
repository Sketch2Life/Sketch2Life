from io import BytesIO

import pytest
from PIL import Image, ImageDraw
from test_layer_renderer import _art, _scene

from sketch2life.domain.layer_places import grounded, place_for
from sketch2life.domain.layer_stage import Stage, _suits
from sketch2life.infrastructure.story_video.layers.core.art import SubjectArt
from sketch2life.infrastructure.story_video.layers.core.backdrop import painted_backdrop
from sketch2life.infrastructure.story_video.layers.scene.engine import LayersScenePreparation
from sketch2life.infrastructure.story_video.layers.core.painted import ScenePictures
from sketch2life.infrastructure.story_video.layers.scene.renderer import LayerRenderer, _water_level
from sketch2life.infrastructure.story_video.layers.core.setting import setting_for

SIZE = (320, 180)


def plate():
    image = Image.new("RGB", SIZE, (220, 220, 210))
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 70, 319, 125), fill=(80, 150, 200))
    draw.rectangle((0, 126, 319, 179), fill=(210, 180, 130))
    return image


@pytest.mark.parametrize("label", [
    "sailboat", "boat", "ship", "canoe", "thuy\u1ec1n bu\u1ed3m", "t\u00e0u th\u1ee7y",
])
def test_boat_subject_is_water_family(label):
    image = Image.new("RGB", (200, 200), "white")
    draw = ImageDraw.Draw(image)
    draw.polygon([(30, 120), (170, 120), (145, 160), (55, 160)], fill="blue")
    draw.polygon([(98, 25), (98, 120), (155, 115)], fill="yellow")
    encoded = BytesIO()
    image.save(encoded, format="PNG")
    prep = LayersScenePreparation(size=SIZE)
    assets, _ = prep._made(encoded.getvalue(), "boat-test", (0, 0, 20, 20), label)
    assert assets.family == "boat"
    assert assets.motion == "sway"
    assert assets.place == place_for("clouds", "sway", "boat") == "water"
    assert _suits("water", "boat") and _suits("pond", "boat")
    assert not grounded("sway", "boat", "pond")


def test_boat_keel_stays_in_water_and_ground_subject_stays_on_ground():
    picture = ScenePictures(plate())
    image = Image.new("RGBA", (100, 100), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.polygon([(5, 72), (95, 72), (80, 95), (20, 95)], fill="blue")
    draw.polygon([(50, 5), (50, 72), (85, 68)], fill="yellow")
    boat = LayerRenderer(SubjectArt(image), size=SIZE, fps=12, family="boat")
    setting = setting_for(Stage("water", action="stay"), 1, SIZE, key="boat", painted=picture)
    list(boat.frames(_scene(duration=1000, motion="sway"), setting))
    assert not boat._on_ground
    assert all(70 <= box[3] < 126 for box in boat.report.subject_boxes)
    dog = LayerRenderer(_art(), size=SIZE, fps=12, family="legs")
    ground = setting_for(Stage("garden", action="stay"), 1, SIZE, key="dog", painted=picture)
    list(dog.frames(_scene(duration=1000), ground))
    assert dog._on_ground
    assert all(abs(box[3] - round(ground.backdrop.ground_y * SIZE[1])) <= 1
               for box in dog.report.subject_boxes)


def test_picture_without_water_keeps_the_ground_line():
    backdrop = painted_backdrop(Image.new("RGB", SIZE, (200, 170, 130)), .79, SIZE, "water")
    assert _water_level(backdrop) == backdrop.ground_y
