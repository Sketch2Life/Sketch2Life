"""Every prop named in an approved template narration is declared in that beat's Prop column.

Exception: the wish beat may name the goal prop (flower, rainbow, pebble) without declaring it."""

import re
import sys
from pathlib import Path

import pytest

MODAL = Path(__file__).resolve().parents[1]
if str(MODAL) not in sys.path:
    sys.path.insert(0, str(MODAL))

from story_writer.fallback import _approved_sections, _marked_sentences, _template_rows


def test_static_resolution_does_not_join_subject_to_away_word():
    rows = _template_rows(_approved_sections()["static"], "static")
    resolution = next(text for kind, text in rows[3][0] if kind == "resolve")
    assert resolution == "Gió đẩy mây ra xa khỏi {subject}."
    assert "ra xa hoa" not in resolution.format(subject="hoa")
from story_writer.kinds import APPROVED_PROPS, approved_prop_code

TEMPLATES = (MODAL / "story_writer" / "fallback_templates.md").read_text(encoding="utf-8")

# Vietnamese words of the narration -> the approved prop code they name (longest first).
KEYWORDS = (
    ("cành cây khô", "dry_branch"), ("cành khô", "dry_branch"), ("cành cây", "perch_branch"),
    ("cành", "perch_branch"), ("vũng nước", "puddle"), ("giọt nước", "raindrops"),
    ("mưa", "raindrops"), ("lá rụng", "fallen_leaves"), ("rong", "seaweed"),
    ("sỏi", "white_pebble"), ("cầu vồng", "rainbow"), ("mây", "cloud"),
    ("sạp hàng", "market_stall"), ("bụi hoa", "flower_bush"), ("khóm hoa", "flower"),
    ("bông hoa", "flower"), ("cánh hoa", "flower"), ("hoa", "flower"), ("quả bóng", "ball"), ("trái bóng", "ball"),
)


def _rows():
    for section in re.split(r"\n(?=## )", TEMPLATES):
        kind = section.split()[1]
        for line in section.splitlines():
            cells = [cell.strip() for cell in line.strip().strip("|").split(" | ")]
            if line.startswith("| ") and len(cells) == 7 and cells[0] not in ("Beat", "---"):
                yield kind, cells[0], " ".join(text for _, text in _marked_sentences(cells[1])), cells[3]


def _declared(cell):
    return set() if cell == "–" else {part.strip() for part in cell.split(",")}


def _named(narration):
    text = f" {narration.lower()} "
    found = set()
    for word, code in KEYWORDS:
        if f" {word} " in text.replace(".", " ").replace(",", " "):
            found.add(code)
            text = text.replace(word, " ")
    return found


@pytest.mark.parametrize(("kind", "beat", "narration", "props"), list(_rows()))
def test_every_prop_named_in_the_narration_is_declared_and_approved(kind, beat, narration, props):
    declared = _declared(props)
    assert declared <= set(APPROVED_PROPS), (kind, beat, declared)
    allowed = declared | ({"flower", "rainbow", "white_pebble"} if beat == "wish" else set())
    assert _named(narration) <= allowed, (kind, beat, _named(narration), declared)


def test_the_wish_beat_names_the_goal_flower_without_declaring_it():
    rows = {(kind, beat): (narration, props) for kind, beat, narration, props in _rows()}
    walker4 = rows[("walker4", "wish")]
    walker2 = rows[("walker2", "wish")]
    assert walker4[0] == "{intro} muốn tìm một bông hoa. Nắng sớm trải khắp khu vườn nhỏ."
    assert walker2[0] == "{intro} muốn ngắm một bông hoa. Nắng sớm trải khắp vườn. {name} vui vẻ nhìn quanh khu vườn."
    assert _declared(walker4[1]) == set() and _declared(walker2[1]) == set()
    for kind in ("walker4", "walker2"):
        for beat in ("obstacle", "try", "retry", "success"):
            narration, props = rows[(kind, beat)]
            assert _named(narration) <= _declared(props), (kind, beat)
        assert "flower" in _declared(rows[(kind, "retry")][1])
    # No colour word in the wish lines.
    assert not any(colour in walker4[0] + walker2[0] for colour in ("vàng", "đỏ", "hồng", "tím", "trắng"))


def test_the_template_file_has_rows_for_every_kind():
    assert {kind for kind, *_ in _rows()} == {
        "walker4", "walker2", "flyer", "swimmer", "vehicle", "static",
        "air", "rail", "water", "insect", "crawler",
    }


def test_prop_names_outside_the_approved_list_map_to_the_nearest_code():
    assert approved_prop_code("dry branch") == "dry_branch"
    assert approved_prop_code("white pebble") == "white_pebble"
    assert approved_prop_code("tree branch") == "perch_branch"
    assert approved_prop_code("yellow flower") == "flower"
    assert approved_prop_code("market stalls") == "market_stall"
    assert approved_prop_code("weeds") == "seaweed"
    assert approved_prop_code("leaves") == "fallen_leaves"
    assert approved_prop_code("rain") == "raindrops"
    assert approved_prop_code("clouds") == "cloud"
    assert approved_prop_code("puddle") == "puddle"
    assert approved_prop_code("knife") is None
    assert approved_prop_code("dog") is None
    assert approved_prop_code("scissors") is None


@pytest.mark.parametrize("family", ["walker4", "walker2", "flyer", "swimmer", "vehicle", "static"])
def test_template_obstacles_and_word_budgets(family):
    rows = _template_rows(_approved_sections()[family], family)
    values = {"name": "B\u00f4ng B\u00f4ng", "intro": "Ch\u00fa ch\u00f3 nh\u1ecf B\u00f4ng B\u00f4ng", "call": "ch\u00fa", "subject": "ch\u00f3", "Subject": "Ch\u00f3"}
    subject_scenes = 0
    for lines, _, _, _, _, replacement in rows:
        formatted = [(kind, text.format(**values)) for kind, text in lines]
        mandatory = [text for kind, text in formatted if kind in {"keep", "resolve"}]
        assert 1 <= len(mandatory) <= 2
        assert all(len(text.split()) <= 12 for _, text in formatted)
        assert sum(len(text.split()) for _, text in formatted) <= 23
        assert sum(len(text.split()) for text in mandatory) <= 11
        assert sum(len(text.split()) for text in mandatory) + 12 <= 23
        assert len(mandatory) + 1 <= 3
        if replacement != "\u2013":
            assert len(replacement.format(**values).split()) <= 12
        subject_scenes += "ch\u00f3" in " ".join(mandatory).lower()
    assert rows[0][0][0][0] == "keep"
    assert subject_scenes >= 3


@pytest.mark.parametrize("value", ["[keep]Broken.", "[mystery]Broken.[/mystery]", "Broken.[/keep]", "[part]Broken.[/keep]"])
def test_bad_markers_fail_clearly(value):
    with pytest.raises(ValueError, match="marker"):
        _marked_sentences(value)
