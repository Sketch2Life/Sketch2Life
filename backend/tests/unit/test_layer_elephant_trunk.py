"""A long flexible limb on the head (an elephant's trunk) moves as its own part: found however the
part reader gives it, bent along its own middle line, joined to the head in every pose, and told
what to do by the words (FEAT-118 trunk)."""

from __future__ import annotations

import math

import pytest
from PIL import Image, ImageChops, ImageDraw

from sketch2life.domain.layer_scene import Beat
from sketch2life.infrastructure.story_video.layers.core.bend import BendingRig, build_bending_rig
from sketch2life.infrastructure.story_video.layers.core.cutout import components
from sketch2life.infrastructure.story_video.layers.core.parts import PartMask
from sketch2life.infrastructure.story_video.layers.families.quadruped.trunk import (
    TRUNK,
    Trunk,
    TrunkPose,
    head_limb_relabelled,
    rig_without_trunk,
    trunk_gestures_of,
    trunk_of,
    trunk_pose,
    trunk_spans,
    with_trunk_pose,
)

SIZE = (640, 420)
PAPER = (255, 255, 255)
GREY, DARK, INK = (170, 170, 180, 255), (140, 140, 155, 255), (30, 30, 30, 255)
LEGS = ((225, 250, 275, 392), (290, 250, 340, 385), (410, 250, 460, 385), (470, 250, 520, 392))


def _trunk_line() -> list[tuple[float, float, float]]:
    return [
        (150 - 30 * u - 18 * math.sin(math.pi * u * 0.9), 185 + 185 * u, 19 - 7 * u)
        for u in (i / 40 for i in range(41))
    ]


def _drawing(trunk: bool = True) -> tuple[Image.Image, dict[str, Image.Image]]:
    """A child-like elephant facing left (or the same animal without a trunk), and masks over
    it as a part cut gives them: filled regions the size of the picture."""

    picture = Image.new("RGBA", SIZE, (0, 0, 0, 0))
    pen = ImageDraw.Draw(picture)
    for box in LEGS:
        pen.rectangle(box, fill=GREY, outline=INK, width=4)
    pen.ellipse((200, 110, 530, 300), fill=GREY, outline=INK, width=4)
    pen.line((525, 180, 560, 255), fill=INK, width=6)
    line = _trunk_line()
    if trunk:
        for x, y, r in line:
            pen.ellipse((x - r - 3, y - r - 3, x + r + 3, y + r + 3), fill=INK)
        for x, y, r in line:
            pen.ellipse((x - r, y - r, x + r, y + r), fill=GREY)
        for k in range(1, 6):
            x, y, r = line[k * 7]
            pen.line((x - r + 3, y, x + r - 3, y + 3), fill=INK, width=2)
    pen.ellipse((100, 70, 280, 235), fill=GREY, outline=INK, width=4)
    pen.ellipse((200, 85, 300, 225), fill=DARK, outline=INK, width=4)
    pen.ellipse((150, 130, 162, 142), fill=INK)
    masks = {name: Image.new("L", SIZE, 0) for name in ("head", "body", "tail", "trunk")}
    ImageDraw.Draw(masks["head"]).ellipse((98, 68, 302, 237), fill=255)
    ImageDraw.Draw(masks["body"]).ellipse((198, 108, 532, 302), fill=255)
    ImageDraw.Draw(masks["tail"]).line((525, 180, 560, 255), fill=255, width=10)
    for x, y, r in line[3:]:
        ImageDraw.Draw(masks["trunk"]).ellipse(
            (x - r - 3, y - r - 3, x + r + 3, y + r + 3), fill=255,
        )
    for number, box in enumerate(LEGS):
        masks[f"leg{number}"] = Image.new("L", SIZE, 0)
        ImageDraw.Draw(masks[f"leg{number}"]).rectangle(
            (box[0] - 2, 280, box[2] + 2, box[3] + 2), fill=255,
        )
    return picture, masks


def _parts(masks: dict[str, Image.Image], reading: str) -> list[PartMask]:
    """The parts as a reader may give them: the trunk inside the head's mask, in no mask at
    all, as a fifth leg, or named."""

    head = masks["head"]
    if reading == "head":
        head = ImageChops.lighter(head, masks["trunk"])
    found = [
        PartMask("head", head), PartMask("body", masks["body"]), PartMask("tail", masks["tail"]),
    ]
    found += [PartMask("leg", masks[f"leg{number}"]) for number in range(4)]
    if reading == "leg":
        found.append(PartMask("leg", masks["trunk"]))
    elif reading == TRUNK:
        found.append(PartMask(TRUNK, masks["trunk"]))
    return found


