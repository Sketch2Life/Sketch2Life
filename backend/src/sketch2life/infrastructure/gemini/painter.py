"""Use the same approved catalogue and framing as the local picture pipeline."""

import io
import logging
from collections.abc import Sequence
from uuid import uuid4

from PIL import Image

from sketch2life.application.video_pipeline.ports import (
    PictureRequest,
)
from sketch2life.infrastructure.story_video.modal_asset_integrity import (
    AssetHashMismatch,
    received_sha256,
)

from .client import GeminiClient, RetryablePaintingError, worker_module
from .cost import CostCap
from .guard import Adapter

_LOG = logging.getLogger(__name__)


def checked_png(data: bytes, declared: object = None) -> Image.Image:
    received_sha256(data, declared)
    if len(data) > worker_module("picture_check").MAX_PICTURE_BYTES:
        raise ValueError
    with Image.open(io.BytesIO(data), formats=["PNG"]) as image:
        if image.width * image.height > 8_000_000 or getattr(image, "is_animated", False):
            raise ValueError
        image.verify()
    with Image.open(io.BytesIO(data), formats=["PNG"]) as image:
        return image.copy()


def as_png(mime: str, data: bytes, declared: object = None) -> bytes:
    """The image model answers in JPEG; the pipeline keeps PNG only."""
    if mime == "image/jpeg":
        received_sha256(data, declared)
        with Image.open(io.BytesIO(data), formats=["JPEG"]) as image:
            if image.width * image.height > 8_000_000:
                raise ValueError
            out = io.BytesIO()
            image.convert("RGB").save(out, "PNG")
        data, mime, declared = out.getvalue(), "image/png", None
    if mime != "image/png":
        raise ValueError
    checked_png(data, declared)
    return data


class GeminiPicturePainter(Adapter):
    def __init__(self, client: GeminiClient) -> None:
        super().__init__(client)
        self._run = uuid4().hex
        self._offline = False
        self._attempt = 0

    def for_run(self) -> "GeminiPicturePainter":
        return GeminiPicturePainter(self.client)

    def paint(self, requests: Sequence[PictureRequest]) -> list[bytes]:
        # Each studio round contains only pictures still waiting for acceptance.
        attempt = self._attempt
        self._attempt += 1
        painted = [b""] * len(requests)
        for index, request in enumerate(requests):
            if self._offline:
                break
            try:
                answer = self.client.paint(request, run=self._run, attempt=attempt)
                painted[index] = as_png(*answer)
            except (
                RetryablePaintingError,
                AssetHashMismatch,
                ValueError,
                OSError,
                SyntaxError,
                Image.DecompressionBombError,
            ):
                # Discard the whole image. The studio owns the repaint limit.
                continue
            except CostCap:
                self._offline = True
            except Exception:
                # Keep accepted pictures and never log provider data.
                _LOG.warning("gemini_paint_unavailable")
                self._offline = True
        return painted

    def paint_ahead(self, requests: Sequence[PictureRequest]) -> None:
        """No speculative billable work. PictureStudio calls paint on demand."""
