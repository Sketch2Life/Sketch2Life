"""FEAT-099 Rev 10: antennae are not legs, and they show which way a subject faces."""

from __future__ import annotations

import hashlib
import io

import pytest
from PIL import Image, ImageDraw
from test_video_layers_engine import PAPER_BOX, Encoder, png, render_job

from sketch2life.application.video_pipeline.ports import ScenePrepJob
from sketch2life.domain.knowledge_card import facts_for_child
from sketch2life.domain.layer_rig import antennae_among
from sketch2life.domain.layer_scene import Beat, plan_scene
from sketch2life.domain.layer_stage import SceneWords
from sketch2life.infrastructure.knowledge.card_repository import KnowledgeCardRepository
from sketch2life.infrastructure.story_video.layers.scene.engine import (
    LayersScenePreparation,
    LayersSceneRenderer,
    subject_of,
)
from sketch2life.infrastructure.story_video.layers.core.parts import PartMask
from sketch2life.infrastructure.story_video.modal_part_reading import PartReading

# The painted bee, as cut: two feelers out to the left at mid height, four legs under the body.
BODY = (0.23, 0.36, 0.72, 0.74)
BEE_LEGS = (
    (0.15, 0.41, 0.24, 0.50), (0.14, 0.50, 0.24, 0.56), (0.21, 0.62, 0.26, 0.75),
    (0.35, 0.72, 0.40, 0.85), (0.49, 0.75, 0.53, 0.85), (0.59, 0.71, 0.66, 0.77),
)


def test_feelers_are_told_from_the_legs_of_a_bee() -> None:
    assert antennae_among(BEE_LEGS, BODY, "con ong") == (0, 1)
    assert antennae_among(BEE_LEGS, BODY, "Bạn kiến nhỏ") == (0, 1)


@pytest.mark.parametrize(
    ("legs", "subject"),
    [
        (BEE_LEGS, "con chó"),  # a dog lifting its paws keeps its legs
        (BEE_LEGS, "con công"),
        (BEE_LEGS[:3], "con ong"),  # without two legs that reach down nothing is said
        (((0.1, 0.4, 0.24, 0.5), (0.72, 0.4, 0.85, 0.5), *BEE_LEGS[3:]), "con kiến"),
        ((*BEE_LEGS[:2], (0.12, 0.3, 0.24, 0.4), *BEE_LEGS[3:]), "con ong"),  # three of them
        (((0.4, 0.41, 0.5, 0.5), *BEE_LEGS[3:]), "con ong"),  # it does not stick out
    ],
)
def test_anything_else_stays_a_leg(legs, subject: str) -> None:
    assert antennae_among(legs, BODY, subject) == ()


def bee() -> tuple[Image.Image, list[PartMask]]:
    """A bee seen from the side, facing left: feelers on the left, four legs below."""

    picture = Image.new("RGB", (400, 300), (247, 244, 236))
    draw = ImageDraw.Draw(picture)
    shapes: list[tuple[str, tuple[int, int, int, int], int]] = [
        ("antenna", (62, 96, 128, 128), 7), ("antenna", (60, 150, 126, 142), 7),
        ("leg", (160, 190, 150, 245), 7), ("leg", (200, 195, 196, 250), 7),
        ("leg", (240, 195, 244, 250), 7), ("leg", (280, 188, 292, 235), 7),
    ]
    parts = []
    for _concept, line, wide in shapes:
        draw.line(line, fill=(20, 20, 20), width=wide)
        mask = Image.new("L", picture.size, 0)
        ImageDraw.Draw(mask).line(line, fill=255, width=wide)
        parts.append(PartMask("leg", mask))  # the cutter calls them all legs
    draw.ellipse((120, 90, 320, 200), fill=(230, 170, 20), outline=(20, 20, 20), width=7)
    body = Image.new("L", picture.size, 0)
    ImageDraw.Draw(body).ellipse((120, 90, 320, 200), fill=255)
    return picture, [PartMask("body", body), *parts]


class Reader:
    def __init__(self, facing: str) -> None:
        self.facing = facing

    def read(self, crop: bytes) -> PartReading:
        return PartReading("wings", self.facing, ())


class Cutter:
    def cut(self, crop: bytes, boxes, window) -> list[PartMask]:
        return [PartMask(part.concept, part.mask.crop(window)) for part in bee()[1]]


