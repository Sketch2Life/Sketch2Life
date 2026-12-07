"""Age-based cleanup of the dev scratch volume, using only filesystem metadata."""

from __future__ import annotations

import errno
import os
import shutil
import stat
import time
from collections.abc import Iterator
from pathlib import Path

CACHE_AGE_SECONDS = 2 * 60 * 60
# Owner decision 2026-12-01: four hours. Every worker that reads attempt input times out
# within 30 minutes with no retries; the rest is room for queueing and startup. A call
# queued longer than that loses its input and fails. The backend normally removes input
# itself; this age only covers what was left behind.
ATTEMPT_AGE_SECONDS = 4 * 60 * 60
ATTEMPT_OUTPUT_AGE_SECONDS = 24 * 60 * 60


def empty_counts() -> dict[str, int]:
    return {"cache_files": 0, "attempt_inputs": 0, "attempt_dirs": 0, "errors": 0}


def purge(root: Path, *, dry_run: bool = False, now: float | None = None) -> dict[str, int]:
    """Count or remove expired cache files, attempt directories and staged input."""
    now = time.time() if now is None else now
    counts = empty_counts()
    try:
        if not _is_directory(root.lstat()):
            return counts
    except FileNotFoundError:
        return counts
    except OSError:
        counts["errors"] += 1
        return counts

    for name in ("narration-cache", "picture-cache"):
        _purge_cache(root / name, now - CACHE_AGE_SECONDS, dry_run, counts)

    project = root / "sketch2life"
    dev = project / "dev"
    try:
        if not (_is_directory(project.lstat()) and _is_directory(dev.lstat())):
            return counts
    except FileNotFoundError:
        return counts
    except OSError:
        counts["errors"] += 1
        return counts

    _purge_cache(dev / "prepare-cache", now - CACHE_AGE_SECONDS, dry_run, counts)
    input_cutoff = now - ATTEMPT_AGE_SECONDS
    output_cutoff = now - ATTEMPT_OUTPUT_AGE_SECONDS
    for job in _subdirs(dev, counts):
        if job.name == "prepare-cache":
            continue
        for generation in _subdirs(job, counts):
            for attempt in _subdirs(generation, counts):
                _purge_attempt(attempt, input_cutoff, output_cutoff, dry_run, counts)
    return counts


def _purge_cache(directory: Path, cutoff: float, dry_run: bool, counts: dict[str, int]) -> None:
    try:
        if not _is_directory(directory.lstat()):
            return
        for path in directory.iterdir():
            try:
                metadata = path.lstat()
                if _is_directory(metadata):
                    _purge_cache(path, cutoff, dry_run, counts)
                elif _is_regular(metadata) and metadata.st_mtime < cutoff:
                    if not dry_run:
                        path.unlink()
                    counts["cache_files"] += 1
            except FileNotFoundError:
                continue
            except OSError:
                counts["errors"] += 1
    except FileNotFoundError:
        return
    except OSError:
        counts["errors"] += 1


def _subdirs(parent: Path, counts: dict[str, int]) -> Iterator[Path]:
    try:
        for path in parent.iterdir():
            try:
                if _is_directory(path.lstat()):
                    yield path
            except FileNotFoundError:
                continue
            except OSError:
                counts["errors"] += 1
    except FileNotFoundError:
        return
    except OSError:
        counts["errors"] += 1


def _is_reparse_point(metadata: os.stat_result) -> bool:
    return bool(getattr(metadata, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)


def _is_directory(metadata: os.stat_result) -> bool:
    return stat.S_ISDIR(metadata.st_mode) and not _is_reparse_point(metadata)


def _is_regular(metadata: os.stat_result) -> bool:
    return stat.S_ISREG(metadata.st_mode) and not _is_reparse_point(metadata)


def _old_tree(path: Path, cutoff: float) -> bool:
    metadata = path.lstat()
    if metadata.st_mtime >= cutoff:
        return False
    if _is_directory(metadata):
        return all(_old_tree(child, cutoff) for child in path.iterdir())
    return _is_regular(metadata)


def _purge_attempt(
    attempt: Path, input_cutoff: float, output_cutoff: float, dry_run: bool, counts: dict[str, int]
) -> None:
    input_dir = attempt / "input"
    try:
        metadata = attempt.lstat()
        if not _is_directory(metadata) or metadata.st_mtime >= input_cutoff:
            return
        if metadata.st_mtime < output_cutoff and _old_tree(attempt, output_cutoff):
            if not dry_run:
                shutil.rmtree(attempt)
            counts["attempt_dirs"] += 1
            return
        if not _is_directory(input_dir.lstat()) or not _old_tree(input_dir, input_cutoff):
            return
    except FileNotFoundError:
        return
    except OSError:
        counts["errors"] += 1
        return

    if dry_run:
        counts["attempt_inputs"] += 1
        return

    try:
        shutil.rmtree(input_dir)
    except OSError:
        counts["errors"] += 1
        return
    counts["attempt_inputs"] += 1

    # rmdir leaves the attempt intact if it still holds output or other files.
    try:
        attempt.rmdir()
    except OSError as exc:
        if exc.errno not in {errno.ENOTEMPTY, errno.EEXIST}:
            counts["errors"] += 1
