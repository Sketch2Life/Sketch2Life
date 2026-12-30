"""The Parent video worker process (FEAT-093): ``python -m sketch2life.infrastructure.story_video.video_worker``.

It owns no business state. Each pass lists accepted generations from PostgreSQL and advances them with the existing
``FixtureVideoRunner`` state machine, whose render step is the real pipeline behind ``PipelineVideoRenderer``. Progress
and captions go to ``story.video_generation_progress``. A generation whose run was cancelled (state no longer
``GENERATING``) stops the pipeline between scenes. One worker at a time holds a PostgreSQL advisory lock for its whole
life, so a second copy idles instead of rendering the same video twice; a crash is recovered by the next start, which
resumes generations still in ``GENERATING``.
"""

from __future__ import annotations

import argparse
import logging
import os
import signal
import sys
import threading
import time
from collections.abc import Callable, Collection, Iterator, Sequence
from contextlib import contextmanager, suppress
from datetime import UTC, datetime, timedelta
from types import FrameType
from typing import Any

from sqlalchemy import Engine, exists, select, text
from sqlalchemy.orm import Session, sessionmaker

from sketch2life.application.ports.object_storage import (
    ObjectStorageFailure,
    ObjectStoragePort,
)
from sketch2life.application.ports.story_video import StoryVideoAdapters, VideoRenderRequest
from sketch2life.application.video_pipeline.orchestrator import VideoPipeline
from sketch2life.application.video_pipeline.ports import (
    NarrationPort,
    PipelineResult,
    VideoPipelineError,
)
from sketch2life.application.video_pipeline.text_free_check import TextFreeTolerance
from sketch2life.domain.story_video.model import GenerationState
from sketch2life.infrastructure.config.settings import Settings, get_settings
from sketch2life.infrastructure.gemini.flow import (
    drawing_designer,
    picture_studio_override,
    ride_scenery,
)
from sketch2life.infrastructure.persistence.database import (
    create_core_engine,
    create_core_session_factory,
)
from sketch2life.infrastructure.story_run_lite import tables as story_tables
from sketch2life.infrastructure.story_video.composition import build_story_video_adapters
from sketch2life.infrastructure.story_video.ffmpeg_assembler import FfmpegAssembler
from sketch2life.infrastructure.story_video.ffmpeg_tempo import FfmpegVoiceTempo
from sketch2life.infrastructure.story_video.fixture_runner import FixtureVideoRunner
from sketch2life.infrastructure.story_video.layers.core.backdrop import load_reviewed
from sketch2life.infrastructure.story_video.layers.core.painted import PictureStudio
from sketch2life.infrastructure.story_video.layers.core.picture_library import (
    LIBRARY,
    PictureLibrary,
)
from sketch2life.infrastructure.story_video.layers.core.things import load_reviewed_things
from sketch2life.infrastructure.story_video.layers.scene.engine import (
    PAINTED_THINGS,
    PICTURES,
    LayersScenePreparation,
    LayersSceneRenderer,
)
from sketch2life.infrastructure.story_video.modal_part_cutter import ModalPartCutter
from sketch2life.infrastructure.story_video.modal_part_reading import ModalPartReading
from sketch2life.infrastructure.story_video.modal_picture_check import ModalPictureCheck
from sketch2life.infrastructure.story_video.modal_timeline import ModalVideoTimelineGenerator
from sketch2life.infrastructure.story_video.narration_silence import measure_silence
from sketch2life.infrastructure.story_video.picture_store import PictureStore
from sketch2life.infrastructure.story_video.pipeline_renderer import PipelineVideoRenderer
from sketch2life.infrastructure.story_video.progress_store import SqlVideoProgressStore
from sketch2life.infrastructure.story_video.repository import SqlStoryVideoRepository
from sketch2life.infrastructure.story_video.saved_pictures import (
    LibraryScenery,
    SavedDrawingDesigner,
    SavedRideScenery,
)
from sketch2life.infrastructure.story_video.sql_source_reader import SqlVideoSourceReader
from sketch2life.infrastructure.story_video.technical_validator import TechnicalVideoValidator
from sketch2life.infrastructure.story_video.video_safety import (
    VideoAssetReceipts,
    VideoPublicationGate,
)
from sketch2life.infrastructure.story_video.vieneu_narration import narrator

_LOG = logging.getLogger(__name__)
LOCK_NAME = "sketch2life.video-worker.v1"
BATCH = 5
MOST_RENDER_PROCESSES = 6  # six scenes drawn at once measured 3.2 times faster than one by one


