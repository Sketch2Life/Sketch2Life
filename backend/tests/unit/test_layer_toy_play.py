from PIL import Image, ImageDraw
from test_video_layers_engine import job

from sketch2life.domain.layer_scene import LayerScene
from sketch2life.domain.layer_stage import SceneWords, Stage
from sketch2life.infrastructure.story_video.layers.core.art import SubjectArt
from sketch2life.infrastructure.story_video.layers.core.painted import PaintedProp, ScenePictures
from sketch2life.infrastructure.story_video.layers.core.setting import setting_for
from sketch2life.infrastructure.story_video.layers.scene import label_crayon
from sketch2life.infrastructure.story_video.layers.scene import renderer as renderer_module
from sketch2life.infrastructure.story_video.layers.scene.engine import (
    LayersScenePreparation,
    setting_of,
)
from sketch2life.infrastructure.story_video.layers.scene.renderer import LayerRenderer


def test_narrated_play_selects_toy_and_teaching_does_not():
    assets = LayersScenePreparation(size=(640, 360)).prepare(job(label="con mèo")).layers
    from dataclasses import replace

    props = (PaintedProp("red ball", "left", "small", Image.new("RGBA", (40, 40), "red")),)
    assets = replace(assets, pictured=ScenePictures(Image.new("RGB", (640, 360), "white"), props))
    play = setting_of(
        assets, [SceneWords(1, "Mèo chơi cùng quả bóng đỏ.", directed=True)], 1, (640, 360)
    )
    assert play.stage.action == "play" and play.stage.goal == "red ball"
    lesson = setting_of(
        assets,
        [SceneWords(1, "Mèo chơi cùng quả bóng đỏ.", part="mũi", directed=True)],
        1,
        (640, 360),
    )
    assert lesson.stage.action != "play"
    quiet = setting_of(assets, [SceneWords(1, "Quả bóng nằm yên.", directed=True)], 1, (640, 360))
    assert quiet.stage.action != "play"


def test_play_moves_toy_on_ground_and_character_approaches():
    prop = PaintedProp("ball", "right", "small", Image.new("RGBA", (40, 40), "red"))
    stage = Stage("meadow", action="play", goal="ball")
    setting = setting_for(
        stage,
        1,
        (640, 360),
        key="play",
        painted=ScenePictures(Image.new("RGB", (640, 360), "white"), (prop,)),
    )
    renderer = LayerRenderer(
        SubjectArt(Image.new("RGBA", (150, 100), "orange")), size=(640, 360), facing="right"
    )
    scene = LayerScene(4000, "travel", "", ())
    renderer._stage(scene, setting)
    first = renderer._play_prop(setting.things[0], scene, 0)
    last = renderer._play_prop(setting.things[0], scene, 3500)
    assert last[0] > first[0] and last[2] != first[2]
    assert 0 <= last[0] - prop.picture.width / 2 < last[0] + prop.picture.width / 2 <= 640
    assert last[1] == first[1] == round(setting.backdrop.ground_y * 360)
    assert renderer._path(scene, 2000)[0] > renderer._path(scene, 0)[0]


def test_nose_pixels_override_inaccurate_part_box(monkeypatch):
    from test_layer_renderer import _event, _scene

    image = Image.new("RGBA", (400, 250), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.ellipse((30, 20, 170, 160), fill="orange")
    draw.polygon(((95, 92), (110, 92), (102, 105)), fill=(240, 40, 125))
    renderer = LayerRenderer(
        SubjectArt(image), parts={"đầu": ((0.075, 0.08, 0.425, 0.64),)}, facing="left"
    )
    lines = []
    line = label_crayon.line

    def record(draw, start, end, width, colour, mark):
        if colour == (214, 100, 0):
            lines.append((start, end))
        return line(draw, start, end, width, colour, mark)

    monkeypatch.setattr(renderer_module, "_TAG_MS", 10**9)  # the tag stays to the last frame
    monkeypatch.setattr(label_crayon, "line", record)
    event = _event("part", label="mũi", boxes=((0.20, 0.18, 0.30, 0.25),))
    setting = setting_for(Stage("garden"), 1, renderer.size, key="cat")
    frame = renderer.last_frame(_scene(event), setting)
    left, top, _, _ = renderer.report.subject_boxes[-1]
    bounds = renderer._subject.getchannel("A").getbbox()
    u, v = renderer._face_landmark("mũi")
    x, y = lines[-1][1]
    assert abs(x - (left - bounds[0] + u * renderer._subject.width)) < 5
    assert abs(y - (top - bounds[1] + v * renderer._subject.height)) < 5
    red, green, blue = frame.getpixel((round(x), round(y)))
    assert red > green + 80 and red > blue + 50


def test_static_ball_is_grounded_without_changing_other_props():
    ball = PaintedProp("ball", "right", "small", Image.new("RGBA", (40, 40), "red"))
    rock = PaintedProp("rock", "left", "small", Image.new("RGBA", (40, 40), "grey"))
    painting = ScenePictures(Image.new("RGB", (640, 360), "white"), (ball, rock))
    setting = setting_for(Stage("meadow"), 1, (640, 360), key="still", painted=painting)
    ball_placed, rock_placed = setting.things
    # A toy stands on the ground in front of the place, as the rock does.
    assert ball_placed.corner[1] + ball_placed.picture.getchannel("A").getbbox()[3] == round(
        360 * (setting.backdrop.ground_y + 0.012)
    )
    assert rock_placed.corner[1] + rock_placed.picture.height == round(
        360 * (setting.backdrop.ground_y + 0.012)
    )


def test_teaching_event_cancels_play_action():
    from test_layer_renderer import _event, _scene

    prop = PaintedProp("ball", "right", "small", Image.new("RGBA", (40, 40), "red"))
    setting = setting_for(
        Stage("meadow", action="play", goal="ball"),
        1,
        (640, 360),
        key="play",
        painted=ScenePictures(Image.new("RGB", (640, 360), "white"), (prop,)),
    )
    renderer = LayerRenderer(SubjectArt(Image.new("RGBA", (150, 100), "orange")), size=(640, 360))
    scene = renderer._stage(_scene(_event("part", label="nose")), setting)
    assert renderer._setting.stage.action == "stay"
    assert renderer._path(scene, 0) == renderer._path(scene, scene.duration_ms)
