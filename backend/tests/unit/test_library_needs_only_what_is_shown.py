"""The NEEDS list names only pictures a video really lacks: a stand-in held in reserve that no
frame shows, and the town plates of a job story set elsewhere, are not missing pictures."""

from __future__ import annotations

from PIL import Image

from sketch2life.domain.layer_scene import LayerScene
from sketch2life.infrastructure.story_video.layers.core import picture_library
from sketch2life.infrastructure.story_video.layers.core.art import SubjectArt
from sketch2life.infrastructure.story_video.layers.core.backdrop import backdrop_for
from sketch2life.infrastructure.story_video.layers.scene import making
from sketch2life.infrastructure.story_video.layers.scene.renderer import LayerRenderer

SIZE = (320, 180)


def _art() -> SubjectArt:
    image = Image.new("RGBA", (60, 40), (200, 40, 40, 255))
    return SubjectArt(image=image, paper=(255, 255, 255))


def test_a_renderer_never_shown_on_plain_paper_reports_nothing() -> None:
    picture_library.clear_missing()

    LayerRenderer(_art(), size=SIZE, fps=8)
    LayerRenderer(
        _art(), backdrop=backdrop_for("water", SIZE, "key", report=False), size=SIZE, fps=8,
    )

    assert picture_library.missing() == ()


def test_plain_paper_that_a_frame_shows_is_reported_once_shown() -> None:
    picture_library.clear_missing()
    bare = LayerRenderer(_art(), size=SIZE, fps=8)
    placed = LayerRenderer(
        _art(), backdrop=backdrop_for("water", SIZE, "key", report=False), size=SIZE, fps=8,
    )

    next(iter(bare.frames(LayerScene(500, "rest", "none", ()))))
    next(iter(placed.frames(LayerScene(500, "rest", "none", ()))))

    assert picture_library.missing() == ("shared/background.default", "shared/background.water")
    picture_library.clear_missing()


class _Scenery:
    def __init__(self) -> None:
        self.asked: tuple[str, ...] = ()
        self.kept_only: tuple[str, ...] = ()

    def places(self, names: tuple[str, ...]) -> dict[str, bytes]:
        self.asked = names
        return {}

    def kept(self, names: tuple[str, ...]) -> dict[str, bytes]:
        self.kept_only = names
        return {}


class _Preparation:
    def __init__(self) -> None:
        self._scenery = _Scenery()


def test_a_job_story_asks_only_for_the_places_of_the_job() -> None:
    chef = _Preparation()

    making._places(chef, "person", ("kitchen", "village_market"))  # type: ignore[arg-type]

    assert chef._scenery.asked == ("kitchen", "village_market")
    assert {"street", "crossing", "station", "park", "street_sunset", "garden_path"} <= set(
        chef._scenery.kept_only)


def test_a_person_without_a_job_still_asks_for_the_town() -> None:
    child = _Preparation()

    making._places(child, "person")  # type: ignore[arg-type]

    assert child._scenery.asked == ("street", "crossing", "station", "park", "street_sunset")
    assert child._scenery.kept_only == ()


def test_a_doctor_examining_holds_the_arm_out_to_the_patient() -> None:
    from sketch2life.infrastructure.story_video.layers.families.person import auto_person
    from sketch2life.infrastructure.story_video.layers.scene.gestures import PERSON_GESTURE_WORDS

    assert PERSON_GESTURE_WORDS["tim bạn đập"] == "examine"
    assert PERSON_GESTURE_WORDS["hít thật sâu"] == "examine"
    assert PERSON_GESTURE_WORDS["ống nghe"] == "listen"  # its own chest, when it only wears it
    lift, bend = auto_person._POSES["examine"]
    own_lift, own_bend = auto_person._POSES["listen"]
    assert lift > own_lift and bend < own_bend  # reaching out, not folded on its own chest
