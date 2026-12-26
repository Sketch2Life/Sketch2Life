"""FEAT-099 S5/S6: which picture shows each sentence of a scene, and its fallback when it cannot be
shown.
"""

from __future__ import annotations

import pytest

from sketch2life.domain.layer_scene import Beat, Subject, plan_scene

LEGS = ((0.1, 0.7, 0.2, 1.0), (0.3, 0.7, 0.4, 1.0), (0.6, 0.7, 0.7, 1.0), (0.8, 0.7, 0.9, 1.0))
EARS = ((0.05, 0.0, 0.2, 0.2),)


def _subject(**changes) -> Subject:
    return Subject(
        **{
            "name": "con hươu",
            "parts": {"chân": LEGS, "tai": EARS},
            "countable": frozenset({"chân"}),
            **changes,
        }
    )


def _plan(beats, subject=None, *, age=90, first=False, last=False, duration=10_000):
    return plan_scene(
        beats=beats,
        subject=subject or _subject(),
        duration_ms=duration,
        age_months=age,
        is_first=first,
        is_last=last,
    )


def _beat(
    text: str, kind: str | None = "PART", part: str | None = None, start: int = 0, end: int = 4_000
) -> Beat:
    return Beat(text=text, start_ms=start, end_ms=end, kind=kind, part=part)


@pytest.mark.parametrize(
    "beat, template",
    [
        (_beat("Hươu là một loài thú.", "WHAT_IT_IS"), "name"),
        (_beat("Đôi tai giúp hươu nghe rõ.", part="tai"), "part"),
        (_beat("Hươu có bốn chân.", part="chân"), "count"),
        (_beat("Hươu chạy rất nhanh trên cỏ.", part="chân"), "move"),
    ],
)
def test_each_fact_gets_the_picture_that_shows_it(beat: Beat, template: str) -> None:
    scene = _plan([beat])

    assert [event.template for event in scene.events] == [template]
    assert scene.events[0].wanted is None


def test_a_part_is_shown_where_it_is_and_a_count_numbers_every_piece() -> None:
    part = _plan([_beat("Đôi tai giúp hươu nghe rõ.", part="tai")]).events[0]
    count = _plan([_beat("Hươu có bốn chân.", part="chân")]).events[0]

    assert part.boxes == EARS and part.label == "tai"
    assert count.boxes == LEGS and count.count == 4 and count.label == "chân"


def test_pieces_are_numbered_from_left_to_right_whatever_order_they_were_found_in() -> None:
    """The masks come sorted by depth and size, which made the numbers jump about."""

    found = (LEGS[2], LEGS[0], LEGS[3], LEGS[1])
    subject = _subject(parts={"chân": found})

    count = _plan([_beat("Hươu có bốn chân.", part="chân")], subject).events[0]

    assert count.boxes == LEGS


@pytest.mark.parametrize(
    "beat, age, template, wanted",
    [
        # Three legs were found, the sentence says four: numbering them would be wrong.
        (_beat("Hươu có bốn chân.", part="chân"), 90, "part", "count"),
        # The part was never located.
        (_beat("Cái đuôi giúp hươu giữ thăng bằng.", part="đuôi"), 90, "name", "part"),
        # No approved picture of the use, of the change or of the comparison.
        (_beat("Người ta yêu quý hươu.", "USE"), 90, "name", "use"),
        (_beat("Sừng hươu rụng rồi mọc lại.", part="sừng"), 90, "name", "change"),
        (_beat("Hươu cao hơn con chó.", "WHAT_IT_IS"), 90, "name", "compare"),
    ],
)
def test_what_cannot_be_shown_falls_back_and_says_so(
    beat: Beat, age: int, template: str, wanted: str
) -> None:
    subject = _subject(parts={"chân": LEGS[:3], "tai": EARS}) if wanted == "count" else _subject()

    event = _plan([beat], subject, age=age).events[0]

    assert (event.template, event.wanted) == (template, wanted)


def test_a_count_above_the_age_limit_is_not_numbered() -> None:
    six = tuple((i / 7, 0.7, i / 7 + 0.1, 1.0) for i in range(6))
    beat = _beat("Con kiến có sáu chân.", part="chân")

    young = _plan([beat], _subject(parts={"chân": six}), age=48).events[0]
    older = _plan([beat], _subject(parts={"chân": six}), age=90).events[0]

    assert (young.template, young.wanted) == ("part", "count")
    assert older.template == "count"


@pytest.mark.parametrize(
    "role, text", [("use", "Người ta yêu quý hươu."), ("change", "Sừng hươu rụng rồi mọc lại.")]
)
def test_an_approved_picture_unlocks_its_template(role: str, text: str) -> None:
    subject = _subject(pictures=frozenset({role}))

    assert _plan([_beat(text, "USE")], subject).events[0].template == role


