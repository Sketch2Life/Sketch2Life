"""A person of a job in its scenes: the way a side-drawn face looks under long hair, the hose
that stays on the fire, the doctor who stays by the patient, and the redraw a car's ride needs."""

from __future__ import annotations

import math
from dataclasses import replace
from types import SimpleNamespace

import numpy as np
from PIL import Image, ImageDraw

from sketch2life.domain.layer_scene import LayerScene
from sketch2life.domain.layer_stage import Stage
from sketch2life.infrastructure.gemini.designer import GeminiDrawingDesigner
from sketch2life.infrastructure.story_video.layers.core.art import SubjectArt
from sketch2life.infrastructure.story_video.layers.core.painted import ScenePictures
from sketch2life.infrastructure.story_video.layers.core.picture_library import reading_as
from sketch2life.infrastructure.story_video.layers.core.setting import setting_for
from sketch2life.infrastructure.story_video.layers.families import rig_motion
from sketch2life.infrastructure.story_video.layers.families.person import auto_person
from sketch2life.infrastructure.story_video.layers.families.person.profile import drawn_profile
from sketch2life.infrastructure.story_video.layers.families.walker import journey
from sketch2life.infrastructure.story_video.layers.scene.gestures import (
    done_by_hand,
    fire_left,
    sprayed_on,
)
from sketch2life.infrastructure.story_video.layers.scene.renderer import LayerRenderer
from sketch2life.infrastructure.story_video.saved_pictures import SavedDrawingDesigner

_SKIN = (240, 190, 160, 255)
_HAIR = (30, 30, 30, 255)


def _head(face: tuple[int, int, int, int], hair: tuple[int, int, int, int]) -> tuple[
    Image.Image, Image.Image,
]:
    subject = Image.new("RGBA", (120, 240), (255, 255, 255, 0))
    draw = ImageDraw.Draw(subject)
    draw.rectangle(hair, fill=_HAIR)
    draw.rectangle(face, fill=_SKIN)
    mask = Image.new("L", subject.size, 0)
    ImageDraw.Draw(mask).rectangle((10, 10, 109, 99), fill=255)
    return subject, mask


def test_a_face_with_its_hair_behind_it_looks_the_way_the_face_lies() -> None:
    subject, head = _head(face=(10, 30, 55, 99), hair=(40, 10, 109, 99))

    assert drawn_profile(subject, head) == "left"
    turned = subject.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    assert drawn_profile(turned, head.transpose(Image.Transpose.FLIP_LEFT_RIGHT)) == "right"


def test_a_face_under_its_hair_seen_from_the_front_looks_neither_way() -> None:
    subject, head = _head(face=(30, 40, 89, 99), hair=(10, 10, 109, 45))

    assert drawn_profile(subject, head) is None


def test_the_hose_stays_on_the_fire_until_the_scene_ends_and_puts_it_out_then() -> None:
    spans = sprayed_on(((100, 2_300, "spray"),), 8_000)

    assert spans == ((100, 7_500, "spray"),)
    assert fire_left(spans, 1_000) == 1.0
    assert 0.2 < fire_left(spans, 5_000) < 0.8
    assert fire_left(spans, 7_500) == 0.0


def test_a_fire_burns_on_until_the_one_told_to_spray_has_walked_in() -> None:
    spans = sprayed_on(((100, 2_300, "spray"),), 8_000)

    assert fire_left(spans, 3_000) < 1.0  # standing before it from the start: it dies down
    assert fire_left(spans, 3_000, since=2_500) == 1.0  # still on the way in: the fire burns
    assert 0.0 < fire_left(spans, 6_000, since=2_500) < 1.0
    assert fire_left(spans, 7_500, since=2_500) == 0.0  # and is out as the scene ends


def test_the_hose_comes_down_when_the_hands_are_told_something_else() -> None:
    spans = ((100, 2_300, "spray"), (5_000, 7_000, "wave"))

    assert sprayed_on(spans, 8_000) == spans
    assert sprayed_on(((0, 4_000, "wave"),), 8_000) == ((0, 4_000, "wave"),)


