"""The subject of a drawing as its own layer. Every pixel of it comes from the drawing."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from PIL import Image, ImageChops, ImageDraw, ImageFilter

from sketch2life.infrastructure.story_video.layers.parts import PartMask

_INK_DISTANCE: Final = 28  # how far from the paper colour a pixel must be to count as drawn
_MIN_SHARE: Final = 0.005  # less drawn area than this is no subject
_CLOSE_SIZE: Final = 7  # joins the gaps of a crayon outline before its inside is filled
_MARGIN: Final = 0.06  # of the subject's longer side, on every side of what a model is shown
_PAPER_EDGE_COVERAGE: Final = 0.8
_PLANT_SAMPLE: Final = 420  # the longer side a plant's shape is measured at
_GRASS_WIDE: Final = 0.5  # a row of grass spans this share of the plant's width
_GRASS_LOW: Final = (0.02, 0.35)  # the grass edge is this share of the plant's height
_GRASS_NECK: Final = 0.3  # just above the grass only the stem is left: this share of the width
_GRASS_GREEN: Final = 0.75  # of the edge's crayon is green: a pot or a hill is not grass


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


def photo_paper_bounds(drawing: Image.Image) -> tuple[int, int, int, int]:
    """Find a large light paper region in a photograph, conservatively falling back to the image."""
    from sketch2life.infrastructure.story_video.layers.cutout import components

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


def _has_pale_body(sample: Image.Image, fallback: Image.Image) -> bool:
    probe = sample.copy()
    probe.thumbnail((200, 200))
    # Ignore the photo mask's fringe, where even a solid drawing can include paper.
    core = fallback.convert("L").resize(probe.size, Image.Resampling.NEAREST).filter(
        ImageFilter.MinFilter(7)
    )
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
    from sketch2life.infrastructure.story_video.layers.cutout import _labelled, _painted, binary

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


def outlined_subject_mask(drawing: Image.Image, fallback: Image.Image) -> Image.Image:
    """Prefer a substantial connected dark outline when it encloses a subject.

    Coloured or open drawings without a strong outline retain the existing fallback.
    """
    from sketch2life.infrastructure.story_video.layers.cutout import (
        _labelled,
        _measured,
        _painted,
        binary,
    )

    sample = drawing.convert("RGB")
    sample.thumbnail((800, 800))
    repair_pale_body = _has_pale_body(sample, fallback)
    ink_limit = 165_000 if repair_pale_body else 115_000
    ink = Image.new("L", sample.size)
    ink.putdata([
        255 if (pixel[0] * 299 + pixel[1] * 587 + pixel[2] * 114 < ink_limit
                and pixel[1] <= max(pixel[0], pixel[2]) * 1.2) else 0
        for pixel in sample.getdata()
    ])
    # Limit closing so nearby legs and paper edges do not become one shape.
    # Scale for small drawings, with a cap for large photographs.
    close = min(25, max(7, round(max(sample.size) * 0.03) | 1))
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
    fallback_area = sum(fallback.histogram()[128:]) * sample.width * sample.height / (
        fallback.width * fallback.height
    )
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
    return binary(mask.resize(drawing.size, Image.Resampling.BILINEAR))


def plant_subject_mask(
    drawing: Image.Image, drawn: Image.Image, chosen: Image.Image
) -> Image.Image:
    """A plant with the stem and leaves that hold its flower, down to the grass it grows from.

    ``chosen`` is the outlined part alone: a strongly coloured flower head counts as an outline
    while its green stem does not, which would leave the head floating. ``drawn`` is everything
    drawn. The plant is the drawn piece that holds the chosen part; a green edge of grass across
    its foot is left on the paper so that the plant stands on its own stem.
    """
    from sketch2life.infrastructure.story_video.layers.cutout import (
        _labelled,
        _measured,
        _painted,
        filled_in,
    )

    small = drawn.convert("L").point([0] * 128 + [255] * 128)
    small.thumbnail((_PLANT_SAMPLE, _PLANT_SAMPLE), Image.Resampling.NEAREST)
    held = chosen.convert("L").resize(small.size, Image.Resampling.NEAREST)

    def area(mask: Image.Image) -> int:
        return int(mask.histogram()[255])

    def holding(mask: Image.Image) -> Image.Image | None:
        pieces = sorted(_labelled(mask), key=lambda runs: _measured(runs).area, reverse=True)[:6]
        painted = [_painted(mask.size, runs) for runs in pieces]
        return max(painted, key=lambda piece: area(ImageChops.darker(piece, held)), default=None)

    plant = holding(small)
    if plant is None or (box := plant.getbbox()) is None:
        return chosen
    left, top, right, bottom = box
    wide, tall = right - left, bottom - top
    spans = []
    for y in range(top, bottom):
        row = plant.crop((left, y, right, y + 1)).getbbox()
        spans.append(0 if row is None else row[2] - row[0])
    low = len(spans)  # a few stray rows may lie under the grass
    while low > len(spans) - _GRASS_LOW[0] * tall - 1 and spans[low - 1] < _GRASS_WIDE * wide:
        low -= 1
    edge = low
    while edge > 0 and spans[edge - 1] >= _GRASS_WIDE * wide:
        edge -= 1
    neck = spans[max(0, edge - max(3, tall // 20)):edge]
    if (
        _GRASS_LOW[0] * tall <= low - edge <= _GRASS_LOW[1] * tall
        and neck and min(neck) < _GRASS_NECK * wide
    ):
        band = (left, top + edge, right, bottom)
        inked = plant.crop(band)
        colours = drawing.convert("RGB").resize(small.size).crop(band)
        coloured, green = Image.new("L", inked.size), Image.new("L", inked.size)
        pixels = list(colours.getdata())
        coloured.putdata([255 if max(pixel) - min(pixel) > 40 else 0 for pixel in pixels])
        green.putdata([
            255 if max(r, g, b) - min(r, g, b) > 40 and g > r * 1.15 and g > b * 1.15 else 0
            for r, g, b in pixels
        ])
        marked = area(ImageChops.darker(coloured, inked))
        if marked and area(ImageChops.darker(green, inked)) >= _GRASS_GREEN * marked:
            # The tallest blades beside the stem end where only the stem is left.
            stem, limit = min(neck), edge - len(neck)
            while edge > limit and spans[edge - 1] > 1.5 * stem + 2:
                edge -= 1
            standing = plant.copy()
            standing.paste(0, (0, top + edge, standing.width, standing.height))
            plant = holding(standing) or plant
    # Everything drawn has a rim of bare paper around it; keep the crayon and the ink only.
    sample = drawing.convert("RGB").resize(small.size, Image.Resampling.BOX)
    crayon = Image.new("L", small.size)
    crayon.putdata([
        255 if max(pixel) - min(pixel) > 40 or sum(pixel) < 345 else 0
        for pixel in list(sample.getdata())
    ])
    crayon = crayon.filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.MinFilter(3))
    trimmed = holding(ImageChops.darker(plant, ImageChops.lighter(crayon, held)))
    if trimmed is not None:
        plant = filled_in(trimmed)  # paper showing between crayon strokes stays in the plant
    mask = (
        chosen if area(plant) < area(held)
        else plant.resize(drawing.size, Image.Resampling.NEAREST)
    )
    # Downsampling and the outline mask can both carry a rim of paper. Intersect
    # with the filled ink outline at the drawing's resolution to keep interior texture.
    clean = ImageChops.darker(mask, paper_mask(drawing))
    return clean if area(clean) >= 0.6 * area(mask) else mask


def bird_subject_mask(drawing: Image.Image, fallback: Image.Image) -> Image.Image:
    """Keep the outlined bird and reconnect narrow orange strokes at its feet."""
    from sketch2life.infrastructure.story_video.layers.cutout import filled_in, pieces_of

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
        return fallback
    body = candidates[0]
    left, top, right, bottom = body.getbbox()
    height = bottom - top
    if body.histogram()[255] < sample.width * sample.height * .045:
        return fallback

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
    """Find an orange beak near one end, above the bird's legs."""
    from sketch2life.infrastructure.story_video.layers.cutout import pieces_of

    if art.whole_card:
        return None, None
    width, height = art.image.size
    warm = Image.new("L", art.image.size)
    warm.putdata([
        255 if a >= 128 and r - g > 55 and g - b > 30 and g < 175 else 0
        for r, g, b, a in art.image.getdata()
    ])
    warm.paste(0, (0, round(height * .60), width, height))
    warm.paste(0, (round(width * .19), 0, round(width * .81), height))
    joined = warm.filter(ImageFilter.MaxFilter(5))
    candidates = pieces_of(joined, 1)
    if not candidates:
        return None, None
    mask = ImageChops.darker(candidates[0], warm)
    left, top, right, bottom = mask.getbbox()
    if right - left < width * .035 or bottom - top < height * .025:
        return None, None
    return PartMask("beak", mask), "left" if right < width / 2 else "right"


