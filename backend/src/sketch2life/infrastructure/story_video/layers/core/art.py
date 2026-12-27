"""The subject of a drawing as its own layer. Every pixel of it comes from the drawing."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Final

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps

from sketch2life.infrastructure.story_video.layers.core.parts import PartMask

_INK_DISTANCE: Final = 28  # how far from the paper colour a pixel must be to count as drawn
_MIN_SHARE: Final = 0.005  # less drawn area than this is no subject
_CLOSE_SIZE: Final = 7  # joins the gaps of a crayon outline before its inside is filled
_MARGIN: Final = 0.06  # of the subject's longer side, on every side of what a model is shown
_PAPER_EDGE_COVERAGE: Final = 0.8
_PIGMENT_SPREAD: Final = 30  # between a pixel's channels: crayon colour, not grey paper shade
_ATTACHED_LEAST: Final = 0.002  # of the selected subject: a smaller left-out patch is a speck
_ATTACHED_WIDEST: Final = 0.9  # of the picture's width: a wider patch is ground or a frame
_GROUND_SPAN: Final = 0.3  # of the picture's width, and
_GROUND_FLAT: Final = 4  # times wider than tall: a left-out patch like that is the ground
_HELD_MOST: Final = 0.55  # of the photo mask: a dark outline holding less is only a part
_PATCH_CORE: Final = 9  # a left-out coloured patch is at least this thick somewhere
_BIRD_BODY_ROW: Final = 0.22  # of the width: a row covered this far is the body, not legs
_WING_INSIDE: Final = 0.05  # of the width: a wing lies this far inside the outline
_WING_JOIN: Final = 0.012  # of the width: strokes of a wing this near are one wing
_WING_LEAST: Final = 0.12  # of the width: a wing is at least this long
_DEEP_RED_GREEN: Final = 90  # below this green a red stroke is red, not an orange outline
_SCRIBBLE_JOIN: Final = 0.035  # of the width: loose strokes this near are one coloured body
_SCRIBBLE_BODY: Final = 0.05  # of the width: a body is at least this thick; a stroke is not
_SCRIBBLE_EDGE: Final = 0.02  # of the width: at the body's edge only gaps this narrow are closed
_SCRIBBLE_TORN: Final = 0.06  # of the scribbled body: the photo mask misses or adds this much


@dataclass(frozen=True, slots=True)
class SubjectArt:
    image: Image.Image  # RGBA, cropped to the subject
    whole_card: bool = False  # no subject was found: the whole drawing is moved as one card
    paper: tuple[int, int, int] = (255, 255, 255)  # the colour the subject was drawn on


def _paper_colour(picture: Image.Image) -> tuple[int, int, int]:
    """The most common colour along the border."""

    width, height = picture.size
    edge = max(2, min(width, height) // 50)
    strips = (
        (0, 0, width, edge),
        (0, height - edge, width, height),
        (0, 0, edge, height),
        (width - edge, 0, width, height),
    )
    channels = []
    for band in range(3):
        values: list[int] = []
        for box in strips:
            histogram = picture.crop(box).getchannel(band).histogram()
            values = [a + b for a, b in zip(values or [0] * 256, histogram, strict=True)]
        half, seen = sum(values) / 2, 0
        for level, count in enumerate(values):
            seen += count
            if seen >= half:
                channels.append(level)
                break
    return channels[0], channels[1], channels[2]


_CLEAN_PAPER: Final = 236  # paper at least this light in every channel is left as it is
_PAPER_TONE: Final = (246, 242, 232)  # what paper inside a subject becomes: natural, not bare white
_CRAYON_LIFT: Final = 0.6  # how much of the paper's brightening the crayon gets (0 none, 1 all)
_PAPER_NEAR: Final = 32  # colours this close to the paper are paper; pigment stays untouched
_PAPER_GREY: Final = 24  # the most a paper pixel's channels differ from one another
_OUTLINE_CLOSE: Final = 0.06  # of the subject's size: a broken outline closes over this
_CLOSE_PIXELS: Final = 9  # the closing is worked out at a size where it is this many pixels
_HOLE_CORE: Final = 7  # ... and a hole is the body's only if it is thicker than this there


def paper_lifted(
    subject: Image.Image, paper: tuple[int, int, int],
) -> tuple[Image.Image, tuple[int, int, int]]:
    """``subject`` with the paper inside it as white as it was on the table, and ``paper`` lifted
    the same way.

    A photo under room light makes the white paper grey or blue, and the crayon duller, and the
    paper's tint shows as a fill inside the drawing once it is cut out. The tint is taken out of
    the whole picture, so every crayon stroke keeps its hue and its strength; pixels near the
    paper's own colour take a natural paper tone, fading out with distance.
    """

    picture = subject.convert("RGBA")
    sample = picture.copy()
    sample.thumbnail((200, 200))
    seen = [
        (red, green, blue) for red, green, blue, alpha in sample.getdata()
        if alpha == 255 and max(red, green, blue) - min(red, green, blue) <= _PAPER_GREY
        and min(red, green, blue) > 120
    ]
    if len(seen) < 0.05 * sample.width * sample.height:
        return subject, paper
    middle = tuple(sorted(pixel[band] for pixel in seen)[len(seen) // 2] for band in range(3))
    if min(middle) >= _CLEAN_PAPER:
        return subject, paper
    rgb = picture.convert("RGB")
    difference = ImageChops.difference(rgb, Image.new("RGB", rgb.size, middle))
    red, green, blue = difference.split()
    near = ImageChops.lighter(ImageChops.lighter(red, green), blue).point(
        lambda value: max(0, round(255 * (1 - value / _PAPER_NEAR)))
    )
    # The photo's tint is taken out of the whole drawing (each channel as far as the paper
    # needs to come to its own tone), but the crayon is lifted only a little in brightness, so
    # its colour keeps its strength. The paper itself, and its blotches of a bluer or greyer
    # shade, take the natural tone of paper by their lightness, its grain kept.
    gains = [tone / max(1, level) for tone, level in zip(_PAPER_TONE, middle, strict=True)]
    overall = 0.299 * gains[0] + 0.587 * gains[1] + 0.114 * gains[2]
    lift = overall ** _CRAYON_LIFT / overall
    balanced = Image.merge("RGB", [
        band.point([min(255, round(value * gain * lift)) for value in range(256)])
        for band, gain in zip(rgb.split(), gains, strict=True)
    ])
    level = 0.299 * middle[0] + 0.587 * middle[1] + 0.114 * middle[2]
    light = rgb.convert("L")
    toned = Image.merge("RGB", [
        light.point([min(255, round(value * tone / max(1.0, level))) for value in range(256)])
        for tone in _PAPER_TONE
    ])
    result = Image.composite(toned, balanced, near).convert("RGBA")
    result.putalpha(picture.getchannel("A"))
    weight = max(0.0, 1 - max(abs(a - b) for a, b in zip(paper, middle, strict=True)) / _PAPER_NEAR)
    lifted_paper = tuple(
        round(value + weight * (tone - value))
        for value, tone in zip(paper, _PAPER_TONE, strict=True)
    )
    return result, (lifted_paper[0], lifted_paper[1], lifted_paper[2])


def outline_filled(mask: Image.Image) -> Image.Image:
    """``mask`` (255 on the subject) with the paper inside its outline taken in too: where a
    faint or broken line (along a belly, say) let the paper inside run out, the opening is shut
    as a closing of ``_OUTLINE_CLOSE`` of its size would shut it, and what is then enclosed is
    the subject's. A gap wider than that, between legs, stays open.
    """

    solid = mask.point(lambda value: 255 if value >= 128 else 0)
    box = solid.getbbox()
    if box is None:
        return mask
    reach = _OUTLINE_CLOSE * max(box[2] - box[0], box[3] - box[1])
    share = min(1.0, _CLOSE_PIXELS / max(reach, 1.0))  # the closing is worked out smaller
    small = solid.resize(
        (max(1, round(solid.width * share)), max(1, round(solid.height * share))),
        Image.Resampling.BILINEAR,
    ).point(lambda value: 255 if value >= 128 else 0)
    size = max(3, round(reach * share)) | 1
    grown = ImageOps.expand(small, border=size, fill=0)
    closed = grown.filter(ImageFilter.MaxFilter(size)).filter(ImageFilter.MinFilter(size))
    bridges = ImageChops.subtract(closed, grown).crop(
        (size, size, size + small.width, size + small.height)
    ).resize(solid.size, Image.Resampling.BILINEAR).point(lambda value: 255 if value >= 64 else 0)
    barrier = ImageOps.expand(ImageChops.lighter(solid, bridges), border=1, fill=0)
    ImageDraw.floodfill(barrier, (0, 0), 128)
    inside = barrier.point(lambda value: 0 if value == 128 else 255).crop(
        (1, 1, 1 + mask.width, 1 + mask.height)
    )
    holes = ImageChops.subtract(inside, solid)
    # Only a body's worth of paper: a hole with a thick middle (a belly), not the thin gaps
    # between strokes that stand out from it (whiskers, rays), which stay open.
    shut = closed.copy()
    ImageDraw.floodfill(shut, (0, 0), 128)
    core = ImageChops.subtract(shut.point(lambda value: 0 if value == 128 else 255), grown)
    core = core.filter(ImageFilter.MinFilter(_HOLE_CORE)).crop(
        (size, size, size + small.width, size + small.height)
    )
    kept = holes.copy()
    for y in range(core.height):
        for x in range(core.width):
            if core.getpixel((x, y)):
                at = (min(round(x / share), mask.width - 1), min(round(y / share), mask.height - 1))
                if kept.getpixel(at) == 255:
                    ImageDraw.floodfill(kept, at, 200)
    body = kept.point(lambda value: 255 if value == 200 else 0)
    return ImageChops.lighter(mask, body)


def drawn_mask(drawing: Image.Image) -> Image.Image:
    """255 where something is drawn on the paper, the small gaps of crayon strokes joined."""

    picture = drawing.convert("RGB")
    difference = ImageChops.difference(
        picture, Image.new("RGB", picture.size, _paper_colour(picture))
    )
    red, green, blue = difference.split()
    ink = ImageChops.lighter(ImageChops.lighter(red, green), blue)
    ink = ink.point(lambda value: 255 if value > _INK_DISTANCE else 0)
    return ink.filter(ImageFilter.MaxFilter(_CLOSE_SIZE)).filter(
        ImageFilter.MinFilter(_CLOSE_SIZE)
    )


def paper_mask(drawing: Image.Image) -> Image.Image:
    """255 where the subject is: drawn pixels and whatever a closed outline holds.

    The floor used when no segmentation mask exists; it expects a drawing on plain paper.
    """

    picture = drawing.convert("RGB")
    closed = drawn_mask(picture)
    framed = Image.new("L", (picture.width + 2, picture.height + 2), 0)
    framed.paste(closed, (1, 1))
    ImageDraw.floodfill(framed, (0, 0), 128)  # the paper reachable from outside
    filled = framed.crop((1, 1, picture.width + 1, picture.height + 1))
    return filled.point(lambda value: 0 if value == 128 else 255)


def grown_crop(
    drawing: Image.Image, box: tuple[float, float, float, float],
    crop: tuple[int, int, int, int], bounds: tuple[int, int, int, int],
) -> tuple[int, int, int, int]:
    """``crop`` widened to the whole of each drawn shape that mostly lies in the subject's ``box``.

    A model box that holds only part of a drawing would otherwise cut the outline open, and the
    body behind the cut is lost. ``box`` and ``crop`` are in pixels of ``drawing``.
    """

    from sketch2life.infrastructure.story_video.layers.core.cutout import (
        _labelled,
        _measured,
        _painted,
    )

    sample = drawing.crop(bounds).convert("RGB")
    full_width, full_height = sample.size
    sample.thumbnail((800, 800))
    sx, sy = sample.width / full_width, sample.height / full_height
    inside = (round((box[0] - bounds[0]) * sx), round((box[1] - bounds[1]) * sy),
              round((box[2] - bounds[0]) * sx), round((box[3] - bounds[1]) * sy))
    grown = crop
    for runs in _labelled(drawn_mask(sample)):
        part = _measured(runs)
        x1, y1, x2, y2 = part.box
        # A shape that spans the picture is a ground line, a frame or a photo's background.
        if x2 - x1 > 0.9 * sample.width or y2 - y1 > 0.9 * sample.height:
            continue
        held = sum(_painted(sample.size, runs).crop(inside).histogram()[128:])
        if held < 0.35 * part.area:
            continue
        grown = (
            min(grown[0], max(bounds[0], bounds[0] + int(x1 / sx) - 2)),
            min(grown[1], max(bounds[1], bounds[1] + int(y1 / sy) - 2)),
            max(grown[2], min(bounds[2], bounds[0] + round(x2 / sx) + 2)),
            max(grown[3], min(bounds[3], bounds[1] + round(y2 / sy) + 2)),
        )
    return grown


def photo_paper_bounds(drawing: Image.Image) -> tuple[int, int, int, int]:
    """Find a large light paper region in a photograph, conservatively falling back to the image."""
    from sketch2life.infrastructure.story_video.layers.core.cutout import components

    sample = drawing.convert("RGB")
    sample.thumbnail((400, 400))
    light = Image.new("L", sample.size)
    light.putdata([255 if min(pixel) >= 145 and max(pixel) - min(pixel) < 55 else 0
                   for pixel in sample.getdata()])
    closed = light.filter(ImageFilter.MaxFilter(7)).filter(ImageFilter.MinFilter(7))
    found = components(closed)
    if not found:
        return (0, 0, *drawing.size)
    largest = max(found, key=lambda part: part.area)
    if largest.area < sample.width * sample.height * 0.3:
        return (0, 0, *drawing.size)
    x1, y1, x2, y2 = largest.box
    # A bright patch of wood can join the paper in a few rows. Require sustained
    # coverage across a side before treating it as part of the sheet.
    paper = light.crop(largest.box)
    for axis, projection in enumerate(((paper.width, 1), (1, paper.height))):
        spans = paper.resize(projection, Image.Resampling.BOX).tobytes()
        strong = [
            index for index, share in enumerate(spans) if share >= 255 * _PAPER_EDGE_COVERAGE
        ]
        if not strong:
            continue
        if axis == 0:
            x1, x2 = x1 + strong[0], x1 + strong[-1] + 1
        else:
            y1, y2 = y1 + strong[0], y1 + strong[-1] + 1
    bounds = (
        round(x1 * drawing.width / sample.width),
        round(y1 * drawing.height / sample.height),
        round(x2 * drawing.width / sample.width),
        round(y2 * drawing.height / sample.height),
    )
    if bounds[2] - bounds[0] < drawing.width * 0.5 or bounds[3] - bounds[1] < drawing.height * 0.5:
        return (0, 0, *drawing.size)
    return bounds


def photo_subject_mask(drawing: Image.Image) -> Image.Image:
    """Separate marks from slowly varying paper illumination before filling outlines."""
    picture = drawing.convert("RGB")
    background = picture.filter(ImageFilter.GaussianBlur(max(8, min(picture.size) // 25)))
    differences = ImageChops.difference(picture, background).split()
    contrast = ImageChops.lighter(ImageChops.lighter(*differences[:2]), differences[2])
    ink = contrast.point(lambda value: 255 if value > 40 else 0)
    ink = ink.filter(ImageFilter.MaxFilter(_CLOSE_SIZE)).filter(ImageFilter.MinFilter(_CLOSE_SIZE))
    framed = Image.new("L", (picture.width + 2, picture.height + 2), 0)
    framed.paste(ink, (1, 1))
    ImageDraw.floodfill(framed, (0, 0), 128)
    return framed.crop((1, 1, picture.width + 1, picture.height + 1)).point(
        lambda value: 0 if value == 128 else 255
    )


def _has_pale_body(
    sample: Image.Image, fallback: Image.Image, within: Image.Image | None = None,
) -> bool:
    """Whether much of the subject is bare paper. ``within`` is what the dark outline holds:
    paper that the photo mask only closed in between the legs and the grass is not the body.
    """

    probe = sample.copy()
    probe.thumbnail((200, 200))
    # Ignore the photo mask's fringe, where even a solid drawing can include paper.
    core = fallback.convert("L").resize(probe.size, Image.Resampling.NEAREST).filter(
        ImageFilter.MinFilter(7)
    )
    if within is not None:
        core = ImageChops.darker(core, within.resize(probe.size, Image.Resampling.NEAREST))
    core_area = sum(core.histogram()[128:])
    if not core_area:
        return False
    red, green, blue = probe.split()
    low = ImageChops.darker(ImageChops.darker(red, green), blue)
    high = ImageChops.lighter(ImageChops.lighter(red, green), blue)
    bright = low.point(lambda value: 255 if value >= 165 else 0)
    neutral = ImageChops.subtract(high, low).point(lambda value: 255 if value <= 25 else 0)
    pale_core = ImageChops.darker(core, ImageChops.darker(bright, neutral))
    pale_area = sum(pale_core.histogram()[128:])
    return pale_area >= core_area * 0.20


def _attached_yellow_fill(
    sample: Image.Image,
    blurred: Image.Image,
    fallback: Image.Image,
    selected: Image.Image,
    close: int,
) -> Image.Image:
    from sketch2life.infrastructure.story_video.layers.core.cutout import (
        _labelled,
        _painted,
        binary,
    )

    paper_red, paper_green, paper_blue = _paper_colour(sample)
    paper_yellow = max(0, min(paper_red, paper_green) - paper_blue - abs(paper_red - paper_green))

    def yellowness(picture: Image.Image) -> Image.Image:
        red, green, blue = picture.split()
        return ImageChops.subtract(
            ImageChops.subtract(ImageChops.darker(red, green), blue),
            ImageChops.difference(red, green),
        )

    local_yellow = yellowness(blurred)
    strong = local_yellow.point(lambda value: 255 if value > paper_yellow + 45 else 0)
    strong = ImageChops.subtract(strong, selected)
    attached = Image.new("L", sample.size)
    if strong.getbbox() is None:
        return attached

    # Use the photo mask to bound the recovery. A wider average bridges paper
    # gaps in the crayon fill, and the paper-relative threshold rejects tint.
    warm = yellowness(sample).point(lambda value: max(0, value - paper_yellow - 6))
    faint = warm.filter(ImageFilter.GaussianBlur(close * 1.8)).point(
        lambda value: 255 if value > 6 else 0
    )
    support = binary(fallback.resize(sample.size, Image.Resampling.BOX))
    for runs in _labelled(ImageChops.darker(faint, support)):
        patch = _painted(sample.size, runs)
        # A small edge or compression artefact cannot recover a whole patch.
        if (
            ImageChops.darker(patch, selected).getbbox()
            and ImageChops.darker(patch, strong).histogram()[255] >= close * close
        ):
            attached = ImageChops.lighter(attached, patch)
    if attached.getbbox() is None:
        return attached

    # Where the fill and outline do not meet, photo contrast from the outline
    # can support the paper in the gap. Keep that gap open.
    pigment = local_yellow.point(lambda value: 255 if value > paper_yellow + 12 else 0)
    contact = ImageChops.darker(selected, pigment.filter(ImageFilter.MaxFilter(15)))
    edge_blur = ImageFilter.BoxBlur(min(close, 12))
    near_outline = selected.filter(edge_blur).point(lambda value: 255 if value else 0)
    near_contact = contact.filter(edge_blur).point(lambda value: 255 if value else 0)
    gap = ImageChops.subtract(near_outline, ImageChops.lighter(near_contact, pigment))
    return ImageChops.subtract(attached, gap)


def _with_attached_crayon(
    sample: Image.Image,
    blurred: Image.Image,
    fallback: Image.Image,
    mask: Image.Image,
    marks: Image.Image,
    close: int,
) -> Image.Image:
    """``mask`` with the crayon the dark outline left out but that belongs to the same drawing.

    Only what lies inside a dark outline is selected above. A pale part, such as a pink wing
    drawn without a dark edge, or the end of a thin stroke that the closing did not reach, is
    then cut away although the child drew it on the subject. Such a patch is taken back when it
    is crayon (colour, or ink inside the photo mask) and touches the selection. A long flat
    patch, or one as wide as the picture, is ground or a frame, and stays out.
    """
    from sketch2life.infrastructure.story_video.layers.core.cutout import (
        _labelled,
        _measured,
        _painted,
    )

    if mask.getbbox() is None:
        return mask
    paper = _paper_colour(sample)
    pigment = Image.new("L", sample.size)
    pigment.putdata([
        255 if max(pixel) - min(pixel) > _PIGMENT_SPREAD
        and max(abs(pixel[band] - paper[band]) for band in range(3)) > _INK_DISTANCE else 0
        for pixel in blurred.getdata()
    ])
    support = fallback.convert("L").resize(sample.size, Image.Resampling.BOX).point(
        lambda value: 255 if value >= 128 else 0
    )
    # A flat fill gives the photo mask no contrast inside, so colour counts without it.
    left_out = ImageChops.subtract(
        ImageChops.lighter(pigment, ImageChops.darker(support, marks)), mask
    )
    if left_out.getbbox() is None:
        return mask
    near = mask.filter(ImageFilter.MaxFilter(close))
    least = max(9, round(sum(mask.histogram()[128:]) * _ATTACHED_LEAST))
    for runs in _labelled(left_out):
        part = _measured(runs)
        x1, y1, x2, y2 = part.box
        wide, tall = x2 - x1, y2 - y1
        if part.area < least or wide > _ATTACHED_WIDEST * sample.width:
            continue
        # A long flat patch is the ground the subject stands on, not a part of it.
        if wide > _GROUND_SPAN * sample.width and wide > _GROUND_FLAT * tall:
            continue
        patch = _painted(sample.size, runs)
        if ImageChops.darker(patch, near).getbbox() is None:
            continue
        if sum(ImageChops.darker(patch, marks).histogram()[128:]) * 2 >= part.area:
            mask = ImageChops.lighter(mask, patch)  # the end of a dark stroke, as it was drawn
            continue
        # The blur leaves a thin rim of colour round every coloured part: that is no patch.
        if patch.filter(ImageFilter.MinFilter(_PATCH_CORE)).getbbox() is None:
            continue
        # The paper gaps of a scribbled fill belong to it: close them within the photo mask.
        whole = patch.filter(ImageFilter.MaxFilter(close)).filter(ImageFilter.MinFilter(close))
        mask = ImageChops.lighter(
            mask, ImageChops.lighter(patch, ImageChops.darker(whole, support)))
    return mask


def outlined_subject_mask(
    drawing: Image.Image, fallback: Image.Image, *, attached: bool = True,
) -> Image.Image:
    """Prefer a substantial connected dark outline when it encloses a subject.

    Coloured or open drawings without a strong outline retain the existing fallback. With
    ``attached`` the crayon that touches the outlined shape from outside is kept with it; a
    plant, whose stem stands in its grass, is separated by ``plant_subject_mask`` instead.
    """
    from sketch2life.infrastructure.story_video.layers.core.cutout import (
        _labelled,
        _measured,
        _painted,
        binary,
    )

    sample = drawing.convert("RGB")
    sample.thumbnail((800, 800))
    # Limit closing so nearby legs and paper edges do not become one shape.
    # Scale for small drawings, with a cap for large photographs.
    close = min(25, max(7, round(max(sample.size) * 0.03) | 1))
    fallback_area = sum(fallback.histogram()[128:]) * sample.width * sample.height / (
        fallback.width * fallback.height
    )

    def dark_marks(limit: int) -> Image.Image:
        found = Image.new("L", sample.size)
        found.putdata([
            255 if (pixel[0] * 299 + pixel[1] * 587 + pixel[2] * 114 < limit
                    and pixel[1] <= max(pixel[0], pixel[2]) * 1.2) else 0
            for pixel in sample.getdata()
        ])
        return found

    def held(marks: Image.Image) -> Image.Image | None:
        """What the largest closed dark outline holds, when that is a subject."""

        joined = marks.filter(ImageFilter.MaxFilter(close)).filter(ImageFilter.MinFilter(close))
        framed = Image.new("L", (sample.width + 2, sample.height + 2))
        framed.paste(joined, (1, 1))
        ImageDraw.floodfill(framed, (0, 0), 128)
        pieces = _labelled(framed.crop((1, 1, sample.width + 1, sample.height + 1)).point(
            lambda value: 0 if value == 128 else 255
        ))
        if not pieces:
            return None
        largest = max(pieces, key=lambda runs: _measured(runs).area)
        area = _measured(largest).area
        if area < sample.width * sample.height * 0.05 or area < fallback_area * 0.35:
            return None
        return _painted(sample.size, largest)

    # The photo mask closes in the paper between the legs of an animal that stands in drawn
    # grass. Where the dark outline alone holds most of the subject, only what it holds can be
    # a pale body; where it holds only a part (a boat's hull under pale sails), it is not asked.
    outlined = held(dark_marks(115_000))
    if outlined is not None:
        whole = fallback.convert("L").resize(sample.size, Image.Resampling.NEAREST)
        share = sum(outlined.histogram()[128:]) / max(1, sum(whole.histogram()[128:]))
        if share < _HELD_MOST:
            outlined = None
    repair_pale_body = _has_pale_body(sample, fallback, outlined)
    ink_limit = 165_000 if repair_pale_body else 115_000
    ink = dark_marks(ink_limit)
    marks = ink
    ink = ink.filter(ImageFilter.MaxFilter(close)).filter(ImageFilter.MinFilter(close))
    framed = Image.new("L", (sample.width + 2, sample.height + 2))
    framed.paste(ink, (1, 1))
    ImageDraw.floodfill(framed, (0, 0), 128)
    filled = framed.crop((1, 1, sample.width + 1, sample.height + 1)).point(
        lambda value: 0 if value == 128 else 255
    )
    pieces = _labelled(filled)
    if not pieces:
        return fallback
    largest = max(pieces, key=lambda runs: _measured(runs).area)
    part = _measured(largest)
    if part.area < sample.width * sample.height * 0.05 or part.area < fallback_area * 0.35:
        return fallback
    selected = _painted(sample.size, largest)
    # Closing joins broken outlines, but also joins nearby open strokes. Keep that
    # repair only near an enclosed interior; elsewhere retain the actual marks.
    interior = ImageChops.subtract(selected, ink)
    rim = interior.filter(ImageFilter.MaxFilter(close))
    small = marks.filter(ImageFilter.MaxFilter(7)).filter(ImageFilter.MinFilter(7))
    border = Image.new("L", (sample.width + 2, sample.height + 2))
    border.paste(small, (1, 1))
    ImageDraw.floodfill(border, (0, 0), 128)
    enclosed = border.crop((1, 1, sample.width + 1, sample.height + 1)).point(
        lambda value: 0 if value == 128 else 255
    )
    # A small enclosed shape may be entirely consumed by the wider closing.
    # Dense coloured crayon still identifies it, including its paper gaps.
    blurred = sample.filter(ImageFilter.GaussianBlur(5))
    colour = Image.new("L", sample.size)
    colour.putdata([255 if max(pixel) - min(pixel) > 25 else 0 for pixel in blurred.getdata()])
    kept = ImageChops.lighter(enclosed, ImageChops.lighter(colour, ImageChops.lighter(marks, rim)))
    # Bright yellow fill can reach beyond the connected dark outline.
    yellow_fill = _attached_yellow_fill(sample, blurred, fallback, selected, close)
    if not repair_pale_body:
        mask = ImageChops.lighter(ImageChops.darker(selected, kept), yellow_fill)
        if attached:
            mask = _with_attached_crayon(sample, blurred, fallback, mask, marks, close)
        return mask.resize(drawing.size, Image.Resampling.NEAREST)

    # Keep the thick core where the outline encloses a body. Closing can also join
    # thin strokes outside that body, such as whiskers extending from the face.
    if (body_box := interior.getbbox()) is not None:
        core = selected.filter(ImageFilter.MinFilter(close))
        kept.paste(255, body_box, core.crop(body_box))

    mask = ImageChops.lighter(ImageChops.darker(selected, kept), yellow_fill)
    # The native-resolution photo mask can keep the ends of light crayon strokes
    # that fade on downsampling. Allow it within three sample pixels of the cutout
    # and only near the lighter ink admitted by the outline threshold.
    dark = sample.convert("L").point(lambda value: 255 if value < 115 else 0)
    faint = ImageChops.subtract(ImageChops.darker(marks, selected), dark)
    if faint.getbbox() is not None:
        reach = ImageFilter.MaxFilter(7)
        edge = ImageChops.darker(mask.filter(reach), faint.filter(reach))
        support = binary(fallback.resize(sample.size, Image.Resampling.BOX))
        mask = ImageChops.lighter(mask, ImageChops.darker(edge, support))
    if attached:
        mask = _with_attached_crayon(sample, blurred, fallback, mask, marks, close)
    return binary(mask.resize(drawing.size, Image.Resampling.BILINEAR))


def _odd(value: float) -> int:
    return max(3, round(value)) | 1


def _crayon(picture: Image.Image) -> tuple[Image.Image, Image.Image]:
    """Where ``picture`` is coloured crayon and not grey paper shade, and where that is green."""

    red, green, blue = picture.filter(ImageFilter.GaussianBlur(1)).split()
    high = ImageChops.lighter(ImageChops.lighter(red, green), blue)
    low = ImageChops.darker(ImageChops.darker(red, green), blue)
    pigment = ImageChops.subtract(high, low).point(lambda value: 255 if value > 38 else 0)
    over_red = ImageChops.subtract(green, red).point(lambda value: 255 if value > 8 else 0)
    over_blue = ImageChops.subtract(green, blue).point(lambda value: 255 if value > 8 else 0)
    return pigment, ImageChops.darker(pigment, ImageChops.darker(over_red, over_blue))


def scribbled_bird_mask(drawing: Image.Image) -> Image.Image | None:
    """A bird coloured in with loose crayon and no dark outline: its body is what the strokes
    cover together, the paper between them included, with the thin strokes that touch it (legs,
    toes, tail feathers). A sun, grass under the feet and the edge of the sheet are left out.
    Nothing when the strokes make no body.
    """
    from sketch2life.infrastructure.story_video.layers.core.cutout import filled_in, pieces_of

    picture = drawing.convert("RGB")
    sample = picture.copy()
    sample.thumbnail((800, 800))
    pigment, green = _crayon(sample)
    warm = ImageChops.subtract(pigment, green)

    def held(size: int) -> Image.Image:
        grown = warm.filter(ImageFilter.MaxFilter(size))
        return filled_in(grown.filter(ImageFilter.MinFilter(size)))

    hull = held(_odd(sample.width * _SCRIBBLE_JOIN))
    thick = _odd(sample.width * _SCRIBBLE_BODY)
    cores = pieces_of(
        hull.filter(ImageFilter.MinFilter(thick)).filter(ImageFilter.MaxFilter(thick)), 1.0
    )
    if not cores:
        return None
    core = ImageChops.darker(cores[0], hull)
    area = core.histogram()[255]
    if area < sample.width * sample.height * .045:
        return None
    if ImageChops.darker(green, core).histogram()[255] > .05 * area:
        return None  # a green bird: its green is not grass
    # Near its edge the body is only what its own strokes hold; deeper in, all of it is body.
    deep = core.filter(ImageFilter.MinFilter(thick))
    edge = held(_odd(sample.width * _SCRIBBLE_EDGE))
    core = ImageChops.darker(core, ImageChops.lighter(edge, deep))
    core = pieces_of(core, 1.0)[0].filter(ImageFilter.GaussianBlur(2))
    body = core.resize(picture.size, Image.Resampling.BILINEAR).point(
        lambda value: 255 if value > 127 else 0
    )
    pigment, green = _crayon(picture)
    join = _odd(picture.width * .006)
    strokes = ImageChops.subtract(pigment, green)
    strokes = strokes.filter(ImageFilter.MaxFilter(join)).filter(ImageFilter.MinFilter(join))
    near = body.filter(ImageFilter.MaxFilter(_odd(picture.width * .008)))
    mask = body.copy()
    for stroke in pieces_of(ImageChops.subtract(strokes, body), 0):
        if ImageChops.darker(stroke, near).getbbox():
            mask = ImageChops.lighter(mask, stroke)
    return mask


def _scribbled_or(drawing: Image.Image, fallback: Image.Image) -> Image.Image:
    """The scribbled bird when the photo mask tore it or kept other drawings with it."""
    from sketch2life.infrastructure.story_video.layers.core.cutout import binary

    found = scribbled_bird_mask(drawing)
    if found is None:
        return fallback
    photo = binary(fallback.convert("L").resize(found.size, Image.Resampling.NEAREST))
    area = max(1, found.histogram()[255])
    torn = ImageChops.subtract(found, photo).histogram()[255]
    reach = found.filter(ImageFilter.MaxFilter(_odd(found.width * .02)))
    other = ImageChops.subtract(photo, reach).histogram()[255]
    if torn < _SCRIBBLE_TORN * area and other < _SCRIBBLE_TORN * area:
        return fallback
    return found


def bird_subject_mask(drawing: Image.Image, fallback: Image.Image) -> Image.Image:
    """Keep the outlined bird and reconnect narrow orange strokes at its feet."""
    from sketch2life.infrastructure.story_video.layers.core.cutout import filled_in, pieces_of

    sample = drawing.convert("RGB")
    sample.thumbnail((800, 800))
    pixels = sample.getdata()
    outline = Image.new("L", sample.size)
    outline.putdata([
        255 if max(r, g, b) < 126 and r <= g + 20 and g <= b + 18 else 0
        for r, g, b in pixels
    ])
    close = min(13, max(5, round(sample.width * .017) | 1))
    closed = outline.filter(ImageFilter.MaxFilter(close)).filter(ImageFilter.MinFilter(close))
    candidates = pieces_of(filled_in(closed), 1.0)
    if not candidates:
        return _scribbled_or(drawing, fallback)
    body = candidates[0]
    left, top, right, bottom = body.getbbox()
    height = bottom - top
    if body.histogram()[255] < sample.width * sample.height * .045:
        return _scribbled_or(drawing, fallback)

    orange = Image.new("L", sample.size)
    orange.putdata([255 if r - g > 59 and g - b > 32 and g < 158 else 0 for r, g, b in pixels])
    zone = Image.new("L", sample.size)
    draw = ImageDraw.Draw(zone)
    draw.rectangle((left, top + height * .72, right, bottom + height * .20), fill=255)
    beak_reach = (right - left) * .14
    draw.rectangle(
        (left - beak_reach, top + height * .18, right + beak_reach, top + height * .63),
        fill=255,
    )
    orange = ImageChops.darker(orange, zone)
    near = body.filter(ImageFilter.MaxFilter(11))
    joined = orange.filter(ImageFilter.MaxFilter(5))
    for stroke in pieces_of(joined, 0):
        if ImageChops.darker(stroke, near).getbbox():
            body = ImageChops.lighter(body, ImageChops.darker(stroke, orange))
    return body.resize(drawing.size, Image.Resampling.NEAREST)


def bird_beak(art: SubjectArt) -> tuple[PartMask | None, str | None]:
    """Find an orange beak near one end, above the bird's legs; else a yellow or orange one
    that is the very tip of that end.
    """
    from sketch2life.infrastructure.story_video.layers.core.cutout import pieces_of

    if art.whole_card:
        return None, None
    width, height = art.image.size

    def at_an_end(colour: Image.Image) -> Image.Image:
        colour.paste(0, (0, round(height * .60), width, height))
        colour.paste(0, (round(width * .19), 0, round(width * .81), height))
        return colour

    def sized(mask: Image.Image) -> bool:
        left, top, right, bottom = mask.getbbox()
        return right - left >= width * .035 and bottom - top >= height * .025

    pixels = art.image.getdata()
    warm = Image.new("L", art.image.size)
    warm.putdata([
        255 if a >= 128 and r - g > 55 and g - b > 30 and g < 175 else 0 for r, g, b, a in pixels
    ])
    warm = at_an_end(warm)
    candidates = pieces_of(warm.filter(ImageFilter.MaxFilter(5)), 1)
    found = ImageChops.darker(candidates[0], warm) if candidates else None
    tip = max(2, round(width * .02))
    if (found is None or not sized(found)
            or tip < found.getbbox()[0] < found.getbbox()[2] < width - tip):
        # Not at the tip (the orange of a face or a neck), or no orange at all: a bill of
        # yellow or orange crayon that reaches the very end of the bird is its beak.
        # Yellow is tried alone first, so that the orange of the face stays with the head.
        for yellow_only in (True, False):
            bill = Image.new("L", art.image.size)
            bill.putdata([
                255 if a >= 128 and r > 150 and r - b > 70 and g - b > 30
                and (not yellow_only or r - g < 60) else 0
                for r, g, b, a in pixels
            ])
            bill = at_an_end(bill)
            tips = [
                piece for piece in pieces_of(bill.filter(ImageFilter.MaxFilter(5)), 0)
                if piece.getbbox()[0] <= tip or piece.getbbox()[2] >= width - tip
            ]
            if not tips:
                continue
            widest = max(tips, key=lambda piece: piece.histogram()[255])
            tipped = ImageChops.darker(widest, bill)
            if sized(tipped):
                found = tipped
                break
    if found is None or not sized(found):
        return None, None
    return PartMask("beak", found), "left" if found.getbbox()[2] < width / 2 else "right"


def bird_legs(art: SubjectArt) -> list[PartMask]:
    """The two legs of a bird seen from the side, traced from its own outline: the two strokes
    that stand under its body, each with its toes. Nothing unless there are exactly two.
    """
    from sketch2life.infrastructure.story_video.layers.core.cutout import pieces_of

    if art.whole_card:
        return []
    solid = art.image.getchannel("A").point([0] * 128 + [255] * 128)
    width, height = solid.size
    rows = solid.resize((1, height), Image.Resampling.BOX).tobytes()
    body = next((y for y in range(height - 1, -1, -1) if rows[y] > 255 * _BIRD_BODY_ROW), None)
    if body is None or not .35 * height <= body <= .92 * height:
        return []
    for top in range(body + 1, body + 1 + round(.4 * (height - body))):
        legs = []
        for piece in pieces_of(solid.crop((0, top, width, height)), 0.0):
            left, above, right, below = piece.getbbox()
            if above <= 1 and below - above >= .6 * (height - top):
                legs.append(piece)
        if len(legs) != 2:
            continue
        masks = []
        for piece in sorted(legs, key=lambda piece: piece.getbbox()[0]):
            mask = Image.new("L", solid.size)
            mask.paste(piece, (0, top))
            masks.append(PartMask("leg", mask))
        return masks
    return []


def bird_head(art: SubjectArt, beak: PartMask, facing: str) -> PartMask | None:
    """The head of a bird seen from the side, around its beak: from the tip of the beak as far
    in as a head is wide, from the top of the comb down to under the beak.
    """

    if art.whole_card or facing not in ("left", "right"):
        return None
    solid = art.image.getchannel("A").point([0] * 128 + [255] * 128)
    width, height = solid.size
    bounds = binary_mask(beak.mask, solid.size).getbbox()
    if bounds is None:
        return None
    left, top, right, bottom = bounds
    reach = round(max(.30 * width, 2.2 * (right - left)))
    span = (0, min(width, reach)) if facing == "left" else (max(0, width - reach), width)
    held = solid.crop((span[0], 0, span[1], height)).getbbox()
    if held is None:
        return None
    low = min(height, round(bottom + .6 * ((top + bottom) / 2 - held[1])))
    mask = Image.new("L", solid.size)
    box = (span[0], held[1], span[1], low)
    mask.paste(solid.crop(box), box)
    return PartMask("head", mask) if mask.getbbox() else None


_CREST_COLOURFUL: Final = 70  # how far a crest's colour is from grey (largest minus smallest)
_CREST_LEAST: Final = 0.04  # the least share of the head a crest covers


def bird_crest_box(
    art: SubjectArt, head: PartMask, beak: PartMask,
) -> tuple[int, int, int, int] | None:
    """Where a crest or comb is drawn on a bird's head: strong colour above its beak, apart from
    the beak itself. Only a box to point at; the head still moves as one part.
    """

    head_box = binary_mask(head.mask, art.image.size).getbbox()
    beak_box = binary_mask(beak.mask, art.image.size).getbbox()
    if head_box is None or beak_box is None:
        return None
    left, top, right, _bottom = head_box
    above = (left, top, right, max(top + 1, beak_box[1]))
    if above[3] - top < 4:
        return None
    region = art.image.crop(above).convert("RGBA")
    red, green, blue, alpha = region.split()
    colourful = ImageChops.subtract(
        ImageChops.lighter(ImageChops.lighter(red, green), blue),
        ImageChops.darker(ImageChops.darker(red, green), blue),
    ).point(lambda value: 255 if value >= _CREST_COLOURFUL else 0)
    held = ImageChops.darker(colourful, alpha.point([0] * 128 + [255] * 128))
    held = ImageChops.darker(held, binary_mask(head.mask, art.image.size).crop(above))
    beak_shape = binary_mask(beak.mask, art.image.size).crop(above).filter(ImageFilter.MaxFilter(9))
    held = ImageChops.subtract(held, beak_shape).filter(ImageFilter.MinFilter(3))
    area = (head_box[2] - left) * (head_box[3] - top)
    if sum(held.histogram()[128:]) < _CREST_LEAST * area:
        return None
    box = held.getbbox()
    if box is None:
        return None
    return left + box[0], top + box[1], left + box[2], top + box[3]


def bird_wing(art: SubjectArt, head: PartMask | None) -> PartMask | None:
    """The wing of a bird seen from the side, where it is drawn inside the body with strokes
    of another crayon than the body's own (red or dark loops on an orange body): the groups
    of such strokes that lie well inside the outline, behind the head. Where the outline is
    of an orange near the red (a clean redraw), only the deep red loops are taken.
    """

    found = _bird_wing(art, head, deep=False)
    return found if found is not None else _bird_wing(art, head, deep=True)


def _bird_wing(art: SubjectArt, head: PartMask | None, *, deep: bool) -> PartMask | None:
    from sketch2life.infrastructure.story_video.layers.core.cutout import filled_in, pieces_of

    if art.whole_card:
        return None
    solid = art.image.getchannel("A").point([0] * 128 + [255] * 128)
    width, height = solid.size
    strokes = Image.new("L", solid.size)
    strokes.putdata([
        255 if a >= 128 and (
            (r - g > 95 and r > 120 and (not deep or g < _DEEP_RED_GREEN))
            or max(r, g, b) < 100
        ) else 0
        for r, g, b, a in art.image.getdata()
    ])
    inside = solid.filter(ImageFilter.MinFilter(_odd(_WING_INSIDE * width)))
    faced = None if head is None else binary_mask(head.mask, solid.size).getbbox()
    reach = _odd(_WING_JOIN * width)
    joined = strokes.filter(ImageFilter.MaxFilter(reach)).filter(ImageFilter.MinFilter(reach))
    wing = Image.new("L", solid.size)
    for group in pieces_of(joined, 0.0):
        left, top, right, bottom = group.getbbox()
        if right - left < .08 * width or bottom - top < .06 * height:
            continue
        if faced is not None and left < faced[2] and right > faced[0]:
            continue
        # A comb, a wattle or a tail of the same crayon reaches the outline; a wing does not.
        if ImageChops.darker(group, inside).histogram()[255] < .6 * group.histogram()[255]:
            continue
        wing = ImageChops.lighter(wing, group)
    bounds = wing.getbbox()
    if bounds is None or bounds[2] - bounds[0] < _WING_LEAST * width:
        return None
    best = wing
    wide = _odd(3 * _WING_JOIN * width)
    whole = filled_in(best.filter(ImageFilter.MaxFilter(wide)).filter(ImageFilter.MinFilter(wide)))
    return PartMask("wing", ImageChops.darker(whole, solid))


def binary_mask(mask: Image.Image, size: tuple[int, int]) -> Image.Image:
    """``mask`` as a black and white picture of ``size``."""

    mask = mask.convert("L")
    if mask.size != size:
        mask = mask.resize(size, Image.Resampling.NEAREST)
    return mask.point([0] * 128 + [255] * 128)


def vehicle_tyres(
    drawing: Image.Image, *, widest: float = .29,  # of the picture's width: a tyre's most
    eaten: int = 15,  # the erosion: less keeps a thin ring, as of a spoked wheel
) -> tuple[Image.Image, Image.Image, list] | None:
    """The pair of tyres of a drawing: the sample looked at, its dark strokes and the two
    round pieces. ``None`` without a pair.
    """
    from sketch2life.infrastructure.story_video.layers.core.cutout import (
        components,
        filled_in,
    )

    sample = drawing.convert("RGB")
    sample.thumbnail((650, 650))
    pixels = sample.getdata()
    dark = Image.new("L", sample.size)
    dark.putdata([255 if max(pixel) < 105 else 0 for pixel in pixels])
    thick = dark.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.MinFilter(eaten))
    circles = []
    for part in components(filled_in(thick)):
        left, top, right, bottom = part.box
        wide, high = right - left, bottom - top
        if (sample.width * .045 <= wide <= sample.width * widest
                and .75 <= wide / high <= 1.35 and part.area > .55 * wide * high):
            circles.append(part)
    pairs = []
    for one in circles:
        for other in circles:
            x1, y1 = one.centre
            x2, y2 = other.centre
            diameter = ((one.box[2] - one.box[0]) + (other.box[2] - other.box[0])) / 2
            if (diameter * 1.25 < x2 - x1 < diameter * 4
                    and abs(y1 - y2) < diameter * .22
                    and .65 < one.area / other.area < 1.55):
                pairs.append((one, other))
    if not pairs:
        return None
    tyres = max(pairs, key=lambda pair: sum(part.area for part in pair))
    return sample, dark, list(tyres)


def vehicle_subject(drawing: Image.Image) -> tuple[Image.Image, list[PartMask], str | None] | None:
    """Find a pair of tyres and use their axle to separate the car from the road."""
    from sketch2life.infrastructure.story_video.layers.core.cutout import (
        filled_in,
        pieces_of,
    )

    found = vehicle_tyres(drawing)
    if found is None:
        return None
    sample, dark, tyres = found
    wheel_masks = []
    wheels = Image.new("L", sample.size)
    for tyre in tyres:
        left, top, right, bottom = tyre.box
        mask = Image.new("L", sample.size)
        ImageDraw.Draw(mask).ellipse((left - 4, top - 5, right + 4, bottom + 4), fill=255)
        wheels = ImageChops.lighter(wheels, mask)
        wheel_masks.append(mask)
    axle = round(max(part.centre[1] for part in tyres))
    border = dark.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.MinFilter(9))
    border.paste(0, (0, axle + 12, sample.width, sample.height))
    closed = filled_in(ImageChops.lighter(border, wheels))
    pieces = pieces_of(closed, 0.0)
    body = max(pieces, key=lambda part: ImageChops.darker(part, wheels).histogram()[255])
    if ImageChops.darker(body, wheels).histogram()[255] < .95 * wheels.histogram()[255]:
        return None
    if ImageChops.subtract(body, wheels).histogram()[255] < wheels.histogram()[255]:
        return None
    x1, _, x2, _ = body.getbbox()
    mid = (x1 + x2) / 2
    lights = [0, 0]
    for y in range(max(0, axle - (x2 - x1) // 4), axle):
        for x in range(x1, x2):
            if body.getpixel((x, y)):
                r, g, b = sample.getpixel((x, y))
                if min(r, g) - b > 75:
                    lights[int(x >= mid)] += 1
    facing = None
    if max(lights) > 20 and max(lights) > 2 * min(lights):
        facing = "left" if lights[0] > lights[1] else "right"
    size = drawing.size
    mask = body.resize(size, Image.Resampling.NEAREST)
    return mask, [
        PartMask("wheel", wheel.resize(size, Image.Resampling.NEAREST)) for wheel in wheel_masks
    ], facing


def person_parts(art: SubjectArt) -> list[PartMask]:
    """Pick out the projecting limbs of a front-facing stick figure."""
    from sketch2life.infrastructure.story_video.layers.core.cutout import pieces_of

    if art.whole_card:
        return []
    alpha = art.image.getchannel("A")
    width, height = alpha.size
    parts = []
    for side in (-1, 1):
        # The hand must be well out to the side. Narrow the search near the shoulder so
        # that a bit of the face or of the dress does not travel with the arm.
        reach = .365 if side < 0 else .635
        shoulder = .49 if side < 0 else .47
        outer = 0 if side < 0 else 1
        top = .44 if side < 0 else .40
        zone = Image.new("L", alpha.size)
        ImageDraw.Draw(zone).polygon(
            [(outer * width, top * height), (reach * width, shoulder * height),
             (reach * width, .531 * height), (outer * width, .55 * height)], fill=255,
        )
        candidates = pieces_of(ImageChops.darker(alpha, zone), .12)
        for piece in candidates:
            left, _, right, _ = piece.getbbox()
            outer_edge = left if side < 0 else width - right
            if right - left >= .17 * width and outer_edge < .09 * width:
                parts.append(PartMask("arm", piece))
                break

    # Find the break between the dress/trunk and the thin strokes below it.
    for top in range(round(.69 * height), round(.87 * height)):
        stripe = alpha.crop((0, top, width, top + 1))
        if 2 <= stripe.histogram()[255] <= .12 * width:
            break
    else:
        return parts
    middle = width // 2
    for left, right in ((0, middle), (middle, width)):
        bottom = alpha.crop((left, top, right, height))
        candidates = pieces_of(bottom, .25)
        if not candidates:
            continue
        piece = max(candidates, key=lambda item: item.getbbox()[3] - item.getbbox()[1])
        if piece.getbbox()[3] - piece.getbbox()[1] < .14 * height:
            continue
        mask = Image.new("L", alpha.size)
        mask.paste(piece, (left, top))
        parts.append(PartMask("leg", mask))
    return parts


_STROKE_CONTRAST: Final = 40  # how far a stroke stands out from the paper around it (as above)
_STROKE_JOIN: Final = 0.012  # of the picture's longer side: pieces of a faint stroke this near join


def with_hanging_strokes(
    drawing: Image.Image, support: Image.Image, mask: Image.Image,
) -> Image.Image:
    """``mask`` with the faint crayon strokes that hang from it taken back.

    The dark outline keeps what it holds; a pale thin stroke drawn out from that shape (a leg
    in light crayon, a shoe at its end) is neither dark nor colourful enough after blurring to
    be taken back as attached crayon. Here every stroke that stands out from the paper around
    it, lies inside the photo mask ``support`` and touches the selection is kept. The ground it
    reaches is left for the caller to trim.
    """
    from sketch2life.infrastructure.story_video.layers.core.cutout import (
        _labelled,
        binary,
    )

    picture = drawing.convert("RGB")
    selection = binary(mask.convert("L").resize(picture.size, Image.Resampling.NEAREST))
    if selection.getbbox() is None:
        return mask
    background = picture.filter(ImageFilter.GaussianBlur(max(8, min(picture.size) // 25)))
    # Crayon is darker than the paper round it in some channel; the paper beside a dark
    # stroke is only lighter than the blurred background there, and is not taken.
    darker = ImageChops.subtract(background, picture).split()
    contrast = ImageChops.lighter(ImageChops.lighter(*darker[:2]), darker[2])
    strokes = contrast.point(lambda value: 255 if value > _STROKE_CONTRAST else 0)
    strokes = strokes.filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.MinFilter(3))
    inside = binary(support.convert("L").resize(picture.size, Image.Resampling.NEAREST))
    strokes = ImageChops.darker(strokes, inside)
    if ImageChops.subtract(strokes, selection).getbbox() is None:
        return mask
    # A faint stroke breaks into pieces: pieces this close are one stroke when deciding what
    # hangs from the selection, though only the drawn pixels are kept.
    join = max(3, round(_STROKE_JOIN * max(picture.size))) | 1
    joined = strokes.filter(ImageFilter.MaxFilter(join)).filter(ImageFilter.MinFilter(join))
    joined = ImageChops.darker(joined, inside)
    # What the joined strokes reach from the selection (a few pixels across a gap at its edge).
    reach = ImageChops.lighter(selection.filter(ImageFilter.MaxFilter(5)), joined)
    for runs in _labelled(selection):
        y, x, _ = runs[0]
        if reach.getpixel((x, y)) == 255:
            ImageDraw.floodfill(reach, (x, y), 128)
    hanging = ImageChops.darker(reach.point(lambda value: 255 if value == 128 else 0), strokes)
    return ImageChops.lighter(selection, hanging).resize(mask.size, Image.Resampling.NEAREST)


_FRINGE_COLOURED: Final = 40  # channel spread: a crayon colour, not the paper
_FRINGE_STROKE: Final = 40  # darker than the paper around it by this much: a drawn line
_FRINGE_INK: Final = 110  # darker than this mean (0-255) is ink
_FRINGE_CLOSE: Final = 0.012  # of the cut's shorter side: gaps in a drawn outline this wide shut
_FRINGE_MOST: Final = 0.2  # a peel that would take more of the cut than this is not made


def drawn_strokes(image: Image.Image) -> Any:
    """Where ``image`` shows a drawn line, as a boolean array (row, column): crayon colour, ink,
    or any stroke darker than the paper around it (a pencil line counts, the paper does not).
    """

    import numpy as np

    picture = image.convert("RGB")
    width, height = picture.size
    rgb = np.asarray(picture).astype(np.int16)
    around = np.asarray(picture.filter(
        ImageFilter.GaussianBlur(max(8, min(width, height) // 25))
    )).astype(np.int16)
    return (
        ((rgb.max(axis=2) - rgb.min(axis=2)) > _FRINGE_COLOURED)
        | ((around - rgb).max(axis=2) > _FRINGE_STROKE)
        | (rgb.mean(axis=2) < _FRINGE_INK)
    )


def without_paper_fringe(
    art: SubjectArt, masks: list[PartMask],
) -> tuple[SubjectArt, list[PartMask]]:
    """``art`` and ``masks`` without the paper the cut took around the drawn lines.

    A made thing's cut follows its strokes loosely: a rim of paper beside a wheel, under a
    hull or beside a sail moves with it. Paper that the drawn lines enclose (a window, a white
    sail, a hub) is the drawing's and stays; paper outside every closed line goes. A line is
    crayon colour, ink, or any stroke darker than the paper around it, so a pale white thing
    drawn with a pencil outline keeps its inside. A peel that would take a large share of the
    cut means the outline did not close: then nothing changes.
    """

    import numpy as np

    from sketch2life.infrastructure.story_video.layers.core.cutout import filled_in

    if art.whole_card or art.image.mode != "RGBA":
        return art, masks
    width, height = art.image.size
    alpha = np.asarray(art.image.getchannel("A")) >= 128
    if not alpha.any():
        return art, masks
    drawn = alpha & drawn_strokes(art.image)
    close = max(3, round(min(width, height) * _FRINGE_CLOSE)) | 1
    lines = Image.fromarray(np.where(drawn, 255, 0).astype(np.uint8), "L")
    shut = lines.filter(ImageFilter.MaxFilter(close)).filter(ImageFilter.MinFilter(close))
    fringe = alpha & ~drawn & ~(np.asarray(filled_in(shut)) > 0)
    if not fringe.any() or fringe.sum() > _FRINGE_MOST * alpha.sum():
        return art, masks
    keep = Image.fromarray(np.where(fringe, 0, 255).astype(np.uint8), "L")
    image = art.image.copy()
    image.putalpha(ImageChops.darker(image.getchannel("A"), keep))
    kept = [
        PartMask(part.concept, ImageChops.darker(part.mask.convert("L"), keep), part.hidden)
        if part.mask.size == keep.size else part
        for part in masks
    ]
    return SubjectArt(image, whole_card=art.whole_card, paper=art.paper), kept


def clean_subject_mask(mask: Image.Image, crop: tuple[int, int, int, int],
                       size: tuple[int, int], main: tuple, secondary: tuple,
                       grid: int) -> Image.Image:
    """Remove secondary boxes outside the main box and detached slender components."""
    from sketch2life.infrastructure.story_video.layers.core.cutout import (
        _labelled,
        _measured,
        _painted,
    )

    result = mask.copy()
    remove = ImageDraw.Draw(result)
    main_px = tuple(round(v * size[i % 2] / grid) for i, v in enumerate(main))
    for box in secondary:
        x1, y1, x2, y2 = (round(v * size[i % 2] / grid) for i, v in enumerate(box))
        # Subtract only the parts of the secondary rectangle outside the main rectangle.
        middle_top, middle_bottom = max(y1, main_px[1]), min(y2, main_px[3])
        for rect in ((x1, y1, x2, min(y2, main_px[1])),
                     (x1, max(y1, main_px[3]), x2, y2),
                     (x1, middle_top, min(x2, main_px[0]), middle_bottom),
                     (max(x1, main_px[2]), middle_top, x2, middle_bottom)):
            a, b, c, d = rect
            if c > a and d > b:
                remove.rectangle((a - crop[0], b - crop[1], c - crop[0] - 1, d - crop[1] - 1), fill=0)
    pieces = [(runs, _measured(runs)) for runs in _labelled(result)]
    slender = []
    for runs, part in pieces:
        x1, y1, x2, y2 = part.box
        w, h = x2 - x1, y2 - y1
        if min(w, h) < max(w, h) * 0.12 or part.area < w * h * 0.12:
            slender.append(runs)
    if len(slender) < len(pieces):
        for runs in slender:
            result = ImageChops.subtract(result, _painted(result.size, runs))
    return result


def window_around(
    box: tuple[int, int, int, int] | None, size: tuple[int, int]
) -> tuple[int, int, int, int]:
    """The subject's box with a margin, inside the picture; the whole picture without a box."""

    width, height = size
    if box is None:
        return 0, 0, width, height
    margin = round(_MARGIN * max(box[2] - box[0], box[3] - box[1]))
    return (max(0, box[0] - margin), max(0, box[1] - margin),
            min(width, box[2] + margin), min(height, box[3] + margin))


