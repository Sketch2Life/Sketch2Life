"""The character sheet: cut into figures, asked from the model picture, kept and played."""

from __future__ import annotations

import array
import io
import wave
from collections.abc import Collection
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from sketch2life.infrastructure.gemini.designer import (
    GeminiDrawingDesigner,
    GeminiRideScenery,
    sheet_instructions,
)
from sketch2life.infrastructure.story_video.layers.core.sheet import (
    aligned,
    cells,
    repeats,
    steadied,
)
from sketch2life.infrastructure.story_video.layers.families.walker.journey import _halt
from sketch2life.infrastructure.story_video.layers.families.walker.mover import (
    WalkerFrames,
    _standing,
)
from sketch2life.infrastructure.story_video.layers.families.walker.redraw import living_mask
from sketch2life.infrastructure.story_video.layers.scene.ride_sound import RATE, bed
from sketch2life.infrastructure.story_video.layers.scene.told_story import _erased, _rub_box
from sketch2life.infrastructure.story_video.saved_pictures import SavedDrawingDesigner


def _sheet(rows: int, columns: int) -> Image.Image:
    page = Image.new("RGB", (200 * columns, 200 * rows), "white")
    draw = ImageDraw.Draw(page)
    for row in range(rows):
        for column in range(columns):
            left = 200 * column + 40 + 15 * (column % 2)  # not quite on the grid
            draw.rectangle((left, 200 * row + 30, left + 90, 200 * row + 170), fill=(40, 60, 200))
    return page


class _Client:
    def __init__(self) -> None:
        self.sources: list[bytes] = []

    def redraw(
        self, source: bytes, instruction: str, *, run: str, attempt: int = 0, aspect: str = "4:3",
    ) -> tuple[str, bytes, object]:
        self.sources.append(source)
        found = io.BytesIO()
        Image.new("RGB", (8, 8), (len(self.sources), 0, 0)).save(found, "PNG")
        return "image/png", found.getvalue(), None


def test_figures_are_cut_in_reading_order_and_stand_on_one_line() -> None:
    found = cells(_sheet(2, 4), 2, 4, living_mask)

    assert found is not None and len(found) == 8
    placed = aligned(found)
    assert len({picture.size for picture in placed}) == 1
    assert {picture.getbbox()[3] for picture in placed} == {placed[0].height}


def test_walk_frames_drawn_at_different_heights_barely_bob() -> None:
    drawn = [Image.new("RGBA", (10, height)) for height in (100, 90, 110, 100)]

    assert [figure.height for figure in steadied(drawn)] == [100, 98, 102, 100]


def test_an_empty_cell_refuses_the_sheet() -> None:
    assert cells(Image.new("RGB", (400, 200), "white"), 1, 2, living_mask) is None


def test_every_sheet_after_the_model_is_drawn_from_the_model(tmp_path: Path) -> None:
    client = _Client()
    painter = GeminiDrawingDesigner.__new__(GeminiDrawingDesigner)
    painter.client = client  # type: ignore[assignment]  # the guard is tested apart
    designer = SavedDrawingDesigner(tmp_path, painter)

    found = designer.sheets(b"cut", kind="animal")

    assert list(found) == ["model", "turnaround", "states", "motion", "drink"]
    assert client.sources == [b"cut", *[found["model"]] * 4]
    assert designer.sheets(b"cut", kind="animal") == found
    assert len(client.sources) == 5


def test_only_an_animal_is_asked_for_the_drinking_picture() -> None:
    assert "drink" in sheet_instructions("animal")
    assert "drink" not in sheet_instructions("person")


def test_a_standing_animal_drinks_only_when_it_has_the_picture() -> None:
    walk = (Image.new("RGBA", (4, 10), (0, 0, 0, 255)),) * 8
    states = {name: Image.new("RGBA", (4, 10), (0, 9, 0, 255)) for name in ("stand", "drink")}

    assert WalkerFrames(walk, states).picture(0.0, 0.0, 0.2, {"drink": 1.0})[0] is states["drink"]
    del states["drink"]
    assert WalkerFrames(walk, states).picture(0.0, 0.0, 0.2, {"drink": 1.0})[0] is states["stand"]


