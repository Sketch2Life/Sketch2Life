"""A person bends down in its own drawn poses: the words that ask for them, the board's fifth
band, its cut into three figures, and the rig that shows them while something is picked."""

from __future__ import annotations

import io
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import numpy as np
import pytest
from PIL import Image, ImageDraw, ImageOps

from sketch2life.infrastructure.gemini import board, designer
from sketch2life.infrastructure.story_video.layers.core.art import cut_subject
from sketch2life.infrastructure.story_video.layers.core.picture_library import reading_as
from sketch2life.infrastructure.story_video.layers.families.person import auto_person, bend
from sketch2life.infrastructure.story_video.layers.families.walker.redraw import living_mask
from sketch2life.infrastructure.story_video.layers.scene import engine, making
from sketch2life.infrastructure.story_video.layers.scene.gestures import amount_at
from sketch2life.infrastructure.story_video.saved_pictures import SavedDrawingDesigner

_CLOTH = (150, 60, 170)
_SKIN = (240, 170, 120)
_SHOE = (25, 25, 25)
_GROUND = (193, 177, 168)  # the pale smear a board may draw under crouching figures


def _png(picture: Image.Image) -> bytes:
    out = io.BytesIO()
    picture.save(out, format="PNG")
    return out.getvalue()


def _page(bands: int) -> bytes:
    picture = Image.new("RGB", (1200, 1200), "white")
    draw = ImageDraw.Draw(picture)
    for index in range(bands):
        top = 40 + index * 210
        for cell in range(4):
            draw.rectangle((60 + cell * 280, top, 260 + cell * 280, top + 150), fill=(170, 80, 30))
    return _png(picture)


def _bending(draw: ImageDraw.ImageDraw, left: int, floor: int, tall: int, *, reach: bool) -> None:
    """One figure that faces left, ``tall`` high on ``floor``: head, body, two shoes, and with
    ``reach`` an arm that goes down before the shoes."""

    top = floor - tall
    draw.ellipse((left + 40, top, left + 130, top + 90), fill=_SKIN)
    draw.rectangle((left + 60, top + 90, left + 150, floor - 16), fill=_CLOTH)
    draw.rectangle((left + 60, floor - 16, left + 150, floor), fill=_SHOE)
    if reach:
        draw.rectangle((left, top + 120, left + 60, top + 140), fill=_CLOTH)
        draw.rectangle((left, top + 140, left + 20, floor - 60), fill=_SKIN)


def _band(heights: tuple[int, int, int] = (420, 330, 240), *, ground: bool = False) -> Image.Image:
    picture = Image.new("RGB", (1500, 520), "white")
    draw = ImageDraw.Draw(picture)
    if ground:
        draw.rectangle((40, 452, 1460, 470), fill=_GROUND)
    for index, tall in enumerate(heights):
        _bending(draw, 170 + index * 500, 460, tall, reach=index > 0)
    return picture


