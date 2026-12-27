"""A walker as its scene ends: it walks out over the edge, but not while it is turned to us, not
through a child it has come to, and no patient waits before the script brings one."""

from __future__ import annotations

from functools import partial
from types import SimpleNamespace

from sketch2life.infrastructure.story_video.layers.core.picture_library import reading_as
from sketch2life.infrastructure.story_video.layers.families.walker import journey
from sketch2life.infrastructure.story_video.layers.families.walker.journey import WalkStory

_LENGTH = 6000.0


def _walker(said: str, *, person: bool = False) -> SimpleNamespace:
    walker = SimpleNamespace(
        person=person, said=said, role="hello", ducking=False, _patient=None,
        _cut_before=False, _cut_after=True, traveller=SimpleNamespace(width=300, height=200),
        _way=lambda share, length, heard=None: (600.0, 0.0, 0.0),
    )
    walker.name, walker.setting = "park", None
    for own in ("_faces_us_until", "_stays_with_the_child", "_tends"):
        setattr(walker, own, partial(getattr(WalkStory, own), walker))
    return walker


def _x_at(walker: SimpleNamespace, local: float, heard: list[tuple[str, float, float]]) -> float:
    with reading_as("dog"):
        return WalkStory._at_the_edges(walker, local, _LENGTH, heard, 200.0, 600.0, 0.0, 0.0)[0]


def test_a_walker_leaves_over_the_edge_as_its_scene_ends() -> None:
    heard = [("vàng vẫy đuôi.", 0.0, 1.0)]
    walker = _walker("Vàng vẫy đuôi.")
    assert _x_at(walker, _LENGTH - 2500.0, heard) == 600.0
    assert _x_at(walker, _LENGTH - 100.0, heard) < 300.0


def test_a_walker_turned_to_us_to_the_end_of_its_scene_stays_to_the_cut() -> None:
    said = "Vàng vẫy đuôi. Nào, mình cùng kêu gâu gâu nào!"
    heard = [("vàng vẫy đuôi.", 0.0, 0.5), ("nào, mình cùng kêu gâu gâu nào!", 0.5, 1.0)]
    walker = _walker(said)
    for local in (_LENGTH - 1500.0, _LENGTH - 400.0, _LENGTH - 1.0):
        assert _x_at(walker, local, heard) == 600.0


def test_a_walker_sets_off_only_when_it_is_on_its_side_again() -> None:
    said = "Mình cùng kêu gâu gâu nào! Rồi Vàng đi tiếp."
    heard = [("mình cùng kêu gâu gâu nào!", 0.0, 0.75), ("rồi vàng đi tiếp.", 0.75, 1.0)]
    walker = _walker(said)
    back = (0.75 + journey._TURN_BACK) * _LENGTH  # by then it has turned back to its side
    assert _x_at(walker, back - 50.0, heard) == 600.0
    assert _x_at(walker, _LENGTH - 50.0, heard) < 300.0


def test_asking_a_child_is_no_turn_to_us() -> None:
    assert journey._turned_until("Chú đi tới hỏi bé.", [("chú đi tới hỏi bé.", 0.0, 1.0)]) == 0.0
    assert journey._turned_until("Vàng vẫy đuôi.", None) == 0.0
    assert journey._turned_until("Mình cùng kêu nào!", None) >= 1.0


def _officers_hand(name: str, said: str, heard: list[tuple[str, float, float]] | None,
                   share: float, moving: float = 0.0) -> float:
    officer = SimpleNamespace(person=True, name=name, ducking=False, said=said)
    acts: dict[str, float] = {}
    with reading_as("police_officer"):
        # 0.65 s: the top of the hand's swing, so only its coming up is measured
        WalkStory._signals(officer, acts, moving, 0.65, share, _LENGTH, heard)
    return acts.get("wave", 0.0)


def test_an_officers_palm_is_not_up_for_the_one_frame_of_a_cut() -> None:
    palm = partial(_officers_hand, "crossing", "Chú đứng ở ngã tư đường phố.", None)
    rise = 500.0 / _LENGTH

    assert palm(0.0) == 0.0  # the first frame: it stands there, and has not set off yet
    assert 0.0 < palm(0.25 * rise) < palm(0.6 * rise) < 0.99  # the palm comes up over a moment
    assert palm(0.5) > 0.99  # standing at the crossing, it signals
    assert palm(0.5, moving=0.5) == 0.0  # walking, it signals nothing


def test_an_officers_goodbye_wave_does_not_jump_up() -> None:
    said = "Chú đưa bé về nhà. Chú vẫy tay chào tạm biệt."
    heard = [("chú đưa bé về nhà.", 0.0, 0.4), ("chú vẫy tay chào tạm biệt.", 0.4, 1.0)]
    wave = partial(_officers_hand, "street", said, heard)
    rise = 500.0 / _LENGTH

    assert wave(0.3) == 0.0 and wave(0.4) == 0.0  # nothing before the words of the goodbye
    assert 0.0 < wave(0.4 + 0.25 * rise) < wave(0.4 + 0.6 * rise) < 0.99
    assert wave(0.9) > 0.99  # and it keeps waving to the end of the scene


