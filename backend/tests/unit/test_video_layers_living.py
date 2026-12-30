"""A painted place that lives: its sky goes by and its far land breathes; its ground stands."""

from __future__ import annotations

import numpy as np
from PIL import Image, ImageDraw

from sketch2life.infrastructure.story_video.layers.core import living
from sketch2life.infrastructure.story_video.layers.core.backdrop import painted_backdrop

SIZE = (640, 360)
GROUND = 0.79


def _garden() -> Image.Image:
    plate = Image.new("RGB", SIZE, (150, 200, 240))
    draw = ImageDraw.Draw(plate)
    for x in range(40, 640, 210):  # clouds
        draw.ellipse((x, 40, x + 90, 80), fill=(250, 250, 252))
    draw.rectangle((0, 190, 640, 360), fill=(110, 190, 100))  # far green up to the ground
    for x in range(60, 640, 150):  # trees standing up into the sky
        draw.ellipse((x, 120, x + 70, 200), fill=(70, 160, 70))
    draw.rectangle((0, 260, 640, 360), fill=(225, 200, 150))  # the path the subject walks
    return plate


def _room() -> Image.Image:
    plate = Image.new("RGB", SIZE, (235, 215, 170))
    ImageDraw.Draw(plate).rectangle((0, 260, 640, 360), fill=(170, 120, 80))
    return plate


def _rows(picture: Image.Image, top: int, bottom: int) -> np.ndarray:
    return np.asarray(picture.convert("RGB"), dtype=np.int16)[top:bottom]


def test_a_place_with_sky_over_land_comes_alive_and_a_room_has_no_depths():
    garden = painted_backdrop(_garden(), GROUND, SIZE, "garden")
    room = painted_backdrop(_room(), GROUND, SIZE, "kitchen")

    assert isinstance(living.alive(garden), living.LivingBackdrop)
    assert living.alive(garden).moves
    assert not living.alive(room).deep  # a room has no sky and far land to take apart


def test_the_sky_goes_by_while_the_ground_stands():
    place = living.alive(painted_backdrop(_garden(), GROUND, SIZE, "garden"))

    early, late = place.at(1.0), place.at(15.0)

    assert np.abs(_rows(early, 20, 100) - _rows(late, 20, 100)).max() > 30
    assert np.array_equal(_rows(early, 300, 360), _rows(late, 300, 360))


def test_the_far_land_shifts_against_the_ground():
    place = living.alive(painted_backdrop(_garden(), GROUND, SIZE, "garden"))

    one, other = place.at(0.0), place.at(living.FAR_PERIOD / 4)

    assert np.abs(_rows(one, 130, 185) - _rows(other, 130, 185)).max() > 30


def test_a_living_place_shows_the_same_picture_at_the_same_moment():
    place = living.alive(painted_backdrop(_garden(), GROUND, SIZE, "garden"), birds=True)

    assert np.array_equal(_rows(place.at(7.3), 0, 360), _rows(place.at(7.3), 0, 360))


def test_far_birds_fly_only_where_they_are_asked_for():
    plain = living.alive(painted_backdrop(_garden(), GROUND, SIZE, "garden"))
    flown = living.alive(painted_backdrop(_garden(), GROUND, SIZE, "garden"), birds=True)

    assert np.abs(_rows(plain.at(3.0), 0, 120) - _rows(flown.at(3.0), 0, 120)).max() > 30


def test_a_place_named_as_never_alive_stays_as_it_is():
    place = sorted(living.NOT_ALIVE)[0]
    still = painted_backdrop(_garden(), GROUND, SIZE, place)

    assert living.alive(still) is still


def _columns_moved(one: Image.Image, other: Image.Image, top: int, bottom: int) -> float:
    return float(np.abs(_rows(one, top, bottom) - _rows(other, top, bottom)).mean())


def test_far_land_goes_less_of_the_camera_way_and_the_ground_none_of_it():
    garden = living.alive(painted_backdrop(_garden(), GROUND, SIZE, "garden"))
    assert isinstance(garden, living.LivingBackdrop) and garden.deep

    middle, aside = garden.at(4.0), garden.at(4.0, 30.0)

    assert _columns_moved(middle, aside, 120, 185) > 1.0  # the trees go with the camera a little
    assert _columns_moved(middle, aside, 300, 360) == 0.0  # the ground is the camera's to move
    shift = (1 - living.DEPTH_FAR) * 30.0
    moved = np.roll(np.asarray(middle.convert("RGB"), dtype=np.int16), round(shift), axis=1)
    trees = slice(125, 180)
    assert np.abs(moved[trees, 80:560] - _rows(aside, 0, 360)[trees, 80:560]).mean() < 6.0


