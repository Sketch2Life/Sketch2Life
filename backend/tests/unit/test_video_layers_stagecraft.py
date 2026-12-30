"""The staging every topic shares: camera, far scenery, air, beats and the sweep between places."""

from __future__ import annotations

from PIL import Image, ImageChops, ImageDraw

from sketch2life.domain.layer_scene import Event, LayerScene
from sketch2life.infrastructure.story_video.layers.core.setting import Placed
from sketch2life.infrastructure.story_video.layers.scene import ride_sound, stagecraft

SIZE = (320, 180)


def _scene(duration: int = 6000, events: tuple[Event, ...] = (), last: bool = False) -> LayerScene:
    return LayerScene(duration, "rest", "none", events, is_last=last)


def _plate() -> Image.Image:
    plate = Image.new("RGB", SIZE, (150, 200, 240))
    draw = ImageDraw.Draw(plate)
    draw.rectangle((0, 130, 320, 180), fill=(120, 200, 110))
    draw.rectangle((100, 20, 110, 130), fill=(90, 60, 40))  # a far pole from sky to ground
    return plate


def _changed(a: Image.Image, b: Image.Image) -> bool:
    return ImageChops.difference(a.convert("RGB"), b.convert("RGB")).getbbox() is not None


def test_camera_is_still_during_the_opening_and_moves_after_it():
    scene = _scene(8000)
    assert stagecraft.view(scene, 1, 2.0, 2000, intro_ms=5000).still
    after = stagecraft.view(scene, 1, 7.0, 7000, intro_ms=5000)
    assert after.zoom > 1.03


def test_camera_ends_a_scene_where_the_next_one_begins():
    first, second = _scene(6000), _scene(5000)
    end = stagecraft.view(first, 1, 6.0 - 1 / 24, 6000 - 1000 / 24)
    start = stagecraft.view(second, 2, 6.0, 0)
    assert abs(end.zoom - start.zoom) < 0.002
    assert abs(end.pan - start.pan) < 0.5
    assert end.near < 0.01 and start.near == 0.0


def test_camera_moves_in_on_the_subject_inside_the_scene():
    scene = _scene(6000)
    middle = stagecraft.view(scene, 2, 3.0, 3000)
    assert middle.zoom > 1.0 + stagecraft.BASE_ZOOM + 0.05
    box = stagecraft.window((1280, 720), middle, centre=900, feet=600, tall=260)
    assert box[0] >= 0 and box[1] >= 0 and box[2] <= 1280 and box[3] <= 720
    assert box[0] < 900 < box[2] and box[3] >= 600  # the subject and its ground stay in view
    assert (box[0] + box[2]) / 2 > 640  # nearer to where the subject stands


def test_camera_shows_the_whole_frame_while_a_word_is_on_the_picture():
    word = Event("part", 3000, 5000, "chân")
    scene = _scene(7000, (word,))
    assert stagecraft.view(scene, 1, 3.2, 3200).still
    assert stagecraft.calm(scene, 3000 + stagecraft.TAG_MS + 600) == 1.0  # the tag has left
    assert not stagecraft.view(scene, 1, 1.0, 1000).still


def test_a_name_that_is_only_captioned_does_not_hold_the_camera():
    scene = _scene(7000, (Event("name", 1500, 7000, "con gà"),))
    assert stagecraft.calm(scene, 3000) == 1.0


def test_a_count_holds_the_camera_for_as_long_as_it_is_shown():
    scene = _scene(7000, (Event("count", 1000, 5000, "chân", count=2),))
    assert stagecraft.calm(scene, 4000) == 0.0


def test_far_scenery_shifts_and_the_ground_does_not():
    plate = _plate()
    seen = stagecraft.View(zoom=1.04, pan=10.0)
    out = stagecraft.sheared(plate, 130 / 180, seen)
    assert out.size == plate.size
    assert not _changed(out.crop((0, 130, 320, 180)), plate.crop((0, 130, 320, 180)))
    assert _changed(out.crop((0, 0, 320, 60)), plate.crop((0, 0, 320, 60)))
    # No hole is left at the edge the sky moved away from.
    assert out.getpixel((0, 0)) == plate.getpixel((0, 0))
    assert stagecraft.sheared(plate, 130 / 180, stagecraft.View()) is plate


def test_air_is_drawn_by_day_and_left_out_in_the_rain():
    plate = _plate()
    assert _changed(stagecraft.air(plate, "day", 3.0), plate)
    assert stagecraft.air(plate, "day", 3.0, 0.0) is plate
    assert stagecraft.air(plate, None, 3.0) is plate
    assert not _changed(stagecraft.air(plate, "night", 3.0), stagecraft.air(plate, "night", 3.0))


def test_air_of_a_place_follows_its_light_and_kind():
    assert stagecraft.air_kind("garden", "day") == "day"
    assert stagecraft.air_kind("garden", "evening") == "evening"
    assert stagecraft.air_kind("garden", "night") == "night"
    assert stagecraft.air_kind("room", "day") == "indoors"
    assert stagecraft.air_kind("water", "day", under_water=True) == "water"
    assert stagecraft.air_kind(None, "day") is None
    assert stagecraft.air_kind("somewhere new", "day") is None


def test_beams_come_from_the_brighter_side_of_the_sky():
    plate = Image.new("RGB", SIZE, (90, 120, 160))
    ImageDraw.Draw(plate).ellipse((250, 0, 310, 50), fill=(255, 250, 200))
    assert stagecraft.sun_on_right(plate)
    assert not stagecraft.sun_on_right(plate.transpose(Image.Transpose.FLIP_LEFT_RIGHT))


