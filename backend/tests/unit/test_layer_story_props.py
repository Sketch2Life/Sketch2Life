"""The things around a story's subject follow its words and its place: a job's props, the
fire a firefighter puts out, the patient a doctor sees, rain that stays where it was told of,
and a market stall the train comes to."""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np
from PIL import Image

from sketch2life.infrastructure.story_video.layers.core.setting import Placed
from sketch2life.infrastructure.story_video.layers.core.things import job_prop
from sketch2life.infrastructure.story_video.layers.families.vehicle.tracks import beyond_tracks
from sketch2life.infrastructure.story_video.layers.families.walker import company, journey
from sketch2life.infrastructure.story_video.layers.scene import ride_sound
from sketch2life.infrastructure.story_video.layers.scene.engine import rains_now, without_own_hose


def _solid_share(picture: Image.Image) -> float:
    return float((np.asarray(picture.getchannel("A")) > 128).mean())


def test_a_cook_in_the_kitchen_has_a_pot_on_the_stove_and_vegetables() -> None:
    assert journey.job_things("kitchen", "Đầu bếp nấu canh với rau.") == (
        "cooking_pot", "vegetables")


def test_the_market_shows_vegetables_but_never_a_pot() -> None:
    assert journey.job_things("village_market", "Đủ rau rồi! Đầu bếp nấu món ngon.") == (
        "vegetables",)


def test_job_things_are_not_drawn_twice_when_the_setting_has_them() -> None:
    assert journey.job_things("kitchen", "Đầu bếp mang rau về.", ("vegetables",)) == ()


def test_a_word_that_only_contains_rau_does_not_bring_vegetables() -> None:
    assert journey.job_things("kitchen", "Cô giáo đi qua cầu rào.") == ()


def test_a_class_always_has_pupils() -> None:
    assert journey.job_things("classroom", "Cô giáo đi tới lớp.") == ("pupils",)


def test_a_doctor_at_the_hospital_has_a_patient_but_not_on_the_street() -> None:
    assert journey.has_patient("hospital_room", "Bác sĩ khám bệnh giúp mọi người.")
    assert not journey.has_patient("street", "Bác sĩ khám bệnh giúp mọi người.")
    assert not journey.has_patient("hospital_room", "Bác sĩ vẫy chào.")


def test_the_fire_burns_until_the_spraying_words_then_dies_down() -> None:
    spans = [("Tới nơi rồi!", 0.0, 0.3), ("Chú phun nước thật mạnh.", 0.3, 0.6)]
    assert journey.fire_left(0.2, spans) == 1.0
    assert 0.0 < journey.fire_left(0.5, spans) < 1.0
    assert journey.fire_left(0.95, spans) == 0.0


def test_no_spraying_words_leave_the_fire_whole() -> None:
    assert journey.fire_left(0.9, [("Chú đi về trạm.", 0.0, 1.0)]) == 1.0


def test_the_fire_lies_where_the_water_from_the_nozzle_comes_down() -> None:
    nozzle, ground = (700, 450), 606.0
    landing = journey.water_lands_x(nozzle, ground)
    # the water falls ahead of a person facing left, about one reach away
    assert nozzle[0] - journey._SPRAY_REACH - 1 <= landing < nozzle[0] - 200
    # held lower, the water meets the ground sooner, nearer the nozzle
    assert journey.water_lands_x((700, 560), ground) > landing


def test_a_puddle_is_not_drawn_where_a_fire_is_put_out() -> None:
    assert not journey.shows_prop("garden", "puddle", fire=True)
    assert journey.shows_prop("garden", "puddle", fire=False)


def test_the_hose_of_the_place_is_not_drawn_where_the_person_holds_the_hose() -> None:
    assert not journey.shows_prop("street_smoke", "hose_water", fire=True)
    assert journey.shows_prop("street_smoke", "hose_water", fire=False)


def test_the_walker_does_not_draw_what_its_plate_or_its_effects_show() -> None:
    assert not journey.shows_prop("village_market", "market_stall")
    assert not journey.shows_prop("street", "raindrops")
    assert not journey.shows_prop("garden", "ball")  # it rolls in by the words
    assert journey.shows_prop("garden", "flower_bush")
    assert journey.shows_prop("garden_path", "flower")


def test_the_job_props_are_drawn_crayon_things_of_their_own_height() -> None:
    for name in ("fire", "cooking_pot"):
        art = job_prop(name, 160)
        assert art.mode == "RGBA"
        assert art.height == 160
        assert 0.15 < _solid_share(art) < 0.9


def test_rain_told_of_starts_and_clear_words_stop_it() -> None:
    assert rains_now("trời đổ mưa to.", "meadow", raining=False, rained_at=None)
    assert not rains_now("trời quang rồi!", "meadow", raining=True, rained_at="meadow")


def test_rain_goes_on_in_its_own_place_but_not_at_the_next_one() -> None:
    assert rains_now("đầu tàu chạy xình xịch.", "meadow", raining=True, rained_at="meadow")
    assert not rains_now("chợ kia rồi!", "village_market", raining=True, rained_at="meadow")


def test_rain_lays_no_steady_noise_under_the_voice() -> None:
    assert not any(ride_sound._air("rain", 2_000, 0))


