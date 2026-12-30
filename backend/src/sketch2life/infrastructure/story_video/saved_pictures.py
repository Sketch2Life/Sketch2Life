"""A folder that keeps redraws and painted places, so an image model is asked only once.

Layout: one directory per redrawn subject (``side.png``, ``front.png``,
``three_quarter_front.png``, ``rear.png``) and ``plates/<name>.png``. A picture in the folder is
used as it is; a missing one is asked from the Gemini designer or scenery, when the deployment
gives them one, and saved. With neither, the engine keeps its own fallback. Each picture is
logged as ``cache`` or ``gemini``. Local/test only.
"""

from __future__ import annotations

import hashlib
import inspect
import logging
from collections.abc import Callable, Collection
from pathlib import Path
from typing import Any, Final

from sketch2life.infrastructure.story_video.layers.core.picture_library import (
    LIBRARY,
    PictureLibrary,
    current_subject,
)

_LOG: Final = logging.getLogger(__name__)
_SHEETS: Final = (
    "turnaround", "states", "motion", "drink", "swim", "flap", "rock", "bank", "gear", "smoke",
    "bend", "poses",
)
_PLATES: Final = "plates"
_ROAD: Final = ("road", "bridge", "house", "sunset", "road_to_sun", "tree", "cloud", "obstacle")


_VIEWS: Final = ("front", "three_quarter_front", "rear", "three_quarter_rear")  # of a redrawn road vehicle


def _read(path: Path) -> bytes | None:
    return path.read_bytes() if path.is_file() else None


def _save(path: Path, data: bytes) -> None:
    """A folder that cannot be written costs the cache, never the video."""

    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        part = path.with_suffix(".part")
        part.write_bytes(data)
        part.replace(path)
    except OSError:
        _LOG.warning("story_picture_not_saved item=%s", path.stem)


def _source(source: str, item: str) -> None:
    _LOG.info("story_picture source=%s item=%s", source, item)


