"""A boat sails over the water when it is sent, and comes in to the pier at the bank."""

from types import SimpleNamespace

from sketch2life.domain.layer_scene import LayerScene
from sketch2life.infrastructure.story_video.layers.core.picture_library import reading_as
from sketch2life.infrastructure.story_video.layers.families.vehicle.vessel import _load
from sketch2life.infrastructure.story_video.layers.scene.engine import _dock_plate
from sketch2life.infrastructure.story_video.layers.scene.route import _sail_x


def _boat(action: str, *, mirrored: bool = False, dock: bool = False, scene_no: int = 0):
    setting = SimpleNamespace(mirrored=mirrored, stage=SimpleNamespace(action=action))
    renderer = SimpleNamespace(
        _last_ms=lambda scene: 10_000.0, _at_dock=dock, _scene_count=5 if scene_no else 0,
        text_scene=scene_no,
    )
    scene = LayerScene(10_000, "rest", "none", ())  # a real scene: its fields are checked
    return renderer, scene, setting


def test_a_boat_sails_across_the_lake_the_way_it_looks():
    for mirrored in (False, True):
        xs = [
            _sail_x(*_boat("go_to", mirrored=mirrored, scene_no=n)[:2],
                    ms, _boat("go_to", mirrored=mirrored, scene_no=n)[2])
            for n in (1, 2, 3, 4) for ms in (0, 10_000)
        ]
        assert abs(xs[-1] - xs[0]) > 0.35  # a long sail, not a rock in the middle
        assert (xs[-1] > xs[0]) is (not mirrored)
        assert xs == sorted(xs, reverse=mirrored)  # one way, never back


def test_a_boat_is_left_where_it_has_sailed_to_for_the_scene_after():
    for n in (1, 2, 3):
        boat, scene, setting = _boat("go_to", scene_no=n)
        end = _sail_x(boat, scene, 10_000, setting)
        later, after, still = _boat("stay", scene_no=n + 1)
        assert abs(_sail_x(later, after, 0, still) - end) < 1e-9


def test_a_boat_that_only_floats_stays_in_the_middle():
    boat, scene, setting = _boat("stay")
    assert {_sail_x(boat, scene, ms, setting) for ms in (0, 5_000, 10_000)} == {0.5}


def test_a_boat_at_the_bank_slows_and_stops_by_the_pier():
    boat, scene, setting = _boat("cross", dock=True)
    xs = [_sail_x(boat, scene, ms, setting) for ms in range(0, 10_001, 1_000)]
    assert xs[0] < 0.3 < 0.45 < xs[-1]
    assert xs[7] == xs[10]  # it has stopped by 70% of the scene
    assert (xs[1] - xs[0]) > (xs[7] - xs[6])  # and came in slower and slower


def test_the_pier_plate_is_used_only_for_words_that_reach_the_bank():
    boat = SimpleNamespace(family="boat", name="boat")
    with reading_as("boat"):
        assert _dock_plate(boat, "tới bến rồi! thuyền cập bến để người lên xuống.")
        assert not _dock_plate(boat, "gió thổi, buồm căng lên, thuyền lướt trên mặt hồ.")
    assert not _dock_plate(SimpleNamespace(family="wings", name="bird"), "tới bến rồi")


def test_passengers_without_a_picture_of_their_own_are_the_shared_people():
    from PIL import Image

    sky = Image.new("RGBA", (400, 300), (0, 0, 0, 0))
    _load(sky, (200, 280), 1.0, True, False)
    assert sky.getchannel("A").getbbox() is not None


def test_a_deck_load_is_pasted_on_a_frame_that_is_not_rgba() -> None:
    from PIL import Image

    from sketch2life.infrastructure.story_video.layers.families.vehicle.vessel import on_deck

    for mode in ("RGB", "RGBA"):
        colour = (200, 220, 255, 255) if mode == "RGBA" else (200, 220, 255)
        frame = Image.new(mode, (640, 360), colour)
        before = frame.copy()
        on_deck(frame, (100, 100, 500, 300), people=True, boxes=True, left=True)
        assert frame.mode == mode and frame.tobytes() != before.tobytes()


def test_a_boat_sails_the_way_its_bow_points() -> None:
    from sketch2life.infrastructure.story_video.layers.families import rig_motion
    from sketch2life.infrastructure.story_video.layers.families.vehicle import rig_vessel

    def facing(bow_x: float, stern_x: float) -> str | None:
        points = {"bow": (bow_x, 80.0), "stern": (stern_x, 80.0)}
        rig = object.__new__(rig_vessel.VesselRig)
        rig.at = SimpleNamespace(get=points.get)  # type: ignore[assignment]
        renderer = SimpleNamespace(_subject=None, rig=None, __dict__={})
        renderer.__dict__["_fixed_rig"] = (None, rig)
        return rig_motion.vessel_facing(renderer)  # type: ignore[arg-type]

    assert facing(20.0, 180.0) == "left" and facing(180.0, 20.0) == "right"
    assert facing(100.0, 101.0) is None
