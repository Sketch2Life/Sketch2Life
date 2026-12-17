"""The approved prop codes are drawn by the engine itself: each one can be told for what it is,
none depends on the painter, and each stands, lies or hangs where such a thing belongs."""

from __future__ import annotations

import io
from dataclasses import replace

import pytest
from PIL import Image
from test_video_layers_engine import Cutter, Reader, job, prepared

from sketch2life.application.video_pipeline.ports import PictureRequest
from sketch2life.domain.layer_stage import Proposal, SceneWords
from sketch2life.infrastructure.story_video.layers.core.painted import (
    PaintedProp,
    PictureStudio,
    ScenePictures,
)
from sketch2life.infrastructure.story_video.layers.core.things import (
    PROP_CODES,
    prop_code,
    prop_picture,
)
from sketch2life.infrastructure.story_video.layers.scene.engine import (
    LayersScenePreparation,
    setting_of,
)

SIZE = (1280, 720)
APPROVED = (
    "flower", "flower_bush", "puddle", "dry_branch", "white_pebble", "perch_branch", "seaweed",
    "fallen_leaves", "rainbow", "cloud", "raindrops", "market_stall", "ball",
    "yarn_ball", "chair", "fence", "vegetables",
)
# The approved walker4 story: narration, move, declared prop codes.
STORY = (
    ("Chú chó Na muốn đi tìm một điều bất ngờ. Nắng sớm trải khắp khu vườn nhỏ.", "enter", ()),
    ("Na dừng bên vũng nước lớn trong vườn. Lối đi của Na ngập nước. Bờ cỏ bên kia vẫn còn khô "
     "ráo.", "stay", ("puddle",)),
    ("Na đi theo lối mòn bên vườn. Na, chú chó nhỏ, đặt chân thật nhẹ. Lối này dẫn tới bãi cỏ.",
     "cross", ()),
    ("Na đi tới bãi cỏ xanh mát. Hoa vàng nở trên bãi cỏ rộng. Bông hoa đợi Na ở ngay phía "
     "trước.", "go_to", ("flower",)),
    ("Na đã đến bên bông hoa vàng. Cánh hoa rung nhẹ bên chú chó nhỏ. Na vui lắm vì đã tìm được "
     "hoa.", "stay", ("flower",)),
)


def _words() -> tuple[SceneWords, ...]:
    return tuple(
        SceneWords(index, narration, proposed=Proposal(action=action), directed=True)
        for index, (narration, action, _props) in enumerate(STORY, start=1)
    )


def _direction(codes) -> dict:
    return {"background_en": "A sunny garden.", "props": [
        {"name_en": code, "side": "right", "size": "medium"} for code in codes
    ]}


def _colours(picture: Image.Image) -> list[tuple[int, int, int]]:
    """The colours of the drawn pixels, reduced to a small picture."""

    small = picture.convert("RGBA").resize((48, 48), Image.Resampling.BOX)
    return [(r, g, b) for r, g, b, a in small.getdata() if a > 200]


def _share(picture: Image.Image, test) -> float:
    colours = _colours(picture)
    return sum(1 for colour in colours if test(*colour)) / max(1, len(colours))


class _Painter:
    """Paints backgrounds; every prop it is asked for is counted and comes back as blank paper."""

    def __init__(self) -> None:
        self.props: list[str] = []

    def paint(self, requests: list[PictureRequest]) -> list[bytes]:
        made = []
        for request in requests:
            if request.kind == "prop":
                self.props.append(request.text)
                picture = Image.new("RGB", (256, 256), "white")
            else:
                picture = Image.new("RGB", (256, 144), (150, 200, 110))
            buffer = io.BytesIO()
            picture.save(buffer, "PNG")
            made.append(buffer.getvalue())
        return made

    def paint_ahead(self, requests: list[PictureRequest]) -> None:
        self.props.extend(request.text for request in requests if request.kind == "prop")


class _Checker:
    def check_picture(self, png: bytes, kind: str, asked: str) -> tuple[str, ...]:
        return ()


def test_the_engine_knows_exactly_the_approved_codes() -> None:
    assert tuple(PROP_CODES) == APPROVED
    assert [prop_code(code) for code in APPROVED] == list(APPROVED)
    assert prop_code("White Pebble") == "white_pebble"
    assert prop_code("a big red barn") is None
    assert prop_code("yellow flower") is None  # the studio maps a free name to a code first


