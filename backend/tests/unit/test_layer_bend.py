"""FEAT-099 P3: parts bend about their joints; feet stay put; nothing opens or doubles."""

from __future__ import annotations

import pytest
from PIL import Image, ImageChops, ImageDraw, ImageFilter
from pinned_recipes import load_recipe

from sketch2life.benchmark.part_masks.scoring_set import draw_subject
from sketch2life.domain.layer_rig import STEP_SECONDS, plan_walk
from sketch2life.infrastructure.story_video.layers.core.art import cut_subject, paper_mask
from sketch2life.infrastructure.story_video.layers.core.bend import build_bending_rig
from sketch2life.infrastructure.story_video.layers.core.parts import PartMask, cropped

PAPER = (247, 244, 236)
SIZE = (320, 220)
BROWN, RED, BLUE, GREEN = (140, 80, 40), (210, 30, 30), (30, 60, 210), (30, 150, 60)


class Sketch:
    """A drawing made piece by piece, remembering which pixels belong to which part."""

    def __init__(self) -> None:
        self.image = Image.new("RGBA", SIZE, (*PAPER, 0))
        self.parts: list[PartMask] = []

    def add(self, concept: str | None, colour, draw) -> Sketch:
        mask = Image.new("L", SIZE, 0)
        draw(ImageDraw.Draw(mask), 255)
        self.image.paste((*colour, 255), (0, 0), mask)
        for part in self.parts:
            part.mask.paste(0, (0, 0), mask)
        if concept:
            self.parts.append(PartMask(concept, mask))
        return self


def animal() -> Sketch:
    """Facing right: body, head, two legs and a tail, each its own colour."""

    return (
        Sketch()
        .add("body", BROWN, lambda d, v: d.ellipse((70, 60, 230, 130), fill=v))
        .add("head", BROWN, lambda d, v: d.ellipse((210, 30, 270, 90), fill=v))
        .add("leg", RED, lambda d, v: d.line((110, 122, 110, 200), fill=v, width=9))
        .add("leg", BLUE, lambda d, v: d.line((190, 122, 190, 200), fill=v, width=9))
        .add("tail", GREEN, lambda d, v: d.line((76, 85, 25, 55), fill=v, width=8))
    )


def where(picture: Image.Image, colour) -> Image.Image:
    solid = Image.new("RGB", picture.size, colour)
    difference = ImageChops.difference(picture.convert("RGB"), solid).convert("L")
    near = difference.point(lambda value: 255 if value < 30 else 0)
    return ImageChops.darker(near, picture.getchannel("A").point([0] * 128 + [255] * 128))


def middle_x(mask: Image.Image, top: int, bottom: int) -> float:
    band = mask.crop((0, top, mask.width, bottom))
    columns = band.convert("F").resize((band.width, 1), Image.Resampling.BOX)
    weights = [columns.getpixel((x, 0)) for x in range(band.width)]
    return sum(x * w for x, w in enumerate(weights)) / sum(weights)


def on_white(picture: Image.Image) -> Image.Image:
    sheet = Image.new("RGBA", picture.size, (255, 255, 255, 255))
    sheet.alpha_composite(picture)
    return sheet.convert("RGB")


def rig_of(sketch: Sketch, family: str, **options):
    rig, status = build_bending_rig(sketch.image, family, sketch.parts, PAPER, **options)
    assert status == "ok", status
    return rig


def unpadded(rig, canvas: Image.Image) -> Image.Image:
    return canvas.crop((rig.pad, rig.pad, rig.pad + rig.size[0], rig.pad + rig.size[1]))


def test_at_rest_the_drawing_is_unchanged() -> None:
    sketch = animal()
    rig = rig_of(sketch, "legs")

    rest = unpadded(rig, rig.walking(None, 0.0))

    difference = ImageChops.difference(on_white(rest), on_white(sketch.image)).getextrema()
    assert max(high for _low, high in difference) <= 2
    assert rig.facing == "right" and len([p for p in rig.pieces if p.kind == "leg"]) == 2


def walk_for(rig):
    walk = plan_walk(distance=90, duration=5.0, legs=2, leg_length=rig.leg_length)
    assert walk is not None
    return walk


