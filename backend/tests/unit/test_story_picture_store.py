"""Generated pictures are kept per run and reused; places and props are shared (FEAT-122)."""

from __future__ import annotations

from io import BytesIO
from pathlib import Path

from sketch2life.application.ports.core_foundation import run_object_prefix
from sketch2life.application.ports.object_storage import StoredObject
from sketch2life.infrastructure.story_video.picture_store import SHARED_PREFIX, PictureStore
from sketch2life.infrastructure.story_video.saved_pictures import SavedDrawingDesigner

RUN = "11111111-1111-4111-8111-111111111111"


class InMemoryObjectStorage:
    def __init__(self) -> None:
        self.kept: dict[str, bytes] = {}

    def put_object(self, key: str, body: BytesIO, **_: object) -> None:
        self.kept[key] = body.read()

    def get_object(self, key: str) -> StoredObject | None:
        data = self.kept.get(key)
        return None if data is None else StoredObject(BytesIO(data), len(data), "image/png", {})

    def delete_object(self, key: str) -> None:
        self.kept.pop(key, None)

    def list_keys(self, prefix: str) -> tuple[str, ...]:
        return tuple(sorted(key for key in self.kept if key.startswith(prefix)))


class _Painter:
    def __init__(self) -> None:
        self.painted = 0

    def design(self, cut_png: bytes, *, accept: object) -> bytes:
        self.painted += 1
        return b"redraw"


def _render(store: PictureStore, painter: _Painter, *, wanted: bool = True) -> bytes | None:
    with store.rendering(RUN, wanted=lambda: wanted):
        return SavedDrawingDesigner(store.run_folder, painter).design(b"cut")


def test_a_video_made_again_reuses_the_pictures_of_its_run(tmp_path: Path) -> None:
    storage, painter = InMemoryObjectStorage(), _Painter()
    store = PictureStore(storage, tmp_path)

    assert _render(store, painter) == b"redraw"
    assert _render(store, painter) == b"redraw"

    assert painter.painted == 1
    (key,) = storage.list_keys(run_object_prefix(RUN))
    assert key.endswith("/side.png")


def test_a_cancelled_run_uploads_nothing_and_a_closed_run_loses_its_pictures(
    tmp_path: Path,
) -> None:
    storage = InMemoryObjectStorage()
    store = PictureStore(storage, tmp_path)

    _render(store, _Painter(), wanted=False)
    assert storage.list_keys(run_object_prefix(RUN)) == ()

    _render(store, _Painter())
    assert store.forget_run(RUN) == 1
    assert storage.list_keys(run_object_prefix(RUN)) == ()


def test_a_painted_place_is_shared_with_another_worker(tmp_path: Path) -> None:
    storage = InMemoryObjectStorage()
    first, second = tmp_path / "first", tmp_path / "second"
    first.mkdir()
    second.mkdir()

    with PictureStore(storage, first).rendering(RUN, wanted=lambda: True):
        (first / "car").mkdir()
        (first / "car" / "background.park.day.png").write_bytes(b"park")
        (first / "car" / "notes.png").write_bytes(b"not shared")

    assert storage.list_keys(SHARED_PREFIX) == (SHARED_PREFIX + "car/background.park.day.png",)
    with PictureStore(storage, second).rendering(RUN, wanted=lambda: True):
        assert (second / "car" / "background.park.day.png").read_bytes() == b"park"
