from PIL import Image

from sketch2life.application.video_pipeline.caption_plan import Cue
from sketch2life.infrastructure.story_video.typography import story_font
from test_layer_renderer import LEGS, _art, _event, _scene
from sketch2life.infrastructure.story_video.layers.scene.renderer import LayerRenderer


def test_subtitle_image_has_bold_text_and_compact_rounded_backing():
    from sketch2life.infrastructure.story_video.ffmpeg_assembler import _subtitle_image
    records = []
    cue = Cue(0, 1000, "Trên đường, chó Héo dừng lại khi mưa rơi.", "narration")
    image = _subtitle_image(cue, story_font(), 0, records)
    assert [record.kind for record in records] == ["caption"] * len(records) and records
    assert image.mode == "RGBA" and image.width < 900 and image.height < 110
    assert image.getpixel((0, 0))[3] == 0
    assert 135 <= image.getpixel((image.width // 2, 4))[3] <= 145
    assert any(color == (255, 255, 255, 255) for _, color in image.getcolors(image.width * image.height))


def test_leg_badges_and_tag_are_readable_when_room_exists(monkeypatch):
    renderer = LayerRenderer(_art(), size=(1280, 720))
    tags = []
    original = renderer._draw_pill
    def capture(draw, text, shown_text, free, font, box, pad):
        tags.append((font.size, free))
        original(draw, text, shown_text, free, font, box, pad)
    monkeypatch.setattr(renderer, "_draw_pill", capture)
    renderer._leg_badges(Image.new("RGBA", renderer.size),
                         _event("count", label="chân", boxes=LEGS, count=4),
                         2000, (400, 200, 800, 400), (400, 0), ())
    assert renderer.report.number_radius >= 20
    assert tags and tags[0][0] >= 32
    left, top, right, bottom = tags[0][1]
    assert 0 <= left < right <= 1280 and 0 <= top < bottom <= 720 * 0.78
    assert right <= 400 or left >= 800 or bottom <= 200 or top >= 400
