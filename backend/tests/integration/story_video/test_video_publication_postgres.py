"""G3/G4: the publication fence on PostgreSQL, with real receipts and the real expected-row read.

Runs only against a disposable database (see ``test_video_commands_postgres``). The pipeline,
the picture model and the frames are fakes; no provider is called.
"""

# ruff: noqa: F811 - the imported ``api`` fixture is also a parameter name

from __future__ import annotations

import hashlib
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import UTC, datetime
from threading import Barrier
from types import SimpleNamespace
from typing import Any
from uuid import uuid4

import pytest
from PIL import Image
from sqlalchemy import delete, insert, select, update

from sketch2life.application.ports.story_video import VideoRenderResult
from sketch2life.application.services.input_safety_receipts import (
    append_text_receipts,
    context_texts,
)
from sketch2life.application.services.story_output_receipts import (
    DISPLAYED_KIND,
    append_story_receipt,
    decide_displayed,
)
from sketch2life.application.services.video_manifest_builder import build_video_evidence
from sketch2life.application.story_staging import unpack_sections
from sketch2life.application.video_pipeline.ports import AssetVerdict, ComposedAsset
from sketch2life.domain.safety_receipt import SafetyReceipt, SafetyVerdict
from sketch2life.domain.video_manifest import ManifestKind
from sketch2life.infrastructure.persistence.core_models import CoreAssetMetadataModel
from sketch2life.infrastructure.persistence.safety_receipt_repository import (
    SqlSafetyReceiptRepository,
)
from sketch2life.infrastructure.story_run_lite import tables as story_tables
from sketch2life.infrastructure.story_video.fixture_runner import (
    FixtureVideoRenderer,
    FixtureVideoRunner,
)
from sketch2life.infrastructure.story_video.layers.core.safety_grid import (
    check_asset_grid,
    picture_tile,
)
from sketch2life.infrastructure.story_video.pipeline_renderer import PipelineVideoRenderer
from sketch2life.infrastructure.story_video.repository import sample_facts
from sketch2life.infrastructure.story_video.sql_source_reader import SqlVideoSourceReader
from sketch2life.infrastructure.story_video.video_safety import (
    VideoAssetReceipts,
    VideoPublicationGate,
)
from tests.integration.story_video.test_video_commands_postgres import (  # noqa: F401 - fixture
    VG,
    VideoApi,
    _bind_api,
    api,
    generations,
    new_script_run,
    run_row,
    video_request,
)
from tests.unit.test_video_pipeline_orchestrator import _learning_source, _pipeline, _Render

DRAWING = b"synthetic derived drawing"
BACKGROUND = hashlib.sha256(b"background").hexdigest()
PROP = hashlib.sha256(b"prop").hexdigest()
CONTEXT = {"topic": "rua con", "interests_summary": "", "adult_confirmed_idea": ""}
_SOURCES: dict[str, Any] = {}


def _digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class _Renderer(_Render):
    def check_safety_assets(self, jobs: Any, *, record: Any = None, history: Any = None) -> None:
        record([
            AssetVerdict("BACKGROUND", BACKGROUND, "PASS"),
            AssetVerdict("PROP", PROP, "PASS"),
        ])

    def composed_assets(self, jobs: Any) -> tuple[ComposedAsset, ...]:
        return (ComposedAsset("BACKGROUND", BACKGROUND), ComposedAsset("PROP", PROP))


def _link_drawing(db: Any, run_id: str) -> None:
    """The recorded provenance of the processed drawing: both assets and the link between them."""

    original, derived = f"parent/{run_id}/original.png", f"parent/{run_id}/derived.png"
    for ref, digest, parent in ((original, "d" * 64, None), (derived, _digest(DRAWING), original)):
        db.add(
            CoreAssetMetadataModel(
                asset_ref=ref, asset_version=1, organization_id=None,
                owner_scope_kind="PARENT_ACCOUNT", owner_scope_ref="p" * 64,
                content_sha256=digest, media_type="image/png", source_refs=[run_id],
                derived_from_ref=parent,
            )
        )
    db.flush()
    db.execute(
        insert(story_tables.asset_lineage).values(
            lineage_id=str(uuid4()),
            source_asset_ref=original, source_asset_version=1,
            derived_asset_ref=derived, derived_asset_version=1,
            source_sha256="d" * 64, derived_sha256=_digest(DRAWING),
            source_size_bytes=10, derived_size_bytes=len(DRAWING),
            transform_kind="NORMALIZE_DRAWING_IMAGE", transform_version="PILLOW_RGB_PNG_V2",
            scanner_name="synthetic", scanner_version="1", scanner_sha256="e" * 64,
            created_at=datetime.now(UTC),
        )
    )


