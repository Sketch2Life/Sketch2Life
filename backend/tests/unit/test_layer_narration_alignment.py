from dataclasses import replace
from io import BytesIO

import pytest
from PIL import Image, ImageDraw, ImageOps
from test_layer_boat_on_water import SIZE, plate
from test_layer_renderer import _art, _scene
from test_video_layers_engine import job, png

from sketch2life.application.video_pipeline.ports import VideoPipelineError
from sketch2life.domain.layer_scene import Event
from sketch2life.domain.layer_stage import Proposal, SceneWords, Stage
from sketch2life.infrastructure.story_video.layers.core.painted import ScenePictures
from sketch2life.infrastructure.story_video.layers.core.setting import setting_for
from sketch2life.infrastructure.story_video.layers.scene.engine import (
    LayersScenePreparation,
    setting_of,
)
from sketch2life.infrastructure.story_video.layers.scene.renderer import LayerRenderer
from sketch2life.infrastructure.story_video.saved_pictures import SavedDrawingDesigner


@pytest.mark.parametrize("place", ["pond", "water"])
def test_swimmer_fits_the_painted_water_band(place):
    setting = setting_for(
        Stage(place, view="close", action="cross"), 1, SIZE, key="fish",
        painted=ScenePictures(plate()), aquatic=True,
    )
    fish = LayerRenderer(_art(), size=SIZE, family="swim", fps=8)
    list(fish.frames(_scene(duration=1000, motion="float"), setting))
    top, bottom = fish._water_bounds
    assert all(top * SIZE[1] - 1 <= box[1] <= box[3] <= bottom * SIZE[1] + 1
               for box in fish.report.subject_boxes)


def test_painted_stream_banks_keep_the_swimmer_inside_the_water():
    stream = plate()
    draw = ImageDraw.Draw(stream)
    for left, right in ((0, 90), (230, 319)):
        draw.rectangle((left, 70, right, 125), fill=(170, 190, 112))
    setting = setting_for(
        Stage("pond", view="wide", action="stay"), 1, SIZE, key="stream",
        painted=ScenePictures(stream, place="stream"), aquatic=True,
    )
    fish = LayerRenderer(_art(), size=SIZE, family="swim", fps=8)
    list(fish.frames(_scene(duration=1000, motion="float"), setting))
    assert all(87 <= box[0] < box[2] <= 234 for box in fish.report.subject_boxes)


def test_aquatic_dry_painting_leaves_plain_paper_not_drawn_water():
    dry = ScenePictures(Image.new("RGB", SIZE, (170, 190, 112)))
    setting = setting_for(Stage("pond"), 1, SIZE, key="pond", painted=dry, aquatic=True)
    assert not setting.painted
    assert len(setting.backdrop.layers) == 1  # nothing is drawn in code


def test_airport_scene_keeps_the_scripted_beach_plate_but_stays_at_the_airport():
    assets = LayersScenePreparation(size=SIZE).prepare(job("airplane")).layers
    beach = ScenePictures(plate(), place="beach")
    words = (SceneWords(1, "Sân bay rộng ở phía dưới.", proposed=Proposal(place="beach")),)
    setting = setting_of(replace(assets, pictured=beach), words, 1, SIZE)
    # The scene's scripted picture wins over the place its words suggest (engine._scenery_for):
    # the stage still reads "airport" while the scripted plate is the one painted.
    assert setting.stage.place == setting.backdrop.place == "airport"
    assert setting.painted
    list(assets.renderer.frames(_scene(duration=500, motion="float"), setting))
    assert assets.renderer._altitude(_scene(duration=500, motion="float"), 450) == 1
    assert assets.renderer._shadow_patch is None


def test_airplane_follows_narrated_places_instead_of_background_suggestions():
    assets = LayersScenePreparation(size=SIZE).prepare(job("airplane")).layers
    town = ScenePictures(plate(), place="village_road")
    assets = replace(assets, pictured=town)
    words = (
        SceneWords(1, "Máy bay đang đậu ở sân bay."),
        SceneWords(2, "Máy bay lăn bánh."),
        SceneWords(3, "Máy bay vút lên giữa mây."),
        SceneWords(4, "Máy bay chở người.", proposed=Proposal(place="road"), directed=True),
        SceneWords(5, "Máy bay bay qua thị trấn."),
    )
    settings = [setting_of(assets, words, word.index, SIZE) for word in words]
    assert [s.backdrop.place for s in settings] == ["airport", "airport", "airport", "sky", "sky"]
    assert settings[2].stage.action == "rise"
    landing = setting_of(assets, (*words, SceneWords(6, "Máy bay hạ cánh.")), 6, SIZE)
    assert landing.stage.action == "descend"
    scene = _scene(duration=2_000, motion="float")
    assert list(assets.renderer.frames(scene, landing))
    first, last = assets.renderer.report.subject_boxes[0], assets.renderer.report.subject_boxes[-1]
    assert last[3] > first[3]
    assert abs(last[3] - round(landing.backdrop.ground_y * SIZE[1])) <= 1
    assets.renderer.still(_scene(duration=1000, motion="float"), 500, settings[1])
    assert assets.renderer._on_ground


