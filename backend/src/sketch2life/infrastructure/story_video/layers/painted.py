"""The painted pictures of a scene: asked for, looked at and cut out before use (FEAT-101 P3).

A picture is used only when the painter made it, the vision check found nothing in it and, for a
prop, it can be cut from its paper: by name when a cutter (SAM 3) is given, else, and whenever its
mask is no good, by the colour of the paper. A prop named by an approved code is not painted at
all: the engine draws it (``things.prop_picture``). A rejected background can reuse an accepted
painting from another scene of the drawing. Failed props are omitted after their retries.
The same picture is painted and looked at once however many scenes ask for it.
"""

from __future__ import annotations

import hashlib
import io
import logging
import threading
from collections.abc import Mapping
from concurrent.futures import Future
from dataclasses import dataclass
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
from sketch2life.infrastructure.story_video.layers.art import (
    cut_subject,
    drawn_mask,
    paper_mask,
)
from sketch2life.infrastructure.story_video.layers.things import prop_picture

_LOG = logging.getLogger(__name__)
TRIES: Final = 3
_REMEMBERED: Final = 32
_MOST_COVER: Final = 0.97  # a "prop" wider and taller than this is a whole scene, not one thing
_LEAST_AREA: Final = 0.01  # of the picture; a smaller named cut is a speck
# A named cut holding less of what is drawn took only a piece (in P0a, a flower head without its
# stem): it is not used.
_KEPT_OF_DRAWN: Final = 0.8
_DRAWN_TALL: Final = 360  # pixels; an approved prop code is drawn this tall and placed smaller


@dataclass(frozen=True)
class PaintedProp:
    name: str
    side: str  # "left" | "right" | "middle"
    size: str  # "small" | "medium" | "large"
    picture: Image.Image  # RGBA, cut from its paper


@dataclass(frozen=True)
class ScenePictures:
    background: Image.Image | None = None  # RGB
    props: tuple[PaintedProp, ...] = ()
    # Every prop painted for the video's other scenes: a story's goal may be shown from them.
    reserve: tuple[PaintedProp, ...] = ()


_PictureKey = tuple[str, str, str, str]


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
    chosen = chosen or paper
    if chosen is None:
        return None
    art = cut_subject(picture, chosen)
    return None if art.whole_card else art.image


class PictureStudio:
    def __init__(
        self,
        painter: PicturePainterPort,
        checker: PictureCheckPort,
        cutter: PropCutterPort | None = None,
    ) -> None:
        self._painter = painter
        self._checker = checker
        self._cutter = cutter
        self._lock = threading.Lock()
        self._kept: dict[_PictureKey, Future[Image.Image | None]] = {}

    def ahead(self, drawing_sha256: str, direction: Mapping[str, Any], light: str) -> None:
        """Ask for a scene's first paintings; they are looked at when the scene is prepared."""

        self._painter.paint_ahead(
            [item.request(0) for item in _wanted(drawing_sha256, direction, light)]
        )

    def scene(
        self, drawing_sha256: str, direction: Mapping[str, Any], light: str
    ) -> ScenePictures:
        return self.scenes([(drawing_sha256, direction, light)])[0]

    def scenes(self, jobs: list[tuple[str, Mapping[str, Any], str]]) -> list[ScenePictures]:
        wanted = [_wanted(drawing, direction, light) for drawing, direction, light in jobs]
        pictures = self._pictures([item for group in wanted for item in group])
        accepted = [
            (index, group[0].key[0], picture)
            for index, group in enumerate(wanted)
            if (picture := pictures[group[0].key]) is not None
        ]
        scenes = []
        for index, ((drawing, direction, _light), group) in enumerate(zip(jobs, wanted, strict=True)):
            background = group[0]
            listed = []
            for prop in direction.get("props", ()):
                code = nearest_prop(prop["name_en"])
                picture = prop_picture(code, _DRAWN_TALL)
                if picture is not None:
                    listed.append(
                        PaintedProp(code, prop["side"], prop["size"], picture)
                    )
            props = tuple(listed)
            scenery = pictures[background.key]
            if scenery is None:
                nearby = [(abs(index - position), position, picture)
                          for position, owner, picture in accepted if owner == drawing]
                if nearby:
                    scenery = min(nearby, key=lambda item: item[:2])[2]
            scenes.append(ScenePictures(scenery, props))
        return scenes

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

    def _check(self, pictures: list[tuple[_Wanted, bytes, Image.Image]]) -> list[tuple[str, ...] | None]:
        if not pictures:
            return []
        asked = [(png, item.key[1], item.asked) for item, png, _picture in pictures]
        batch = getattr(self._checker, "check_pictures", None)
        groups = [asked] if batch is not None else [[item] for item in asked]
        checked: list[tuple[str, ...] | None] = []
        for group in groups:
            try:
                answers = batch(group) if batch is not None else [self._checker.check_picture(*group[0])]
                checked.extend(answers if len(answers) == len(group) else [None] * len(group))
            except VideoPipelineError as error:
                _LOG.warning("layers_picture_unchecked code=%s", error.code)
                checked.extend([None] * (len(asked) - len(checked)))
                break
        return checked

    def _make(
        self, mine: dict[_PictureKey, _Wanted], futures: Mapping[_PictureKey, Future[Image.Image | None]]
    ) -> None:
        """Paint and look until each of these pictures is accepted or has had every try."""

        waiting = list(mine.values())
        failed: set[_PictureKey] = set()  # not looked at to the end: asked for again next time
        try:
            for attempt in range(TRIES):
                if not waiting:
                    break
                try:
                    painted = self._painter.paint([item.request(attempt) for item in waiting])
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
                # A new background call would put the whole video back behind the painter's queue.
                waiting = [item for item in rejected if item.key[1] == "prop"]
        finally:
            with self._lock:
                for key in mine:
                    if not futures[key].done():
                        futures[key].set_result(None)
                    if key in failed and self._kept.get(key) is futures[key]:
                        del self._kept[key]


__all__ = ["TRIES", "PaintedProp", "PictureStudio", "ScenePictures"]
