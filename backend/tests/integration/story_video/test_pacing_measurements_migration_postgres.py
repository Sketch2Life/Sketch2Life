"""Round-trip this migration only on a dedicated disposable PostgreSQL database."""
from __future__ import annotations

import os
from pathlib import Path

import pytest
from alembic.config import Config
from sqlalchemy import create_engine, text

from alembic import command
from sketch2life.infrastructure.config.settings import get_core_database_settings, get_settings


def test_pacing_migration_up_down_up(monkeypatch):
    url = os.environ.get("PACING_ROUNDTRIP_DATABASE_URL")
    if not url:
        pytest.skip("set PACING_ROUNDTRIP_DATABASE_URL to a dedicated disposable database")
    if "pacing_roundtrip" not in url.rsplit("/", 1)[-1]:
        pytest.fail("database name must contain pacing_roundtrip")
    monkeypatch.setenv("SKETCH2LIFE_DATABASE_URL", url)
    get_settings.cache_clear()
    get_core_database_settings.cache_clear()
    config = Config(str(Path(__file__).resolve().parents[3] / "alembic.ini"))
    engine = create_engine(url)
    def exists():
        with engine.connect() as connection:
            return connection.execute(text(
                "select count(*) from information_schema.columns where table_schema='story' "
                "and table_name='video_generations' "
                "and column_name='technical_validation_measurements'"
            )).scalar_one() == 1
    try:
        command.upgrade(config, "heads")  # every branch: later revisions read their tables
        assert exists()
        command.downgrade(config, "20261203_g4_0001")
        assert not exists()
        command.upgrade(config, "20261203_pm_0001")
        assert exists()
    finally:
        engine.dispose()
        get_settings.cache_clear()
        get_core_database_settings.cache_clear()