def render_processes(asked: int, *, cpus: int | None = None) -> int:
    """The processes that draw scenes: as asked, else one processor is left for the rest."""

    if asked > 0:
        return asked
    return max(1, min(MOST_RENDER_PROCESSES, (cpus or os.cpu_count() or 1) - 1))


class _NothingToCheck:
    """The checker of a studio that paints nothing: the library's pictures are already approved."""

    def __getattr__(self, name: str) -> Any:
        raise RuntimeError(f"no picture is painted in this run, so none is checked: {name}")


def library_studio() -> PictureStudio:
    """A studio that paints nothing and gives each scene the approved library pictures only (the
    bone a dog finds, the bush it sniffs); what the library lacks is reported missing."""

    return PictureStudio(None, _NothingToCheck(), library=PictureLibrary())


def build_modal_pipeline(
    check_mode: str = "off",
    *,
    engine: str = "layers",
    part_route: str = "off",
    part_threshold: float = 0.3,
    processes: int = 0,
    paint: bool = False,  # FEAT-101: paint each scene's background and props (``layers`` only)
    painted_by: PictureStudio | None = None,
    designer: Any | None = None,  # the redraw of a vehicle's drawing; off unless given
    scenery: Any | None = None,  # the painted places of a ride story; off unless given
    narration: NarrationPort | None = None,  # the VieNeu cloud voice unless given
    require_redraw: bool = False,  # no video from the raw cut of a subject that has a redraw
) -> VideoPipeline:
    if engine != "layers":
        raise ValueError("Unsupported video engine")
    cutting = part_route != "off"
    preparation = LayersScenePreparation(
        reader=ModalPartReading() if cutting else None,
        cutter=ModalPartCutter(part_route, threshold=part_threshold) if cutting else None,
        pictures=load_reviewed(PICTURES),
        things=load_reviewed_things(PAINTED_THINGS),
        studio=painted_by if paint else library_studio(),
        designer=designer,
        scenery=scenery,
        require_redraw=require_redraw,
    )
    renderer = LayersSceneRenderer(
        processes=render_processes(processes),
        asset_safety=ModalPictureCheck().check_safety_grid,
    )
    return VideoPipeline(
        scene_check=None,
        check_mode="off",
        timeline_generator=ModalVideoTimelineGenerator(),
        preparation=preparation,
        renderer=renderer,
        narration=narration or narrator(get_settings()),
        voice_tempo=FfmpegVoiceTempo(),
        assembler=FfmpegAssembler(),
        validator=TechnicalVideoValidator(),
    )


def _designer(settings: Settings, pictures: PictureStore | None = None) -> Any | None:
    folder = settings.story_video_saved_pictures
    painter = drawing_designer(settings)  # None unless the redraw setting is on
    if pictures is not None and painter is not None:
        return SavedDrawingDesigner(pictures.run_folder, painter)
    return SavedDrawingDesigner(folder, painter) if folder else painter


class _RedrawUnavailable:
    """Stands in for the pipeline when the layers engine has no designer: each video fails with
    a content-free code before anything is paid for, instead of being drawn from the child's raw
    cut. (A designer that then gives no usable redraw is refused by the preparation itself.)"""

    def run(self, source: object, **_options: object) -> Any:
        from sketch2life.infrastructure.story_video.layers.scene.making import SHEET_UNAVAILABLE

        _LOG.warning("video_redraw_unavailable")
        raise VideoPipelineError(SHEET_UNAVAILABLE)


def require_redraw(pipeline: Any, engine: str, designer: Any | None) -> Any:
    """``pipeline``, or a stand-in that refuses every video when the redraw cannot run."""

    if engine != "layers" or designer is not None:
        return pipeline
    _LOG.error(
        "video_redraw_unavailable set GEMINI_API_KEY, SKETCH2LIFE_GEMINI_DRAWING_REDRAW=true "
        "and SKETCH2LIFE_GEMINI_SYNTHETIC_DATA=true (staging also needs "
        "SKETCH2LIFE_GEMINI_ALLOW_DEPLOY=true)"
    )
    return _RedrawUnavailable()


def preview_redraw(settings: Settings, storage: Any) -> Any | None:
    """The preparation of the API's scene pictures with the subject redrawn, kept with the run so
    that the worker's video uses the same redraws. None without the redraw or without the picture
    store (the video would pay for the same redraws again)."""

    if settings.story_video_engine != "layers" or not settings.story_video_picture_store:
        return None
    store = PictureStore(storage, LIBRARY)
    if _designer(settings, store) is None:
        return None

    @contextmanager
    def redrawn(run_id: str, wanted: Callable[[], bool]) -> Iterator[Any]:
        with store.rendering(run_id, wanted=wanted):
            yield LayersScenePreparation(
                pictures=load_reviewed(PICTURES),
                things=load_reviewed_things(PAINTED_THINGS),
                designer=_designer(settings, store),
                require_redraw=True,
            )

    return redrawn


