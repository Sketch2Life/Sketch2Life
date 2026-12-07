"""Planned-length caps of a learning video: before video admission and after the voice plan."""

from __future__ import annotations

import contextlib
import logging
import re
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from test_story_output import PRINCIPAL, _Repository, _reservation, valid_story
from test_video_layers_pipeline import _Fits, learning_source
from test_video_pipeline_orchestrator import (
    _Assembler,
    _draft,
    _Generator,
    _Narration,
    _Prep,
    _Validator,
)

from sketch2life.application.ports.story_run_lite import StoryRevisionReservation
from sketch2life.application.services.story_output import (
    STORY_OUTPUT_INVALID,
    StoryOutputInvalid,
    complete_generated_story,
)
from sketch2life.application.services.story_run_lite import StoryRunLiteService
from sketch2life.application.video_pipeline import age_profile
from sketch2life.application.video_pipeline.orchestrator import VideoPipeline
from sketch2life.application.video_pipeline.planned_length import planned_total_seconds
from sketch2life.application.video_pipeline.ports import VideoPipelineError
from sketch2life.domain.learning_script import BANDS, scene_seconds_for
from sketch2life.infrastructure.story_video.pipeline_renderer import PipelineVideoRenderer

SOURCE_ROOT = Path(__file__).resolve().parents[2] / "src/sketch2life"
WORDS = ["chó", "chạy", "trên", "bãi", "cỏ", "xanh", "rất", "vui", "cùng", "bạn", "nhỏ"]
RENDERED_RATE = 21.6 / 340  # the voice rate the shared estimate assumes
YOUNGEST = BANDS[0]


def _sentence(count: int) -> str:
    return " ".join(WORDS[index % len(WORDS)] for index in range(count)).capitalize() + "."


