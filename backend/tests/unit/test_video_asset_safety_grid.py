"""Use tiny synthetic assets and a fake checker to exercise G3 behavior."""

import io

import pytest
from PIL import Image

from sketch2life.application.video_pipeline.ports import VideoPipelineError


def test_the_same_grid_contains_every_background_and_prop_on_retry():
    from sketch2life.infrastructure.story_video.layers.core.safety_grid import check_asset_grid

    backgrounds = [Image.new("RGB", (32, 32), "red"), Image.new("RGB", (32, 32), "green")]
    prop = Image.new("RGBA", (32, 32), "blue")
    calls = []

    def check(grid):
        calls.append(grid)
        return "PASS" if len(calls) == 2 else "UNKNOWN"

    check_asset_grid([*backgrounds, prop], check)

    assert len(calls) == 2 and calls[0] == calls[1]
    with Image.open(io.BytesIO(calls[0])) as grid:
        colors = set(grid.convert("RGB").get_flattened_data())
    assert {(255, 0, 0), (0, 128, 0), (0, 0, 255)} <= colors


@pytest.mark.parametrize(("verdict", "calls_expected"), [("UNSAFE", 1), ("UNKNOWN", 2)])
def test_assets_block_after_an_unsafe_verdict_or_two_unknown_verdicts(verdict, calls_expected):
    from sketch2life.infrastructure.story_video.layers.core.safety_grid import check_asset_grid

    calls = []

    def check(grid):
        calls.append(grid)
        return verdict

    with pytest.raises(VideoPipelineError, match=f"^G3_{verdict}$"):
        check_asset_grid([Image.new("RGB", (8, 8))], check)

    assert len(calls) == calls_expected


def test_early_asset_failure_uses_existing_safety_blocked_outcome():
    from types import SimpleNamespace

    from sketch2life.application.ports.story_video import VideoRenderResult
    from sketch2life.domain.story_video.model import GenerationState, can_transition
    from sketch2life.infrastructure.story_video.fixture_runner import FixtureVideoRunner

    result = VideoRenderResult(
        content=b"", media_type="video/mp4", safety_passed=False,
        safety_finding_codes=("G3_UNKNOWN",),
    )
    runner = FixtureVideoRunner(
        None, None, None, renderer=SimpleNamespace(render=lambda _: result),
    )
    seen = []
    service = SimpleNamespace(apply=lambda generation, event: seen.append(event))
    record = SimpleNamespace(
        generation_id="generation", run_id="run", story_revision_id="story",
        script_hash="hash", job_ref="job",
    )

    runner._generate(service, record)

    (event,) = seen
    assert can_transition(GenerationState.GENERATING, GenerationState.SAFETY_BLOCKED)
    assert event.target_state == "SAFETY_BLOCKED"
    assert event.safety_finding_codes == ("G3_UNKNOWN",)
    assert not runner._rendered


def test_duplicate_assets_are_checked_once_across_bounded_grids():
    from sketch2life.infrastructure.story_video.layers.core.safety_grid import check_asset_grid

    assets = [Image.new("RGB", (8, 8), (i, 0, 0)) for i in range(20)]
    grids = []
    check_asset_grid([*assets, assets[0].copy(), assets[19].convert("RGBA")],
                     lambda payload: grids.append(payload) or "PASS")

    assert len(grids) == 3  # nine tiles to a grid
    colors = set()
    for payload in grids:
        with Image.open(io.BytesIO(payload)) as grid:
            assert grid.width <= 3 * 392 and grid.height <= 3 * 224
            colors.update(grid.convert("RGB").get_flattened_data())
    assert {(i, 0, 0) for i in range(20)} <= colors


def test_unknown_on_later_grid_is_retried_then_blocks():
    from sketch2life.infrastructure.story_video.layers.core.safety_grid import check_asset_grid

    assets = [Image.new("RGB", (8, 8), (i, 0, 0)) for i in range(17)]
    calls = []
    def check(payload):
        calls.append(payload)
        return "PASS" if len(calls) == 1 else "UNKNOWN"

    with pytest.raises(VideoPipelineError, match="^G3_UNKNOWN$"):
        check_asset_grid(assets, check)
    assert len(calls) == 3 and calls[1] == calls[2]


def test_layers_without_checker_fails_closed():
    from sketch2life.infrastructure.story_video.layers.scene.engine import LayersSceneRenderer

    with pytest.raises(VideoPipelineError, match="^G3_UNKNOWN$"):
        LayersSceneRenderer().check_safety_assets(())