def _scenery(settings: Settings) -> Any | None:
    folder = settings.story_video_saved_pictures
    painter = ride_scenery(settings)
    asked = SavedRideScenery(folder, painter) if folder else painter
    # Places painted once are kept with the product and read before anything is asked.
    return None if asked is None else LibraryScenery(asked)


def revoked_checker_versions(listed: str) -> tuple[str, ...]:
    """The checker versions whose receipts publication refuses; none by default."""

    return tuple(item.strip() for item in listed.split(",") if item.strip())


def build_runner(
    sessions: sessionmaker[Session],
    storage: ObjectStoragePort,
    adapters: StoryVideoAdapters | None,
    pipeline: VideoPipeline,
    *,
    frame_check: Callable[[bytes], str] | None = None,
    revoked_checkers: Collection[str] = (),
    drawn_text_check: bool = False,
    text_free_tolerance: TextFreeTolerance | None = None,
    pictures: PictureStore | None = None,
) -> FixtureVideoRunner:
    progress = SqlVideoProgressStore(sessions)

    def on_progress(request: VideoRenderRequest, stage: str, scene: int | None, count: int) -> None:
        progress.record(request.generation_id, stage, scene, count)

    def on_result(request: VideoRenderRequest, result: PipelineResult) -> None:
        if result.findings:  # scene numbers and codes only
            _LOG.warning("video_scene_findings generation=%s findings=%s", request.generation_id, dict(result.findings))
        progress.record_captions(request.generation_id, result.captions_vtt, result.cues)

    def is_cancelled(request: VideoRenderRequest) -> bool:
        with sessions() as session:
            record = SqlStoryVideoRepository(session).get_generation(request.generation_id)
        # SAFETY_VALIDATING: a restarted worker composes the accepted request again.
        return record is None or GenerationState(record.state) not in (
            GenerationState.GENERATING,
            GenerationState.SAFETY_VALIDATING,
        )

    around = None
    if pictures is not None:
        def around(request: VideoRenderRequest) -> Any:
            return pictures.rendering(request.run_id, wanted=lambda: not is_cancelled(request))

    renderer = PipelineVideoRenderer(
        around=around,
        pipeline=pipeline,
        reader=SqlVideoSourceReader(sessions, storage),
        on_progress=on_progress,
        on_result=on_result,
        is_cancelled=is_cancelled,
        silence=measure_silence,
        drawn_text_check=drawn_text_check,
        text_free_check=text_free_tolerance is not None,
        safety=lambda request: VideoAssetReceipts(
            sessions, request.run_id, revoked_checkers=revoked_checkers
        ),
    )
    gate = VideoPublicationGate(
        sessions,
        frame_check=frame_check or ModalPictureCheck().check_safety_grid,
        drawn_text_check=drawn_text_check,
        text_free_tolerance=text_free_tolerance,
        revoked_checkers=revoked_checkers,
    )
    return FixtureVideoRunner(sessions, storage, adapters, renderer=renderer, gate=gate)


class VideoWorker:
    def __init__(self, sessions: sessionmaker[Session] | Callable[[], Session], runner: Any) -> None:
        self._sessions = sessions
        self._runner = runner

    def run_once(self, limit: int = BATCH) -> int:
        """Advance every runnable generation to its next settled state; returns how many were handled."""

        with self._sessions() as session:
            records = SqlStoryVideoRepository(session).runnable_generations(limit)
        handled = 0
        for record in records:
            try:
                self._runner.run_to_end(record.generation_id)
            except Exception as error:  # noqa: BLE001 - one bad generation must not stop the others
                _LOG.warning("video_worker_generation_failed kind=%s", type(error).__name__)
            handled += 1
        return handled


