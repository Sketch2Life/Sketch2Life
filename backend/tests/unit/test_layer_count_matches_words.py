"""The numbers put on the drawing are the number the narration says, or there are none."""

from __future__ import annotations

from io import BytesIO

import pytest
from PIL import Image, ImageDraw

from sketch2life.domain.layer_scene import Beat, Event, LayerScene, Subject, plan_scene
from sketch2life.domain.learning_script import largest_count
from sketch2life.infrastructure.story_video.layers.scene.engine import LayersScenePreparation

SIZE = (480, 270)
PINK, PURPLE, BROWN = (255, 160, 200), (150, 80, 200), (120, 70, 40)
MOST_BADGES = 5


def _butterfly(wings_a_side: int) -> Image.Image:
    """A butterfly with one wing a side, or an upper and a lower wing with a notch between."""

    image = Image.new("RGB", (220, 140), "white")
    pen = ImageDraw.Draw(image)
    if wings_a_side == 1:
        pen.ellipse((10, 10, 110, 129), PINK)
        pen.ellipse((109, 10, 209, 129), PURPLE)
    else:
        for left, right in ((10, 108), (112, 210)):
            pen.ellipse((left, 8, right, 74), PINK)
            pen.ellipse((left + 14, 68, right - 14, 132), PURPLE)
    pen.rectangle((104, 22, 115, 117), BROWN)
    return image


def _shown(wings_a_side: int, count: int):
    png = BytesIO()
    _butterfly(wings_a_side).save(png, "PNG")
    assets, _ = LayersScenePreparation(size=SIZE, reader=object())._made(
        png.getvalue(), "local", (1, 1, 19, 19), "butterfly",
    )
    renderer = assets.renderer
    event = Event("count", 400, 3_400, "cánh", count=count)
    list(renderer.frames(LayerScene(4_000, "float", "none", (event,))))
    return renderer.report


def test_the_count_planned_for_a_scene_is_the_number_its_words_say() -> None:
    said = "Lá không có mật, Phấp vỗ bốn cái cánh bay tiếp."
    beat = Beat(said, 0, 4_000, kind="PART", part="cánh", visible_part=True)

    scene = plan_scene(
        beats=(beat,), subject=Subject("bướm", {}, frozenset()), duration_ms=4_000,
        age_months=54, is_first=False, is_last=False,
    )

    counts = [event.count for event in scene.events if event.template == "count"]
    assert counts == [largest_count(said)] == [4]
    assert not any(character.isdigit() for character in said)


def test_four_wings_said_and_four_drawn_get_exactly_four_numbers() -> None:
    report = _shown(wings_a_side=2, count=4)

    assert sorted(report.numbers_shown) == [1, 2, 3, 4]
    assert sorted(report.number_places) == [1, 2, 3, 4]
    assert len(report.number_places) <= MOST_BADGES


@pytest.mark.parametrize(("wings_a_side", "count"), [(1, 4), (2, 3), (2, 6)])
def test_no_number_is_shown_when_the_drawing_cannot_match_the_words(
    wings_a_side: int, count: int,
) -> None:
    report = _shown(wings_a_side, count)

    assert report.number_places == {}