class HeadCutter:
    """A cut that names a head on the left side of the subject."""

    def cut(self, crop: bytes, boxes, window) -> list[PartMask]:
        head = Image.new("L", bee()[0].size, 0)
        ImageDraw.Draw(head).ellipse((125, 110, 175, 175), fill=255)
        return [PartMask("head", head.crop(window))]


def prepared(label: str, facing: str = "front", cutter=None):
    data = png(bee()[0])
    preparation = LayersScenePreparation(reader=Reader(facing), cutter=cutter or Cutter())
    job = ScenePrepJob(
        scene=render_job(None).scene, drawing_sha256=hashlib.sha256(data).hexdigest(),
        subject_labels={"e1": label}, subject_boxes={"e1": PAPER_BOX}, main_entity_id="e1",
        drawing_png=data,
    )
    result = preparation.prepare(job)
    assert Image.open(io.BytesIO(result.keyframe_png)).size == (1280, 720)
    return result.layers


@pytest.mark.parametrize("said", ["front", "right"])
def test_a_bee_with_its_feelers_on_the_left_faces_left(said: str) -> None:
    assets = prepared("con ong", said)

    assert assets.facing == "left"
    assert len(assets.parts["râu"]) == 2 and len(assets.parts["chân"]) == 4


def test_a_bee_flies_head_first() -> None:
    assets = prepared("con ong")
    renderer = LayersSceneRenderer(encode=Encoder())
    words = (SceneWords(1, "Bạn ong bay khắp vườn."), SceneWords(2, "Bạn ong bay về tổ."))

    renderer.render(render_job(assets, index=1, words=words))
    crossing = renderer.last_report.subject_boxes
    renderer.render(render_job(assets, index=2, words=words))
    home = renderer.last_report.subject_boxes

    assert crossing[-1][0] < crossing[0][0] - 100
    assert home[-1][0] < home[0][0] - 100  # the hive is on the left
    assert (home[-1][0] + home[-1][2]) / 2 < 1280 * 0.5  # and the bee stops beside it


def test_a_subject_not_known_to_have_feelers_is_left_as_it_was_read() -> None:
    assets = prepared("con vật lạ", "right")

    assert assets.facing == "right" and "râu" not in assets.parts
    assert len(assets.parts["chân"]) == 6


@pytest.mark.parametrize(("said", "looks"), [("front", "left"), ("right", "right")])
def test_a_head_on_one_side_answers_only_a_reading_that_names_no_side(said, looks) -> None:
    assert prepared("con vật lạ", said, HeadCutter()).facing == looks


@pytest.mark.parametrize(
    ("part", "said", "count"),
    [("râu", "Bạn ong có hai cái râu.", 2), ("chân", "Tranh của con vẽ bốn cái chân.", 4)],
)
def test_feelers_and_legs_are_each_counted_on_their_own(part: str, said: str, count: int) -> None:
    assets = prepared("con ong")

    scene = plan_scene(
        beats=[Beat(said, 400, 3_000, "PART", part)], subject=subject_of(assets),
        duration_ms=6_000, age_months=84, is_first=False, is_last=False,
    )

    (event,) = scene.events
    assert (event.template, event.label, event.count) == ("count", part, count)
    assert sorted(event.boxes) == sorted(assets.parts[part])


def test_the_bee_card_teaches_the_antennae_also_when_nobody_listed_them() -> None:
    cards = KnowledgeCardRepository().all_cards()
    card = next(item for item in cards if item.card_id == "vi.insects.bee")

    told = facts_for_child(card, age_months=84, visible_features=())

    assert any(fact.part == "râu" and "ngửi" in fact.text for fact in told)


def test_two_feelers_one_over_the_other_are_numbered_from_the_side_each_at_its_tip() -> None:
    assets = prepared("con ong")
    renderer = LayersSceneRenderer(encode=Encoder())
    beat = Beat("Bạn ong có hai cái râu.", 0, 1_500, "PART", "râu")

    renderer.render(render_job(assets, index=2, beats=[beat]))

    report = renderer.last_report
    (x1, y1), (x2, y2) = report.number_places[1], report.number_places[2]
    left = report.subject_boxes[-1][0]
    assert x1 == x2 < left and report.numbers_over_subject == 0
    assert y2 - y1 >= 2 * report.number_radius  # one over the other, counted from the top
    (u1, v1), (u2, v2) = report.number_points[1], report.number_points[2]
    assert v2 - v1 > 20 and max(u1, u2) - left < 40  # each line ends at its own tip
