"""One picture of every scene of a learning script, drawn on the CPU for the adult (FEAT-099 P5).

The pictures use the same layers as the video. The voice does not exist yet, so each sentence is
given the same length; the parts are those of this preparation (none unless it can read them).
"""

from __future__ import annotations

import copy
import io
import logging
import threading
from collections.abc import Callable
from contextlib import AbstractContextManager, nullcontext
from typing import Any, Final

from sketch2life.application.ports.story_video import VideoRenderRequest
from sketch2life.application.video_pipeline.caption_plan import split_clauses
from sketch2life.application.video_pipeline.ports import VideoPipelineError, VideoSource
from sketch2life.domain.layer_beats import scene_beats, scene_facts
from sketch2life.domain.layer_scene import plan_scene
from sketch2life.domain.layer_stage import light_of, plan_stages, scene_words
from sketch2life.domain.video_direction import checked_direction
from sketch2life.infrastructure.story_video.layers.families.person import bend as person_bend
from sketch2life.infrastructure.story_video.layers.scene.engine import (
    LayerAssets,
    library_pictured,
    setting_of,
    subject_of,
)

_LOG = logging.getLogger(__name__)
SIZE: Final = (640, 360)
_LEAD_MS: Final = 500
_CLAUSE_MS: Final = 2_200  # what a sentence is given before its voice exists
_PAUSE_MS: Final = 300
_SHOWN_AFTER_MS: Final = 1_200  # a label or circle is fully there this long after it starts


Redrawn = Callable[[str, Callable[[], bool]], AbstractContextManager[Any]]


class LayersSceneStills:
    def __init__(
        self, sources: Any, preparation: Any, studio: Any, redrawn: Redrawn | None = None,
    ) -> None:
        self._sources = sources  # ``read(VideoRenderRequest) -> VideoSource | None``
        self._preparation = preparation
        self._studio = studio  # paints nothing: gives each scene its library pictures
        # ``(run_id, wanted)``: a preparation that redraws the subject and keeps the redraws
        # with the run, so that the video is made from the same ones.
        self._redrawn = redrawn
        self._lock = threading.Lock()  # one script's pictures at a time

    def read(
        self, run_id: str, story_revision_id: str, *, redraw: bool = False,
    ) -> tuple[tuple[int, bytes], ...]:
        """``(scene_index, JPEG)`` for each scene; nothing when there is no script or no picture."""

        request = VideoRenderRequest("", run_id, story_revision_id, "", 0, "")
        source = self._sources.read(request)
        if source is None or not source.learning:
            return ()
        try:
            with self._lock:
                prepared = (
                    self._redrawn(run_id, lambda: self._sources.read(request) is not None)
                    if redraw and self._redrawn is not None
                    else nullcontext(self._preparation)
                )
                with prepared as preparation:
                    return self._draw(source, preparation)
        except VideoPipelineError as error:
            _LOG.warning("scene_stills_unavailable code=%s", error.code)
            return ()

    def _draw(self, source: VideoSource, preparation: Any) -> tuple[tuple[int, bytes], ...]:
        main = next((item.entity_id for item in source.subjects if item.role == "main"), None)
        labels = {item.entity_id: item.label for item in source.subjects}
        scenes = source.learning["scenes"]
        # As the video's own preparation: a story that bends down asks the drawing's character
        # sheet for the poses of bending, whichever of the two makes its layers first.
        bends = any(person_bend.told(str(entry.get("narration", ""))) for entry in scenes)
        assets: LayerAssets = preparation.assets(
            source.drawing_png, source.drawing_sha256, source.subject_boxes, labels, main,
            **({"bends": True} if bends else {}),
        )[0]
        words = scene_words(source.learning)
        renderer = copy.copy(assets.renderer)
        # A script written without directions still gets the library's picture of its place.
        stages = plan_stages(words, base_place=assets.place, family=assets.family,
                             subject=assets.name)
        asked = [
            (source.drawing_sha256,
             checked_direction(entry.get("direction"))
             or {"background_en": stage.place, "props": []},
             light_of(word))
            for entry, word, stage in zip(scenes, words, stages, strict=True)
        ]
        pictured = library_pictured(
            self._studio, assets, asked,
            [str(entry.get("narration", "")) for entry in scenes],
        )
        found = []
        for number, (entry, scene_assets) in enumerate(zip(scenes, pictured, strict=True), start=1):
            clauses, start = [], _LEAD_MS
            for text in split_clauses(str(entry.get("narration", ""))):
                clauses.append((text, start, start + _CLAUSE_MS))
                start += _CLAUSE_MS + _PAUSE_MS
            scene = plan_scene(
                beats=scene_beats(clauses, scene_facts(source.learning, entry["scene_index"])),
                subject=subject_of(assets),
                duration_ms=max(start, _LEAD_MS + _CLAUSE_MS),
                age_months=source.age_months,
                is_first=number == 1,
                is_last=number == len(scenes),
            )
            if scene.events:
                first = scene.events[0]
                moment = min(first.start_ms + _SHOWN_AFTER_MS,
                             (first.start_ms + first.end_ms) // 2 if first.end_ms > first.start_ms
                             else first.start_ms)
            else:
                moment = scene.duration_ms // 2
            setting = setting_of(scene_assets, words, int(entry["scene_index"]), renderer.size)
            picture = renderer.still(scene, moment, setting).resize(SIZE)
            out = io.BytesIO()
            picture.save(out, "JPEG", quality=82)
            found.append((int(entry["scene_index"]), out.getvalue()))
        return tuple(found)


__all__ = ["SIZE", "LayersSceneStills"]
