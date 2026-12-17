import pytest
from motion_drawings import BIRD_PARTS, bird_drawing
from PIL import Image, ImageOps
from test_video_layers_engine import Reader, job

from sketch2life.infrastructure.story_video.layers.scene.engine import LayersScenePreparation


def test_winged_subject_fits_character_size():
    drawing = bird_drawing()
    assets = LayersScenePreparation(reader=Reader('wings'), size=(640, 360)).prepare(
        job(label='bird', drawing=drawing)
    ).layers
    width, height = assets.renderer._subject.size
    assert width <= 640 * 0.42
    assert height <= 360 * 0.42


@pytest.mark.parametrize("poor_masks", [False, True])
def test_bird_cut_keeps_feet_and_leaves_perch_and_sky_on_paper(poor_masks):
    from sketch2life.infrastructure.story_video.layers.core.parts import PartMask

    drawing = bird_drawing()

    class PoorCutter:
        def cut(self, crop, boxes, window):
            mask = Image.new("L", (window[2] - window[0], window[3] - window[1]), 255)
            return [PartMask("body", mask)]

    art = LayersScenePreparation(
        reader=Reader("wings"), cutter=PoorCutter() if poor_masks else None, size=(640, 360)
    ).prepare(job(label="bird", drawing=drawing)).layers.art.image
    pixels = [pixel for pixel in art.getdata() if pixel[3] >= 128]
    feet = [
        (x, y) for y in range(art.height * 3 // 4, art.height) for x in range(art.width)
        if (p := art.getpixel((x, y)))[3] and p[0] - p[1] > 65 and p[1] - p[2] > 35
    ]
    assert len(feet) > 60
    assert max(x for x, _ in feet) - min(x for x, _ in feet) > 90
    assert not any(r > 190 and g > 160 and b < 95 for r, g, b, _ in pixels)
    scenery_colors = {(136, 96, 63), (197, 222, 239), (155, 106, 70)}
    assert scenery_colors.isdisjoint(pixel[:3] for pixel in pixels)
    assert art.height < 278
    bottom = art.getchannel("A").crop((0, art.height - 24, art.width, art.height))
    assert bottom.histogram()[255] < 1050


class BirdCutter:
    def __init__(self, drawing, poor=False, *, mirrored=False):
        from sketch2life.infrastructure.story_video.layers.core.art import photo_paper_bounds

        self.size = drawing.size
        self.paper_origin = photo_paper_bounds(drawing)[:2]
        self.poor = poor
        self.mirrored = mirrored

    def cut(self, crop, boxes, window):
        from PIL import ImageDraw

        from sketch2life.infrastructure.story_video.layers.core.parts import PartMask

        outlines = BIRD_PARTS
        if self.poor:
            outlines = {"wing": ((288, 203), (380, 203), (380, 249), (288, 249))}
        result = []
        for concept, points in outlines.items():
            mask = Image.new("L", self.size)
            ImageDraw.Draw(mask).polygon(points, fill=255)
            if self.mirrored:
                mask = ImageOps.mirror(mask)
            in_drawing = tuple(edge + self.paper_origin[i % 2] for i, edge in enumerate(window))
            result.append(PartMask(concept.removesuffix("2"), mask.crop(in_drawing)))
        if not self.poor:
            result.append(PartMask("body", Image.new("L", result[0].mask.size, 255)))
        return result


def test_bird_flies_even_if_its_wing_cut_fails():
    from sketch2life.domain.layer_scene import LayerScene

    drawing = bird_drawing()
    renderer = LayersScenePreparation(
        reader=Reader("wings"), cutter=BirdCutter(drawing, poor=True), size=(640, 360),
    ).prepare(job(label="bird", drawing=drawing)).layers.renderer
    assert renderer.report.rig == "PART_CUT_THROUGH"
    scene = renderer._stage(LayerScene(4000, "float", "none", ()), None)
    start = renderer._pose(scene, 0, 1)
    mid = renderer._pose(scene, 450, 1)
    assert mid[3][1] < start[3][1] - 10
    assert mid[0].size != start[0].size


def test_bird_wing_and_feet_move_with_representative_masks():
    drawing = bird_drawing()
    assets = LayersScenePreparation(
        reader=Reader("wings"), cutter=BirdCutter(drawing), size=(640, 360),
    ).prepare(job(label="bird", drawing=drawing)).layers
    from sketch2life.domain.layer_rig import PART_CONCEPTS

    assert assets.renderer.report.rig == "ok"
    rig = assets.renderer._rig
    assert {"wing", "leg"} <= {piece.kind for piece in rig.pieces}
    assert all(PART_CONCEPTS[name] in assets.parts for name in ("wing", "beak", "tail"))
    bent = []
    rig.waving(.17, 1, bent=bent)
    assert {"wing", "leg"} <= {piece.kind for piece, _ in bent}


def test_narrated_bird_ball_play_hops_and_pecks_without_a_painted_prop():
    from sketch2life.domain.layer_scene import LayerScene
    from sketch2life.domain.layer_stage import SceneWords
    from sketch2life.infrastructure.story_video.layers.scene.engine import setting_of

    drawing = bird_drawing()
    assets = LayersScenePreparation(reader=Reader("wings"), size=(640, 360)).prepare(
        job(label="bird", drawing=drawing)
    ).layers
    setting = setting_of(assets, [SceneWords(1, "Bird pecks at the ball.")], 1, (640, 360))
    assert setting.stage.action == "play"
    ball = setting.things[0]
    renderer = assets.renderer
    scene = renderer._stage(LayerScene(4000, "float", "none", ()), setting)
    at_rest = renderer._pose(scene, 0, 1)
    hopping = renderer._pose(scene, 400, 1)
    assert hopping[3][1] < at_rest[3][1] - 8
    renderer._pose(scene, 2000, 1)
    assert abs(renderer._part_angle) > 18
    assert renderer._play_prop(ball, scene, 1900)[0] != renderer._play_prop(ball, scene, 3500)[0]


def test_bird_landing_lines_up_to_the_drawn_perch_and_settles():
    from dataclasses import replace

    from sketch2life.domain.layer_scene import LayerScene
    from sketch2life.domain.layer_stage import Proposal, SceneWords
    from sketch2life.infrastructure.story_video.layers.scene.engine import setting_of

    class LeftReader(Reader):
        def read(self, crop):
            return replace(super().read(crop), facing="left")

    drawing = bird_drawing()
    assets = LayersScenePreparation(reader=LeftReader("wings"), size=(640, 360)).prepare(
        job(label="bird", drawing=drawing)
    ).layers
    setting = setting_of(assets, [SceneWords(
        1, "Bird perches on a branch.", proposed=Proposal(
            place="forest", things=("branch",), action="land_on",
        ), directed=True,
    )], 1, (640, 360))
    renderer = assets.renderer
    scene = LayerScene(3600, "float", "none", ())
    list(renderer.frames(scene, setting))
    assert setting.stage.action == "land_on"
    branch = setting.things[0]
    x = branch.corner[0] + branch.picture.width // 2
    branch_alpha = branch.picture.getchannel("A")
    edge = branch_alpha.crop((branch_alpha.width // 2 - 2, 0, branch_alpha.width // 2 + 3,
                              branch_alpha.height)).point([0] * 128 + [255] * 128).getbbox()
    end_box = renderer.report.subject_boxes[-1]
    assert abs((end_box[0] + end_box[2]) / 2 - x) < 5
    assert branch.corner[1] + edge[1] <= end_box[3] <= branch.corner[1] + branch.picture.height
    assert renderer.report.subject_boxes[-1] == renderer.report.subject_boxes[-10]



def test_bird_wing_lifts_above_the_back_without_opening_a_hole_and_rests_during_teaching():
    from sketch2life.domain.layer_scene import Event, LayerScene

    drawing = bird_drawing()
    renderer = LayersScenePreparation(
        reader=Reader("wings"), cutter=BirdCutter(drawing), size=(640, 360),
    ).prepare(job(label="bird", drawing=drawing)).layers.renderer
    rig = renderer._rig
    wing = next(piece for piece in rig.pieces if piece.kind == "wing")
    rest = rig.waving(0, 0)
    lifted = rig.waving(.43, 1)  # the top of the slow upstroke
    x = wing.origin[0] + wing.image.width // 2 + rig.pad
    back = rest.getchannel("A").crop((x, 0, rest.width - rig.pad, rest.height))
    raised = lifted.getchannel("A").crop((x, 0, lifted.width - rig.pad, lifted.height))
    assert raised.getbbox()[1] <= back.getbbox()[1] - 12
    y = wing.origin[1] + wing.image.height // 2 + rig.pad
    assert lifted.getpixel((x, y))[3] == 255

    event = Event("part", 300, 1600, label="cánh")
    scene = renderer._stage(LayerScene(2200, "hop", "none", (event,)), None)
    flying, teaching = [], []
    renderer._pose(scene, 175, 1, bent=flying)
    renderer._pose(scene, 1000, 1, bent=teaching)
    assert any(piece.kind == "wing" for piece, _ in flying)
    assert not teaching



@pytest.mark.parametrize("facing", ["left", "right"])
def test_bird_perch_reaches_the_frame_edge_and_supports_both_feet(facing):
    from dataclasses import replace

    from sketch2life.domain.layer_scene import LayerScene
    from sketch2life.domain.layer_stage import Proposal, SceneWords
    from sketch2life.infrastructure.story_video.layers.scene.engine import setting_of

    class FacingReader(Reader):
        def read(self, crop):
            return replace(super().read(crop), facing=facing)

    drawing = bird_drawing()
    assets = LayersScenePreparation(
        reader=FacingReader("wings"), cutter=BirdCutter(drawing), size=(640, 360)
    ).prepare(job(label="bird", drawing=drawing)).layers
    setting = setting_of(replace(assets, facing=facing), [SceneWords(
        1, "Bird perches on a branch.", proposed=Proposal(
            place="garden", things=("branch",), action="land_on",
        ), directed=True,
    )], 1, (640, 360))
    branch = setting.things[0]
    left, top = branch.corner
    edge = 0 if facing == "left" else 639
    assert 0 <= edge - left < branch.picture.width
    assert branch.picture.getchannel("A").crop(
        (edge - left, 0, edge - left + 1, branch.picture.height)
    ).getbbox()

    renderer = assets.renderer
    scene = renderer._stage(LayerScene(3600, "float", "none", ()), setting)
    layer, x, y, _ = renderer._pose(scene, 2400, 1)
    soles = []
    for part in renderer._rig.pieces:
        if part.kind == "leg":
            a, b, c, d = part.image.getchannel("a").getbbox()
            px = x + renderer._rig.pad + part.origin[0] + (a + c) // 2
            py = y + renderer._rig.pad + part.origin[1] + d
            soles.append((px, py))
    assert len(soles) == 2 and layer.getbbox()
    for px, py in soles:
        column = branch.picture.getchannel("A").crop((px-left, 0, px-left+1, branch.picture.height))
        assert any(column.getpixel((0, line-top)) > 180 for line in range(py - 1, py + 3))



def test_bird_leg_lesson_marks_both_feet_without_a_glow_between_them():
    from PIL import ImageChops

    from sketch2life.domain.layer_scene import Event, LayerScene

    drawing = bird_drawing()
    renderer = LayersScenePreparation(
        reader=Reader("wings"), cutter=BirdCutter(drawing), size=(640, 360)
    ).prepare(job(label="bird", drawing=drawing)).layers.renderer
    event = Event("part", 0, 2000, label="chân", boxes=((.20, .77, .75, 1.0),))
    plain = renderer.still(LayerScene(2200, "rest", "none", ()), 900)
    marked = renderer.still(LayerScene(2200, "rest", "none", (event,)), 900)
    difference = ImageChops.difference(plain, marked)
    _, _, _, corner = renderer._pose(LayerScene(2200, "rest", "none", ()), 900, 0)
    wide, tall = renderer._subject.size
    feet = []
    for part in renderer._rig.pieces:
        if part.kind == "leg":
            left, top = part.origin
            box = (left / wide, top / tall, (left + part.image.width) / wide,
                   (top + part.image.height) / tall)
            feet.append(renderer._foot_point(box, corner, None))
    feet.sort()
    assert len(feet) == 2
    for x, y in feet:
        nearby = marked.crop((round(x) - 4, round(y) - 4, round(x) + 5, round(y) + 5))
        assert (214, 100, 0) in nearby.getdata()
        assert (255, 255, 255) in nearby.getdata()
    x = round((feet[0][0] + feet[1][0]) / 2)
    y = round(max(point[1] for point in feet))
    gap = difference.crop((x - 3, y - 2, x + 4, y + 3)).getbbox()
    assert gap is None or gap[3] - gap[1] == 1  # at most the thin label leader



def test_bird_flight_has_no_default_pink_sparkles():
    from sketch2life.domain.layer_scene import LayerScene

    assets = LayersScenePreparation(reader=Reader("wings"), size=(640, 360)).prepare(
        job(label="bird", drawing=bird_drawing())
    ).layers
    frame = assets.renderer.still(LayerScene(2000, assets.motion, assets.effect, ()), 600)
    sky = frame.crop((0, 0, frame.width, frame.height // 2))
    assert (232, 130, 180) not in sky.getdata()


@pytest.mark.parametrize("mask_offset", [0, 4])
def test_lifted_wing_reveals_the_drawings_diagonal_crayon_strokes(mask_offset):
    from PIL import ImageChops

    drawing = bird_drawing(textured=True)

    class OffsetWingCutter(BirdCutter):
        def cut(self, crop, boxes, window):
            from sketch2life.infrastructure.story_video.layers.core.parts import PartMask

            return [
                PartMask(part.concept, ImageChops.offset(part.mask, mask_offset, 0))
                if part.concept == "wing" else part
                for part in super().cut(crop, boxes, window)
            ]

    renderer = LayersScenePreparation(
        reader=Reader("wings"), cutter=OffsetWingCutter(drawing), size=(640, 360),
    ).prepare(job(label="bird", drawing=drawing)).layers.renderer
    assert renderer.report.rig == "ok"
    rig = renderer._rig
    wing = next(piece for piece in rig.pieces if piece.kind == "wing")
    x, y = wing.origin
    area = (x + 20, y + 17, x + wing.image.width - 20, y + wing.image.height - 10)
    patch = rig.base.crop(area)
    assert patch.getchannel("A").getextrema() == (255, 255)
    # Both the blue pigment and lighter paper streaks occupy appreciable area.
    red = patch.getchannel("R").histogram()
    assert sum(red[55:125]) > patch.width * patch.height * .15
    assert sum(red[140:]) > patch.width * patch.height * .15


def _perched_bird(facing, events=(), *, painted=False, foot_drop=0):
    from dataclasses import replace

    from sketch2life.domain.layer_scene import LayerScene
    from sketch2life.domain.layer_stage import Stage
    from sketch2life.infrastructure.story_video.layers.core.painted import ScenePictures
    from sketch2life.infrastructure.story_video.layers.core.setting import setting_for

    class FacingReader(Reader):
        def read(self, crop):
            return replace(super().read(crop), facing=facing)

    drawing = bird_drawing(foot_drop=foot_drop)
    if facing == "right":
        drawing = ImageOps.mirror(drawing)
    renderer = LayersScenePreparation(
        reader=FacingReader("wings"), cutter=BirdCutter(drawing, mirrored=facing == "right"),
        size=(640, 360),
    ).prepare(job(label="bird", drawing=drawing)).layers.renderer
    stage = replace(Stage("garden"), action="land_on", goal="branch", things=("branch",))
    pictures = ScenePictures(Image.new("RGB", (640, 360), "#d9e7be")) if painted else None
    setting = setting_for(
        stage, 1, (640, 360), key="bird", facing=facing, bird=True, painted=pictures,
    )
    scene, _ = renderer._ready(LayerScene(3600, "float", "none", events), setting)
    return renderer, scene, setting


@pytest.mark.parametrize("facing", ["left", "right"])
@pytest.mark.parametrize("painted", [False, True])
def test_bird_toes_touch_the_branch_and_leaves_connect_to_the_wood(facing, painted):
    from sketch2life.infrastructure.story_video.layers.core.cutout import binary, pieces_of

    renderer, scene, setting = _perched_bird(facing, painted=painted, foot_drop=5)
    branch = setting.things[0]
    alpha = binary(branch.picture.getchannel("A"))
    assert len(pieces_of(alpha, .015)) == 1
    assert any(g > r + 25 and g > b + 25 and a >= 128 for r, g, b, a in branch.picture.getdata())
    assert len(branch.picture.getcolors(branch.picture.width * branch.picture.height)) > 300
    left, top = branch.corner
    for ms in (1800, 2400, 3500):
        layer, x, y, corner = renderer._pose(scene, ms, 1)
        for start, upper, end, bottom in renderer._bird_foot_boxes():
            width, height = renderer._subject.size
            foot = binary(layer.getchannel("A")).crop((
                round(corner[0] + start * width - x), round(corner[1] + upper * height - y),
                round(corner[0] + end * width - x), round(corner[1] + bottom * height - y) + 3,
            ))
            foot_bottom = foot.getbbox()[3] - 1
            foot_left = round(corner[0] + start * width)
            foot_top = round(corner[1] + upper * height)
            gaps = []
            for toe in range(foot.width):
                if foot.getpixel((toe, foot_bottom)):
                    px = foot_left + toe - left
                    wood = alpha.crop((px, 0, px + 1, alpha.height)).getbbox()
                    gaps.append(top + wood[1] - (foot_top + foot_bottom))
            assert min(abs(gap - 1) for gap in gaps) <= 1


@pytest.mark.parametrize("facing", ["left", "right"])
def test_perched_birds_and_beak_annotations_stay_inside_the_safe_margin(facing):
    from PIL import ImageChops

    from sketch2life.domain.layer_rig import PART_CONCEPTS
    from sketch2life.domain.layer_scene import Event

    renderer, _, _ = _perched_bird(facing)
    beak = renderer._part_boxes[PART_CONCEPTS["beak"]]
    event = Event("part", 1650, 3500, label=PART_CONCEPTS["beak"], boxes=beak)
    renderer, scene, _ = _perched_bird(facing, (event,))
    plain_renderer, plain_scene, _ = _perched_bird(facing)
    for ms in (2100, 2300, 2700):
        frame = renderer._frame(scene, ms, 1)
        plain = plain_renderer._frame(plain_scene, ms, 1)
        annotation = ImageChops.difference(frame, plain).getbbox()
        assert annotation is not None
        assert 32 <= annotation[0] < annotation[2] <= 608
        assert 32 <= annotation[1] < annotation[3] <= 328
        layer, x, y, _ = renderer._pose(scene, ms, 1)
        bounds = layer.getbbox()
        assert 32 <= x + bounds[0] < x + bounds[2] <= 608
        assert 32 <= y + bounds[1] < y + bounds[3] <= 328
