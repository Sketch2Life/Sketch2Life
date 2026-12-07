"""Tests for backend-wide dotenv isolation."""

from pathlib import Path

import pytest

from sketch2life.infrastructure.config.settings import CoreDatabaseSettings, Settings


def test_default_env_file_is_ignored_and_restored(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, pytestconfig: pytest.Config
) -> None:
    env_file = tmp_path / "settings.env"
    env_file.write_text("SKETCH2LIFE_DATABASE_URL=sqlite:///synthetic.db\n")
    monkeypatch.delenv("SKETCH2LIFE_DATABASE_URL", raising=False)
    classes = (Settings, CoreDatabaseSettings)
    for cls in classes:
        monkeypatch.setitem(cls.model_config, "env_file", env_file)

    cleanups = []

    class Config:
        add_cleanup = cleanups.append

    conftest = pytestconfig.pluginmanager.get_plugin(str(Path(__file__).parents[1] / "conftest.py"))
    assert conftest is not None
    conftest.pytest_configure(Config())
    try:
        for cls in classes:
            assert cls().database_url is None
            assert cls(_env_file=env_file).database_url.get_secret_value() == "sqlite:///synthetic.db"
    finally:
        for cleanup in reversed(cleanups):
            cleanup()

    for cls in classes:
        assert cls.model_config["env_file"] == env_file
        assert cls().database_url.get_secret_value() == "sqlite:///synthetic.db"