def test_frames_walk_while_it_moves_and_act_while_it_stands() -> None:
    walk = tuple(Image.new("RGBA", (4, 4 + at), (at, 0, 0, 255)) for at in range(8))
    states = {name: Image.new("RGBA", (4, 10), (0, 9, 0, 255)) for name in ("stand", "wave")}
    frames = WalkerFrames(walk, states)

    assert frames.picture(0.5, 1.0, 0.0, {})[0] is walk[4]
    assert frames.picture(0.0, 0.0, 0.2, {"wave": 1.0})[0] is states["wave"]
    assert frames.picture(0.0, 0.0, 0.2, {"wave": 0.1})[0] is states["stand"]


def test_a_raised_trunk_does_not_shrink_the_standing_figure() -> None:
    stand, raised = Image.new("RGBA", (4, 10)), Image.new("RGBA", (4, 10))
    stand.paste((0, 0, 0, 255), (0, 4, 4, 10))
    raised.paste((0, 0, 0, 255), (0, 0, 4, 10))
    frames = WalkerFrames((stand,), {"stand": stand, "wave": raised})

    assert frames.picture(0.0, 0.0, 0.2, {})[1] == 6
    assert frames.picture(0.0, 0.0, 0.2, {"wave": 1.0})[1] == 6


def test_rubbing_out_a_turned_figure_spares_what_reaches_in_from_outside() -> None:
    page = Image.new("RGB", (640, 360), (240, 240, 240))
    draw = ImageDraw.Draw(page)
    draw.rectangle((200, 150, 260, 165), fill=(20, 20, 20))  # an arm, within the box
    draw.rectangle((360, 40, 520, 110), fill=(200, 160, 0))  # a sun, dipping into it

    rubbed = _erased(page, (150, 80, 400, 340), Image.new("L", page.size), turned=True)

    assert rubbed.getpixel((230, 157))[0] > 200
    assert rubbed.getpixel((380, 95)) == (200, 160, 0)


def _walker(leg: int) -> Image.Image:
    figure = Image.new("RGBA", (100, 200))
    draw = ImageDraw.Draw(figure)
    draw.rectangle((30, 0, 70, 110), fill=(40, 60, 200, 255))
    draw.line((50, 110, leg, 199), fill=(40, 60, 200, 255), width=14)
    return figure


def test_a_walk_that_draws_the_same_step_twice_is_noticed() -> None:
    step = [_walker(leg) for leg in (5, 30, 70, 95)]
    other = [_walker(leg) for leg in (95, 70, 30, 5)]
    assert repeats(step + step)
    assert not repeats(step + other)


def test_an_animal_holds_its_trunk_up_while_the_call_is_heard() -> None:
    stand, trunk, step = (Image.new("RGBA", (10, 10), (n, 0, 0, 255)) for n in (1, 2, 3))
    frames = WalkerFrames((step,) * 8, {"stand": stand, "trunk": trunk})
    for seconds in (0.0, 0.2, 0.4, 0.6, 0.8):
        assert frames.picture(0.0, 0.0, seconds, {"call": 1.0})[0] is trunk


