"""The layers engine's packages stay in their layers. ``core`` is the base and imports nothing
above it. The trait-family packages (in ``families/``) each import only the core, the scene
composition and themselves, never another family. ``scene`` composes the families: which scene
modules import which families is listed here, so a new dependency is added on purpose."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

import sketch2life.infrastructure.story_video.layers as layers

PACKAGE = "sketch2life.infrastructure.story_video.layers"
ROOT = Path(layers.__file__).parent
FAMILIES = ("bird", "poultry", "quadruped", "vehicle", "person", "swimmer", "plant", "walker")
SHARED = ("core", "scene")
# The scene modules that import families, and which ones; every other scene module imports none.
SCENE_FAMILIES = {
    "engine.py": {"plant", "poultry", "quadruped", "vehicle", "walker"},
    "renderer.py": set(FAMILIES),
    "making.py": set(FAMILIES),
    "crossing.py": {"bird"},
    "crossing_plan.py": {"bird", "poultry", "quadruped"},
    "labels.py": {"vehicle"},
    "posing.py": {"bird", "plant", "swimmer", "vehicle"},
    "route.py": {"quadruped"},
    "shared_views.py": {"poultry"},
    "teaching.py": {"bird", "plant", "vehicle"},
}


def _layer_imports(path: Path) -> set[str]:
    """The layers sub-packages a module imports, at run time or for type checking only. A family
    is named by itself (``bird``), not by the ``families`` package that holds it."""

    found: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        names: list[str] = []
        if isinstance(node, ast.ImportFrom) and node.module:
            names = [node.module] + [f"{node.module}.{alias.name}" for alias in node.names]
        elif isinstance(node, ast.Import):
            names = [alias.name for alias in node.names]
        for name in names:
            if name.startswith(PACKAGE + "."):
                parts = name[len(PACKAGE) + 1:].split(".")
                if parts[0] == "families" and len(parts) > 1:
                    found.add(parts[1])
                elif parts[0] != "families":
                    found.add(parts[0])
    return found


def _wrong(modules: list[Path], allowed) -> dict[str, list[str]]:
    return {
        path.relative_to(ROOT).as_posix(): sorted(_layer_imports(path) - allowed(path))
        for path in modules
        if _layer_imports(path) - allowed(path)
    }


def test_every_layers_module_lives_in_a_package() -> None:
    loose = sorted(p.name for p in ROOT.glob("*.py") if p.name != "__init__.py")
    assert loose == []
    assert {p.name for p in ROOT.iterdir() if (p / "__init__.py").is_file()} == {
        *SHARED, "families",
    }
    families = ROOT / "families"
    assert sorted(p.name for p in families.glob("*.py") if p.name != "__init__.py") == []
    assert {p.name for p in families.iterdir() if (p / "__init__.py").is_file()} == {*FAMILIES}


@pytest.mark.parametrize("family", FAMILIES)
def test_a_family_imports_only_the_core_the_scene_and_itself(family: str) -> None:
    modules = sorted((ROOT / "families" / family).rglob("*.py"))
    assert modules
    assert _wrong(modules, lambda path: {*SHARED, family}) == {}


def test_the_core_imports_only_itself() -> None:
    modules = sorted((ROOT / "core").rglob("*.py"))
    assert modules
    assert _wrong(modules, lambda path: {"core"}) == {}


def test_the_scene_imports_only_the_core_itself_and_the_families_listed() -> None:
    modules = sorted((ROOT / "scene").rglob("*.py"))
    assert modules
    assert _wrong(modules, lambda path: {*SHARED, *SCENE_FAMILIES.get(path.name, set())}) == {}
