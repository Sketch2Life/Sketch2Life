"""A plant's trunk and crown are found from its outline, pointed at, and the plant sways."""

from __future__ import annotations

import hashlib
import math
from dataclasses import replace
from unittest.mock import patch

import pytest
from PIL import Image, ImageDraw
from test_layer_plant_cutout import _flower
from test_video_layers_engine import Encoder, Reader, png, scene

from sketch2life.application.services.story_knowledge import observation_facts
from sketch2life.application.video_pipeline.drawn_text import expected_drawn_text
from sketch2life.application.video_pipeline.ports import ScenePrepJob, SceneRenderJob, VideoSource
from sketch2life.application.video_pipeline.timeline_planner import PlannerSubject
from sketch2life.domain.drawn_part_words import part_vocabulary
from sketch2life.domain.drawn_text_check import DrawnText, DrawnTextCheckResult, check_drawn_text
from sketch2life.domain.layer_beats import scene_beats
from sketch2life.domain.layer_scene import Beat
from sketch2life.domain.layer_stage import Proposal, SceneWords
from sketch2life.infrastructure.story_video.layers.families.plant.parts import plant_part_boxes
from sketch2life.infrastructure.story_video.layers.scene.engine import (
    LayersScenePreparation,
    LayersSceneRenderer,
    subject_of,
)
from sketch2life.infrastructure.story_video.layers.scene.renderer import LayerRenderer

_GREEN, _BROWN = (52, 172, 42), (120, 75, 40)


def _tree(trunks: tuple[int, ...] = (200,)) -> Image.Image:
    paper = Image.new("RGB", (400, 460), (246, 246, 244))
    draw = ImageDraw.Draw(paper)
    for x in trunks:
        draw.rectangle((x - 25, 220, x + 25, 430), fill=_BROWN)
    for x, y in ((200, 120), (130, 160), (270, 160), (200, 190)):
        draw.ellipse((x - 80, y - 80, x + 80, y + 80), fill=_GREEN)
    return paper


def _cut(shape: str) -> Image.Image:
    art = Image.new("RGBA", (200, 300), (0, 0, 0, 0))
    draw = ImageDraw.Draw(art)
    if shape == "bush":
        draw.ellipse((10, 60, 190, 299), fill=(*_GREEN, 255))
    elif shape == "card":
        draw.rectangle((0, 0, 199, 299), fill=(*_GREEN, 255))
    elif shape == "pole":
        draw.rectangle((90, 0, 110, 299), fill=(*_BROWN, 255))
    elif shape == "two trunks":
        draw.ellipse((10, 10, 190, 150), fill=(*_GREEN, 255))
        draw.rectangle((50, 140, 70, 299), fill=(*_BROWN, 255))
        draw.rectangle((130, 140, 150, 299), fill=(*_BROWN, 255))
    elif shape == "crown aside":
        draw.ellipse((90, 10, 199, 150), fill=(*_GREEN, 255))
        draw.rectangle((10, 140, 30, 299), fill=(*_BROWN, 255))
        draw.rectangle((10, 130, 110, 150), fill=(*_BROWN, 255))
    return art


def _assets(label: str, drawing: Image.Image):
    data = png(drawing)
    return LayersScenePreparation(reader=Reader("none")).prepare(ScenePrepJob(
        scene=scene(), drawing_sha256=hashlib.sha256(data).hexdigest(),
        subject_labels={"e1": label}, subject_boxes={"e1": (1, 1, 19, 19)}, main_entity_id="e1",
        drawing_png=data,
    )).layers


def _rendered(
    assets, text: str, part: str | None, frames: int = 120, *, observation: bool = False,
):
    encoder = Encoder()
    renderer = LayersSceneRenderer(encode=encoder)
    stay = Proposal(place="garden", light="day", view="medium", action="stay")
    words = tuple(
        SceneWords(
            index, text, "A small sunny garden with soft green grass.", proposed=stay, directed=True
        )
        for index in range(1, 6)
    )
    beat = Beat(text, 300, 3_200, "PART", part, True) if part else Beat(text, 300, 3_200)
    beats = (beat,)
    if observation:
        assert part is not None
        fact = observation_facts(assets.name, [part], count=2)[1]
        beats = scene_beats([(fact["text"], 300, 3_200)], [fact], visible_parts=True)
    # What the plant does is measured on the frame itself, before the shared camera moves it.
    with patch.object(LayerRenderer, "_staged_look", lambda _self, picture, _scene, _ms: picture):
        renderer.render(SceneRenderJob(
            scene=scene(2, frames), keyframe_png=b"", scene_count=5, beats=beats, age_months=60,
            layers=assets, words=words,
        ))
    return renderer.last_report, encoder.frames


def _top_of_crown(frame: Image.Image, box: tuple[int, int, int, int]) -> float:
    band = frame.crop((box[0] - 60, box[1] + 10, box[2] + 60, box[1] + 40)).convert("RGB")
    across = [
        index % band.width for index, (r, g, b) in enumerate(band.getdata())
        if abs(r - _GREEN[0]) + abs(g - _GREEN[1]) + abs(b - _GREEN[2]) < 40
    ]
    return sum(across) / len(across)


