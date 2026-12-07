"""Focused checks for S6 replay reporting and offline safety."""
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
SCRIPT = ROOT / "tools/run_story_s6.py"
spec = importlib.util.spec_from_file_location("story_s6_runner", SCRIPT)
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)


def test_sample_covers_subjects_and_families():
    cases = json.loads(runner.CASES.read_text(encoding="utf-8"))
    selected = runner.sample_cases(cases)
    assert len(selected) == 20
    assert len({case["subject"] for case in selected}) == 20
    assert {runner.motion_family(case["subject"]) for case in selected} == {
        runner.motion_family(case["subject"]) for case in cases
    }
    assert selected == runner.sample_cases(cases)


def test_offline_report_and_sheet_preserve_missing_data(tmp_path):
    drafts = tmp_path / "drafts"
    drafts.mkdir()
    out = tmp_path / "out"
    story = {"case_id": "SCRIPT-EVAL-03", "opening": "A. B. C.",
             "middle": "D. E. F. G. H. I. J. K. L.", "ending": "M. N. O.",
             "learning": {"scenes": [{"direction": {"props": []}} for _ in range(5)]}}
    (drafts / "story.json").write_text(json.dumps(story), encoding="utf-8")
    run = subprocess.run([sys.executable, str(SCRIPT), "--drafts", str(drafts), "--out", str(out)],
                         capture_output=True, text=True, check=False)
    assert run.returncode == 0, run.stderr
    report = (out / "report.md").read_text(encoding="utf-8")
    sheet = (out / "grading_sheet.md").read_text(encoding="utf-8")
    assert "1.05 GPU hours" in report and "$2.10" in report
    assert "| M4 | 0/60 without a story | NOT MEASURED |" in report
    assert "PARTIAL" in report and "NOT MEASURED" in sheet
    assert sheet.count("| SCRIPT-EVAL-") == 20
    assert "story.json" in sheet and "A. B. C." in sheet


def test_live_refused_without_both_and_not_implemented_with_both(tmp_path):
    for flags in (["--live"], ["--spend-limit", "2"], ["--live", "--spend-limit", "2"]):
        run = subprocess.run([sys.executable, str(SCRIPT), "--drafts", str(tmp_path),
                              "--out", str(tmp_path / "out"), *flags],
                             capture_output=True, text=True, check=False)
        assert run.returncode != 0
    assert not (tmp_path / "out").exists()
