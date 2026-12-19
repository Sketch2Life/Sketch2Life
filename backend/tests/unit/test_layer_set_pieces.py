"""A home stands on the ground at one place and size, food is served under the beak and every
peck takes a bite, and the way home goes up the ramp and in at the door. Which things are homes
or food, and where a home's door is, comes from their codes and pictures, not one animal."""

from __future__ import annotations

import pytest
from PIL import Image, ImageDraw

from sketch2life.infrastructure.story_video.layers.core.picture_library import PictureLibrary
from sketch2life.infrastructure.story_video.layers.scene.set_pieces import (
    HELPING_FOOT,
    HOME_FOOT,
    HOME_TALL,
    HOME_WIDEST,
    Doorway,
    WayIn,
    eaten_down,
    gone_home,
    ground_contacts,
    helping,
    home_crouch,
    home_placed,
    home_walk,
    kind_of,
    left_at,
    shares_left,
    way_in_from,
    way_in_seen,
)

pytestmark = pytest.mark.real_library

SIZE = (960, 540)
GROUND = 0.79
WAY_IN = WayIn(door=(0.3, 0.4, 0.45, 0.65), ramp=((0.37, 0.65), (0.18, 0.93)))


def _block(size: tuple[int, int]) -> Image.Image:
    return Image.new("RGBA", size, (120, 80, 40, 255))


def test_only_the_named_things_are_set_pieces() -> None:
    assert kind_of("chicken_coop") == "home"
    assert kind_of("rice_pile") == "food"
    assert kind_of("flower_bush") is None


def test_any_home_or_food_is_known_by_the_words_of_its_code() -> None:
    assert kind_of("dog_house") == "home"
    assert kind_of("rabbit hutch") == "home"
    assert kind_of("seed_pile") == "food"
    assert kind_of("bone") == "food"
    for other in ("ball", "yarn_ball", "fallen_leaves", "fence", "white_pebble", "puddle"):
        assert kind_of(other) is None


