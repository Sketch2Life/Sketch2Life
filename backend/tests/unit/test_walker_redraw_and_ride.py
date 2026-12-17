"""The clean redraw of a person or an animal and its told journey, with fakes (no paid call)."""

from __future__ import annotations

import base64
import io
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from motion_drawings import girl_drawing
from PIL import Image
from test_vehicle_redraw_and_ride import Painter, design_picture, designer
from test_video_layers_engine import Cutter, Reader, job, png, render_job

from sketch2life.domain.layer_stage import SceneWords
from sketch2life.infrastructure.gemini.designer import LIVING_INSTRUCTION, LIVING_VIEWS
from sketch2life.infrastructure.story_video.layers.families.walker import jointed, journey
from sketch2life.infrastructure.story_video.layers.families.walker.journey import (
    WALKER_PLATE_NAMES,
    PlaceWorld,
    told_places,
)
from sketch2life.infrastructure.story_video.layers.scene.engine import (
    LayersScenePreparation,
    LayersSceneRenderer,
)

WORDS = tuple(SceneWords(index, "Bạn ấy đi trên con đường.") for index in range(1, 6))


class Redrawer:
    """A faithful redraw is the cut itself; ``change`` makes it something else."""

    def __init__(self, change: Any = None) -> None:
        self.change, self.asked = change, []

    def design(self, cut_png: bytes, *, accept: Any, living: bool = False) -> bytes | None:
        self.asked.append(("design", living))
        found = cut_png if self.change is None else png(self.change(_opened(cut_png)))
        return found if accept(found) else None

    def views(self, cut_png: bytes, *, accept: Any, living: bool = False) -> dict[str, bytes]:
        self.asked.append(("views", living))
        return {name: cut_png for name in LIVING_VIEWS if accept(cut_png)}


COLOURS = tuple((60 + 17 * at, 90 + 11 * at, 120 + 7 * at) for at in range(len(WALKER_PLATE_NAMES)))


class Places:
    def __init__(self) -> None:
        self.asked: list[tuple[str, ...]] = []

    def plates(self) -> dict[str, bytes]:
        raise AssertionError("a walker never asks for the road plates")

    def places(self, names: tuple[str, ...]) -> dict[str, bytes]:
        self.asked.append(tuple(names))
        colours = COLOURS
        return {
            name: png(Image.new("RGB", (640, 360), colour))
            for name, colour in zip(names, colours, strict=True)
        }


def _opened(data: bytes) -> Image.Image:
    return Image.open(io.BytesIO(data)).convert("RGB")


def _green(picture: Image.Image) -> Image.Image:
    red, green, blue = picture.split()
    return Image.merge("RGB", (green, red, blue))


def animal(given: Any, scenery: Any) -> Any:
    preparation = LayersScenePreparation(
        reader=Reader(), cutter=Cutter(), size=(640, 360), designer=given, scenery=scenery,
    )
    return preparation.prepare(job()).layers


def child(given: Any, scenery: Any) -> Any:
    preparation = LayersScenePreparation(size=(640, 360), designer=given, scenery=scenery)
    return preparation.prepare(job(label="girl", drawing=girl_drawing())).layers


def ride(assets: Any, index: int, renderer: LayersSceneRenderer) -> Any:
    return renderer._staged(render_job(assets, index, count=5, words=WORDS))[0].ride


@pytest.mark.parametrize("made", [animal, child])
def test_a_faithful_redraw_takes_the_five_scene_journey_on_its_own_feet(made: Any) -> None:
    given = Redrawer()
    assets = made(given, Places())
    assert given.asked == [("design", True), ("views", True)]
    assert assets.design is not None and assets.walker is not None and assets.card is not None
    renderer = LayersSceneRenderer(asset_safety=lambda grid: "SAFE")
    stories = [ride(assets, index, renderer) for index in range(1, 6)]
    assert [story.role for story in stories] == ["intro", "hello", "stop", "bridge", "sunset"]
    tiles = renderer._asset_tiles([render_job(assets, 1, count=5, words=WORDS)])
    # every place, the other sides and the redraw itself are all checked
    sides = len(assets.walker.views)
    assert len(tiles) == len(WALKER_PLATE_NAMES) + sides + 1
    for story in stories:
        for share in (0.05, 0.5, 0.95):
            assert story.frame(share * story.duration_ms).size == (1280, 720)


@pytest.mark.parametrize("made", [animal, child])
def test_its_feet_keep_to_the_ground_as_it_walks_and_its_legs_move(made: Any) -> None:
    walker = made(Redrawer(), Places()).walker
    frames, soles = [], []
    for step in range(8):
        frame = Image.new("RGBA", (1280, 720))
        walker.draw(frame, 640, 600, travelled=step * 17.0, moving=1.0)
        solid = frame.getchannel("A").point(lambda value: 255 if value > 200 else 0)
        soles.append(solid.getbbox()[3])
        frames.append(frame.tobytes())
    assert max(soles) - min(soles) <= 12 and all(abs(sole - 600) <= 14 for sole in soles)
    assert len(set(frames)) > 4
    still = [Image.new("RGBA", (1280, 720)) for _ in range(2)]
    for frame, travelled in zip(still, (0.0, 90.0), strict=True):
        walker.draw(frame, 640, 600, travelled=travelled)
    assert still[0].tobytes() == still[1].tobytes()  # standing, the ground covered is not felt