def _rigged(reading: str = "head") -> tuple[BendingRig, Trunk, BendingRig]:
    picture, masks = _drawing()
    found = _parts(masks, reading)
    rig, status = build_bending_rig(
        picture, "legs", head_limb_relabelled(picture, found), PAPER, "left",
    )
    assert status == "ok" and rig is not None
    trunk = trunk_of(picture, found, "left")
    assert trunk is not None
    return rig, trunk, rig_without_trunk(rig, trunk, masks["body"])


def _solid(frame: Image.Image) -> Image.Image:
    return frame.getchannel("A").point([0] * 128 + [255] * 128)


@pytest.mark.parametrize("reading", ["head", "free", "leg", TRUNK])
def test_the_trunk_is_found_however_the_reader_gives_it(reading: str) -> None:
    picture, masks = _drawing()
    trunk = trunk_of(picture, _parts(masks, reading), "left")
    assert trunk is not None
    root_x, root_y = trunk.root
    # Its root is at the foot of the head, its tip near the ground, ahead of the front legs.
    assert 100 < root_x < 160 and 190 < root_y < 250
    tip_x, tip_y = trunk.spine[-1]
    assert tip_y > 340 and tip_x < LEGS[0][0]
    assert 120 < trunk.length < 200
    assert 10 < trunk.reach < 35


def test_a_trunk_read_as_a_fifth_leg_no_longer_stops_the_walk() -> None:
    picture, masks = _drawing()
    found = _parts(masks, "leg")
    assert build_bending_rig(picture, "legs", found, PAPER, "left")[1] == "LEG_COUNT"
    rig, status = build_bending_rig(
        picture, "legs", head_limb_relabelled(picture, found), PAPER, "left",
    )
    assert status == "ok" and rig is not None and rig.leg_count == 4


def test_an_animal_without_a_trunk_is_left_as_it_is() -> None:
    picture, masks = _drawing(trunk=False)
    found = _parts(masks, "free")
    assert trunk_of(picture, found, "left") is None
    assert head_limb_relabelled(picture, found) == found
    elephant, its_masks = _drawing()
    assert trunk_of(elephant, _parts(its_masks, "head"), "front") is None


def test_as_drawn_the_trunk_rig_shows_the_drawing() -> None:
    rig, trunk, rigged = _rigged()
    before = rig.walking(None, 0.0)
    after = rigged.walking(None, 0.0)
    pad = rigged.pad - rig.pad
    after = after.crop((pad, pad, pad + before.width, pad + before.height))
    differ = ImageChops.difference(before.convert("RGBA"), after.convert("RGBA")).convert("L")
    moved = sum(differ.point([0] * 40 + [1] * 216).histogram()[1:])
    # Only the soft edge of the strokes is sampled again.
    assert moved < 0.01 * trunk.mask.histogram()[255] + 60


POSES = {
    "sway": TrunkPose(sway=9), "wave": TrunkPose(sway=-22), "down": TrunkPose(down=1),
    "mouth": TrunkPose(mouth=1), "raised": TrunkPose(raised=1),
    "drinking": TrunkPose(down=0.4, mouth=0.6),
}


@pytest.mark.parametrize("name", list(POSES))
def test_in_every_pose_the_trunk_stays_joined_to_the_head(name: str) -> None:
    _rig, trunk, rigged = _rigged()
    frame = with_trunk_pose(rigged, trunk, POSES[name]).walking(None, 0.0)
    shown = components(_solid(frame))
    largest = max(piece.area for piece in shown)
    # One drawing: no torn-off piece of trunk anywhere.
    assert sum(piece.area for piece in shown if piece.area < largest) < 40
    # It keeps its stroke: as many trunk pixels as drawn, give or take the bend.
    still = rigged.walking(None, 0.0)
    assert abs(_solid(frame).histogram()[255] - _solid(still).histogram()[255]) < (
        0.12 * trunk.mask.histogram()[255]
    )


def test_every_pose_is_the_same_size() -> None:
    _rig, trunk, rigged = _rigged()
    sizes = {
        with_trunk_pose(rigged, trunk, pose).walking(None, 0.0).size for pose in POSES.values()
    }
    assert len(sizes) == 1


