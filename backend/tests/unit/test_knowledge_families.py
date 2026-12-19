"""Family cards: every value is one the engine knows, and an unmapped subject changes nothing."""

from __future__ import annotations

import json
import shutil
from typing import Any

import pytest

import sketch2life.infrastructure.knowledge.learning_request as learning_request
from sketch2life.domain.knowledge_family import KnowledgeFamilyError, parse_family
from sketch2life.domain.layer_places import PLACES
from sketch2life.domain.layer_stage import _BACKDROP_OF, _suits
from sketch2life.domain.story_video.approved_catalogue import place_description
from sketch2life.infrastructure.knowledge.card_repository import KnowledgeCardRepository
from sketch2life.infrastructure.knowledge.family_repository import (
    FAMILY_DIRECTORY,
    KnowledgeFamilyRepository,
)
from sketch2life.infrastructure.story_video.layers.core.picture_library import LIBRARY
from sketch2life.infrastructure.story_video.layers.scene.gestures import gestures_of
from sketch2life.infrastructure.story_video.layers.scene.verbs import IN_PLACE_VERBS, pace_of
from sketch2life.infrastructure.story_video.lesson_sounds import SOUND_FILES, SOUNDS

# The family name the engine itself uses when it stages each family's subject.
_ENGINE_FAMILY = {
    "vehicle": "wheels", "bicycle": "wheels", "train": "wheels", "flying_bird": "wings", "ground_bird": "legs", "quadruped": "legs",
    "high_speed_train": "wheels",
    "swimmer": "swim", "plant": "static", "person": "person", "airplane": None, "boat": "boat",
}
_REPOSITORY = KnowledgeFamilyRepository()


def _has_a_picture(place: str) -> bool:
    """Some folder of the library holds the place (each subject reads only its own and shared)."""

    return any(LIBRARY.glob(f"*/background.{place}.day.png"))


class _NoFamilies:
    def for_subject(self, subject: str) -> None:
        return None


class _NoCards:
    def approved_for_subject(self, subject: str) -> None:
        return None


class _Broken:
    def for_subject(self, subject: str) -> None:
        raise KnowledgeFamilyError("KNOWLEDGE_FAMILY_UNREADABLE")


def _build(subject: str, **changes: Any) -> dict[str, Any] | None:
    arguments: dict[str, Any] = {
        "context": {"age_months": 48}, "subject": subject, "visible_features": [],
        "lesson_notes": None, "enabled": True, "cards": _NoCards(),
    }
    arguments.update(changes)
    return learning_request.build_learning_request(**arguments)


def _raw() -> dict[str, Any]:
    return json.loads((FAMILY_DIRECTORY / "quadruped.json").read_text(encoding="utf-8"))


def test_every_knowledge_card_is_mapped_or_listed_as_unassigned() -> None:
    mapped, unassigned = _REPOSITORY.mapping()
    cards = {card.card_id for card in KnowledgeCardRepository().all_cards()}

    assert not set(mapped) & set(unassigned)
    assert set(mapped) | set(unassigned) == cards
    assert set(mapped.values()) <= {family.family_id for family in _REPOSITORY.all_families()}


def test_every_shipped_family_parses_and_is_one_the_engine_has() -> None:
    assert {family.family_id for family in _REPOSITORY.all_families()} == set(_ENGINE_FAMILY)


@pytest.mark.parametrize("family", _REPOSITORY.all_families(), ids=lambda item: item.family_id)
def test_every_action_is_heard_by_the_engine(family) -> None:
    in_place = {verb for verbs in IN_PLACE_VERBS.values() for verb in verbs}
    bird = family.family_id == "ground_bird"
    for action in family.actions:
        assert pace_of(action) or action in in_place or gestures_of(action, bird=bird), action


@pytest.mark.parametrize("family", _REPOSITORY.all_families(), ids=lambda item: item.family_id)
def test_every_place_can_be_shown_for_the_family(family) -> None:
    for place in family.places:
        backdrop = _BACKDROP_OF[place]
        assert backdrop in PLACES and _suits(backdrop, _ENGINE_FAMILY[family.family_id]), place
        assert _has_a_picture(place), place


@pytest.mark.parametrize("family", _REPOSITORY.all_families(), ids=lambda item: item.family_id)
def test_a_family_has_only_the_moves_of_its_engine_family(family) -> None:
    engine = _ENGINE_FAMILY[family.family_id]
    assert engine in ("wings", "swim") or not {"rise", "descend"} & set(family.moves)
    assert engine == "person" or "wave" not in family.moves