class SavedDrawingDesigner:
    """The saved redraw that the engine accepts for a cut, else a new one from ``painter``."""

    def __init__(self, folder: Path | Callable[[], Path], painter: Any | None = None) -> None:
        self._root = folder  # a function when the folder is chosen per render (``PictureStore``)
        self._painter = painter
        self._chosen: dict[str, Path] = {}

    @property
    def _folder(self) -> Path:
        return self._root() if callable(self._root) else self._root

    def _subjects(self, own: Path) -> list[Path]:
        """Where a saved picture of this cut is looked for: its own directory, the one kept under
        the lesson subject's name, then the ones made beforehand, by any name."""

        subject = current_subject()
        named = [] if not subject else [self._folder / subject]
        found = [own, *named]
        return found + [path for path in sorted(self._folder.glob("*")) if path not in found]

    def design(
        self, cut_png: bytes, *, accept: Callable[[bytes], bool] = lambda found: True,
    ) -> bytes | None:
        """The clean redraw of a road vehicle: the saved one, else painted once and saved."""

        key = hashlib.sha256(cut_png).hexdigest()[:32]
        own = self._folder / key
        for subject in self._subjects(own):
            found = _read(subject / "side.png")
            if found is not None and accept(found):
                self._chosen[key] = subject
                _source("cache", "side")
                return found
        if self._painter is None:
            return None
        painted: bytes | None = self._painter.design(cut_png, accept=accept)
        if painted is None:
            return None
        _save(own / "side.png", painted)
        self._chosen[key] = own
        _source("gemini", "side")
        return painted

    def views(
        self, cut_png: bytes, *, accept: Callable[[bytes], bool] = lambda found: True,
    ) -> dict[str, bytes]:
        """The other sides of the vehicle ``design`` gave, from the same saved folder."""

        subject = self._chosen.get(hashlib.sha256(cut_png).hexdigest()[:32])
        if subject is None:
            return {}
        views: dict[str, bytes] = {}
        missing: list[str] = []
        for name in _VIEWS:
            found = _read(subject / f"{name}.png")
            if found is None:
                missing.append(name)
            elif accept(found):
                views[name] = found
                _source("cache", name)
        if missing and self._painter is not None:
            painted = self._painter.views(cut_png, accept=accept, only=missing)
            for name, data in painted.items():
                _save(subject / f"{name}.png", data)
                views[name] = data
                _source("gemini", name)
        return views

    def wagon(
        self, cut_png: bytes, *, kind: str, accept: Callable[[bytes], bool],
    ) -> bytes | None:
        if kind not in ("train", "high_speed_train"):
            return None
        key = hashlib.sha256(cut_png).hexdigest()[:32]
        target = self._folder / key / f"wagon.{kind}.png"
        found = _read(target)
        if found is not None and accept(found):
            _source("cache", target.stem)
            return found
        ask = getattr(self._painter, "wagon", None)
        if ask is None:
            return None
        painted: bytes | None = ask(cut_png, kind=kind, accept=accept)
        if painted is not None:
            _save(target, painted)
            _source("gemini", target.stem)
        return painted

    def sheets(
        self, cut_png: bytes, *, kind: str,
        accept: Callable[[str, bytes], bool] = lambda name, found: True,
        skip: frozenset[str] = frozenset(),
        bends: bool = False,
    ) -> dict[str, bytes]:
        """The saved character sheet (``model.png`` and the sheets drawn from it) that the
        engine accepts for a cut, else a new one from ``painter``; never the sheets in
        ``skip``. The ``bend`` sheet (three poses of bending down) is read, and asked of a
        painter that can draw it, only for a story that ``bends``."""

        key = hashlib.sha256(cut_png).hexdigest()[:32]
        own = self._folder / key
        for subject in self._subjects(own):
            model = _read(subject / "model.png")
            if model is None or not accept("model", model):
                continue
            found = {"model": model}
            for name in _SHEETS:
                if name in skip or (name == "bend" and not bends):
                    continue
                picture = _read(subject / f"{name}.png")
                if picture is not None and accept(name, picture):
                    found[name] = picture
            for name in found:
                _source("cache", name)
            self._chosen[key] = subject
            return found
        ask = getattr(self._painter, "sheets", None)
        if ask is None:
            return {}
        wanted: dict[str, Any] = {"skip": skip} if skip else {}
        if bends and "bends" in inspect.signature(ask).parameters:
            wanted["bends"] = True
        if hasattr(self._painter, "keep"):  # a board it does not use is kept to be looked at
            self._painter.keep = lambda name, data: _save(own / "rejected" / f"{name}.png", data)
        painted: dict[str, bytes] = ask(cut_png, kind=kind, accept=accept, **wanted)
        self._chosen[key] = own
        for name, data in painted.items():
            _save(own / f"{name}.png", data)
            _source("gemini", name)
        return painted

    def person(
        self, who: str, *, accept: Callable[[bytes], bool] = lambda found: True,
    ) -> bytes | None:
        """The saved companion drawn from these words, else a new one from ``painter``."""

        kept = self._folder / "companions" / hashlib.sha256(who.encode("utf-8")).hexdigest()[:32]
        found = _read(kept / "still.png")
        if found is not None and accept(found):
            _source("cache", "person")
            return found
        ask = getattr(self._painter, "person", None)
        painted: bytes | None = None if ask is None else ask(who, accept=accept)
        if painted is not None:
            _save(kept / "still.png", painted)
            _source("gemini", "person")
        return painted

    def walk(
        self, still_png: bytes, *, accept: Callable[[bytes], bool] = lambda found: True,
    ) -> bytes | None:
        """The saved walk sheet of a companion, else a new one from ``painter``."""

        kept = self._folder / "companions" / hashlib.sha256(still_png).hexdigest()[:32]
        found = _read(kept / "walk.png")
        if found is not None and accept(found):
            _source("cache", "walk")
            return found
        ask = getattr(self._painter, "walk", None)
        painted: bytes | None = None if ask is None else ask(still_png, accept=accept)
        if painted is not None:
            _save(kept / "walk.png", painted)
            _source("gemini", "walk")
        return painted