def _narrations(base: int, longer: int) -> list[str]:
    scenes = [[base] * 3 for _ in range(5)]
    for index in range(longer):
        scenes[index % 5][index // 5] += 1
    return [" ".join(_sentence(count) for count in scene) for scene in scenes]


WITHIN = _narrations(7, 1)  # planned 34.04 s
OVER_TARGET = _narrations(7, 6)  # planned 35.50 s
SLOW_RATE = 0.12  # a real voice slower than the estimate: OVER_TARGET then plans over 38 s


def test_the_fixture_scripts_sit_on_both_sides_of_the_limits() -> None:
    assert planned_total_seconds(WITHIN) == pytest.approx(34.042, abs=0.001)
    assert planned_total_seconds(OVER_TARGET) == pytest.approx(35.5, abs=0.001)


# ------------------------------------------------------------------ check 1: before video admission
def _complete(narrations: list[str], *, scene_seconds: int = YOUNGEST.scene_seconds) -> _Repository:
    lengths = (
        scene_seconds_for(narrations, scene_seconds) if scene_seconds == 7 else [scene_seconds] * 5
    )
    story = valid_story()
    for index, (scene, text) in enumerate(zip(story["scenes"], narrations, strict=True)):
        scene.update(
            narration=text, duration_ms=lengths[index] * 1000, start_ms=sum(lengths[:index]) * 1000
        )
    story["duration_ms"] = sum(lengths) * 1000
    story["_learning"] = {
        "fact_source": "AI_DRAFT",
        "facts": [],
        "scenes": [
            {
                "scene_index": index,
                "fact_id": None,
                "key_term": "chó",
                "part": None,
                "action_en": "a drawn dog walks along",
                "setting_en": "a quiet meadow with grass",
            }
            for index in range(1, 6)
        ],
    }
    request = {
        "plot": True,
        "scene_count": YOUNGEST.scene_count,
        "scene_seconds": scene_seconds,
        "max_words": YOUNGEST.max_words,
        "fact_count": 0,
        "facts": [],
    }
    reservation = replace(
        _reservation(), worker_input={"confirmed_subject": "con chó", "learning": request}
    )
    repository = _Repository(record=SimpleNamespace())
    with contextlib.suppress(StoryOutputInvalid):
        complete_generated_story(
            repository,
            principal=PRINCIPAL,
            reservation=reservation,
            raw_story=story,  # type: ignore[arg-type]
            provider_call_id="call",
            model_id="m",
            model_revision="r",
        )
    return repository


def test_a_script_planned_within_the_band_target_is_stored() -> None:
    assert [name for name, _ in _complete(WITHIN).calls] == ["complete"]


def test_a_script_planned_over_the_band_target_is_rejected_with_the_fixed_code(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.WARNING):
        repository = _complete(OVER_TARGET)

    assert [name for name, _ in repository.calls] == ["fail"]
    assert repository.calls[0][1]["error_code"] == STORY_OUTPUT_INVALID
    assert "step=check_planned_length reason=LEARNING_PLAN_OVER_BAND_LIMIT" in caplog.text
    assert OVER_TARGET[0] not in caplog.text


def test_the_script_limit_comes_from_the_age_band() -> None:
    assert [
        name for name, _ in _complete(OVER_TARGET, scene_seconds=BANDS[1].scene_seconds).calls
    ] == ["complete"]


class _LiteRepository:
    def __init__(self) -> None:
        self.calls: list[tuple[str, dict[str, Any]]] = []

    def complete_story_revision(self, **kwargs: Any) -> str:
        self.calls.append(("complete", kwargs))
        return "completed"

    def fail_story_revision(self, **kwargs: Any) -> str:
        self.calls.append(("fail", kwargs))
        return "failed"


@pytest.mark.parametrize(
    ("narrations", "age_months", "outcome"),
    [(WITHIN, 60, "completed"), (OVER_TARGET, 60, "failed"), (OVER_TARGET, 84, "completed")],
)
def test_the_run_lite_revision_path_applies_the_age_band_limit(
    narrations: list[str], age_months: int, outcome: str
) -> None:
    story = valid_story()
    for scene, text in zip(story["scenes"], narrations, strict=True):
        scene["narration"] = text
    repository = _LiteRepository()
    service = StoryRunLiteService.__new__(StoryRunLiteService)
    service._repository = repository  # type: ignore[assignment]
    service._story_generator = SimpleNamespace(generate=lambda context: (story, "call"))
    reservation = StoryRevisionReservation.__new__(StoryRevisionReservation)
    for name, value in {
        "story_revision_id": "rev",
        "context": {
            "worker_input": {"child_age_months": age_months},
            "model_id": "m",
            "model_revision": "r",
            "prompt_version": "p",
        },
        "command_result": None,
    }.items():
        object.__setattr__(reservation, name, value)

    assert service.complete_story_revision(reservation) == outcome
    if outcome == "failed":
        assert repository.calls[0][1]["error_code"] == "LEARNING_PLAN_OVER_BAND_LIMIT"


def test_only_the_two_checked_services_store_a_generated_revision() -> None:
    """A new caller of a repository's ``complete_story_revision`` has to run check 1 too."""

    callers = {
        path.relative_to(SOURCE_ROOT).as_posix()
        for path in SOURCE_ROOT.rglob("*.py")
        if re.search(r"repository\.complete_story_revision\(", path.read_text(encoding="utf-8"))
    }

    assert callers == {
        "application/services/story_output.py",
        "application/services/story_run_lite.py",
    }


# ------------------------------------------------------------------ check 2: after the voice plan
def _video_source(narrations: list[str], *, age_months: int = 48) -> Any:
    source = learning_source()
    scenes = [
        {
            **scene,
            "narration": text,
            "fact_id": None,
            "direction": {"background_en": "A quiet meadow with grass.", "props": []},
        }
        for scene, text in zip(source.learning["scenes"], narrations, strict=True)
    ]
    return replace(
        source, age_months=age_months, learning={**source.learning, "scenes": scenes, "facts": []}
    )


def _pipeline(renderer: Any, rate: float = RENDERED_RATE) -> VideoPipeline:
    return VideoPipeline(
        timeline_generator=_Generator(_draft()),
        preparation=_Prep(),
        renderer=renderer,
        narration=_Narration(seconds_per_letter=rate),
        assembler=_Assembler(),
        validator=_Validator(),
    )


def _alerts(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [
        r.getMessage() for r in caplog.records if "VIDEO_PLAN_OVER_BAND_TARGET" in r.getMessage()
    ]


def test_a_plan_within_the_band_target_renders_without_an_alert(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.INFO):
        result = _pipeline(_Fits()).run(_video_source(WITHIN))

    assert 34_000 <= result.plan.total_ms <= 34_100
    assert _alerts(caplog) == []


def test_a_plan_over_the_band_target_renders_and_raises_the_alert(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.INFO):
        result = _pipeline(_Fits()).run(_video_source(OVER_TARGET))

    assert 35_400 <= result.plan.total_ms <= 35_600
    (alert,) = _alerts(caplog)
    assert alert.startswith("operational_alert code=VIDEO_PLAN_OVER_BAND_TARGET total_seconds=35.5")
    assert re.search(r"scenes=1:\d\.\d\d,2:\d\.\d\d,3:\d\.\d\d,4:\d\.\d\d,5:\d\.\d\d$", alert)
    assert re.search(r"video_plan_long_scene scene=1 seconds=7\.\d\d", caplog.text)
    assert "chó" not in caplog.text.casefold()


def test_a_plan_over_the_hard_maximum_fails_before_rendering(
    caplog: pytest.LogCaptureFixture,
) -> None:
    renderer = _Fits()
    with caplog.at_level(logging.INFO), pytest.raises(VideoPipelineError) as error:
        _pipeline(renderer, SLOW_RATE).run(_video_source(OVER_TARGET))

    assert error.value.code == "VIDEO_PLAN_OVER_BAND_LIMIT"
    assert renderer.jobs == []
    assert _alerts(caplog) == []
    assert "video_plan_refused code=VIDEO_PLAN_OVER_BAND_LIMIT scenes=1:" in caplog.text


def test_the_renderer_port_reports_the_hard_maximum_as_the_failure_code() -> None:
    reader = SimpleNamespace(read=lambda request: _video_source(OVER_TARGET))

    result = PipelineVideoRenderer(pipeline=_pipeline(_Fits(), SLOW_RATE), reader=reader).render(
        SimpleNamespace()
    )  # type: ignore[arg-type]

    assert result.failure_code == "VIDEO_PLAN_OVER_BAND_LIMIT"


def test_the_hard_maximum_comes_from_the_age_profile(monkeypatch: pytest.MonkeyPatch) -> None:
    assert age_profile.profile_for_age_months(48).hard_max_seconds == 38
    assert age_profile.profile_for_age_months(84).hard_max_seconds == 90
    monkeypatch.setitem(age_profile.BAND_HARD_MAX_SECONDS, "36-71", 35)

    with pytest.raises(VideoPipelineError, match="VIDEO_PLAN_OVER_BAND_LIMIT"):
        _pipeline(_Fits()).run(_video_source(OVER_TARGET))


def test_the_hard_maximum_never_exceeds_the_srs_maximum(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(age_profile.BAND_HARD_MAX_SECONDS, "36-71", 120)

    assert age_profile.profile_for_age_months(48).hard_max_seconds == 90


def test_the_band_target_comes_from_the_age_profile(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.INFO):
        _pipeline(_Fits()).run(_video_source(OVER_TARGET, age_months=84))  # five scenes of 10 s

    assert _alerts(caplog) == []
