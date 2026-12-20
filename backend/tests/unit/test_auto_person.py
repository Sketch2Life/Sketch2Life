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
