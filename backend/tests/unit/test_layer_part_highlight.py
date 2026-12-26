"""A taught part is pointed out by a thin glow around it; the child's drawing keeps its colours."""

from __future__ import annotations

import pytest
from PIL import Image, ImageChops, ImageFilter
from test_layer_renderer import LEGS, _art
from test_video_layers_engine import Cutter, Reader, prepared

from sketch2life.domain.layer_scene import Event, LayerScene
from sketch2life.infrastructure.story_video.layers.scene.renderer import LayerRenderer

GREY = (128, 128, 128)


def _glow_of(renderer: LayerRenderer, event: Event, ms: float = 1_000):
    """What the highlight paints on a plain grey picture, with the subject's silhouette there."""

    scene = renderer._stage(LayerScene(3_000, "rest", "none", (event,)), None)
    event = scene.events[0]
    bent: list = []
    layer, x, y, corner = renderer._pose(scene, ms, 1.0, bent=bent)
    box = layer.getchannel("A").getbbox()
    shown = (x + box[0], y + box[1], x + box[2], y + box[3])
    picture = Image.new("RGB", renderer.size, GREY)
    renderer._behind(picture, event, ms, shown, corner, bent, layer, (x, y))
    painted = ImageChops.difference(picture, Image.new("RGB", renderer.size, GREY)).convert("L")
    painted = painted.point(lambda value: 255 if value > 6 else 0)
    drawn = Image.new("L", renderer.size, 0)
    drawn.paste(layer.getchannel("A").point(lambda value: 255 if value else 0), (x, y))
    return painted, drawn


def _rigged() -> tuple[LayerRenderer, Event]:
    assets = prepared(Reader(), Cutter()).layers
    return assets.renderer, Event("part", 0, 3_000, "đuôi", boxes=tuple(assets.parts["đuôi"]))


def _plain() -> tuple[LayerRenderer, Event]:
    renderer = LayerRenderer(_art(), size=(640, 360), fps=12)
    return renderer, Event("part", 0, 3_000, "chân", boxes=(LEGS[0],))


@pytest.mark.parametrize("made", [_rigged, _plain])
def test_part_highlight_never_paints_under_the_drawing(made) -> None:
    renderer, event = made()

    painted, drawn = _glow_of(renderer, event)

    assert painted.getbbox() is not None  # the part is pointed out
    assert ImageChops.multiply(painted, drawn).getbbox() is None  # not one pixel of the drawing


@pytest.mark.parametrize("made", [_rigged, _plain])
def test_part_highlight_is_a_thin_ring_close_to_the_part(made) -> None:
    renderer, event = made()

    painted, drawn = _glow_of(renderer, event)
    reach = max(5, renderer.size[1] // 60)  # 12 px at 720 lines
    near = drawn.filter(ImageFilter.MaxFilter(2 * reach + 1))

    assert ImageChops.subtract(painted, near).getbbox() is None
