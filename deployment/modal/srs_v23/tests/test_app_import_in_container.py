"""The apps must import inside the container, where the module sits in /root."""

import sys
from pathlib import Path

import pytest

MODULES = Path(__file__).resolve().parents[1]
if str(MODULES) not in sys.path:
    sys.path.insert(0, str(MODULES))

pytest.importorskip("modal")
import flux_image_app


def test_catalogue_comes_from_the_repository_here() -> None:
    found = flux_image_app._approved_catalogue_file(MODULES)

    assert found.is_file() and "story_video" in found.parts


@pytest.mark.parametrize("module_dir", ["/root", "/"])
def test_catalogue_path_does_not_fail_without_a_repository_above(module_dir: str) -> None:
    found = flux_image_app._approved_catalogue_file(Path(module_dir))

    assert found == Path(module_dir) / "approved_catalogue.py"


@pytest.mark.parametrize("app", sorted(MODULES.glob("*_app.py")), ids=lambda path: path.name)
def test_no_app_indexes_the_repository_root_at_import(app: Path) -> None:
    unguarded = [
        line for line in app.read_text(encoding="utf-8").splitlines()
        if "_MODULE_DIR.parents[" in line and not line.startswith(" ")
    ]

    assert unguarded == []
    assert 'str(_MODULE_DIR.parents[2] / "backend' not in app.read_text(encoding="utf-8")