@pytest.mark.parametrize(("label", "place"), [("fish", "water"), ("boat", "open_water")])
def test_aquatic_subjects_get_room_in_narrated_ponds_and_streams(label, place):
    assets = LayersScenePreparation(size=SIZE).prepare(job(label)).layers
    words = (
        SceneWords(1, "Ở trong ao nhỏ.", proposed=Proposal(view="medium")),
        SceneWords(2, "Đi theo con suối.", proposed=Proposal(view="medium")),
    )
    for word, picture in zip(words, ("garden_pond", "stream"), strict=True):
        pictured = ScenePictures(plate(), place=picture)
        setting = setting_of(replace(assets, pictured=pictured), words, word.index, SIZE)
        assert setting.backdrop.place == place
        assets.renderer.still(_scene(duration=1000, motion=assets.motion), 500, setting)
        left, top, right, bottom = assets.renderer.report.subject_boxes[-1]
        assert right - left >= .9 * assets.renderer.subject_size[0]
        assert bottom <= SIZE[1]
        if label == "fish":
            water_top, water_bottom = assets.renderer._water_bounds
            assert water_top * SIZE[1] - 1 <= top < bottom <= water_bottom * SIZE[1] + 1


def test_train_has_tracks_and_no_road_obstacle():
    assets = LayersScenePreparation(size=SIZE).prepare(job("train")).layers
    words = (SceneWords(1, "Cành khô nằm cạnh con đường. Tàu hỏa chạy trên đường ray."),)
    setting = setting_of(assets, words, 1, SIZE)
    assert setting.stage.place == "meadow"
    assert all(prop.name != "dry_branch" for prop in setting.things)
    assert not assets.renderer.lamps
    assert next(assets.renderer.frames(_scene(duration=500, motion="travel"), setting))


def test_water_leaves_and_rain_follow_the_words():
    assets = LayersScenePreparation(size=SIZE).prepare(job("boat")).layers
    words = (
        SceneWords(1, "Mưa rơi. Lá nổi trên mặt nước ao."),
        SceneWords(2, "Thuyền đi tiếp."),
        SceneWords(3, "Trời quang rồi!"),
    )
    first, second, last = [setting_of(assets, words, index, SIZE) for index in range(1, 4)]
    assert first.rain and second.rain and not last.rain
    leaf, = first.things
    assert leaf.name == "fallen_leaves" and leaf.anchored
    assert leaf.corner[1] < first.backdrop.ground_y * SIZE[1]


def test_named_gate_and_pupils_are_drawn_without_painted_props():
    assets = LayersScenePreparation(size=SIZE).prepare(job("girl")).layers
    words = (SceneWords(1, "Bạn nhỏ đứng bên cổng trường. Học sinh đứng chờ."),)
    setting = setting_of(assets, words, 1, SIZE)
    assert {thing.name for thing in setting.things} == {"gate", "pupils"}
    assert all(thing.picture.getchannel("A").getbbox() for thing in setting.things)


def test_scripted_place_wins_over_the_place_the_words_suggest():
    assets = LayersScenePreparation(size=SIZE).prepare(job("girl")).layers
    assert assets.family == "person"
    words = (
        SceneWords(1, "Buổi chiều, bạn nhỏ đứng trong vườn."),
        SceneWords(2, "Bạn nhỏ vẫy tay.",
                   proposed=Proposal(place="room", light="day"), directed=True),
    )
    garden = Image.new("RGB", SIZE, (158, 191, 147))
    wrong = ScenePictures(plate(), place="classroom", day_places={"garden": (garden, "library")})
    setting = setting_of(replace(assets, pictured=wrong), words, 2, SIZE)
    assert (setting.stage.place, setting.stage.light) == ("garden", "evening")
    # The scripted "classroom" picture wins over the garden the words suggest; no classroom
    # picture exists for this subject, so nothing is painted (plain paper, reported as missing).
    assert not setting.painted
    assert setting.backdrop.at(0).tobytes() != plate().tobytes()


def test_missing_part_does_not_draw_a_number_or_label():
    renderer = LayerRenderer(_art(), size=SIZE, fps=8)
    event = Event("count", 0, 900, label="bánh", count=2)
    scene = replace(_scene(duration=1000), events=(event,))
    list(renderer.frames(scene))
    assert not renderer.report.numbers_shown
    assert not renderer.report.label_spots


class EchoDesigner:
    def __init__(self, faithful):
        self.faithful = faithful
        self.calls = 0

    def sheets(self, cut_png, *, kind, accept, skip=frozenset()):
        self.calls += 1
        with Image.open(BytesIO(cut_png)) as opened:
            clean = ImageOps.expand(opened, border=25, fill="white")
        if not self.faithful:
            clean = Image.new("RGB", clean.size, "white")
        result = png(clean)
        return {"model": result} if accept("model", result) else {}


@pytest.mark.parametrize("label", ["airplane", "boat", "fish", "chicken", "train"])
def test_side_redraw_is_checked_and_works_from_saved_pictures(label, tmp_path):
    drawing = Image.new("RGB", (300, 200), "white")
    ImageDraw.Draw(drawing).polygon(
        [(70, 105), (135, 67), (172, 94), (227, 85), (220, 117), (107, 135)], fill="blue",
    )
    request = job(label, drawing)
    rejecting = EchoDesigner(False)
    with pytest.raises(VideoPipelineError, match="VIDEO_DRAWING_SHEET_UNAVAILABLE"):
        LayersScenePreparation(size=SIZE, designer=rejecting).prepare(request)
    assert rejecting.calls >= 1
    accepting = EchoDesigner(True)
    saved = SavedDrawingDesigner(tmp_path, accepting)
    redrawn = LayersScenePreparation(size=SIZE, designer=saved).prepare(request).layers
    assert accepting.calls == 1 and redrawn.design is not None
    cached = LayersScenePreparation(
        size=SIZE, designer=SavedDrawingDesigner(tmp_path),
    ).prepare(request).layers
    assert cached.design is not None
    assert cached.art.image.tobytes() == redrawn.art.image.tobytes()