def test_an_animal_calls_once_and_whole_where_a_vehicle_honks_twice() -> None:
    sound = io.BytesIO()
    with wave.open(sound, "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(RATE)
        out.writeframes(array.array("h", [20_000, -20_000] * (RATE // 2)).tobytes())  # 1 s

    def loud_ms(whole: bool) -> int:
        made = bed([(0, 6_000)], ["hello"], sound.getvalue(), whole=whole)
        with wave.open(io.BytesIO(made)) as w:
            found = array.array("h", w.readframes(w.getnframes()))
        return sum(abs(v) > 8_000 for v in found) * 1000 // RATE

    assert 900 < loud_ms(True) <= 1_000
    assert 1_000 < loud_ms(False) <= 1_100


def test_a_person_waving_faces_us_steadily() -> None:
    stand, wave_pose, step = (Image.new("RGBA", (10, 10), (n, 0, 0, 255)) for n in (1, 2, 3))
    frames = WalkerFrames((step,) * 8, {"stand": stand, "wave": wave_pose})
    for seconds in (0.0, 0.2, 0.4, 0.6, 0.8):
        assert frames.picture(0.0, 0.0, seconds, {"wave": 1.0})[0] is wave_pose
    assert frames.picture(0.0, 0.0, 0.0, {"wave": 0.55})[0].width < wave_pose.width


def test_a_walker_that_looks_around_turns_both_ways_and_one_that_stands_sways() -> None:
    assert _standing({"around": 1.0}, 0.4)[1] is False
    assert _standing({"around": 1.0}, 2.25)[1] is True  # behind, after a look to us
    assert abs(_standing({}, 0.8)[0]) > 0.5


def test_a_walker_s_places_are_painted_once_without_a_saved_folder() -> None:
    asked: list[str] = []

    class Painter(GeminiRideScenery):
        def paint_places(self, names: Collection[str]) -> dict[str, bytes]:
            asked.extend(names)
            return {name: b"painted" for name in names}

    painter = Painter.__new__(Painter)  # no client: nothing is sent
    painter._places = {}
    for _ in range(2):
        assert set(painter.places(("park", "street"))) == {"park", "street"}
    assert asked == ["park", "street"]


def test_a_walker_stops_to_nod() -> None:
    assert _halt("Bim đi trong vườn. Bim gật đầu vui vẻ.") == 0.5


def test_the_trunk_is_not_put_down_between_a_call_and_its_words() -> None:
    from types import SimpleNamespace

    from sketch2life.infrastructure.story_video.layers.families.walker.journey import _lifts

    beats = [SimpleNamespace(text="Bim khẽ đưa vòi.", start_ms=3_000, end_ms=4_000)]
    assert _lifts(beats, [(1_000, 2_500)]) == [(1_000, 4_000.0)]
    assert _lifts(beats, [(500, 1_000)]) == [(500, 1_000), (3_000.0, 4_000.0)]


def test_companions_and_drinking_are_told_by_the_words() -> None:
    from sketch2life.infrastructure.story_video.layers.families.walker import company
    from sketch2life.infrastructure.story_video.layers.families.walker.journey import _gestures

    assert company.DUCKS.search("Đàn vịt muốn qua đường.")
    assert company.LED.search("Chú dẫn bé về đồn công an.")
    assert not company.CHILD.search("Chú bước đi.")
    assert company.ducks() is not None and company.lost_child() is not None
    assert "trunk" not in _gestures("Bim hút nước bằng vòi.", 0.5)
    assert _gestures("Bim đưa vòi lên.", 0.5)["trunk"] == 1.0


def test_a_board_model_in_another_pose_is_judged_by_the_mean_of_its_measures() -> None:
    from sketch2life.infrastructure.story_video.layers.core.redraw_match import fidelity_scores
    from sketch2life.infrastructure.story_video.layers.families.walker.redraw import (
        board_fidelity,
        living_fidelity,
    )

    purple = (150, 60, 170, 255)
    cut = Image.new("RGBA", (200, 400), (0, 0, 0, 0))
    ImageDraw.Draw(cut).rectangle((20, 20, 180, 380), fill=purple)
    model = Image.new("RGBA", (200, 400), (0, 0, 0, 0))  # same colour and box, half the outline
    draw = ImageDraw.Draw(model)
    draw.rectangle((20, 20, 180, 200), fill=purple)
    draw.rectangle((20, 380, 60, 380), fill=purple)
    draw.rectangle((140, 200, 180, 380), fill=purple)
    mask = model.getchannel("A")
    scores = fidelity_scores(cut, model, mask)
    assert scores["silhouette"] < 0.7
    assert living_fidelity(cut, model, mask) <= scores["silhouette"]
    assert board_fidelity(cut, model, mask) > living_fidelity(cut, model, mask)


def test_the_box_rubbed_out_for_a_redrawn_pose_is_widened_a_little() -> None:
    page = Image.new("RGB", (600, 400), (240, 240, 240))
    ImageDraw.Draw(page).line((395, 100, 410, 130), fill=(20, 140, 40), width=4)  # a wisp outside

    assert _rub_box((150.0, 80.0, 400.0, 340.0)) == (130.0, 59.2, 420.0, 360.8)
    rubbed = _erased(page, _rub_box((150, 80, 400, 340)), Image.new("L", page.size), turned=True)
    assert max(rubbed.getpixel((402, 115))) - min(rubbed.getpixel((402, 115))) < 12


def test_a_rubbed_out_place_keeps_the_grain_and_creases_of_the_paper() -> None:
    rng = np.random.default_rng(5)
    base = 215 + rng.normal(0, 6, (240, 320))
    base[:, 60:62] -= 40  # a crease running down the sheet
    page = Image.fromarray(np.dstack([base, base, base]).clip(0, 255).astype(np.uint8))
    ImageDraw.Draw(page).rectangle((130, 60, 190, 180), fill=(150, 30, 160))  # a drawn figure

    rubbed = np.asarray(_erased(page, (125, 55, 195, 185), None, turned=True), np.float32)
    inside = rubbed[80:160, 140:180, 0]

    assert inside.min() > 150 and inside.std() > 2.0  # no stroke left, and no flat patch
    assert abs(inside.mean() - 215) < 15  # as bright as the sheet round it


def test_a_tail_that_runs_on_past_the_box_goes_with_the_body_and_the_table_is_not_filled() -> None:
    page = Image.new("RGB", (400, 300), (120, 80, 50))  # the table
    draw = ImageDraw.Draw(page)
    draw.rectangle((20, 20, 380, 270), fill=(225, 225, 225))  # the sheet
    draw.rectangle((100, 100, 200, 170), fill=(150, 80, 40))  # the body
    draw.rectangle((200, 110, 245, 120), fill=(150, 80, 40))  # a tail running on past the box
    draw.ellipse((330, 30, 370, 70), fill=(230, 210, 20))  # a sun that is no part of it
    near = Image.new("L", page.size, 255)

    rubbed = np.asarray(
        _erased(page, (95, 95, 205, 175), near, turned=True, sheet=(20, 20, 380, 270)))

    assert rubbed[115, 222].min() > 190  # the tail is gone
    assert rubbed[40, 350, 2] < 100  # the sun stays
    assert (rubbed[285:, :200] == (120, 80, 50)).all()  # the table below the sheet is as it was


def test_a_persons_walk_is_asked_with_knees_and_arms_and_an_animals_as_before() -> None:
    person = sheet_instructions("person")["motion"][1]
    animal = sheet_instructions("animal")["motion"][1]
    assert "arms swing against the legs" in person and "bends at the knee" in person
    assert "holds the same thing" in person  # a ladle stays in the hand in all eight
    for words in ("no toes", "no knees", "tail", "Only the legs", "short natural stride"):
        assert words not in person and words in animal


def test_states_without_walk_frames_are_shown_only_when_the_words_tell_them() -> None:
    stand, trunk, drink = (Image.new("RGBA", (10, 10), (n, 0, 0, 255)) for n in (1, 2, 3))
    frames = WalkerFrames((), {"stand": stand, "trunk": trunk, "drink": drink})

    assert not frames.shows(1.0, 0.2, {})  # walking is left to the code
    assert not frames.shows(0.0, 0.2, {})  # and so is standing
    assert not frames.shows(1.0, 0.2, {"drink": 1.0})
    for moving, told, shown in ((0.0, "drink", drink), (0.0, "call", trunk), (1.0, "call", trunk)):
        assert frames.shows(moving, 0.2, {told: 1.0})
        assert frames.picture(0.0, moving, 0.2, {told: 1.0})[0] is shown


def test_a_skeleton_that_covers_ground_keeps_the_trunk_and_goes_on_stepping() -> None:
    stand, trunk = (Image.new("RGBA", (10, 10), (n, 0, 0, 255)) for n in (1, 2))
    frames = WalkerFrames((), {"stand": stand, "trunk": trunk})

    # The drawing of the raised trunk has still legs: it is shown only to one that stands.
    assert frames.shows(0.0, 0.2, {"call": 1.0}, idles=False)
    assert not frames.shows(1.0, 0.2, {"call": 1.0}, idles=False)
