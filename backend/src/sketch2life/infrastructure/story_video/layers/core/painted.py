"""The painted pictures of a scene: asked for, looked at and cut out before use (FEAT-101 P3).

A picture is used only when the painter made it, the vision check found nothing in it and, for a
prop, it can be cut from its paper: by name when a cutter (SAM 3) is given, else, and whenever its
mask is no good, by the colour of the paper. Nothing is drawn in code.
A run-specific painter also paints props and retries scenery before same-place reuse.
A studio with a library uses the subject's approved picture of a code first (the subject's own
folder, then ``shared``; see ``picture_library``) and asks the painter only for a code the
library has none of; what the painter makes is saved into the subject's folder. A code with
neither a library picture nor a painted one is reported missing and left out, never drawn and
never taken from another subject. Each scene logs where every piece came from: ``library`` or
``gemini`` (the painter).
The same picture is painted and looked at once however many scenes ask for it.
"""

from __future__ import annotations

import hashlib
import io
import logging
import re
import threading
from collections.abc import Callable, Mapping, Sequence
from concurrent.futures import Future
from dataclasses import dataclass, replace
from typing import Any, Final

from PIL import Image, ImageChops, ImageDraw

from sketch2life.application.video_pipeline.ports import (
    PictureCheckPort,
    PicturePainterPort,
    PictureRequest,
    PropCutterPort,
    VideoPipelineError,
)
from sketch2life.domain.story_video.approved_catalogue import nearest_place, nearest_prop
from sketch2life.infrastructure.story_video.layers.core.art import (
    cut_subject,
    drawn_mask,
    paper_mask,
)
from sketch2life.infrastructure.story_video.layers.core.doorway import (
    WayIn,
    kind_of,
    way_in_seen,
)
from sketch2life.infrastructure.story_video.layers.core.picture_library import PictureLibrary

_LOG = logging.getLogger(__name__)
TRIES: Final = 3
_REMEMBERED: Final = 32
_MOST_COVER: Final = 0.97  # a "prop" wider and taller than this is a whole scene, not one thing
_OPENING: Final = 0.03  # of a thing's area: a flat white patch this large inside it is a hole
_LEAST_AREA: Final = 0.01  # of the picture; a smaller named cut is a speck
# A named cut holding less of what is drawn took only a piece (in P0a, a flower head without its
# stem): it is not used.
_KEPT_OF_DRAWN: Final = 0.8


@dataclass(frozen=True)
class PaintedProp:
    name: str
    side: str  # "left" | "right" | "middle"
    size: str  # "small" | "medium" | "large"
    picture: Image.Image  # RGBA, cut from its paper
    way_in: WayIn | None = None  # a home's door and ramp, when its picture came with them
    # Painted for this video (not the code drawing, not a library picture): its colour is kept.
    painted: bool = False
    # Where the picture came from: "library" or "gemini" (the painter).
    source: str = "library"


@dataclass(frozen=True)
class ScenePictures:
    background: Image.Image | None = None  # RGB
    props: tuple[PaintedProp, ...] = ()
    # Every prop painted for the video's other scenes: a story's goal may be shown from them.
    reserve: tuple[PaintedProp, ...] = ()
    # Where the background came from ("library", "gemini"); empty when the scene has none.
    background_source: str = ""
    # The place code of the background, for the source log.
    place: str = ""
    day_places: Mapping[str, tuple[Image.Image, str]] | None = None

    @property
    def sources(self) -> tuple[tuple[str, str, str], ...]:
        """Per piece of the scene: (kind, code, source), kind "background" or "prop"."""

        pieces = [("prop", prop.name, prop.source) for prop in self.props]
        if self.background is not None and self.background_source:
            pieces.insert(0, ("background", self.place, self.background_source))
        return tuple(pieces)


_PictureKey = tuple[str, str, str, str]

# What the words of a scene put into it though its script lists no such thing: (the library's
# prop, the places it belongs in, the words). A cook picks vegetables into a basket and stirs
# the soup in a pot on its stove.
_TOLD_THINGS: Final = (
    ("basket", frozenset({"village_market", "kitchen"}),
     re.compile(r"(?<!\w)(giỏ|rổ)(?!\w)", re.IGNORECASE)),
    ("cooking_pot", frozenset({"kitchen"}), re.compile(r"(?<!\w)khuấy(?!\w)", re.IGNORECASE)),
)