def test_a_person_stays_by_the_patient_its_place_shows() -> None:
    def story(place: str, things: tuple[str, ...], person: bool = True) -> SimpleNamespace:
        setting = SimpleNamespace(things=[SimpleNamespace(name=name) for name in things])
        return SimpleNamespace(person=person, name=place, setting=setting)

    tends = journey.WalkStory._tends
    assert tends(story("hospital_room", ("sick_child",)))  # type: ignore[arg-type]
    assert not tends(story("hospital_room", ()))  # type: ignore[arg-type]
    assert not tends(story("street", ("sick_child",)))  # type: ignore[arg-type]
    assert not tends(story("hospital_room", ("sick_child",), person=False))  # type: ignore[arg-type]


def test_the_words_at_the_patient_put_the_arm_out_to_it() -> None:
    examine = journey._ACTS["examine"]

    assert examine.search("Tim bạn đập thình thịch.") and examine.search("Mình hít thật sâu nhé.")
    assert not examine.search("Bác sĩ đi về nhà.")


def test_a_designer_can_redraw_a_vehicle_and_paint_its_views() -> None:
    for designer in (GeminiDrawingDesigner, SavedDrawingDesigner):
        assert callable(getattr(designer, "design", None))
        assert callable(getattr(designer, "views", None))


def test_a_thing_only_held_is_not_what_the_hands_do() -> None:
    spans = ((0, 3_000, "has_book"), (2_800, 4_700, "pick"), (3_700, 6_000, "has_flower"))

    assert done_by_hand(spans) == ((2_800, 4_700, "pick"),)


def test_a_person_of_a_job_still_goes_to_what_a_painting_shows() -> None:
    painted = ScenePictures(Image.new("RGB", (320, 180), (120, 180, 90)))
    stage = Stage("garden", action="go_to")

    away = setting_for(stage, 2, (320, 180), key="job", painted=painted)
    there = setting_for(stage, 2, (320, 180), key="job", painted=painted, to_scenery=True)

    assert away.stage.action == "cross"
    assert there.stage.action == "go_to"


