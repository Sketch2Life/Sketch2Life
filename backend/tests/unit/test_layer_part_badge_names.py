"""A part's tag shows the part's name alone: no counter beside it, however the part is counted."""

from __future__ import annotations

import pytest
from PIL import Image, ImageDraw
from test_video_layers_engine import Cutter, Reader, prepared

from sketch2life.domain.layer_scene import Beat, Event, LayerScene, Subject, plan_scene
from sketch2life.domain.layer_stage import Stage
from sketch2life.infrastructure.story_video.layers.core.setting import setting_for

NAMES = ("tai", "mắt", "mũi", "chân", "đuôi", "cánh", "bánh xe", "râu", "vây", "đầu", "thân")


def _texts_drawn(part: str, count: int, located: bool, monkeypatch) -> set[str]:
    assets = prepared(Reader(), Cutter()).layers
    renderer = assets.renderer
    boxes = tuple(assets.parts.get(part, ())) if located else ()
    template = "count" if count else "part"
    event = Event(template, 0, 3_000, part, boxes=boxes, count=count)
    setting = setting_for(Stage("garden"), 2, renderer.size, key="dog", facing=assets.facing)
    scene, frames = renderer._ready(LayerScene(3_000, "rest", "none", (event,)), setting)
    written: set[str] = set()
    plain = ImageDraw.ImageDraw.text

    def text(self, xy, words, *args, **options):
        if options.get("anchor") != "mm":  # a number in its own circle beside a piece is no tag
            written.add(str(words))
        return plain(self, xy, words, *args, **options)

    monkeypatch.setattr(ImageDraw.ImageDraw, "text", text)
    for frame in range(0, frames, 12):
        picture = renderer._frame(scene, frame * 1000 / renderer.fps, renderer.report.motion_scale)
        assert isinstance(picture, Image.Image)
    return written


@pytest.mark.parametrize("count", [0, 2])
@pytest.mark.parametrize("name", NAMES)
def test_a_part_tag_says_only_the_name_of_the_part(name, count, monkeypatch) -> None:
    for located in (True, False):
        written = _texts_drawn(name, count, located, monkeypatch)

        assert written <= {name}
        assert not any(character.isdigit() for words in written for character in words)


def test_a_pair_of_ears_told_in_the_story_is_tagged_with_the_name_alone(monkeypatch) -> None:
    assets = prepared(Reader(), Cutter()).layers
    renderer = assets.renderer
    subject = Subject(assets.name, assets.parts)
    scene = plan_scene(
        beats=[Beat("Na khẽ động đôi tai cụp.", 200, 2_400, "PART", "tai", True)],
        subject=subject, duration_ms=3_000, age_months=60, is_first=False, is_last=False,
    )
    assert any(event.count == 2 for event in scene.events)  # the words count two ears
    setting = setting_for(Stage("garden"), 2, renderer.size, key="dog", facing=assets.facing)
    scene, frames = renderer._ready(scene, setting)
    for frame in range(frames):
        renderer._frame(scene, frame * 1000 / renderer.fps, renderer.report.motion_scale)

    assert "tai" in renderer.report.texts
    written: set[str] = set()
    plain = ImageDraw.ImageDraw.text
    monkeypatch.setattr(
        ImageDraw.ImageDraw, "text",
        lambda self, xy, words, *a, **k: (
            written.add(str(words)), plain(self, xy, words, *a, **k)
        )[1],
    )
    renderer._frame(scene, 2_000, renderer.report.motion_scale)
    assert written == {"tai"}
