"""2D pictures, review rules and the teacher/admin guide flow (FEAT-113, amendment 3)."""

from __future__ import annotations

import io

import pytest
from PIL import Image

from sketch2life.domain.guide_customization import SCHEMA_VERSION
from sketch2life.domain.guide_review import blocking, review_checks
from sketch2life.infrastructure.svg import guide_authoring as authoring
from sketch2life.infrastructure.svg import guide_customization_store as store
from sketch2life.infrastructure.svg import guide_pack_library as library
from sketch2life.infrastructure.svg.guide_illustration import is_illustration_id, photo_file, places, raw_box, render_illustration

YT = "dQw4w9WgXcQ"


def _doc(**step: object) -> dict:
    return {"schema_version": SCHEMA_VERSION, "subject_id": "cat", "status": "DRAFT", "uploads": {},
            "steps": [{"step_index": 2, **step}] if step else []}


def _codes(document: dict, missing: int = 0) -> set[str]:
    return {check["code"] for check in review_checks(document, missing)}


# --- the 2D illustration --------------------------------------------------------------------------------------------------


def test_every_subject_has_a_square_picture_with_a_box_per_step() -> None:
    for subject in library.subject_ids_with_pack():
        data = render_illustration(subject)
        with Image.open(io.BytesIO(data)) as image:
            assert image.format == "JPEG" and image.width == image.height >= 512, subject
        # the picture made for the subject comes with where each step's part lies in it
        assert photo_file(subject) is not None, subject
        assert all(places(subject, index) for index in range(library.step_count(subject))), subject


def test_illustration_ids_and_places() -> None:
    assert is_illustration_id("ill_cat") and not is_illustration_id("ill_nothing") and not is_illustration_id("up_a1")
    assert render_illustration("nothing") == b""
    for subject in library.subject_ids_with_pack():
        for index in range(library.step_count(subject)):
            assert 1 <= len(places(subject, index)) <= 4, (subject, index)
            for x, y, w, h in places(subject, index):
                assert 0 <= x and 0 <= y and w >= 0.04 and h >= 0.04 and x + w <= 1.0001 and y + h <= 1.0001, (subject, index)
            assert raw_box(subject, index) is not None


# --- the review rules -----------------------------------------------------------------------------------------------------


def test_a_guide_without_changes_cannot_be_sent() -> None:
    assert "REVIEW_NO_CHANGES" in _codes(_doc())
    assert blocking(review_checks(_doc()))


@pytest.mark.parametrize("text", ["Xem www.abc.com nhé.", "Vào https://x.vn đi.", "Gọi 0912345678 nhé.", "Thư abc@mail.com."])
def test_links_and_contact_details_in_text_block_the_guide(text: str) -> None:
    assert "REVIEW_CONTACT_IN_TEXT" in _codes(_doc(texts={"core_vi": text}))


def test_warnings_do_not_block_but_are_shown() -> None:
    doc = _doc(texts={"core_vi": "Con thỏ rất to và có bộ lông mềm mại và dài hơn nhiều so với những con khác trong nhà.",
                      "more_vi": "Thỏ sợ ma quỷ.", "challenge_vi": "Con thấy gì"})
    checks = review_checks(doc)
    assert {"REVIEW_SENTENCE_LONG", "REVIEW_FRIGHTENING_WORD", "REVIEW_CHALLENGE_NOT_QUESTION"} <= {c["code"] for c in checks}
    assert not blocking(checks)


def test_a_mark_without_a_note_and_a_missing_voice_are_noted() -> None:
    photo = {"photo_id": "ill_cat", "marks": [
        {"label": "Tai", "note": "Tai dài.", "x": 0.1, "y": 0.1, "w": 0.2, "h": 0.2},
        {"label": "Mắt", "note": "", "x": 0.5, "y": 0.1, "w": 0.2, "h": 0.2}]}
    codes = _codes(_doc(photo=photo), missing=2)
    assert {"REVIEW_MARK_WITHOUT_NOTE", "REVIEW_VOICE_MISSING"} <= codes
    assert not blocking(review_checks(_doc(photo=photo), 2))


def test_a_clean_guide_has_no_blocking_check() -> None:
    doc = _doc(texts={"core_vi": "Tai thỏ dài. Tai nghe rất tốt.", "challenge_vi": "Con thấy tai dài không?"})
    assert not blocking(review_checks(doc))


# --- teacher guides, save as, review ----------------------------------------------------------------------------------------


@pytest.fixture()
def shop(tmp_path, monkeypatch):
    monkeypatch.setenv(store.CUSTOM_DIRECTORY_ENV, str(tmp_path))
    return tmp_path


