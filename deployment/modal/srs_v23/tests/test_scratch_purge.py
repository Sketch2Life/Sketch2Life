from __future__ import annotations

import json
import os
import runpy
import shutil
import stat
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scratch_purge import ATTEMPT_AGE_SECONDS, CACHE_AGE_SECONDS, purge

_DEV = "sketch2life/dev"
_CACHE_DIRS = ("narration-cache", "picture-cache", f"{_DEV}/prepare-cache")
_ATTEMPT = f"{_DEV}/job/generation/attempt"
_MARGIN = 60  # comfortably farther apart than exFAT timestamp precision


def _mtime(path: Path, stamp: float) -> None:
    os.utime(path, (stamp, stamp))


def _file(path: Path, stamp: float, data: bytes = b"") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    _mtime(path, stamp)
    return path


def _old_attempt(root: Path, now: float) -> Path:
    attempt = root / _ATTEMPT
    old = now - ATTEMPT_AGE_SECONDS - _MARGIN
    _file(attempt / "input/source.modal_narration", old)
    _file(attempt / "input/request.json", old)
    _file(attempt / "input/manifest.json", old)
    _mtime(attempt / "input", old)
    _mtime(attempt, old)
    return attempt


@pytest.mark.parametrize("cache", _CACHE_DIRS)
def test_old_cache_files_are_removed_and_recent_files_remain(tmp_path, cache):
    now = time.time()
    old = _file(tmp_path / cache / "nested/old", now - CACHE_AGE_SECONDS - _MARGIN)
    fresh = _file(tmp_path / cache / "recent", now - CACHE_AGE_SECONDS + _MARGIN)
    unrelated = _file(tmp_path / "other/old", now - CACHE_AGE_SECONDS - _MARGIN)

    assert purge(tmp_path, now=now) == {"cache_files": 1, "attempt_inputs": 0, "attempt_dirs": 0, "errors": 0}
    assert not old.exists()
    assert fresh.is_file()
    assert unrelated.is_file()


def test_old_input_only_attempt_is_removed_with_its_marker(tmp_path):
    now = time.time()
    attempt = _old_attempt(tmp_path, now)

    assert purge(tmp_path, now=now) == {"cache_files": 0, "attempt_inputs": 1, "attempt_dirs": 0, "errors": 0}
    assert not attempt.exists()


def test_an_interrupted_upload_with_only_a_marker_is_eligible(tmp_path):
    now = time.time()
    old = now - ATTEMPT_AGE_SECONDS - _MARGIN
    source = _file(tmp_path / _ATTEMPT / "input/source.modal_scene_check", old)
    _mtime(source.parent, old)
    _mtime(source.parent.parent, old)

    assert purge(tmp_path, now=now)["attempt_inputs"] == 1
    assert not source.parent.parent.exists()


@pytest.mark.parametrize(
    "recent_name", ["", "input", "input/manifest.json", "input/source.modal_narration"]
)
def test_recent_input_files_or_directory_protect_the_entire_attempt(tmp_path, recent_name):
    now = time.time()
    attempt = _old_attempt(tmp_path, now)
    _mtime(attempt / recent_name, now - ATTEMPT_AGE_SECONDS + _MARGIN)

    assert purge(tmp_path, now=now)["attempt_inputs"] == 0
    assert {item.name for item in (attempt / "input").iterdir()} == {
        "manifest.json", "request.json", "source.modal_narration"
    }


def test_old_attempt_output_remains_available_for_late_collection(tmp_path):
    now = time.time()
    attempt = _old_attempt(tmp_path, now)
    video = _file(attempt / "output/video.mp4", now - ATTEMPT_AGE_SECONDS - _MARGIN, b"video")
    _mtime(attempt, now - ATTEMPT_AGE_SECONDS - _MARGIN)

    assert purge(tmp_path, now=now)["attempt_inputs"] == 1
    assert not (attempt / "input").exists()
    assert video.read_bytes() == b"video"


