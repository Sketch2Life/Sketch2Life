"""Generated story pictures kept in private object storage (FEAT-122).

Two prefixes are copied to local folders before a render and new files are uploaded after it:

* ``parent/<run_id>/pictures/<version>/``: pictures made from the child's drawing. They have no
  metadata row, so the run purge sweeps them on cancel and delete; ``forget_run`` removes them
  once the run is closed and the video can no longer be made again.
* ``library/pictures/<version>/``: places and props painted from codes only, shared by all runs.

A storage failure never fails a video: the picture is painted again next time.
"""

from __future__ import annotations

import io
import logging
import tempfile
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path, PurePosixPath

from sketch2life.application.ports.core_foundation import run_object_prefix
from sketch2life.application.ports.object_storage import ObjectStorageFailure, ObjectStoragePort

_LOG = logging.getLogger(__name__)

PICTURE_VERSION = "p1"  # raise when the picture prompts change
SHARED_PREFIX = f"library/pictures/{PICTURE_VERSION}/"
_SHARED_NAMES = ("background.", "prop.")
_TYPES = {".png": "image/png", ".json": "application/json"}


def _snapshot(folder: Path) -> dict[str, tuple[int, int]]:
    found: dict[str, tuple[int, int]] = {}
    for path in folder.rglob("*"):
        if path.suffix in _TYPES and path.is_file():
            stat = path.stat()
            found[path.relative_to(folder).as_posix()] = (stat.st_size, stat.st_mtime_ns)
    return found


class PictureStore:
    def __init__(self, storage: ObjectStoragePort, library: Path) -> None:
        self._storage = storage
        self._library = library
        self._folder: Path | None = None  # the worker renders one video at a time

    def run_folder(self) -> Path:
        if self._folder is None:
            raise RuntimeError("run pictures are read only while a run is rendered")
        return self._folder

    @contextmanager
    def rendering(self, run_id: str, *, wanted: Callable[[], bool]) -> Iterator[None]:
        """The pictures of ``run_id`` for one render; nothing is uploaded unless ``wanted()``."""

        prefix = f"{run_object_prefix(run_id)}pictures/{PICTURE_VERSION}/"
        with tempfile.TemporaryDirectory(prefix="s2l-pictures-") as name:
            folder = Path(name)
            self._pull(prefix, folder)
            self._pull(SHARED_PREFIX, self._library)
            own, shared = _snapshot(folder), _snapshot(self._library)
            self._folder = folder
            try:
                yield
            finally:
                self._folder = None
                self._push(SHARED_PREFIX, self._library, shared, names=_SHARED_NAMES)
                if wanted():
                    self._push(prefix, folder, own)

    def forget_run(self, run_id: str) -> int:
        """Delete every kept picture of a run, of any version."""

        keys = self._storage.list_keys(f"{run_object_prefix(run_id)}pictures/")
        for key in keys:
            self._storage.delete_object(key)
        return len(keys)

    def _pull(self, prefix: str, folder: Path) -> None:
        try:
            for key in self._storage.list_keys(prefix):
                relative = PurePosixPath(key[len(prefix):])
                unsafe = relative.is_absolute() or ".." in relative.parts
                if unsafe or relative.suffix not in _TYPES:
                    continue
                target = folder.joinpath(*relative.parts)
                if target.exists():
                    continue
                stored = self._storage.get_object(key)
                if stored is None:
                    continue
                try:
                    data = stored.body.read()
                finally:
                    stored.body.close()
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
        except (ObjectStorageFailure, OSError):
            _LOG.warning("story_picture_store_read_failed")

    def _push(
        self, prefix: str, folder: Path, before: dict[str, tuple[int, int]],
        *, names: tuple[str, ...] = (),
    ) -> None:
        try:
            for relative, state in _snapshot(folder).items():
                path = folder / relative
                if before.get(relative) == state or (names and not path.name.startswith(names)):
                    continue
                data = path.read_bytes()
                self._storage.put_object(
                    prefix + relative, io.BytesIO(data), content_type=_TYPES[path.suffix],
                    content_length=len(data), metadata={},
                )
        except (ObjectStorageFailure, OSError):
            _LOG.warning("story_picture_store_write_failed")


__all__ = ["PICTURE_VERSION", "SHARED_PREFIX", "PictureStore"]