@pytest.mark.parametrize("code", APPROVED)
def test_every_approved_code_is_drawn_as_one_clear_thing(code) -> None:
    picture = prop_picture(code, 240)

    assert picture.mode == "RGBA" and picture.height == 240
    covered = sum(picture.getchannel("A").histogram()[201:])
    minimum = 0.035 if code == "raindrops" else 0.12  # rain is a set of narrow strokes
    assert covered > minimum * picture.width * picture.height
    assert picture.getpixel((0, 0))[3] == 0  # on a clear ground, not a card


def test_the_puddle_is_blue_water_and_not_many_colours() -> None:
    picture = prop_picture("puddle", 240)

    assert picture.width > 2 * picture.height  # it lies flat
    assert _share(picture, lambda r, g, b: b > r + 25 and b >= g) > 0.85


def test_the_rainbow_has_its_bands_from_red_to_violet() -> None:
    picture = prop_picture("rainbow", 240)

    assert _share(picture, lambda r, g, b: r > 180 and g < 130 and b < 130) > 0.04  # red
    assert _share(picture, lambda r, g, b: r > 200 and g > 170 and b < 130) > 0.04  # yellow
    assert _share(picture, lambda r, g, b: g > r + 30 and g > b + 30) > 0.04  # green
    assert _share(picture, lambda r, g, b: b > r + 30 and b > g) > 0.04  # blue


@pytest.mark.parametrize(("code", "test", "least"), [
    ("flower", lambda r, g, b: r > 200 and g > 150 and b < 140, 0.3),  # yellow petals
    ("flower_bush", lambda r, g, b: g > r + 15 and g > b + 15, 0.5),  # green leaves
    ("dry_branch", lambda r, g, b: r > g > b and r - b > 40, 0.8),  # brown wood, no leaves
    ("white_pebble", lambda r, g, b: min(r, g, b) > 190 and max(r, g, b) - min(r, g, b) < 30, 0.6),
    ("perch_branch", lambda r, g, b: g > r + 15 and g > b + 15, 0.15),  # leaves on it
    ("seaweed", lambda r, g, b: g > r + 20 and g > b + 20, 0.85),
    ("fallen_leaves", lambda r, g, b: r > b + 50 and r >= g - 10, 0.8),  # autumn colours
    ("cloud", lambda r, g, b: min(r, g, b) > 170 and max(r, g, b) - min(r, g, b) < 40, 0.8),
    ("raindrops", lambda r, g, b: b > r + 25 and b >= g, 0.85),
    ("market_stall", lambda r, g, b: r > 180 and g < 130 and b < 130, 0.08),  # a striped awning
    ("ball", lambda r, g, b: r > 180 and g < 140 and b < 140, 0.6),
])
def test_a_code_has_the_colours_of_the_thing_it_names(code, test, least) -> None:
    assert _share(prop_picture(code, 240), test) > least


def test_an_approved_code_is_never_sent_to_the_painter_and_is_always_there() -> None:
    painter = _Painter()
    studio = PictureStudio(painter, _Checker())
    direction = _direction(APPROVED[:3])

    studio.ahead("d" * 64, direction, "day")
    scene = studio.scene("d" * 64, direction, "day")

    assert painter.props == []
    assert [prop.name for prop in scene.props] == list(APPROVED[:3])


def test_a_free_prop_name_is_read_as_an_approved_code_and_never_painted() -> None:
    painter = _Painter()
    direction = {"background_en": "A sunny garden.", "props": [
        {"name_en": "wooden gate", "side": "left", "size": "medium"},
        {"name_en": "puddle", "side": "right", "size": "medium"},
    ]}

    scene = PictureStudio(painter, _Checker()).scene("d" * 64, direction, "day")

    assert painter.props == []
    assert [prop.name for prop in scene.props] == ["flower", "puddle"]  # a gate is no approved prop


def _settings(painter: _Painter | None = None):
    preparation = LayersScenePreparation(
        reader=Reader(), cutter=Cutter(), studio=PictureStudio(painter or _Painter(), _Checker()),
    )
    scenes = preparation.prepare_many([
        replace(job(), direction=_direction(codes)) for _narration, _action, codes in STORY
    ])
    return [
        setting_of(scene.layers, _words(), index, SIZE)
        for index, scene in enumerate(scenes, start=1)
    ]


