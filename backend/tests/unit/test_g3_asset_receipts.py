"""G3: every composed background and prop gets its own receipt, bound to the composed bytes."""

from __future__ import annotations

import hashlib
import io
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from PIL import Image
from test_video_layers_engine import Cutter, Reader, job

from sketch2life.application.ports.story_video import VideoRenderRequest
from sketch2life.application.services.video_check_bound import (
    MAX_ASSET_GRIDS,
    MAX_COMPOSED_ASSETS,
    WORST_CASE_PICTURE_CHECKS,
)
from sketch2life.application.video_pipeline.ports import (
    AssetVerdict,
    SceneRenderJob,
    VideoPipelineCancelled,
    VideoPipelineError,
)
from sketch2life.domain.layer_stage import SceneWords
from sketch2life.domain.safety_receipt import SafetyReceipt, SafetyVerdict, picture_decision
from sketch2life.infrastructure.persistence.safety_receipt_repository import (
    InMemorySafetyReceiptRepository,
)
from sketch2life.infrastructure.story_video.layers.core.backdrop import Backdrop, Layer
from sketch2life.infrastructure.story_video.layers.scene.engine import (
    LayersScenePreparation,
    LayersSceneRenderer,
)
from sketch2life.infrastructure.story_video.layers.core.safety_grid import (
    backdrop_tile,
    check_asset_grid,
    composed_digest,
    picture_tile,
)
from sketch2life.infrastructure.story_video.modal_asset_integrity import (
    AssetHashMismatch,
    received_sha256,
)
from sketch2life.infrastructure.story_video.modal_picture_painter import ModalPicturePainter
from sketch2life.infrastructure.story_video.modal_prop_cutter import ModalPropCutter
from sketch2life.infrastructure.story_video.pipeline_renderer import PipelineVideoRenderer
from sketch2life.infrastructure.story_video.video_safety import VideoAssetReceipts

RUN = "22222222-2222-4222-8222-222222222222"


class Session:
    def __init__(self, state: str | None = "GENERATING", fail: bool = False) -> None:
        self.state, self.fail, self.commits = state, fail, 0

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        return False

    def scalar(self, _statement):
        return self.state

    def commit(self):
        if self.fail:
            raise RuntimeError("database away")
        self.commits += 1


def recorder(store, session=None):
    session = session or Session()
    return VideoAssetReceipts(lambda: session, RUN, lambda _session: store)


def square(colour: str) -> Image.Image:
    return Image.new("RGBA", (24, 24), colour)


def assets():
    return [picture_tile("BACKGROUND", square("red")), picture_tile("PROP", square("blue"))]


def receipts_of(store, tile):
    return store.find_by_subject(
        run_id=RUN, subject_kind="ASSET_BYTES", subject_sha256=tile.sha256
    )


@pytest.mark.parametrize(
    ("answers", "expected", "error"),
    [
        (["PASS"], SafetyVerdict.PASS, None),
        (["UNKNOWN", "PASS"], SafetyVerdict.PASS, None),
        (["UNSAFE"], SafetyVerdict.UNSAFE, "G3_UNSAFE"),
        (["UNKNOWN", "UNKNOWN"], SafetyVerdict.UNKNOWN, "G3_UNKNOWN"),
    ],
)
def test_every_asset_of_a_grid_gets_that_grids_final_verdict_as_its_receipt(
    answers, expected, error
) -> None:
    store, left = InMemorySafetyReceiptRepository(), list(answers)
    tiles = assets()

    if error is None:
        check_asset_grid(tiles, lambda _png: left.pop(0), recorder(store).record_assets)
    else:
        with pytest.raises(VideoPipelineError, match=f"^{error}$"):
            check_asset_grid(tiles, lambda _png: left.pop(0), recorder(store).record_assets)

    assert not left
    for tile in tiles:
        rows = receipts_of(store, tile)  # one row for every answer of the model
        assert sorted(row.verdict for row in rows) == sorted(answers)
        assert all((row.gate, row.hash_format) == ("G3", "composed-rgba-v1") for row in rows)
        assert {row.checker_version for row in rows} == {"video_assets_safety_v1"}
        assert picture_decision(rows).verdict == expected


