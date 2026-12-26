"""FEAT-118: a story's scenes show what their words tell (gestures, props, places, framing),
also when the part cutter does not answer."""

from __future__ import annotations

import hashlib
import io
from typing import Any

import pytest
from PIL import Image, ImageChops, ImageDraw
from pinned_recipes import load_recipe

from sketch2life.application.video_pipeline.ports import (
    ScenePrepJob,
    SceneRenderJob,
    VideoPipelineError,
)
from sketch2life.application.video_pipeline.video_plan import ScenePlan
from sketch2life.benchmark.part_masks.scoring_set import draw_subject
from sketch2life.domain.layer_scene import Beat
from sketch2life.domain.layer_stage import Proposal, SceneWords, plan_stages, scene_words
from sketch2life.domain.video_direction import checked_direction
from sketch2life.infrastructure.story_video import modal_part_cutter
from sketch2life.infrastructure.story_video.layers.core.painted import PictureStudio
from sketch2life.infrastructure.story_video.layers.core.picture_library import PictureLibrary
from sketch2life.infrastructure.story_video.layers.scene.engine import (
    LayersScenePreparation,
    LayersSceneRenderer,
    setting_of,
)
from sketch2life.infrastructure.story_video.layers.scene.gestures import (
    drops_at,
    gesture_of,
    gesture_spans,
    posed,
)
from sketch2life.infrastructure.story_video.modal_part_reading import PartReading

DOG = draw_subject(load_recipe("dog"), "filled")
SIZE = (320, 180)
ROOM = "A cosy living room with warm walls and a clean wooden floor."


def png(picture: Image.Image) -> bytes:
    out = io.BytesIO()
    picture.save(out, "PNG")
    return out.getvalue()


def plan(index: int, frames: int = 72) -> ScenePlan:
    return ScenePlan(
        index=index, scene_id=f"scene-{index}", start_frame=(index - 1) * frames,
        target_frames=frames, hold_frames=0, seed=1, title="t", visual_prompt="a dog",
        background_prompt="a room", subjects=("e1",), interactions=(), ladders=(), lines=(),
    )


def prep_job(index: int, props: tuple[str, ...] = ()) -> ScenePrepJob:
    data = png(DOG.image)
    return ScenePrepJob(
        scene=plan(index), drawing_sha256=hashlib.sha256(data).hexdigest(),
        subject_labels={"e1": "con chó"}, subject_boxes={"e1": (0, 0, 20, 20)},
        main_entity_id="e1", drawing_png=data,
        direction=checked_direction({
            "background_en": ROOM,
            "props": [{"name_en": name, "side": "right", "size": "medium"} for name in props]}),
    )


class Reader:
    """Answers with a box for every true part of the drawing, as the reading model does."""

    def __init__(self, error: bool = False) -> None:
        self.error = error

    def read(self, crop: bytes) -> PartReading:
        if self.error:
            raise VideoPipelineError("VIDEO_PARTS_READ_FAILED")
        shown = Image.open(io.BytesIO(crop))
        ink = ImageChops.difference(
            DOG.image.convert("RGB"), Image.new("RGB", DOG.image.size, "white")).getbbox()
        scale = shown.width / (ink[2] - ink[0])
        boxes = []
        for part in DOG.parts:
            left, top, right, bottom = part.mask.getbbox()
            boxes.append((part.concept, tuple(
                min(max(value, 0.0), 1.0) for value in (
                    (left - ink[0]) * scale / shown.width, (top - ink[1]) * scale / shown.height,
                    (right - ink[0]) * scale / shown.width, (bottom - ink[1]) * scale / shown.height,
                ))))
        return PartReading("legs", "right", tuple(boxes))


def _shown(made: Any) -> list[list[str]]:
    return [
        [prop.name for prop in scene.layers.pictured.props] if scene.layers.pictured else []
        for scene in made
    ]


class NoCutter:
    def cut(self, *_: Any) -> Any:
        raise VideoPipelineError("VIDEO_PARTS_CUT_FAILED")


