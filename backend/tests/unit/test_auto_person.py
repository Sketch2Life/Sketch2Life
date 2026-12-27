"""The person's skeleton read off its own silhouette, and the soft skinning that poses it."""

from __future__ import annotations

import numpy as np
from PIL import Image, ImageDraw

from sketch2life.infrastructure.story_video.layers.families.person import auto_person
from sketch2life.infrastructure.story_video.layers.families.person.auto_rig import fit_person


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


def test_fit_finds_head_arm_and_legs() -> None:
    joints = fit_person(_figure())
    assert joints is not None
    assert joints["head_top"][1] < 20
    assert 170 < joints["neck"][1] < 260
    assert joints["toe_a"][1] > 650 and joints["toe_b"][1] > 650
    assert joints["toe_a"][0] < joints["toe_b"][0]
    assert min(joints["wrist_a"][0], joints["wrist_b"][0]) < 70  # the held-out arm is found


def test_empty_picture_gives_no_skeleton() -> None:
    assert fit_person(Image.new("RGBA", (200, 200), (0, 0, 0, 0))) is None


def test_frames_differ_over_time_and_distance() -> None:
    rig = auto_person.build(_figure())
    assert rig is not None
    rig.frame(0.0, 0.0)
    first = np.asarray(rig.frame(0.1, 30.0))
    later = np.asarray(rig.frame(0.5, 150.0))
    assert first.shape == later.shape
    assert first.shape[0] == 700 + 2 * rig.skin.margin
    assert not np.array_equal(first, later)


def test_told_wave_changes_the_pose() -> None:
    rig = auto_person.build(_figure())
    assert rig is not None
    rest = np.asarray(rig.frame(1.0, 0.0))
    rig.told = {"wave": 1.0}
    waving = np.asarray(rig.frame(1.0, 0.0))
    assert not np.array_equal(rest, waving)


def _arm_out_figure() -> Image.Image:
    return _figure()


def test_told_arm_gestures_each_move_the_arm_differently() -> None:
    picture = _arm_out_figure()
    frames = {}
    for name in ("wave", "hold", "stir", "write", "listen", "pick"):
        rig = auto_person.build(picture)
        assert rig is not None
        rig.told = {name: 1.0}
        frames[name] = np.asarray(rig.frame(0.4, 0.0))
    rig = auto_person.build(picture)
    assert rig is not None
    rest = np.asarray(rig.frame(0.4, 0.0))
    for name, frame in frames.items():
        assert frame.shape == rest.shape
        assert (frame != rest).any(), name
    assert (frames["hold"] != frames["stir"]).any()
    assert (frames["write"] != frames["listen"]).any()


def test_a_held_up_arm_is_lifted_above_the_shoulder() -> None:
    picture = _arm_out_figure()
    rig = auto_person.build(picture)
    assert rig is not None
    rig.told = {"hold": 1.0}
    posed = np.asarray(rig.frame(0.4, 0.0))
    rest_rig = auto_person.build(picture)
    assert rest_rig is not None
    rest = np.asarray(rest_rig.frame(0.4, 0.0))
    shoulder = rig.bones[f"upper_{rig._waver}"].a
    row = int(shoulder[1] + rig.skin.margin) - 10
    assert posed[:row, :, 3].sum() > rest[:row, :, 3].sum()


def test_paper_between_black_strands_is_peeled_but_a_white_coat_stays() -> None:
    pic = Image.new("RGBA", (120, 120), (0, 0, 0, 0))
    draw = ImageDraw.Draw(pic)
    draw.rectangle((70, 20, 100, 100), fill=(250, 250, 250, 255))  # a white coat, no black ink
    for x in (10, 20):  # two locks of black hair with paper showing between them
        draw.rectangle((x, 20, x + 3, 100), fill=(10, 10, 10, 255))
    draw.rectangle((14, 20, 19, 100), fill=(250, 250, 250, 255))
    alpha = np.asarray(auto_person.defringed(pic).getchannel("A"))
    assert alpha[30, 16] == 0
    assert alpha[60, 85] == 255
    assert alpha[60, 11] == 255


