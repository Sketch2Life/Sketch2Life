"""Pointing a part out never changes the part's own colours: no glow, line or tag is painted
on it."""

from __future__ import annotations

import pytest
from PIL import Image, ImageChops
from test_layer_part_highlight import _rigged
from test_video_layers_engine import Cutter, Reader, prepared

from sketch2life.domain.layer_scene import Event, LayerScene
from sketch2life.domain.layer_stage import Stage
from sketch2life.infrastructure.story_video.layers.renderer import _YELLOW
from sketch2life.infrastructure.story_video.layers.setting import setting_for

PARTS = ("đuôi", "tai", "mũi", "chân", "đầu", "mắt", "thân")
MOMENTS = (300, 1_000, 1_700, 2_600)


def _shown(action: str, part: str, template: str = "part"):
    """Frames of one scene with the part pointed out, the same frames without, and the part's
    drawn pixels in each."""

    assets = prepared(Reader(), Cutter()).layers
    boxes = tuple(assets.parts.get(part, ()))
    count = 2 if template == "count" else 0
    event = Event(template, 0, 3_000, part, boxes=boxes if template == "part" else (), count=count)
    pictures = []
    for events in ((event,), ()):
        renderer = assets.renderer
        setting = setting_for(
            Stage("garden", action=action), 2, renderer.size, key="dog", facing=assets.facing,
        )
        scene, _count = renderer._ready(LayerScene(3_000, "rest", "none", events), setting)
        frames = []
        for ms in MOMENTS:
            picture = renderer._frame(scene, ms, renderer.report.motion_scale)
            bent: list = []
            layer, x, y, corner = renderer._pose(scene, ms, renderer.report.motion_scale, bent=bent)
            solid = Image.new("L", picture.size, 0)
            solid.paste(layer.getchannel("A").point(lambda value: 255 if value else 0), (x, y))
            taught = Image.new("L", picture.size, 0)
            for box in boxes or ((0.0, 0.0, 1.0, 1.0),):
                source = renderer._part_source(box, part, bent)
                left, top, right, bottom = renderer._part_rect(box, corner, source)
                taught.paste(255, (round(left), round(top), round(right), round(bottom)))
            frames.append((picture, ImageChops.multiply(solid, taught)))
        pictures.append(frames)
    return pictures


@pytest.mark.parametrize("action", ["stay", "wag"])
@pytest.mark.parametrize("part", PARTS)
def test_pointing_a_part_out_leaves_every_pixel_of_the_part_as_it_was_drawn(action, part) -> None:
    pointed, plain = _shown(action, part)

    marked = False
    for (with_part, drawn), (without, _drawn) in zip(pointed, plain, strict=True):
        changed = ImageChops.difference(with_part, without).convert("L").point(
            lambda value: 255 if value > 2 else 0
        )
        marked = marked or changed.getbbox() is not None
        assert drawn.getbbox() is not None
        assert ImageChops.multiply(changed, drawn).getbbox() is None  # the part keeps its colours
    assert marked  # and it is pointed out all the same


@pytest.mark.parametrize("part", ["tai", "mắt", "chân"])
def test_a_counted_part_without_a_place_keeps_its_colours_too(part) -> None:
    pointed, plain = _shown("stay", part, template="count")

    for (with_part, drawn), (without, _drawn) in zip(pointed, plain, strict=True):
        changed = ImageChops.difference(with_part, without).convert("L").point(
            lambda value: 255 if value > 2 else 0
        )
        assert ImageChops.multiply(changed, drawn).getbbox() is None


def test_the_glow_is_soft_so_a_thin_part_does_not_read_as_yellow() -> None:
    renderer, event = _rigged()
    grey = (128, 128, 128)

    for ms in MOMENTS:
        scene = renderer._stage(LayerScene(3_000, "rest", "none", (event,)), None)
        bent: list = []
        layer, x, y, corner = renderer._pose(scene, ms, 1.0, bent=bent)
        box = layer.getchannel("A").getbbox()
        shown = (x + box[0], y + box[1], x + box[2], y + box[3])
        picture = Image.new("RGB", renderer.size, grey)
        renderer._behind(picture, scene.events[0], ms, shown, corner, bent, layer, (x, y))
        colours = {colour for _count, colour in picture.getcolors(maxcolors=1 << 20)}
        assert len(colours) > 1  # the part is pointed out
        assert _YELLOW not in colours  # and what is behind the glow still shows through it
