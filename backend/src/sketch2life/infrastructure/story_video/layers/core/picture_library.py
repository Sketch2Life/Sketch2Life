"""Approved pictures kept with the product: the library the story video looks things up in first.

Layout (owner rule, 2026-12-18): one folder per subject (``cat``, ``elephant``, ``police_officer``,
``car`` ...) and one ``shared`` folder. A subject reads ONLY its own folder and ``shared``; it never
borrows a picture from another subject's folder. A file is ``background.<place code>.<light>.png``
or ``prop.<prop code>.png`` (a prop is stored already cut from its paper, RGBA, and serves every
light); ``prop.<prop code>.json`` beside a home's picture says where its way in is. A folder
inside ``shared`` (``shared/people``) is read too, one level deep. Without a subject only
``shared`` is read. A tag the subject's folder holds wins over ``shared``.

A tag that neither folder holds is a miss: it is reported (``missing()`` and a log line), the
caller asks the painter for it and saves the answer into the subject's folder with ``save``; it is
never drawn in code and never taken from another subject. Reading one asks no model.
"""

from __future__ import annotations

import json
import logging
import re
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path
from typing import Any, Final

from PIL import Image

from sketch2life.infrastructure.story_video.layers.core.doorway import WayIn, way_in_from

LIBRARY: Final = Path(__file__).resolve().parents[4] / "resources" / "picture_library"
SHARED: Final = "shared"
_LOG: Final = logging.getLogger(__name__)
_NAME: Final = re.compile(r"^[a-z0-9_]+$")
_TRAIN: Final = ("train", "tàu hỏa", "tàu hoả", "tàu cao tốc", "tàu hơi nước")
# The drawing recipes (FEAT-113) name a job ``police``; the story library keeps it as
# ``police_officer``.
_RECIPE_TO_FOLDER: Final = {"police": "police_officer"}
_missing: set[tuple[str, str]] = set()
_lock = threading.Lock()


def subject_folder(label: str | None, folder: Path = LIBRARY) -> str | None:
    """The library folder of the subject a drawing's label names; ``None`` when it has none."""

    if not label:
        return None
    from sketch2life.infrastructure.svg.recipe_guide import find_recipe  # lazy: heavy import

    named = label.casefold()
    found = "train" if any(word in named for word in _TRAIN) else None
    if found is None:
        recipe = find_recipe([label])
        found = None if recipe is None else recipe.subject_id
    if found is not None and not (folder / found).is_dir():
        found = _RECIPE_TO_FOLDER.get(found, found)
    if found is None or found == SHARED or not _NAME.match(found):
        return None
    return found if (folder / found).is_dir() else None


_current: ContextVar[str | None] = ContextVar("story_library_subject", default=None)


@contextmanager
def reading_as(subject: str | None) -> Iterator[None]:
    """Code that asks for pictures without being told the subject (the scenery source) reads the
    library as this subject while the block runs, in this thread only."""

    token = _current.set(subject)
    try:
        yield
    finally:
        _current.reset(token)


def current_subject() -> str | None:
    return _current.get()


def missing() -> tuple[str, ...]:
    """Every ``<subject>/<tag>`` asked for and not found since the last ``clear_missing``."""

    with _lock:
        return tuple(sorted(f"{subject}/{tag}" for subject, tag in _missing))


def clear_missing() -> None:
    with _lock:
        _missing.clear()


def needs_report(path: Path | None = None) -> str:
    """The NEEDS list: every ``<subject>/<tag>`` picture the library lacks, one per line, to be
    generated and stored. Empty when nothing is missing. Written to ``path`` when one is given and
    logged loudly: a miss is never hidden behind a stand-in."""

    lacking = missing()
    if not lacking:
        return ""
    text = "NEEDS (library pictures missing, generate and store them):\n" + "".join(
        f"  - {tag}\n" for tag in lacking
    )
    _LOG.error(text.rstrip())
    if path is not None:
        path.write_text(text, encoding="utf-8")
    return text


# A story names a place by its general code; a subject's folder may hold it under a narrower one.
_SAME_PLACE = {"yard": ("farmyard",)}


# Places that share the foreground painted for another one.
_FRONT_OF: Final = {
    "garden_pond": "pond", "stream": "pond", "river": "pond", "crossing": "street",
    "street_sunset": "street", "bedroom": "living_room", "home": "living_room",
}