def test_strokes_that_are_not_separate_pieces_are_never_numbered() -> None:
    # A shell drawn with two strokes is one shell.
    shell = _subject(name="con rùa", parts={"mai": LEGS[:2]}, countable=frozenset())

    told = _plan([_beat("Rùa có hai mai.", part="mai")], shell).events[0]

    assert (told.template, told.wanted) == ("part", "count")


def test_a_fact_without_a_named_part_counts_only_the_part_that_follows_the_number() -> None:
    car = _subject(
        name="ô tô",
        parts={"đường": LEGS[:1], "bánh xe": LEGS[:2]},
        countable=frozenset({"bánh xe"}),
    )

    about_wheels = _plan([_beat("Ô tô có hai bánh xe chạy trên đường.", "WHAT_IT_IS")], car).events[
        0
    ]
    other = _plan([_beat("Ô tô là xe có bốn bánh chạy trên đường.", "WHAT_IT_IS")], car).events[0]

    assert (about_wheels.template, about_wheels.label, about_wheels.count) == (
        "count",
        "bánh xe",
        2,
    )
    assert (other.template, other.boxes) == ("name", ())


def test_a_part_event_starts_at_its_word_and_stays_for_the_longer_hold() -> None:
    first = _beat("Đôi tai giúp hươu nghe rõ.", part="tai", start=500, end=4_500)
    second = _beat("Nhìn kìa, hươu có bốn chân.", part="chân", start=5_000, end=9_000)

    events = _plan([first, second]).events

    assert events[0].start_ms == pytest.approx(
        500 + 4_000 * first.text.find("tai") / len(first.text), abs=1
    )
    # A count of four takes its three steps and then rests whole for two seconds: it starts
    # early enough for all of that, never after its word.
    assert events[1].start_ms <= 5_000 + 4_000 * second.text.find("bốn") / len(second.text) + 1
    assert events[0].end_ms == first.end_ms
    assert events[1].end_ms == events[1].start_ms + 2000 + 3 * 320


def test_a_sentence_without_a_fact_shows_no_template() -> None:
    assert _plan([_beat("Hươu vui vẻ nhìn quanh.", None)]).events == ()


def test_the_first_scene_reveals_the_drawing_and_names_it() -> None:
    scene = _plan([_beat("Chào bạn nhỏ.", None)], first=True)

    assert scene.reveal and [event.template for event in scene.events] == ["name"]


@pytest.mark.parametrize("age", [48, 60])
def test_the_last_scene_has_no_unspoken_part_recap(age: int) -> None:
    scene = _plan([_beat("Tạm biệt hươu.", None)], age=age, last=True)

    assert scene.events == () and scene.invitation is None


def test_no_invitation_when_nothing_can_be_counted_for_this_age() -> None:
    scene = _plan([_beat("Tạm biệt hươu.", None)], _subject(parts={"tai": EARS}), age=48, last=True)

    assert scene.invitation is None


@pytest.mark.parametrize(
    "text, motion",
    [
        ("Hươu chạy rất nhanh.", "travel"),
        ("Chim bay trên trời.", "float"),
        ("Thỏ nhảy qua suối.", "hop"),
    ],
)
def test_a_movement_sentence_moves_the_drawing_that_way(text: str, motion: str) -> None:
    assert _plan([_beat(text, "USE")]).events[0].motion == motion


def test_a_number_about_something_else_never_numbers_the_part() -> None:
    # Three toes must not put 1, 2, 3 on three legs.
    subject = _subject(parts={"chân": LEGS[:3]})

    event = _plan([_beat("Mỗi chân hươu có ba ngón.", part="chân")], subject).events[0]

    assert (event.template, event.count, event.wanted) == ("part", 0, None)


@pytest.mark.parametrize("sentence", ["Hươu đi bộ trong rừng.", "Hươu bước đi chậm rãi."])
def test_walking_words_start_a_movement(sentence):
    scene = plan_scene(
        beats=[Beat(sentence, 500, 3_000, "USE", None)],
        subject=Subject("con hươu"),
        duration_ms=6_000,
        age_months=90,
        is_first=False,
        is_last=False,
    )

    assert [(event.template, event.motion) for event in scene.events] == [("move", "travel")]


def test_part_overlay_holds_for_two_seconds_when_its_trigger_is_late() -> None:
    first = _beat("Hươu có bốn chân.", part="chân", start=500, end=2500)
    later = _beat("Hươu có hai tai.", None, start=2600, end=5000)
    events = _plan([first, later]).events
    assert len(events) == 1 and events[0].template == "count"
    # Three steps to count to four, then the whole count rests for two seconds.
    assert events[0].end_ms == events[0].start_ms + 2000 + 3 * 320