def test_far_land_is_paler_at_its_top_than_the_plate_painted_it():
    plate = _garden()
    garden = living.alive(painted_backdrop(plate, GROUND, SIZE, "garden"))

    crown = np.asarray(garden.at(0.0).convert("RGB"), dtype=np.int16)[125:140, 85:105]
    painted = np.asarray(plate, dtype=np.int16)[125:140, 85:105]

    assert crown.mean() > painted.mean() + 4  # lost a little in the colour of the sky


def test_a_room_and_a_pond_move_in_their_own_way():
    room = living.alive(painted_backdrop(_room(), GROUND, SIZE, "kitchen"))
    assert isinstance(room, living.LivingBackdrop) and room.moves and not room.deep
    assert _columns_moved(room.at(0.0), room.at(6.0), 0, 360) > 0.0


def test_a_row_of_poses_is_read_as_its_pictures_from_left_to_right():
    row = Image.new("RGBA", (400, 60), (0, 0, 0, 0))
    draw = ImageDraw.Draw(row)
    for i, x in enumerate((10, 110, 210, 310)):
        draw.ellipse((x, 10, x + 60 + 5 * i, 50), fill=(120, 90, 60, 255))

    poses = living.cells(row)

    assert [pose.width for pose in poses] == [61, 66, 71, 76]


def test_what_stands_in_front_keeps_below_the_feet_and_is_left_out_without_room():
    frame = Image.new("RGB", (640, 360), (200, 220, 240))
    bush = Image.new("RGBA", (200, 90), (60, 150, 60, 255))

    low = living.fronted(frame, bush, 0.0, 0.0, room=30)
    changed = np.abs(_rows(low, 0, 360) - _rows(frame, 0, 360)).sum(axis=(1, 2))

    assert changed[:326].sum() == 0 and changed[340:].sum() > 0  # only the rows below the feet
    assert living.fronted(frame, bush, 0.0, 0.0, room=6) is frame


def test_in_a_place_of_layers_a_near_thing_goes_by_faster_than_a_far_one():
    far = Image.new("RGB", (400, 200), (120, 170, 230))
    ground = Image.new("RGB", (400, 60), (230, 200, 130))
    red = Image.new("RGBA", (40, 80), (220, 30, 30, 255))
    blue = Image.new("RGBA", (40, 80), (30, 30, 220, 255))
    place = living.LayeredPlace(
        (640, 360), 300.0, far, ground, None, [(red, 0.5, 0.2, 0.3), (blue, 0.8, 0.2, 0.9)], 3.0,
    )

    def left_of(picture: Image.Image, channel: int) -> int:
        rgb = np.asarray(picture.convert("RGB")).astype(int)
        other = 2 - channel
        marked = (rgb[..., channel] > 180) & (rgb[..., other] < 80)
        return int(np.flatnonzero(marked.any(axis=0))[0])

    before, after = place.at(0.0, 0.0), place.at(100.0, 0.0)

    far_way = left_of(after, 0) - left_of(before, 0)  # they go back, to the right
    near_way = left_of(after, 2) - left_of(before, 2)
    assert 20 <= far_way < near_way <= 100


def test_a_pale_plate_has_its_colours_deepened_and_a_full_one_is_left_alone():
    pale = Image.new("RGB", (160, 90), (170, 215, 150))
    full = Image.new("RGB", (160, 90), (60, 200, 60))

    assert living.graded(full) is full
    deeper = np.asarray(living.graded(pale).convert("HSV"))[..., 1].mean()
    assert deeper > np.asarray(pale.convert("HSV"))[..., 1].mean() + 5


