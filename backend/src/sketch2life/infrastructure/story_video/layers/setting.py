"""One scene's surroundings, made ready to draw: the picture behind (its view and light) and the
things of the story with the places they stand (FEAT-099 Rev 9).

The ground line stays where it is in every view, so feet and shadows agree with the picture.
"""

from __future__ import annotations

import math
import random
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import Final

from PIL import Image, ImageChops, ImageEnhance, ImageFilter, ImageOps, ImageStat

from sketch2life.domain.layer_stage import Stage
from sketch2life.infrastructure.story_video.layers.backdrop import (
    Backdrop,
    Picture,
    _crayon_texture,
    _textured,
    backdrop_for,
    painted_backdrop,
)
from sketch2life.infrastructure.story_video.layers.painted import PaintedProp, ScenePictures
from sketch2life.infrastructure.story_video.layers.things import (
    HANGING,
    PROP_PLACE,
    perch_picture,
    prop_code,
    thing_picture,
)

VIEW_SIZE: Final = {"wide": 0.62, "medium": 1.0, "close": 1.35}  # of the subject's usual size
_ZOOM: Final = {"wide": 1.0, "medium": 1.18, "close": 1.7}  # into the picture behind
_TRAVEL_ZOOM: Final = 1.18  # room to move the picture along while crossing
_PLANT_PAINTED_INSET: Final = 0.02  # keep the paper margins outside the camera
_SOFT: Final = 3.0  # blur behind a close subject, at 720 lines
_LOOKS: Final = (0.38, 0.62, 0.5)  # which part of the picture a scene shows
_PAN: Final = (0.3, 0.7)
# A night picture exists for open ground; other places are darkened.
_NIGHT_PICTURE_FOR: Final = ("meadow",)
_GRADE: Final = {"evening": ((255, 128, 60), 0.26, 0.92), "night": ((22, 32, 86), 0.5, 0.74)}
_HEIGHT: Final = {  # of the frame, in a medium view
    "flower": 0.27, "hive": 0.38, "branch": 0.26, "tree": 0.6, "nest": 0.17, "house": 0.42,
    "rock": 0.16, "bush": 0.24,
}
_THING_VIEW: Final = {"wide": 0.85, "medium": 1.0, "close": 1.2}
_SIDES: Final = (0.82, 0.16)  # the first thing ahead of the subject, a second one behind
_HUNG_AT: Final = 0.30
# FEAT-101: where painted props stand, and how tall they are in a medium view.
_PROP_HEIGHT: Final = {"small": 0.18, "medium": 0.30, "large": 0.45}
_PROP_AT: Final = {"left": 0.16, "right": 0.82, "middle": 0.68}
_PAINTED_GROUND: Final = 0.79
# An approved prop code has its own height (``PROP_PLACE``), a little less or more by its size.
_CODE_SIZE: Final = {"small": 0.8, "medium": 1.0, "large": 1.3}
_SKY_AT: Final = 0.07  # the top of a thing of the sky, as a share of the frame's height
_LYING_ABOVE: Final = 0.8  # how much of a thing lying on the ground is above the feet line
_STAYING: Final = ("stay", "wag", "bob", "wave")  # the subject keeps its place
_BESIDE_AT: Final = 0.70  # where a standing prop is while the subject stays: close beside it
# No drawn thing stands in on a painting: a movement to a missing prop becomes one needing none.
_WITHOUT_GOAL: Final = {"go_to": "cross", "land_on": "enter"}
_NO_STRIP: Final = ("water", "sky")  # nothing grows in front of the feet there


@dataclass(frozen=True)
class Placed:
    name: str
    picture: Image.Image  # RGBA
    corner: tuple[int, int]
    anchored: bool = False