def cut_subject(drawing: Image.Image, mask: Image.Image) -> SubjectArt:
    """The masked subject cropped to its own box, or the whole drawing when the mask holds nothing
    usable.
    """

    picture = drawing.convert("RGB")
    paper = _paper_colour(picture)
    mask = mask.convert("L")
    if mask.size != picture.size:
        mask = mask.resize(picture.size, Image.Resampling.NEAREST)
    box = mask.getbbox()
    drawn = sum(mask.histogram()[128:])
    if box is None or drawn < _MIN_SHARE * picture.width * picture.height:
        whole = picture.convert("RGBA")
        return SubjectArt(whole, whole_card=True, paper=paper)
    # Remove paper-coloured pixels only within two pixels of the exterior.
    # Interior paper gaps and pale pigment remain part of the drawing.
    inner = mask.filter(ImageFilter.MinFilter(5))
    edge = ImageChops.subtract(mask, inner)
    red, green, blue = picture.split()
    near_white = ImageChops.darker(ImageChops.darker(red, green), blue)
    near_white = near_white.point(lambda value: 255 if value > 235 else 0)
    # Restrict the cleanup to paper next to pale yellow pigment, leaving outlined
    # white subjects and their established binary masks untouched.
    yellow = ImageChops.darker(red.point(lambda v: 255 if v > 220 else 0),
                               green.point(lambda v: 255 if v > 200 else 0))
    yellow = ImageChops.darker(yellow, blue.point(lambda v: 255 if v < 190 else 0))
    yellow = ImageChops.darker(yellow, mask).filter(ImageFilter.MaxFilter(9))
    trim = ImageChops.darker(ImageChops.darker(edge, near_white), yellow)
    mask = ImageChops.subtract(mask, trim)
    # Feather only around the trimmed paper, and only inward.
    feather = trim.filter(ImageFilter.MaxFilter(5))
    softened = ImageChops.darker(mask, mask.filter(ImageFilter.GaussianBlur(0.5)))
    mask = Image.composite(softened, mask, feather)
    difference = ImageChops.difference(picture, Image.new("RGB", picture.size, paper))
    red, green, blue = difference.split()
    ink = ImageChops.lighter(ImageChops.lighter(red, green), blue)
    ink = ink.point(lambda value: 255 if value > _INK_DISTANCE else 0)
    mask_area = sum(mask.histogram()[128:])
    ink_area = sum(ImageChops.darker(ink, mask).histogram()[128:])
    if mask_area and ink_area < mask_area * 0.02:
        whole = picture.convert("RGBA")
        return SubjectArt(whole, whole_card=True, paper=paper)
    layer = picture.convert("RGBA")
    layer.putalpha(mask)
    return SubjectArt(layer.crop(box), paper=paper)


__all__ = [
    "SubjectArt", "bird_crest_box", "cut_subject", "drawn_mask", "outline_filled", "paper_lifted",
    "drawn_strokes", "paper_mask", "window_around", "with_hanging_strokes",
    "without_paper_fringe",
]
