from __future__ import annotations

import ast
import hashlib
import importlib.util
import inspect
import json
import sys
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace

import pytest

REPO_ROOT = Path(__file__).resolve().parents[4]
MODAL_DIR = Path(__file__).resolve().parents[1]
BACKEND_SRC = REPO_ROOT / "backend" / "src"
for import_path in (str(MODAL_DIR), str(BACKEND_SRC)):
    if import_path not in sys.path:
        sys.path.insert(0, import_path)

from contracts import L4_WORKLOADS


def _load_worker(module_name: str, filename: str):
    spec = importlib.util.spec_from_file_location(module_name, MODAL_DIR / filename)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


worker = _load_worker("sketch2life_dev_story_registry", "language_audio_app.py")
drawing_worker = _load_worker("sketch2life_dev_drawing_registry", "drawing_vlm_app.py")


def _registry() -> dict[str, object]:
    return json.loads((MODAL_DIR / "workloads.json").read_text(encoding="utf-8"))


def _entry(workload_id: str) -> dict[str, object]:
    entries = _registry()["workloads"]
    return next(item for item in entries if item["id"] == workload_id)


def _parent_input(**changes: object) -> dict[str, object]:
    return {
        "schema_version": "sketch2life.story-generation-input.v3",
        "role": "PARENT",
        "language": "vi",
        "topic": "animals",
        "confirmed_subject": "butterfly",
        "understanding_revision": 1,
        "drawing_sha256": "a" * 64,
        "visible_features": ["two wings"],
        "child_age_months": 60,
        "context_revision": 1,
        "adult_confirmed_idea": "A safe story.",
        "rewrite_instruction": None,
        "lesson_subject_learning_notes": None,
        "lesson_direction": None,
        "primary_activity": {
            "title": "Observe a garden",
            "objective": "Notice colors.",
            "materials_text": "",
            "preparation_text": "",
            "instructions_text": "Observe with an adult.",
            "observation_notes": "",
            "safety_notes": "Stay with an adult.",
            "activity_kind": "outdoor",
        },
        "primary_activity_sha256": "b" * 64,
        **changes,
    }



def _source_of(name: str) -> str:
    """A handler's source from the file: Modal replaces the function with its own object."""

    text = (MODAL_DIR / "language_audio_app.py").read_text(encoding="utf-8")
    for node in ast.walk(ast.parse(text)):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == name:
            return ast.get_source_segment(text, node) or ""
    raise AssertionError(f"no function {name}")


def test_story_workload_is_disabled_and_admitted_in_l4() -> None:
    entry = _entry("story.generate")
    assert entry["execution_group"] == "l4"
    assert entry["enabled"] is False
    assert "story.generate" in L4_WORKLOADS
    assert "story.generate.q38" not in L4_WORKLOADS


def test_story_registry_uses_the_dev_qwen38_candidate() -> None:
    entry = _entry("story.generate")
    assert entry["candidate"] == (
        "Qwen/Qwen3.8-27B-FP8@c3a462cc3d38cf351f3b26cbd763469eeb74ef81"
    )
    assert worker.TEXT_MODEL_ID == "Qwen/Qwen3.8-27B-FP8"
    assert worker.TEXT_MODEL_REVISION == "c3a462cc3d38cf351f3b26cbd763469eeb74ef81"


def test_drawing_worker_uses_the_shared_dev_model_revision() -> None:
    assert drawing_worker.MODEL_ID == worker.TEXT_MODEL_ID
    assert drawing_worker.MODEL_REVISION == worker.TEXT_MODEL_REVISION


def test_story_registry_has_no_qwen35_fallback_selector() -> None:
    entry = _entry("story.generate")
    assert "fallback_candidate" not in entry
    assert "qwen35" not in json.dumps(entry).casefold()


def test_retired_topic_suggest_and_sketch_guide_are_not_dispatchable() -> None:
    assert "parent.topic-subjects.suggest" not in L4_WORKLOADS
    assert "parent.sketch-guide.generate" not in L4_WORKLOADS
    assert _entry("parent.topic-subjects.suggest")["enabled"] is False
    assert _entry("parent.sketch-guide.generate")["enabled"] is False


def test_shared_worker_router_omits_retired_dispatches() -> None:
    routes = worker._shared_qwen_routes()
    assert "parent.topic-subjects.suggest" not in routes
    assert "parent.sketch-guide.generate" not in routes
    assert "parent.topic-subjects.validate" in routes


def test_dev_story_handler_validates_v3_parent_schema() -> None:
    source = _source_of("generate_story_and_storyboard")
    assert '"sketch2life.story-generation-input.v3"' in source
    assert 'data.get("role") not in ("PARENT", "TEACHER")' in source
    assert '"primary_activity_sha256"' in source


def test_story_handler_requires_bounded_activity_text_and_hash() -> None:
    source = _source_of("generate_story_and_storyboard")
    assert '"primary_activity"' in source
    assert '"instructions_text"' in source
    assert "primary_activity_sha256" in source
    assert "hashlib.sha256" in source


def test_q38_profile_specific_worker_validator_is_absent() -> None:
    source = inspect.getsource(worker)
    assert "_validate_story_q38_input" not in source
    assert "STORY_Q38_PROFILE" not in source
    assert "qwen38_allow_unpinned_dev" not in source


def test_story_prompt_uses_only_the_selected_activity_content() -> None:
    data = _parent_input()
    prompt = worker._parent_story_prompt(data)
    assert "Observe a garden" in prompt
    assert "Observe with an adult" in prompt
    assert "primary_activity_sha256" not in prompt