def test_the_sound_codes_are_the_sounds_the_engine_can_play() -> None:
    raw = json.loads((FAMILY_DIRECTORY / "sound_codes.json").read_text(encoding="utf-8"))
    files = [item["file"] for item in raw["sounds"] if item["source"] == "file"]

    assert FAMILY_DIRECTORY.parents[1] / raw["directory"] == SOUNDS

    assert set(files) == set(SOUND_FILES.values())
    assert all((SOUNDS / name).is_file() for name in files)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("moves", "jump"), ("places", "moon_base"), ("props", "car"), ("sounds", "roar"),
        ("lessons", "helmet"),
    ],
)
def test_a_value_the_engine_does_not_know_is_refused(field: str, value: str) -> None:
    raw = _raw()
    raw[field] = [value]

    with pytest.raises(KnowledgeFamilyError, match="KNOWLEDGE_FAMILY_UNKNOWN_CODE"):
        parse_family(raw, sound_codes=_REPOSITORY.sound_codes())


@pytest.mark.parametrize(
    "damage",
    [{"actions": []}, {"places": "yard"}, {"props": ["ball", "ball"]}, {"file": "a.png"}],
)
def test_a_wrongly_shaped_family_is_refused(damage: dict[str, Any]) -> None:
    with pytest.raises(KnowledgeFamilyError, match="KNOWLEDGE_FAMILY_INVALID"):
        parse_family({**_raw(), **damage}, sound_codes=_REPOSITORY.sound_codes())


def test_a_subject_name_finds_its_family_without_an_approved_card() -> None:
    found = _REPOSITORY.for_subject("con mèo")

    assert found is not None and found.family_id == "quadruped"
    assert _REPOSITORY.for_subject("con bướm") is None
    assert _REPOSITORY.for_subject("khủng long") is None


def test_a_mapped_subject_tells_the_writer_what_can_be_shown() -> None:
    block = _build("con mèo")

    assert block is not None
    assert 0 < len(block["motion_hints"]) <= 6
    assert block["setting"] == ", ".join(
        place_description(code) for code in ("meadow", "living_room", "garden")
    )
    assert block["facts"] == [] and block["fact_source"] == "AI_DRAFT"


@pytest.mark.parametrize("subject", ["khủng long", "con bướm"])
def test_an_unmapped_subject_gives_the_same_request_as_before(subject: str) -> None:
    block = _build(subject)

    assert block == _build(subject, families=_NoFamilies())
    assert block is not None and block["motion_hints"] == [] and block["setting"] == ""


def test_a_lesson_story_keeps_its_own_direction() -> None:
    notes = "Mèo sống trong nhà."

    assert _build("con mèo", lesson_notes=notes) == _build(
        "con mèo", lesson_notes=notes, families=_NoFamilies()
    )


def test_a_failed_lookup_never_blocks_a_story(tmp_path) -> None:
    expected = _build("con mèo", families=_NoFamilies())

    assert _build("con mèo", families=_Broken()) == expected
    shutil.copytree(FAMILY_DIRECTORY, tmp_path / "families")
    (tmp_path / "families" / "quadruped.json").write_text("{", encoding="utf-8")
    broken = KnowledgeFamilyRepository(tmp_path / "families")
    assert _build("con mèo", families=broken) == expected


@pytest.mark.parametrize(
    ("subject", "family_id", "first_place"),
    [
        ("máy bay", "airplane", "airport"), ("thuyền", "boat", "lake_surface"),
        ("đầu bếp", "person", "kitchen"), ("Bác sĩ", "person", "hospital_room"),
        ("lính cứu hỏa", "person", "fire_station"), ("cảnh sát", "person", "police_station"),
        ("cô giáo", "person", "classroom"),
    ],
)
def test_every_topic_subject_without_a_walking_family_has_its_own(
    subject: str, family_id: str, first_place: str
) -> None:
    found = _REPOSITORY.for_subject(subject)

    assert found is not None and found.family_id == family_id
    assert found.places[0] == first_place
    for place in found.places:
        assert _suits(_BACKDROP_OF[place], _ENGINE_FAMILY[family_id]), place
        assert _has_a_picture(place), place
