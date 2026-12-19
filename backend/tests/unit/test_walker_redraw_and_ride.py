"""The clean redraw of a person or an animal and its told journey, with fakes (no paid call)."""

from __future__ import annotations

import base64
import io
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import numpy as np
import pytest
from motion_drawings import girl_drawing
from PIL import Image, ImageDraw
from test_vehicle_redraw_and_ride import Painter, design_picture, designer
from test_video_layers_engine import Cutter, Reader, job, png, render_job

from sketch2life.domain.layer_stage import SceneWords
from sketch2life.infrastructure.gemini.designer import LIVING_INSTRUCTION, LIVING_VIEWS
from sketch2life.infrastructure.story_video.layers.core.picture_library import (
    PictureLibrary,
    clear_missing,
    missing,
)
from sketch2life.infrastructure.story_video.layers.families.walker import company, jointed, journey
from sketch2life.infrastructure.story_video.layers.families.walker.journey import (
    WALKER_PLACES,
    WALKER_PLATE_NAMES,
    PlaceWorld,
    told_places,
)
from sketch2life.infrastructure.story_video.layers.scene import making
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
        colours = dict(zip(WALKER_PLATE_NAMES, COLOURS, strict=True))
        return {name: png(Image.new("RGB", (640, 360), colours[name])) for name in names}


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
    assert len(tiles) == len(WALKER_PLACES[assets.family]) + sides + 1  # the places of its own family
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
def test_a_story_that_names_no_new_place_keeps_its_place(made: Any, names: Any) -> None:
    scenery = Places()
    assets = made(Redrawer(), scenery)
    asked = (*names, "forest", "garden") if made is animal else names  # told of, never the usual place
    assert scenery.asked == [asked]  # no place of the other family is paid for
    renderer = LayersSceneRenderer()
    assert [ride(assets, index, renderer).name for index in range(1, 6)] == [names[0]] * 5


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


def test_without_painted_places_the_journey_shows_plain_paper_and_reports_them() -> None:
    clear_missing()
    assets = animal(Redrawer(), None)
    assert assets.design is not None and assets.walker is not None and assets.plates == {}
    story = ride(assets, 3, LayersSceneRenderer())
    frame = story.frame(0.5 * story.duration_ms)
    ground = np.asarray(frame)[680:].reshape(-1, 3)
    red, green, blue = np.median(ground, axis=0)
    assert not (green > red + 20 and green > blue + 20)  # no grass is drawn by code
    assert any(tag.endswith("background.walker_place") for tag in missing())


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


def test_the_crossing_light_turns_green_for_crossing() -> None:
    plate = Image.open(
        PictureLibrary(subject="police_officer").find("background.crossing.day.png"),
    ).convert("RGB")
    stop, go = (journey.walk_light(plate, go=on) for on in (False, True))
    red = green = 0
    for x in range(1340, 1430, 3):
        for y in range(120, 370, 3):
            r, g, _ = stop.getpixel((x, y))
            red += r > 220 and g < 120
            r, g, _ = go.getpixel((x, y))
            green += g > 220 and r < 150
    assert red > 20 and green > 20
    blank = Image.new("RGB", (1600, 900), "white")
    assert journey.walk_light(blank, go=True) is blank


def test_nobody_steps_out_while_the_light_is_red() -> None:
    said = "Đèn đỏ, chú đứng chờ. Đèn xanh, chú qua đường."
    story = SimpleNamespace(said=said)
    turns = journey.WalkStory._turns(story, None)  # type: ignore[arg-type]
    assert 0.0 < turns < 1.0


def test_a_person_the_lesson_names_gets_a_drawn_figure_once_asked_for(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    asked: list[str] = []
    page = Image.new("RGB", (200, 320), "white")
    ImageDraw.Draw(page).ellipse((50, 30, 150, 290), fill=(40, 90, 200))
    buffer = io.BytesIO()
    page.save(buffer, "PNG")

    def person(who: str, *, style: bytes | None, accept) -> bytes | None:
        asked.append(who)
        return buffer.getvalue() if accept(buffer.getvalue()) else None

    assert company.mentioned("Bà nội và bố ra đón con.") == ("grandmother", "father")
    assert company.mentioned("Chú công an đi tuần trên phố.") == ()  # kept, not used
    assert company.led_along("Chú đưa bà qua vạch kẻ.", ("grandmother",)) == "grandmother"
    assert company.led_along("Chú vẫy tay chào ông.", ("grandfather",)) is None
    designer = SimpleNamespace(_designer=SimpleNamespace(person=person))
    making._companions(designer, ("father",))
    assert asked == []  # the library holds him: nothing is drawn or paid for
    monkeypatch.setattr(company, "figure", lambda code: None)
    monkeypatch.setattr(company, "walk_frames", lambda code: None)
    found = making._companions(
        SimpleNamespace(_designer=SimpleNamespace(person=person)), ("father",)
    )
    still, steps = found["father"]
    assert asked == [company.PEOPLE["father"][1]]
    assert still.mode == "RGBA" and still.getbbox() is not None and steps is None


@pytest.mark.parametrize(
    ("said", "hugs"),
    [
        ("Mẹ chạy đến đón bé và ôm bé thật chặt.", True),
        ("Mẹ đến đón bé.", True),
        ("Mẹ ôm bé thật chặt.", True),
        ("Bé ôm mẹ.", True),
        ("Cuối cùng bé gặp mẹ.", True),
        ("Bé ngồi chờ mẹ.", False),
        ("Trong công viên, một em bé bị lạc đang khóc.", False),
    ],
)
def test_the_words_of_an_embrace_bring_the_hug(said: str, hugs: bool) -> None:
    assert journey._embraces(said) is hugs
    assert journey._meets_mother(said, True) is hugs


def test_a_story_in_the_yard_is_in_the_garden_and_rain_is_out_of_doors() -> None:
    assert told_places({1: "Vàng chạy ra sân tìm bóng."}, {}, 2) == ["garden", "garden"]
    assert told_places({2: "Trời bỗng mưa."}, {}, 2) == [None, "street"]


def test_the_writers_place_for_a_scene_wins_when_a_plate_of_it_is_at_hand() -> None:
    said = {1: "Đầu bếp muốn nấu nồi canh.", 2: "Đủ rau rồi! Đầu bếp nấu món ngon."}
    where = {1: "A quiet village road.", 2: "A village market with a wide square."}
    known = {"street", "village_market", "kitchen"}
    assert told_places(said, where, 2, known=known) == ["street", "village_market"]
    assert told_places(said, where, 2, known={"kitchen"}) == [None, "kitchen"]