def test_a_person_stays_with_the_child_it_has_come_to() -> None:
    said = "Lúc sau, trong công viên có một bé đứng khóc. Chú nhẹ nhàng đi tới hỏi bé."
    heard = [(said.lower(), 0.0, 1.0)]
    with reading_as("police_officer"):
        came = _walker(said, person=True)
        assert WalkStory._at_the_edges(
            came, _LENGTH - 100.0, _LENGTH, heard, 200.0, 600.0, 0.0, 0.0)[0] == 600.0
        leads = _walker("Thế là chú dắt bé về đồn công an.", person=True)
        assert WalkStory._at_the_edges(
            leads, _LENGTH - 100.0, _LENGTH, None, 200.0, 600.0, 0.0, 0.0)[0] < 600.0
        # Brought there to wait for its mother, they wait: the next scene finds them there.
        waits = _walker("Thế là chú dắt bé về đồn công an chờ mẹ.", person=True)
        assert WalkStory._at_the_edges(
            waits, _LENGTH - 100.0, _LENGTH, None, 200.0, 600.0, 0.0, 0.0)[0] == 600.0


def test_a_person_by_its_patient_is_there_from_the_first_frame_of_the_scene() -> None:
    tends = _walker("Bác sĩ mỉm cười.", person=True)
    tends._cut_before = True
    tends.name = "hospital_room"
    tends.setting = SimpleNamespace(things=[SimpleNamespace(name="sick_child")])
    with reading_as("doctor"):
        at = WalkStory._at_the_edges(tends, 0.0, _LENGTH, None, 200.0, 600.0, 0.0, 0.0)
        assert at == (600.0, 0.0, 0.0)  # not out at the edge it would walk in from
        tends.setting = SimpleNamespace(things=[])
        assert WalkStory._at_the_edges(  # with no patient there it walks in over the edge
            tends, 0.0, _LENGTH, None, 200.0, 600.0, 0.0, 0.0)[0] > 1100.0


def test_no_patient_waits_before_the_script_brings_one(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    stood: list[object] = []
    monkeypatch.setattr(
        journey.company, "stand_child", lambda layer, child, *args, **more: stood.append(child),
    )
    # The words of this scene only speak of the work; the script lays its patient out later.
    story = SimpleNamespace(
        name="hospital_room", said="Khi khám bệnh, bác sĩ đeo ống nghe để nghe tim của bạn.",
        _patient=None, setting=None, steps={}, _figure=lambda code: code,
        _brought=frozenset({"sick_child", "bed"}),
    )
    WalkStory._helped(story, None, 400.0, 600.0, 300.0, 1.0, 0.5, False)
    assert stood == []  # no other child than the one the script brings

    story._brought = frozenset({"bed"})  # a script that lays no patient out: the words show one
    WalkStory._helped(story, None, 400.0, 600.0, 300.0, 1.0, 0.5, False)
    assert stood == ["lost_child"]


def test_a_journey_is_told_what_the_script_lays_out_in_any_scene() -> None:
    from sketch2life.domain.layer_stage import Proposal, SceneWords
    from sketch2life.infrastructure.story_video.layers.scene import engine

    pictures = SimpleNamespace(
        props=(SimpleNamespace(name="bed"),),
        reserve=(SimpleNamespace(name="bed"), SimpleNamespace(name="sick_child")),
    )
    words = (
        SceneWords(1, "Đây là bác sĩ."),
        SceneWords(2, "Bác sĩ khám cho bạn.", proposed=Proposal(things=("chair",))),
    )
    assert engine._brought(SimpleNamespace(pictured=pictures), words) == {
        "bed", "sick_child", "chair"}
    assert engine._brought(SimpleNamespace(pictured=None), words[:1]) == frozenset()


def test_a_person_does_not_walk_out_through_a_patient_the_words_put_before_it() -> None:
    walker = _walker("Bác sĩ khám cho bạn nhỏ.", person=True)
    walker.name = "hospital_room"
    late = _LENGTH - 100.0
    with reading_as("doctor"):
        stays = WalkStory._at_the_edges(walker, late, _LENGTH, None, 200.0, 600.0, 0.0, 0.0)
        assert stays[0] == 600.0
        walker._brought = frozenset({"sick_child"})  # the script's own patient: not in this scene
        goes = WalkStory._at_the_edges(walker, late, _LENGTH, None, 200.0, 600.0, 0.0, 0.0)
        assert goes[0] < 500.0  # with nobody before it, it walks out over the edge
