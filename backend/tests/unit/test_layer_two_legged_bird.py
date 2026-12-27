import hashlib
import math
from pathlib import Path

import pytest
from PIL import Image, ImageChops, ImageDraw

from sketch2life.domain.layer_scene import LayerScene
from sketch2life.domain.layer_stage import Stage
from sketch2life.infrastructure.story_video.layers.core.art import SubjectArt
from sketch2life.infrastructure.story_video.layers.core.bend import BIRD_WALK, BendingRig
from sketch2life.infrastructure.story_video.layers.core.cutout import components
from sketch2life.infrastructure.story_video.layers.core.parts import PartMask
from sketch2life.infrastructure.story_video.layers.core.setting import setting_for
from sketch2life.infrastructure.story_video.layers.scene.renderer import LayerRenderer

PAPER = (251, 246, 230)
FEET = ((230, 121, 39), (164, 76, 35))
SIZE = (640, 360)
SCENE = LayerScene(6000, "travel", "none", ())


def _drawing(kind: str, *, facing: str = "right") -> tuple[SubjectArt, list[PartMask]]:
    picture = Image.new("RGBA", (222, 160))
    draw = ImageDraw.Draw(picture)
    ink = "#4c3936"
    short = kind == "duck"
    sole = 128 if short else 151
    hints = []
    for index, (x, colour) in enumerate(zip((91, 135), FEET, strict=True)):
        width = 4 if kind == "thin" else 7
        ankle = x - 3 + index * 5
        draw.line((x, 103, ankle, sole - 3), fill=colour, width=width)
        if short:
            draw.polygon(((ankle - 5, sole - 6), (ankle + 11, sole - 4),
                          (ankle + 14, sole), (ankle - 7, sole)), fill=colour)
        else:
            for tip, down in ((-8, 0), (13, 0), (18, -3)):
                draw.line((ankle, sole - 6, ankle + tip, sole + down), fill=colour, width=3)
        hint = Image.new("L", picture.size)
        ImageDraw.Draw(hint).rectangle((x - 8, 107, x + 8, sole - 1), fill=255)
        hints.append(PartMask("leg", hint))
    if kind == "touching":
        draw.line((96, sole - 2, 135, sole - 2), fill=FEET[0], width=3)
    draw.polygon(((69, 91), (25, 55), (16, 65), (40, 99), (21, 88),
                  (25, 101), (63, 110)), fill="#976668", outline=ink, width=3)
    draw.ellipse((43, 56, 176, 115), fill="#ffcd62", outline=ink, width=3)
    draw.ellipse((135, 28, 186, 90), fill="#ffcd62", outline=ink, width=3)
    if not short:
        draw.polygon(((143, 35), (140, 22), (151, 27), (156, 17), (163, 28),
                      (172, 22), (177, 37)), fill="#ce5850", outline=ink)
    draw.polygon(((181, 44), (215, 50), (182, 61)), fill="#ee8b43", outline=ink, width=2)
    draw.ellipse((167, 40, 173, 46), fill=ink)
    for y in range(60, 111, 4):
        for x in range(49 + y % 7, 169, 8):
            if picture.getpixel((x, y))[:3] == (255, 205, 98):
                draw.line((x, y, x + 3, y - 1), fill="#edaa5c")
    draw.ellipse((62, 73, 143, 103), fill="#e29b52", outline=ink, width=2)
    for y in range(81, 99, 4):
        draw.line((81 + y % 9, y, 128 - y % 11, y - 5), fill="#f2b86a", width=2)
    bounds = picture.getbbox()
    picture = picture.crop(bounds)
    hints = [PartMask(part.concept, part.mask.crop(bounds)) for part in hints]
    if facing == "left":
        picture = picture.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        hints = [PartMask(part.concept, part.mask.transpose(Image.Transpose.FLIP_LEFT_RIGHT))
                 for part in hints]
    return SubjectArt(picture, paper=PAPER), hints


def _renderer(
    kind: str, facing: str = "right", *, family: str = BIRD_WALK, missing_leg: bool = False,
) -> LayerRenderer:
    art, masks = _drawing(kind, facing=facing)
    return LayerRenderer(art, size=SIZE, fps=24, family=family, facing=facing, bird=True,
                         masks=masks[:1] if missing_leg else masks)


def _setting(facing: str):
    return setting_for(Stage("farm", action="cross"), 1, SIZE, key="bird-rig", facing=facing)


def _colour_mask(layer: Image.Image, colour: tuple[int, int, int]) -> Image.Image:
    red, green, blue, alpha = layer.split()
    match = alpha.point(lambda a: 255 if a > 180 else 0)
    for channel, value in zip((red, green, blue), colour, strict=True):
        match = ImageChops.darker(
            match, channel.point(lambda p, value=value: 255 if abs(p - value) <= 4 else 0)
        )
    return match