@dataclass
class Setting:
    stage: Stage
    backdrop: Backdrop
    size: tuple[int, int]
    zoom: float
    pan: tuple[float, float]  # the middle of the shown part, at the start and the end
    blur: float
    subject_size: float
    mirrored: bool  # the subject looks left, so the story runs to the left
    things: tuple[Placed, ...] = ()
    goal: tuple[float, float] | None = None  # shares of the frame, for a subject looking right
    perch: tuple[float, float] | None = None  # screen coordinates as shares, after mirroring
    painted: bool = False  # the picture behind was painted for this scene
    rain: bool = False
    # When the words say the subject travels: from, to (ms on the scene's clock) and the pace.
    travel: tuple[tuple[int, int, str], ...] = ()
    horizontal_inset: float = 0.0
    _kept: dict[str, Image.Image] = field(default_factory=dict, repr=False)
    _front: tuple[Image.Image, tuple[int, int]] | None = field(
        default=None, init=False, repr=False, compare=False
    )

    def _window(self, progress: float) -> tuple[float, float, float, float]:
        width, height = self.size
        start, end = self.pan
        middle = start + (end - start) * min(max(progress, 0.0), 1.0)
        inset = self.horizontal_inset
        left = min(max(middle - 0.5 / self.zoom, inset), 1.0 - 1.0 / self.zoom - inset)
        ground = self.backdrop.ground_y
        top = ground - ground / self.zoom  # the ground line does not move
        return (
            left * width, top * height,
            (left + 1 / self.zoom) * width, (top + 1 / self.zoom) * height,
        )

    def _viewed(self, picture: Image.Image, progress: float) -> Image.Image:
        if self.zoom <= 1.0001:
            return picture
        return picture.resize(self.size, Image.Resampling.BILINEAR, box=self._window(progress))

    def behind(self, seconds: float, progress: float) -> Image.Image:
        """The picture behind the subject at one instant (a new image each time)."""

        still = all(layer.drift == 0 for layer in self.backdrop.layers) or self.blur > 0
        if still:
            plate = self._kept.get("plate")
            if plate is None:
                plate = self._kept["plate"] = self.backdrop.at(0.0)
        else:
            plate = self.backdrop.at(seconds)
        fixed = still and self.pan[0] == self.pan[1]
        if fixed and "behind" in self._kept:
            return self._kept["behind"].copy()
        picture = self._viewed(plate, progress)
        if self.blur > 0:
            picture = picture.filter(ImageFilter.GaussianBlur(self.blur))
        if fixed:
            self._kept["behind"] = picture
        return picture.copy() if fixed or picture is plate and still else picture

    def front(self, progress: float) -> tuple[Image.Image, tuple[int, int]] | None:
        """The visible rows of foreground, resized with the same view as the scenery."""
        picture = self.backdrop.front
        if picture is None or self.stage.view == "close":
            return None
        fixed = self.pan[0] == self.pan[1] or self.zoom <= 1.0001
        if fixed and self._front is not None:
            return self._front
        if self.zoom > 1.0001:
            source = self._kept.get("front_source")
            if source is None:
                source = self._kept["front_source"] = picture.convert("RGBa")
            picture = self._viewed(source, progress)
        bounds = picture.getbbox()
        if bounds is None:
            return None
        # Pillow also resizes in premultiplied alpha for RGBA. Convert only the visible strip back.
        result = picture.crop(bounds).convert("RGBA"), (bounds[0], bounds[1])
        if fixed:
            self._front = result
        return result

    def shift(self, progress: float) -> int:
        """How far, in pixels, the things have moved with the picture behind them."""

        return round((self._window(0.0)[0] - self._window(progress)[0]) * self.zoom)


def _graded(picture: Image.Image, light: str) -> Image.Image:
    colour, share, brightness = _GRADE[light]
    shown = picture.convert("RGBA")
    alpha = shown.getchannel("A")
    flat = shown.convert("RGB")
    flat = Image.blend(flat, Image.new("RGB", flat.size, colour), share)
    result = ImageEnhance.Brightness(flat).enhance(brightness).convert("RGBA")
    result.putalpha(alpha)
    return result


def _lit(backdrop: Backdrop, light: str) -> Backdrop:
    layers = tuple(
        type(layer)(_graded(layer.image, light), layer.drift, layer.period)
        for layer in backdrop.layers
    )
    front = None if backdrop.front is None else _graded(backdrop.front, light)
    return Backdrop(backdrop.place, backdrop.ground_y, backdrop.size, layers, front)


