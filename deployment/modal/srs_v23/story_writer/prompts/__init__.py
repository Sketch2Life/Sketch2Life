"""Read named sections of the UTF-8 story prompt files."""

from functools import cache
from pathlib import Path


@cache
def _sections(filename: str) -> dict[str, str]:
    source = Path(__file__).with_name(f"{filename}.txt").read_text(encoding="utf-8")
    return dict(section.split("\n", 1) for section in source[:-1].removeprefix("@@ ").split("\n@@ "))


def prompt_text(filename: str, section: str) -> str:
    return _sections(filename)[section]