def test_the_declared_flower_is_absent_before_its_scenes_and_large_ahead_of_the_subject_in_them(
) -> None:
    settings = _settings()

    for setting in settings[:3]:
        assert "flower" not in [thing.name for thing in setting.things]
    for setting in settings[3:]:
        flower = next(thing for thing in setting.things if thing.name == "flower")
        assert flower.picture.height >= 0.3 * SIZE[1]
        ahead = flower.corner[0] + flower.picture.width / 2 > SIZE[0] / 2
        assert ahead != setting.mirrored
        yellow = _share(flower.picture, lambda r, g, b: r > 200 and g > 150 and b < 140)
        assert yellow > 0.3


def test_the_flower_of_the_scene_that_reaches_it_stands_close_beside_the_subject() -> None:
    setting = _settings()[4]

    flower = next(thing for thing in setting.things if thing.name == "flower")
    middle = (flower.corner[0] + flower.picture.width / 2) / SIZE[0]
    assert abs(middle - 0.5) <= 0.26  # near the middle, where the subject stands


def test_the_puddle_lies_flat_on_the_ground_of_its_scene_only() -> None:
    settings = _settings()

    assert ["puddle" in [thing.name for thing in setting.things] for setting in settings] == [
        False, True, False, False, False,
    ]
    puddle = next(thing for thing in settings[1].things if thing.name == "puddle")
    ground = settings[1].backdrop.ground_y * SIZE[1]
    assert puddle.picture.width > 2 * puddle.picture.height
    assert puddle.corner[1] < ground < puddle.corner[1] + puddle.picture.height + 0.02 * SIZE[1]
    assert puddle.picture.height <= 0.14 * SIZE[1]


@pytest.mark.parametrize("code", ["rainbow", "cloud", "raindrops"])
def test_a_thing_of_the_sky_hangs_above_the_subject(code) -> None:
    picture = prop_picture(code, 240)
    assets = replace(
        prepared(Reader(), Cutter()).layers, pictured=ScenePictures(
            Image.new("RGB", SIZE, (150, 200, 110)),
            (PaintedProp(code, "right", "medium", picture),),
        ),
    )
    # Raindrops are kept only when the words say it rains.
    spoken = "Na đứng dưới mưa." if code == "raindrops" else "Na đứng yên."
    words = (SceneWords(1, spoken, proposed=Proposal(action="stay"), directed=True),)

    setting = setting_of(assets, words, 1, SIZE)

    thing = next(item for item in setting.things if item.name == code)
    assert thing.corner[1] + thing.picture.height <= 0.5 * SIZE[1]


@pytest.mark.parametrize("effect", ["clouds", "rain"])
def test_sky_props_cover_effect_clouds_and_cloud_props(monkeypatch, effect) -> None:
    from sketch2life.domain.layer_scene import LayerScene
    from sketch2life.domain.layer_stage import Stage
    from sketch2life.infrastructure.story_video.layers.core.setting import Placed, setting_for
    from sketch2life.infrastructure.story_video.layers.scene import renderer as renderer_module

    assets = prepared(Reader(), Cutter()).layers
    setting = setting_for(Stage("beach", action="stay"), 2, SIZE, key="sky")
    rainbow = prop_picture("rainbow", 240)
    # Put a cloud after the rainbow in the input to check ordering independently of input order.
    cloud = Image.new("RGBA", rainbow.size, (255, 255, 255, 255))
    setting.things = (Placed("rainbow", rainbow, (100, 20), True),
                      Placed("cloud", cloud, (100, 20), True))
    monkeypatch.setattr(renderer_module, "draw_effect", lambda draw, *args: draw.rectangle(
        (0, 0, SIZE[0], SIZE[1]), fill=(255, 255, 255)))
    renderer = assets.renderer
    scene, _ = renderer._ready(LayerScene(3000, "rest", effect, ()), setting)
    frame = renderer._frame(scene, 0, 1)
    x, y = rainbow.width // 2, 20
    expected = rainbow.getpixel((x, y))
    assert expected[3] == 255 and max(expected[:3]) - min(expected[:3]) > 30
    assert frame.getpixel((100 + x, 20 + y))[:3] == expected[:3]


