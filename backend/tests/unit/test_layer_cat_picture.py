from PIL import Image, ImageDraw
from test_video_layers_engine import job

from sketch2life.infrastructure.story_video.layers.core.art import (
    SubjectArt,
    outlined_subject_mask,
    photo_subject_mask,
)
from sketch2life.infrastructure.story_video.layers.scene import label_crayon
from sketch2life.infrastructure.story_video.layers.scene import renderer as renderer_module
from sketch2life.infrastructure.story_video.layers.scene.engine import LayersScenePreparation
from sketch2life.infrastructure.story_video.layers.scene.renderer import LayerRenderer


def test_open_thin_strokes_do_not_keep_paper_between_them():
    image = Image.new("RGB", (400, 300), "white")
    draw = ImageDraw.Draw(image)
    draw.ellipse((100, 60, 300, 240), fill="white", outline="black", width=5)
    for y in (120, 135, 150):
        draw.line((55, y, 110, y), fill="black", width=3)
    mask = outlined_subject_mask(image, photo_subject_mask(image))
    assert mask.getpixel((80, 120)) == 255
    assert mask.getpixel((80, 127)) == 0
    assert mask.getpixel((200, 150)) == 255


def test_cat_is_sized_like_dog():
    assets = LayersScenePreparation(size=(1280, 720)).prepare(job(label="con mèo")).layers
    width, height = assets.renderer._subject.size
    assert width <= 1280 * .42 and height <= 720 * .42


def test_unmasked_nose_uses_pink_mark_inside_head(monkeypatch):
    from test_layer_renderer import _event, _scene

    from sketch2life.domain.layer_stage import Stage
    from sketch2life.infrastructure.story_video.layers.core.setting import setting_for

    image = Image.new("RGBA", (400, 250), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.ellipse((30, 20, 170, 160), fill="orange", outline="black", width=4)
    draw.polygon(((95, 92), (110, 92), (102, 105)), fill=(240, 40, 125))
    draw.ellipse((140, 70, 380, 200), fill="orange")
    renderer = LayerRenderer(SubjectArt(image), parts={"đầu": ((.075, .08, .425, .64),)}, facing="left")
    u, v = renderer._face_landmark("mũi")
    assert abs(u * 400 - 102) < 8 and abs(v * 250 - 98) < 8
    lines, pills = [], []
    line, pill = label_crayon.line, LayerRenderer._draw_pill

    def record_line(draw, start, end, width, colour, mark):
        if colour == (214, 100, 0):
            lines.append((start, end))
        return line(draw, start, end, width, colour, mark)

    def record_pill(self, draw, text, shown_text, free, *args):
        pills.append(free)
        return pill(self, draw, text, shown_text, free, *args)

    monkeypatch.setattr(renderer_module, "_TAG_MS", 10**9)  # the tag stays to the last frame
    monkeypatch.setattr(label_crayon, "line", record_line)
    monkeypatch.setattr(LayerRenderer, "_draw_pill", record_pill)
    setting = setting_for(Stage("garden", action="stay"), 1, renderer.size, key="cat")
    renderer.last_frame(_scene(_event("part", label="mũi")), setting)
    left, top, right, bottom = renderer.report.subject_boxes[-1]
    end = lines[-1][1]
    alpha = renderer._subject.getchannel("A").getbbox()
    assert abs(end[0] - (left - alpha[0] + u * renderer._subject.width)) < 2
    assert abs(end[1] - (top - alpha[1] + v * renderer._subject.height)) < 2
    x0, y0, x1, y1 = pills[-1]
    assert x1 <= left or x0 >= right or y1 <= top or y0 >= bottom