def _standing(
    props: Sequence[PaintedProp], stage: Stage, size: tuple[int, int], ground: float,
    mirrored: bool, subject_width: int = 0,
) -> tuple[tuple[Placed, ...], tuple[float, float] | None]:
    """Painted props on the ground, each at a side of its own, and what the story goes to."""

    width, height = size
    placed: list[Placed] = []
    targets: dict[str, tuple[float, float]] = {}
    free = ["right", "left", "middle"]
    # An explicit destination is placed first so the subject heads toward that prop.
    def is_goal(prop: PaintedProp) -> bool:
        return prop.name == stage.goal or (
            stage.goal == "branch" and "branch" in prop.name.casefold()
        )

    ordered = sorted(props, key=lambda prop: not is_goal(prop))
    for index, prop in enumerate(ordered[: len(free)]):
        side = "right" if index == 0 else (prop.side if prop.side in free else free[0])
        free.remove(side)
        code = prop_code(prop.name)
        share, where = (_PROP_HEIGHT[prop.size], "stand") if code is None else PROP_PLACE[code]
        if code is not None:
            share *= _CODE_SIZE[prop.size]
        tall = max(8, round(height * share * _THING_VIEW[stage.view]))
        if code == "puddle":
            tall = max(tall, round(height * 0.13))
        wide = max(1, round(prop.picture.width * tall / prop.picture.height))
        obstacle = code in ("puddle", "fallen_leaves", "dry_branch")
        if code == "cloud" and wide > width * 0.28:
            tall = max(8, round(tall * width * 0.28 / wide))
            wide = round(width * 0.28)
        if wide > width * 0.4 and not obstacle:
            tall, wide = max(8, round(tall * width * 0.4 / wide)), round(width * 0.4)
        if obstacle:
            alpha = prop.picture.getchannel("A").getbbox()
            visible_width = alpha[2] - alpha[0] if alpha else prop.picture.width
            wide = max(wide, math.ceil(subject_width * prop.picture.width / visible_width))
        picture = prop.picture.resize((wide, tall), Image.Resampling.LANCZOS)
        if code is not None:
            texture = _crayon_texture(picture.size, f"placed/{code}", horizontal=False)
            picture = _textured(picture, texture)
        if stage.light != "day":
            picture = _graded(picture, stage.light)
        if where == "sky" and code in ("cloud", "rainbow"):
            picture.putalpha(picture.getchannel("A").point(lambda value: round(value * .88)))
        across = 0.72 if stage.action == "play" and prop.name == stage.goal else _PROP_AT[side]
        if code is not None and where == "stand" and index == 0 and stage.action in _STAYING:
            across = _BESIDE_AT  # the subject does not go to it: it is already beside it
        if code == "cloud":
            across = 0.55
        if obstacle:
            across = 0.5 if stage.action == "cross" else 0.45 + (subject_width + wide) / (2 * width)
        elif code == "seaweed" and stage.action == "go_to" and not is_goal(prop):
            across = 0.53
        bounds = picture.getchannel("A").getbbox() or (0, 0, wide, tall)
        is_ball = any(word in prop.name.casefold() for word in ("ball", "b\u00f3ng"))
        on_line = is_ball or (stage.action == "play" and prop.name == stage.goal)
        if stage.action == "land_on" and stage.goal == "branch" and is_goal(prop):
            top = round(height * .49 - tall / 2)
        elif where == "sky":
            top = round(height * _SKY_AT)
        elif where == "hang":
            top = round(height * _HUNG_AT - tall / 2)
        elif where == "lie":
            # Flat on the ground and seen from a little above: it reaches just under the feet.
            top = round(height * ground - _LYING_ABOVE * tall)
        else:
            top = (
                round(height * ground) - bounds[3] if on_line
                else round(height * (ground + 0.012)) - tall
            )
        left = min(max(round(width * across - wide / 2), 0), width - wide)
        if mirrored:
            picture = ImageOps.mirror(picture)
            left = width - left - wide
        placed.append(Placed(prop.name, picture, (left, top)))
        targets[side] = (across, (top + 0.2 * tall) / height)
    goal = next((targets[side] for side in ("right", "middle", "left") if side in targets), None)
    return tuple(placed), goal if stage.goal is not None else None


