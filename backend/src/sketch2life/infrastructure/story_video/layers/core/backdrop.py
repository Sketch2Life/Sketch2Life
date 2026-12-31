"""The world behind the drawing in layers, with a ground line (FEAT-099 P4).

A place is a painted picture: from the picture library, or from a set in which every picture has
been looked at (only entries marked ``APPROVED`` whose file is unchanged are used). Nothing is drawn
in code: a place with no picture is plain paper and is reported as missing. A strip of ground can
lie in front of the feet.
"""

from __future__ import annotations

import hashlib
import json
import logging
import math
import random
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from PIL import Image, ImageChops, ImageDraw, ImageOps

from sketch2life.domain.layer_places import PLACES
from sketch2life.infrastructure.story_video.layers.core.picture_library import (
    PictureLibrary,
    current_subject,
)

_LOG: Final = logging.getLogger(__name__)
_PAPER: Final = (247, 243, 232)
GROUND_LOWEST: Final = 0.82  # captions are burned below this line
GROUND_HIGHEST: Final = 0.62
_GROUND: Final = 0.79
MANIFEST: Final = "manifest.json"

Colour = tuple[int, int, int]


@dataclass(frozen=True)
class Layer:
    image: Image.Image  # RGBA, at least as wide as the frame plus twice the drift
    drift: float = 0.0  # pixels each way
    period: float = 24.0  # seconds


@dataclass(frozen=True)
class Backdrop:
    place: str
    ground_y: float  # where feet stand, as a share of the height
    size: tuple[int, int]
    layers: tuple[Layer, ...]  # far to near
    front: Image.Image | None = None  # RGBA, the frame's size, laid over the feet
    # Plain paper standing in for a picture nobody made; whoever shows it reports the gap.
    unreported: bool = False

    @property
    def moves(self) -> bool:
        """Whether the picture changes with time."""

        return any(layer.drift for layer in self.layers)

    def at(self, seconds: float) -> Image.Image:
        picture = Image.new("RGB", self.size, (255, 255, 255))
        for layer in self.layers:
            spare = (layer.image.width - self.size[0]) // 2
            shift = round(layer.drift * math.sin(2 * math.pi * seconds / layer.period))
            picture.paste(layer.image, (shift - spare, 0), layer.image)
        return picture