def _foot(layer: Image.Image, colour: tuple[int, int, int]) -> tuple[float, int]:
    match = _colour_mask(layer, colour)
    _, _, _, bottom = match.getbbox()
    left, _, right, _ = match.crop((0, bottom - 3, layer.width, bottom)).getbbox()
    return (left + right) / 2, bottom


@pytest.mark.parametrize(
    ("kind", "facing"), [("duck", "right"), ("duck", "left"), ("thin", "left"), ("toes", "right")],
)
def test_bird_walk_owns_both_complete_legs_and_plants_them(kind, facing):
    renderer = _renderer(kind, facing)
    scene, frame_count = renderer._ready(SCENE, _setting(facing), start_ms=0)
    rig = renderer._rig
    assert isinstance(rig, BendingRig) and rig.leg_count == 2 and rig.gait == (0, 1)
    subject = renderer._subject
    rest = rig.walking(None, 0).crop((rig.pad, rig.pad, rig.pad + subject.width,
                                      rig.pad + subject.height))
    assert rest.getchannel("A").tobytes() == subject.getchannel("A").tobytes()
    assert max(high for _, high in ImageChops.difference(
        rest.convert("RGBa"), subject.convert("RGBa")
    ).getextrema()) <= 1
    for piece in rig.pieces:
        left, top = piece.origin
        original = subject.crop((left, top, left + piece.image.width, top + piece.image.height))
        original.putalpha(piece.image.getchannel("a"))
        assert piece.image.tobytes() == original.convert("RGBa").tobytes()
    cut = min(piece.origin[1] for piece in rig.pieces)
    assert rig.base.getchannel("A").crop((0, cut, subject.width, subject.height)).getbbox() is None
    assert rig.base.crop((0, 0, subject.width, cut)).tobytes() == subject.crop(
        (0, 0, subject.width, cut)
    ).tobytes()

    assert renderer._stage_walk is not None
    start, walk = renderer._stage_walk
    order = FEET if facing == "right" else FEET[::-1]
    planted: dict[tuple[int, float], list[float]] = {}
    lifts = [0, 0]
    checks = [0, 0]
    ground = [set(), set()]
    top_rows = set()
    for tick in range(frame_count if kind == "duck" else 90):
        seconds = tick / 24
        layer, x, y, _ = renderer._pose(scene, start + 1000 * seconds, 1)
        alpha = layer.getchannel("A")
        assert len(components(alpha)) == 1
        left, top, right, bottom = alpha.getbbox()
        assert x + left >= 0.05 * SIZE[0] and x + right <= 0.95 * SIZE[0]
        assert y + top >= 0.05 * SIZE[1] and y + bottom <= 0.95 * SIZE[1]
        if kind == "duck":
            assert 0 < left < right < layer.width and 0 < top < bottom < layer.height
        top_rows.add(y + top)
        for i, colour in enumerate(order):
            offset, lift = walk.foot(i, seconds)
            if lift:
                assert walk.foot(1 - i, seconds)[1] == 0
                lifts[i] += 1
                continue
            foot_x, foot_y = _foot(layer, colour)
            ground[i].add(foot_y + y)
            stance = planted.setdefault((i, offset), [])
            checks[i] += bool(stance)
            stance.append(foot_x + x)
            assert max(stance) - min(stance) <= 2
    assert min(lifts) >= 6 and min(checks) >= 8
    assert all(max(rows) - min(rows) <= 1 for rows in ground)
    if kind == "duck":
        assert walk.distance == pytest.approx(105.253, abs=.001)
        assert max(step.end - step.start for leg in walk.steps for step in leg) == pytest.approx(
            13.854, abs=.001,
        )
    else:
        assert 0 < max(top_rows) - min(top_rows) <= 2


def _landmark(layer: Image.Image, colour: tuple[int, int, int]) -> tuple[float, float]:
    parts = components(_colour_mask(layer, colour))
    count = sum(part.area for part in parts)
    x = sum(part.area * part.centre[0] for part in parts) / count + .5
    y = sum(part.area * part.centre[1] for part in parts) / count + .5
    return x, y