def test_a_standing_foot_does_not_slide() -> None:
    rig = rig_of(animal(), "legs")
    walk = walk_for(rig)
    legs = [index for index, piece in enumerate(rig.pieces) if piece.kind == "leg"]
    colours = (RED, BLUE)
    checked = 0
    previous: dict[int, tuple[float, float]] = {}
    for frame in range(int((walk.moving_seconds + STEP_SECONDS) * 24)):
        seconds = frame / 24
        canvas = rig.walking(walk, seconds)
        for number in range(len(legs)):
            offset, lift = walk.foot(number, seconds)
            if lift > 0:
                previous.pop(number, None)
                continue
            foot = where(canvas, colours[number])
            x = middle_x(foot, rig.pad + 196, rig.pad + 205) - rig.pad + walk.body(seconds)
            if number in previous and previous[number][1] == offset:
                assert abs(x - previous[number][0]) <= 1.0
                checked += 1
            previous[number] = (x, offset)
    assert checked > 40


def test_a_stepping_leg_bends_at_the_knee() -> None:
    rig = rig_of(animal(), "legs")
    walk = walk_for(rig)
    swinging = next(
        frame / 24 for frame in range(1, 120) if walk.foot(0, frame / 24)[1] > 0.9
    )

    leg = where(rig.walking(walk, swinging), RED)

    top, middle, low = (
        middle_x(leg, rig.pad + y, rig.pad + y + 4) for y in (130, 160, 188)
    )
    assert middle - (top + (low - top) * (160 - 130) / (188 - 130)) > 2


def test_nothing_opens_at_a_joint_while_walking_or_waving() -> None:
    sketch = animal()
    rig = rig_of(sketch, "legs")
    walk = walk_for(rig)
    solid = sketch.image.getchannel("A").point([0] * 128 + [255] * 128)
    body = ImageChops.darker(solid, sketch.parts[0].mask)
    joints = ImageChops.darker(body.filter(ImageFilter.MaxFilter(3)), solid)
    for frame in range(0, 120, 5):
        shown = unpadded(rig, rig.walking(walk, frame / 24)).getchannel("A")
        covered = shown.point([0] * 97 + [255] * 159).filter(ImageFilter.MaxFilter(3))
        missing = ImageChops.darker(joints, ImageChops.invert(covered))
        assert missing.histogram()[255] <= 4, frame


def test_a_tail_waves_most_at_its_tip() -> None:
    rig = rig_of(animal(), "swim")

    rest = where(unpadded(rig, rig.waving(0.0, 0.0)), GREEN)
    moved = where(unpadded(rig, rig.waving(0.3, 1.0)), GREEN)

    changed = ImageChops.difference(rest, moved)
    tip = changed.crop((20, 30, 40, 80)).histogram()[255]
    root = changed.crop((68, 72, 80, 96)).histogram()[255]
    assert tip > 40 and root < tip / 4


def test_a_leg_that_swings_leaves_no_paper_shadow_behind() -> None:
    """A cut-out subject keeps a rim of paper around its strokes; the rim goes with the part."""

    sketch = animal()
    solid = sketch.image.getchannel("A").point([0] * 128 + [255] * 128)
    rim = ImageChops.subtract(solid.filter(ImageFilter.MaxFilter(11)), solid)
    sketch.image.paste((*PAPER, 255), (0, 0), rim)
    rig = rig_of(sketch, "legs")
    walk = walk_for(rig)
    lifted = next(frame / 24 for frame in range(1, 120) if walk.foot(0, frame / 24)[1] > 0.9)

    shown = unpadded(rig, rig.walking(walk, lifted))

    was = ImageChops.subtract(
        sketch.parts[2].mask.filter(ImageFilter.MaxFilter(11)),
        rig_alpha_near(shown),
    )
    low = Image.new("L", SIZE, 0)
    low.paste(255, (0, 150, SIZE[0], SIZE[1]))
    left = ImageChops.darker(ImageChops.darker(was, low), where(shown, PAPER))
    assert left.histogram()[255] <= 6