class Painter:
    def __init__(self) -> None:
        self.asked = 0

    def paint(self, *_: Any, **__: Any) -> Any:
        self.asked += 1
        raise VideoPipelineError("VIDEO_PICTURE_PAINT_FAILED")

    def __getattr__(self, name: str) -> Any:
        return self.paint


# What a clause tells the body to do.
@pytest.mark.parametrize("text, gesture", [
    ("Cuối cùng Mướp nằm cuộn tròn ngủ ngon trong nhà.", "lie"),
    ("Mướp dỏng đôi tai nhọn lắng nghe,", "listen"),
    ("Mướp kêu meo meo gọi bạn nhỏ đến chơi.", "call"),
    ("rồi dùng bộ râu dài dò đường dưới gầm ghế.", "creep"),
    ("Mướp cúi đầu nhìn xuống, buồn ơi là buồn.", "look_down"),
    ("Mèo Mướp muốn tìm lại cuộn len đỏ của mình.", None),
    ("Mướp đi vào phòng ngủ.", None),
    ("Mướp không ngủ.", None),
    ("Cành khô nằm chắn lối.", None),
    ("Mẹ gọi bạn.", None),
    ("Gió thổi mạnh, Mướp nằm xuống.", "lie"),
    ("Chú mèo Mướp vẫn nằm ngủ.", "lie"),
])
def test_a_clause_tells_its_gesture(text: str, gesture: str | None) -> None:
    assert gesture_of(text) == gesture


def test_a_gesture_lasts_while_its_clause_is_spoken_and_lying_down_stays() -> None:
    beats = (
        Beat("Mướp dỏng đôi tai nhọn lắng nghe,", 0, 2_000),
        Beat("rồi đứng yên.", 2_200, 3_200),
        Beat("Mướp nằm cuộn tròn ngủ ngon.", 3_400, 5_400),
    )

    spans = gesture_spans(beats, 7_000, last_scene=True)

    assert [name for _start, _end, name in spans] == ["listen", "lie"]
    assert spans[0][0] == 0 and spans[0][1] <= 3_400
    assert spans[1][1] > 7_000  # held past the end of the last scene: the video ends asleep
    assert drops_at(spans, 6_500)[0] > 0.7 and drops_at(spans, 2_900) == (0.0, 0.0)
    assert drops_at(spans, 1_000)[1] < 0  # the head is up while it listens


def test_a_clause_that_points_at_a_part_keeps_the_body_still() -> None:
    beats = (Beat("Mèo nằm ngủ, tai nhọn.", 0, 2_000, kind="PART", part="tai"),)

    assert gesture_spans(beats, 4_000) == ()


def test_lying_down_folds_the_legs_and_keeps_the_feet_on_the_ground() -> None:
    layer = Image.new("RGBA", (200, 120), (0, 0, 0, 0))
    layer.paste((200, 120, 40, 255), (20, 20, 180, 70))  # the body
    for left in (30, 60, 130, 160):
        layer.paste((200, 120, 40, 255), (left, 70, left + 10, 120))  # the legs

    lying = posed(layer, 50, 0.78, 0.78, "right")

    before, after = layer.getchannel("A").getbbox(), lying.getchannel("A").getbbox()
    assert lying.width == layer.width
    # The body came down by most of the legs' length, and the feet are where they were, measured
    # from the middle of the layer (the pose keeps its margin equal above and below).
    assert 30 <= (before[3] - before[1]) - (after[3] - after[1]) <= 45
    assert abs((after[3] - lying.height / 2) - (before[3] - layer.height / 2)) <= 2
    assert posed(layer, 50, 0.0, 0.0, "right") is layer


def test_when_the_cutter_fails_the_subject_is_rigged_from_the_read_boxes_and_props_stay() -> None:
    painter = Painter()
    made = LayersScenePreparation(
        reader=Reader(), cutter=NoCutter(), studio=PictureStudio(painter, None, library=_LIBRARY), size=SIZE,
    ).prepare_many([prep_job(1, ("ball",)), prep_job(2, ("chair",))])

    assets = made[0].layers
    # The boxes were used: the subject has parts (whether they pass the rig's own checks depends
    # on the drawing), and the failed cut cost no scene its things.
    assert assets.parts and assets.renderer.report.rig != "NO_PARTS"
    assert _shown(made) == [["ball"], ["chair"]]