def vehicle_subject(drawing: Image.Image) -> tuple[Image.Image, list[PartMask], str | None] | None:
    """Find a pair of tyres and use their axle to separate the car from the road."""
    from sketch2life.infrastructure.story_video.layers.cutout import (
        components,
        filled_in,
        pieces_of,
    )

    sample = drawing.convert("RGB")
    sample.thumbnail((650, 650))
    pixels = sample.getdata()
    dark = Image.new("L", sample.size)
    dark.putdata([255 if max(pixel) < 105 else 0 for pixel in pixels])
    thick = dark.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.MinFilter(15))
    circles = []
    for part in components(filled_in(thick)):
        left, top, right, bottom = part.box
        wide, high = right - left, bottom - top
        if (sample.width * .045 <= wide <= sample.width * .29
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
    from sketch2life.infrastructure.story_video.layers.cutout import pieces_of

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


def clean_subject_mask(mask: Image.Image, crop: tuple[int, int, int, int],
                       size: tuple[int, int], main: tuple, secondary: tuple,
                       grid: int) -> Image.Image:
    """Remove secondary boxes outside the main box and detached slender components."""
    from sketch2life.infrastructure.story_video.layers.cutout import _labelled, _measured, _painted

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


__all__ = ["SubjectArt", "cut_subject", "drawn_mask", "paper_mask", "window_around"]
