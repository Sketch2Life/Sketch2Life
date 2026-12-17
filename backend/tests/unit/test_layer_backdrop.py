"""FEAT-099 P4: the layered world behind the drawing, and a set of reviewed painted pictures."""

from __future__ import annotations

import hashlib
import io
import itertools
import json

import pytest
from PIL import Image, ImageChops, ImageDraw, ImageStat

from sketch2life.domain.layer_places import PLACES, grounded, place_for
from sketch2life.domain.layer_scene import Event, LayerScene
from sketch2life.infrastructure.story_video.layers.core.art import SubjectArt
from sketch2life.infrastructure.story_video.layers.core.backdrop import (
    add_draft,
    approve,
    drawn_backdrop,
    load_reviewed,
    painted_backdrop,
)
from sketch2life.infrastructure.story_video.layers.scene.renderer import LayerRenderer

SIZE = (640, 360)


@pytest.mark.parametrize(
    ("effect", "motion", "family", "place"),
    [
        ("dust", "travel", "legs", "meadow"),
        ("dust", "travel", "wheels", "road"),
        ("bubbles", "float", "swim", "water"),
        ("sparkles", "float", "wings", "garden"),
        ("clouds", "float", None, "sky"),
        ("stars", "float", None, "night"),
        ("sparkles", "hop", None, "room"),
        ("leaves", "sway", None, "garden"),
        ("clouds", "sway", None, "meadow"),
        ("none", "rest", None, "meadow"),
    ],
)
def test_each_subject_has_a_place(effect, motion, family, place) -> None:
    assert place_for(effect, motion, family) == place and place in PLACES


def test_only_what_stands_or_rolls_is_on_the_ground() -> None:
    assert grounded("travel", "legs", "meadow") and grounded("rest", None, "room")
    assert not grounded("float", "wings", "garden")
    assert not grounded("travel", "swim", "water")
    assert not grounded("sway", None, "water")


@pytest.mark.parametrize("place", PLACES)
def test_a_drawn_place_fills_the_frame_and_repeats_itself(place: str) -> None:
    one, again = drawn_backdrop(place, SIZE), drawn_backdrop(place, SIZE)

    first = one.at(0.0)

    assert first.size == SIZE and first.mode == "RGB"
    assert 0.62 <= one.ground_y <= 0.82
    assert first.tobytes() == again.at(0.0).tobytes()


def test_no_two_drawn_places_look_alike() -> None:
    shown = {place: drawn_backdrop(place, SIZE).at(0.0) for place in PLACES}

    for one, other in itertools.combinations(PLACES, 2):
        difference = ImageStat.Stat(ImageChops.difference(shown[one], shown[other])).mean
        assert sum(difference) / 3 > 8, (one, other)