_LIBRARY = PictureLibrary()


def test_when_the_parts_cannot_be_read_the_props_are_still_drawn_and_nothing_is_painted() -> None:
    painter = Painter()
    made = LayersScenePreparation(
        reader=Reader(error=True), cutter=NoCutter(), studio=PictureStudio(painter, None, library=_LIBRARY),
        size=SIZE,
    ).prepare_many([prep_job(1, ("ball",)), prep_job(2)])

    assert painter.asked == 0
    assert _shown(made) == [["ball"], []]
    assert made[0].background == "SET"  # drawn by the engine, not painted


def _assets() -> Any:
    made = LayersScenePreparation(
        reader=Reader(), cutter=NoCutter(), studio=PictureStudio(Painter(), None, library=_LIBRARY), size=SIZE,
    ).prepare_many([prep_job(1, ("ball",)), prep_job(2)])
    return made[0].layers


def test_a_sleeping_scene_stays_and_lies_down_instead_of_crossing_the_picture() -> None:
    assets = _assets()
    words = (
        SceneWords(1, "Chó Vàng tìm quả bóng.", proposed=Proposal(action="enter"), directed=True),
        SceneWords(2, "Vàng nằm cuộn tròn ngủ ngon.", proposed=Proposal(action="cross"), directed=True),
    )
    beats = (Beat("Vàng nằm cuộn tròn ngủ ngon.", 200, 2_400),)

    asleep = setting_of(assets, words, 2, SIZE, beats, 3_000)

    assert asleep.stage.action == "stay"
    assert [name for _start, _end, name in asleep.gestures] == ["lie"]


