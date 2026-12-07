"""Expose the shared catalogue module that the picture worker image mounts at /root."""

import importlib.util
import sys
from pathlib import Path

_CATALOGUE = (
    Path(__file__).resolve().parents[4]
    / "backend/src/sketch2life/domain/story_video/approved_catalogue.py"
)
if "approved_catalogue" not in sys.modules:
    _spec = importlib.util.spec_from_file_location("approved_catalogue", _CATALOGUE)
    assert _spec is not None and _spec.loader is not None
    _module = importlib.util.module_from_spec(_spec)
    sys.modules["approved_catalogue"] = _module
    _spec.loader.exec_module(_module)