def test_more_than_nine_assets_make_a_second_grid_with_tiles_of_384_wide() -> None:
    tiles = [picture_tile("PROP", Image.new("RGB", (1280, 720), (i, 0, 0))) for i in range(10)]
    grids = []

    check_asset_grid(tiles, lambda png: grids.append(png) or "PASS")

    sizes = [Image.open(io.BytesIO(png)).size for png in grids]
    assert sizes == [(3 * 392, 3 * 224), (392, 224)]
    row = Image.open(io.BytesIO(grids[1])).convert("RGB")
    assert sum(row.getpixel((x, 112)) == (9, 0, 0) for x in range(392)) >= 383


def test_a_decision_that_cannot_be_kept_blocks_even_when_the_model_passed() -> None:
    store = InMemorySafetyReceiptRepository()

    with pytest.raises(VideoPipelineError, match="^G3_RECEIPT_WRITE_FAILED$"):
        check_asset_grid(
            assets(), lambda _png: "PASS", recorder(store, Session(fail=True)).record_assets
        )


@pytest.mark.parametrize("state", ["DELETE_PENDING", None])
def test_no_receipt_is_written_for_a_run_that_is_going_away(state) -> None:
    store = InMemorySafetyReceiptRepository()
    tiles = assets()

    with pytest.raises(VideoPipelineCancelled):
        check_asset_grid(tiles, lambda _png: "PASS", recorder(store, Session(state)).record_assets)

    assert not receipts_of(store, tiles[0])


def test_a_swapped_asset_or_a_changed_hidden_layer_pixel_has_another_hash() -> None:
    assert composed_digest(square("red")) != composed_digest(square("green"))
    wide = Image.new("RGBA", (60, 24), "white")
    swapped = wide.copy()
    swapped.putpixel((0, 0), (0, 0, 0, 255))  # in the drift margin, not on the first frame
    first, second = (
        backdrop_tile(Backdrop("meadow", 0.8, (24, 24), (Layer(layer, 4.0),)))
        for layer in (wide, swapped)
    )
    assert first.tile.tobytes() == second.tile.tobytes()
    assert first.sha256 != second.sha256


def test_the_layers_renderer_records_exactly_the_assets_it_composes() -> None:
    prepared = LayersScenePreparation(reader=Reader(), cutter=Cutter()).prepare(job())
    words = (SceneWords(1, "Chú chó chơi ngoài vườn."),)
    scene_job = SceneRenderJob(
        scene=job().scene, keyframe_png=b"", scene_count=1, age_months=84,
        layers=prepared.layers, words=words,
    )
    renderer = LayersSceneRenderer(asset_safety=lambda _png: "PASS")
    seen = []

    renderer.check_safety_assets((scene_job,), record=seen.extend)

    composed = renderer.composed_assets((scene_job,))
    assert composed and {(item.kind, item.sha256) for item in composed} == {
        (item.kind, item.sha256) for item in seen
    }


def test_a_hash_declared_by_the_worker_is_only_a_consistency_check() -> None:
    data = b"picture"
    digest = hashlib.sha256(data).hexdigest()

    assert received_sha256(data) == received_sha256(data, digest) == digest
    with pytest.raises(AssetHashMismatch):
        received_sha256(data, "0" * 64)


def _png(picture: Image.Image) -> bytes:
    with io.BytesIO() as out:
        picture.save(out, "PNG")
        return out.getvalue()


class _Call:
    def __init__(self, answer):
        self.answer = answer

    def get(self, timeout=0):
        return self.answer

    def spawn(self, _payload):
        return self


@pytest.mark.parametrize(
    "extra",
    [
        {"sha256": ["0" * 64]},
        {"cuts": [{"png": b"mask", "sha256": "0" * 64}]},
    ],
)
def test_a_painted_picture_or_cut_with_a_wrong_declared_hash_ends_the_video(extra) -> None:
    picture = _png(square("red"))
    painter = ModalPicturePainter(function=_Call({"pictures": [picture], **extra}))

    with pytest.raises(AssetHashMismatch):
        painter._painted({"pictures": [{}]}, float("inf"))