def test_beats_tell_the_landing_a_new_thing_a_word_and_the_end():
    rainbow = Placed("rainbow", Image.new("RGBA", (60, 30), (255, 0, 0, 255)), (20, 10))
    rain = Placed("raindrops", Image.new("RGBA", (60, 30), (0, 0, 255, 255)), (0, 0))
    first = stagecraft.beats_of(_scene(8000), (), intro_ms=5000)
    assert [beat.kind for beat in first] == ["alive", "open", "land"]
    scene = _scene(6000, (Event("part", 3000, 5000, "mỏ"),), last=True)
    told = stagecraft.beats_of(
        scene, (rainbow, rain), new_place=True, fresh=frozenset({"rainbow", "raindrops"}),
    )
    assert [beat.kind for beat in told] == ["wipe", "appear", "word", "finale"]
    assert told[1].box == (20, 10, 80, 40)
    # A thing the scene before already showed is not greeted again.
    assert "appear" not in [b.kind for b in stagecraft.beats_of(scene, (rainbow,))]


def test_a_thing_that_comes_into_view_is_greeted_when_it_comes():
    cloud = Placed("sun", Image.new("RGBA", (40, 40), (255, 255, 0, 255)), (100, 10),
                   comes=(2000, 3000))
    beats = stagecraft.beats_of(_scene(6000), (cloud,))
    assert beats[0].kind == "appear" and 2000 <= beats[0].at_ms <= 3000


def test_sparkles_are_seen_only_round_their_beat():
    plate = _plate()
    beat = stagecraft.Beat("appear", 1000.0, (100, 40, 200, 100))
    assert stagecraft.sparkled(plate, [beat], 500) is plate
    lit = stagecraft.sparkled(plate, [beat], 1400)
    assert _changed(lit, plate)
    assert not _changed(lit.crop((0, 150, 320, 180)), plate.crop((0, 150, 320, 180)))
    assert stagecraft.sparkled(plate, [beat], 3000) is plate
    landed = stagecraft.sparkled(
        plate, [stagecraft.Beat("land", 0.0)], 300, subject=(120, 60, 200, 140),
    )
    assert _changed(landed, plate)


def test_sounds_follow_the_beats_and_never_start_together():
    beats = [
        stagecraft.Beat("wipe", 0.0), stagecraft.Beat("appear", 100.0),
        stagecraft.Beat("word", 3000.0), stagecraft.Beat("finale", 5900.0),
    ]
    assert stagecraft.sounds_of(beats, 6000) == [("whoosh", 0), ("pop", 3000)]


def test_every_beat_sound_is_made_and_stays_soft():
    import random

    for kind in ("chime", "twinkle", "pop", "whoosh"):
        made = ride_sound._effect(kind, random.Random(1))
        assert 0.05 * ride_sound.RATE < len(made) < 1.5 * ride_sound.RATE
        assert 0.01 < max(abs(value) for value in made) < 0.2
    assert ride_sound._effect("chime", random.Random(1)) != ride_sound._effect(
        "twinkle", random.Random(1))


def test_sweep_goes_from_one_place_to_the_other_without_showing_both():
    old, new = Image.new("RGB", SIZE, (200, 40, 40)), Image.new("RGB", SIZE, (40, 40, 200))
    assert stagecraft.wiped(old, new, 0.0) is old
    assert stagecraft.wiped(old, new, 1.0) is new
    half = stagecraft.wiped(old, new, 0.5)
    assert half.getpixel((10, 90)) == (40, 40, 200)  # behind the front: the new place
    assert half.getpixel((310, 90)) == (200, 40, 40)  # ahead of it: still the old one
    # The two sides of a cut draw the same picture at the cut.
    assert not _changed(half, stagecraft.wiped(old, new, 1 - 0.5))
    early, late = stagecraft.wiped(old, new, 0.2), stagecraft.wiped(old, new, 0.8)
    assert early.getpixel((160, 90)) == (200, 40, 40)
    assert late.getpixel((160, 90)) == (40, 40, 200)


def test_what_stands_before_the_subject_goes_by_faster_than_the_camera():
    frame = Image.new("RGB", (640, 360), (200, 220, 240))
    bush = Image.new("RGBA", (200, 90), (0, 0, 0, 0))
    ImageDraw.Draw(bush).ellipse((0, 0, 199, 89), fill=(60, 150, 60, 255))

    def left_edge(pan: float) -> int:
        seen = stagecraft.View(1.07, pan, 0.0, 0.0)
        shown = stagecraft.fronted(frame, bush, seen, 0.0)
        box = ImageChops.difference(shown, frame).crop((0, 0, 320, 360)).getbbox()
        assert box is not None and box[1] > 180  # only at the foot of the frame
        return box[2]

    assert stagecraft.fronted(frame, None, stagecraft.View(), 0.0) is frame
    assert left_edge(0.0) - left_edge(20.0) > 20.0 * 0.5  # further than the ground's own way


def test_a_painted_place_goes_grey_under_the_rain_and_keeps_its_colour_without():
    frame = Image.new("RGB", (64, 36), (90, 170, 250))

    assert stagecraft.overcast(frame, 0.0) is frame
    r, g, b = stagecraft.overcast(frame, 1.0).getpixel((5, 5))
    assert b - r < 250 - 90 and b < 250
