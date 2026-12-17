"""Approved pictures kept with the product, for when the painter does not deliver one.

Each thing has its own folder: ``backgrounds`` holds the places every subject shares,
``props`` the shared props, and one folder per card subject (``chicken``, ``dog``) that subject's
own pictures (empty until one is approved). A file is
``background.<place code>.<light>.png`` or ``prop.<prop code>.png``; a prop is stored already cut
from its paper (RGBA) and serves every light; ``prop.<prop code>.json`` beside a home's picture
says where its way in is (``door`` and ``ramp``, as shares of that picture). The studio is not
told a video's subject, so a code is looked up in every folder, in name order. Only the
owner's approved pictures are put here.
Reading one asks no model and costs nothing.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Final

from PIL import Image

from sketch2life.infrastructure.story_video.layers.core.doorway import WayIn, way_in_from

LIBRARY: Final = Path(__file__).resolve().parents[4] / "resources" / "picture_library"


class PictureLibrary:
    def __init__(self, folder: Path = LIBRARY) -> None:
        self._folder = folder

    def background(self, code: str, light: str) -> Image.Image | None:
        return self._read(f"background.{code}.{light}.png", "RGB")

    def prop(self, code: str) -> Image.Image | None:
        return self._read(f"prop.{code}.png", "RGBA")

    def way_in(self, code: str) -> WayIn | None:
        """Where the home shown by ``prop(code)`` is entered, when its picture has that note."""

        for path in sorted(self._folder.glob(f"*/prop.{code}.png")):
            try:
                with Image.open(path) as opened:
                    opened.convert("RGBA")
            except (OSError, ValueError):
                continue
            try:
                return way_in_from(json.loads(path.with_suffix(".json").read_text("utf-8")))
            except (OSError, ValueError):
                return None
        return None

    def _read(self, name: str, mode: str) -> Image.Image | None:
        for path in sorted(self._folder.glob(f"*/{name}")):
            try:
                with Image.open(path) as opened:
                    return opened.convert(mode)
            except (OSError, ValueError):
                continue
        return None


__all__ = ["LIBRARY", "PictureLibrary"]