def _middle_of_foot(frame: Image.Image, box: tuple[int, int, int, int]) -> float:
    band = frame.crop((box[0], box[3] - 40, box[2], box[3] - 25)).convert("RGB")
    across = [
        index % band.width for index, (r, g, b) in enumerate(band.getdata())
        if abs(r - _BROWN[0]) + abs(g - _BROWN[1]) + abs(b - _BROWN[2]) < 40
    ]
    return sum(across) / len(across)


def test_the_trunk_and_the_crown_of_a_tree_are_found_under_the_names_a_script_uses():
    parts = _assets("cái cây", _tree()).parts

    (left, top, right, bottom), = parts["thân cây"]
    assert .3 < left < .42 and .58 < right < .7 and .5 < top < .65 and bottom > .97
    assert parts["vỏ cây"] == parts["thân"] == parts["thân cây"]
    (left, top, right, bottom), = parts["tán lá"]
    assert left < .03 and right > .97 and top < .03 and .5 < bottom < .62
    assert parts["lá"] == parts["tán lá"]


def test_the_stem_and_the_head_of_a_flower_are_found():
    parts = _assets("bông hoa", _flower(grass=True)).parts

    (left, top, right, bottom), = parts["thân hoa"]
    assert .4 < left < .5 < right < .6 and top > .6 and bottom > .97
    (left, top, right, bottom), = parts["cánh hoa"]
    assert left < .05 and right > .95 and top < .03 and .4 < bottom < .6
    assert "tán lá" not in parts and "vỏ cây" not in parts


@pytest.mark.parametrize("shape", ["bush", "card", "pole", "two trunks", "crown aside"])
def test_an_outline_that_is_not_plainly_a_trunk_under_a_crown_gives_no_place(shape):
    assert plant_part_boxes(_cut(shape), flower=False) == {}
    assert plant_part_boxes(_cut(shape), flower=True) == {}


def test_a_doubled_trunk_is_not_pointed_at():
    assert "thân cây" not in _assets("cái cây", _tree(trunks=(150, 250))).parts


@pytest.mark.parametrize(("text", "part"), [
    ("Phần thẳng ở giữa là thân cây.", "thân cây"),
    ("Vỏ cây bọc quanh thân cây.", "vỏ cây"),
    ("Phía trên cao là tán lá xanh.", "tán lá"),
])
def test_the_named_part_of_a_tree_is_ringed_and_labelled_in_its_scene(text, part):
    report, _frames = _rendered(_assets("cái cây", _tree()), text, part)

    assert report.rings > 0 and report.labels > 0
    assert report.texts == {part}


def _orange(colour) -> bool:
    """Either tone of the crayon orange the ring and its leader are drawn in."""

    red, green, blue = colour
    return red > 200 and 80 < green < 180 and blue < 80


@pytest.mark.parametrize(("label", "part"), [
    ("cái cây", "thân cây"), ("cái cây", "vỏ cây"), ("bông hoa", "thân hoa"),
])
def test_lower_plant_label_stays_beside_the_part_and_leader_joins_its_ring(
    monkeypatch, label, part,
):
    original = LayerRenderer._leader
    leaders = {}

    def record_leader(self, draw, xy, width, drawn):
        start, end = xy
        # Sample before the leader can color its own endpoint.
        leaders[round(self._text_ms * self.fps / 1000)] = (
            start, end, self._shown_picture.getpixel(end)[:3], drawn,
        )
        original(self, draw, xy, width, drawn)

    monkeypatch.setattr(LayerRenderer, "_leader", record_leader)
    drawing = _tree() if label == "cái cây" else _flower(grass=True)
    report, frames = _rendered(
        _assets(label, drawing), f"{part.capitalize()} đứng thẳng.", part, 36,
    )

    assert leaders
    first_label, last_label = report.drawn_text[0], report.drawn_text[-1]
    assert first_label.box == last_label.box
    index = max(leaders)
    start, end, endpoint_color, (silhouette, origin) = leaders[index]
    assert _orange(endpoint_color)
    assert start[1] == end[1]
    assert abs(start[0] - end[0]) >= 3
    assert frames[index].getpixel((round((start[0] + end[0]) / 2), end[1]))[:3] != (255, 255, 255)
    assert _orange(frames[index].getpixel(end)[:3])

    left, top, right, bottom = last_label.box
    assert 0 <= left < right <= frames[index].width
    assert 0 <= top <= end[1] <= bottom <= frames[index].height
    assert end[0] < left or end[0] > right
    x, y = origin
    assert silhouette.crop((
        math.floor(left) - x, math.floor(top) - y,
        math.ceil(right) + 1 - x, math.ceil(bottom) + 1 - y,
    )).getbbox() is None


