"""A READY script: the story a video is rendered from, supplied instead of generated.

Two stages meet at one data contract, the stored ``learning`` story (the shape the template path
also writes): ``facts``, ``scenes`` (each with ``direction.background_en`` and
``direction.props``), ``narration`` and ``title``. The script stage (a teacher's lesson plan, an
AI writer, or a fixture) produces it; the render stage reads it. This module loads such a script,
checks it before any frame is drawn, and lists the library pictures it asks for and the library
lacks (the NEEDS list). It reads files and never draws, paints or calls a model.

A scene names its place by ``direction.background_en`` (a library place code such as ``yard``)
and each prop by ``name_en`` (a library prop code such as ``fallen_leaves``). A prop may carry
``tag`` when its file is not ``prop.<name_en>.png`` (for example ``company.ducks``).
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Final

from sketch2life.domain.story_video.approved_catalogue import (
    PICTURE_PROPS,
    PLACES,
    PROPS,
    register_library_tags,
)

FACT_KINDS: Final = ("WHAT_IT_IS", "PART", "USE", "PLACE")
SCRIPT_SOURCES: Final = ("READY", "TEMPLATE", "MODEL", "MIXED")
LIGHTS: Final = ("day", "night", "evening")
SHARED: Final = "shared"
_CODE: Final = re.compile(r"^[a-z][a-z0-9_]*$")


class ReadyScriptError(ValueError):
    """The script cannot be read at all."""


@dataclass(frozen=True)
class ScriptReport:
    errors: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()
    needs: tuple[str, ...] = ()  # "<subject>/<tag>" pictures neither folder holds
    unrenderable: tuple[str, ...] = ()  # codes the render stage has no approved entry for
    checked: dict[str, Any] = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return not (self.errors or self.needs or self.unrenderable)

    def text(self) -> str:
        lines: list[str] = []
        for title, items in (
            ("ERRORS (the script is invalid)", self.errors),
            ("NEEDS (library pictures missing, generate and store them)", self.needs),
            ("NOT RENDERABLE (no approved place or prop entry yet)", self.unrenderable),
            ("WARNINGS", self.warnings),
        ):
            if items:
                lines.append(f"{title}:")
                lines.extend(f"  - {item}" for item in items)
        return "\n".join(lines)


def load_script(path: Path | str) -> dict[str, Any]:
    """The story-JSON of ``path``."""

    try:
        data = json.loads(Path(path).read_text("utf-8"))
    except (OSError, ValueError) as error:
        raise ReadyScriptError(f"READY_SCRIPT_UNREADABLE: {error}") from error
    if not isinstance(data, dict):
        raise ReadyScriptError("READY_SCRIPT_NOT_AN_OBJECT")
    return data


def prop_tag(prop: Mapping[str, Any]) -> str:
    """The library file stem of a prop: its ``tag``, else ``prop.<name_en>``."""

    tag = prop.get("tag")
    return str(tag) if tag else f"prop.{prop.get('name_en')}"


def background_tag(scene: Mapping[str, Any]) -> str:
    direction = scene.get("direction")
    place = direction.get("background_en") if isinstance(direction, Mapping) else ""
    stage = scene.get("stage")
    light = stage.get("light") if isinstance(stage, Mapping) else None
    return f"background.{str(place).strip()}.{light or 'day'}"


def validate_script(
    script: Mapping[str, Any],
    *,
    subject: str | None = None,
    library: Path | None = None,
) -> ScriptReport:
    """Check ``script`` and, when ``library`` is given, which of its pictures are missing there.

    ``subject`` is the library folder of the drawing (``picture_library/<subject>/``); ``shared``
    is always read too. Nothing here stops at the first fault: the whole list is returned.
    """

    errors: list[str] = []
    warnings: list[str] = []
    scenes = script.get("scenes")
    if not isinstance(scenes, Sequence) or isinstance(scenes, str) or not scenes:
        return ScriptReport(errors=("scenes: a non-empty list is required",))
    facts = script.get("facts")
    facts = facts if isinstance(facts, Sequence) and not isinstance(facts, str) else []
    if not facts:
        errors.append("facts: a non-empty list is required")
    fact_kind: dict[str, str] = {}
    for fact in facts:
        if not isinstance(fact, Mapping):
            errors.append("facts: every fact must be an object")
            continue
        fid, kind = str(fact.get("id") or ""), fact.get("kind")
        if not fid or fid in fact_kind:
            errors.append(f"fact id {fid!r} is empty or repeated")
        if kind not in FACT_KINDS:
            errors.append(f"fact {fid}: kind {kind!r} is not one of {FACT_KINDS}")
        if not str(fact.get("text") or "").strip():
            errors.append(f"fact {fid}: text is empty")
        fact_kind[fid] = str(kind)
    if not str(script.get("title") or "").strip():
        errors.append("title is empty")
    if script.get("script_source") not in (None, *SCRIPT_SOURCES):
        errors.append(
            f"script_source {script.get('script_source')!r} is not one of {SCRIPT_SOURCES}"
        )

    wanted: list[tuple[str, str, str]] = []  # (folder kind, tag, where)
    order: list[str] = []
    for position, scene in enumerate(scenes, start=1):
        where = f"scene {position}"
        if not isinstance(scene, Mapping):
            errors.append(f"{where}: must be an object")
            continue
        if scene.get("scene_index") != position:
            errors.append(
                f"{where}: scene_index is {scene.get('scene_index')!r}, expected {position}"
            )
        if not str(scene.get("narration") or "").strip():
            errors.append(f"{where}: narration is empty")
        fid = scene.get("fact_id")
        if fid is not None:
            if fid not in fact_kind:
                errors.append(f"{where}: fact_id {fid!r} is not in facts")
            else:
                order.append(fact_kind[fid])
        direction = scene.get("direction")
        place = direction.get("background_en") if isinstance(direction, Mapping) else None
        if not isinstance(place, str) or not _CODE.match(place.strip()):
            errors.append(f"{where}: direction.background_en must be one library place code")
            continue
        stage = scene.get("stage") if isinstance(scene.get("stage"), Mapping) else {}
        light = stage.get("light") or "day"
        if light not in LIGHTS:
            errors.append(f"{where}: stage.light {light!r} is not one of {LIGHTS}")
        place = place.strip()
        if place not in PLACES:
            wanted.append(("library place", place, where))
        wanted.append(("picture", f"background.{place}.{light}", where))
        props = direction.get("props") if isinstance(direction, Mapping) else None
        if not isinstance(props, Sequence) or isinstance(props, str):
            errors.append(f"{where}: direction.props must be a list")
            continue
        if not props:
            warnings.append(f"{where}: no prop")
        for prop in props:
            code = str(prop.get("name_en") or "") if isinstance(prop, Mapping) else ""
            if not _CODE.match(code):
                errors.append(f"{where}: a prop has no library code in name_en")
                continue
            companion = str(prop.get("tag") or "").startswith("company.")
            if code not in (*PROPS, *PICTURE_PROPS) and not companion:
                wanted.append(("library prop", code, where))
            wanted.append(("picture", prop_tag(prop), where))

    expected = [kind for kind in FACT_KINDS if kind in order]
    if order != expected:
        warnings.append(f"fact kinds come in the order {order}, usual is {list(FACT_KINDS)}")
    if len(scenes) != 5:
        warnings.append(f"{len(scenes)} scenes, the lesson videos use 5")

    needs: list[str] = []
    unrenderable: list[str] = []
    for kind, tag, where in wanted:
        if kind.startswith("library"):
            # A code outside the approved catalogue is renderable only as a picture of the library.
            if library is None or subject is None:
                line = f"{kind} {tag} ({where})"
                if not any(item.startswith(f"{kind} {tag} (") for item in unrenderable):
                    unrenderable.append(line)
        elif library is not None and subject is not None and not has_picture(library, subject, tag):
            line = f"{subject}/{tag}"
            if line not in needs:
                needs.append(line)
    return ScriptReport(tuple(errors), tuple(warnings), tuple(needs), tuple(unrenderable))


def has_picture(library: Path, subject: str, tag: str) -> bool:
    """Is ``<tag>.png`` in the subject's folder or in ``shared`` (one folder level inside each)?"""

    for root in (library / subject, library / SHARED):
        for pattern in (f"{tag}.png", f"*/{tag}.png"):
            if any(path.is_file() for path in root.glob(pattern)):
                return True
    return False


