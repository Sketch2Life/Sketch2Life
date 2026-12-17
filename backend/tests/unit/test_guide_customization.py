"""Teacher customisation of the drawing guides (FEAT-113, amendment 2)."""

from __future__ import annotations

import io

import pytest
from PIL import Image

from sketch2life.domain.guide_customization import (
    SCHEMA_VERSION,
    check_customization,
    embed_url,
    parse_video_link,
)
from sketch2life.infrastructure.svg import guide_customization_store as store
from sketch2life.infrastructure.svg import guide_pack_library as library

YT = "dQw4w9WgXcQ"


def _doc(**step: object) -> dict:
    return {
        "schema_version": SCHEMA_VERSION, "subject_id": "cat", "status": "DRAFT", "uploads": {},
        "steps": [{"step_index": 2, **step}],
    }


def _check(doc: dict) -> list[str]:
    return check_customization(doc, library.step_count("cat"), library.builtin_photo_ids())


@pytest.mark.parametrize(
    "url",
    [
        f"https://www.youtube.com/watch?v={YT}",
        f"https://youtu.be/{YT}?t=4",
        f"https://www.youtube.com/embed/{YT}",
        f"https://m.youtube.com/shorts/{YT}",
    ],
)
def test_youtube_links_become_one_id(url: str) -> None:
    assert parse_video_link(url) == ("youtube", YT)


def test_vimeo_link_and_refusals() -> None:
    assert parse_video_link("https://vimeo.com/123456789") == ("vimeo", "123456789")
    assert parse_video_link("https://player.vimeo.com/video/123456789") == ("vimeo", "123456789")
    for bad in (
        f"http://youtu.be/{YT}",  # not https
        "https://evil.example/watch?v=" + YT,
        "https://www.youtube.com.evil.example/watch?v=" + YT,
        "https://www.youtube.com/watch?v=short",
        "javascript:alert(1)",
        "",
    ):
        assert parse_video_link(bad) is None


def test_embed_url_is_private_and_without_related_videos() -> None:
    url = embed_url("youtube", YT, 5, 15)
    assert url.startswith("https://www.youtube-nocookie.com/embed/") and "rel=0" in url and "end=15" in url


def test_a_good_customisation_has_no_problems() -> None:
    photo = library.build_learning("cat")["steps"][1]["photo"]["photo_id"]
    doc = _doc(
        texts={"core_vi": "Tai thỏ dài. Tai nghe rất tốt."},
        photo={"photo_id": photo, "focus": {"x": 0.1, "y": 0.1, "w": 0.5, "h": 0.5},
               "marks": [{"label": "Tai", "note": "Tai nghe rất tốt.", "x": 0.1, "y": 0.1, "w": 0.2, "h": 0.3}]},
        videos=[{"url": f"https://youtu.be/{YT}", "label_vi": "Thỏ ăn", "start": 5, "end": 15}],
    )
    assert _check(doc) == []


@pytest.mark.parametrize(
    ("step", "code"),
    [
        ({"videos": [{"url": "https://evil.example/x", "label_vi": "a", "start": 0, "end": 5}]}, "CUSTOM_VIDEO_LINK"),
        ({"videos": [{"url": f"https://youtu.be/{YT}", "label_vi": "a", "start": 0, "end": 40}]}, "CUSTOM_VIDEO_RANGE"),
        ({"texts": {"callout_vi": "x" * 61}}, "CUSTOM_TEXT_LENGTH"),
        ({"texts": {"core_vi": "Một. Hai. Ba. Bốn."}}, "CUSTOM_TEXT_CLAUSE"),
        ({"photo": {"photo_id": "nope", "marks": []}}, "CUSTOM_PHOTO_UNKNOWN"),
    ],
)
def test_each_rule_is_enforced(step: dict, code: str) -> None:
    assert any(item.startswith(code) for item in _check(_doc(**step)))


def test_marks_must_stay_inside_the_photo_and_not_be_tiny() -> None:
    photo = library.build_learning("cat")["steps"][1]["photo"]["photo_id"]
    outside = {"label": "a", "note": "", "x": 0.8, "y": 0.1, "w": 0.4, "h": 0.2}
    tiny = {"label": "b", "note": "", "x": 0.1, "y": 0.1, "w": 0.01, "h": 0.2}
    codes = _check(_doc(photo={"photo_id": photo, "marks": [outside, tiny]}))
    assert "CUSTOM_BOX_OUT_OF_PHOTO:steps[2].marks[1]" in codes
    assert "CUSTOM_BOX_TOO_SMALL:steps[2].marks[2]" in codes