def _painted_home(door: tuple[int, int, int, int], ramp: bool) -> Image.Image:
    """A crayon-like home: a light wall with dark outlines, a dark filled door and, maybe, a
    plank running down from its sill."""

    from PIL import ImageDraw

    picture = Image.new("RGBA", (400, 400))
    draw = ImageDraw.Draw(picture)
    draw.rectangle((40, 60, 360, 300), fill=(170, 110, 70, 255), outline=(20, 20, 20, 255), width=5)
    for x in (60, 340):
        draw.rectangle((x - 8, 300, x + 8, 390), fill=(110, 70, 40, 255))
    draw.rectangle(door, fill=(35, 25, 20, 255))
    if ramp:
        sill = ((door[0] + door[2]) // 2, door[3])
        draw.line((sill, (sill[0] + 110, 392)), fill=(140, 95, 55, 255), width=26)
    return picture


@pytest.mark.parametrize("ramp", [True, False])
def test_a_painted_home_shows_its_own_door_and_way_up(ramp: bool) -> None:
    door = (210, 150, 290, 290)
    seen = way_in_seen(_painted_home(door, ramp))

    assert seen is not None
    x0, y0, x1, y1 = (value * 400 for value in seen.door)
    assert abs(x0 - 210) < 12 and abs(x1 - 290) < 12 and abs(y0 - 150) < 12 and abs(y1 - 290) < 12
    (top_x, top_y), (foot_x, foot_y) = ((x * 400, y * 400) for x, y in seen.ramp)
    assert abs(top_x - 250) < 10 and abs(top_y - 290) < 10
    assert foot_y > 360  # down on the ground
    if ramp:
        assert foot_x > 300  # where the plank ends


def test_a_picture_without_an_opening_has_no_door() -> None:
    assert way_in_seen(Image.new("RGBA", (200, 200), (200, 150, 100, 255))) is None


def test_the_library_coop_door_is_found_where_its_note_says() -> None:
    picture = PictureLibrary(subject="chicken").prop("chicken_coop")
    noted = PictureLibrary(subject="chicken").way_in("chicken_coop")
    assert picture is not None and noted is not None
    seen = way_in_seen(picture)

    assert seen is not None
    assert all(abs(a - b) < 0.04 for a, b in zip(seen.door, noted.door, strict=True))
    assert all(
        abs(a - b) < 0.06 for a, b in zip((*seen.ramp[0], *seen.ramp[1]),
                                         (*noted.ramp[0], *noted.ramp[1]), strict=True)
    )


def test_the_library_says_where_the_coop_door_is() -> None:
    way_in = PictureLibrary(subject="chicken").way_in("chicken_coop")

    assert way_in is not None
    left, top, right, bottom = way_in.door
    assert 0 < left < right < 1 and 0 < top < bottom < 1
    assert way_in.ramp[1][1] > way_in.ramp[0][1]  # the ramp's foot is lower than its top
    assert PictureLibrary(subject="chicken").way_in("rice_pile") is None


def test_a_note_that_is_not_a_way_in_is_ignored() -> None:
    assert way_in_from({"door": [0.1, 0.2]}) is None
    assert way_in_from("door") is None


def test_a_home_is_the_same_size_and_place_whoever_asks() -> None:
    first = home_placed(_block((594, 604)), WAY_IN, SIZE, GROUND, mirrored=True)
    again = home_placed(_block((594, 604)), WAY_IN, SIZE, GROUND, mirrored=True)

    art, corner, doorway = first
    assert (art.size, corner) == (again[0].size, again[1])
    assert art.height == round(SIZE[1] * HOME_TALL)
    assert corner[0] >= 0 and corner[0] + art.width <= SIZE[0]  # whole in the frame
    assert corner[1] >= 0
    # Its foot is on the ground in front of the line the subject walks on, not above it.
    assert corner[1] + art.height == round(SIZE[1] * (GROUND + HOME_FOOT))
    assert doorway is not None and doorway.foot[1] > doorway.top[1]


def test_a_mirrored_home_keeps_its_door_inside_its_picture() -> None:
    art, corner, doorway = home_placed(_block((594, 604)), WAY_IN, SIZE, GROUND, mirrored=True)
    plain = home_placed(_block((594, 604)), WAY_IN, SIZE, GROUND, mirrored=False)[2]

    assert doorway is not None and plain is not None
    assert corner[0] <= doorway.door[0] < doorway.door[2] <= corner[0] + art.width
    assert doorway.door != plain.door


def test_a_helping_lies_under_the_beak_and_clear_of_the_feet() -> None:
    tip, foot = (400.0, 400.0), 470.0  # looking left: the feet are to the right of the beak
    art, corner = helping(_block((540, 270)), tip, foot, SIZE, GROUND, mirrored=True)

    assert corner[0] <= tip[0] <= corner[0] + art.width
    assert corner[0] + art.width <= foot  # never under the feet
    assert corner[1] <= tip[1]  # tall enough for the beak to reach it
    assert corner[1] + art.height == round(SIZE[1] * (GROUND + HELPING_FOOT))
    assert art.width >= 0.08 * SIZE[0]  # large enough to be seen


def test_every_peck_takes_one_small_bite() -> None:
    shares = shares_left(3)
    assert shares[0] == 1.0
    areas = [share * share for share in shares]
    bites = [before - after for before, after in zip(areas, areas[1:], strict=False)]
    assert bites == pytest.approx([bites[0]] * 3)  # the same bite each time
    assert 0.05 < bites[0] < 0.2  # a peck does not empty a heap
    assert shares_left(1)[1] > 0.9

    eaten = ((-1.0, 1.0), (1000.0, 0.5))
    assert left_at(eaten, 500) == 1.0
    assert left_at(eaten, 5000) == 0.5
    assert left_at(((-1.0, 0.0),), 100) == 0.0


def test_what_is_left_of_a_helping_stays_on_the_ground_under_the_beak() -> None:
    picture, corner = _block((100, 50)), (300, 380)
    half = eaten_down(picture, corner, 0.5, mirrored=True)

    assert half is not None
    art, at = half
    assert art.size == (50, 25)
    assert at[1] + art.height == corner[1] + picture.height
    # It shrinks towards its near edge (the subject's side): its right edge for a subject that
    # faces left, so the beak, between that edge and a third of the way in, stays over it.
    assert at[0] + art.width == corner[0] + picture.width
    plain = eaten_down(picture, corner, 0.5)
    assert plain is not None and plain[1][0] == corner[0]
    assert eaten_down(picture, corner, 0.0) is None
    assert eaten_down(picture, corner, 1.0) == (picture, corner)


def test_the_way_home_goes_up_the_ramp_and_in_at_the_door() -> None:
    doorway = Doorway(door=(190.0, 230.0, 250.0, 310.0), top=(222.0, 312.0), foot=(285.0, 410.0))
    layer = Image.new("RGBA", (280, 220), (200, 60, 60, 255))
    anchor, start = (140.0, 220.0), (560.0, 427.0)

    whole = home_walk(start, doorway, layer.size)

    def feet(share: float) -> tuple[float, float, Image.Image, tuple[int, int], float]:
        shown, at, shadow = gone_home(
            layer, anchor, start, doorway, share * whole, layer.size,
        )
        scale = shown.width / layer.width
        return at[0] + anchor[0] * scale, at[1] + anchor[1] * scale, shown, at, shadow

    early = feet(0.1)
    assert early[2].width > 0.85 * layer.width  # still nearly its own size
    assert abs(early[1] - start[1]) <= 6 and early[4] == 1.0  # and on the ground, its shadow

    xs = [feet(share / 20)[0] for share in range(1, 21)]
    assert all(later <= before + 1 for before, later in zip(xs, xs[1:], strict=False))

    high = feet(0.8)
    assert high[1] < start[1] - 20  # it has climbed the ramp
    assert high[2].width < layer.width  # and is smaller near the door
    assert high[4] < 1.0  # its shadow has left the ground

    _x, _y, shown, at, _shadow = feet(1.0)
    box = shown.getchannel("A").getbbox()
    if box is not None:  # whatever still shows is inside the opening, not over the wall
        assert at[0] + box[0] >= doorway.door[0] - 1
        assert at[0] + box[2] <= doorway.door[2] + 1
    solid = shown.getchannel("A").getextrema()[1]
    assert solid in (0, 255)  # it is never faded


def test_up_the_ramp_it_rises_as_its_feet_land() -> None:
    doorway = Doorway(door=(190.0, 230.0, 250.0, 310.0), top=(222.0, 312.0), foot=(285.0, 410.0))
    layer = Image.new("RGBA", (280, 220), (200, 60, 60, 255))
    anchor, start = (140.0, 220.0), (560.0, 427.0)
    whole = home_walk(start, doorway, layer.size)
    landings = [whole * number / 16 for number in range(1, 16)]

    def height(walked: float) -> float:
        shown, at, _shadow = gone_home(
            layer, anchor, start, doorway, walked, layer.size, landings,
        )
        return at[1] + anchor[1] * shown.height / layer.height

    on_ramp = [
        (low, high) for low, high in zip(landings, landings[1:], strict=False)
        if height(low) < doorway.foot[1] - 2 and height(high) > doorway.top[1] + 5
    ]
    assert on_ramp
    for low, high in on_ramp:
        # Around a landing it stands level; between two it goes up.
        assert abs(height(low - 0.3) - height(low + 0.3)) <= 1.5  # pixels, rounded
        assert height(high - 0.5) < height(low + 0.5) - 2


def test_a_home_is_large_enough_for_its_door_to_be_walked_through() -> None:
    assert HOME_TALL >= 0.7 and HOME_WIDEST >= 0.45


def test_at_a_low_door_it_crouches_on_the_upper_ramp_and_goes_in_low() -> None:
    doorway = Doorway(door=(190.0, 230.0, 250.0, 310.0), top=(222.0, 312.0), foot=(285.0, 410.0))
    start, size = (560.0, 427.0), (280, 220)
    whole = home_walk(start, doorway, size, 0.15)

    assert home_crouch(start, doorway, 0.1 * whole, size, 0.15) == 0.0  # standing on the ground
    assert home_crouch(start, doorway, whole, size, 0.15) == 1.0  # low through the door
    shares = [home_crouch(start, doorway, whole * n / 40, size, 0.15) for n in range(41)]
    assert all(later >= before for before, later in zip(shares, shares[1:], strict=False))
    assert home_crouch(start, doorway, whole, size, 0.0) == 0.0  # legs it cannot bend
    tall = Doorway(door=(100.0, 50.0, 400.0, 310.0), top=(222.0, 312.0), foot=(285.0, 410.0))
    assert home_crouch(start, tall, whole, size, 0.15) == 0.0  # a door it walks in upright


def test_crouching_lets_it_go_in_less_shrunk() -> None:
    doorway = Doorway(door=(190.0, 230.0, 250.0, 310.0), top=(222.0, 312.0), foot=(285.0, 410.0))
    layer = Image.new("RGBA", (280, 220), (200, 60, 60, 255))
    anchor, start = (140.0, 220.0), (560.0, 427.0)
    upright = gone_home(layer, anchor, start, doorway, home_walk(start, doorway, layer.size),
                        layer.size)[0]
    low = gone_home(layer, anchor, start, doorway, home_walk(start, doorway, layer.size, 0.15),
                    layer.size, (), 0.15)[0]
    assert low.width > upright.width


def test_each_foot_of_a_thing_touches_the_ground_where_it_ends() -> None:
    picture = Image.new("RGBA", (200, 120), (0, 0, 0, 0))
    draw = ImageDraw.Draw(picture)
    draw.rectangle((10, 10, 190, 60), fill=(120, 80, 50, 255))  # the house
    draw.rectangle((20, 60, 30, 100), fill=(120, 80, 50, 255))  # a far leg, ending higher
    draw.rectangle((90, 60, 100, 112), fill=(120, 80, 50, 255))  # a near leg
    draw.polygon(((140, 60), (150, 60), (190, 119), (180, 119)), fill=(120, 80, 50, 255))  # ramp

    feet = ground_contacts(picture)

    assert [bottom for _left, _right, bottom in feet] == [101, 113, 120]
    left, right, _bottom = feet[2]
    assert left >= 175 and right <= 191  # only the low end of the ramp touches
    assert ground_contacts(Image.new("RGBA", (20, 20))) == []


def test_a_helping_served_on_a_homes_foot_moves_along_the_ground_until_it_is_clear() -> None:
    from types import SimpleNamespace

    from sketch2life.infrastructure.story_video.layers.core.setting import Placed
    from sketch2life.infrastructure.story_video.layers.families.poultry.staging import (
        _clear_of_homes,
    )

    home = Image.new("RGBA", (200, 150), (120, 80, 40, 255))
    setting = SimpleNamespace(things=(Placed("chicken_coop", home, (0, 100)),))
    heap = Image.new("RGBA", (60, 30), (200, 170, 60, 255))

    corner = _clear_of_homes(heap, (180, 230), setting)  # its left part on the home's foot

    assert corner[1] == 230
    assert corner[0] >= 200  # past the home's right side, on the ground
    assert _clear_of_homes(heap, (400, 230), setting) == (400, 230)  # clear already: stays
