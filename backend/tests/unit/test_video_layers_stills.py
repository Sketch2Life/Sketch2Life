"""FEAT-099 P5: a still of each scene of a learning script, for the adult to see first."""

from __future__ import annotations

import hashlib
import io
from contextlib import contextmanager
from dataclasses import replace

import pytest
from PIL import Image
from pinned_recipes import load_recipe

from sketch2life.application.video_pipeline.ports import VideoPipelineError, VideoSource
from sketch2life.application.video_pipeline.timeline_planner import PlannerSubject
from sketch2life.benchmark.part_masks.scoring_set import draw_subject
from sketch2life.domain.layer_beats import scene_facts
from sketch2life.infrastructure.story_video.layers.scene.engine import LayersScenePreparation
from sketch2life.infrastructure.story_video.layers.scene.stills import LayersSceneStills
from sketch2life.infrastructure.story_video.video_worker import library_studio

DOG = draw_subject(load_recipe("dog"), "filled")
FACTS = [
    {"id": "f1", "kind": "PART", "part": "chân", "key_terms": ["chân"]},
    {"id": "f2", "kind": "USE", "part": None, "key_terms": ["giữ nhà"]},
]
LEARNING = {
    "title": "Chó",
    "facts": FACTS,
    "scenes": [
        {"scene_index": 1, "narration": "Đây là chú chó.", "fact_id": None},
        {"scene_index": 2, "narration": "Chó có bốn chân. Chó giữ nhà.", "fact_id": "f1",
         "also_fact_id": "f2"},
        {"scene_index": 3, "narration": "Chào bạn chó.", "fact_id": None},
    ],
}


def png() -> bytes:
    out = io.BytesIO()
    DOG.image.save(out, "PNG")
    return out.getvalue()


def source() -> VideoSource:
    data = png()
    return VideoSource(
        run_id="run-1", story_sha256="a" * 64, story={"title": "Chó"}, topic="", age_months=84,
        subjects=(PlannerSubject("e1", "con chó", "main"),), activity={}, drawing_png=data,
        drawing_sha256=hashlib.sha256(data).hexdigest(), subject_boxes={"e1": (1, 1, 19, 19)},
        learning=LEARNING,
    )


class Sources:
    def __init__(self, value: VideoSource | None) -> None:
        self.value, self.asked = value, []

    def read(self, request):
        self.asked.append((request.run_id, request.story_revision_id, request.script_hash))
        return self.value


def stills(value: VideoSource | None, preparation=None) -> LayersSceneStills:
    preparation = preparation or LayersScenePreparation()
    return LayersSceneStills(Sources(value), preparation, library_studio())


def test_every_scene_of_the_script_has_a_small_picture() -> None:
    service = stills(source())

    found = service.read("run-1", "rev-1")

    assert [index for index, _picture in found] == [1, 2, 3]
    pictures = [Image.open(io.BytesIO(data)) for _index, data in found]
    assert {(picture.format, picture.size) for picture in pictures} == {("JPEG", (640, 360))}
    assert len({data for _index, data in found}) == 3  # each shows its own moment
    assert service._sources.asked == [("run-1", "rev-1", "")]




def test_the_same_script_gives_the_same_pictures() -> None:
    assert stills(source()).read("run-1", "rev-1") == stills(source()).read("run-1", "rev-1")


def test_a_scene_told_in_the_garden_shows_the_librarys_garden() -> None:
    scene = {"scene_index": 1, "narration": "Chó đứng yên trong khu vườn.", "fact_id": None}
    value = replace(source(), learning={**LEARNING, "scenes": [scene]})

    (_index, data), = stills(value).read("run-1", "rev-1")

    top = Image.open(io.BytesIO(data)).convert("RGB").resize((8, 8)).getpixel((0, 0))
    assert max(abs(a - b) for a, b in zip(top, (247, 243, 232), strict=True)) > 20  # not paper


@pytest.mark.parametrize("value", [None, replace(source(), learning=None)])
def test_no_pictures_without_a_learning_script(value) -> None:
    assert stills(value).read("run-1", "rev-1") == ()


def test_a_drawing_that_cannot_be_prepared_gives_no_pictures() -> None:
    class Broken:
        def assets(self, *_args):
            raise VideoPipelineError("VIDEO_SCENE_PREPARE_INPUT_INVALID")

    assert stills(source(), Broken()).read("run-1", "rev-1") == ()


def test_the_facts_of_a_scene_are_its_first_and_its_second() -> None:
    assert [fact["id"] for fact in scene_facts(LEARNING, 2)] == ["f1", "f2"]
    assert scene_facts(LEARNING, 1) == [] and scene_facts({}, 1) == []


@pytest.mark.parametrize("asked", [False, True])
def test_only_a_redraw_request_uses_the_redrawing_preparation(asked: bool) -> None:
    used: list[str] = []

    @contextmanager
    def redrawn(run_id, wanted):
        used.append(run_id)
        assert wanted()
        yield LayersScenePreparation()

    service = LayersSceneStills(
        Sources(source()), LayersScenePreparation(), library_studio(), redrawn,
    )

    assert len(service.read("run-1", "rev-1", redraw=asked)) == 3
    assert used == (["run-1"] if asked else [])


def test_a_subject_that_cannot_be_redrawn_has_no_picture_instead_of_the_raw_cut() -> None:
    @contextmanager
    def redrawn(run_id, wanted):
        yield LayersScenePreparation(require_redraw=True)

    chicken = replace(source(), subjects=(PlannerSubject("e1", "con gà trống", "main"),))
    service = LayersSceneStills(
        Sources(chicken), LayersScenePreparation(), library_studio(), redrawn,
    )

    assert service.read("run-1", "rev-1", redraw=True) == ()
