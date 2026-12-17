"""Rules of the family cards: what the video engine can show for one motion family.

A family card holds only codes and words the engine already knows. It states no fact about a
subject and stores no picture or path: a place or prop code is resolved by the picture library.
Nothing here knows files, HTTP or a model.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping
from dataclasses import dataclass
from typing import Any, Final

from sketch2life.domain.layer_stage import ACTIONS, VIEWS
from sketch2life.domain.story_video.approved_catalogue import PICTURE_PROPS, PLACES, PROPS

# The redrawn sides of a vehicle, beside the camera distances every family has.
VEHICLE_VIEWS: Final = ("three_quarter_front", "rear")
LESSONS: Final = ("give_way_on_road",)
_FIELDS: Final = (
    "views", "actions", "moves", "places", "props", "sounds", "crossers", "lessons",
    "not_supported",
)


class KnowledgeFamilyError(ValueError):
    def __init__(self, code: str, *, detail: str = "") -> None:
        self.code = code
        super().__init__(f"{code}: {detail}" if detail else code)


@dataclass(frozen=True)
class KnowledgeFamily:
    family_id: str
    views: tuple[str, ...]
    actions: tuple[str, ...]
    moves: tuple[str, ...]
    places: tuple[str, ...]
    props: tuple[str, ...]
    sounds: tuple[str, ...]
    crossers: tuple[str, ...]
    lessons: tuple[str, ...]
    not_supported: tuple[str, ...]


def _list(raw: Mapping[str, Any], field: str, family_id: str) -> tuple[str, ...]:
    value = raw.get(field)
    if (
        not isinstance(value, list)
        or not all(isinstance(item, str) and item.strip() for item in value)
        or len(set(value)) != len(value)
    ):
        raise KnowledgeFamilyError("KNOWLEDGE_FAMILY_INVALID", detail=f"{family_id}.{field}")
    return tuple(value)


def parse_family(raw: Mapping[str, Any], *, sound_codes: Collection[str]) -> KnowledgeFamily:
    family_id = raw.get("family_id") if isinstance(raw, Mapping) else None
    if not isinstance(family_id, str) or set(raw) != {"family_id", *_FIELDS}:
        raise KnowledgeFamilyError("KNOWLEDGE_FAMILY_INVALID", detail=str(family_id))
    values = {field: _list(raw, field, family_id) for field in _FIELDS}
    if not values["views"] or not values["actions"] or not values["places"]:
        raise KnowledgeFamilyError("KNOWLEDGE_FAMILY_INVALID", detail=family_id)
    allowed: dict[str, Collection[str]] = {
        "views": (*VIEWS, *VEHICLE_VIEWS),
        "moves": ACTIONS,
        "places": PLACES,
        "props": (*PROPS, *PICTURE_PROPS),
        "sounds": sound_codes,
        "crossers": (*PROPS, *PICTURE_PROPS),
        "lessons": LESSONS,
    }
    for field, known in allowed.items():
        if unknown := [item for item in values[field] if item not in known]:
            raise KnowledgeFamilyError(
                "KNOWLEDGE_FAMILY_UNKNOWN_CODE", detail=f"{family_id}.{field}: {unknown[0]}"
            )
    return KnowledgeFamily(family_id=family_id, **values)


__all__ = [
    "KnowledgeFamily", "KnowledgeFamilyError", "LESSONS", "VEHICLE_VIEWS", "parse_family",
]