def _prepared(api: VideoApi) -> tuple[Any, str, VideoRenderResult]:
    """An accepted generation of a run whose rows carry a learning script and its receipts,
    and the composed video of it."""

    made = new_script_run(api)
    response = video_request(api, made)
    assert response.status_code == 202, response.text
    generation_id = str(response.json()["video_generation"]["generation_id"])
    source = _learning_source()
    scenes = source.learning["scenes"]
    planned = [
        {"scene_index": index, "action_en": row["action_en"], "setting_en": row["setting_en"]}
        for index, row in enumerate(scenes, start=1)
    ]
    revisions, inputs = story_tables.story_revisions, story_tables.run_inputs
    rows = story_tables.story_scenes
    revision_id = made.revision_ids[-1]
    sections = {"opening": "mo dau", "middle": "giua", "ending": "ket"}
    with api.sessions().begin() as db:
        db.execute(
            update(revisions)
            .where(revisions.c.story_revision_id == revision_id)
            .values(story_content={**sections, "learning": {"scenes": planned}})
        )
        for index, row in enumerate(scenes, start=1):
            db.execute(
                update(rows)
                .where(rows.c.story_revision_id == revision_id, rows.c.scene_index == index)
                .values(title=row["title"], narration=row["narration"])
            )
        db.execute(
            update(inputs)
            .where(inputs.c.run_id == made.run_id)
            .values(
                context_snapshot=CONTEXT,
                original_asset_ref=f"parent/{made.run_id}/original.png",
                original_asset_version=1,
                original_sha256="d" * 64,
                original_media_type="image/png",
                original_size_bytes=10,
                derived_asset_ref=f"parent/{made.run_id}/derived.png",
                derived_asset_version=1,
                derived_sha256=_digest(DRAWING),
                derived_media_type="image/png",
                derived_size_bytes=len(DRAWING),
            )
        )
        _link_drawing(db, made.run_id)
        revision = (
            db.execute(select(revisions).where(revisions.c.story_revision_id == revision_id))
            .mappings()
            .one()
        )
        # The story and its script in the shape the SQL source reader hands to the pipeline.
        learning = SqlVideoSourceReader(api.sessions(), api.storage)._learning(
            db, revision, revision_id
        )
    video = replace(
        source,
        run_id=made.run_id,
        story={"title": revision["title"] or "", **unpack_sections(revision["story_content"])},
        learning=learning,
        context_texts=context_texts(CONTEXT),
        drawing_png=DRAWING,
    )
    with api.sessions().begin() as db:
        receipts = SqlSafetyReceiptRepository(db)
        append_text_receipts(
            receipts, run_id=made.run_id, attempt="context", texts=context_texts(CONTEXT),
            verdict=SafetyVerdict.PASS, reason_code="PASS",
        )
        append_story_receipt(
            receipts, run_id=made.run_id, attempt=revision_id, kind=DISPLAYED_KIND,
            # As the story worker answered: the sections under ``story``.
            digest=decide_displayed(
                {"title": revision["title"] or "", "story": sections, "scenes": scenes},
                {"scenes": planned},
            )[0],
            verdict=SafetyVerdict.PASS, reason_code="PASS",
        )
        drawing = SafetyReceipt(
            receipt_id=generation_id, run_id=made.run_id, decision_id=generation_id, gate="G1",
            subject_kind="DRAWING_UPLOAD", subject_sha256=_digest(DRAWING),
            hash_format="sha256-bytes-v1", checker_version="synthetic-g1", rule_id="drawing-input",
            rule_version="1", verdict=SafetyVerdict.PASS, reason_code="PASS",
            created_at=datetime.now(UTC),
        )
        receipts.append_once(drawing)
    pipeline, _ = _pipeline(render=_Renderer())
    result = pipeline.run(video, safety=VideoAssetReceipts(api.sessions(), made.run_id))
    rendered = VideoRenderResult(
        content=result.video, media_type="video/mp4",
        evidence=build_video_evidence(video, result, generation_id=generation_id),
    )
    _SOURCES[generation_id] = video
    return made, generation_id, rendered


