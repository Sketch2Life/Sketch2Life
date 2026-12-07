"""Versioned contract for the scene pictures of a learning script (FEAT-099 P5)."""

from __future__ import annotations

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ParentSceneStillV1(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    scene_index: int = Field(ge=1, le=24)
    media_type: Literal["image/jpeg"]
    image_base64: str = Field(min_length=1, max_length=700_000)


class ParentSceneStillsV1(BaseModel):
    """Empty ``stills`` means there is nothing to show; the script is confirmed as before."""

    model_config = ConfigDict(extra="forbid", strict=True)

    contract: Literal["ParentSceneStillsV1"]
    request_id: UUID = Field(strict=False)
    story_revision_id: UUID = Field(strict=False)
    stills: list[ParentSceneStillV1] = Field(max_length=24)


__all__ = ["ParentSceneStillV1", "ParentSceneStillsV1"]
