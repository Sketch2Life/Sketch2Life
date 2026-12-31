import pytest
from PIL import Image, ImageDraw, ImageStat

from sketch2life.domain.layer_scene import LayerScene
from sketch2life.domain.layer_stage import Stage
from sketch2life.infrastructure.story_video.layers.core.art import SubjectArt
from sketch2life.infrastructure.story_video.layers.core.painted import PaintedProp, ScenePictures
from sketch2life.infrastructure.story_video.layers.core.setting import setting_for
from sketch2life.infrastructure.story_video.layers.core.stage import draw_effect
from sketch2life.infrastructure.story_video.layers.core.things import prop_picture
from sketch2life.infrastructure.story_video.layers.scene.renderer import LayerRenderer, _water_band


@pytest.mark.parametrize('size', [(640, 360), (1280, 720)])
def test_rain_reaches_all_grid_cells(size):
    image = Image.new('RGB', size, 'white')
    draw_effect(ImageDraw.Draw(image), 'rain', 1.7, size, 1)
    for row in range(3):
        for col in range(4):
            cell = image.crop((col * size[0] // 4, row * size[1] // 3,
                               (col + 1) * size[0] // 4, (row + 1) * size[1] // 3))
            assert cell.getextrema()[0][0] < 255


def _beach(size):
    """A painted beach: sand above, blue water in the middle, sand below."""

    wide, tall = size
    image = Image.new('RGB', size, (230, 210, 160))
    ImageDraw.Draw(image).rectangle((0, int(tall * .35), wide, int(tall * .75)), fill=(40, 120, 200))
    return image


def test_a_prop_keeps_its_own_colours_and_has_soft_edges():
    source = prop_picture('flower', 180)
    backdrop = Image.new('RGB', (320, 180), (120, 150, 170))
    prop = PaintedProp('flower', 'right', 'medium', source)
    setting = setting_for(Stage('meadow', action='stay'), 0, (320, 180), key='blend',
                          painted=ScenePictures(background=backdrop, props=(prop,)))
    result = setting.things[0].picture
    raw = source.resize(result.size, Image.Resampling.LANCZOS)
    # Only a hint of the place's colour: more of it makes a pale sticker of the thing.
    shown, drawn = (ImageStat.Stat(image.convert('RGB'), image.getchannel('A')).mean[:3]
                    for image in (result, raw))
    assert all(abs(a - b) < 12 for a, b in zip(shown, drawn, strict=True)), (shown, drawn)
    assert any(result.getchannel('A').histogram()[1:255])


def test_seaweed_box_in_detected_water():
    prop = PaintedProp('seaweed', 'right', 'medium', prop_picture('seaweed', 180))
    setting = setting_for(Stage('beach', action='stay'), 0, (320, 180), key='water',
                          painted=ScenePictures(_beach((320, 180)), props=(prop,)))
    top, bottom = _water_band(setting.backdrop)
    item = setting.things[0]
    assert item.corner[1] >= 180 * top - 1
    assert item.corner[1] + item.picture.height <= 180 * bottom + 1


def test_boat_holds_its_place_between_crossings():
    image = Image.new('RGBA', (80, 60))
    ImageDraw.Draw(image).rectangle((5, 5, 75, 55), fill='blue')
    renderer = LayerRenderer(SubjectArt(image), size=(320, 180), fps=12,
                             family='boat', facing='right')
    setting = setting_for(Stage('pond', action='stay'), 0, (320, 180), key='drift')
    scene, _ = renderer._ready(LayerScene(4000, 'sway', 'none', ()), setting,
                                enter=True, leave=True)
    start = renderer._way(scene, renderer._entry_end)[0]
    end = renderer._way(scene, renderer._exit_start)[0]
    assert abs(end - start) <= .03
    assert abs(renderer._entry.target / 320 - start) < .02
    assert abs(renderer._exit.x / 320 - end) < .02


def test_seaweed_is_never_pasted_over_boat_during_crossings(monkeypatch):
    image = Image.new('RGBA', (80, 60))
    ImageDraw.Draw(image).rectangle((5, 5, 75, 55), fill='blue')
    renderer = LayerRenderer(SubjectArt(image), size=(320, 180), fps=12,
                             family='boat', facing='right')
    prop = PaintedProp('seaweed', 'right', 'medium', prop_picture('seaweed', 180))
    setting = setting_for(Stage('beach', action='stay'), 0, (320, 180), key='water',
                          painted=ScenePictures(_beach((320, 180)), props=(prop,)))
    item = setting.things[0]
    pasted = []
    original = Image.Image.paste
    def record(self, image, box=None, mask=None):
        if image is item.picture:
            pasted.append(box)
        return original(self, image, box, mask)
    monkeypatch.setattr(Image.Image, 'paste', record)
    frames = list(renderer.frames(LayerScene(4000, 'sway', 'none', ()), setting,
                                  enter=True, leave=True))
    assert len(frames) == len(renderer.report.subject_boxes)
    # The actual visible subject boxes are recorded for every frame; when the prop
    # is pasted, its full rectangle must be clear of that frame's subject.
    scene, count = renderer._ready(LayerScene(4000, 'sway', 'none', ()), setting,
                                    enter=True, leave=True)
    for frame in range(count):
        pasted.clear()
        ms = frame * 1000 / renderer.fps
        renderer._frame(scene, ms, 1.0)
        if pasted:
            x, y = pasted[0]
            box = renderer.report.subject_boxes[-1]
            assert (x + item.picture.width <= box[0] or x >= box[2]
                    or y + item.picture.height <= box[1] or y >= box[3])


def test_ground_prop_has_dark_contact_mark():
    image = Image.new('RGBA', (80, 60))
    ImageDraw.Draw(image).rectangle((5, 5, 75, 55), fill='blue')
    backdrop = Image.new('RGB', (320, 180), (180, 190, 180))
    prop = PaintedProp('flower', 'right', 'medium', prop_picture('flower', 180))
    stage = Stage('garden', action='stay')
    with_prop = setting_for(stage, 0, (320, 180), key='shadow',
                            painted=ScenePictures(background=backdrop, props=(prop,)))
    without = setting_for(stage, 0, (320, 180), key='shadow',
                          painted=ScenePictures(background=backdrop))
    renderer = LayerRenderer(SubjectArt(image), size=(320, 180), fps=12, family='boat')
    scene = LayerScene(3000, 'sway', 'none', ())
    result = renderer.still(scene, 1000, with_prop)
    plain = renderer.still(scene, 1000, without)
    item = with_prop.things[0]
    y = item.corner[1] + item.picture.height + 2
    x = item.corner[0] + item.picture.width // 2
    assert sum(result.getpixel((x, y))) < sum(plain.getpixel((x, y)))


def test_two_scene_boat_crossing_keeps_the_boat_steady():
    image = Image.new('RGBA', (80, 60))
    ImageDraw.Draw(image).rectangle((5, 5, 75, 55), fill='blue')
    scene = LayerScene(3000, 'sway', 'none', ())
    for index, place in enumerate(('pond', 'beach')):
        renderer = LayerRenderer(SubjectArt(image), size=(320, 180), fps=12,
                                 family='boat', facing='right')
        setting = setting_for(Stage(place, action='stay'), index, (320, 180), key='sequence')
        frames = list(renderer.frames(scene, setting, enter=index == 1, leave=index == 0))
        boxes = renderer.report.subject_boxes
        assert len(frames) == len(boxes)
        centres = [(box[0] + box[2]) / 2 for box in boxes]
        start = round(renderer._entry_end * renderer.fps / 1000)
        end = (round(renderer._exit_start * renderer.fps / 1000)
               if renderer._exit_start is not None else len(frames) - 1)
        assert abs(centres[end] - centres[start]) <= .03 * 320
        first = max(0, start - 1)
        last = min(len(centres) - 1, end + 1)
        assert max(abs(centres[i + 1] - centres[i])
                   for i in range(first, last)) <= .04 * 320


def test_drawn_beach_seaweed_is_sized_to_water_band():
    prop = PaintedProp('seaweed', 'right', 'medium', prop_picture('seaweed', 300))
    setting = setting_for(Stage('beach', action='stay'), 0, (640, 360), key='proof',
                          painted=ScenePictures(_beach((640, 360)), props=(prop,)))
    top, bottom = _water_band(setting.backdrop)
    item = setting.things[0]
    assert .60 * (bottom - top) * 360 <= item.picture.height <= .95 * (bottom - top) * 360
    assert item.corner[1] >= top * 360 - 1
    assert item.corner[1] + item.picture.height <= bottom * 360 + 1


def test_raindrops_prop_names_are_recognised_but_rainbow_is_not():
    from sketch2life.infrastructure.story_video.layers.scene.engine import _is_raindrops

    assert _is_raindrops("raindrops")
    assert _is_raindrops("Blue raindrops")
    assert _is_raindrops("giọt mưa")
    assert not _is_raindrops("rainbow")
    assert not _is_raindrops("seaweed")
