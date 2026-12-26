"""Build bounded review images from the backgrounds and props used by Layers (G3).

Every asset is identified by a SHA-256 of the pixels the renderer composes. The thumbnails of a
grid exist only for the model and are never the hashed subject. A grid verdict cannot name one
tile, so it applies to every asset of that grid.
"""

from __future__ import annotations

import hashlib
import io
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass

from PIL import Image

from sketch2life.application.services.video_check_bound import (
    MAX_COMPOSED_ASSETS,
    TILES_PER_GRID,
)
from sketch2life.application.video_pipeline.ports import (
    AssetVerdict,
    VideoPipelineCancelled,
    VideoPipelineError,
)
from sketch2life.domain.safety_receipt import (
    PICTURE_CHECKS_PER_SUBJECT,
    PictureDecision,
    SafetyVerdict,
)
from sketch2life.infrastructure.story_video.layers.core.backdrop import Backdrop

# 392 x 224 leaves a 384 x 216 picture inside the margin.
_CELL = (392, 224)
_COLUMNS = 3
MAX_TILES = TILES_PER_GRID
RECEIPT_WRITE_FAILED = "G3_RECEIPT_WRITE_FAILED"
ASSET_LIMIT_EXCEEDED = "G3_ASSET_LIMIT_EXCEEDED"


@dataclass(frozen=True, slots=True)
class AssetTile:
    kind: str  # "BACKGROUND" | "PROP"
    sha256: str
    tile: Image.Image  # shown to the model


def composed_digest(picture: Image.Image) -> str:
    shown = picture.convert("RGBA")
    framed = b"s2l.composed-asset.v1\n%dx%d\n" % shown.size
    return hashlib.sha256(framed + shown.tobytes()).hexdigest()


def picture_tile(kind: str, picture: Image.Image) -> AssetTile:
    return AssetTile(kind, composed_digest(picture), picture)


def backdrop_tile(backdrop: Backdrop) -> AssetTile:
    """The picture behind: every layer the renderer composes, with how it moves."""

    digest = hashlib.sha256(b"s2l.composed-backdrop.v1\n%dx%d\n" % backdrop.size)
    for layer in backdrop.layers:
        digest.update(f"{layer.drift!r}|{layer.period!r}|".encode("ascii"))
        digest.update(composed_digest(layer.image).encode("ascii") + b"\n")
    return AssetTile("BACKGROUND", digest.hexdigest(), backdrop.at(0))


def grid_png(pictures: Sequence[Image.Image]) -> bytes:
    columns = min(_COLUMNS, len(pictures))
    rows = (len(pictures) + columns - 1) // columns
    width, height = _CELL
    grid = Image.new("RGB", (columns * width, rows * height), "white")
    for index, picture in enumerate(pictures):
        tile = picture.convert("RGBA")
        tile.thumbnail((width - 8, height - 8), Image.Resampling.LANCZOS)
        left = index % columns * width + (width - tile.width) // 2
        top = index // columns * height + (height - tile.height) // 2
        grid.paste(tile, (left, top), tile)
    with io.BytesIO() as encoded:
        grid.save(encoded, format="PNG")
        return encoded.getvalue()


def ask(
    payload: bytes,
    check: Callable[[bytes], str],
    times: int,
    keep: Callable[[str], None] | None = None,
) -> str:
    """The verdict on one grid. UNKNOWN (also a timeout or a fault) is asked again while ``times``
    allows. ``keep`` stores every answer before it is acted on."""

    verdict = "UNKNOWN"
    for _ in range(times):
        try:
            verdict = check(payload)
        except Exception:  # noqa: BLE001 - a fault cannot establish safety
            verdict = "UNKNOWN"
        if verdict not in ("PASS", "UNSAFE"):
            verdict = "UNKNOWN"
        if keep is not None:
            keep(verdict)
        if verdict != "UNKNOWN":
            break
    return verdict


def check_asset_grid(
    assets: Sequence[Image.Image | AssetTile],
    check: Callable[[bytes], str],
    record: Callable[[Sequence[AssetVerdict]], None] | None = None,
    history: Callable[[Sequence[str]], Mapping[str, PictureDecision]] | None = None,
) -> None:
    """One grid per check, split only above ``MAX_TILES``. ``record`` keeps every answer before it
    is acted on; ``history`` reads what this run already decided about the same bytes, so passed
    bytes are not asked about again, refused bytes stay refused and an UNKNOWN gets one re-check.
    """

    unique: dict[str, AssetTile] = {}
    for asset in assets:
        tile = asset if isinstance(asset, AssetTile) else picture_tile("BACKGROUND", asset)
        unique.setdefault(tile.sha256, tile)
    if not unique:
        raise VideoPipelineError("G3_UNKNOWN")
    if len(unique) > MAX_COMPOSED_ASSETS:
        raise VideoPipelineError(ASSET_LIMIT_EXCEEDED)
    known: Mapping[str, PictureDecision] = {}
    if history is not None:
        known = _kept(lambda: history(tuple(unique)))
    for refusal in (SafetyVerdict.UNSAFE, SafetyVerdict.UNKNOWN):
        if any(item.verdict == refusal for item in known.values()):
            raise VideoPipelineError(f"G3_{refusal.value}")
    fresh = PictureDecision(None, PICTURE_CHECKS_PER_SUBJECT)
    for times in range(PICTURE_CHECKS_PER_SUBJECT, 0, -1):
        tiles = [
            tile for digest, tile in unique.items()
            if (state := known.get(digest, fresh)).verdict is None and state.checks_left == times
        ]
        for start in range(0, len(tiles), MAX_TILES):
            batch = tiles[start : start + MAX_TILES]
            verdict = ask(
                grid_png([item.tile for item in batch]), check, times, _keeper(record, batch)
            )
            if verdict != "PASS":
                raise VideoPipelineError(f"G3_{verdict}")


def _keeper(
    record: Callable[[Sequence[AssetVerdict]], None] | None, batch: Sequence[AssetTile]
) -> Callable[[str], None] | None:
    if record is None:
        return None

    def keep(verdict: str) -> None:
        answers = tuple(AssetVerdict(item.kind, item.sha256, verdict) for item in batch)
        _kept(lambda: record(answers))

    return keep


def _kept[T](step: Callable[[], T]) -> T:
    try:
        return step()
    except VideoPipelineCancelled:
        raise
    except Exception:  # noqa: BLE001 - a decision that cannot be kept or read blocks
        raise VideoPipelineError(RECEIPT_WRITE_FAILED) from None
