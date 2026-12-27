"""Recorded voice clips of the drawing-guide knowledge (FEAT-113).

A clip is named by the hash of its voice and words (``clip_id``), so a changed text is a new file and
a cached copy never goes stale. Files live in a directory the deployment fills; none is in the repository.
"""

from __future__ import annotations

import hashlib
import os
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path as PathParam, Request
from fastapi.responses import FileResponse, Response

from sketch2life.infrastructure.svg import guide_gemini
from sketch2life.infrastructure.svg.guide_customization_store import photo_path as custom_photo_path
from sketch2life.infrastructure.svg.guide_illustration import ILLUSTRATION_PREFIX, is_illustration_id, render_illustration
from sketch2life.interfaces.http.be1_runtime import get_verified_adult

router = APIRouter(prefix="/api/parent/v1", tags=["Parent guide audio v1"])
AUDIO_DIRECTORY_ENV = "SKETCH2LIFE_GUIDE_AUDIO_DIR"


@router.get(
    "/guide-audio/{clip_id}.wav",
    summary="One recorded clip of a drawing guide",
    response_class=FileResponse,
)
def get_guide_audio(
    clip_id: Annotated[str, PathParam(pattern=r"^[0-9a-f]{64}$")],
    _principal=Depends(get_verified_adult),
) -> FileResponse:
    directory = os.environ.get(AUDIO_DIRECTORY_ENV, "").strip()
    target = Path(directory) / f"{clip_id}.wav" if directory else None
    if target is None or not target.is_file():
        raise HTTPException(status_code=404, detail={"code": "GUIDE_AUDIO_NOT_FOUND"})
    return FileResponse(
        target,
        media_type="audio/wav",
        headers={"Cache-Control": "private, max-age=31536000, immutable"},
    )


PHOTO_DIRECTORY_ENV = "SKETCH2LIFE_GUIDE_PHOTO_DIR"


@router.get(
    "/guide-photo/{photo_id}.jpg",
    summary="The picture shown with a drawing guide: a 2D illustration or a teacher's own photo",
    response_class=Response,
)
def get_guide_photo(
    photo_id: Annotated[str, PathParam(pattern=r"^[a-z][a-z0-9_]{0,40}$")],
    request: Request,
    _principal=Depends(get_verified_adult),
) -> Response:
    headers = {"Cache-Control": "private, max-age=86400"}
    if is_illustration_id(photo_id):  # made from the subject, nothing is stored; may change, so always revalidate
        body = render_illustration(photo_id[len(ILLUSTRATION_PREFIX):])
        etag = '"' + hashlib.sha256(body).hexdigest()[:20] + '"'
        fresh = {"Cache-Control": "private, no-cache", "ETag": etag}
        if request.headers.get("if-none-match") == etag:
            return Response(status_code=304, headers=fresh)
        return Response(body, media_type="image/jpeg", headers=fresh)
    close_up = guide_gemini.photo_path(photo_id)  # the picture of one step, shipped with the code
    if close_up is not None:
        return FileResponse(close_up, media_type="image/jpeg", headers={"Cache-Control": "private, max-age=31536000, immutable"})
    target = custom_photo_path(photo_id)  # a photo a teacher uploaded
    if target is None or not target.is_file():
        raise HTTPException(status_code=404, detail={"code": "GUIDE_PHOTO_NOT_FOUND"})
    return FileResponse(target, media_type="image/jpeg", headers=headers)


VIDEO_DIRECTORY_ENV = "SKETCH2LIFE_GUIDE_VIDEO_DIR"
BUNDLED_VIDEO_DIRECTORY = Path(__file__).resolve().parents[3] / "resources" / "guide_video"


@router.get(
    "/guide-video/{video_id}.webm",
    summary="A short silent clip shown with a drawing guide",
    response_class=FileResponse,
)
def get_guide_video(
    video_id: Annotated[str, PathParam(pattern=r"^[a-z][a-z0-9_]{0,40}$")],
    _principal=Depends(get_verified_adult),
) -> FileResponse:
    # The clips ship with the code (resources/guide_video); a deployment may add or replace some from its own directory.
    directory = os.environ.get(VIDEO_DIRECTORY_ENV, "").strip()
    candidates = ([Path(directory) / f"{video_id}.webm"] if directory else []) + [BUNDLED_VIDEO_DIRECTORY / f"{video_id}.webm"]
    target = next((path for path in candidates if path.is_file()), None)
    if target is None:
        raise HTTPException(status_code=404, detail={"code": "GUIDE_VIDEO_NOT_FOUND"})
    return FileResponse(
        target,
        media_type="video/webm",
        headers={"Cache-Control": "private, max-age=86400"},
    )
