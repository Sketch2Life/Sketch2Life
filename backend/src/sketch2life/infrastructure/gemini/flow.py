"""Gemini paints approved words. Modal checks and cuts its output."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from sketch2life.infrastructure.config.settings import Settings
    from sketch2life.infrastructure.story_video.layers.core.painted import PictureStudio

    from .client import GeminiClient
    from .designer import GeminiDrawingDesigner, GeminiRideScenery
    from .painter import GeminiPicturePainter


def picture_studio_override(settings: Settings) -> PictureStudio:
    from sketch2life.infrastructure.story_video.layers.core.painted import PictureStudio
    from sketch2life.infrastructure.story_video.layers.core.picture_library import PictureLibrary
    from sketch2life.infrastructure.story_video.modal_picture_check import ModalPictureCheck
    from sketch2life.infrastructure.story_video.modal_prop_cutter import ModalPropCutter

    from .client import GeminiError

    try:
        painter = _painter(settings)
    except (PermissionError, GeminiError, OSError, ValueError):
        logging.getLogger(__name__).warning("gemini_paint_unavailable")
        painter = None
    return PictureStudio(
        painter, ModalPictureCheck(), ModalPropCutter(),
        run_painter=painter.for_run if painter else None,
        library=PictureLibrary() if settings.ai_pictures == "gemini" else None,
    )


def _painter(settings: Settings) -> GeminiPicturePainter | None:
    from .painter import GeminiPicturePainter

    if settings.ai_pictures != "gemini":
        return None
    client = _client(settings)
    return None if client is None else GeminiPicturePainter(client)


def drawing_designer(settings: Settings) -> GeminiDrawingDesigner | None:
    """The redraw of a child's drawing. Off unless its own setting is on."""

    from .client import GeminiError
    from .designer import GeminiDrawingDesigner

    if not settings.gemini_drawing_redraw:
        return None
    try:
        client = _client(settings)
    except (PermissionError, GeminiError, OSError, ValueError):
        logging.getLogger(__name__).warning("gemini_redraw_unavailable")
        return None
    if client is None:
        return None
    designer = GeminiDrawingDesigner(client)
    designer.one_board = settings.gemini_one_board
    return designer


def ride_scenery(settings: Settings) -> GeminiRideScenery | None:
    """The painted places of a ride story, under the same setting as the redraw."""

    from .client import GeminiError
    from .designer import GeminiRideScenery

    if not settings.gemini_drawing_redraw:
        return None
    try:
        client = _client(settings)
    except (PermissionError, GeminiError, OSError, ValueError):
        logging.getLogger(__name__).warning("gemini_scenery_unavailable")
        return None
    return None if client is None else GeminiRideScenery(client)


def _client(settings: Settings) -> GeminiClient | None:
    from .client import GeminiClient
    from .cost import Ledger

    if not settings.gemini_api_key:
        return None
    key = settings.gemini_api_key.get_secret_value().strip()
    if not key:
        return None
    values = {"GEMINI_API_KEY": key}
    if settings.gemini_image_model:
        values["GEMINI_IMAGE_MODEL"] = settings.gemini_image_model
    client = GeminiClient(
        environment=settings.env,
        synthetic_data=settings.gemini_synthetic_data,
        allow_deploy=settings.gemini_allow_deploy,
        values=values,
        ledger=Ledger(
            settings.gemini_ledger_path,
            settings.gemini_image_price_usd,
            settings.gemini_run_cap_usd,
            settings.gemini_day_cap_usd,
        ),
    )
    return client