def _runner(api: VideoApi, generation_id: str, rendered: Any, verdict: str) -> FixtureVideoRunner:
    gate = VideoPublicationGate(
        api.sessions(),
        frame_check=lambda _png: verdict,
        frames=lambda _mp4, numbers: [Image.new("RGB", (64, 36)) for _ in numbers],
    )
    renderer = FixtureVideoRenderer(results={generation_id: rendered})
    return FixtureVideoRunner(api.sessions(), api.storage, api.adapters, renderer, gate)


def _gates(api: VideoApi, run_id: str) -> list[str]:
    with api.sessions()() as db:
        table = SqlSafetyReceiptRepository
        found = [
            row
            for kind, digest in (("ASSET_BYTES", BACKGROUND), ("ASSET_BYTES", PROP))
            for row in table(db).find_by_subject(
                run_id=run_id, subject_kind=kind, subject_sha256=digest
            )
        ]
    return sorted(row.gate for row in found)


def test_a_video_with_every_receipt_becomes_ready(api: VideoApi) -> None:
    made, generation_id, rendered = _prepared(api)

    final = _runner(api, generation_id, rendered, "PASS").run_to_end(generation_id)

    assert final.record is not None and final.record.state == "READY"
    assert run_row(made.run_id)["run_state"] == "VIDEO_READY"
    assert _gates(api, made.run_id) == ["G3", "G3"]
    with api.sessions()() as db:
        frames = SqlSafetyReceiptRepository(db).find_by_subject(
            run_id=made.run_id, subject_kind="FINAL_VIDEO",
            subject_sha256=_digest(rendered.content),
        )
    assert [(row.gate, row.verdict) for row in frames] == [("G4", SafetyVerdict.PASS)]


def test_a_blocked_video_leaves_no_candidate_and_keeps_its_quota_unit(api: VideoApi) -> None:
    made, generation_id, rendered = _prepared(api)
    before = dict(api.storage.objects)

    final = _runner(api, generation_id, rendered, "UNSAFE").run_to_end(generation_id)

    assert final.record is not None and final.record.state == "SAFETY_BLOCKED"
    assert run_row(made.run_id)["run_state"] == "SCRIPT_REVIEW"
    assert api.storage.objects == before
    row = generations(made.run_id)[-1]
    assert row["safety_finding_codes"] == ["G4_UNSAFE"] and row["output_asset_ref"] is None
    assert row["billing_quota_usage_ref"] is not None
    with api.sessions()() as db:
        facts = sample_facts(db, made.run_id, lock=False)
    assert facts is not None and not facts.playable


class _Crash(BaseException):
    """The worker process dies."""


class _Composing(_Renderer):
    """Checks two real pictures through the grid code, and can die while the scenes are drawn."""

    def __init__(self, asked: list[bytes], dies: bool = False) -> None:
        super().__init__()
        self.asked, self.dies = asked, dies
        self.tiles = [
            picture_tile(kind, Image.new("RGB", (24, 24), colour))
            for kind, colour in (("BACKGROUND", "red"), ("PROP", "blue"))
        ]

    def check_safety_assets(self, jobs: Any, *, record: Any = None, history: Any = None) -> None:
        check_asset_grid(
            self.tiles, lambda grid: self.asked.append(grid) or "PASS", record, history
        )

    def composed_assets(self, jobs: Any) -> tuple[ComposedAsset, ...]:
        return tuple(ComposedAsset(tile.kind, tile.sha256) for tile in self.tiles)

    def render(self, *args: Any, **kwargs: Any) -> Any:
        if self.dies:
            raise _Crash()
        return super().render(*args, **kwargs)


