"""FEAT-101: all narration clauses of a video in one worker call, kept for the video run."""

from __future__ import annotations

import io
import os
import sys
import time
import zipfile
from pathlib import Path

import pytest

MODAL_DIR = Path(__file__).resolve().parents[1]
if str(MODAL_DIR) not in sys.path:
    sys.path.insert(0, str(MODAL_DIR))

import narration_set  # noqa: E402

WAV = b"RIFF" + b"\x00" * 40


class Voice:
    def __init__(self) -> None:
        self.spoken: list[str] = []

    def __call__(self, text: str) -> bytes:
        self.spoken.append(text)
        return WAV + text.encode("utf-8")


def asked(tmp_path, texts, voice, *, now=1_000.0, revision="r1"):
    return narration_set.spoken(
        texts, voice="Hải Đăng", revision=revision, root=tmp_path, synthesize=voice, now=now
    )


def unzipped(archive: bytes) -> list[tuple[str, bytes]]:
    with zipfile.ZipFile(io.BytesIO(archive)) as opened:
        return [(info.filename, opened.read(info)) for info in opened.infolist()]


def test_every_clause_comes_back_in_order(tmp_path) -> None:
    voice = Voice()

    archive, counts = asked(tmp_path, ["Con ong bay.", "Nó có cánh."], voice)

    assert unzipped(archive) == [
        ("000.wav", WAV + "Con ong bay.".encode()),
        ("001.wav", WAV + "Nó có cánh.".encode()),
    ]
    assert counts == {"clauses": 2, "kept": 0}


def test_a_repeated_clause_is_spoken_once(tmp_path) -> None:
    voice = Voice()

    archive, _counts = asked(tmp_path, ["Ong bay.", "Ong bay."], voice)

    assert voice.spoken == ["Ong bay."]
    assert [name for name, _wav in unzipped(archive)] == ["000.wav", "001.wav"]


def test_a_second_call_speaks_only_what_changed(tmp_path) -> None:
    first, second = Voice(), Voice()
    asked(tmp_path, ["Câu một.", "Câu hai."], first)

    _archive, counts = asked(tmp_path, ["Câu một.", "Câu mới."], second, now=1_100.0)

    assert second.spoken == ["Câu mới."]
    assert counts == {"clauses": 2, "kept": 1}


def test_another_voice_model_speaks_again(tmp_path) -> None:
    asked(tmp_path, ["Câu một."], Voice())
    again = Voice()

    asked(tmp_path, ["Câu một."], again, revision="r2")

    assert again.spoken == ["Câu một."]


def test_kept_clauses_are_removed_after_two_hours(tmp_path) -> None:
    asked(tmp_path, ["Câu cũ."], Voice())
    # Near the present: exFAT cannot store a date before 1980.
    old = time.time() - 3 * 3600
    for path in tmp_path.rglob("*.wav"):
        os.utime(path, (old, old))
    again = Voice()

    asked(tmp_path, ["Câu khác."], again, now=time.time())

    assert len(list(tmp_path.rglob("*.wav"))) == 1


def test_a_damaged_answer_is_neither_kept_nor_returned(tmp_path) -> None:
    with pytest.raises(RuntimeError, match="MODAL_OUTPUT_INVALID"):
        asked(tmp_path, ["Câu một."], lambda _text: b"not a wav")

    assert not list(tmp_path.rglob("*.wav"))


def test_a_kept_clause_that_is_no_wav_is_spoken_again(tmp_path) -> None:
    asked(tmp_path, ["Câu một."], Voice())
    next(tmp_path.rglob("*.wav")).write_bytes(b"cut")
    again = Voice()

    asked(tmp_path, ["Câu một."], again, now=1_001.0)

    assert again.spoken == ["Câu một."]


@pytest.mark.parametrize(
    "data",
    [
        None,
        {"texts": ["a"]},
        {"texts": [], "voice": "Hải Đăng"},
        {"texts": ["a"], "voice": "Other"},
        {"texts": ["  "], "voice": "Hải Đăng"},
        {"texts": ["x" * 101], "voice": "Hải Đăng"},
        {"texts": ["a"] * 121, "voice": "Hải Đăng"},
        {"texts": [1], "voice": "Hải Đăng"},
        {"texts": ["a"], "voice": "Hải Đăng", "extra": 1},
    ],
)
def test_other_requests_are_refused(data) -> None:
    with pytest.raises(ValueError, match="MODAL_INPUT_NOT_ALLOWED"):
        narration_set.check_input(data)


def test_a_listed_request_is_accepted() -> None:
    assert narration_set.check_input({"texts": ["Ong bay."], "voice": "Hải Đăng"}) == ["Ong bay."]


def test_the_voice_can_be_loaded_ahead_by_a_warm_up_call() -> None:
    import ast
    from pathlib import Path

    source = (Path(__file__).resolve().parents[1] / "language_audio_app.py").read_text(
        encoding="utf-8"
    )
    function = next(
        node for node in ast.parse(source).body
        if isinstance(node, ast.FunctionDef) and node.name == "synthesize_narration_set"
    )
    body = ast.get_source_segment(source, function)

    assert 'if payload == {"warmup": True}:' in body
    assert body.index('{"warmup": True}') < body.index("parse_worker_input(")
    assert body.index("_loaded_narration_engine()") < body.index("parse_worker_input(")