def test_a_tree_with_no_plain_trunk_gets_no_ring():
    doubled = _assets("cái cây", _tree(trunks=(150, 250)))
    report, _frames = _rendered(doubled, "Vỏ cây bọc quanh thân cây.", "vỏ cây")

    assert report.rings == 0


@pytest.mark.parametrize(("label", "narration", "show_label", "rings"), [
    ("cái cây", "Sờ vào vỏ cây thấy sần sùi.", True, 1),
    # A part the line does not say gets neither a ring nor a pill.
    ("cái cây", "Sờ vào thân cây thấy sần sùi.", False, 0),
    ("ô tô", "Sờ vào vỏ cây thấy sần sùi.", False, 1),
])
def test_bark_pill_passes_drawn_text_check_only_when_spoken_for_a_plant(
    label, narration, show_label, rings,
):
    drawing = _tree()
    tree = _assets("cái cây", drawing)
    assets = tree if label == tree.name else replace(_assets(label, drawing), parts=tree.parts)
    job = SceneRenderJob(
        scene(2, 120), b"", scene_count=5, layers=assets, age_months=60,
        beats=(Beat(narration, 300, 3200, "PART", "vỏ cây", True),),
    )
    source = VideoSource(
        "", "", {}, "", 60, (PlannerSubject("e1", label, "main"),), {}, b"", "", {},
        learning={"scenes": [{"scene_index": 2, "narration": narration, "part": "vỏ cây"}]},
    )
    expected = expected_drawn_text(source, (job,), {2: subject_of(assets)})
    renderer, planned, setting = LayersSceneRenderer()._staged(
        replace(job, expected_drawn_text=expected),
    )
    planned, _ = renderer._ready(planned, setting)
    renderer._frame(planned, 2000, 1.0)

    assert renderer.report.rings == rings
    assert renderer.report.texts == ({"vỏ cây"} if show_label else set())
    caption = DrawnText("caption", narration, 2, 0, 3200, (0, 0, 1, 1))
    assert check_drawn_text(
        (*renderer.report.drawn_text, caption), expected,
        closed_part_words=part_vocabulary(expected.subject_part_words), text_composed=True,
    ) == DrawnTextCheckResult()


@pytest.mark.parametrize(("feature", "expected"), [
    ("vỏ cây sần sùi", "vỏ cây"),
    ("tán lá xòe rộng", "tán lá"),
    ("vỏ cây nâu dưới tán lá xanh", None),
])
def test_backend_observation_rings_only_an_unambiguous_tree_part(feature, expected):
    report, _frames = _rendered(
        _assets("cái cây", _tree()), feature, feature, frames=48, observation=True,
    )

    assert bool(report.rings) is (expected is not None)
    if expected:
        assert report.texts == {expected}


def test_a_flower_with_low_leaves_can_show_its_short_exposed_stem():
    flower = Image.new("RGBA", (150, 160))
    draw = ImageDraw.Draw(flower)
    draw.line((75, 65, 75, 159), fill=_GREEN, width=9)
    draw.ellipse((20, 0, 130, 99), fill="pink")
    draw.ellipse((24, 107, 126, 146), fill=_GREEN)

    parts = plant_part_boxes(flower, flower=True)

    (left, top, right, bottom), = parts["thân hoa"]
    assert .4 < left < .5 < right < .6 and .88 < top < .94 and bottom == 1
    assert .57 < parts["cánh hoa"][0][3] < .67


def test_a_standing_plant_sways_gently_and_comes_back_to_where_it_stood():
    tree = _assets("cái cây", _tree())
    report, frames = _rendered(tree, "Cái cây đứng trong vườn.", None, frames=168)

    box = report.subject_boxes[0]
    tops = [_top_of_crown(frame, box) for frame in frames]
    rest = tops[0]
    assert 6 < max(tops) - rest < 20 and 6 < rest - min(tops) < 20  # to both sides, a little
    assert abs(tops[60] - rest) < 1.5  # one sway is 2.5 seconds: back upright at 60 frames
    # No jump between frames.
    assert max(abs(a - b) for a, b in zip(tops, tops[1:], strict=False)) < 4
    feet = [_middle_of_foot(frame, box) for frame in frames]
    assert max(feet) - min(feet) < 1.5  # the foot stays planted


def test_a_plant_holds_still_while_its_part_is_pointed_at():
    tree = _assets("cái cây", _tree())
    report, frames = _rendered(tree, "Phía trên cao là tán lá xanh.", "tán lá")

    box = report.subject_boxes[0]
    tops = [_top_of_crown(frame, box) for frame in frames]
    assert max(tops[:48]) - min(tops[:48]) > 6  # it sways until the part is named
    assert max(tops[50:95]) - min(tops[50:95]) < 1.5  # and stands still under the ring


def test_a_flower_named_by_its_kind_is_a_plant_and_an_earring_is_not():
    assert _assets("hoa hồng", _flower(grass=False)).family == "static"
    assert _assets("hoa tai", _flower(grass=False)).family is None
