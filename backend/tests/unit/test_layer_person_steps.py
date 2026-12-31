"""The drawn walk sheet of a person: when it is played, how it follows the ground, and that a
figure at rest is shown as it was drawn."""

from __future__ import annotations

import numpy as np
from PIL import Image, ImageDraw

from sketch2life.infrastructure.story_video.layers.families.person import auto_person, steps
from sketch2life.infrastructure.story_video.layers.scene.crossing import stride_share

INK = (200, 60, 60, 255)


def _figure(apart: int, tall: int = 700, white_coat: bool = False) -> Image.Image:
    """A person facing left whose feet are ``apart`` pixels from each other."""

    image = Image.new("RGBA", (500, 700), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.ellipse((180, 0, 320, 180), fill=INK)
    draw.rectangle((240, 180, 260, 215), fill=INK)
    if white_coat:
        draw.rectangle((205, 215, 295, 480), outline=(90, 90, 90, 255), width=6)
        draw.rectangle((205, 300, 211, 303), fill=(0, 0, 0, 0))  # the outline is open here
    else:
        draw.rectangle((205, 215, 295, 400), fill=INK)
    draw.rectangle((140, 300, 205, 325), fill=INK)
    for foot in (250 - apart // 2, 250 + apart // 2):
        draw.line((250, 395, foot, 660), fill=INK, width=26)
        draw.rectangle((foot - 22, 650, foot + 18, 699), fill=INK)
    box = image.getbbox()
    assert box is not None
    cut = image.crop(box)
    return cut.resize((round(cut.width * tall / cut.height), tall))


def _sheet() -> list[Image.Image]:
    return [_figure(apart) for apart in (250, 170, 60, 240, 250, 170, 60, 240)]


def _walker() -> auto_person.AutoPersonRig:
    rig = auto_person.build(_figure(60))
    sheet = steps.usable(_sheet())
    assert rig is not None and sheet is not None
    rig.walks_with(sheet)
    return rig


def test_a_sheet_of_eight_steps_with_parted_legs_is_a_walk() -> None:
    sheet = steps.usable(_sheet())
    assert sheet is not None
    assert 0.3 < sheet.step < 0.4


def test_a_sheet_that_is_no_walk_is_left_to_the_code() -> None:
    assert steps.usable(_sheet()[:7]) is None
    assert steps.usable([_figure(60)] * 8) is None  # the legs never part
    assert steps.usable([_figure(250)] * 8) is None  # ... or never pass
    assert steps.usable([*_sheet()[:7], _figure(240, tall=450)]) is None  # one is a child's size
    assert steps.usable([*_sheet()[:4], *[_figure(60)] * 4]) is None  # one step, then a glide


def test_the_steps_follow_the_ground_and_settle_with_the_feet_together() -> None:
    shown = [steps.at(gone, 80.0, 1.0) for gone in range(0, 80, 10)]
    assert shown == list(range(8))
    assert steps.at(80.0, 80.0, 1.0) == 0
    assert {steps.at(gone, 80.0, 0.2) for gone in range(0, 80, 10)} == set(steps.PASSING)


def test_a_mirrored_walk_faces_the_other_way() -> None:
    sheet = steps.usable(_sheet())
    assert sheet is not None
    left, right = steps.fitted(sheet, 350, False)[0], steps.fitted(sheet, 350, True)[0]
    assert left.picture.height == right.picture.height == 350
    assert left.hand[0] < left.head and right.hand[0] > right.head


def test_it_stands_as_it_was_drawn() -> None:
    rig = _walker()
    margin = rig.skin.margin
    still = rig.frame(1.0, 0.0)
    drawn = _figure(60)
    assert still.crop((margin, margin, margin + drawn.width, margin + drawn.height)
                      ).tobytes() == drawn.tobytes()


def test_going_shows_the_drawn_steps_on_one_ground_line() -> None:
    rig = _walker()
    rig.going = 1.0
    seen, soles = set(), set()
    for index in range(40):
        layer = rig.frame(index / 24, index * 14.0)
        box = layer.getbbox()
        assert box is not None
        soles.add(box[3])
        seen.add(layer.tobytes())
    assert len(seen) == 4  # the figures of the sheet, two steps alike
    assert max(soles) - min(soles) <= 2


def test_a_step_does_not_move_on_without_ground() -> None:
    rig = _walker()
    rig.going = 1.0
    first = [rig.frame(index / 24, 0.0).tobytes() for index in range(12)]
    # Its legs never cycle on the spot: it holds one figure, then stands.
    assert len(set(first)) <= 2
    assert len(set(first[6:])) == 1


def test_without_a_sheet_the_code_still_walks() -> None:
    rig = auto_person.build(_figure(60))
    assert rig is not None
    rig.going = 1.0
    rig.frame(0.0, 0.0)
    one, other = rig.frame(0.1, 30.0), rig.frame(0.2, 90.0)
    assert one.tobytes() != other.tobytes()


def test_a_white_coat_cut_hollow_is_whole_again() -> None:
    hollow = _figure(60, white_coat=True)
    middle = hollow.width // 2, 380
    seen = hollow.getchannel("A")
    assert seen.getpixel(middle) == 0
    mended = auto_person.coated(hollow)
    assert mended.getchannel("A").getpixel(middle) == 255
    red = _figure(250)
    assert np.array_equal(np.asarray(auto_person.coated(red)), np.asarray(red))


def test_only_black_hair_has_its_paper_taken_out() -> None:
    brown, black = _figure(60), _figure(60)
    ImageDraw.Draw(black).ellipse((60, 0, 200, 150), fill=(20, 20, 20, 255))
    assert not auto_person.black_haired(brown)
    assert auto_person.black_haired(black)


def test_a_person_strides_by_the_way_it_covers() -> None:
    assert stride_share(0.0) == 0.0
    assert stride_share(0.05) == 1.0
    assert 0.0 < stride_share(0.001) < stride_share(0.002) < 1.0


def test_it_sets_off_with_its_feet_passing_each_other() -> None:
    rig = _walker()
    passing = {frame.picture.width for at, frame in enumerate(rig._walk_frames)
               if at in steps.PASSING}
    wide = max(frame.picture.width for frame in rig._walk_frames)
    rig.going = 0.0
    rig.frame(0.0, 0.0)
    gone, widths = 0.0, []
    for index in range(1, 16):  # it gathers pace over half a second, as on leaving the paper
        rig.going = min(1.0, index / 12)
        gone += 6.0 * rig.going
        box = rig.frame(index / 24, gone).getbbox()
        assert box is not None
        widths.append(box[2] - box[0])
    first = widths[1:4]  # it is under way: a stride drawn wide is not the first one shown
    assert max(first) <= max(passing) + 2 < wide


def test_a_slow_walk_still_takes_its_steps() -> None:
    rig = _walker()
    rig.going = 1.0
    seen, held, last = 1, 0, b""
    for index in range(48):  # hardly any ground in two seconds
        now = rig.frame(index / 24, index * 1.0).tobytes()
        held = held + 1 if now == last else 0
        seen += now != last
        last = now
        assert held < 8  # no figure of the walk is held for a third of a second
    assert seen > 8


def test_a_way_counted_anew_does_not_break_the_stride() -> None:
    rig = _walker()
    rig.going = 1.0
    count = round(rig._step_cycle * rig.shown / 6.0)  # one whole cycle of steps
    for index in range(count):
        rig.frame(index / 24, index * 6.0)
    kept = rig._gone
    assert kept > 0.0
    # The next part of the scene counts its way from nought: the same stride is still shown.
    rig.frame(count / 24, 0.0)
    assert rig._gone == kept
    assert rig._walk == 1.0
    assert rig._stood is False


def test_a_look_ahead_leaves_the_walk_as_it_was() -> None:
    rig = _walker()
    rig.going = 1.0
    for index in range(6):
        rig.frame(index / 24, index * 6.0)
    kept = rig.walk_state
    rig.going = 0.0
    rig.frame(6 / 24, 36.0)
    rig.walk_state = kept
    assert rig._stood is False
    assert rig.walk_state == kept
