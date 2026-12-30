"""The drawn arm poses of a person: which sheet is played, and which pose shows a gesture."""

from __future__ import annotations

import io
from pathlib import Path

import numpy as np
import pytest
from PIL import Image, ImageDraw

from sketch2life.infrastructure.gemini import designer
from sketch2life.infrastructure.gemini.client import GeminiError, InvalidPainting
from sketch2life.infrastructure.story_video.layers.families.person import poses
from sketch2life.infrastructure.story_video.saved_pictures import SavedDrawingDesigner

_TALL = 400
_SHOULDER = (230, 150)
_HANDS = {
    "rest": (235, 235), "wave": (130, 100), "wave_back": (320, 100), "stop": (90, 150),
    "reach": (90, 215), "hold": (150, 190),
}


def _figure(hand: tuple[int, int] | None, *, stride: int = 60, tall: int = _TALL) -> Image.Image:
    """A person facing left, cut to its outline, its one arm going to ``hand``."""

    picture = Image.new("RGBA", (420, tall))
    pen = ImageDraw.Draw(picture)
    pen.ellipse((190, 0, 270, 100), fill=(230, 180, 150, 255))
    pen.rectangle((200, 95, 260, 260), fill=(40, 150, 60, 255))
    for foot in (230 - stride, 230 + stride):
        pen.line((230, 250, foot, tall - 8), fill=(40, 150, 60, 255), width=26)
        pen.rectangle((foot - 18, tall - 16, foot + 18, tall), fill=(0, 0, 0, 255))
    if hand is not None:
        pen.line((*_SHOULDER, *hand), fill=(20, 110, 40, 255), width=22)
        pen.ellipse((hand[0] - 14, hand[1] - 14, hand[0] + 14, hand[1] + 14),
                    fill=(230, 180, 150, 255))
    return picture.crop(picture.getbbox())


def _sheet(**hands: tuple[int, int] | None) -> list[Image.Image]:
    return [_figure({**_HANDS, **hands}[name]) for name in poses.NAMES]


def test_a_sheet_of_six_poses_on_the_same_legs_is_played() -> None:
    assert poses.usable(_sheet()) is not None


@pytest.mark.parametrize("name", ["wave", "stop", "reach"])
def test_a_sheet_whose_arm_stays_at_the_body_is_not_played(name: str) -> None:
    assert poses.usable(_sheet(**{name: None})) is None


def test_a_sheet_with_other_legs_or_too_few_figures_is_not_played() -> None:
    assert poses.usable(_sheet()[:5]) is None
    moved = _sheet()
    moved[3] = _figure(_HANDS["stop"], stride=20)
    assert poses.usable(moved) is None


def test_the_second_wave_of_the_other_arm_is_left_out() -> None:
    assert "wave_back" not in poses.fitted(_sheet(), 200, False)
    assert "wave_back" in poses.fitted(_sheet(wave_back=(110, 110)), 200, False)


@pytest.mark.parametrize("mirrored", [False, True])
def test_the_hand_is_ahead_of_the_legs_the_way_it_faces(mirrored: bool) -> None:
    found = poses.fitted(_sheet(), 200, mirrored)
    ahead = 1 if mirrored else -1
    for name in ("wave", "stop", "reach", "hold"):
        assert (found[name].hand[0] - found[name].legs) * ahead > 0
        assert abs(found[name].picture.height - 200) <= 2
    assert found["wave"].hand[1] < found["stop"].hand[1] < found["reach"].hand[1]


@pytest.mark.parametrize("mirrored", [False, True])
def test_a_waving_hand_swings_and_the_rest_of_the_figure_stands_still(mirrored: bool) -> None:
    found = poses.fitted(_sheet(), 400, mirrored)
    quarter = 1 / (4 * 1.6)
    one, other = (poses.waving(found, at, 1.0) for at in (quarter, 3 * quarter))
    assert abs(one.hand[0] - other.hand[0]) > 0.05 * 400
    first, second = np.asarray(one.picture), np.asarray(other.picture)
    assert np.array_equal(first[180:], second[180:])
    middle = round(one.legs)
    assert np.array_equal(first[:, middle - 5 : middle + 5], second[:, middle - 5 : middle + 5])


