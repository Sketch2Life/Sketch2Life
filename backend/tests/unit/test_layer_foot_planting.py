from test_layer_bend import BLUE, PAPER, RED, animal, where

from sketch2life.domain.layer_scene import LayerScene
from sketch2life.domain.layer_stage import Stage
from sketch2life.infrastructure.story_video.layers.core.art import SubjectArt
from sketch2life.infrastructure.story_video.layers.scene.renderer import LayerRenderer
from sketch2life.infrastructure.story_video.layers.core.setting import setting_for


def test_rigged_walker_plants_each_foot_until_its_next_step():
    drawing = animal()
    size = (640, 360)
    renderer = LayerRenderer(SubjectArt(drawing.image, paper=PAPER), size=size, fps=24,
                             family="legs", masks=drawing.parts, facing="right")
    setting = setting_for(Stage("garden", action="stay"), 2, size, key="dog")
    scene = LayerScene(5000, "travel", "none", ())

    frames = list(renderer.frames(scene, setting, leave=True))

    assert renderer.report.rig == "ok" and len(frames) == 120
    assert renderer._exit is not None and renderer._exit.walk is not None
    walk = renderer._exit.walk
    assert walk.body(1.5) == renderer._exit.target - renderer._exit.x
    for leg, colour in enumerate((RED, BLUE)):
        planted = None
        checked = 0
        for index in range(37):
            seconds = index / 24
            offset, lift = walk.foot(leg, seconds)
            if lift:
                planted = None
                continue
            layer, x, y, _corner = renderer._crossing_pose(
                renderer._exit, renderer._exit.start + seconds * 1000,
            )
            foot = where(layer, colour)
            _, _, _, bottom = foot.getbbox()
            left, _, right, _ = foot.crop((0, bottom - 3, foot.width, bottom)).getbbox()
            point = ((left + right) / 2 + x, bottom + y)
            if planted is not None and offset == planted[0]:
                assert max(abs(a - b) for a, b in zip(point, planted[1], strict=True)) <= 2
                checked += 1
            planted = offset, point
        assert walk.foot(leg, 1.5) == (walk.distance, 0.0)
        assert checked > 8