def test_the_faint_edge_of_a_resized_cut_out_goes_with_its_part() -> None:
    sketch = animal()
    solid = sketch.image.getchannel("A").point([0] * 128 + [255] * 128)
    edge = ImageChops.subtract(solid.filter(ImageFilter.MaxFilter(7)), solid)
    sketch.image.paste((*PAPER, 70), (0, 0), edge)
    rig = rig_of(sketch, "legs")
    walk = walk_for(rig)
    lifted = next(frame / 24 for frame in range(1, 120) if walk.foot(0, frame / 24)[1] > 0.9)

    shown = unpadded(rig, rig.walking(walk, lifted))

    old = sketch.parts[2].mask.filter(ImageFilter.MaxFilter(7))
    old.paste(0, (0, 0, SIZE[0], 150))
    now = where(shown, RED).filter(ImageFilter.MaxFilter(9))
    faint = shown.getchannel("A").point([0] * 20 + [255] * 236)
    left = ImageChops.darker(ImageChops.subtract(old, now), faint)
    assert left.histogram()[255] <= 6


def rig_alpha_near(picture: Image.Image) -> Image.Image:
    """Where something coloured is now, so that a rim travelling with it is not counted."""

    red = where(picture, RED)
    return red.filter(ImageFilter.MaxFilter(9))


def car() -> Sketch:
    def wheel(left: int):
        def draw(d, v):
            d.ellipse((left, 120, left + 60, 180), outline=v, width=6)
            d.line((left + 30, 126, left + 30, 150), fill=v, width=5)

        return draw

    return (
        Sketch()
        .add("body", BROWN, lambda d, v: d.rectangle((50, 60, 270, 118), outline=v, width=6))
        .add("wheel", BLUE, wheel(75))
        .add("wheel", BLUE, wheel(185))
        .add(None, GREEN, lambda d, v: d.line((20, 136, 300, 136), fill=v, width=4))
    )


def test_wheels_turn_while_a_line_across_them_stays() -> None:
    sketch = car()
    sketch.image.putalpha(255)  # the paper inside the outline belongs to the subject
    rig = rig_of(sketch, "wheels")

    turned = unpadded(rig, rig.rolling(30 * 3.14159 / 2))

    # A quarter turn: the spoke that pointed up now points to the right.
    assert where(turned, BLUE).getpixel((122, 150 - 8)) == 0
    assert where(turned, BLUE).getpixel((105, 138)) == 0
    assert any(where(turned, BLUE).getpixel((x, 150)) for x in range(110, 130))
    for x in (60, 95, 160, 200, 290):
        assert where(turned, GREEN).crop((x, 133, x + 1, 140)).getbbox() is not None


def test_a_wheel_mask_with_a_stick_poking_out_stays_still() -> None:
    sketch = car()
    sketch.image.putalpha(255)
    ImageDraw.Draw(sketch.image).line((105, 150, 40, 205), fill=(*BLUE, 255), width=6)
    ImageDraw.Draw(sketch.parts[1].mask).line((105, 150, 40, 205), fill=255, width=6)

    rig, status = build_bending_rig(sketch.image, "wheels", sketch.parts, PAPER)

    # The other wheel still turns; the one with the stick does not.
    assert status == "ok" and len(rig.pieces) == 1


def test_what_a_door_hid_of_a_wheel_turns_in_the_wheels_own_colours() -> None:
    def tyre(d, v):
        d.ellipse((75, 100, 145, 170), fill=v)

    sketch = (
        Sketch()
        .add("wheel", GREEN, tyre)
        .add(None, RED, lambda d, v: d.rectangle((60, 70, 160, 122), fill=v))
    )

    rig = rig_of(sketch, "wheels")
    turned = unpadded(rig, rig.rolling(35 * 3.14159))  # half a turn: the hidden top comes down

    below = turned.crop((90, 140, 131, 160)).convert("RGB")
    assert below.getcolors(1000) == [(below.width * below.height, GREEN)]
    assert turned.getpixel((110, 105))[:3] == RED  # the door stays where it was