def test_an_upload_needs_no_credit_but_cannot_shadow_an_illustration() -> None:
    doc = _doc()
    doc["uploads"] = {"up_a1": {"origin": "teacher", "aspect": 1.5}, "ill_cat": {"origin": "teacher"}, "up_b2": "x"}
    codes = _check(doc)
    assert not [c for c in codes if "up_a1" in c]
    assert "CUSTOM_UPLOAD_ID:uploads.ill_cat" in codes
    assert "CUSTOM_UPLOAD_INVALID:uploads.up_b2" in codes


def test_customisation_layers_over_the_builtin_step_without_changing_it() -> None:
    before = library.build_learning("cat")
    photo = before["steps"][1]["photo"]["photo_id"]
    doc = _doc(
        texts={"core_vi": "Tai thỏ dài. Tai nghe rất tốt.", "callout_vi": "Tai thỏ"},
        photo={"photo_id": photo, "focus": {"x": 0.1, "y": 0.1, "w": 0.5, "h": 0.5},
               "marks": [{"label": "Tai trái", "note": "Tai trái nghe tiếng động.", "x": 0.1, "y": 0.1, "w": 0.2, "h": 0.3},
                         {"label": "Tai phải", "note": "Tai phải nghe tiếng gió.", "x": 0.5, "y": 0.1, "w": 0.2, "h": 0.3}]},
        videos=[{"url": f"https://youtu.be/{YT}", "label_vi": "Thỏ ăn", "start": 5, "end": 15}],
    )
    step = library.build_learning("cat", doc)["steps"][1]
    assert step["callout_vi"] == "Tai thỏ"
    assert step["voice"]["core"]["clauses"] == ["Tai thỏ dài.", "Tai nghe rất tốt."]
    assert [stop["label"] for stop in step["tour"]] == ["Tai trái", "Tai phải"]
    assert step["photo"]["focus"] == {"x": 0.1, "y": 0.1, "w": 0.5, "h": 0.5}
    assert step["embeds"][0]["video_ref"] == YT
    # other steps and the built-in data are untouched
    other = library.build_learning("cat", doc)["steps"][0]
    assert other == before["steps"][0]
    assert library.build_learning("cat") == before


def test_changed_text_means_new_clips_and_unchanged_text_reuses_old_audio() -> None:
    base = {clip["clip_id"] for clip in library.all_clips("cat")}
    same = {clip["clip_id"] for clip in library.all_clips("cat", {"steps": [], "uploads": {}})}
    assert same == base
    doc = _doc(texts={"core_vi": "Tai thỏ dài. Tai nghe rất tốt."})
    assert {c["clip_id"] for c in library.all_clips("cat", doc)} - base


def test_store_round_trip_publish_and_photo(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv(store.CUSTOM_DIRECTORY_ENV, str(tmp_path))
    assert store.published("cat") is None
    doc = _doc()
    store.save("cat", "draft", doc)
    assert store.load("cat", "draft") == doc and store.published("cat") is None
    store.publish("cat")
    assert store.published("cat")["status"] == "PUBLISHED"
    store.unpublish("cat")
    assert store.published("cat") is None

    buffer = io.BytesIO()
    Image.new("RGB", (3000, 1500), "red").save(buffer, "PNG")
    assert store.save_photo("up_abc", buffer.getvalue()) == (1600, 800)
    assert store.photo_path("up_abc").is_file()


def test_store_refuses_bad_ids_and_bad_images(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv(store.CUSTOM_DIRECTORY_ENV, str(tmp_path))
    with pytest.raises(store.CustomStoreError):
        store.load("../etc", "draft")
    with pytest.raises(store.CustomStoreError, match="UNREADABLE"):
        store.save_photo("up_x", b"not an image")
    with pytest.raises(store.CustomStoreError, match="TOO_LARGE"):
        store.save_photo("up_x", b"0" * (store.MAX_UPLOAD_BYTES + 1))
    gif = io.BytesIO()
    Image.new("RGB", (8, 8)).save(gif, "GIF")
    with pytest.raises(store.CustomStoreError, match="FORMAT"):
        store.save_photo("up_x", gif.getvalue())


def test_store_off_means_nothing_published(monkeypatch) -> None:
    monkeypatch.delenv(store.CUSTOM_DIRECTORY_ENV, raising=False)
    assert store.published("cat") is None