def _worker(api: VideoApi, run_id: str, generation_id: str, renderer: _Composing) -> Any:
    """A worker process of its own: nothing is carried over but the database and the storage."""

    pipeline, _ = _pipeline(render=renderer)
    composing = PipelineVideoRenderer(
        pipeline=pipeline,
        reader=SimpleNamespace(read=lambda _request: _SOURCES[generation_id]),
        safety=lambda _request: VideoAssetReceipts(api.sessions(), run_id),
    )
    gate = VideoPublicationGate(
        api.sessions(),
        frame_check=lambda _png: "PASS",
        frames=lambda _mp4, numbers: [Image.new("RGB", (64, 36)) for _ in numbers],
    )
    return FixtureVideoRunner(api.sessions(), api.storage, api.adapters, composing, gate)


def test_a_worker_restart_in_mid_composition_resumes_and_publishes(api: VideoApi) -> None:
    made, generation_id, _ = _prepared(api)
    asked: list[bytes] = []
    before = generations(made.run_id)[-1]["billing_quota_usage_ref"]
    with pytest.raises(_Crash):
        _worker(api, made.run_id, generation_id, _Composing(asked, dies=True)).run_to_end(
            generation_id
        )
    assert len(asked) == 1 and generations(made.run_id)[-1]["state"] == "GENERATING"

    resumed = _worker(api, made.run_id, generation_id, _Composing(asked))
    while resumed.step(generation_id).record.state != "SAFETY_VALIDATING":
        pass
    manifest = resumed._rendered[generation_id].evidence.manifest
    final = _worker(api, made.run_id, generation_id, _Composing(asked)).run_to_end(generation_id)

    assert final.record is not None and final.record.state == "READY"
    assert set(manifest.sections) == set(ManifestKind) - {ManifestKind.DRAWN_TEXT}
    assert len(asked) == 1  # both restarts read the kept receipts instead of asking again
    row = generations(made.run_id)[-1]
    assert row["billing_quota_usage_ref"] == before and len(generations(made.run_id)) == 1
    assert row["output_asset_ref"] in api.storage.objects


def test_a_drawing_without_recorded_provenance_is_not_published(api: VideoApi) -> None:
    made, generation_id, rendered = _prepared(api)
    with api.sessions().begin() as db:
        db.execute(
            delete(story_tables.asset_lineage).where(
                story_tables.asset_lineage.c.derived_asset_ref
                == f"parent/{made.run_id}/derived.png"
            )
        )

    final = _runner(api, generation_id, rendered, "PASS").run_to_end(generation_id)

    assert final.record is not None and final.record.state == "SAFETY_BLOCKED"
    assert generations(made.run_id)[-1]["safety_finding_codes"] == [
        "G4_DRAWING_PROVENANCE_MISSING"
    ]


def test_two_passes_concluding_one_generation_publish_it_once(api: VideoApi) -> None:
    made, generation_id, rendered = _prepared(api)
    runners = [_runner(api, generation_id, rendered, "PASS") for _ in range(2)]
    while runners[0].step(generation_id).record.state != "SAFETY_VALIDATING":  # type: ignore[union-attr]
        pass
    runners[1]._rendered[generation_id] = rendered
    barrier = Barrier(2)

    def conclude(item: FixtureVideoRunner) -> bool:
        barrier.wait(timeout=30)
        try:
            return item.step(generation_id).applied
        except Exception:  # noqa: BLE001 - the loser may collide on the asset row
            return False

    with ThreadPoolExecutor(max_workers=2) as pool:
        applied = list(pool.map(conclude, runners))

    assert applied.count(True) == 1
    with api.sessions()() as db:
        row = db.execute(
            select(VG).where(VG.c.video_generation_id == generation_id)
        ).mappings().one()
    assert row["state"] == "READY" and row["output_asset_ref"] in api.storage.objects
    assert run_row(made.run_id)["run_state"] == "VIDEO_READY"


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(pytest.main([__file__]))