def test_a_named_cut_with_a_wrong_declared_hash_ends_the_video() -> None:
    picture = _png(square("red"))
    cutter = ModalPropCutter(
        function=_Call({"things": [{"png": picture, "sha256": "0" * 64}]})
    )

    with pytest.raises(AssetHashMismatch):
        cutter.cut_things([(picture, "flower")])


@pytest.mark.parametrize(
    ("raised", "code"),
    [
        (AssetHashMismatch(), "G3_ASSET_HASH_MISMATCH"),
        (VideoPipelineError("G3_RECEIPT_WRITE_FAILED"), "G3_RECEIPT_WRITE_FAILED"),
    ],
)
def test_a_mismatch_and_a_lost_receipt_are_safety_blocks_without_video(raised, code) -> None:
    class Pipeline:
        def run(self, _source, **_kwargs):
            raise raised

    class Source:
        def read(self, _request):
            return "SOURCE"

    answer = PipelineVideoRenderer(pipeline=Pipeline(), reader=Source()).render(  # type: ignore[arg-type]
        VideoRenderRequest("gen-1", RUN, "rev-1", "a" * 64, 0, "job-1")
    )

    assert not answer.content and not answer.safety_passed
    assert answer.safety_finding_codes == (code,)


def answers_of(*verdicts):
    left, asked = list(verdicts), []

    def check(grid):
        asked.append(grid)
        return left.pop(0)

    return check, asked


class Dies(BaseException):
    pass


def compose(store, check):
    kept = recorder(store)
    check_asset_grid(assets(), check, kept.record_assets, kept.asset_history)


def test_after_a_restart_one_unknown_gets_exactly_one_re_check_that_may_pass() -> None:
    store = InMemorySafetyReceiptRepository()
    check, asked = answers_of("UNKNOWN")

    def dies_on_the_re_check(grid):
        if asked:
            raise Dies()
        return check(grid)

    with pytest.raises(Dies):
        compose(store, dies_on_the_re_check)
    again, asked_again = answers_of("PASS")
    compose(store, again)
    compose(store, again)  # what passed is not asked about again

    assert len(asked) == 1 and len(asked_again) == 1
    assert picture_decision(receipts_of(store, assets()[0])).verdict == SafetyVerdict.PASS


def test_a_re_check_that_stays_unknown_is_never_asked_again() -> None:
    store = InMemorySafetyReceiptRepository()
    with pytest.raises(VideoPipelineError, match="^G3_UNKNOWN$"):
        compose(store, answers_of("UNKNOWN", "UNKNOWN")[0])
    check, asked = answers_of("PASS")

    with pytest.raises(VideoPipelineError, match="^G3_UNKNOWN$"):
        compose(store, check)

    assert not asked


def test_unsafe_bytes_stay_refused_for_the_whole_run() -> None:
    store = InMemorySafetyReceiptRepository()
    with pytest.raises(VideoPipelineError, match="^G3_UNSAFE$"):
        compose(store, answers_of("UNSAFE")[0])
    check, asked = answers_of("PASS")

    with pytest.raises(VideoPipelineError, match="^G3_UNSAFE$"):
        compose(store, check)

    assert not asked
    recorder(store).record_assets(
        [AssetVerdict(tile.kind, tile.sha256, "PASS") for tile in assets()]
    )
    assert picture_decision(receipts_of(store, assets()[0])).verdict == SafetyVerdict.UNSAFE


def answered_by(
    store, checker: str, *verdicts: str, rule_id: str = "video-asset", rule_version: str = "1",
    hash_format: str = "composed-rgba-v1",
) -> None:
    """Earlier answers about every asset, given by one checker version."""

    now = datetime.now(UTC) - timedelta(hours=1)
    for verdict in verdicts:
        for tile in assets():
            key = str(uuid4())
            store.append_once(SafetyReceipt(
                receipt_id=key, run_id=RUN, decision_id=key, gate="G3",
                subject_kind="ASSET_BYTES", subject_sha256=tile.sha256,
                hash_format=hash_format, checker_version=checker, rule_id=rule_id,
                rule_version=rule_version, verdict=SafetyVerdict(verdict), reason_code="PASS",
                created_at=now,
            ))


