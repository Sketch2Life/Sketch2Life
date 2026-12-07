from __future__ import annotations

from pathlib import Path

import pytest
from alembic.config import Config
from alembic.script import ScriptDirectory

from sketch2life.infrastructure.story_run_lite.tables import video_generations
from sketch2life.infrastructure.story_video.pacing_measurements import validated_measurements


def document():
    return {"schema_version": "sketch2life.video-technical-measurements.v1",
            "raw_silence_share": 0.279, "longest_gap_ms": 900,
            "gaps_over_900ms": 0, "voice_rate": 0.91}


def test_graph_and_sql_null():
    backend = Path(__file__).resolve().parents[2]
    config = Config(str(backend / "alembic.ini"))
    config.set_main_option("script_location", str(backend / "alembic"))
    script = ScriptDirectory.from_config(config)
    assert script.get_revision("20261203_pm_0001").down_revision == "20261203_g4_0001"
    assert "20261203_pm_0001" in script.get_heads()
    assert video_generations.c.technical_validation_measurements.type.none_as_null


def test_valid_document():
    assert validated_measurements(document(), "gen") == document()
    assert validated_measurements(None, "gen") is None


@pytest.mark.parametrize("change", [
    {"schema_version": "wrong"}, {"extra": 1}, {"raw_silence_share": 1.1},
    {"raw_silence_share": 0.00001}, {"raw_silence_share": float("nan")},
    {"raw_silence_share": True}, {"longest_gap_ms": -1}, {"longest_gap_ms": 1.0},
    {"gaps_over_900ms": True}, {"voice_rate": 0.92}, {"voice_rate": True},
])
def test_invalid_document_is_discarded(change, caplog):
    value = document() | change
    assert validated_measurements(value, "gen") is None
    assert "code=VIDEO_MEASUREMENTS_INVALID generation=gen" in caplog.text
    assert str(value) not in caplog.text


def test_missing_key_is_discarded():
    value = document()
    del value["voice_rate"]
    assert validated_measurements(value, "gen") is None
