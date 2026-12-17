"""A folder that keeps redraws and painted places, so an image model is asked only once.

Layout: one directory per redrawn subject (``side.png``, ``front.png``,
``three_quarter_front.png``, ``rear.png``) and ``plates/<name>.png``. A picture in the folder is
used as it is; a missing one is asked from the Gemini designer or scenery, when the deployment
gives them one, and saved. With neither, the engine keeps its own fallback. Each picture is
logged as ``cache`` or ``gemini``. Local/test only.
"""

from __future__ import annotations

import hashlib
import logging
from collections.abc import Callable, Collection
from pathlib import Path
from typing import Any, Final

_LOG: Final = logging.getLogger(__name__)
_VIEWS: Final = ("front", "three_quarter_front", "rear")
_PLATES: Final = "plates"
_ROAD: Final = ("road", "bridge", "house", "sunset", "road_to_sun", "tree", "cloud", "obstacle")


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

    def __init__(self, folder: Path, painter: Any | None = None) -> None:
        self._folder = folder
        self._painter = painter
        self._chosen: dict[str, Path] = {}

    def design(
        self, cut_png: bytes, *, accept: Callable[[bytes], bool] = lambda found: True,
        living: bool = False,
    ) -> bytes | None:
        key = hashlib.sha256(cut_png).hexdigest()[:32]
        own = self._folder / key
        # This cut's own directory first; then the ones made beforehand, by any name.
        for subject in (own, *sorted(self._folder.glob("*"))):
            found = _read(subject / "side.png")
            if found is not None and accept(found):
                self._chosen[key] = subject
                _source("cache", "side")
                return found
        if self._painter is None:
            return None
        painted: bytes | None = self._painter.design(cut_png, accept=accept, living=living)
        if painted is None:
            return None
        _save(own / "side.png", painted)
        self._chosen[key] = own
        _source("gemini", "side")
        return painted

    def views(
        self, cut_png: bytes, *, accept: Callable[[bytes], bool] = lambda found: True,
        living: bool = False,
    ) -> dict[str, bytes]:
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
            painted = self._painter.views(cut_png, accept=accept, living=living, only=missing)
            for name, data in painted.items():
                _save(subject / f"{name}.png", data)
                views[name] = data
                _source("gemini", name)
        return views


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


__all__ = ["SavedDrawingDesigner", "SavedRideScenery"]