def told_things(
    scenes: Sequence[ScenePictures], said: Sequence[str], library: PictureLibrary | None,
) -> list[ScenePictures]:
    """The scenes with the things their words tell of and their script left out, as far as the
    library has a picture of them (one it lacks is reported missing, never drawn in code)."""

    told = list(scenes)
    if library is None:
        return told
    for index, (scene, words) in enumerate(zip(scenes, said, strict=False)):
        for code, places, spoken in _TOLD_THINGS:
            if (scene.place not in places or not spoken.search(words)
                    or any(prop.name == code for prop in scene.props)):
                continue
            picture = library.prop(code)
            if picture is None:
                library.note_missing(f"prop.{code}")
                continue
            told[index] = scene = replace(
                scene, props=(*scene.props, PaintedProp(code, "middle", "small", picture)))
    return told


def burning_before(scenes: list[ScenePictures]) -> list[ScenePictures]:
    """A fire does not start with the words that put it out: it already burns in the scenes just
    before, as long as they show the same place (the firefighter comes to a fire that is there).
    Those scenes get the same picture of the fire; nothing else of theirs changes."""

    told = list(scenes)
    for index in range(len(told) - 1, 0, -1):
        fire = next((prop for prop in told[index].props if "fire" in prop.name), None)
        before = told[index - 1]
        if (fire is None or not told[index].place or before.place != told[index].place
                or any("fire" in prop.name for prop in before.props)):
            continue
        told[index - 1] = replace(before, props=(*before.props, fire))
    return told


@dataclass(frozen=True, slots=True)
class _Wanted:
    key: _PictureKey  # drawing, kind, words, light
    asked: str

    def request(self, attempt: int) -> PictureRequest:
        drawing, kind, text, light = self.key
        seed = hashlib.sha256(f"{drawing}/{kind}/{text}/{light}/{attempt}".encode()).digest()
        return PictureRequest(kind, text, light, int.from_bytes(seed[:4], "big") % 2**31)


def _wanted(
    drawing_sha256: str, direction: Mapping[str, Any], light: str
) -> list[_Wanted]:
    background = nearest_place(direction["background_en"])
    listed = [_Wanted((drawing_sha256, "background", background, light), background)]
    return listed


def _decoded(png: bytes) -> Image.Image | None:
    try:
        with Image.open(io.BytesIO(png)) as opened:
            return opened.convert("RGB")
    except (OSError, ValueError):
        return None


def _one_thing(mask: Image.Image | None, size: tuple[int, int]) -> Image.Image | None:
    """The mask as black and white when it marks one thing: not a speck and not the whole frame."""

    if mask is None or mask.size != size:
        return None
    black_white = mask.convert("L").point(lambda value: 255 if value >= 128 else 0)
    box = black_white.getbbox()
    if box is None or black_white.histogram()[255] < _LEAST_AREA * size[0] * size[1]:
        return None
    full = (
        box[2] - box[0] >= _MOST_COVER * size[0] and box[3] - box[1] >= _MOST_COVER * size[1]
    )
    return None if full else black_white


def _joined(named: Image.Image, drawn: Image.Image) -> Image.Image:
    """``named`` and the drawn pixels that hang together with it; a mark elsewhere is left."""

    both = ImageChops.lighter(named, drawn)
    while box := ImageChops.darker(both, named).point(lambda value: 255 * (value == 255)).getbbox():
        left, top, right, _bottom = box
        row = ImageChops.darker(both, named).crop((left, top, right, top + 1))
        ImageDraw.floodfill(both, (left + row.tobytes().index(255), top), 128)
    return both.point(lambda value: 255 * (value == 128))


def _opened(picture: Image.Image, mask: Image.Image) -> Image.Image:
    """``mask`` without the bare paper it closes in: a large flat white patch inside an outline
    is an opening (under a stall's roof), not paint, and the place behind must show in it."""

    red, green, blue = picture.split()
    low = ImageChops.darker(ImageChops.darker(red, green), blue)
    bare = ImageChops.darker(low.point(lambda v: 255 if v >= 250 else 0), mask)
    least = _OPENING * mask.histogram()[255]
    hole = Image.new("L", mask.size)
    while box := bare.getbbox():
        left, top, right, _bottom = box
        row = bare.crop((left, top, right, top + 1)).tobytes()
        ImageDraw.floodfill(bare, (left + row.index(255), top), 128)
        patch = bare.point(lambda v: 255 if v == 128 else 0)
        if patch.histogram()[255] >= least:
            hole = ImageChops.lighter(hole, patch)
        bare = bare.point(lambda v: 0 if v == 128 else v)
    return ImageChops.subtract(mask, hole)