def _crayon_texture(
    size: tuple[int, int], seed: str, *, horizontal: bool, sky: float = 0.0,
) -> Image.Image:
    """Sparse wax strokes over a mottled wash, finished with fine paper grain. Strokes above
    ``sky`` (a share of the height; a drawn place's horizon) lie flatter and fainter: steep, dark
    ones there read as falling rain. They are mapped from the same draws, so every other stroke
    and the grain stay as without ``sky``.
    """

    width, height = size
    jitter = random.Random(seed)
    coarse = (max(2, width // 38), max(2, height // 25))
    wash = Image.frombytes("L", coarse, jitter.randbytes(math.prod(coarse)))
    wash = wash.point([119 + value // 14 for value in range(256)])
    small = (max(1, width // 2), max(1, height // 2))
    wash = wash.resize(small, Image.Resampling.BILINEAR)
    strokes = ImageDraw.Draw(wash)
    short = max(1, small[1] / 165)
    for _ in range(850):
        x = jitter.uniform(-0.06, 1.0) * small[0]
        y = jitter.uniform(0, small[1])
        reach = jitter.uniform(2.0, 8.5) * short
        quiet = y >= small[1] * GROUND_LOWEST
        tone = jitter.randint(120, 140) if quiet else jitter.randint(99, 161)
        tilt = jitter.uniform(-0.16, 0.2) if quiet or horizontal else jitter.uniform(-0.9, -0.33)
        if y < small[1] * sky:  # fainter and flatter, from the same draws: the stream is kept
            tone = 112 + (tone - 99) * 36 // 62
            if not horizontal:
                tilt = -0.3 + (tilt + 0.9) * 0.42 / 0.57
        if not (quiet or horizontal) and jitter.random() < 0.19:
            tilt *= -0.55
        for trail in range(jitter.randint(2, 4)):
            start = x + jitter.uniform(-0.35, 0.35) * reach
            line_y = y + trail * short
            end = start + reach * jitter.uniform(0.45, 1.0)
            strokes.line(
                (start, line_y, end, line_y + (end - start) * tilt), fill=tone + 2 * trail,
            )
    wash = wash.resize(size, Image.Resampling.BICUBIC)
    grain = Image.frombytes("L", size, jitter.randbytes(width * height))
    grain = grain.point([119 + value // 14 for value in range(256)])
    pigment = ImageChops.add(wash, grain, offset=-128)
    return Image.merge("RGBA", (pigment, pigment, pigment, Image.new("L", size, 128)))


def _textured(image: Image.Image, texture: Image.Image) -> Image.Image:
    # Add signed pigment variation without changing coverage or the moving layer's silhouette.
    bounds = image.getbbox()
    if bounds is None:
        return image
    if bounds == (0, 0, *image.size):
        return ImageChops.add(image, texture, offset=-128)
    image.paste(ImageChops.add(image.crop(bounds), texture.crop(bounds), offset=-128), bounds)
    return image


def report_missing_place(place: str) -> None:
    """The NEEDS list gets ``background.<place>`` of the subject being prepared."""

    subject = current_subject()
    _LOG.warning("story_background_missing subject=%s place=%s", subject or "shared", place)
    PictureLibrary(subject=subject).note_missing(f"background.{place}")


def drawn_backdrop(
    place: str, size: tuple[int, int], seed: int = 7, *, report: bool = True,
) -> Backdrop:
    """A place with no picture: plain paper, nothing drawn. Backgrounds are never drawn in code
    (owner rule 2026-12-18): the library or the painter makes them. The gap is reported as a
    missing ``background.<place>`` of the subject being prepared, so it is made and saved.
    ``report=False`` leaves that to whoever shows the paper (``Backdrop.unreported``): a stand-in
    kept in reserve that no scene shows is not a missing picture."""

    if report:
        report_missing_place(place)
    paper = Image.new("RGBA", size, (*_PAPER, 255))
    return Backdrop(place, _GROUND, size, (Layer(paper),), None, unreported=not report)


# ----------------------------------------------------------------- painted pictures
def painted_backdrop(
    plate: Image.Image, ground_y: float, size: tuple[int, int], place: str = "meadow"
) -> Backdrop:
    """A painted picture, with its own ground drawn once more over the soles of the feet."""

    whole = ImageOps.fit(plate.convert("RGB"), size, Image.Resampling.LANCZOS).convert("RGBA")
    level = round(ground_y * size[1])
    # Soften the contact at the soles without painting over the shadow below it.
    top, bottom = max(0, level - 2), min(size[1], level + 1)
    cover = Image.new("L", size, 0)
    for row in range(top, bottom):
        cover.paste(round(255 * min(1.0, (row - top + 1) / 4)), (0, row, size[0], row + 1))
    front = whole.copy()
    front.putalpha(cover)
    return Backdrop(place, ground_y, size, (Layer(whole),), front)


@dataclass(frozen=True, slots=True)
class Picture:
    picture_id: str
    place: str
    path: Path
    ground_y: float

    def backdrop(self, size: tuple[int, int]) -> Backdrop:
        with Image.open(self.path) as opened:
            return painted_backdrop(opened.convert("RGB"), self.ground_y, size, self.place)


def approved_entries(directory: Path) -> Iterator[tuple[dict, Path]]:
    """The entries of a set that a person approved and whose file is unchanged since."""

    try:
        entries = json.loads((directory / MANIFEST).read_text(encoding="utf-8"))["pictures"]
    except (OSError, ValueError, KeyError, TypeError):
        return
    root = directory.resolve()
    for entry in entries if isinstance(entries, list) else []:
        try:
            path = (root / entry["file"]).resolve()
            if (
                entry["status"] == "APPROVED"
                and path.is_relative_to(root)
                and hashlib.sha256(path.read_bytes()).hexdigest() == entry["sha256"]
            ):
                yield entry, path
        except (OSError, KeyError, TypeError, ValueError):
            continue


def load_reviewed(directory: Path) -> dict[str, list[Picture]]:
    """The approved pictures of a set by place; anything doubtful is left out."""

    found: dict[str, list[Picture]] = {}
    for entry, path in approved_entries(directory):
        try:
            place, ground = entry["place"], float(entry["ground_y"])
            if place not in PLACES or not GROUND_HIGHEST <= ground <= GROUND_LOWEST:
                continue
            found.setdefault(place, []).append(Picture(str(entry["id"]), place, path, ground))
        except (KeyError, TypeError, ValueError):
            continue
    return found


def _entries(directory: Path) -> list[dict]:
    path = directory / MANIFEST
    if not path.is_file():
        return []
    return json.loads(path.read_text(encoding="utf-8"))["pictures"]


def _write(directory: Path, entries: list[dict]) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    (directory / MANIFEST).write_text(
        json.dumps({"pictures": entries}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def add_draft(
    directory: Path,
    picture_id: str,
    place: str,
    png: bytes,
    *,
    ground_y: float,
    provenance: Mapping[str, object],
) -> None:
    """Keep a newly painted picture as a draft, which the engine does not use."""

    keep_draft(directory, picture_id, png, provenance, place=place, ground_y=ground_y)


def keep_draft(
    directory: Path,
    picture_id: str,
    png: bytes,
    provenance: Mapping[str, object],
    **about: object,
) -> None:
    """A picture kept with its hash and origin, waiting for a person; ``about`` says what it is."""

    directory.mkdir(parents=True, exist_ok=True)
    (directory / f"{picture_id}.png").write_bytes(png)
    entry = {
        "id": picture_id, **about, "file": f"{picture_id}.png", "status": "DRAFT",
        "sha256": hashlib.sha256(png).hexdigest(), "provenance": dict(provenance),
    }
    _write(directory, [e for e in _entries(directory) if e["id"] != picture_id] + [entry])


def approve(
    generated: Path, product: Path, ids: Sequence[str], *, approved_by: str, on: str
) -> None:
    """Copy the named drafts into the product set, recorded as approved. Only a person decides."""

    drafts = {entry["id"]: entry for entry in _entries(generated)}
    kept = {entry["id"]: entry for entry in _entries(product)}
    chosen = [drafts[picture_id] for picture_id in ids]
    product.mkdir(parents=True, exist_ok=True)
    for entry in chosen:
        (product / entry["file"]).write_bytes((generated / entry["file"]).read_bytes())
        kept[entry["id"]] = {
            **entry, "status": "APPROVED", "approval": {"by": approved_by, "on": on}
        }
    _write(product, list(kept.values()))


def backdrop_for(
    place: str,
    size: tuple[int, int],
    key: str,
    pictures: Mapping[str, Sequence[Picture]] | None = None,
    *,
    report: bool = True,
) -> Backdrop:
    """An approved picture of the place, the same one for the same ``key``; else a drawn one
    (``report`` as in ``drawn_backdrop``)."""

    choices = (pictures or {}).get(place)
    if choices:
        number = int.from_bytes(hashlib.sha256(key.encode("utf-8")).digest()[:4], "big")
        return choices[number % len(choices)].backdrop(size)
    return drawn_backdrop(place, size, report=report)


__all__ = [
    "GROUND_HIGHEST", "GROUND_LOWEST", "Backdrop", "Layer", "Picture", "add_draft", "approve",
    "approved_entries", "backdrop_for", "drawn_backdrop", "keep_draft", "load_reviewed",
    "painted_backdrop", "report_missing_place",
]
