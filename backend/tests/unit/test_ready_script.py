"""A READY script is checked before any frame is drawn (video_pipeline.ready_script)."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from sketch2life.application.video_pipeline import ready_script as rs


def _scene(n: int, place: str = "yard", props: list[dict] | None = None, fact: str | None = None):
    return {
        "scene_index": n,
        "fact_id": fact,
        "narration": f"Lời {n}.",
        "stage": {"light": "day", "move": "stay"},
        "direction": {"background_en": place, "props": props or []},
    }


def _script() -> dict:
    kinds = ("WHAT_IT_IS", "PART", "USE", "PLACE")
    facts = [{"id": f"f{i}", "kind": k, "text": "x"} for i, k in enumerate(kinds, 1)]
    scenes = [
        _scene(1, fact="f1"),
        _scene(2, props=[{"name_en": "fallen_leaves"}], fact="f2"),
        _scene(3),
        _scene(4, fact="f3"),
        _scene(5, fact="f4"),
    ]
    return {"title": "T", "script_source": "READY", "facts": facts, "scenes": scenes}


def _library(tmp_path: Path, *names: str) -> Path:
    for name in names:
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"png")
    return tmp_path


def test_valid_script_with_all_pictures_is_ok(tmp_path: Path) -> None:
    library = _library(tmp_path, "cat/background.yard.day.png", "cat/prop.fallen_leaves.png")
    report = rs.validate_script(_script(), subject="cat", library=library)
    assert report.ok and not report.errors and report.needs == ()


def test_missing_pictures_are_listed_as_needs(tmp_path: Path) -> None:
    report = rs.validate_script(_script(), subject="cat", library=_library(tmp_path, "cat/x.txt"))
    assert report.needs == ("cat/background.yard.day", "cat/prop.fallen_leaves")
    assert not report.ok and "NEEDS" in report.text()


def test_shared_folder_and_one_level_subfolders_count(tmp_path: Path) -> None:
    library = _library(
        tmp_path, "shared/background.yard.day.png", "cat/more/prop.fallen_leaves.png"
    )
    assert rs.validate_script(_script(), subject="cat", library=library).needs == ()


def test_other_subjects_folder_is_never_used(tmp_path: Path) -> None:
    library = _library(tmp_path, "dog/background.yard.day.png", "dog/prop.fallen_leaves.png")
    assert len(rs.validate_script(_script(), subject="cat", library=library).needs) == 2


def test_company_tag_is_picture_checked_but_not_a_prop(tmp_path: Path) -> None:
    script = _script()
    script["scenes"][1]["direction"]["props"] = [
        {"name_en": "company_ducks", "tag": "company.ducks"}
    ]
    library = _library(tmp_path, "shared/background.yard.day.png")
    assert rs.validate_script(script, subject="cat", library=library).needs == (
        "cat/company.ducks",
    )
    library = _library(tmp_path, "shared/company.ducks.png")
    learning, report = rs.prepare(script, subject="cat", library=library)
    assert report.ok and learning["scenes"][1]["direction"]["props"] == []


def test_library_code_outside_catalogue_needs_a_picture(tmp_path: Path) -> None:
    script = _script()
    script["scenes"][0]["direction"]["background_en"] = "meadow_sunset"
    assert rs.validate_script(script).unrenderable == ("library place meadow_sunset (scene 1)",)
    library = _library(tmp_path, "cat/prop.fallen_leaves.png", "cat/background.yard.day.png")
    assert rs.validate_script(script, subject="cat", library=library).needs == (
        "cat/background.meadow_sunset.day",
    )


def test_prepare_registers_exact_library_codes(tmp_path: Path) -> None:
    from sketch2life.domain.story_video import approved_catalogue as catalogue

    script = _script()
    script["scenes"][0]["direction"]["background_en"] = "pond"
    script["scenes"][1]["direction"]["props"] = [{"name_en": "red_ball"}]
    library = _library(
        tmp_path,
        "cat/background.pond.day.png",
        "cat/background.yard.day.png",
        "cat/prop.red_ball.png",
    )
    assert catalogue.nearest_place("pond") == "garden_pond"  # the old reading, until registered
    try:
        _learning, report = rs.prepare(script, subject="cat", library=library)
        assert report.ok
        assert catalogue.nearest_place("pond") == "pond"
        assert catalogue.nearest_prop("red_ball") == "red_ball"
    finally:
        catalogue.clear_library_tags()
    assert catalogue.nearest_place("pond") == "garden_pond"


def test_failed_script_registers_nothing(tmp_path: Path) -> None:
    from sketch2life.domain.story_video import approved_catalogue as catalogue

    script = _script()
    script["scenes"][0]["direction"]["background_en"] = "pond"
    _learning, report = rs.prepare(script, subject="cat", library=_library(tmp_path, "cat/a.txt"))
    assert not report.ok and catalogue.nearest_place("pond") == "garden_pond"


@pytest.mark.parametrize(
    ("edit", "needle"),
    [
        (lambda s: s["scenes"].pop(), "scene count"),
        (lambda s: s["scenes"][1].update(scene_index=9), "scene_index"),
        (lambda s: s["scenes"][2].update(narration=" "), "narration is empty"),
        (lambda s: s["facts"][0].update(kind="WHY"), "kind"),
        (lambda s: s["scenes"][0].update(fact_id="nope"), "not in facts"),
        (lambda s: s["scenes"][0]["direction"].update(background_en="A big yard"), "place code"),
        (lambda s: s.update(title=""), "title"),
        (lambda s: s.update(facts=[]), "facts"),
        (lambda s: s["scenes"][0]["stage"].update(light="noon"), "light"),
    ],
)
def test_invalid_scripts_are_errors(edit, needle: str) -> None:
    script = copy.deepcopy(_script())
    edit(script)
    report = rs.validate_script(script)
    if needle == "scene count":  # fewer scenes is only a warning
        assert report.ok and any("5" in w for w in report.warnings)
        return
    assert any(needle in error for error in report.errors) and not report.ok


def test_kind_order_and_missing_props_only_warn() -> None:
    script = _script()
    script["scenes"][0]["fact_id"], script["scenes"][4]["fact_id"] = "f4", "f1"
    report = rs.validate_script(script)
    assert report.errors == () and any("order" in w for w in report.warnings)
    assert any("no prop" in w for w in report.warnings)


def test_no_scenes_is_an_error() -> None:
    assert rs.validate_script({"title": "t", "scenes": []}).errors


def test_load_script_reads_json_and_refuses_junk(tmp_path: Path) -> None:
    good = tmp_path / "a.json"
    good.write_text(json.dumps(_script()), "utf-8")
    assert rs.load_script(good)["title"] == "T"
    bad = tmp_path / "b.json"
    bad.write_text("[1]", "utf-8")
    with pytest.raises(rs.ReadyScriptError):
        rs.load_script(bad)
    with pytest.raises(rs.ReadyScriptError):
        rs.load_script(tmp_path / "missing.json")