@pytest.mark.parametrize(
    ("made", "names"),
    [
        (animal, ("meadow", "pond", "garden_path", "yellow_flower", "meadow_sunset")),
        (child, ("street", "crossing", "station", "park", "street_sunset")),
    ],
)
def test_a_story_that_names_no_place_takes_the_places_of_its_kind(made: Any, names: Any) -> None:
    scenery = Places()
    assets = made(Redrawer(), scenery)
    assert scenery.asked == [WALKER_PLATE_NAMES]
    renderer = LayersSceneRenderer()
    assert [ride(assets, index, renderer).name for index in range(1, 6)] == list(names)


def test_the_places_follow_what_the_story_says() -> None:
    said = {
        1: "Bé muốn ngắm một bông hoa trong vườn.",
        2: "Lá rụng phủ lối đi.",
        3: "Cỏ xanh mềm dưới chân.",
        4: "Bông hoa hiện ra.",
        5: "Bé đến bên bông hoa.",
    }
    assert told_places(said, {}, 5) == [
        "garden_path", "garden_path", "meadow", "yellow_flower", "yellow_flower",
    ]


def test_a_painted_place_is_panned_across_once_and_never_repeated() -> None:
    plate = Image.new("RGB", (1280, 720), (0, 0, 0))
    plate.paste((255, 0, 0), (900, 0, 1000, 720))  # one landmark
    world = PlaceWorld(plate, 4_000.0, start=0.0, roll=900.0)
    seen = []
    for s in range(0, 901, 90):
        red = np.asarray(world.behind(float(s), 0.0).convert("RGB"))[360, :, 0] > 128
        seen.append(int(np.count_nonzero(np.diff(red.astype(np.int8)) == 1)))
    assert max(seen) == 1


def test_without_painted_places_the_journey_goes_through_a_drawn_meadow() -> None:
    assets = animal(Redrawer(), None)
    assert assets.design is not None and assets.walker is not None and assets.plates == {}
    story = ride(assets, 3, LayersSceneRenderer())
    frame = story.frame(0.5 * story.duration_ms)
    ground = np.asarray(frame)[680:].reshape(-1, 3)
    red, green, blue = np.median(ground, axis=0)
    assert green > red and green > blue  # grass underfoot, not a road


def test_an_unfaithful_or_missing_redraw_leaves_the_video_as_it_was() -> None:
    def frames(assets: Any) -> list[bytes]:
        drawn = LayersSceneRenderer().frames_of(render_job(assets, 2, count=5, words=WORDS))[1]
        return [frame.tobytes() for frame in drawn]

    plain = animal(None, None)
    refused = animal(Redrawer(_green), Places())
    assert refused.design is None and refused.walker is None and refused.plates is None
    assert frames(refused) == frames(plain)


def test_a_living_subject_is_asked_for_with_its_own_fixed_words(tmp_path: Path) -> None:
    painter = Painter(design_picture())
    designer(painter, tmp_path / "ledger.json").design(png(design_picture()), living=True)
    parts = painter.sent[0]["contents"][0]["parts"]
    assert parts[1] == {"text": LIVING_INSTRUCTION} and "vehicle" not in LIVING_INSTRUCTION
    assert base64.b64decode(parts[0]["inlineData"]["data"]) == png(design_picture())


def test_a_walk_stops_at_the_words_that_stop_it_and_acts_them_out() -> None:
    said = "Kem đi dạo trong công viên. Chú nhìn quanh. Chú vẫy tay chào."
    assert journey._halt(said) == pytest.approx(1 / 3)
    assert journey._gestures(said, 0.5)["around"] > 0.9
    assert journey._gestures(said, 0.85)["wave"] > 0.9
    assert not any(journey._gestures(said, 0.15).values())
    assert journey._gestures("Bim vẫy đôi tai to.", 0.5)["ears"] > 0.9


def test_a_jointed_person_keeps_its_soles_on_the_ground_when_it_stands() -> None:
    leg = Image.new("RGBA", (20, 60), (20, 90, 40, 255))
    body = Image.new("RGBA", (80, 140))
    body.paste((20, 90, 40, 255), (20, 20, 60, 90))
    legs = [
        jointed._Leg(leg, (left, 80), (left + 10.0, 85.0), 55.0, phase)
        for left, phase in ((22, 0.0), (40, 0.5))
    ]
    walker = jointed.Jointed((80, 140), body, legs, kind="person")

    def sole(picture: Image.Image) -> int:
        box = picture.getbbox()
        assert box is not None
        return box[3] - walker.pad

    standing = walker.pose(0.0, 0.0, 0.0)
    assert sole(standing) == 140
    assert abs(sole(walker.pose(0.25, 1.0, 0.0)) - 140) <= 6
    assert walker.pose(0.25, 1.0, 0.0).tobytes() != standing.tobytes()