def test_a_market_stall_beyond_the_rails_is_large_whole_and_grounded() -> None:
    stall = Image.new("RGBA", (600, 520), (0, 0, 0, 0))
    stall.paste((200, 80, 60, 255), (40, 40, 560, 500))
    size = (1280, 720)
    placed = beyond_tracks(Placed("market_stall", stall, (1150, 300)), size, 0.84)
    assert placed.picture.height >= 0.33 * size[1]
    assert 0 <= placed.corner[0] <= size[0] - placed.picture.width  # never cut by an edge
    other = beyond_tracks(Placed("tree", stall, (400, 300)), size, 0.84)
    assert other.picture.height < placed.picture.height


def test_the_spray_words_are_what_lights_the_fire() -> None:
    assert company.SPRAY.search("Chú phun nước thật mạnh để giúp mọi người.")


def test_a_library_companion_gets_crayon_grain_but_keeps_its_outline() -> None:
    flat = Image.new("RGBA", (120, 200), (0, 0, 0, 0))
    flat.paste((200, 60, 60, 255), (20, 20, 100, 180))
    rough = company.crayoned(flat, "company/test")
    before, after = np.asarray(flat).astype(int), np.asarray(rough).astype(int)
    assert (before[..., 3] == after[..., 3]).all()  # the same silhouette
    inside = before[..., 3] > 0
    assert after[inside][:, :3].std(axis=0).max() > 2  # no longer one flat colour
    assert company.crayoned(flat, "company/test").tobytes() == rough.tobytes()  # steady


def test_a_person_keeps_one_size_from_street_to_park() -> None:
    low, high = journey._PERSON_SHARE
    assert 0.45 <= low < high <= 0.65


def test_an_animal_on_the_country_way_stays_taller_than_the_ducks() -> None:
    assert journey._ANIMAL_ON_WAY * journey.H > 1.8 * journey._MOTHER_DUCK


def test_the_ducks_set_off_while_their_crossing_is_told() -> None:
    assert journey._DUCKS_GO <= 0.2


def test_the_pond_and_forest_in_the_words_beat_the_writers_meadow() -> None:
    said = {
        1: "Bông bước từng bước vào bãi cỏ xanh.",
        2: "Trời nóng quá, Bông lững thững đi đến bên hồ nước.",
        3: "Đàn vịt nhỏ đi ngang lối đi trong vườn.",
        4: "Bông đứng bên bờ ao. Voi hút nước bằng vòi.",
        5: "Voi sống trong rừng có nhiều lá, cỏ. Chiều xuống, Bông vẫy tai.",
    }
    where = {1: "meadow", 2: "meadow", 3: "garden_path", 4: "meadow", 5: "meadow"}
    known = {"meadow", "garden_path", "pond", "forest", "street"}
    assert journey.told_places(said, where, 5, known) == [
        "meadow", "pond", "garden_path", "pond", "forest"]


def test_the_writers_market_still_wins_over_a_word_guess() -> None:
    places = journey.told_places({1: "Chú mua rau ở chợ, trời nóng quá."}, {1: "market"}, 1,
                                 {"village_market", "pond"})
    assert places == ["village_market"]


def test_evening_waits_for_its_own_sentence() -> None:
    said = "Voi sống trong rừng có nhiều lá, cỏ. Chiều xuống, Bông vẫy tai chào."
    heard = [("Voi sống trong rừng có nhiều lá, cỏ.", 0.0, 0.5),
             ("Chiều xuống, Bông vẫy tai chào.", 0.5, 1.0)]
    assert journey.dusk_at(said, heard, 0.45) == 0.0
    assert journey.dusk_at(said, heard, 1.0) == 1.0
    assert 0.0 < journey.dusk_at(said, heard, 0.7) < 1.0


def test_a_person_that_sprays_leaves_the_scene_no_hose_of_its_own() -> None:
    things = [SimpleNamespace(name="small_fire"), SimpleNamespace(name="hose_water")]
    said = ["Chú phun nước thật mạnh để dập lửa."]
    assert [t.name for t in without_own_hose(things, "person", said)] == ["small_fire"]
    assert len(without_own_hose(things, "person", ["Chú chạy ra ngay."])) == 2
    assert len(without_own_hose(things, "legs", said)) == 2


def test_a_trunks_water_goes_over_the_head_and_ends_on_the_back() -> None:
    picture = Image.new("RGBA", (journey.W, journey.H), (0, 0, 0, 0))
    tip, back = (200, 250), (760, 270)
    for step in range(12):
        company.spray(picture, tip, 1.0, step / 12, onto=back)
    ys, xs = np.nonzero(np.asarray(picture.getchannel("A")))
    assert ys.min() < tip[1] - 60  # it is thrown up, in an arc over the head
    assert ys.max() <= back[1] + 12  # and none of it falls on over the body below the back
    assert xs.min() >= tip[0] - 12 and xs.max() <= back[0] + 60


def test_a_thing_laid_aside_lies_back_from_the_way_the_walker_goes_on_by() -> None:
    assert journey._LAID_BACK > 0.05  # farther from us than the feet: higher in the picture
    assert journey._aside_far(8, 200) == 0  # no room to its side at the picture's edge
