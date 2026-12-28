from sketch2life.infrastructure.story_video.layers.core.picture_library import PictureLibrary


def test_a_yard_scene_uses_the_chickens_farmyard_picture():
    library = PictureLibrary(subject="chicken")

    assert library.background("yard", "day") is not None
    assert library.background_bytes("yard", "day") == library.background_bytes("farmyard", "day")


def test_a_subject_with_its_own_yard_keeps_it():
    library = PictureLibrary(subject="cat")

    assert library.background_bytes("yard", "day") != PictureLibrary(
        subject="chicken"
    ).background_bytes("yard", "day")