def _figure() -> Image.Image:
    image = Image.new("RGBA", (300, 700), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    ink = (200, 60, 60, 255)
    draw.ellipse((80, 10, 220, 190), fill=ink)  # head
    draw.rectangle((140, 190, 160, 215), fill=ink)  # neck
    draw.rectangle((105, 215, 195, 400), fill=ink)  # body
    draw.rectangle((40, 225, 105, 250), fill=ink)  # one arm held out
    draw.rectangle((118, 400, 145, 690), fill=ink)  # legs
    draw.rectangle((155, 400, 182, 690), fill=ink)
    return image


def _poses() -> list[Image.Image]:
    cut = bend.figures(_band(), living_mask)
    assert cut is not None
    return cut


def _top_and_floor(frame: Image.Image) -> tuple[int, int]:
    box = frame.getchannel("A").point(lambda v: 255 if v > 96 else 0).getbbox()
    assert box is not None
    return box[1], box[3]


def test_the_words_that_bend_down_are_whole_words() -> None:
    assert bend.told("Cô nhẹ nhàng cúi xuống hái một bông.")
    assert bend.told("Bé NHẶT chiếc lá.")
    assert bend.told("Cô ngồi xuống bên luống hoa.")
    assert not bend.told("Bác thái rau thật nhanh.")  # "thái" only holds the letters of "hái"
    assert not bend.told("Cô đi vào lớp.")


def test_a_board_is_asked_for_a_fifth_band_only_with_bend_words() -> None:
    plain = board.board_words("the states.", "the walk.")
    bent = board.board_words("the states.", "the walk.", board.BEND_WORDS)

    assert "exactly four horizontal bands" in plain and "Band 5" not in plain
    assert "exactly five horizontal bands" in bent
    assert "Band 5: " + board.BEND_WORDS in bent
    for asked in ("half bent", "crouched low", "Both shoes stay flat", "never smaller"):
        assert asked in board.BEND_WORDS


def test_a_fifth_band_is_cut_as_the_bend_sheet_only_when_asked_for() -> None:
    assert board.split(_page(5)) is None  # a board not asked for it has exactly four bands
    sheets = board.split(_page(5), bend=True)
    assert sheets is not None
    assert set(sheets) == {"turnaround", "states", "motion", "bend"}
    without = board.split(_page(4), bend=True)  # asked for, not drawn: the board is still used
    assert without is not None and set(without) == {"turnaround", "states", "motion"}


def test_a_person_board_carries_the_bend_band_and_drops_one_that_is_refused(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    asked = []
    instance = object.__new__(designer.GeminiDrawingDesigner)

    def sheet(
        source: bytes, name: str, words: str, aspect: str, run: str, accept: Any,
        attempts: int = 2,
    ) -> bytes | None:
        asked.append(words)
        return _page(5) if accept(name, _page(5)) else None

    monkeypatch.setattr(instance, "_sheet", sheet)
    found = instance._board(b"model", "person", "run", lambda _name, _found: True, bends=True)
    refused = instance._board(
        b"model", "person", "run", lambda name, _found: name != "bend", bends=True)
    plain = instance._board(b"model", "person", "run", lambda _name, _found: True)

    assert "Band 5: " + board.BEND_WORDS in asked[0]
    assert set(found) == {"turnaround", "states", "motion", "bend"}
    assert set(refused) == {"turnaround", "states", "motion"}  # no second picture is asked for
    assert "Band 5" not in asked[2] and plain == {}  # five bands were not asked for there
    assert len(asked) == 3


def test_only_a_person_whose_story_bends_gets_the_band(monkeypatch: pytest.MonkeyPatch) -> None:
    seen = []
    instance = object.__new__(designer.GeminiDrawingDesigner)
    instance.one_board = True
    monkeypatch.setattr(instance, "_sheet", lambda *args, **kwargs: b"picture")

    def drawn(*_args: Any, bends: bool = False) -> dict[str, bytes]:
        seen.append(bends)
        return {}

    monkeypatch.setattr(instance, "_board", drawn)
    monkeypatch.setattr(instance, "_board_all", lambda *args, **kwargs: {})  # no one-call model
    instance.sheets(b"child", kind="person", bends=True)
    instance.sheets(b"child", kind="person")
    instance.sheets(b"child", kind="animal", bends=True)

    assert seen == [True, False, False]


def test_a_saved_bend_sheet_is_read_only_for_a_story_that_bends(tmp_path: Path) -> None:
    (tmp_path / "teacher").mkdir()
    for name in ("model", "states", "bend"):
        (tmp_path / "teacher" / f"{name}.png").write_bytes(name.encode())
    saved = SavedDrawingDesigner(tmp_path)

    with reading_as("teacher"):
        plain = saved.sheets(b"cut", kind="person")
        bent = saved.sheets(b"cut", kind="person", bends=True)

    assert "bend" not in plain and plain["states"] == b"states"
    assert bent["bend"] == b"bend"


def test_a_painter_is_asked_for_bend_poses_only_if_it_can_draw_them(tmp_path: Path) -> None:
    class Old:
        def sheets(self, cut_png: bytes, *, kind: str, accept: Any) -> dict[str, bytes]:
            return {"model": b"old"}

    class New:
        asked: list[bool] = []

        def sheets(
            self, cut_png: bytes, *, kind: str, accept: Any, bends: bool = False,
        ) -> dict[str, bytes]:
            self.asked.append(bends)
            return {"model": b"new", **({"bend": b"poses"} if bends else {})}

    old = SavedDrawingDesigner(tmp_path / "old", Old()).sheets(b"cut", kind="person", bends=True)
    plain = SavedDrawingDesigner(tmp_path / "plain", New()).sheets(b"cut", kind="person")
    new = SavedDrawingDesigner(tmp_path / "new", New())
    bent = new.sheets(b"cut", kind="person", bends=True)

    assert old == {"model": b"old"}
    assert New.asked == [False, True]
    assert "bend" not in plain and bent["bend"] == b"poses"
    assert new.sheets(b"cut", kind="person", bends=True)["bend"] == b"poses"
    assert New.asked == [False, True]  # the saved poses are read: nothing is asked again


def test_a_bend_band_gives_three_figures_each_lower_than_the_one_before() -> None:
    cut = _poses()

    assert len(cut) == 3
    stand, half, low = (figure.height for figure in cut)
    assert stand > half > low


def test_a_band_of_three_figures_of_one_height_is_no_bending() -> None:
    assert bend.figures(_band((420, 420, 420)), living_mask) is None
    assert bend.figures(Image.new("RGB", (900, 300), "white"), living_mask) is None


def test_a_pale_ground_mark_under_the_figures_is_not_cut_with_them() -> None:
    cut = bend.figures(_band(ground=True), living_mask)

    assert cut is not None
    plain = _poses()
    for found, wanted in zip(cut, plain, strict=True):
        assert abs(found.width - wanted.width) <= 4  # it does not run on along the ground
        lowest = np.asarray(found.convert("RGBA"))[-3:]
        drawn = lowest[lowest[..., 3] > 128][:, :3]
        assert len(drawn) and drawn.max() < 120  # its lowest rows are its shoes


def test_poses_stand_on_their_shoes_and_reach_before_them() -> None:
    found = bend.poses(_poses(), 300.0, mirrored=False)
    turned = bend.poses(_poses(), 300.0, mirrored=True)

    assert found is not None and turned is not None
    for pose, other in zip(found, turned, strict=True):
        assert pose.hand[0] < pose.feet  # it faces left: the hand goes down before the shoes
        assert other.hand[0] > other.feet  # turned to face right, the hand is on that side
        assert abs((other.picture.width - other.feet) - pose.feet) < 1.0
        assert pose.hand[1] > 0.4 * pose.picture.height
    assert found[0].picture.height > found[1].picture.height  # one scale: crouched is lower
    assert bend.poses(_poses()[:2], 300.0, mirrored=False) is None


def test_a_rig_bends_down_in_its_drawn_poses_and_comes_up_again() -> None:
    rig = auto_person.build(_figure())
    assert rig is not None and rig.bends_with(_poses())
    rig.frame(0.0, 0.0)
    spans = ((500, 2_000, "pick"),)
    shown = []
    for ms in range(0, 2_500, 33):
        rig.told = {"pick": amount_at(spans, ms, "pick")}
        top, floor = _top_and_floor(rig.frame(ms / 1000, 0.0))
        shown.append((top, floor))
    stand_top, stand_floor = shown[0]
    order = []
    for top, floor in shown:
        assert abs(floor - stand_floor) <= 2  # its shoes stay on the ground it stood on
        drop = (top - stand_top) / (stand_floor - stand_top)
        pose = "low" if drop > 0.32 else "half" if drop > 0.1 else "stand"
        if not order or order[-1][0] != pose:
            order.append([pose, 0])
        order[-1][1] += 1

    assert [pose for pose, _frames in order] == ["stand", "half", "low", "half", "stand"]
    assert all(frames >= 3 for _pose, frames in order)  # each pose is seen, none flashes by


def test_the_hand_of_a_bent_rig_is_down_before_its_feet() -> None:
    for facing, side in (("left", -1), ("right", 1)):
        rig = auto_person.build(_figure(), facing=facing)
        assert rig is not None and rig.bends_with(_poses())
        rig.frame(0.0, 0.0)
        rig.told = {"pick": 1.0}
        frame = rig.frame(1.0, 0.0)
        box = frame.getchannel("A").getbbox()
        assert box is not None
        middle = (box[0] + box[2]) / 2
        assert (rig.hand[0] - middle) * side > 0  # ahead of the body, the way it faces
        assert rig.hand[1] > box[1] + 0.5 * (box[3] - box[1])  # and low, near the ground


def test_a_rig_without_drawn_poses_keeps_leaning_from_the_hip() -> None:
    rig = auto_person.build(_figure())
    assert rig is not None and not rig.bends_with(())
    rig.frame(0.0, 0.0)
    stand_top, _floor = _top_and_floor(rig.frame(0.5, 0.0))
    rig.told = {"pick": 1.0}
    leaning = rig.frame(1.0, 0.0)

    top, _floor = _top_and_floor(leaning)
    assert top - stand_top < 0.2 * leaning.height  # tipped over, never a crouched figure


class _Echo:
    """A designer that gives the child's own cut back as the model, and the bend band when it
    is asked for one."""

    def __init__(self) -> None:
        self.asked: list[bool] = []

    def sheets(
        self, cut_png: bytes, *, kind: str, accept: Any, skip: frozenset[str] = frozenset(),
        bends: bool = False,
    ) -> dict[str, bytes]:
        self.asked.append(bends)
        with Image.open(io.BytesIO(cut_png)) as opened:
            model = _png(ImageOps.expand(opened.convert("RGB"), border=25, fill="white"))
        offered = {"model": model, **({"bend": _png(_band())} if bends else {})}
        return {name: data for name, data in offered.items() if accept(name, data)}


class _Plain:
    """A designer made before the bend band: its sheets cannot be asked for one."""

    def __init__(self) -> None:
        self.calls = 0

    def sheets(self, cut_png: bytes, *, kind: str, accept: Any) -> dict[str, bytes]:
        self.calls += 1
        with Image.open(io.BytesIO(cut_png)) as opened:
            model = _png(ImageOps.expand(opened.convert("RGB"), border=25, fill="white"))
        return {"model": model} if accept("model", model) else {}


def _art() -> Any:
    drawing = Image.new("RGB", (400, 760), "white")
    drawing.paste(_figure(), (50, 30), _figure())
    mask = living_mask(drawing)
    assert mask is not None
    return cut_subject(drawing, mask)


def test_the_sheet_of_a_person_that_bends_brings_its_three_poses() -> None:
    asked = _Echo()
    bent: list[Image.Image] = []

    sheeted = making._sheet_walker(SimpleNamespace(_designer=asked), _art(), [], "person", bent)

    assert sheeted is not None and asked.asked == [True]
    assert len(bent) == 3 and bent[0].height > bent[1].height > bent[2].height


def test_no_poses_are_asked_for_a_story_that_does_not_bend_nor_of_an_animal() -> None:
    asked = _Echo()

    making._sheet_walker(SimpleNamespace(_designer=asked), _art(), [], "person")
    making._sheet_walker(SimpleNamespace(_designer=asked), _art(), [], "legs", [])

    assert asked.asked == [False, False]


def test_a_designer_that_cannot_draw_the_poses_is_asked_as_before() -> None:
    plain = _Plain()
    bent: list[Image.Image] = []

    sheeted = making._sheet_walker(SimpleNamespace(_designer=plain), _art(), [], "person", bent)

    assert sheeted is not None and plain.calls == 1 and bent == []


def _job(words: str) -> Any:
    return SimpleNamespace(
        drawing_png=b"png", drawing_sha256="drawing", subject_boxes={}, subject_labels={},
        main_entity_id="main", direction=None, light=None,
        scene=SimpleNamespace(lines=(SimpleNamespace(text=words),)),
    )


def test_every_scene_of_a_story_that_bends_is_made_with_the_poses(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    preparation = engine.LayersScenePreparation(size=(320, 180))
    seen = []

    def assets(*_args: Any, bends: bool = False) -> tuple[Any, bytes]:
        seen.append(bends)
        return SimpleNamespace(walker=None, family="person"), b"still"

    monkeypatch.setattr(preparation, "assets", assets)
    walks, picks = _job("Cô đi vào lớp."), _job("Cô nhẹ nhàng cúi xuống hái một bông.")
    preparation.prepare_many([walks, picks])  # the first scene's sheet already has them
    preparation.prepare_many([walks])
    preparation.prepare(picks)

    assert seen == [True, True, False, True]