def prepare(
    script: Mapping[str, Any], *, subject: str, library: Path
) -> tuple[dict[str, Any], ScriptReport]:
    """The ``learning`` story to render and the report on it.

    A script that passes is made renderable: every place and prop code its pictures stand for is
    registered as an exact code (``register_library_tags``), so no word of it is read as the
    nearest approved place or prop. Props tagged ``company.*`` (the ducks, a mother) are drawn by
    the walker's company from the narration, not as props, so they leave ``direction.props``.
    A script that does not pass is returned unchanged: nothing is registered.
    """

    report = validate_script(script, subject=subject, library=library)
    learning = json.loads(json.dumps(script))
    if not report.ok:
        return learning, report
    places: set[str] = set()
    props: set[str] = set()
    left: list[str] = []
    for scene in learning["scenes"]:
        direction = scene["direction"]
        places.add(direction["background_en"].strip())
        kept = []
        for prop in direction["props"]:
            if str(prop.get("tag") or "").startswith("company."):
                left.append(str(prop["tag"]))
                continue
            props.add(prop["name_en"])
            kept.append(prop)
        direction["props"] = kept
    register_library_tags(tuple(sorted(places)), tuple(sorted(props)))
    note = tuple(f"{tag} is left to the walker company (not a prop)" for tag in sorted(set(left)))
    return learning, ScriptReport(report.errors, (*report.warnings, *note), (), ())
