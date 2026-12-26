from PIL import Image, ImageDraw

from sketch2life.infrastructure.story_video.layers.core.stage import draw_effect


def test_dust_does_not_draw_dots_across_the_frame() -> None:
    image = Image.new("RGB", (640, 360), (100, 150, 80))
    original = image.tobytes()

    for time in (0.0, 1.0, 4.0):
        draw_effect(ImageDraw.Draw(image), "dust", time, image.size, 1.0)

    assert image.tobytes() == original