@pytest.mark.parametrize("code", ["white_pebble", "fallen_leaves", "dry_branch", "ball"])
def test_a_small_thing_of_the_ground_stays_small_and_on_the_ground(code) -> None:
    assets = replace(
        prepared(Reader(), Cutter()).layers, pictured=ScenePictures(
            Image.new("RGB", SIZE, (150, 200, 110)),
            (PaintedProp(code, "right", "medium", prop_picture(code, 240)),),
        ),
    )
    words = (SceneWords(1, "Na đứng yên.", proposed=Proposal(action="stay"), directed=True),)

    setting = setting_of(assets, words, 1, SIZE)

    thing = next(item for item in setting.things if item.name == code)
    ground = setting.backdrop.ground_y * SIZE[1]
    assert thing.picture.height <= 0.16 * SIZE[1]
    assert abs(thing.corner[1] + thing.picture.height - ground) <= 0.06 * SIZE[1]

@pytest.mark.parametrize("facing", ["left", "right"])
@pytest.mark.parametrize("code", ["puddle", "fallen_leaves", "dry_branch"])
@pytest.mark.parametrize("action", ["stay", "cross"])
def test_obstacle_lies_ahead_and_is_body_length(code, action, facing) -> None:
    assets = prepared(Reader(), Cutter()).layers
    assets = replace(assets, facing=facing, pictured=ScenePictures(
        Image.new("RGB", SIZE, (150, 200, 110)),
        (PaintedProp(code, "right", "medium", prop_picture(code, 240)),),
    ))
    words = (SceneWords(1, "Na walks.", proposed=Proposal(action=action), directed=True),)
    setting = setting_of(assets, words, 1, SIZE)
    obstacle = setting.things[0]
    centre = obstacle.corner[0] + obstacle.picture.width / 2
    if action == "stay":
        assert (centre > SIZE[0] / 2) == (facing == "right")
    else:
        assert 0.3 * SIZE[0] < centre < 0.7 * SIZE[0]
    bounds = obstacle.picture.getchannel("A").getbbox()
    assert bounds is not None
    assert bounds[2] - bounds[0] >= assets.renderer._subject.width * setting.subject_size - 1
    if code == "puddle":
        assert obstacle.picture.height >= 0.13 * SIZE[1] - 1
    if action == "cross":
        from sketch2life.domain.layer_scene import LayerScene

        renderer = assets.renderer
        scene, _ = renderer._ready(LayerScene(3000, "rest", "none", ()), setting)
        samples = [(renderer._way(scene, ms)[0] * SIZE[0], setting.shift(ms / 3000))
                   for ms in (frame * 1000 / 24 for frame in range(73))]
        for _, shift in samples:
            assert obstacle.corner[0] + shift >= 0
            assert obstacle.corner[0] + shift + obstacle.picture.width <= SIZE[0]
        relative = [x - shift for x, shift in samples]
        assert min(relative) < obstacle.corner[0]
        assert max(relative) > obstacle.corner[0] + obstacle.picture.width


@pytest.mark.parametrize("facing", ["left", "right"])
def test_seaweed_is_between_swimmer_and_goal(facing) -> None:
    assets = prepared(Reader("swim"), Cutter()).layers
    assets = replace(assets, family="swim", facing=facing, pictured=ScenePictures(
        Image.new("RGB", SIZE, (150, 200, 110)),
        tuple(PaintedProp(code, "right", "medium", prop_picture(code, 240))
              for code in ("white_pebble", "seaweed")),
    ))
    words = (SceneWords(1, "A fish swims.", proposed=Proposal(action="go_to"), directed=True),)
    setting = setting_of(assets, words, 1, SIZE)
    positions = {p.name: p.corner[0] + p.picture.width / 2 for p in setting.things}
    if facing == "right":
        assert .2 * SIZE[0] < positions["seaweed"] < positions["white_pebble"]
    else:
        assert .8 * SIZE[0] > positions["seaweed"] > positions["white_pebble"]
    from sketch2life.domain.layer_scene import LayerScene

    renderer = assets.renderer
    scene, _ = renderer._ready(LayerScene(3000, "rest", "none", ()), setting)
    seaweed = next(p for p in setting.things if p.name == "seaweed")
    positions = [renderer._way(scene, frame * 1000 / 24)[0] * SIZE[0]
                 for frame in range(73)]
    assert min(positions) < seaweed.corner[0]
    assert max(positions) > seaweed.corner[0] + seaweed.picture.width
    assert all(seaweed.corner[0] + setting.shift(ms / 3000) >= 0 and
               seaweed.corner[0] + setting.shift(ms / 3000) + seaweed.picture.width <= SIZE[0]
               for ms in (frame * 1000 / 24 for frame in range(73)))