def test_the_narration_verbs_tell_the_arm_gestures() -> None:
    from sketch2life.infrastructure.story_video.layers.families.walker.journey import _gestures

    heard = {
        "Cô đầu bếp khuấy nồi canh.": "stir",
        "Cô giáo viết lên bảng.": "write",
        "Chú giơ cao chiếc mũ.": "hold",
        "Bác sĩ đeo ống nghe để nghe tim và hơi thở.": "listen",
        "Cô cắm hoa vào lọ thật đẹp.": "pick",
        "Chú vẫy tay chào bé nhé.": "wave",
    }
    for sentence, name in heard.items():
        assert _gestures(sentence, 0.5)[name] > 0.5, sentence
    assert "stir" not in _gestures("Cô kể chuyện cho các bạn nghe.", 0.5)
    assert "listen" not in _gestures("Cô kể chuyện cho các bạn nghe.", 0.5)


def test_a_copy_of_the_tool_drawn_apart_beside_the_figure_is_dropped() -> None:
    image = _figure()
    draw = ImageDraw.Draw(image)
    draw.rectangle((258, 220, 285, 330), fill=(90, 90, 90, 255))  # a far hand's tool, cut off
    kept = np.asarray(auto_person.detached(image))[..., 3] > 8
    assert not kept[:, 250:].any()
    assert kept[:, 40:110].any()  # the held-out arm of the figure itself stays


def test_a_part_inside_the_figure_s_width_is_not_taken_for_a_copy() -> None:
    image = _figure()
    draw = ImageDraw.Draw(image)
    draw.rectangle((130, 5, 170, 12), fill=(90, 90, 90, 255))  # a hat brim floating over it
    kept = np.asarray(auto_person.detached(image))[..., 3] > 8
    assert kept[5:12, 130:170].any()