def _perch_site(placed: Sequence[Placed], size: tuple[int, int]) -> tuple[float, float] | None:
    branch = next((item for item in placed if "branch" in item.name.casefold()), None)
    if branch is None:
        return None
    alpha = branch.picture.getchannel("A")
    middle = alpha.width // 2
    strip = alpha.crop((max(0, middle - 2), 0, middle + 3, alpha.height)).point(
        [0] * 128 + [255] * 128,
    )
    if branch.anchored:
        # The landing stretch is level and runs across the centre of the drawn branch.
        support = alpha.crop((middle, 0, middle + 1, alpha.height)).point(
            [0] * 128 + [255] * 128
        ).getbbox()
        if support is not None:
            x, y = branch.corner
            return (x + middle) / size[0], (y + support[1]) / size[1]
    hit = strip.getbbox()
    if hit is None:
        return None
    # Find the broad wooden surface in the middle, below any leafy sprig.
    surface = hit[1]
    reach = max(1, alpha.width // 7)
    pixels = branch.picture.load()
    across = range(max(0, middle - reach), min(alpha.width, middle + reach))
    for y in range(surface, alpha.height):
        wood = sum(
            a > 128 and r > g + 12 and g > b + 12
            for r, g, b, a in (pixels[x, y] for x in across)
        )
        if wood >= reach:
            surface = y
            break
    left, top = branch.corner
    width, height = size
    return (left + middle) / width, (top + surface + 2) / height


def setting_for(
    stage: Stage,
    scene_index: int,
    size: tuple[int, int],
    *,
    key: str,
    facing: str | None = None,
    pictures: Mapping[str, Sequence[Picture]] | None = None,
    painted_things: Mapping[str, Image.Image] | None = None,
    painted: ScenePictures | None = None,
    rain: bool = False,
    bird: bool = False,
    plant: bool = False,
    subject_width: int = 0,
) -> Setting:
    """The surroundings of one scene. ``key`` keeps one video's pictures the same from scene to
    scene; approved paintings (``pictures``, ``painted_things``) take the place of drawn ones.
    What was painted for this scene (``painted``) comes first: its background was painted in the
    scene's light, and its props stand in the place of the drawn things.
    """

    painting = painted is not None and painted.background is not None
    props = () if painted is None else painted.props
    perch = stage.action == "land_on" and stage.goal == "branch"
    anchored_branch = bird and (perch or "branch" in stage.things
                                or any("branch" in prop.name.casefold() for prop in props))
    if anchored_branch:
        props = tuple(prop for prop in props if "branch" not in prop.name.casefold())
    if (
        painting and not perch and stage.action in _WITHOUT_GOAL
        and (not props or stage.goal is None)
    ):
        stage = replace(stage, action=_WITHOUT_GOAL[stage.action], goal=None)
    if painting:
        backdrop = painted_backdrop(painted.background, _PAINTED_GROUND, size, stage.place)
        if stage.place in _NO_STRIP:
            backdrop = replace(backdrop, front=None)
    else:
        night_picture = stage.light == "night" and stage.place in _NIGHT_PICTURE_FOR
        backdrop = backdrop_for("night" if night_picture else stage.place, size, key, pictures)
        if stage.light != "day" and not night_picture:
            backdrop = _lit(backdrop, stage.light)
    mirrored = facing == "left"
    # A painting enlarged far looks soft, and it is the scene: never blurred away.
    zoom = _ZOOM[stage.view] if not painting else min(_ZOOM[stage.view], _ZOOM["medium"])
    inset = _PLANT_PAINTED_INSET if plant and painting else 0.0
    if inset:
        zoom = max(zoom, 1.0 / (1.0 - 2 * inset))
    if stage.action == "cross":
        zoom = max(zoom, _TRAVEL_ZOOM)
        pan = _PAN[::-1] if mirrored else _PAN
    else:
        look = _LOOKS[scene_index % len(_LOOKS)]
        pan = (look, look)
    width, height = size
    placed: list[Placed] = []
    goal = None
    if props:
        standing, goal = _standing(props, stage, size, backdrop.ground_y, mirrored, subject_width)
        # Water plants grow within the water, not on the shore's ground line.
        if stage.place in ("water", "pond", "beach"):
            from sketch2life.infrastructure.story_video.layers.renderer import _water_band

            water = _water_band(backdrop)
            if water is not None:
                # The camera zoom keeps the ground fixed, but moves the water edges.
                offset = backdrop.ground_y * (1 - 1 / zoom)
                visible_top = (water[0] - offset) * zoom
                visible_bottom = (water[1] - offset) * zoom
                top = math.ceil(height * max(water[0], visible_top, 0))
                # Rooted near the sea floor, under water, not on the sand line.
                floor = water[1] - .04 * (water[1] - water[0])
                bottom = math.floor(height * min(floor, visible_bottom, 1))
                adjusted = []
                for item in standing:
                    if prop_code(item.name) == "seaweed":
                        available = bottom - top
                        if available < 1:
                            continue
                        picture = item.picture
                        box = picture.getchannel("A").getbbox()
                        if box:
                            picture = picture.crop(box)  # size the plant, not its empty margin
                        target = min(available, round(height * (water[1] - water[0]) * .9))
                        if target < 1:
                            continue
                        scale = target / picture.height
                        picture = picture.resize(
                            (max(1, round(picture.width * scale)), target),
                            Image.Resampling.LANCZOS,
                        )
                        left = min(max(0, item.corner[0]), width - picture.width)
                        item = replace(item, picture=picture,
                                       corner=(left, bottom - picture.height))
                    adjusted.append(item)
                standing = tuple(adjusted)
        placed.extend(standing)
    drawn = () if props or painting else stage.things[: len(_SIDES)]
    if anchored_branch:
        drawn = tuple(name for name in drawn if name != "branch")
        wide = max(8, round(width * .54))
        tall = max(8, round(height * .26 * _THING_VIEW[stage.view]))
        picture = perch_picture(wide, tall)
        if stage.light != "day":
            picture = _graded(picture, stage.light)
        if mirrored:
            picture = ImageOps.mirror(picture)
        top = round(height * (.55 if perch else _HUNG_AT) - tall / 2)
        left = 0 if mirrored else width - wide
        placed.insert(0, Placed("branch", picture, (left, top), anchored=True))
        if perch or stage.goal == "branch":
            goal = (.73, .55 if perch else _HUNG_AT)
    elif perch and "branch" not in drawn and not any("branch" in p.name.casefold() for p in props):
        drawn = (*drawn, "branch")
    if stage.action == "play" and stage.goal == "ball" and not any(p.name == "ball" for p in props):
        ball = thing_picture("ball", max(8, round(height * .10)))
        standing, goal = _standing(
            (PaintedProp("ball", "right", "small", ball),),
            stage, size, backdrop.ground_y, mirrored,
        )
        placed.extend(standing)
        drawn = tuple(name for name in drawn if name != "ball")
    for number, name in enumerate(drawn):
        tall = max(8, round(height * _HEIGHT[name] * _THING_VIEW[stage.view]))
        painted = (painted_things or {}).get(name)
        if painted is None:
            picture = thing_picture(name, tall)
        else:
            wide = max(1, round(painted.width * tall / painted.height))
            picture = painted.convert("RGBA").resize((wide, tall), Image.Resampling.LANCZOS)
        if stage.light != "day":
            picture = _graded(picture, stage.light)
        across = _SIDES[number]
        if name in HANGING:
            hang_at = .49 if name == "branch" and perch else _HUNG_AT
            top = round(height * hang_at - tall / 2)
            target = (across, hang_at + 0.12 * tall / height)
        else:
            top = round(height * (backdrop.ground_y + 0.012)) - tall
            target = (across, (top + 0.2 * tall) / height)
        left = round(width * across - picture.width / 2)
        left = min(max(left, 0), width - picture.width)
        if mirrored:
            picture = ImageOps.mirror(picture)
            left = width - left - picture.width
        placed.append(Placed(name, picture, (left, top)))
        if name == stage.goal:
            goal = target
    # Blend painted props with the local backdrop and soften their cut edges.
    background = backdrop.at(0).convert("RGB")
    blended = []
    for item in placed:
        if item.anchored or not any(prop.name == item.name for prop in props):
            blended.append(item)
            continue
        x, y = item.corner
        patch = background.crop((max(0, x), max(0, y), min(width, x + item.picture.width),
                                 min(height, y + item.picture.height)))
        if patch.width and patch.height:
            colour = tuple(round(c) for c in ImageStat.Stat(patch).mean[:3])
            picture = item.picture.copy()
            alpha = picture.getchannel("A")
            rgb = Image.blend(picture.convert("RGB"), Image.new("RGB", picture.size, colour), .15)
            edge = ImageChops.subtract(alpha, alpha.filter(ImageFilter.MinFilter(3)))
            jitter = random.Random("edge/" + item.name)
            noise = Image.new("L", picture.size)
            noise.putdata([jitter.randrange(110, 256)
                           for _ in range(picture.width * picture.height)])
            rough = ImageChops.multiply(edge, noise)
            alpha = ImageChops.add(ImageChops.subtract(alpha, edge), rough)
            rgb.putalpha(alpha)
            item = replace(item, picture=rgb)
        blended.append(item)
    placed = blended
    return Setting(
        stage=stage,
        backdrop=backdrop,
        size=size,
        zoom=zoom,
        pan=pan,
        blur=_SOFT * height / 720 if stage.view == "close" and not painting else 0.0,
        subject_size=VIEW_SIZE[stage.view],
        mirrored=mirrored,
        things=tuple(placed),
        goal=goal,
        perch=_perch_site(placed, size) if perch else None,
        painted=painting,
        rain=rain,
        horizontal_inset=inset,
    )


__all__ = ["Placed", "Setting", "VIEW_SIZE", "setting_for"]