def test_the_butterfly_wings_fold_towards_the_body() -> None:
    drawing = draw_subject(load_recipe("butterfly"), "filled")
    subject = paper_mask(drawing.image)
    art = cut_subject(drawing.image, subject)
    found = cropped(drawing.parts, subject.getbbox())

    rig, status = build_bending_rig(art.image, "wings", found, art.paper)

    assert status == "ok"
    open_wings = rig.waving(0.0, 0.0).getchannel("A").getbbox()
    beating = rig.waving(0.35, 1.0).getchannel("A").getbbox()
    assert beating[2] - beating[0] < open_wings[2] - open_wings[0] - 10


@pytest.mark.parametrize(
    ("subject", "family"), [("dog", "legs"), ("car", "wheels"), ("fish", "swim"),
                            ("dragonfly", "wings")]
)
def test_true_masks_of_a_recipe_drawing_make_it_move(subject: str, family: str) -> None:
    for style in ("outline", "filled"):
        drawing = draw_subject(load_recipe(subject), style)
        mask = paper_mask(drawing.image)
        art = cut_subject(drawing.image, mask)

        rig, status = build_bending_rig(
            art.image, family, cropped(drawing.parts, mask.getbbox()), art.paper
        )

        assert status == "ok", (style, status)
        assert rig.pieces


def test_the_same_input_gives_the_same_frames() -> None:
    first, again = rig_of(animal(), "legs"), rig_of(animal(), "legs")
    walk = walk_for(first)

    assert first.walking(walk, 1.3).tobytes() == again.walking(walk, 1.3).tobytes()


def test_without_parts_or_a_direction_nothing_moves() -> None:
    sketch = animal()

    assert build_bending_rig(sketch.image, "flying", sketch.parts, PAPER)[1] == "NO_FAMILY"
    assert build_bending_rig(sketch.image, "legs", [], PAPER)[1] == "NO_PARTS"
    assert build_bending_rig(sketch.image, "wheels", sketch.parts, PAPER)[1] == "NO_PARTS"
    front = build_bending_rig(sketch.image, "legs", sketch.parts, PAPER, facing="front")
    assert front == (None, "NO_FACING")
    headless = [part for part in sketch.parts if part.concept != "head"]
    assert build_bending_rig(sketch.image, "legs", headless, PAPER)[1] == "NO_FACING"
    told = build_bending_rig(sketch.image, "legs", headless, PAPER, facing="left")
    assert told[1] == "ok" and told[0].facing == "left"


def test_legs_must_come_in_pairs_and_reach_the_ground() -> None:
    three = animal().add("leg", RED, lambda d, v: d.line((150, 128, 150, 200), fill=v, width=9))
    short = (
        animal()
        .add("leg", RED, lambda d, v: d.line((90, 122, 90, 200), fill=v, width=9))
        .add("leg", RED, lambda d, v: d.line((150, 128, 150, 150), fill=v, width=9))
    )

    assert build_bending_rig(three.image, "legs", three.parts, PAPER)[1] == "LEG_COUNT"
    assert build_bending_rig(short.image, "legs", short.parts, PAPER)[1] == "LEG_OFF_GROUND"


def test_a_part_held_at_both_ends_stays_still() -> None:
    handle = Sketch().add(
        "body", BROWN, lambda d, v: d.rectangle((60, 100, 260, 190), fill=v)
    ).add("tail", GREEN, lambda d, v: d.arc((80, 40, 240, 170), 180, 360, fill=v, width=9))

    assert build_bending_rig(handle.image, "swim", handle.parts, PAPER)[1] == "PART_COMES_OFF"


def test_a_line_that_leaves_a_part_stops_it_moving() -> None:
    """Half of a wand caught in a wing's mask would swing while the other half stayed."""

    fairy = (
        Sketch()
        .add("body", BROWN, lambda d, v: d.ellipse((130, 60, 190, 180), fill=v))
        .add("wing", BLUE, lambda d, v: d.ellipse((70, 70, 134, 130), fill=v))
        .add("wing", BLUE, lambda d, v: d.ellipse((186, 70, 250, 130), fill=v))
    )
    ImageDraw.Draw(fairy.image).line((90, 100, 20, 190), fill=(*RED, 255), width=6)
    ImageDraw.Draw(fairy.parts[1].mask).line((90, 100, 55, 145), fill=255, width=6)

    assert build_bending_rig(fairy.image, "wings", fairy.parts, PAPER)[1] == "PART_CUT_THROUGH"
