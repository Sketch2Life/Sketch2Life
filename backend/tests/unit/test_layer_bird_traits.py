"""What a bird does follows from what its drawing shows, not from which bird it is: the same
drawing named as another bird with the same traits moves the same way."""

from __future__ import annotations

import pytest
from motion_drawings import bird_drawing
from PIL import Image, ImageDraw, ImageOps
from test_video_layers_engine import job

from sketch2life.infrastructure.story_video.layers.scene.engine import LayersScenePreparation


def _standing_bird() -> Image.Image:
    """A bird seen from the side, standing on two legs with toes: body, head joined to it, a
    beak, a comb, a wing drawn inside the body and a tail."""

    picture = Image.new("RGB", (900, 680), "#f4f1ea")
    draw = ImageDraw.Draw(picture)
    draw.ellipse((300, 200, 640, 420), outline="#e07a2e", width=9)
    draw.ellipse((380, 260, 540, 360), outline="#c8262b", width=7)
    draw.ellipse((230, 130, 360, 260), outline="#e07a2e", width=9)
    draw.polygon(((235, 180), (160, 200), (235, 215)), fill="#f2c318")
    draw.ellipse((250, 100, 330, 150), fill="#d0202a")
    draw.line((640, 260, 760, 180), fill="#c8262b", width=8)
    for x in (390, 560):
        draw.line((x, 415, x - 10, 560), fill="#e07a2e", width=7)
        draw.line((x - 10, 560, x - 45, 575), fill="#e07a2e", width=6)
        draw.line((x - 10, 560, x + 25, 575), fill="#e07a2e", width=6)
    return picture


def _behaviour(label: str, drawing: Image.Image) -> tuple[object, ...]:
    layers = LayersScenePreparation(reader=None, cutter=None, size=(640, 360)).prepare(
        job(label=label, drawing=drawing),
    ).layers
    return (
        layers.family, layers.motion, layers.facing, layers.renderer._walking_bird,
        sorted(part.concept for part in layers.masks), sorted(layers.parts),
    )


@pytest.mark.parametrize("mirrored", [False, True])
def test_any_bird_standing_on_two_legs_walks_like_any_other(mirrored: bool) -> None:
    drawing = _standing_bird()
    if mirrored:
        drawing = ImageOps.mirror(drawing)
    chicken = _behaviour("con gà", drawing)
    assert chicken[3] is True and chicken[0] == "legs"  # it walks on its legs
    for other in ("con vịt", "con chim", "con chim sẻ"):
        assert _behaviour(other, drawing) == chicken, other


def test_a_perched_bird_behaves_the_same_whatever_its_name() -> None:
    drawing = bird_drawing()
    chicken = _behaviour("con gà", drawing)
    for other in ("con vịt", "con chim"):
        assert _behaviour(other, drawing) == chicken, other