def test_a_pond_has_water_behind_and_a_bank_under_the_feet() -> None:
    picture = drawn_backdrop("pond", SIZE).at(0.0)

    water = picture.getpixel((SIZE[0] // 2, round(0.68 * SIZE[1])))
    bank = picture.getpixel((SIZE[0] // 2, round(0.93 * SIZE[1])))

    assert water[2] > water[0] + 30 and bank[1] > bank[2] + 20


def test_the_far_layers_drift_while_the_ground_holds_still() -> None:
    backdrop = drawn_backdrop("meadow", SIZE)

    early, late = backdrop.at(0.0), backdrop.at(4.0)

    ground = round(backdrop.ground_y * SIZE[1])
    below = (0, ground + 2, SIZE[0], SIZE[1])
    assert ImageChops.difference(early.crop(below), late.crop(below)).getbbox() is None
    assert ImageChops.difference(early, late).getbbox() is not None


def plate() -> Image.Image:
    picture = Image.new("RGB", (1280, 768), (150, 205, 240))
    ImageDraw.Draw(picture).rectangle((0, 570, 1280, 768), fill=(120, 180, 80))
    return picture


def test_a_painted_plate_covers_the_feet_only_at_its_ground_line() -> None:
    backdrop = painted_backdrop(plate(), 0.76, SIZE)

    left, top, right, bottom = backdrop.front.getchannel("A").getbbox()

    ground = 0.76 * SIZE[1]
    assert (left, right) == (0, SIZE[0])
    assert ground - 4 <= top <= ground and ground < bottom <= ground + 12
    assert backdrop.at(3.0).tobytes() == backdrop.at(0.0).tobytes()


def entry(directory, name: str, status: str = "APPROVED", **change) -> dict:
    out = io.BytesIO()
    plate().save(out, "PNG")
    (directory / f"{name}.png").write_bytes(out.getvalue())
    value = {
        "id": name, "place": "meadow", "file": f"{name}.png", "status": status, "ground_y": 0.76,
        "sha256": hashlib.sha256(out.getvalue()).hexdigest(),
    }
    return {**value, **change}


def test_only_approved_and_unchanged_pictures_are_used(tmp_path) -> None:
    inside = tmp_path / "set"
    inside.mkdir()
    entries = [
        entry(inside, "good"),
        entry(inside, "draft", status="DRAFT"),
        entry(inside, "changed", sha256="0" * 64),
        entry(inside, "outside", file="../outside.png"),
        entry(inside, "floating", ground_y=0.3),
        entry(inside, "nowhere", place="moon"),
        {"id": "broken"},
    ]
    entry(tmp_path, "outside")
    (inside / "manifest.json").write_text(json.dumps({"pictures": entries}), "utf-8")

    pictures = load_reviewed(inside)

    assert [picture.picture_id for picture in pictures["meadow"]] == ["good"]
    assert set(pictures) == {"meadow"}
    assert load_reviewed(tmp_path / "missing") == {}


def test_painted_pictures_wait_as_drafts_until_each_is_approved_by_name(tmp_path) -> None:
    made, product = tmp_path / "generated", tmp_path / "product"
    out = io.BytesIO()
    plate().save(out, "PNG")
    for name in ("meadow-1", "meadow-2"):
        add_draft(made, name, "meadow", out.getvalue(), ground_y=0.76,
                  provenance={"model": "m", "seed": 1})

    assert load_reviewed(made) == {} and load_reviewed(product) == {}

    approve(made, product, ["meadow-2"], approved_by="owner", on="2026-11-28")

    assert [picture.picture_id for picture in load_reviewed(product)["meadow"]] == ["meadow-2"]
    kept = json.loads((product / "manifest.json").read_text("utf-8"))["pictures"][0]
    assert kept["approval"] == {"by": "owner", "on": "2026-11-28"}
    assert kept["provenance"] == {"model": "m", "seed": 1}
    with pytest.raises(KeyError):
        approve(made, product, ["unknown"], approved_by="owner", on="2026-11-28")
    # Approving more later keeps the earlier ones.
    approve(made, product, ["meadow-1"], approved_by="owner", on="2026-11-29")
    assert len(load_reviewed(product)["meadow"]) == 2


def block() -> SubjectArt:
    return SubjectArt(Image.new("RGBA", (200, 120), (200, 60, 50, 255)))


def stands(motion: str) -> LayerScene:
    return LayerScene(1_000, motion, "none", ())


def test_the_subject_stands_on_the_ground_line_with_a_shadow() -> None:
    backdrop = drawn_backdrop("meadow", SIZE)
    made = LayerRenderer(block(), backdrop=backdrop, size=SIZE, fps=8)

    frame = next(iter(made.frames(stands("rest"))))

    left, _top, right, bottom = made.report.subject_boxes[0]
    assert abs(bottom - backdrop.ground_y * SIZE[1]) <= 3
    bare = backdrop.at(0.0)
    beside = ((left - 6), bottom + 1)
    under = ImageChops.difference(frame, bare).crop((left - 20, bottom - 2, left, bottom + 6))
    assert under.getbbox() is not None, beside


def test_what_floats_casts_no_shadow() -> None:
    backdrop = drawn_backdrop("sky", SIZE)
    made = LayerRenderer(block(), backdrop=backdrop, size=SIZE, fps=8)

    frame = next(iter(made.frames(stands("float"))))

    left, _top, right, bottom = made.report.subject_boxes[0]
    below = (left - 20, min(bottom + 4, SIZE[1] - 20), right + 20, SIZE[1])
    assert ImageChops.difference(frame, backdrop.at(0.0)).crop(below).getbbox() is None


def test_an_explained_part_still_gets_its_ring_over_the_ground() -> None:
    made = LayerRenderer(block(), backdrop=drawn_backdrop("road", SIZE), size=SIZE, fps=8)
    scene = LayerScene(
        1_000, "rest", "none", (Event("part", 0, 900, "bánh", boxes=((0.0, 0.7, 0.4, 1.0),)),)
    )

    list(made.frames(scene))

    assert made.report.rings > 0 and made.report.label_over_taught == 0
