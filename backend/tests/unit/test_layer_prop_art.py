"""A kept crayon picture replaces the drawn prop, and the drawn one stays when there is none."""

from PIL import Image

from sketch2life.infrastructure.story_video.layers.core import things


def test_a_kept_picture_is_used_and_stands_on_the_bottom_edge(tmp_path, monkeypatch):
    art = Image.new("RGBA", (200, 200), (0, 0, 0, 0))
    art.paste((10, 200, 10, 255), (50, 50, 150, 100))
    art.save(tmp_path / "ball.png")
    monkeypatch.setattr(things, "PROP_ART", tmp_path)
    things._prop.cache_clear()
    picture = things.prop_picture("ball", 40)
    things._prop.cache_clear()
    left, top, right, bottom = picture.getchannel("A").getbbox()
    assert picture.height == 40 and bottom == 40 and right - left == picture.width
    assert picture.getpixel((picture.width // 2, 39))[:3] == (10, 200, 10)


def test_without_a_kept_picture_the_prop_is_drawn(tmp_path, monkeypatch):
    monkeypatch.setattr(things, "PROP_ART", tmp_path)
    things._prop.cache_clear()
    picture = things.prop_picture("ball", 40)
    things._prop.cache_clear()
    assert picture.getchannel("A").getbbox() is not None