@pytest.mark.parametrize("mirrored", [False, True])
@pytest.mark.parametrize("name", ["wave", "stop", "reach"])
def test_an_arm_swings_up_from_the_side_of_the_body(name: str, mirrored: bool) -> None:
    pose = poses.fitted(_sheet(), 400, mirrored)[name]
    told = [poses.swung(pose, amount / 20) for amount in range(1, 21)]
    heights = [at.hand[1] for at in told]
    assert heights == sorted(heights, reverse=True)  # it only goes up
    assert heights[0] > poses.shoulder(pose)[1]  # from below the shoulder
    assert heights[-1] == pytest.approx(pose.hand[1], abs=1.0)  # to where it is drawn
    steps = np.abs(np.diff(heights))
    assert steps.max() < 0.2 * 400  # and never there at once
    feet = [round(at.legs) for at in told]
    for at, middle in zip(told, feet, strict=True):  # the body under it does not move
        body = np.asarray(at.picture)[250:, middle - 20 : middle + 20, 3] > 96
        still = np.asarray(told[-1].picture)[250:, feet[-1] - 20 : feet[-1] + 20, 3] > 96
        assert (body != still).mean() < 0.02


def test_a_thing_held_out_at_rest_does_not_hide_the_other_arms() -> None:
    held = _sheet(rest=(120, 190))  # a cook that stands with the ladle before it
    assert poses.usable(held) is not None
    found = poses.fitted(held, 400, False)
    assert found["reach"].arm is not None
    assert found["reach"].hand[0] < found["reach"].legs - 0.2 * 400


def test_what_hangs_beside_the_shoes_is_no_foot() -> None:
    plain = _figure(_HANDS["rest"], stride=20)
    held = Image.new("RGBA", (plain.width + 80, plain.height))
    held.paste(plain, (80, 0))
    ImageDraw.Draw(held).ellipse((0, 340, 50, 378), fill=(120, 120, 120, 255))
    assert poses._spread(held) == pytest.approx(poses._spread(plain), abs=0.01)


def test_each_gesture_has_its_pose() -> None:
    assert [poses.shown_for("stop", told) for told in (0.05, 0.4, 0.9)] == ["rest", "stop", "stop"]
    assert poses.shown_for("wave", 1.0) == "wave"
    assert poses.shown_for("carry", 1.0) == "hold"
    assert poses.shown_for("examine", 0.4) == "reach"


def test_only_a_person_is_asked_for_its_arm_poses() -> None:
    aspect, words = designer.sheet_instructions("person")["poses"]
    assert aspect == "16:9"
    assert "same near arm as pose 2" in words
    assert "exactly the same legs" in words
    assert "poses" not in designer.sheet_instructions("animal")
    assert designer.SHEET_SHAPES["poses"] == (2, 3)


@pytest.mark.parametrize(("subject", "gesture", "pose"), [
    ("chef", "stir", "hold"), ("chef", "stop", "wave"), ("teacher", "has_book", "hold"),
    ("teacher", "carry", "reach"), ("firefighter", "spray", "hold"), ("doctor", "carry", "hold"),
    ("doctor", "examine", "hold"), ("doctor", "listen", "rest"),
    (None, "spray", "reach"),
])
def test_the_sixth_pose_is_used_for_what_that_person_holds_in_it(
    subject: str | None, gesture: str, pose: str,
) -> None:
    assert poses.shown_for(gesture, 1.0, subject) == pose


def test_a_hose_hanging_beside_the_legs_is_no_wider_stance() -> None:
    figures = [_figure(_HANDS[name]) for name in poses.NAMES]
    right = figures[5].width
    held = Image.new("RGBA", (right + 90, figures[5].height))
    held.paste(figures[5], (0, 0))
    ImageDraw.Draw(held).line((right - 60, 220, right + 80, 330), fill=(200, 40, 40, 255), width=12)
    assert poses.usable([*figures[:5], held]) is not None


def test_the_poses_open_as_a_grown_up_cartoon_and_the_other_sheets_as_before() -> None:
    sheets = designer.sheet_instructions("person")
    opened = {name for name, (_, words) in sheets.items() if words.startswith(
        "The picture is a crayon cartoon of a grown-up character. ")}
    assert opened == {"poses"}
    assert "child's drawing" not in sheets["poses"][1]
    assert all(words.startswith(designer._OF)
               for name, (_, words) in sheets.items() if name != "poses")


class _Refusing:
    """A picture service that draws every sheet but the arm poses."""

    def __init__(self, refusal: Exception) -> None:
        self.refusal = refusal
        self.asked: list[str] = []

    def redraw(
        self, source: bytes, instruction: str, *, run: str, attempt: int = 0, aspect: str = "4:3",
    ) -> tuple[str, bytes, object]:
        poses_told = designer.sheet_instructions("person")["poses"][1]
        self.asked.append("poses" if instruction == poses_told else "other")
        if instruction == poses_told:
            raise self.refusal
        found = io.BytesIO()
        Image.new("RGB", (8, 8), "white").save(found, "PNG")
        return "image/png", found.getvalue(), None