def test_paper_deep_inside_black_hair_goes() -> None:
    image = Image.new("RGBA", (120, 200), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.rectangle((20, 10, 100, 190), fill=(10, 10, 10, 255))
    draw.rectangle((55, 90, 63, 100), fill=(250, 250, 250, 255))  # paper between the strands
    cleared = np.asarray(auto_person.defringed(image))[..., 3]
    assert cleared[95, 59] == 0


def test_held_thing_is_laid_over_the_hand_and_gesture_moves_the_arm() -> None:
    rig = auto_person.build(_figure())
    assert rig is not None
    rig.told = {}
    plain = rig.frame(1.0, 0.0)
    rig.told = {"has_book": 1.0}
    holding = rig.frame(1.0, 0.0)
    assert np.asarray(holding).tobytes() != np.asarray(plain).tobytes()
    rig.told = {"stir": 1.0}
    stirring = rig.frame(1.0, 0.0)
    assert np.asarray(stirring).tobytes() != np.asarray(plain).tobytes()
    assert stirring.size == plain.size


def test_the_arm_standing_out_of_the_body_is_marked_to_leave_its_place() -> None:
    figure = _figure()
    ImageDraw.Draw(figure).rectangle((195, 225, 300, 250), fill=(200, 60, 60, 255))  # both out
    rig = auto_person.build(figure)
    assert rig is not None
    ids = np.nonzero(rig._ghost)[0]
    assert 0 < len(ids) <= len(rig._arm_ids)
    assert set(ids.tolist()) <= set(rig._arm_ids.tolist())


def test_trousers_whose_legs_join_just_above_the_shoes_are_not_a_coat() -> None:
    image = Image.new("RGBA", (300, 700), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    ink = (60, 140, 60, 255)
    draw.ellipse((80, 10, 220, 190), fill=ink)
    draw.rectangle((140, 190, 160, 215), fill=ink)
    draw.rectangle((105, 215, 195, 400), fill=ink)
    draw.rectangle((118, 400, 182, 650), fill=ink)  # one column of trousers, side view
    draw.rectangle((100, 650, 135, 690), fill=ink)  # two shoes apart
    draw.rectangle((165, 650, 200, 690), fill=ink)
    rig = auto_person.build(image)
    assert rig is not None
    assert rig._hem is None  # the legs swing from the hips, the shoes do not slide off them


def _coat_figure(
    coat: tuple[int, int, int, int] = (120, 60, 160, 255),
    legs: tuple[int, int, int, int] = (240, 190, 150, 255),
) -> Image.Image:
    """A figure in a coat seen from the front quarter: its two legs are drawn apart under the
    hem, as in mid-step, and its shoes point left."""

    image = Image.new("RGBA", (300, 700), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.ellipse((80, 10, 220, 190), fill=legs)
    draw.rectangle((140, 190, 160, 215), fill=legs)
    draw.polygon(((105, 215), (195, 215), (215, 540), (85, 540)), fill=coat)
    draw.rectangle((95, 540, 120, 660), fill=legs)
    draw.rectangle((180, 540, 205, 660), fill=legs)
    draw.rectangle((70, 660, 120, 690), fill=(30, 30, 30, 255))
    draw.rectangle((155, 660, 205, 690), fill=(30, 30, 30, 255))
    return image


def test_legs_drawn_apart_under_a_coat_step_out_and_close_and_never_slide() -> None:
    rig = auto_person.build(_coat_figure(), facing="left")
    assert rig is not None
    assert rig._hem is not None and rig._reach_out > 0.0  # such legs lean to their steps
    drawn = {tag: float(rig.bones[f"shin_{tag}"].b[0]) for tag in "ab"}
    pace = rig._cycle / 30  # pixels a frame: a little under a step cycle a second
    for frame in range(12):
        rig.frame(frame / 24, 0.0)
    distance = 0.0
    walked = []  # per frame and foot: its place in the picture, over the ground, and its lift
    for frame in range(12, 102):
        distance += pace
        rig.frame(frame / 24, distance)
        if rig._paced is None or rig._walk < 0.95:
            continue
        walked.append({
            tag: (drawn[tag] + aside, drawn[tag] + aside + rig._facing * distance, up)
            for tag, (aside, up) in rig._paced.items()
        })
    assert len(walked) > 60
    wide = drawn["b"] - drawn["a"]
    gaps = [feet["b"][0] - feet["a"][0] for feet in walked]
    assert min(gaps) > -1.0  # the leg drawn behind never passes the one in front
    assert max(gaps) > 0.9 * wide  # they open as wide as they are drawn
    assert min(gaps) < 0.25 * wide  # ... and close again
    for tag in "ab":
        assert max(feet[tag][2] for feet in walked) > 5.0  # each foot is lifted on its way
    for before, now in zip(walked, walked[1:], strict=False):
        stood = [ground for _, ground, up in before.values() if up < 0.5]
        stands = [ground for _, ground, up in now.values() if up < 0.5]
        # a foot that stood on the ground stands on the same spot a frame later
        assert min(abs(a - b) for a in stood for b in stands) < 0.1 * pace


def test_a_coat_a_shade_lighter_than_the_legs_under_it_is_still_a_coat() -> None:
    pale = _coat_figure(coat=(243, 237, 236, 255), legs=(225, 225, 225, 255))
    rig = auto_person.build(pale, facing="left")
    assert rig is not None
    assert rig._hem is not None  # a white coat over light grey legs stays whole, at any size


def test_a_thin_crack_in_a_ring_of_ink_is_closed_but_the_air_outside_is_not() -> None:
    image = Image.new("RGBA", (200, 300), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    ink = (30, 30, 30, 255)
    draw.rectangle((40, 40, 160, 260), fill=ink)
    draw.rectangle((90, 100, 110, 120), fill=(0, 0, 0, 0))  # a hollow
    draw.rectangle((100, 40, 100, 100), fill=(0, 0, 0, 0))  # ... with a hairline out to the air
    filled = np.asarray(auto_person.filled(image))
    assert filled[110, 100, 3] > 200  # the hollow is cloth now
    assert filled[10, 10, 3] == 0  # the air outside stays air


def test_a_slow_glide_still_steps_and_a_still_figure_does_not() -> None:
    rig = auto_person.build(_figure())
    assert rig is not None
    slow = 0.15 * rig._cycle  # a quarter of a full gait's pace
    distance = 0.0
    for step in range(48):
        distance += slow / 12
        rig.frame(step / 12, distance)
    assert rig._walk >= 0.7
    assert rig._gone > distance  # the feet keep a pace the ground alone would not give
    still = auto_person.build(_figure())
    assert still is not None
    for step in range(48):
        still.frame(step / 12, 0.0)
    assert still._walk < 0.05


def test_a_firefighter_who_sprays_holds_a_hose_and_has_room_for_the_water() -> None:
    room = auto_person.SPRAY_ROOM
    assert room > auto_person.ROOM
    rig = auto_person.build(_figure(), room=room)
    assert rig is not None
    assert rig.skin.margin >= int(room * 700)
    rig.frame(0.0, 0.0)
    rig.told = {"spray": 1.0}
    for step in range(1, 12):
        rig.frame(step / 12, 0.0)
    held = rig.frame(1.0, 0.0)
    rig.told = {}
    for step in range(12, 40):
        rig.frame(step / 12, 0.0)
    rest = rig.frame(3.5, 0.0)
    assert not np.array_equal(np.asarray(held), np.asarray(rest))