def test_the_patient_faces_the_doctor_in_a_place_turned_over(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    seen: list[bool] = []
    monkeypatch.setattr(
        journey.company, "stand_child",
        lambda *args, turned=False, **more: seen.append(turned),
    )
    picture = Image.new("RGBA", (40, 100), (200, 150, 120, 255))
    for mirrored in (False, True):
        story = SimpleNamespace(
            name="hospital_room", said="Bác sĩ khám cho bạn nhỏ.", _patient=picture,
            setting=SimpleNamespace(mirrored=mirrored), steps={},
        )
        journey.WalkStory._helped(story, Image.new("RGBA", (64, 64)), 400.0, 600.0, 300.0,
                                  1.0, 0.5, False)

    assert seen == [False, True]


def test_a_patient_put_in_the_room_waits_at_one_place_through_its_scenes(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    stood: list[float] = []
    monkeypatch.setattr(
        journey.company, "stand_child",
        lambda layer, child, x, *args, **more: stood.append(x),
    )
    picture = Image.new("RGBA", (40, 100), (200, 150, 120, 255))
    for said in ("Bác sĩ đi tới bên bạn nhỏ để khám cho bạn.",
                 "Bác sĩ mỉm cười nói: tim bạn đập khỏe lắm.",
                 "Bác sĩ vẫy tay chào và chúc bạn mau khỏe."):
        story = SimpleNamespace(
            name="hospital_room", said=said, _patient=picture,
            setting=SimpleNamespace(mirrored=False), steps={},
        )
        journey.WalkStory._helped(story, Image.new("RGBA", (64, 64)), 400.0, 600.0, 300.0,
                                  1.0, 0.5, False)

    assert len(stood) == 3 and len(set(stood)) == 1  # no jump at a cut


def _walker(spread: int) -> Image.Image:
    """A person seen from the side, its feet ``spread`` pixels to each side of its middle."""

    image = Image.new("RGBA", (300, 700), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    ink = (200, 60, 60, 255)
    draw.ellipse((80, 10, 220, 190), fill=ink)
    draw.rectangle((140, 190, 160, 215), fill=ink)
    draw.rectangle((105, 215, 195, 400), fill=ink)
    for side in (-1, 1):
        top, foot = 150 + side * 18, 150 + side * spread
        draw.polygon([(top - 14, 400), (top + 14, 400), (foot + 14, 690), (foot - 14, 690)],
                     fill=ink)
    return image


def _feet_width(frame: Image.Image) -> int:
    shown = np.asarray(frame.getchannel("A")) > 128
    rows = np.flatnonzero(shown.any(axis=1))
    columns = np.flatnonzero(shown[rows[-1] - 12:rows[-1] + 1].any(axis=0))
    return int(columns[-1] - columns[0])


def test_a_person_drawn_in_mid_step_stands_with_its_feet_together() -> None:
    rig = auto_person.build(_walker(spread=90))
    assert rig is not None
    for step in range(24):  # it stands where it is: no ground goes by
        standing = rig.frame(step / 12, 0.0)
    assert _feet_width(standing) < 0.6 * _feet_width(rig.picture)


def test_a_person_swaying_on_the_spot_takes_no_step_and_one_that_goes_on_does() -> None:
    rig = auto_person.build(_walker(spread=90))
    assert rig is not None
    for step in range(96):  # four seconds of a small sway from side to side about one spot
        rig.frame(step / 24, 5.0 * math.sin(math.tau * step / 24))
    assert rig.walk_state[1] < 0.05
    for step in range(96, 144):  # then it goes on its way
        rig.frame(step / 24, 6.0 * (step - 96))
    assert rig.walk_state[1] > 0.7


def test_a_person_that_sets_off_at_a_walk_is_in_its_stride_at_once() -> None:
    rig = auto_person.build(_walker(spread=18))
    assert rig is not None
    for step in range(12):  # it stands
        rig.frame(step / 30, 0.0)
    for step in range(12, 18):  # then it walks off at a full pace: six frames of it
        rig.frame(step / 30, 30.0 * (step - 11))
    assert rig.walk_state[1] > 0.75  # no slide over the ground on still feet


def test_a_person_moved_for_one_frame_takes_no_step() -> None:
    rig = auto_person.build(_walker(spread=18))
    assert rig is not None
    for step in range(12):
        rig.frame(step / 30, 0.0)
    for step in range(12, 20):  # its way is counted anew by a little: it stands on
        rig.frame(step / 30, 40.0)
        assert rig.walk_state[1] < 0.05


def test_a_person_keeps_its_stride_when_its_way_is_counted_anew() -> None:
    rig = auto_person.build(_walker(spread=18))
    assert rig is not None
    for step in range(24):
        rig.frame(step / 30, 30.0 * step)
    stride, gone = rig.walk_state[1], rig.walk_state[2]
    assert stride > 0.7
    rig.frame(24 / 30, 0.0)  # another scene counts its way from nothing
    assert (rig.walk_state[1], rig.walk_state[2]) == (stride, gone)
    rig.frame(25 / 30, 30.0)
    assert rig.walk_state[1] > 0.7 and rig.walk_state[2] - gone < 60.0


def test_a_person_steps_over_ground_it_covers_while_its_own_motion_is_stilled() -> None:
    stepping, standing = (auto_person.build(_walker(spread=18)) for _ in range(2))
    assert stepping is not None and standing is not None
    for step in range(24):  # ``calm`` 0: a cut is near, nothing of its own moves
        walked = stepping.frame(step / 30, 30.0 * step, 0.0)
        stood = standing.frame(step / 30, 0.0, 0.0)
    assert _feet_width(walked) > 1.3 * _feet_width(stood) or stepping.walk_state[1] > 0.7
    assert stepping.walk_state[1] > 0.7


def test_a_person_that_comes_to_a_stop_closes_its_stride() -> None:
    rig = auto_person.build(_walker(spread=18))
    assert rig is not None
    way = 0.0
    for step in range(24):
        way += 20.0
        rig.frame(step / 30, way)
    for step in range(24, 36):  # it slows down to where it stops
        way += 20.0 * (1 - (step - 23) / 12)
        rig.frame(step / 30, way)
    for step in range(36, 42):
        rig.frame(step / 30, way)
    assert rig.walk_state[1] < 0.2
    for step in range(42, 114):  # a slow glide that goes on is still stepped
        way += 1.5
        rig.frame(step / 30, way)
    assert rig.walk_state[1] > 0.7


def _middle(frame: Image.Image, rows: slice) -> float:
    shown = np.asarray(frame.getchannel("A")) > 128
    inked = np.flatnonzero(shown.any(axis=1))
    columns = np.flatnonzero(shown[inked[0]:inked[-1] + 1][rows].any(axis=0))
    return float(columns[0] + columns[-1]) / 2


def test_a_person_that_bends_at_the_hip_keeps_its_feet_where_they_stand() -> None:
    rig = auto_person.build(_walker(spread=18))
    assert rig is not None
    for step in range(6):
        upright = rig.frame(step / 24, 0.0)
    rig.told = {"pick": 1.0}
    for step in range(6, 12):
        bent = rig.frame(step / 24, 0.0)
    head, feet = slice(0, 12), slice(-12, None)
    assert abs(_middle(bent, head) - _middle(upright, head)) > 20  # it does bend forward
    assert abs(_middle(bent, feet) - _middle(upright, feet)) <= 2  # on feet that do not slide


def test_hands_told_a_gesture_all_through_a_walk_in_come_up_once_it_stands() -> None:
    size = (640, 360)
    renderer = LayerRenderer(SubjectArt(_walker(spread=18)), family="person", size=size, fps=12)
    setting = replace(
        setting_for(Stage("garden", action="stay"), 1, size, key="motion"),
        gestures=((0, 6_000, "spray"), (0, 6_000, "has_book")),
    )
    scene = renderer._prepare_motion(LayerScene(6_000, "rest", "none", ()), setting, None)
    renderer._entry_end, renderer._exit_start = 1_000.0, 5_000.0
    told = []
    for ms in (1_000, 1_150, 1_300, 2_000, 4_850, 5_000):
        renderer._pose(scene, ms, 1)
        told.append(renderer._gestures_now)
    hose = [now["spray"] for now in told]
    assert hose[0] == 0.0 and 0.0 < hose[1] < hose[2] < 1.0  # not there at full in one frame
    assert hose[3] == 1.0 and 0.0 < hose[4] < 1.0 and hose[5] == 0.0  # and down before it leaves
    assert all(now["has_book"] == 1.0 for now in told)  # what it holds, it holds on the way too


def _most_rocked(subject: str | None) -> tuple[bool, float]:
    """Whether a person going somewhere is posed by its own joints when the library is read as
    ``subject``, and the widest angle its whole picture is turned by on the way."""

    size = (640, 360)
    with reading_as(subject):
        renderer = LayerRenderer(SubjectArt(_walker(spread=18)), family="person", size=size, fps=12)
        setting = setting_for(Stage("garden", action="go_to"), 1, size, key="motion")
        scene = renderer._prepare_motion(LayerScene(4_000, "travel", "none", ()), setting, None)
        jointed = rig_motion.person_driver(renderer) is not None
        turned = []
        for ms in range(600, 3_400, 100):
            renderer._pose(scene, ms, 1)
            turned.append(abs(renderer._part_angle))
    return jointed, max(turned)


def test_a_person_on_its_own_joints_is_not_rocked_as_one_piece_on_its_way() -> None:
    assert _most_rocked("chef") == (True, 0.0)  # its feet would skate under it
    jointed, most = _most_rocked(None)
    assert not jointed and most > 1.0  # a drawing moved in one piece still rocks as it goes


def test_a_person_drawn_standing_keeps_its_legs_as_drawn() -> None:
    rig = auto_person.build(_walker(spread=18))
    assert rig is not None
    assert rig._stand is None