def _cut(picture: Image.Image, named: Image.Image | None) -> Image.Image | None:
    """A prop on a clear ground, from both cuts: all the named mask marks, and what is drawn
    inside the paper cut and joined to it. So the named mask decides about white, and colour keeps
    itself. A named mask that misses much of the drawing is not used; without one the paper cut
    stands.
    """

    paper = _one_thing(paper_mask(picture), picture.size)
    chosen = _one_thing(named, picture.size)
    if chosen is not None and paper is not None:
        drawn = ImageChops.darker(drawn_mask(picture), paper)
        shared = ImageChops.darker(chosen, drawn).histogram()[255]
        if shared < _KEPT_OF_DRAWN * drawn.histogram()[255]:
            chosen = paper
        else:
            chosen = _joined(chosen, drawn)
    if chosen is None and paper is not None:
        chosen = _opened(picture, paper)  # no named mask to say what white is paint
    if chosen is None:
        return None
    art = cut_subject(picture, chosen)
    return None if art.whole_card else art.image


def _plate(library: PictureLibrary, place: str, light: str) -> Image.Image | None:
    """The library's plate of ``place`` in ``light``; else its day plate (lit later)."""

    found = library.background(place, light)
    if found is None and light != "day":
        found = library.background(place, "day")
    return found


def _drawn_props(
    direction: Mapping[str, Any],
    painted: Mapping[str, Image.Image | None] | None = None,
    library: PictureLibrary | None = None,
) -> tuple[PaintedProp, ...]:
    """The library's picture, else a checked, cut painting; a prop with neither is reported
    missing and left out."""

    listed = []
    for prop in direction.get("props", ()):
        code = nearest_prop(prop["name_en"])
        picture = library.prop(code) if library is not None else None
        way_in = None if picture is None or library is None else library.way_in(code)
        source = "library"
        was_painted = False
        if picture is None:
            picture = (painted or {}).get(code)
            was_painted = picture is not None
            source = "gemini"
        if picture is None:
            if library is not None:
                library.note_missing(f"prop.{code}")
            continue
        if picture is not None and way_in is None and kind_of(code) == "home":
            # A home painted for this video, or one whose picture came without a note, is
            # looked at for its door and the ramp up to it.
            way_in = way_in_seen(picture)
        if picture is not None:
            listed.append(PaintedProp(
                code, prop["side"], prop["size"], picture, way_in, was_painted, source,
            ))
    return tuple(listed)