@pytest.mark.parametrize("keep", [None, "output/video.mp4", "output/reparse"])
def test_whole_attempt_requires_every_entry_to_be_old_and_regular(tmp_path, monkeypatch, keep):
    now = time.time()
    expired = now - 24 * 60 * 60 - _MARGIN
    attempt = _old_attempt(tmp_path, now)
    for entry in (attempt / "input").iterdir():
        _mtime(entry, expired)
    _mtime(attempt / "input", expired)
    output = _file(attempt / "output/video.mp4", expired, b"video")
    _file(attempt / "output/video-manifest.json", expired, b"manifest")
    outside = _file(tmp_path / "sketch2life/prod/job/generation/attempt/video.mp4", expired)
    if keep == "output/video.mp4":
        _mtime(output, now - 24 * 60 * 60)
    elif keep == "output/reparse":
        junction = _file(attempt / keep, expired)
        lstat = Path.lstat

        def fake_lstat(path):
            if path == junction:
                info = lstat(path)
                return SimpleNamespace(
                    st_mode=info.st_mode,
                    st_mtime=info.st_mtime,
                    st_file_attributes=stat.FILE_ATTRIBUTE_REPARSE_POINT,
                )
            return lstat(path)

        monkeypatch.setattr(Path, "lstat", fake_lstat)
    _mtime(attempt / "output", expired)
    _mtime(attempt, expired)

    expected = {
        "cache_files": 0, "attempt_inputs": int(keep is not None),
        "attempt_dirs": int(keep is None), "errors": 0,
    }
    assert purge(tmp_path, dry_run=True, now=now) == expected
    assert output.is_file()
    assert purge(tmp_path, now=now) == expected
    assert attempt.exists() == (keep is not None)
    assert outside.is_file()


def test_dry_run_counts_eligible_entries_without_deleting(tmp_path):
    now = time.time()
    attempt = _old_attempt(tmp_path, now)
    cache = _file(tmp_path / "narration-cache/old.wav", now - CACHE_AGE_SECONDS - _MARGIN)

    counts = purge(tmp_path, now=now, dry_run=True)

    assert counts == {"cache_files": 1, "attempt_inputs": 1, "attempt_dirs": 0, "errors": 0}
    assert (attempt / "input/source.modal_narration").is_file()
    assert cache.is_file()
    assert purge(tmp_path, now=now) == counts
    assert purge(tmp_path, now=now) == {"cache_files": 0, "attempt_inputs": 0, "attempt_dirs": 0, "errors": 0}


def test_input_outside_the_attempt_layout_is_ignored(tmp_path):
    now = time.time()
    old = now - ATTEMPT_AGE_SECONDS - _MARGIN
    source = _file(tmp_path / _DEV / "job/generation/input/request.json", old)
    _mtime(source.parent, old)

    assert purge(tmp_path, now=now)["attempt_inputs"] == 0
    assert source.is_file()


def test_failed_attempt_removal_is_reported_as_a_count(tmp_path, monkeypatch):
    now = time.time()
    attempt = _old_attempt(tmp_path, now)

    def deny_removal(path):
        raise PermissionError(path)

    monkeypatch.setattr(shutil, "rmtree", deny_removal)

    assert purge(tmp_path, now=now) == {"cache_files": 0, "attempt_inputs": 0, "attempt_dirs": 0, "errors": 1}
    assert (attempt / "input/source.modal_narration").is_file()


@pytest.mark.parametrize("failure_stage", [None, "reload", "commit", "walk"])
def test_scheduled_purge_reports_only_counts_and_fails_on_errors(
    monkeypatch, capsys, failure_stage
):
    def stage(name):
        if name == failure_stage:
            raise OSError("private scratch path")

    image = SimpleNamespace()
    image.pip_install = image.add_local_file = lambda *args, **kwargs: image
    volume = SimpleNamespace(reload=lambda: stage("reload"), commit=lambda: stage("commit"))
    monkeypatch.setitem(
        sys.modules,
        "modal",
        SimpleNamespace(
            App=lambda *args: SimpleNamespace(function=lambda **kwargs: lambda fn: fn),
            Image=SimpleNamespace(debian_slim=lambda **kwargs: image),
            Volume=SimpleNamespace(from_name=lambda *args, **kwargs: volume),
            Period=lambda **kwargs: None,
        ),
    )
    counts = {
        "cache_files": 0, "attempt_inputs": 0, "attempt_dirs": 1,
        "errors": int(failure_stage == "walk"),
    }
    monkeypatch.setattr(sys.modules["scratch_purge"], "purge", lambda *args, **kwargs: counts)
    job = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scratch_purge_app.py"))
    if failure_stage is None:
        assert job["purge_scratch"]() == counts
    else:
        with pytest.raises(RuntimeError, match="^SCRATCH_PURGE_FAILED$") as error:
            job["purge_scratch"]()
        assert error.value.__suppress_context__

    captured = capsys.readouterr()
    assert json.loads(captured.out) == {
        "cache_files": 0, "attempt_inputs": 0, "attempt_dirs": int(failure_stage != "reload"),
        "errors": int(failure_stage is not None),
    }
    assert captured.err == ""


def test_left_behind_input_is_kept_for_four_hours_and_no_longer() -> None:
    assert ATTEMPT_AGE_SECONDS == 4 * 60 * 60
    assert CACHE_AGE_SECONDS == 2 * 60 * 60