def compose_without(store, check, revoked: str) -> None:
    kept = VideoAssetReceipts(
        lambda: Session(), RUN, lambda _session: store, revoked_checkers=(revoked,)
    )
    check_asset_grid(assets(), check, kept.record_assets, kept.asset_history)


@pytest.mark.parametrize("binding", [
    {"rule_id": "legacy-asset"}, {"rule_version": "0"}, {"hash_format": "legacy-rgba"},
])
def test_a_mismatched_pass_is_rechecked_and_a_current_pass_is_reused(binding) -> None:
    store = InMemorySafetyReceiptRepository()
    answered_by(store, "video_assets_safety_v1", "PASS", **binding)
    check, asked = answers_of("PASS")

    compose(store, check)
    assert len(asked) == 1
    compose(store, check)
    assert len(asked) == 1


@pytest.mark.parametrize("unknowns", [1, 2])
def test_older_unknowns_keep_the_existing_retry_budget(unknowns) -> None:
    store = InMemorySafetyReceiptRepository()
    answered_by(store, "video_assets_safety_v1", *("UNKNOWN",) * unknowns, rule_version="0")
    check, asked = answers_of("UNKNOWN", "PASS")

    with pytest.raises(VideoPipelineError, match="^G3_UNKNOWN$"):
        compose(store, check)

    assert len(asked) == 2 - unknowns


@pytest.mark.parametrize("before", [("PASS",), ("UNKNOWN", "PASS"), ("UNKNOWN", "UNKNOWN")])
def test_answers_of_a_revoked_checker_do_not_count_towards_the_two_checks(before) -> None:
    store = InMemorySafetyReceiptRepository()
    answered_by(store, "withdrawn_v0", *before)
    check, asked = answers_of("UNKNOWN", "PASS")

    compose_without(store, check, "withdrawn_v0")
    compose_without(store, check, "withdrawn_v0")  # the new answer is reused

    assert len(asked) == 2
    found = receipts_of(store, assets()[0])
    assert picture_decision(found, ("withdrawn_v0",)).verdict == SafetyVerdict.PASS


def test_after_a_revocation_the_version_in_force_still_gets_only_two_checks() -> None:
    store = InMemorySafetyReceiptRepository()
    answered_by(store, "withdrawn_v0", "PASS")
    with pytest.raises(VideoPipelineError, match="^G3_UNKNOWN$"):
        compose_without(store, answers_of("UNKNOWN", "UNKNOWN")[0], "withdrawn_v0")
    check, asked = answers_of("PASS")

    with pytest.raises(VideoPipelineError, match="^G3_UNKNOWN$"):
        compose_without(store, check, "withdrawn_v0")

    assert not asked


def test_unsafe_of_a_revoked_checker_is_never_asked_again() -> None:
    store = InMemorySafetyReceiptRepository()
    answered_by(store, "withdrawn_v0", "UNSAFE", rule_version="0")
    check, asked = answers_of("PASS")

    with pytest.raises(VideoPipelineError, match="^G3_UNSAFE$"):
        compose_without(store, check, "withdrawn_v0")

    assert not asked


def test_the_worst_case_of_fifteen_scenes_is_bounded_and_more_is_not_composed() -> None:
    assert (MAX_COMPOSED_ASSETS, MAX_ASSET_GRIDS, WORST_CASE_PICTURE_CHECKS) == (105, 12, 28)
    tiles = [picture_tile("PROP", Image.new("RGB", (8, 8), (i, 0, 0))) for i in range(106)]
    check, asked = answers_of(*["PASS"] * 12)

    with pytest.raises(VideoPipelineError, match="^G3_ASSET_LIMIT_EXCEEDED$"):
        check_asset_grid(tiles, check)
    assert not asked
    check_asset_grid(tiles[:105], check)

    assert len(asked) == MAX_ASSET_GRIDS