class PictureLibrary:
    def __init__(self, folder: Path = LIBRARY, subject: str | None = None) -> None:
        if subject is not None and (subject == SHARED or not _NAME.match(subject)):
            raise ValueError("a library subject is a plain folder name")
        self._folder = folder
        self.subject = subject

    def for_subject(self, subject: str | None) -> PictureLibrary:
        """The same library read as another subject."""

        return PictureLibrary(self._folder, subject)

    def folders(self) -> tuple[Path, ...]:
        """The only folders this library reads, the subject's own first."""

        own = () if self.subject is None else (self._folder / self.subject,)
        return (*own, self._folder / SHARED)

    def find(self, name: str) -> Path | None:
        """The file called ``name`` in the subject's folder, else in ``shared`` (one level of
        folders inside each too); never in any other subject's folder."""

        for root in self.folders():
            for pattern in (name, f"*/{name}"):
                for path in sorted(root.glob(pattern)):
                    if path.is_file():
                        return path
        return None

    def _background_name(self, code: str, light: str) -> str:
        """The file of this place, else of the same place under a subject's own name for it."""

        for known in (code, *_SAME_PLACE.get(code, ())):
            name = f"background.{known}.{light}.png"
            if self.find(name) is not None:
                return name
        return f"background.{code}.{light}.png"

    def background(self, code: str, light: str) -> Image.Image | None:
        return self._read(self._background_name(code, light), "RGB")

    def background_bytes(self, code: str, light: str = "day") -> bytes | None:
        path = self.find(self._background_name(code, light))
        try:
            return None if path is None else path.read_bytes()
        except OSError:
            return None

    def foreground(self, place: str, *, green: bool = False) -> Image.Image | None:
        """What stands before the subject in ``place``: its own cut-out, else the one of every
        green place when it is one."""

        own = self._read(f"foreground.{_FRONT_OF.get(place, place)}.png", "RGBA")
        if own is None and green:
            own = self._read("foreground.green.png", "RGBA")
        return own

    def layer(self, kind: str, code: str) -> Image.Image | None:
        """One picture of a place built of layers: ``layer.far``, ``layer.ground``,
        ``layer.near`` or ``mid`` (a thing standing between the far land and the ground)."""

        return self._read(f"{kind}.{code}.png", "RGBA")

    def layouts(self) -> dict[str, Any]:
        """How the places built of layers are laid out (``layers.json`` of the shared shelf)."""

        note = LIBRARY / "shared" / "layers.json"
        if not note.is_file():
            return {}
        read: dict[str, Any] = json.loads(note.read_text(encoding="utf-8"))
        return read

    def prop(self, code: str) -> Image.Image | None:
        return self._read(f"prop.{code}.png", "RGBA")

    def way_in(self, code: str) -> WayIn | None:
        """Where the home shown by ``prop(code)`` is entered, when its picture has that note."""

        path = self.find(f"prop.{code}.png")
        if path is None:
            return None
        try:
            return way_in_from(json.loads(path.with_suffix(".json").read_text("utf-8")))
        except (OSError, ValueError):
            return None

    def note_missing(self, tag: str) -> None:
        """Report a tag that neither the subject's folder nor ``shared`` holds."""

        key = (self.subject or SHARED, tag)
        with _lock:
            new = key not in _missing
            _missing.add(key)
        if new:
            _LOG.warning("story_picture_missing subject=%s tag=%s", key[0], tag)

    def save(self, name: str, data: bytes) -> Path | None:
        """Keep a painted picture in the subject's own folder (``shared`` without a subject), so
        it is found next time. A folder that cannot be written costs the cache, not the video."""

        target = self._folder / (self.subject or SHARED) / name
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            part = target.with_suffix(".part")
            part.write_bytes(data)
            part.replace(target)
        except OSError:
            _LOG.warning("story_picture_not_saved item=%s", target.stem)
            return None
        return target

    def _read(self, name: str, mode: str) -> Image.Image | None:
        path = self.find(name)
        if path is None:
            return None
        try:
            with Image.open(path) as opened:
                return opened.convert(mode)
        except (OSError, ValueError):
            return None


__all__ = [
    "LIBRARY", "SHARED", "PictureLibrary", "clear_missing", "current_subject", "missing",
    "needs_report", "reading_as", "subject_folder",
]
