from PIL import Image, ImageDraw

from sketch2life.domain.layer_scene import LayerScene
from sketch2life.domain.layer_stage import Stage
from sketch2life.infrastructure.story_video.layers.core.art import SubjectArt
from sketch2life.infrastructure.story_video.layers.core.painted import PaintedProp, ScenePictures
from sketch2life.infrastructure.story_video.layers.core.setting import setting_for
from sketch2life.infrastructure.story_video.layers.core.things import prop_picture
from sketch2life.infrastructure.story_video.layers.scene.renderer import LayerRenderer, _water_band


def _beach(size):
    """A painted beach: sand above, blue water in the middle, sand below."""

    wide, tall = size
    image = Image.new('RGB', size, (230, 210, 160))
    ImageDraw.Draw(image).rectangle((0, int(tall * .35), wide, int(tall * .75)), fill=(40, 120, 200))
    return image


def test_boat_drifts_inside_frame():
    image = Image.new('RGBA', (80, 60))
    ImageDraw.Draw(image).rectangle((5, 5, 75, 55), fill='blue')
    renderer = LayerRenderer(SubjectArt(image), size=(320, 180), fps=12,
                             family='boat', facing='right')
    setting = setting_for(Stage('pond', action='stay'), 1, (320, 180), key='test')
    scene = LayerScene(3000, 'sway', 'none', ())
    list(renderer.frames(scene, setting))
    boxes = renderer.report.subject_boxes
    # The boat holds its place in the frame.
    assert abs(boxes[-1][0] - boxes[0][0]) <= 320 * .03
    assert all(box[0] >= 0 and box[2] <= 320 for box in boxes)


def test_seaweed_uses_water_level():
    prop = PaintedProp('seaweed', 'right', 'medium', prop_picture('seaweed', 180))
    setting = setting_for(Stage('beach', action='stay'), 1, (320, 180), key='test',
                          painted=ScenePictures(_beach((320, 180)), props=(prop,)))
    item = setting.things[0]
    top, bottom = _water_band(setting.backdrop)
    foot = (item.corner[1] + item.picture.height) / 180
    assert (top + bottom) / 2 < foot <= bottom  # rooted in the lower water, above the sand
    assert item.picture.height >= 180 * (bottom - top) * .6  # large enough to read
    assert item.corner[0] > 0  # beside the subject, not pushed to the frame edge


def test_sky_props_are_translucent():
    prop = PaintedProp('rainbow', 'right', 'medium', prop_picture('rainbow', 180))
    setting = setting_for(Stage('beach', action='stay'), 1, (320, 180), key='test',
                          painted=ScenePictures(props=(prop,)))
    assert 210 <= setting.things[0].picture.getchannel('A').getextrema()[1] <= 230
