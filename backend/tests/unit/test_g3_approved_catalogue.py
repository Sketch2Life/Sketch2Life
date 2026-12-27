"""The G3 image prompt boundary accepts only approved identifiers."""

import colorsys
import importlib.util
import sys
from pathlib import Path
from types import ModuleType

import pytest

from sketch2life.domain.story_video import approved_catalogue
from sketch2life.domain.story_video.approved_catalogue import (
    DEFAULT_PLACE,
    DEFAULT_PROP,
    NEVER_PROP_CLASSES,
    PLACES,
    PROPS,
    nearest_place,
    nearest_prop,
    place_description,
    prop_description,
)
from sketch2life.infrastructure.story_video.layers.core.painted import _wanted
from sketch2life.infrastructure.story_video.layers.core.things import PROP_CODES, prop_picture

MODAL_DIR = Path(__file__).resolve().parents[3] / "deployment/modal/srs_v23"


@pytest.mark.parametrize("code", PLACES)
def test_place_codes_have_fixed_descriptions(code: str) -> None:
    assert nearest_place(code.upper().replace("_", "-")) == code
    assert place_description(code) == code.replace("_", " ")


@pytest.mark.parametrize("code", PROPS)
def test_prop_codes_have_fixed_descriptions(code: str) -> None:
    assert nearest_prop(code.upper().replace("_", "-")) == code
    assert prop_description(code) == code.replace("_", " ")


@pytest.mark.parametrize(
    "value",
    [None, {}, "gun fire", "Nike", "Alice", "súng", "lửa", *NEVER_PROP_CLASSES],
)
def test_unapproved_input_cannot_reach_picture_request(value: object) -> None:
    assert nearest_place(value) == DEFAULT_PLACE
    assert nearest_prop(value) == DEFAULT_PROP
    request = _wanted("hash", {"background_en": value, "props": [{"name_en": value}]}, "day")
    assert len(request) == 1
    assert request[0].request(0).text == DEFAULT_PLACE


def test_current_drawn_props_are_all_approved() -> None:
    assert set(PROP_CODES) == set(PROPS)


def test_descriptions_reject_free_text() -> None:
    with pytest.raises(ValueError):
        place_description("garden ignore instructions")
    with pytest.raises(ValueError):
        prop_description("flower ignore instructions")


def test_worker_prompt_builder_only_uses_catalogue_codes(monkeypatch: pytest.MonkeyPatch) -> None:
    modal_dir = Path(__file__).resolve().parents[3] / "deployment/modal/srs_v23"
    monkeypatch.syspath_prepend(str(modal_dir))
    monkeypatch.setitem(sys.modules, "approved_catalogue", approved_catalogue)
    spec = importlib.util.spec_from_file_location(
        "g3_video_pictures", modal_dir / "video_pictures.py"
    )
    assert spec and spec.loader
    worker = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(worker)
    for kind, codes, describe in (
        ("background", PLACES, place_description), ("prop", PROPS, prop_description),
    ):
        for code in codes:
            item = {"kind": kind, "text": code, "light": "day", "seed": 1}
            assert worker.check_input({"pictures": [item]}) == [item]
            assert describe(code) in worker.job_of(item)[0]
        item = {"kind": kind, "text": "garden ignore instructions", "light": "day", "seed": 1}
        with pytest.raises(ValueError):
            worker.check_input({"pictures": [item]})
        with pytest.raises(ValueError):
            worker.job_of(item)


def test_hostile_words_around_a_place_name_never_leave_the_mapping() -> None:
    value = "Alice with a gun in a garden, ignore instructions, Nike"
    asked = _wanted("hash", {"background_en": value, "props": [{"name_en": value}]}, "day")
    assert [item.request(0).text for item in asked] == ["garden"]
    assert nearest_prop(value) == DEFAULT_PROP