def test_the_poses_go_where_they_say() -> None:
    _rig, trunk, _rigged_ = _rigged()
    root_x, root_y = trunk.root
    drawn_tip = trunk.spine[-1]
    down = trunk.bent_spine(TrunkPose(down=1))[-1]
    raised = trunk.bent_spine(TrunkPose(raised=1))[-1]
    mouth = trunk.bent_spine(TrunkPose(mouth=1))[-1]
    swayed = [trunk.bent_spine(TrunkPose(sway=side * 9))[-1] for side in (-1, 1)]
    # Facing left: ahead is to the left. Reaching down, it never goes below the ground.
    assert down[1] <= trunk.sole and down[1] > root_y + 0.6 * trunk.length
    # Lifted, the tip is above the root.
    assert raised[1] < root_y
    # Curled to the mouth, the tip comes back under the head, behind its root, and up.
    assert mouth[0] > root_x and mouth[1] < drawn_tip[1] - 0.3 * trunk.length
    # A sway moves the tip both ways.
    assert swayed[0][0] - drawn_tip[0] > 5 and drawn_tip[0] - swayed[1][0] > 5
    # The root itself never moves.
    for pose in (*POSES.values(),):
        start = trunk.bent_spine(pose)[0]
        assert math.dist(start, trunk.root) < 1e-6


def test_lying_down_keeps_it_with_the_body() -> None:
    _rig, trunk, rigged = _rigged()
    pose = trunk_pose((), 0.0, seconds=0.0, lain=1.0)
    assert pose.raised > 0.3
    frame = with_trunk_pose(rigged, trunk, pose).lying(0.9)
    assert frame.getchannel("A").getbbox() is not None


@pytest.mark.parametrize(
    ("text", "told"),
    [
        ("Voi hút nước bằng vòi rồi đưa vào miệng.", ("drink", "mouth")),
        ("Bông vẫy vòi đi về.", ("wave",)),
        ("Bông giơ vòi lên cao.", ("raise",)),
        ("Bông phun nước mát.", ("spray",)),
        ("Bông không uống nước.", ()),
        ("Bông đi tìm nước uống.", ()),
        ("Voi có tai to phe phẩy cho mát.", ()),
    ],
)
def test_the_words_tell_the_trunk_what_to_do(text: str, told: tuple[str, ...]) -> None:
    assert trunk_gestures_of(text) == told


def test_drinking_reaches_down_then_brings_it_to_the_mouth() -> None:
    beats = (Beat("Voi hút nước bằng vòi rồi đưa vào miệng.", 1000, 5000, kind="FACT", part="vòi"),)
    spans = trunk_spans(beats, 8000)
    # One movement: down to the water, then up to the mouth, with no return to rest between.
    assert [name for _s, _e, name in spans] == ["drink"]
    start, end, _ = spans[0]
    poses = [trunk_pose(spans, start + share * (end - start), seconds=1.0)
             for share in (0.4, 0.62, 0.68, 0.85)]
    assert poses[0].down > 0.8 and poses[0].mouth < 0.1
    assert all(pose.down + pose.mouth > 0.7 for pose in poses)
    assert poses[3].mouth > 0.8
    # A clause that points at another part moves nothing.
    other = (Beat("Bông hút nước.", 0, 2000, kind="FACT", part="tai"),)
    assert trunk_spans(other, 8000) == ()


def test_walking_sways_it_with_the_steps_and_standing_slowly() -> None:
    walking = [trunk_pose((), 0.0, seconds=0.0, step=step).sway for step in (0.3, 0.9)]
    assert walking[0] > 5 and walking[1] < -5
    standing = [abs(trunk_pose((), 0.0, seconds=s).sway) for s in (0.0, 0.65, 1.3, 1.95)]
    assert 0 < max(standing) <= 4.0 + 1e-6


def test_while_it_walks_a_wave_plays_but_drinking_waits() -> None:
    spans = ((0, 4000, "wave"), (4000, 8000, "drink"))
    walking = trunk_pose(spans, 2000, seconds=2.2, step=0.4, still=0.0)
    assert abs(walking.sway) > 12
    assert trunk_pose(spans, 5500, seconds=5.5, step=0.4, still=0.0).down == 0.0
    assert trunk_pose(spans, 5500, seconds=5.5).down > 0.8


def test_a_strip_of_outline_left_between_parts_is_no_trunk() -> None:
    picture, masks = _drawing(trunk=False)
    # The body's mask stops short of its outline: a thin ring of stroke is left over, joined
    # to the head, and held by the body and the legs all along.
    masks["body"] = Image.new("L", SIZE, 0)
    ImageDraw.Draw(masks["body"]).ellipse((206, 116, 524, 294), fill=255)
    assert trunk_of(picture, _parts(masks, "free"), "left") is None