def test_wag_changes_the_rigged_dog_tail() -> None:
    from PIL import ImageChops

    from sketch2life.domain.layer_scene import LayerScene
    from sketch2life.domain.layer_stage import Stage
    from sketch2life.infrastructure.story_video.layers.core.setting import setting_for

    assets = prepared(Reader(), Cutter()).layers
    renderer = assets.renderer
    setting = setting_for(Stage("garden", action="wag"), 2, SIZE, key="dog")
    scene, _ = renderer._ready(LayerScene(3000, "rest", "none", ()), setting)
    first = renderer._parts(None, 0, .25, 0, 0, 1, None)
    second = renderer._parts(None, 0, .75, 0, 0, 1, None)
    assert ImageChops.difference(first, second).getbbox() is not None


def test_wag_moves_the_tail_throughout_the_scene(monkeypatch) -> None:
    from PIL import ImageChops

    from sketch2life.domain.layer_scene import LayerScene
    from sketch2life.domain.layer_stage import Stage
    from sketch2life.infrastructure.story_video.layers.core.bend import BendingRig
    from sketch2life.infrastructure.story_video.layers.core.setting import setting_for

    amounts = []
    wagging = BendingRig.wagging

    def record_wag(rig, seconds, amount, **kwargs):
        amounts.append(amount)
        return wagging(rig, seconds, amount, **kwargs)

    monkeypatch.setattr(BendingRig, "wagging", record_wag)
    renderer = prepared(Reader(), Cutter()).layers.renderer
    setting = setting_for(Stage("garden", action="wag"), 2, SIZE, key="dog")
    scene, _ = renderer._ready(LayerScene(6000, "rest", "none", ()), setting)
    for ms in (600, 3000, 5400):
        first = renderer._pose(scene, ms, 1)[0]
        second = renderer._pose(scene, ms + 200, 1)[0]
        assert ImageChops.difference(first, second).getbbox() is not None, ms
    renderer._pose(scene, 5940, 1)
    assert amounts and all(amount == 1 for amount in amounts)


def test_success_flower_sways() -> None:
    from PIL import ImageChops

    from sketch2life.domain.layer_scene import LayerScene
    from sketch2life.domain.layer_stage import Stage
    from sketch2life.infrastructure.story_video.layers.core.setting import setting_for

    assets = prepared(Reader(), Cutter()).layers
    prop = PaintedProp("flower", "right", "medium", prop_picture("flower", 240))
    setting = setting_for(Stage("garden", action="wag"), 2, SIZE, key="dog", painted=ScenePictures(
        Image.new("RGB", SIZE, (150, 200, 110)), (prop,),
    ))
    renderer = assets.renderer
    scene, _ = renderer._ready(LayerScene(3000, "rest", "none", ()), setting)
    thing = setting.things[0]
    x, y = thing.corner
    region = (x, y, x + thing.picture.width, y + thing.picture.height // 2)
    first = renderer._frame(scene, 550, 1).crop(region)
    second = renderer._frame(scene, 1650, 1).crop(region)
    assert ImageChops.difference(first, second).getbbox() is not None


@pytest.mark.parametrize("facing", ["left", "right"])
def test_cloud_drifts_away_at_least_its_width(facing) -> None:
    from sketch2life.domain.layer_scene import LayerScene
    from sketch2life.domain.layer_stage import Stage
    from sketch2life.infrastructure.story_video.layers.core.setting import setting_for

    assets = prepared(Reader(), Cutter()).layers
    prop = PaintedProp("cloud", "right", "medium", prop_picture("cloud", 240))
    setting = setting_for(Stage("garden", action="stay"), 2, SIZE, key="cloud", facing=facing,
                          painted=ScenePictures(Image.new("RGB", SIZE, (0, 0, 0)), (prop,)))
    renderer = assets.renderer
    scene, _ = renderer._ready(LayerScene(3000, "rest", "none", ()), setting)
    centres = []
    for ms in (0, 750, 1500, 2250, 3000):
        frame = renderer._frame(scene, ms, 1).crop((0, 0, SIZE[0], 200)).convert("L")
        bounds = frame.point(lambda value: 255 if value > 150 else 0).getbbox()
        assert bounds is not None
        centres.append((bounds[0] + bounds[2]) / 2)
    direction = -1 if facing == "left" else 1
    assert all(direction * (b - a) >= 0 for a, b in zip(centres, centres[1:], strict=False))
    assert direction * (centres[-1] - centres[0]) >= setting.things[0].picture.width - 1