@pytest.mark.parametrize(("refusal", "calls"), [
    (InvalidPainting("Blocked"), designer.ATTEMPTS), (GeminiError("HTTP"), 1),
])
def test_refused_poses_cost_only_their_own_sheet(
    tmp_path: Path, refusal: Exception, calls: int,
) -> None:
    client = _Refusing(refusal)
    painter = designer.GeminiDrawingDesigner.__new__(designer.GeminiDrawingDesigner)
    painter.client = client  # type: ignore[assignment]  # the guard is tested apart
    kept = SavedDrawingDesigner(tmp_path, painter)
    drawn = kept.sheets(b"cut", kind="person")
    assert set(drawn) == {"model", *designer.sheet_instructions("person")} - {"poses"}
    assert client.asked.count("poses") == calls  # tried again at most once
    asked = len(client.asked)
    assert kept.sheets(b"cut", kind="person") == drawn  # and not in a later run
    assert len(client.asked) == asked


def test_a_resting_pose_drawn_mid_step_is_told_from_one_that_stands() -> None:
    walk = [_figure(None, stride=20), _figure(None, stride=140)]
    assert poses.in_a_step(_figure(None, stride=120), walk)
    assert not poses.in_a_step(_figure(None, stride=40), walk)
    assert not poses.in_a_step(_figure(None, stride=120), ())  # no walk to measure against


_SKIN = (230, 180, 150, 255)


def _clothed(
    *, raised: bool, hanging: bool, stride: int, tint: tuple[int, int, int, int],
) -> Image.Image:
    """A person looking left, one arm held out before it and one that may hang at its side."""

    picture = Image.new("RGBA", (460, 420))
    pen = ImageDraw.Draw(picture)
    pen.ellipse((190, 0, 290, 110), fill=_SKIN)
    pen.rectangle((225, 100, 262, 140), fill=_SKIN)
    pen.rectangle((195, 130, 285, 270), fill=tint)
    for foot in (240 - stride, 240 + stride):
        pen.line((240, 265, foot, 410), fill=tint, width=30)
        pen.rectangle((foot - 24, 404, foot + 18, 419), fill=(0, 0, 0, 255))
    if raised:
        pen.line((205, 160, 100, 160), fill=tint, width=22)
        pen.ellipse((80, 146, 108, 174), fill=_SKIN)
    if hanging:
        pen.line((250, 150, 250, 250), fill=(10, 40, 20, 255), width=24)
        pen.ellipse((237, 240, 263, 266), fill=_SKIN)
    return picture.crop(picture.getbbox())


def _hands(figure: Image.Image) -> int:
    """How much skin is seen at the hip of ``figure``."""

    pixels = np.asarray(figure).astype(int)[round(0.55 * figure.height):]
    return int(((np.abs(pixels - np.array(_SKIN)).sum(axis=-1) < 30)).sum())


@pytest.mark.parametrize("tint", [(40, 150, 60, 255), (60, 80, 200, 255), (240, 240, 236, 255)])
def test_poses_stand_on_their_own_feet_with_the_hands_they_are_drawn_with(
    tint: tuple[int, int, int, int],
) -> None:
    walk = [_clothed(raised=False, hanging=True, stride=at, tint=tint) for at in (10, 70)]
    sheet = [_clothed(raised=at > 0, hanging=at != 5, stride=60, tint=tint) for at in range(6)]
    side = _clothed(raised=False, hanging=True, stride=12, tint=tint)
    assert poses.in_a_step(sheet[0], walk)
    whole = poses.made_whole(sheet, walk, [side])
    assert whole is not None
    assert not poses.in_a_step(whole[0], walk)
    # Beside a raised arm the other one hangs as it is drawn: a person has two.
    assert all(_hands(figure) > 300 for figure in whole[:5])
    assert _hands(whole[5]) < 60  # drawn with both hands up, it gets no third from the legs


def test_poses_mid_step_are_refused_when_the_standing_view_is_another_drawing() -> None:
    tint = (40, 150, 60, 255)
    walk = [_clothed(raised=False, hanging=True, stride=at, tint=tint) for at in (10, 70)]
    sheet = [_clothed(raised=at > 0, hanging=at != 5, stride=60, tint=tint) for at in range(6)]
    other = Image.new("RGBA", (420, 420), (40, 150, 60, 255))
    assert poses.made_whole(sheet, walk, [other]) is None
    assert poses.made_whole(sheet, walk, []) is None


def test_two_arms_stay_as_drawn_when_no_pose_shows_the_body_without_the_hand() -> None:
    tint = (40, 150, 60, 255)
    sheet = [_clothed(raised=at > 0, hanging=True, stride=12, tint=tint) for at in range(6)]
    whole = poses.made_whole(sheet, (), [])
    assert whole is not None
    assert all(_hands(figure) > 300 for figure in whole)