def _edited(subject: str = "cat") -> dict:
    return {**_doc(texts={"core_vi": "Tai thỏ dài. Tai nghe rất tốt."}), "subject_id": subject}


def test_a_blank_guide_starts_empty_and_belongs_to_its_teacher(shop) -> None:
    guide = authoring.new_guide("t1", "cat", "  Thỏ   của cô  Lan ", from_system=False)
    assert guide["name"] == "Thỏ của cô Lan" and guide["status"] == "DRAFT" and guide["steps"] == []
    assert guide["based_on"] == "blank" and guide["guide_id"].startswith("g_")
    assert authoring.get_guide(guide["guide_id"], "t1", False)["owner"] == "t1"
    with pytest.raises(authoring.AuthoringError) as other:
        authoring.get_guide(guide["guide_id"], "t2", False)
    assert other.value.status == 404  # someone else's guide looks like no guide
    assert authoring.get_guide(guide["guide_id"], "admin", True)["owner"] == "t1"
    with pytest.raises(authoring.AuthoringError):
        authoring.new_guide("t1", "cat", "   ", False)


def test_save_as_copies_what_parents_see_and_the_copy_is_independent(shop) -> None:
    store.save("cat", "draft", _edited())
    store.publish("cat")
    guide = authoring.new_guide("t1", "cat", "Bản của tôi", from_system=True)
    assert guide["based_on"] == "system" and guide["steps"] == _edited()["steps"]
    changed = authoring.update_guide(guide, {"uploads": {}, "steps": []}, None, is_admin=False)
    assert changed["steps"] == []
    assert store.published("cat")["steps"] == _edited()["steps"]  # the system guide did not move


def test_send_review_reject_edit_and_resend(shop) -> None:
    guide = authoring.new_guide("t1", "cat", "Thỏ", False)
    guide = authoring.update_guide(guide, _edited(), None, False)
    sent = authoring.submit(guide)
    assert sent["status"] == "IN_REVIEW" and sent["review"]["submitted_at"]
    with pytest.raises(authoring.AuthoringError) as locked:  # no edits or deletes while it is being reviewed
        authoring.update_guide(sent, _edited(), None, False)
    assert locked.value.status == 409
    with pytest.raises(authoring.AuthoringError):
        authoring.remove_guide(sent, False)
    with pytest.raises(authoring.AuthoringError, match="REASON"):
        authoring.reject(sent, "admin", "  ")
    rejected = authoring.reject(sent, "admin", "Câu thứ hai hơi dài.")
    assert rejected["status"] == "REJECTED" and rejected["review"]["reason"] == "Câu thứ hai hơi dài."
    again = authoring.update_guide(rejected, _edited(), None, False)
    assert again["status"] == "DRAFT"  # working on it again
    assert authoring.submit(again)["status"] == "IN_REVIEW"


def test_approval_publishes_the_guide_as_the_system_guide(shop) -> None:
    assert store.published("cat") is None
    guide = authoring.update_guide(authoring.new_guide("t1", "cat", "Thỏ", False), _edited(), None, False)
    approved = authoring.approve(authoring.submit(guide), "admin")
    assert approved["status"] == "APPROVED" and approved["review"]["decided_by"] == "admin"
    live = store.published("cat")
    assert live["steps"] == _edited()["steps"] and live["approved_from"] == guide["guide_id"]
    assert library.build_learning("cat", live)["steps"][1]["knowledge"]["core_vi"] == "Tai thỏ dài. Tai nghe rất tốt."
    with pytest.raises(authoring.AuthoringError):  # only a guide in review can be decided
        authoring.approve(approved, "admin")


def test_listing_and_deleting_guides(shop) -> None:
    first = authoring.new_guide("t1", "cat", "A", False)
    authoring.new_guide("t2", "cat", "B", False)
    assert {g["name"] for g in store.list_guides()} == {"A", "B"}
    authoring.remove_guide(first, False)
    assert [g["name"] for g in store.list_guides()] == ["B"]
    with pytest.raises(store.CustomStoreError):
        store.load_guide("../x")


def test_an_upload_records_its_uploader_and_needs_no_credit(shop) -> None:
    buffer = io.BytesIO()
    Image.new("RGB", (400, 200), "green").save(buffer, "PNG")
    assert store.save_photo("up_x1", buffer.getvalue(), uploader="t1") == (400, 200)
    assert (shop / "photos" / "up_x1.owner").read_text(encoding="utf-8") == "t1"
    doc = {**_doc(photo={"photo_id": "up_x1", "marks": []}), "uploads": {"up_x1": {"origin": "teacher", "aspect": 2.0}}}
    step = library.build_learning("cat", doc)["steps"][1]["photo"]
    assert step["origin"] == "teacher" and step["photo_id"] == "up_x1" and not step["author"] and not step["source_url"]
