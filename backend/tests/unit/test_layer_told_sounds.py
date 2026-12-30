"""The sounds a scene's own words tell of are heard as the words are said."""

from __future__ import annotations

import array
import io
import random
import wave
from functools import partial
from types import SimpleNamespace

from sketch2life.domain.layer_scene import Beat
from sketch2life.infrastructure.story_video.layers.core.picture_library import reading_as
from sketch2life.infrastructure.story_video.layers.families.walker.journey import WalkStory
from sketch2life.infrastructure.story_video.layers.scene import ride_sound, told_sounds
from sketch2life.infrastructure.story_video.layers.scene.engine import _heard_things


def test_each_word_of_a_sound_is_heard_when_it_is_said() -> None:
    words = "thế là cồ cúi xuống mổ, mổ, mổ."
    beat = Beat(words, 1_000, 4_000, words_ms=tuple((300 * n, 300 * n + 200) for n in range(8)))

    assert told_sounds.heard([beat], 6_000) == [("peck", 2_500), ("peck", 2_800), ("peck", 3_100)]


def test_a_wish_or_a_use_is_no_sound_yet() -> None:
    told = [Beat("Hôm nay, cô đi hái một bông hoa.", 0, 3_000),
            Beat("Gà có mỏ nhọn để mổ thóc.", 3_000, 6_000)]

    assert told_sounds.heard(told, 8_000) == []
    assert [kind for kind, _ in told_sounds.heard([Beat("Cô cúi xuống hái.", 0, 2_000)], 4_000)] == [
        "pop"]


def test_no_made_sound_covers_the_real_call_joined_to_its_words() -> None:
    called = Beat("Tu tu! Tàu kêu tu tu.", 0, 3_000, calls_ms=((3_100, 3_700),))
    later = Beat("Nào, mình cùng kêu tu tu nhé.", 4_000, 7_000)

    assert [kind for kind, _ in told_sounds.heard([called], 5_000)] == []
    assert [kind for kind, _ in told_sounds.heard([called, later], 9_000)] == ["toot"]


def test_a_sound_the_stage_already_makes_is_not_made_twice() -> None:
    staged = [("water", 400), ("quack", 900)]

    assert told_sounds.joined(staged, [("water", 1_600), ("water", 4_800), ("siren", 500)]) == [
        *staged, ("water", 4_800), ("siren", 500)]


def test_the_bed_can_make_every_sound_the_words_tell_of() -> None:
    for kind, _words in told_sounds._TOLD:
        assert kind in ride_sound.KINDS
    for kind in sorted(ride_sound.KINDS):
        made = ride_sound._effect(kind, random.Random(3))
        assert 0.02 * ride_sound.RATE < len(made) < 1.5 * ride_sound.RATE, kind
        assert 0.02 < max(abs(value) for value in made) < 0.2, kind  # heard, and under the voice


def test_a_footfall_is_heard_in_the_bed_where_the_foot_comes_down() -> None:
    scenes = [(0, 2_000)]
    still = bytes(ride_sound.bed(scenes, ("sunset",), None, airs=("indoor",)))
    walked = ride_sound.bed(scenes, ("sunset",), None, airs=("indoor",), events=[("step", 1_000)])
    with wave.open(io.BytesIO(walked)) as sound:
        heard = array.array("h", sound.readframes(sound.getnframes()))

    assert still != walked
    loud = [number for number, value in enumerate(heard) if abs(value) > 300]
    assert loud and ride_sound.RATE <= loud[0] and loud[-1] < 1.1 * ride_sound.RATE


def _walking(seconds: float, way: float) -> SimpleNamespace:
    """A journey whose walker crosses ``way`` pixels in the first half of its scene."""

    story = SimpleNamespace(
        duration_ms=1000 * seconds, role="hello", heard=None, offset=0.0, person=False,
        traveller=SimpleNamespace(height=200.0, _stride=lambda: 100.0),
        world=SimpleNamespace(scroll=lambda s: 0.0),
        _way=lambda share, length, heard=None: (
            0.0, way * min(share / 0.5, 1.0), 1.0 if share < 0.5 else 0.0),
        _walker_height=lambda: 200.0, _ducks_set_off=lambda heard: 0.5, _ambles=lambda: False,
    )
    story._heard = partial(WalkStory._heard, story)
    story.footfalls = partial(WalkStory.footfalls, story)
    return story


def test_a_foot_comes_down_each_half_stride_and_none_while_it_stands() -> None:
    story = _walking(4.0, 500.0)

    falls = story.footfalls()

    assert len(falls) == 9 or len(falls) == 10  # ten half strides of 50 px in 500 px
    assert all(at < 2_000 for at in falls)
    gaps = [after - before for before, after in zip(falls, falls[1:], strict=False)]
    assert max(gaps) - min(gaps) <= 40  # an even pace


def test_a_walk_is_heard_by_who_walks_it() -> None:
    job = SimpleNamespace(scene=SimpleNamespace(duration_ms=4_000), beats=())
    ride = _walking(4.0, 500.0)
    ride.walkers_seen, ride.said = False, ""

    def heard(person: bool, limb: object, family: str = "legs") -> set[str]:
        ride.person = person
        assets = SimpleNamespace(
            renderer=SimpleNamespace(_limb=limb), work=(), family=family, name="dog")
        with reading_as("dog"):
            return {kind for kind, _ in _heard_things(ride, job, assets)}

    assert heard(True, None) == {"step"}
    assert heard(False, None) == {"pat"}
    assert heard(False, object()) == {"thud"}
    assert heard(False, None, "swim") == set()