class ClosedRunPictures:
    """A closed run's video is never made again, so its kept pictures are deleted (FEAT-122).
    Cancel and delete are the run purge's work; this covers ``COMPLETED``, ``ABANDONED`` (the
    168-hour closeout) and ``FAILED``."""

    EVERY_SECONDS = 3600.0
    LOOK_BACK = timedelta(days=14)

    def __init__(
        self, sessions: sessionmaker[Session] | Callable[[], Session], pictures: PictureStore,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._sessions = sessions
        self._pictures = pictures
        self._clock = clock
        self._next = 0.0
        self._done: set[str] = set()

    def run_once(self) -> None:
        if self._clock() < self._next:
            return
        self._next = self._clock() + self.EVERY_SECONDS
        runs, videos = story_tables.story_runs, story_tables.video_generations
        query = select(runs.c.run_id).where(
            runs.c.run_state.in_(("COMPLETED", "ABANDONED", "FAILED")),
            runs.c.finished_at >= datetime.now(UTC) - self.LOOK_BACK,
            exists().where(videos.c.story_run_id == runs.c.run_id),
        )
        with self._sessions() as session:
            closed = [str(row[0]) for row in session.execute(query)]
        for run_id in closed:
            if run_id in self._done:
                continue
            try:
                self._pictures.forget_run(run_id)
            except ObjectStorageFailure:
                _LOG.warning("story_picture_store_delete_failed")
                continue
            self._done.add(run_id)


def _acquire_lock(engine: Engine) -> Any | None:
    connection = engine.connect().execution_options(isolation_level="AUTOCOMMIT")
    acquired = connection.scalar(text("SELECT pg_try_advisory_lock(hashtextextended(:name, 0))"), {"name": LOCK_NAME})
    if acquired is not True:
        connection.close()
        return None
    return connection


def _text_free_tolerance(settings: Settings) -> TextFreeTolerance | None:
    if not settings.story_video_text_free_check:
        return None
    level = settings.story_video_text_free_difference_level
    changed = settings.story_video_text_free_max_changed_share
    masked = settings.story_video_text_free_max_masked_share
    delivery = settings.story_video_text_free_max_delivery_block_difference
    if (
        not settings.story_video_drawn_text_check
        or level is None or changed is None or masked is None or delivery is None
    ):
        raise ValueError(
            "The text-free video check requires drawn-text checking and all tolerances"
        )
    return TextFreeTolerance(level, changed, masked, delivery)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the Parent video worker")
    parser.add_argument("--once", action="store_true", help="one pass and exit")
    parser.add_argument("--interval-seconds", type=int, default=5)
    args = parser.parse_args(argv)
    settings: Settings = get_settings()
    text_free_tolerance = _text_free_tolerance(settings)
    logging.basicConfig(level=settings.log_level.upper(), stream=sys.stdout, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    if settings.story_video_renderer != "modal_dev":
        _LOG.info("video_worker_disabled renderer=%s", settings.story_video_renderer)
        return 0
    from sketch2life.infrastructure.storage.s3_compatible import Boto3S3CompatibleObjectStorage

    engine = create_core_engine()
    lock = _acquire_lock(engine)
    if lock is None:
        _LOG.info("video_worker_idle another worker holds the lock")
        engine.dispose()
        return 0
    try:
        access, secret = settings.s3_access_key, settings.s3_secret_key
        storage = Boto3S3CompatibleObjectStorage(
            bucket=settings.s3_bucket, endpoint_url=settings.s3_endpoint, region_name=settings.s3_region,
            access_key=access.get_secret_value() if access else None,
            secret_key=secret.get_secret_value() if secret else None,
        )
        sessions = create_core_session_factory(engine)
        pictures = (
            PictureStore(storage, LIBRARY) if settings.story_video_picture_store else None
        )
        forget = None if pictures is None else ClosedRunPictures(sessions, pictures)
        worker = VideoWorker(
            sessions,
            build_runner(
                sessions,
                storage,
                build_story_video_adapters(settings, session_factory=sessions),
                require_redraw(
                    build_modal_pipeline(
                        settings.story_video_scene_check,
                        engine=settings.story_video_engine,
                        part_route=settings.story_video_part_route,
                        part_threshold=settings.story_video_part_threshold,
                        processes=settings.story_video_render_processes,
                        paint=settings.story_pipeline,
                        painted_by=picture_studio_override(settings),
                        designer=(designer := _designer(settings, pictures)),
                        scenery=_scenery(settings),
                        narration=narrator(settings),
                        require_redraw=True,
                    ),
                    settings.story_video_engine,
                    designer,
                ),
                revoked_checkers=revoked_checker_versions(settings.story_video_revoked_checkers),
                drawn_text_check=settings.story_video_drawn_text_check,
                text_free_tolerance=text_free_tolerance,
                pictures=pictures,
            ),
        )
        if args.once:
            worker.run_once()
            if forget is not None:
                forget.run_once()
            return 0
        stop = threading.Event()

        def request_stop(_signal: int, _frame: FrameType | None) -> Any:
            stop.set()

        signal.signal(signal.SIGTERM, request_stop)
        signal.signal(signal.SIGINT, request_stop)
        while not stop.is_set():
            try:
                worker.run_once()
                if forget is not None:
                    forget.run_once()
            except Exception as error:  # noqa: BLE001
                _LOG.warning("video_worker_pass_failed kind=%s", type(error).__name__)
            stop.wait(args.interval_seconds)
        return 0
    finally:
        with suppress(Exception):
            lock.close()
        engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