def test_a_slow_layer_glides_between_pixels_and_does_not_step():
    far = Image.linear_gradient("L").rotate(90, expand=True).resize((400, 200)).convert("RGB")
    ground = Image.new("RGB", (400, 60), (230, 200, 130))
    post = Image.new("RGBA", (40, 80), (220, 30, 30, 255))
    place = living.LayeredPlace((640, 360), 300.0, far, ground, None, [(post, 0.5, 0.2, 0.9)], 3.0)

    sky = [np.asarray(place.at(step * 2.0, 0.0).convert("L"))[20].astype(int) for step in range(4)]

    changes = [int(np.abs(b - a).sum()) for a, b in zip(sky, sky[1:], strict=False)]
    assert all(change > 0 for change in changes)  # a quarter of a pixel a frame is still seen


def _marked_place() -> living.LayeredPlace:
    far = Image.new("RGB", (400, 200), (120, 170, 230))
    ground = Image.new("RGB", (400, 60), (230, 200, 130))
    ImageDraw.Draw(ground).rectangle((190, 30, 210, 50), fill=(20, 20, 20))
    red = Image.new("RGBA", (40, 80), (220, 30, 30, 255))
    blue = Image.new("RGBA", (40, 80), (30, 30, 220, 255))
    return living.LayeredPlace(
        (640, 360), 300.0, far, ground, None, [(red, 0.5, 0.2, 0.3), (blue, 0.8, 0.2, 0.9)], 3.0,
    )


def test_under_a_camera_a_standing_place_keeps_its_ground_and_takes_the_far_things_along():
    place = _marked_place()

    def left_of(picture: Image.Image, channel: int) -> int:
        rgb = np.asarray(picture.convert("RGB")).astype(int)
        marked = (rgb[..., channel] > 180) & (rgb[..., 2 - channel] < 80)
        return int(np.flatnonzero(marked.any(axis=0))[0])

    def dark_of(picture: Image.Image) -> int:
        return int(np.flatnonzero((np.asarray(picture.convert("L")) < 60).any(axis=0))[0])

    still, looked = place.seen(0.0, 0.0), place.seen(100.0, 0.0)

    assert np.array_equal(np.asarray(still), np.asarray(place.at(0.0, 0.0)))
    assert dark_of(looked) == dark_of(still)  # the ground lies where it lay
    far_way = left_of(looked, 0) - left_of(still, 0)  # with the camera, to the right
    near_way = left_of(looked, 2) - left_of(still, 2)
    assert 0 < near_way < far_way <= 100  # what is farther stays longer in the view


def test_a_place_kept_in_layers_for_one_who_stays_is_shown_in_them(monkeypatch):
    place = _marked_place()
    plate = Image.new("RGBA", (640, 360), (200, 200, 200, 255))
    backdrop = painted_backdrop(plate, 300 / 360, (640, 360), "barnyard")
    monkeypatch.setattr(living, "layered", lambda name, size, feet: place)
    monkeypatch.setattr(
        living.PictureLibrary, "layouts", lambda self: {"standing": ["barnyard"]},
    )

    laid = living.standing(backdrop, birds=False)
    elsewhere = living.standing(painted_backdrop(plate, 300 / 360, (640, 360), "street"))

    assert isinstance(laid, living.LaidBackdrop) and laid.moves and laid.deep
    assert elsewhere.place == "street" and not isinstance(elsewhere, living.LaidBackdrop)
    assert living.alive(laid) is laid  # it is not taken apart again as one painted picture
    assert laid.at(1.0).size == (640, 360)
    assert laid.front is not None  # the ground over the soles is the layers' own ground
    assert laid.front.getpixel((320, 300))[:3] == laid.at(0.0).getpixel((320, 300))
    assert laid.at(1.0, 60.0).tobytes() != laid.at(1.0).tobytes()
    assert laid.at(1.0, 60.0).tobytes() == laid.at(1.0, 60.0).tobytes()


def test_the_library_lays_out_every_place_it_names_with_art_it_holds():
    library = living.PictureLibrary()
    noted = library.layouts()

    assert set(noted["places"].values()) <= set(noted["layouts"])
    assert set(noted["standing"]) <= set(noted["places"])
    for layout in noted["layouts"].values():
        assert library.layer("layer.far", layout["far"]) is not None
        assert library.layer("layer.ground", layout["ground"]) is not None
        assert library.layer("layer.near", layout["near"]) is not None
        for code, _at, _tall, _depth in layout["things"]:
            assert library.layer("mid", code) is not None, code