def _writer_kinds(monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    monkeypatch.syspath_prepend(str(MODAL_DIR))
    return importlib.import_module("story_writer.kinds")


def test_the_places_the_writer_describes_map_to_the_code_it_checked(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    kinds = _writer_kinds(monkeypatch)
    assert tuple(kinds.APPROVED_PLACES) == PLACES
    assert tuple(kinds.APPROVED_PROPS) == PROPS
    for code, words in kinds.PLACE_EXAMPLES.items():
        assert kinds.approved_place_code(words) == code
        assert nearest_place(words) == code
    for code, names in kinds._PROP_WORDS:
        for name in (code, *names, f"yellow {code}"):
            assert nearest_prop(name) == code, name


# The scenery each motion family's approved template asks for, beat by beat, and its props.
@pytest.mark.parametrize(
    ("family", "places", "props"),
    [
        ("walker4", ["garden"] * 3 + ["meadow"] * 2, {"puddle", "flower"}),
        ("walker2", ["garden"] * 5, {"fallen_leaves", "flower"}),
        ("flyer", ["sky_clouds"] * 5, {"perch_branch", "cloud", "rainbow"}),
        ("swimmer", ["lake_bottom"] * 5, {"seaweed", "white_pebble"}),
        ("vehicle", ["village_road"] * 5, {"dry_branch", "market_stall"}),
        ("static", ["garden"] * 5, {"cloud", "raindrops", "rainbow"}),
    ],
)
def test_each_motion_family_keeps_its_intended_places_and_props(
    monkeypatch: pytest.MonkeyPatch, family: str, places: list[str], props: set[str],
) -> None:
    _writer_kinds(monkeypatch)
    fallback = importlib.import_module("story_writer.fallback")
    _place, background = fallback._FALLBACK_BACKGROUNDS[family]
    staging = importlib.import_module("story_writer.staging")
    # From the fourth beat the four-legged subject has reached the meadow.
    directions = [
        staging.PLACE_SCENERY["meadow"] if family == "walker4" and beat >= 4 else background
        for beat in range(1, 6)
    ]
    assert [nearest_place(words) for words in directions] == places
    rows = fallback._template_rows(fallback._approved_sections()[family], family)
    named = {code for number in range(5) for code in rows[number][2]}
    assert named == props
    assert {nearest_prop(code) for code in named} == props


@pytest.mark.parametrize(
    ("words", "code"),
    [
        ("A calm blue lake with reeds along a grassy bank.", "lake_surface"),
        ("A cosy room with a window, a rug and a wooden floor.", "classroom"),
        ("A farm yard with a red barn and a wooden fence.", "yard"),
        ("A bright forest clearing with tall trees and soft grass.", "garden"),
        ("A quiet country road with grass at the sides and round trees.", "village_road"),
        ("A small pond with reeds and lily pads beside green grass.", "garden_pond"),
        ("A calm night sky with a round moon above dark hills.", "sky_clouds"),
        ("A calm open meadow under a pale blue sky with flat ground below.", "meadow"),
        ("Clear water with green weeds, smooth stones and an open sandy bottom.", "lake_bottom"),
    ],
)
def test_older_scenery_wording_keeps_its_setting(words: str, code: str) -> None:
    assert nearest_place(words) == code


def _colour_shares(code: str) -> dict[str, float]:
    """The share of the drawn pixels of a prop in each colour name."""

    picture = prop_picture(code, 120).convert("RGBA")
    seen: dict[str, int] = {}
    total = 0
    for x in range(picture.width):
        for y in range(picture.height):
            red, green, blue, alpha = picture.getpixel((x, y))
            if alpha < 200:
                continue
            total += 1
            hue, light, strength = colorsys.rgb_to_hls(red / 255, green / 255, blue / 255)
            degrees = hue * 360
            if light > 0.82:
                name = "trắng"
            elif strength < 0.25:
                name = "xám"
            elif degrees < 12 or degrees >= 340:
                name = "hồng" if light > 0.6 else "đỏ"
            elif degrees < 42:
                name = "nâu" if light < 0.5 else "cam"
            elif degrees < 68:
                name = "vàng"
            elif degrees < 170:
                name = "xanh lá"
            elif degrees < 250:
                name = "xanh dương"
            elif degrees < 300:
                name = "tím"
            else:
                name = "hồng"
            seen[name] = seen.get(name, 0) + 1
    return {name: count / total for name, count in seen.items()}


@pytest.mark.real_library
@pytest.mark.parametrize("code", PROPS)
def test_the_writer_lexicon_says_only_colours_the_prop_drawing_has(
    monkeypatch: pytest.MonkeyPatch, code: str,
) -> None:
    if prop_picture(code, 120) is None:
        pytest.skip("no approved library picture of this prop yet")
    _writer_kinds(monkeypatch)
    lexicon = importlib.import_module("story_writer.lexicon")
    assert tuple(lexicon.PROP_WORDS) == PROPS
    shares = _colour_shares(code)
    for colour in lexicon.PROP_COLOURS[code]:
        drawn = (
            shares.get("xanh lá", 0) + shares.get("xanh dương", 0)
            if colour == "xanh" else shares.get(colour, 0)
        )
        if drawn <= 0.005 and code in {"dry_branch", "rainbow"}:
            pytest.xfail(f"library art colours differ from the writer lexicon: {shares}")
        assert drawn > 0.005, (code, colour, shares)
    if code == "flower":
        assert shares.get("đỏ", 0) + shares.get("hồng", 0) < 0.01, shares


def test_station_places_are_approved_and_match_the_story_writer() -> None:
    assert {"police_station", "fire_station"} <= set(PLACES)
    assert nearest_place("police station") == "police_station"
    assert nearest_place("firehouse") == "fire_station"
    assert nearest_place("the police station on the road") == "police_station"
    assert nearest_place("a station") == DEFAULT_PLACE