class SavedRideScenery:
    """The saved plates by name; a missing one is asked from ``painter``."""

    def __init__(self, folder: Path, painter: Any | None = None) -> None:
        self._plates = folder / _PLATES
        self._painter = painter

    def plates(self) -> dict[str, bytes]:
        paint = None if self._painter is None else self._painter.plates
        return self._take(_ROAD, None if paint is None else lambda names: paint(only=names))

    def places(self, names: tuple[str, ...]) -> dict[str, bytes]:
        return self._take(names, None if self._painter is None else self._painter.paint_places)

    def _take(
        self, names: tuple[str, ...],
        paint: Callable[[Collection[str]], dict[str, bytes]] | None,
    ) -> dict[str, bytes]:
        plates: dict[str, bytes] = {}
        missing: list[str] = []
        for name in names:
            found = _read(self._plates / f"{name}.png")
            if found is None:
                missing.append(name)
            else:
                plates[name] = found
                _source("cache", name)
        if missing and paint is not None:
            for name, data in paint(missing).items():
                if name in missing:
                    _save(self._plates / f"{name}.png", data)
                    plates[name] = data
                    _source("gemini", name)
        return plates


class LibraryScenery:
    """The approved places kept with the product, read as the subject of the drawing being
    prepared (``reading_as``): its own folder, then ``shared``, never another subject's. A place
    neither holds is reported as missing, then asked from ``painter`` and saved into the subject's
    folder, so it is painted once. Only the car has the road plates."""

    def __init__(self, painter: Any | None = None, folder: Path = LIBRARY) -> None:
        self._painter = painter
        self._folder = folder

    def _library(self) -> PictureLibrary:
        return PictureLibrary(self._folder, current_subject())

    def plates(self) -> dict[str, bytes]:
        library = self._library()
        if library.subject != "car":
            return {}
        found = self._take(library, _ROAD)
        missing = tuple(name for name in _ROAD if name not in found)
        if missing and self._painter is not None:
            painted = {n: d for n, d in self._painter.plates().items() if n in missing}
            self._keep(library, painted)
            found |= painted
        return found

    def way_plates(self) -> dict[str, bytes]:
        """What a walker's way is laid from: its own folder's trees, clouds and obstacles; the
        car's road is not for a walker."""

        library = self._library()
        if library.subject == "car":
            return {}
        return self._take(library, ("tree", "cloud", "obstacle"), report=False)

    def places(self, names: tuple[str, ...]) -> dict[str, bytes]:
        library = self._library()
        found = self._take(library, names)
        missing = tuple(name for name in names if name not in found)
        ask = getattr(self._painter, "places", None)
        if missing and ask is not None:
            painted = ask(missing)
            self._keep(library, painted)
            found |= painted
        return found

    def kept(self, names: tuple[str, ...]) -> dict[str, bytes]:
        """Only the places of ``names`` the library already holds for the subject: nothing is
        painted, nothing is reported missing (a place a story may use, not one it needs)."""

        return self._take(self._library(), names, report=False)

    @staticmethod
    def _keep(library: PictureLibrary, painted: dict[str, bytes]) -> None:
        for name, data in painted.items():
            if library.save(f"background.{name}.day.png", data) is not None:
                _source("gemini", name)

    @staticmethod
    def _take(
        library: PictureLibrary, names: tuple[str, ...], *, report: bool = True,
    ) -> dict[str, bytes]:
        found: dict[str, bytes] = {}
        for name in names:
            data = library.background_bytes(name, "day")
            if data is not None:
                found[name] = data
                _source("library", name)
            elif report:
                library.note_missing(f"background.{name}")
        return found


__all__ = ["LibraryScenery", "SavedDrawingDesigner", "SavedRideScenery"]