def test_directed_views_are_kept_so_the_subject_keeps_its_size() -> None:
    assets = _assets()
    words = (
        SceneWords(1, "Chó Vàng tìm quả bóng.", proposed=Proposal(view="medium"), directed=True),
        SceneWords(2, "Vàng cúi đầu nhìn xuống.", proposed=Proposal(view="medium"), directed=True),
        SceneWords(3, "Vàng chạy về nhà.", proposed=Proposal(view="medium"), directed=True),
    )

    views = [setting_of(assets, words, n, SIZE, (), 3_000) for n in (1, 2, 3)]

    # One world scale (O4): the writer's view holds, so the subject is not made to jump
    # in size between scenes of the same plate.
    assert {setting.stage.view for setting in views} == {"medium"}
    assert {setting.camera for setting in views} == {1.0}  # medium is the story's own scale

    frames: list[Image.Image] = []
    job = SceneRenderJob(
        scene=plan(2), keyframe_png=b"", scene_count=3, beats=(), age_months=60, layers=assets,
        words=words,
    )
    LayersSceneRenderer(
        encode=lambda pictures, **_: frames.extend(p.copy() for p in pictures) or b"mp4",
    ).render(job)
    subject_rows = [
        ImageChops.difference(frame.convert("RGB"), frames[0].convert("RGB")).getbbox()
        for frame in (frames[len(frames) // 2],)
    ]
    assert subject_rows[0] is not None  # the subject still moves within the scene


def test_views_the_writer_really_chose_are_kept() -> None:
    words = (
        SceneWords(1, "Chó Vàng tìm quả bóng.", proposed=Proposal(view="wide"), directed=True),
        SceneWords(2, "Vàng cúi đầu nhìn xuống.", proposed=Proposal(view="medium"), directed=True),
        SceneWords(3, "Vàng chạy về nhà.", proposed=Proposal(view="wide"), directed=True),
    )

    stages = plan_stages(words, base_place="meadow", family="legs", subject="con chó")

    assert [stage.view for stage in stages] == ["wide", "medium", "wide"]


def test_a_directed_scene_takes_its_place_from_its_approved_background() -> None:
    learning = {"scenes": [
        {"scene_index": 1, "narration": "Chó Vàng tìm quả bóng.",
         "stage": {"move": "enter", "view": "medium", "light": "day"},
         "direction": {"background_en": ROOM, "props": []}},
        {"scene_index": 2, "narration": "Vàng chạy ra ngoài.",
         "stage": {"move": "cross", "view": "medium", "light": "day"},
         "direction": {"background_en": "A green garden with flower beds and a low fence.", "props": []}},
    ]}

    words = scene_words(learning)
    stages = plan_stages(words, base_place="meadow", family="legs", subject="con chó")

    assert [scene.proposed.place for scene in words] == ["room", "garden"]
    # The first scene is set where its background is; a later scene moves only when its words do.
    assert [stage.place for stage in stages] == ["room", "room"]


def test_a_cold_part_cut_is_waited_for() -> None:
    assert modal_part_cutter.TIMEOUT_SECONDS >= 180


def test_a_walker_that_goes_back_turns_round_and_stays_turned_until_it_goes_on() -> None:
    assets = _assets()
    words = (
        SceneWords(1, "Chó Vàng tìm quả bóng.", directed=True),
        SceneWords(2, "Vàng nhìn quanh.", directed=True),
    )
    job = SceneRenderJob(
        scene=plan(2), keyframe_png=b"", scene_count=2, beats=(), age_months=60, layers=assets,
        words=words,
    )
    instance, staged, setting = LayersSceneRenderer()._staged(job)
    instance._setting = setting  # as while the scene is rendered
    assert instance._facing == "right"
    # Forward for a second, back for a second, standing for a second, then forward again.
    path = lambda ms: (  # noqa: E731
        0.3 + 0.2 * ms / 1000 if ms < 1000 else 0.5 - 0.2 * (ms - 1000) / 1000 if ms < 2000
        else 0.3 if ms < 3000 else 0.3 + 0.2 * (ms - 3000) / 1000
    )
    instance._way = lambda _scene, ms: (path(ms), 0.8)
    instance._last_ms = lambda _scene: 5000.0
    instance._headings = {}

    assert [instance._turned(staged, ms) for ms in (500, 1500, 2600, 3600)] == [False, True, True, False]


def _pale_winged() -> tuple[Image.Image, tuple[int, int, int, int], tuple[int, int, int, int]]:
    """A dark-outlined body with one pale pink wing that has no dark edge, and grass below."""

    drawing = Image.new("RGB", (600, 400), "white")
    pen = ImageDraw.Draw(drawing)
    pen.ellipse((240, 80, 330, 330), fill=(250, 250, 250), outline=(70, 40, 20), width=9)
    wing = (322, 110, 520, 260)
    pen.ellipse(wing, fill=(255, 176, 208))
    grass = (0, 372, 600, 392)
    pen.rectangle(grass, fill=(120, 200, 110))
    return drawing, wing, grass


def test_a_pale_part_without_a_dark_edge_stays_on_the_cut_subject() -> None:
    from sketch2life.infrastructure.story_video.layers.core.art import (
        outlined_subject_mask,
        photo_subject_mask,
    )

    drawing, wing, grass = _pale_winged()
    mask = outlined_subject_mask(drawing, photo_subject_mask(drawing))
    inside = (wing[0] + 40, wing[1] + 40, wing[2] - 40, wing[3] - 40)
    kept = mask.crop(inside)
    assert sum(kept.histogram()[128:]) >= 0.95 * kept.width * kept.height
    assert mask.getbbox()[2] >= wing[2] - 6  # the wing's far edge is not cut away
    assert mask.crop(grass).getbbox() is None  # ground that spans the picture stays out
    assert mask.getpixel((560, 60)) == 0  # paper stays out


def test_a_train_whistle_is_told_as_a_call_so_its_funnel_puffs_steam() -> None:
    beats = (Beat("Tu tu!", 0, 900), Beat("Tàu chạy trên đường ray.", 1_000, 2_500))

    spans = gesture_spans(beats, 3_000)

    assert [name for _start, _end, name in spans] == ["call"]
    assert spans[0][0] < 900