class PictureStudio:
    def __init__(
        self,
        painter: PicturePainterPort | None,
        checker: PictureCheckPort,
        cutter: PropCutterPort | None = None,
        *,
        run_painter: Callable[[], PicturePainterPort] | None = None,
        library: PictureLibrary | None = None,
    ) -> None:
        self._library = library
        self._run_painter = run_painter
        self._painter = painter
        self._checker = checker
        self._cutter = cutter
        self._lock = threading.Lock()
        self._kept: dict[_PictureKey, Future[Image.Image | None]] = {}

    def _library_of(self, subject: str | None) -> PictureLibrary | None:
        return None if self._library is None else self._library.for_subject(subject)

    def ahead(
        self, drawing_sha256: str, direction: Mapping[str, Any], light: str,
        subject: str | None = None,
    ) -> None:
        """Ask for a scene's first paintings; they are looked at when the scene is prepared."""

        if self._painter is None:
            return
        library = self._library_of(subject)
        wanted = [
            item for item in _wanted(drawing_sha256, direction, light)
            if self._library_background(item, library) is None
        ]
        if wanted:
            self._painter.paint_ahead([item.request(0) for item in wanted])

    @staticmethod
    def _library_background(item: _Wanted, library: PictureLibrary | None) -> Image.Image | None:
        """The approved picture of this place and light, if the library has one."""

        if library is None:
            return None
        return _plate(library, item.asked, item.key[3])

    def scene(
        self, drawing_sha256: str, direction: Mapping[str, Any], light: str,
        subject: str | None = None,
    ) -> ScenePictures:
        return self.scenes([(drawing_sha256, direction, light)], subject=subject)[0]

    def scenes(
        self, jobs: list[tuple[str, Mapping[str, Any], str]], subject: str | None = None,
    ) -> list[ScenePictures]:
        """The pictures of every scene of one subject's video."""

        if self._painter is None:
            return self.drawn(jobs, subject=subject)
        library = self._library_of(subject)
        wanted = [_wanted(drawing, direction, light) for drawing, direction, light in jobs]
        # The approved library picture is used first: only what it lacks is asked of the painter.
        approved = [self._library_background(group[0], library) for group in wanted]
        if self._run_painter:
            for (drawing, direction, light), group in zip(jobs, wanted, strict=True):
                for prop in direction.get("props", ()):
                    code = nearest_prop(prop["name_en"])
                    if library is None or library.prop(code) is None:
                        group.append(_Wanted((drawing, "prop", code, light), code))
        pictures = self._pictures([
            item for group, kept in zip(wanted, approved, strict=True)
            for item in (group[1:] if kept is not None else group)
        ])
        accepted = [
            (index, group[0].key, picture)
            for index, (group, kept) in enumerate(zip(wanted, approved, strict=True))
            if kept is None and (picture := pictures[group[0].key]) is not None
        ]
        scenes = []
        for index, ((drawing, direction, _light), group, kept) in enumerate(
            zip(jobs, wanted, approved, strict=True)
        ):
            background = group[0]
            props = _drawn_props(
                direction, {p.asked: pictures[p.key] for p in group[1:]}, library
            )
            for found in props:
                if found.source == "gemini" and library is not None:
                    self._keep(library, f"prop.{found.name}", found.picture)
            scenery = kept
            scenery_place = background.asked
            source = "library"
            if scenery is None:
                scenery = pictures[background.key]
                source = "gemini"
                if scenery is not None and library is not None:
                    stem = f"background.{background.asked}.{background.key[3]}"
                    self._keep(library, stem, scenery)
            if scenery is None:
                nearby = [
                    (abs(index - position), position, picture, key[2])
                    for position, key, picture in accepted
                    if key[0] == drawing and (not self._run_painter or key[2] == background.asked)
                ]
                if nearby:
                    _, _, scenery, scenery_place = min(nearby, key=lambda item: item[:2])
            if scenery is None and library is not None:
                library.note_missing(f"background.{background.asked}")
            scene = ScenePictures(
                scenery, props, background_source=source if scenery is not None else "",
                place=scenery_place,
            )
            self._log(scene)
            scenes.append(scene)
        return burning_before(scenes)

    @staticmethod
    def _keep(library: PictureLibrary, stem: str, picture: Image.Image) -> None:
        """A picture the painter made is kept in the subject's folder: painted once."""

        out = io.BytesIO()
        picture.save(out, "PNG")
        library.save(f"{stem}.png", out.getvalue())

    @staticmethod
    def _log(scene: ScenePictures) -> None:
        """Where each piece of a scene came from; codes only, nothing about the child."""

        _LOG.info(
            "layers_scene_sources %s",
            " ".join(f"{kind}:{code}={source}" for kind, code, source in scene.sources),
        )

    def drawn(
        self, jobs: list[tuple[str, Mapping[str, Any], str]], subject: str | None = None,
    ) -> list[ScenePictures]:
        """The scenes without any painting asked for: the library's pictures only; what it lacks
        is reported missing.
        """

        library = self._library_of(subject)
        scenes = []
        for _drawing, direction, light in jobs:
            place = nearest_place(direction["background_en"])
            background = _plate(library, place, light) if library else None
            if background is None and library is not None:
                library.note_missing(f"background.{place}")
            scene = ScenePictures(
                background, _drawn_props(direction, library=library),
                background_source="library" if background is not None else "", place=place,
            )
            self._log(scene)
            scenes.append(scene)
        return burning_before(scenes)

    def _pictures(self, wanted: list[_Wanted]) -> dict[_PictureKey, Image.Image | None]:
        mine: dict[_PictureKey, _Wanted] = {}
        futures: dict[_PictureKey, Future[Image.Image | None]] = {}
        with self._lock:
            for item in wanted:
                future = self._kept.get(item.key)
                if future is None:
                    if len(self._kept) >= _REMEMBERED:
                        self._kept.pop(next(iter(self._kept)))
                    future = self._kept[item.key] = Future()
                    mine[item.key] = item
                futures[item.key] = future
        if mine:
            self._make(mine, futures)
        return {key: future.result() for key, future in futures.items()}

    def _masks(self, props: list[tuple[_Wanted, bytes, Image.Image]]) -> list[Any]:
        """The named cut of every accepted prop, asked for in one call; none without a cutter."""

        if self._cutter is None or not props:
            return [None] * len(props)
        try:
            masks = self._cutter.cut_things([(png, item.asked) for item, png, _picture in props])
        except VideoPipelineError as error:
            _LOG.warning("layers_prop_cutter_unavailable code=%s", error.code)
            return [None] * len(props)
        return list(masks) if len(masks) == len(props) else [None] * len(props)

    def _check(
        self, pictures: list[tuple[_Wanted, bytes, Image.Image]]
    ) -> list[tuple[str, ...] | None]:
        if not pictures:
            return []
        asked = [(png, item.key[1], item.asked) for item, png, _picture in pictures]
        batch = getattr(self._checker, "check_pictures", None)
        groups = [asked] if batch is not None else [[item] for item in asked]
        checked: list[tuple[str, ...] | None] = []
        for group in groups:
            try:
                answers = (
                    batch(group)
                    if batch is not None
                    else [self._checker.check_picture(*group[0])]
                )
                checked.extend(answers if len(answers) == len(group) else [None] * len(group))
            except VideoPipelineError as error:
                _LOG.warning("layers_picture_unchecked code=%s", error.code)
                checked.extend([None] * (len(asked) - len(checked)))
                break
        return checked

    def _make(
        self,
        mine: dict[_PictureKey, _Wanted],
        futures: Mapping[_PictureKey, Future[Image.Image | None]],
    ) -> None:
        """Paint and look until each of these pictures is accepted or has had every try."""

        waiting = list(mine.values())
        failed: set[_PictureKey] = set()  # not looked at to the end: asked for again next time
        try:
            painter = self._run_painter() if self._run_painter else self._painter
            if painter is None:
                return
            for attempt in range(TRIES):
                if not waiting:
                    break
                try:
                    painted = painter.paint([item.request(attempt) for item in waiting])
                except VideoPipelineError as error:
                    _LOG.warning("layers_pictures_unavailable code=%s", error.code)
                    failed.update(item.key for item in waiting)
                    break
                rejected = []
                props: list[tuple[_Wanted, bytes, Image.Image]] = []
                decoded = []
                for item, png in zip(waiting, painted, strict=True):
                    picture = _decoded(png)
                    if picture is None:
                        rejected.append(item)
                    else:
                        decoded.append((item, png, picture))
                answers = self._check(decoded)
                for (item, png, picture), problems in zip(decoded, answers, strict=True):
                    kind = item.key[1]
                    if problems is None:
                        failed.add(item.key)
                        continue
                    if problems:
                        _LOG.info(
                            "layers_picture_rejected kind=%s attempt=%d problems=%s",
                            kind, attempt, ",".join(problems),
                        )
                        rejected.append(item)
                    elif kind == "background":
                        futures[item.key].set_result(picture)
                    else:
                        props.append((item, png, picture))
                if any(answer is None for answer in answers):
                    failed.update(item.key for item in rejected)
                    break
                for (item, _png, picture), mask in zip(props, self._masks(props), strict=True):
                    cut = _cut(picture, mask)
                    if cut is None:
                        _LOG.info("layers_prop_not_cut attempt=%d", attempt)
                        rejected.append(item)
                    else:
                        futures[item.key].set_result(cut)
                waiting = [
                    item for item in rejected if self._run_painter or item.key[1] == "prop"
                ]
        finally:
            with self._lock:
                for key in mine:
                    if not futures[key].done():
                        futures[key].set_result(None)
                        if self._run_painter:
                            failed.add(key)
                    if key in failed and self._kept.get(key) is futures[key]:
                        del self._kept[key]


__all__ = ["TRIES", "PaintedProp", "PictureStudio", "ScenePictures"]