def test_part_overlay_requires_the_part_to_be_spoken() -> None:
    assert _plan([_beat("Hươu có hai tai.", part="chân")]).events == ()


def test_fact_without_matching_part_is_not_assigned_to_an_unrelated_clause() -> None:
    from sketch2life.domain.layer_beats import scene_beats

    clauses = [("Hươu có hai tai.", 0, 2000), ("Hươu đi trong vườn.", 2000, 4000)]
    facts = [{"kind": "PART", "part": "chân", "key_terms": ["chân"]}]
    assert all(beat.kind is None for beat in scene_beats(clauses, facts))


@pytest.mark.parametrize("kind", ["PART", "USE"])
def test_a_short_motion_label_holds_for_two_seconds(kind: str) -> None:
    fact = _beat("Hươu chạy rất nhanh trên cỏ.", kind=kind, part="chân", start=700, end=2_300)
    story = _beat("Hươu thấy yên tâm rồi.", kind=None, start=2_500, end=4_500)
    (event,) = _plan([fact, story]).events

    assert event.template == "move" and event.label == "chạy"
    assert fact.start_ms <= event.start_ms < fact.end_ms
    assert event.end_ms == event.start_ms + 2000


def test_a_count_through_a_comma_holds_until_the_whole_sentence_ends() -> None:
    from sketch2life.domain.layer_beats import scene_beats

    clauses = [("Chó có hai tai cụp,", 200, 1100), ("nằm ở hai bên đầu.", 1140, 4200)]
    facts = [{"kind": "PART", "part": "tai", "key_terms": ["tai"]}]

    (event,) = _plan(scene_beats(clauses, facts, visible_parts=True), Subject("chó")).events
    assert event.template == "count"
    assert 200 <= event.start_ms < 1100
    assert event.end_ms == 4200


@pytest.mark.parametrize("sentence", [
    "Kem muốn đi dạo quanh khu vườn.",
    "Chú Na đi dạo trong vườn.",
])
def test_strolling_story_beat_produces_a_travel_event(sentence: str) -> None:
    from sketch2life.domain.layer_beats import scene_beats

    beats = scene_beats([(sentence, 0, 4000)], [])
    assert beats[0].kind is None
    assert [(event.template, event.motion) for event in _plan(beats).events] == [
        ("move", "travel")
    ]


@pytest.mark.parametrize("sentence", [
    "Con bò có bốn chân.",
    "Kem đi trong vườn.",
    "Kem nhìn máy bay trên trời.",
])
def test_unrelated_story_beats_do_not_produce_movement(sentence: str) -> None:
    assert _plan([_beat(sentence, None)]).events == ()


def test_a_part_is_put_away_before_the_next_sentence_is_heard() -> None:
    from sketch2life.domain.layer_beats import scene_beats

    clauses = [("Gà có mỏ nhọn.", 200, 900), ("Gà cúi đầu xuống đất.", 1_400, 3_000)]
    facts = [{"kind": "PART", "part": "mỏ", "key_terms": ["mỏ"]}]

    beats = scene_beats(clauses, facts, visible_parts=True)
    events = _plan(beats, Subject("gà", {"mỏ": EARS})).events
    (part,) = [event for event in events if event.template == "part"]
    assert part.end_ms + 300 <= 1_400  # faded out before "cúi đầu" is heard
    assert part.end_ms >= 900  # but not before its own words are said


def test_the_last_part_of_a_scene_stays_to_its_end() -> None:
    from sketch2life.domain.layer_beats import scene_beats

    clauses = [("Gà có mỏ nhọn.", 200, 1_800)]
    facts = [{"kind": "PART", "part": "mỏ", "key_terms": ["mỏ"]}]
    events = _plan(scene_beats(clauses, facts, visible_parts=True), Subject("gà", {"mỏ": EARS}),
                   duration=4_000).events
    (part,) = [event for event in events if event.template == "part"]
    assert part.end_ms >= 1_800


@pytest.mark.parametrize("sentence, part", [
    ("Cồ có cái mào đỏ.", "mào"),
    ("Vàng có cái đuôi cong.", "đuôi"),
    ("Mướp có đôi tai nhọn.", "tai"),
])
def test_a_story_sentence_naming_a_part_it_has_shows_that_part(sentence: str, part: str) -> None:
    from sketch2life.domain.layer_beats import scene_beats

    (beat,) = scene_beats([(sentence, 100, 2_000)], [], visible_parts=True)
    assert beat.kind == "PART" and beat.part == part


def test_a_story_sentence_without_a_part_stays_a_plain_beat() -> None:
    from sketch2life.domain.layer_beats import scene_beats

    (beat,) = scene_beats([("Cồ bước ra vườn.", 100, 2_000)], [], visible_parts=True)
    assert beat.kind is None