@pytest.mark.parametrize("facing", ["right", "left"])
def test_duck_body_rocks_and_bobs_with_alternating_steps(facing):
    renderer = _renderer("duck", facing)
    scene, _ = renderer._ready(SCENE, _setting(facing), start_ms=0)
    rig = renderer._rig
    assert isinstance(rig, BendingRig)
    assert renderer._stage_walk is not None
    start, walk = renderer._stage_walk
    px = rig.pad + sum(leg.pivot[0] for leg in rig.pieces) / 2
    py = rig.pad + sum(leg.pivot[1] for leg in rig.pieces) / 2
    collars = []
    for leg in rig.pieces:
        seam = leg.image.getchannel("a").crop((0, 0, leg.image.width, 1))
        ink = max(components(seam), key=lambda part: part.area)
        collars.append((rig.pad + leg.origin[0] + ink.centre[0] + .5, rig.pad + leg.origin[1] + .5))

    rest, _, rest_y, _ = renderer._pose(scene, start, 1)
    rest_beak = _landmark(rest, (238, 139, 67))
    rest_tail = _landmark(rest, (151, 102, 104))
    rest_angle = math.atan2(rest_beak[1] - rest_tail[1], rest_beak[0] - rest_tail[0])
    angles = []
    rises = []
    for tick in range(48):
        seconds = tick / 24
        layer, _, y, _ = renderer._pose(scene, start + 1000 * seconds, 1)
        bx, by = _landmark(layer, (238, 139, 67))
        tx, ty = _landmark(layer, (151, 102, 104))
        angle = math.remainder(math.atan2(by - ty, bx - tx) - rest_angle, math.tau)
        angles.append(math.degrees(angle))
        sine, cosine = math.sin(angle), math.cos(angle)
        tilted_beak_y = py + (rest_beak[0] - px) * sine + (rest_beak[1] - py) * cosine
        rises.append(rest_y + tilted_beak_y - y - by)
        lifts = [walk.foot(i, seconds)[1] for i in range(2)]
        if max(lifts) >= .8:
            assert 4 <= math.degrees(angle) * (1 if lifts[0] > lifts[1] else -1) <= 7
        for cx, cy in collars:
            for dy in (-1, 0, 1):
                u, v = cx - px, cy + dy - py
                sample = (
                    math.floor(px + u * cosine - v * sine),
                    math.floor(py + u * sine + v * cosine),
                )
                assert layer.getpixel(sample)[3] >= 230
    assert -7 <= min(angles) <= -4
    assert 4 <= max(angles) <= 7
    assert 5 <= max(rises) - min(rises) <= 7


@pytest.mark.parametrize(("kind", "facing", "digest"), [
    ("thin", "right", "fd2f10060ab9d67c01cd960f1ac3260c0f9010eef7aac755a57c55a5491a053e"),
    ("thin", "left", "a67100485d04902b3ebc022a9b8cfa77b282f3861fc231e7d8edbaac8e0759a2"),
    ("toes", "right", "b5f664193e281241f086e936ff5d65a68e64158902d309f8a5cc5af8a5e0261c"),
    ("toes", "left", "a99d6f93917658b4eab8f335c3b5b8c78c10367c4cfb91d38e6bd9c08b3db0a9"),
])
def test_chicken_frames_match_head_before_waddle(kind, facing, digest):
    renderer = _renderer(kind, facing)
    pixels = hashlib.sha256()
    for frame in renderer.frames(SCENE, _setting(facing)):
        pixels.update(frame.tobytes())
    assert pixels.hexdigest() == digest


@pytest.mark.parametrize(("kind", "missing_leg"), [("touching", False), ("duck", True)])
def test_unsafe_bird_cut_moves_the_whole_drawing(kind, missing_leg):
    renderer = _renderer(kind, missing_leg=missing_leg)
    scene, _ = renderer._ready(SCENE, _setting("right"), start_ms=0)
    assert renderer.report.rig == "UNSAFE_BIRD_LEGS"
    first, x0, _, _ = renderer._pose(scene, 0, 1)
    second, x1, _, _ = renderer._pose(scene, 3000, 1)
    assert first.tobytes() == second.tobytes() == renderer._subject.tobytes()
    assert x1 > x0


def write_comparison(path: Path) -> None:
    """Replay three accepted cuts and the touching case through the frame renderer."""

    picks = (0, 24, 27, 30, 36, 51)
    tile = (256, 144)
    rows = (("duck", None), ("duck", BIRD_WALK), ("thin", BIRD_WALK),
            ("toes", BIRD_WALK), ("touching", BIRD_WALK))
    sheet = Image.new("RGB", (len(picks) * tile[0], len(rows) * (tile[1] + 20)), "#fdf9ee")
    pen = ImageDraw.Draw(sheet)
    for row, (kind, family) in enumerate(rows):
        renderer = _renderer(kind, family=family)
        top = row * (tile[1] + 20)
        label = "whole-drawing baseline" if family is None else renderer.report.rig
        pen.text((8, top + 3), f"{kind} | {label}", fill="#402d22")
        for tick, frame in enumerate(renderer.frames(SCENE, _setting("right"))):
            if tick in picks:
                left = picks.index(tick) * tile[0]
                sheet.paste(frame.resize(tile, Image.Resampling.LANCZOS), (left, top + 20))
                pen.text((left + 6, top + 24), f"{tick / 24:.2f}s", fill="#402d22")
            if tick == picks[-1]:
                break
    path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(path)