def test_story_prompt_omits_selection_ids_and_unapproved_context() -> None:
    data = _parent_input(
        context_entries=[{"kind": "INTEREST", "text": "private-context-sentinel"}],
        activity_selection_sha256="selection-hash-sentinel",
    )
    prompt = worker._parent_story_prompt(data)
    assert "private-context-sentinel" not in prompt
    assert "selection-hash-sentinel" not in prompt


def test_story_prompt_includes_only_the_adult_reviewed_rewrite_instruction() -> None:
    prompt = worker._parent_story_prompt(
        _parent_input(rewrite_instruction="Keep the ending gentle.")
    )
    assert "Keep the ending gentle." in prompt


def test_current_teacher_visual_workloads_remain_registered() -> None:
    ids = {item["id"] for item in _registry()["workloads"]}
    assert "presentation.svg-draft.generate" in ids
    assert "lesson.visual.generate" in ids


def test_teacher_visual_workloads_remain_disabled_until_review() -> None:
    # Owner decision 2026-11-27: the AI vector draft is on; it stays a teacher-reviewed draft.
    assert _entry("presentation.svg-draft.generate")["enabled"] is True
    assert _entry("lesson.visual.generate")["enabled"] is False


def test_flux_lesson_visual_contract_uses_a_reviewed_plan() -> None:
    # SRS 31.21 (Rev75): the picture is made only from a reviewed plan, named by its revision
    # reference and content hash; a request carries 4-8 steps and the worker also accepts 3.
    source = (MODAL_DIR / "flux_image_app.py").read_text(encoding="utf-8")
    contract = source[
        source.index("def _validate_lesson_visual_input(") : source.index("def _sketch_guide_scene_request(")
    ]
    for required in (
        '"plan_revision_ref"',
        '"content_hash"',
        'set(data) != {',
        "_SHA256.fullmatch",
        'not 3 <= len(data["steps"]) <= 8',
    ):
        assert required in contract
    worker_body = source[source.index("def generate_approved_lesson_visual_candidate(") :]
    assert "_validate_lesson_visual_input(data)" in worker_body
    assert '"content_hash": data["content_hash"]' in worker_body
    assert '"plan_revision_ref": data["plan_revision_ref"]' in worker_body


def test_video_and_storyboard_registry_entries_remain_present() -> None:
    ids = {item["id"] for item in _registry()["workloads"]}
    assert {"storyboard.generate", "video.timeline.generate", "video.scene.validate"} <= ids


def test_story_output_parser_is_the_dev_content_parser() -> None:
    assert callable(worker._parse_story_content_output)
    source = inspect.getsource(worker._parse_story_content_output)
    assert "StoryOutputValidationError" in source
    assert "story" in source


def test_story_model_revision_is_not_selected_from_settings() -> None:
    settings_source = (BACKEND_SRC / "sketch2life" / "infrastructure" / "config" / "settings.py").read_text(
        encoding="utf-8"
    )
    assert "story_generation_profile" not in settings_source
    assert "modal_qwen_profile" not in settings_source


def test_story_prompt_includes_the_hint_as_a_separate_field() -> None:
    prompt = worker._parent_story_prompt(_parent_input(adult_rewrite_hint="gentle hint"))
    assert '"adult_rewrite_hint":"gentle hint"' in prompt


@pytest.mark.parametrize("role", ["PARENT", "TEACHER"])
@pytest.mark.parametrize("hint", [None, "gentle hint", "x" * 400])
def test_story_handler_accepts_optional_bounded_rewrite_hint(role, hint, capsys):
    _run_story_contract(role, hint)
    assert "gentle hint" not in capsys.readouterr().out


@pytest.mark.parametrize("hint", ["", "x" * 401, 42])
def test_story_handler_rejects_invalid_rewrite_hint(hint):
    with pytest.raises(worker.WorkerContractError, match="MODAL_INPUT_NOT_ALLOWED"):
        _run_story_contract("PARENT", hint)


def test_story_handler_accepts_legacy_manifest_without_hint():
    _run_story_contract("PARENT", None, omit_hint=True)


def _run_story_contract(role, hint, omit_hint=False):
    data = _parent_input(role=role, adult_rewrite_hint=hint)
    if omit_hint:
        del data["adult_rewrite_hint"]
    activity = json.dumps(data["primary_activity"], ensure_ascii=False, sort_keys=True,
                          separators=(",", ":")).encode("utf-8")
    data["primary_activity_sha256"] = hashlib.sha256(activity).hexdigest()
    tree = ast.parse((MODAL_DIR / "language_audio_app.py").read_text(encoding="utf-8"))
    function = next(node for node in tree.body
                    if isinstance(node, ast.FunctionDef) and node.name == "generate_story_and_storyboard")
    function.decorator_list = []
    class ContractAccepted(Exception):
        pass
    def stage(name):
        if name == "runtime_preparation":
            raise ContractAccepted
    namespace = dict(vars(worker))
    namespace.update(
        worker_phase=lambda _name: nullcontext(), worker_stage=stage,
        parse_worker_input=lambda *_args, **_kwargs: SimpleNamespace(workload="story.generate"),
        refresh_worker_volume=lambda _volume: None,
        _read_json_asset=lambda *_args, **_kwargs: data,
    )
    exec(compile(ast.Module(body=[function], type_ignores=[]), "<story-handler>", "exec"), namespace)  # noqa: S102
    try:
        namespace["generate_story_and_storyboard"]({})
    except ContractAccepted:
        return
    raise AssertionError("story handler did not reach runtime preparation")
