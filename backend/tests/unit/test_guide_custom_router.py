"""The guide authoring routes with real FastAPI wiring and a fake identity table (FEAT-113, amendments 2 and 3)."""

from __future__ import annotations

import io
from types import SimpleNamespace

import pytest

pytest.importorskip("sqlalchemy")
pytest.importorskip("httpx")
pytest.importorskip("multipart")

from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from PIL import Image  # noqa: E402

from sketch2life.application.ports.identity import VerifiedPrincipal  # noqa: E402
from sketch2life.infrastructure.svg import guide_customization_store as store  # noqa: E402
from sketch2life.interfaces.http.be1_runtime import get_db, get_verified_adult  # noqa: E402
from sketch2life.interfaces.http.routers.guide_custom import router  # noqa: E402
from sketch2life.interfaces.http.routers.parent_guide_audio import router as parent_audio_router  # noqa: E402

ROLES = {"t1": "teacher", "t2": "teacher", "boss": "platform_admin", "boss2": "platform_admin", "t3": "teacher", "t4": "teacher", "m1": "school_manager", "m3": "school_manager", "mum": "parent", "gone": "teacher"}
BASE = "/api/guide-custom/v1"
DOC = {"schema_version": "sketch2life.guide-customization.v1", "uploads": {},
       "steps": [{"step_index": 2, "texts": {"core_vi": "Tai thỏ dài. Tai nghe rất tốt."}}]}


SCHOOLS = {"t1": {"s1"}, "t2": {"s1"}, "t3": {"s2"}, "m1": {"s1"}, "m3": {"s2"}}


class _Db:
    def scalars(self, statement):
        who = statement.compile().params.get("subject_1")
        return SimpleNamespace(all=lambda: list(SCHOOLS.get(who, ())))

    def get(self, _model, subject):
        if subject not in ROLES:
            return None
        return SimpleNamespace(account_role=ROLES[subject], state="inactive" if subject == "gone" else "active", issuer="test")


@pytest.fixture()
def api(tmp_path, monkeypatch):
    monkeypatch.setenv(store.CUSTOM_DIRECTORY_ENV, str(tmp_path))
    app = FastAPI()
    app.include_router(router)
    app.include_router(parent_audio_router)
    holder = {"who": "t1"}
    app.dependency_overrides[get_verified_adult] = lambda: VerifiedPrincipal(
        subject=holder["who"], issuer="test", roles=frozenset(), email_verified=True)
    app.dependency_overrides[get_db] = lambda: _Db()
    client = TestClient(app)
    client.as_ = lambda who: holder.update(who=who)  # type: ignore[attr-defined]
    return client


def _make(api, who="t1", subject="cat", name="Thỏ", **extra):
    api.as_(who)
    response = api.post(f"{BASE}/guides", json={"subject_id": subject, "name": name, **extra})
    assert response.status_code == 200, response.text
    return response.json()["guide"]["guide_id"]


def test_roles_are_enforced_on_every_route(api) -> None:
    for who, code in (("mum", 403), ("gone", 403), ("nobody", 403)):
        api.as_(who)
        assert api.get(f"{BASE}/subjects").status_code == code
        assert api.post(f"{BASE}/guides", json={"subject_id": "cat", "name": "x"}).status_code == code
    api.as_("t1")  # a teacher cannot touch the system guide or decide on a review
    assert api.put(f"{BASE}/subjects/cat/system/draft", json=DOC).status_code == 403
    assert api.post(f"{BASE}/subjects/cat/system/publish").status_code == 403
    gid = _make(api)
    assert api.post(f"{BASE}/guides/{gid}/approve").status_code == 403
    assert api.post(f"{BASE}/guides/{gid}/reject", json={"reason": "x"}).status_code == 403
    assert api.get(f"{BASE}/subjects").json()["subjects"][0]["subject_id"] == "airplane"


def test_a_teacher_makes_edits_and_sends_their_own_guide_and_nobody_else_sees_it(api) -> None:
    gid = _make(api)
    saved = api.put(f"{BASE}/guides/{gid}", json={"name": "Thỏ của cô", "document": DOC})
    assert saved.status_code == 200
    body = saved.json()
    assert body["guide"]["name"] == "Thỏ của cô"
    assert body["preview"]["steps"][1]["knowledge"]["core_vi"] == "Tai thỏ dài. Tai nghe rất tốt."
    assert body["builtin"]["steps"][1]["knowledge"]["core_vi"] != body["preview"]["steps"][1]["knowledge"]["core_vi"]
    assert {c["code"] for c in body["checks"]} == {"REVIEW_VOICE_MISSING"}
    assert [g["guide_id"] for g in api.get(f"{BASE}/guides").json()["guides"]] == [gid]
    api.as_("t2")
    assert api.get(f"{BASE}/guides").json()["guides"] == []
    assert api.get(f"{BASE}/guides/{gid}").status_code == 404
    assert api.put(f"{BASE}/guides/{gid}", json={"document": DOC}).status_code == 404
    assert api.delete(f"{BASE}/guides/{gid}").status_code == 404
    api.as_("boss")
    assert api.get(f"{BASE}/guides/{gid}").status_code == 200
    assert [g["guide_id"] for g in api.get(f"{BASE}/guides?status=DRAFT").json()["guides"]] == [gid]


def test_the_rules_are_applied_when_saving_and_when_sending(api) -> None:
    gid = _make(api)
    bad = {**DOC, "steps": [{"step_index": 2, "videos": [{"url": "https://evil.example/x", "label_vi": "a", "start": 0, "end": 5}]}]}
    refused = api.put(f"{BASE}/guides/{gid}", json={"document": bad})
    assert refused.status_code == 422 and refused.json()["detail"]["code"] == "GUIDE_CUSTOM_INVALID"
    assert api.post(f"{BASE}/guides/{gid}/submit").json()["detail"]["checks"][0]["code"] == "REVIEW_NO_CHANGES"
    link = {**DOC, "steps": [{"step_index": 2, "texts": {"core_vi": "Vào www.abc.com nhé."}}]}
    assert api.put(f"{BASE}/guides/{gid}", json={"document": link}).status_code == 200
    blocked = api.post(f"{BASE}/guides/{gid}/submit")
    assert blocked.status_code == 422 and blocked.json()["detail"]["code"] == "GUIDE_CUSTOM_REVIEW_BLOCKED"
    assert "REVIEW_CONTACT_IN_TEXT" in {c["code"] for c in blocked.json()["detail"]["checks"]}


def test_review_flow_reject_then_resend_then_approve_publishes_to_parents(api) -> None:
    gid = _make(api)
    api.put(f"{BASE}/guides/{gid}", json={"document": DOC})
    assert api.post(f"{BASE}/guides/{gid}/submit").json()["guide"]["status"] == "IN_REVIEW"
    assert api.put(f"{BASE}/guides/{gid}", json={"document": DOC}).status_code == 409  # locked while reviewed
    assert api.delete(f"{BASE}/guides/{gid}").status_code == 409
    api.as_("boss")
    queue = api.get(f"{BASE}/guides?status=IN_REVIEW").json()["guides"]
    assert [g["guide_id"] for g in queue] == [gid]
    assert api.post(f"{BASE}/guides/{gid}/reject", json={"reason": "Câu hơi dài."}).json()["guide"]["status"] == "REJECTED"
    api.as_("t1")
    got = api.get(f"{BASE}/guides/{gid}").json()["guide"]
    assert got["status"] == "REJECTED" and got["review"]["reason"] == "Câu hơi dài."
    assert api.put(f"{BASE}/guides/{gid}", json={"document": DOC}).json()["guide"]["status"] == "DRAFT"
    api.post(f"{BASE}/guides/{gid}/submit")
    api.as_("boss")
    assert api.post(f"{BASE}/guides/{gid}/approve").json()["is_published"] is True
    system = api.get(f"{BASE}/subjects/cat/system").json()
    assert system["is_published"] is True and system["draft"]["approved_from"] == gid
    api.as_("mum")  # parents get the guide through the existing guide route
    assert store.published("cat")["steps"] == DOC["steps"]


def test_admin_writes_the_system_guide_with_a_review_then_publishes_or_withdraws_it(api) -> None:
    api.as_("boss")
    first = api.get(f"{BASE}/subjects/cat/system").json()
    assert first["is_published"] is False and first["draft"]["steps"] == [] and first["builtin"]["steps"]
    assert api.post(f"{BASE}/subjects/cat/system/publish").status_code == 422  # nothing yet
    saved = api.put(f"{BASE}/subjects/cat/system/draft", json=DOC)
    assert saved.status_code == 200 and saved.json()["checks"]
    sent = api.post(f"{BASE}/subjects/cat/system/publish").json()
    assert sent["is_published"] is False and store.published("cat") is None  # not live: another admin has to approve
    assert api.post(f"{BASE}/guides/{sent['pending_review']}/approve").status_code == 403  # not by the admin who wrote it
    api.as_("boss2")
    assert api.post(f"{BASE}/guides/{sent['pending_review']}/approve").json()["is_published"] is True
    assert store.published("cat")["status"] == "PUBLISHED"
    api.as_("boss")
    assert api.delete(f"{BASE}/subjects/cat/system/publish").json() == {"is_published": False}
    assert store.published("cat") is None
    assert api.get(f"{BASE}/subjects/zzz/system").status_code == 404


def test_save_as_copies_the_system_guide_into_a_new_guide(api) -> None:
    api.as_("boss")
    api.put(f"{BASE}/subjects/cat/system/draft", json=DOC)
    pending = api.post(f"{BASE}/subjects/cat/system/publish").json()["pending_review"]
    api.as_("boss2")
    api.post(f"{BASE}/guides/{pending}/approve")
    gid = _make(api, "t1", from_system=True, name="Bản của tôi")
    guide = api.get(f"{BASE}/guides/{gid}").json()["guide"]
    assert guide["based_on"] == "system" and guide["steps"] == DOC["steps"] and guide["owner"] == "t1"
    assert api.delete(f"{BASE}/guides/{gid}").status_code == 200
    assert api.get(f"{BASE}/guides/{gid}").status_code == 404


def test_photo_upload_needs_only_the_file_and_is_served_back(api) -> None:
    buffer = io.BytesIO()
    Image.new("RGB", (400, 200), "orange").save(buffer, "JPEG")
    api.as_("t1")
    up = api.post(f"{BASE}/photos", files={"file": ("a.jpg", buffer.getvalue(), "image/jpeg")})
    assert up.status_code == 200 and up.json()["photo_id"].startswith("up_") and up.json()["aspect"] == 2.0
    assert api.post(f"{BASE}/photos", files={"file": ("a.jpg", b"not an image", "image/jpeg")}).status_code == 422
    api.as_("mum")
    assert api.post(f"{BASE}/photos", files={"file": ("a.jpg", buffer.getvalue(), "image/jpeg")}).status_code == 403
    served = api.get(f"/api/parent/v1/guide-photo/{up.json()['photo_id']}.jpg")
    assert served.status_code == 200 and served.headers["content-type"] == "image/jpeg"


def test_the_2d_illustration_is_served_without_any_stored_file(api) -> None:
    api.as_("mum")
    drawn = api.get("/api/parent/v1/guide-photo/ill_cat.jpg")
    assert drawn.status_code == 200 and drawn.content[:2] == b"\xff\xd8"
    assert api.get("/api/parent/v1/guide-photo/ill_nothing.jpg").status_code == 404
    assert api.get("/api/parent/v1/guide-photo/up_missing.jpg").status_code == 404


def test_lineart_gives_the_strokes_of_each_step(api) -> None:
    api.as_("t1")
    body = api.get(f"{BASE}/subjects/cat/lineart").json()
    assert body["subject_id"] == "cat" and len(body["steps"]) == 10
    assert all(step and all(len(point) == 2 for stroke in step for point in stroke["points"]) for step in body["steps"])
    assert api.get(f"{BASE}/subjects/nothing/lineart").status_code == 404
    api.as_("mum")
    assert api.get(f"{BASE}/subjects/cat/lineart").status_code == 403


def test_a_guide_is_shared_with_the_school_or_all_teachers_and_the_library_shows_it_to_them_only(api) -> None:
    gid = _make(api, "t1")
    api.put(f"{BASE}/guides/{gid}", json={"document": DOC})
    for who in ("t2", "t3"):
        api.as_(who)
        assert api.get(f"{BASE}/guides/library").json()["guides"] == []  # private by default
    api.as_("t1")
    assert api.put(f"{BASE}/guides/{gid}/visibility", json={"visibility": "PUBLIC"}).status_code == 422  # public is by review
    assert api.put(f"{BASE}/guides/{gid}/visibility", json={"visibility": "SCHOOL"}).json()["guide"]["visibility"] == "SCHOOL"
    api.as_("t2")  # same school
    shared = api.get(f"{BASE}/guides/library").json()["guides"]
    assert [g["guide_id"] for g in shared] == [gid] and "owner" not in shared[0] and shared[0]["is_mine"] is False
    api.as_("t3")  # another school
    assert api.get(f"{BASE}/guides/library").json()["guides"] == []
    assert api.get(f"{BASE}/guides/library/{gid}").status_code == 404
    api.as_("t1")
    api.put(f"{BASE}/guides/{gid}/visibility", json={"visibility": "TEACHERS"})
    api.as_("t3")
    assert [g["guide_id"] for g in api.get(f"{BASE}/guides/library").json()["guides"]] == [gid]
    seen = api.get(f"{BASE}/guides/library/{gid}").json()["guide"]
    assert "owner" not in seen and seen["steps"] == DOC["steps"]
    copy = api.post(f"{BASE}/guides/library/{gid}/copy", json={"name": "Của cô Ba"}).json()["guide"]
    assert copy["owner"] == "t3" and copy["status"] == "DRAFT" and copy["steps"] == DOC["steps"] and copy["based_on"] == f"library:{gid}"
    api.as_("t2")
    assert api.put(f"{BASE}/guides/{gid}/visibility", json={"visibility": "PRIVATE"}).status_code == 404  # only the owner decides
    api.as_("t1")
    api.put(f"{BASE}/guides/{gid}/visibility", json={"visibility": "PRIVATE"})
    api.as_("t3")
    assert api.get(f"{BASE}/guides/library").json()["guides"] == []


def test_an_admin_guide_needs_another_admin_and_an_approved_one_becomes_public_in_the_library(api) -> None:
    gid = _make(api, "boss", name="Thỏ của admin")
    api.put(f"{BASE}/guides/{gid}", json={"document": DOC})
    api.post(f"{BASE}/guides/{gid}/submit")
    assert api.post(f"{BASE}/guides/{gid}/approve").status_code == 403
    api.as_("boss2")
    assert api.post(f"{BASE}/guides/{gid}/approve").json()["guide"]["visibility"] == "PUBLIC"
    api.as_("t3")
    entry = api.get(f"{BASE}/guides/library").json()["guides"][0]
    assert entry["guide_id"] == gid and entry["visibility"] == "PUBLIC"


def _picture(transparent: bool = False) -> bytes:
    """A little crayon-like drawing with several separate lines: a face and some legs."""

    import io

    from PIL import Image, ImageDraw

    image = Image.new("RGBA" if transparent else "RGB", (400, 400), (255, 255, 255, 0) if transparent else "white")
    draw = ImageDraw.Draw(image)
    ink = (40, 30, 30, 255) if transparent else (40, 30, 30)
    draw.ellipse([100, 60, 300, 240], outline=ink, width=6)
    draw.ellipse([150, 120, 175, 145], outline=ink, width=5)
    draw.ellipse([225, 120, 250, 145], outline=ink, width=5)
    draw.arc([160, 160, 240, 215], 20, 160, fill=ink, width=5)
    for x in (130, 190, 250, 300):
        draw.line([x, 250, x, 360], fill=ink, width=6)
    draw.line([60, 150, 100, 160], fill=ink, width=5)
    draw.line([300, 160, 340, 150], fill=ink, width=5)
    out = io.BytesIO()
    image.save(out, "PNG")
    return out.getvalue()


def _post_subject(api, who, *, name="Con rùa", topic="animals", scope="PLATFORM", data=None, topic_name=None):
    api.as_(who)
    form = {"name_vi": name, "scope": scope, **({"topic_name": topic_name} if topic_name else {"topic_id": topic})}
    return api.post(f"{BASE}/new-subjects", data=form,
                    files={"file": ("rua.png", data if data is not None else _picture(), "image/png")})


def test_an_admin_adds_renames_and_removes_topics_and_nobody_else_can(api) -> None:
    # A subject is created from a picture, which needs the line-art libraries.
    pytest.importorskip("skimage")
    api.as_("t1")
    assert api.post(f"{BASE}/topics", json={"name_vi": "Thực vật"}).status_code == 403
    assert [t["topic_id"] for t in api.get(f"{BASE}/topics").json()["topics"]] == ["animals", "transport", "professions"]
    api.as_("boss")
    made = api.post(f"{BASE}/topics", json={"name_vi": "Thực vật"}).json()["topic"]
    assert made["builtin"] is False and made["topic_id"].startswith("t_")
    assert api.post(f"{BASE}/topics", json={"name_vi": "thực vật"}).status_code == 409  # same name, any case
    assert api.put(f"{BASE}/topics/{made['topic_id']}", json={"name_vi": "Cây cối"}).json()["topic"]["name_vi"] == "Cây cối"
    assert api.put(f"{BASE}/topics/animals", json={"name_vi": "x"}).status_code == 404  # built-in ones stay
    assert api.delete(f"{BASE}/topics/animals").status_code == 404
    assert _post_subject(api, "t1", topic=made["topic_id"]).status_code == 200
    api.as_("boss")
    assert api.delete(f"{BASE}/topics/{made['topic_id']}").status_code == 409  # a subject uses it
    sid = api.get(f"{BASE}/new-subjects").json()["subjects"][0]["subject_id"]
    assert api.delete(f"{BASE}/new-subjects/{sid}").status_code == 200
    assert api.delete(f"{BASE}/topics/{made['topic_id']}").json() == {"deleted": True}


def test_a_picture_becomes_a_new_subject_cut_into_steps_and_only_its_author_and_admins_see_it(api) -> None:
    pytest.importorskip("skimage")
    made = _post_subject(api, "t1", scope="SCHOOL")
    assert made.status_code == 200, made.text
    subject = made.json()["subject"]
    assert subject["status"] == "DRAFT" and subject["scope"] == "SCHOOL" and subject["organization_id"] == "s1"
    steps = subject["strokes"]
    assert len(steps) >= 2 and all(step and all(len(line) >= 2 for line in step) for step in steps)
    assert all(0 <= x <= 100 and 0 <= y <= 100 for step in steps for line in step for x, y in line)
    sid = subject["subject_id"]
    listed = api.get(f"{BASE}/new-subjects").json()["subjects"][0]
    assert listed["step_count"] == len(steps) and "strokes" not in listed
    api.as_("t2")
    assert api.get(f"{BASE}/new-subjects").json()["subjects"] == [] and api.get(f"{BASE}/new-subjects/{sid}").status_code == 404
    api.as_("boss")
    assert [s["subject_id"] for s in api.get(f"{BASE}/new-subjects").json()["subjects"]] == [sid]
    api.as_("t1")
    renamed = api.put(f"{BASE}/new-subjects/{sid}", json={"name_vi": "Rùa con", "topic_id": "transport"}).json()["subject"]
    assert renamed["name_vi"] == "Rùa con" and renamed["topic_id"] == "transport"
    assert api.put(f"{BASE}/new-subjects/{sid}", json={"topic_id": "nope"}).status_code == 404
    assert api.delete(f"{BASE}/new-subjects/{sid}").json() == {"deleted": True}


def test_a_new_subject_needs_a_readable_picture_with_lines_a_real_topic_and_a_school_for_school_scope(api) -> None:
    pytest.importorskip("skimage")
    assert _post_subject(api, "t1", data=b"not a picture").json()["detail"]["code"] == "GUIDE_LINE_ART_UNREADABLE"
    import io

    from PIL import Image
    blank = io.BytesIO()
    Image.new("RGB", (300, 300), "white").save(blank, "PNG")
    assert _post_subject(api, "t1", data=blank.getvalue()).json()["detail"]["code"] == "GUIDE_LINE_ART_NO_LINES"
    assert _post_subject(api, "t1", topic="nope").status_code == 404
    assert _post_subject(api, "t4", scope="SCHOOL").json()["detail"]["code"] == "GUIDE_CUSTOM_NO_SCHOOL"  # t4 has no school
    assert _post_subject(api, "t1", data=_picture(transparent=True)).status_code == 200  # transparent PNG: white, not black
    api.as_("boss")
    assert _post_subject(api, "boss", scope="SCHOOL").json()["subject"]["scope"] == "PLATFORM"  # an admin always works for the platform


def test_a_typed_topic_exists_only_once_its_subject_is_approved(api) -> None:
    pytest.importorskip("skimage")
    from sketch2life.infrastructure.svg import guide_subject_store as subjects

    made = _post_subject(api, "t1", topic_name="Côn trùng").json()["subject"]
    assert made["topic_id"] is None and made["topic_name"] == "Côn trùng"
    api.as_("boss")
    assert [t["name_vi"] for t in api.get(f"{BASE}/topics").json()["topics"]] == ["Động vật", "Phương tiện", "Nghề nghiệp"]  # not created yet
    same = _post_subject(api, "t1", topic_name="động vật").json()["subject"]  # a typed name of a real topic is that topic
    assert same["topic_id"] == "animals" and same["topic_name"] is None
    pending = {**subjects.load_subject(made["subject_id"]), "status": "IN_REVIEW"}
    subjects.save_subject(pending)
    done = subjects.approve_subject(pending, "boss")
    assert done["status"] == "APPROVED" and done["topic_name"] is None and done["topic_id"].startswith("t_")
    assert "Côn trùng" in [t["name_vi"] for t in subjects.list_topics()]


def _ready(api, who, **kw):
    made = _post_subject(api, who, **kw).json()["subject"]
    steps = [{"label_vi": f"Phần {i + 1}", "instruction_vi": f"Vẽ nét số {i + 1}."} for i in range(len(made["strokes"]))]
    api.as_(who)
    assert api.put(f"{BASE}/new-subjects/{made['subject_id']}/texts", json={"steps": steps}).status_code == 200
    return made["subject_id"]


def test_a_new_subject_needs_its_step_texts_before_it_is_sent_and_the_right_person_reviews_it(api) -> None:
    pytest.importorskip("skimage")
    sid = _post_subject(api, "t1", scope="SCHOOL", topic_name="Côn trùng").json()["subject"]["subject_id"]
    api.as_("t1")
    assert api.post(f"{BASE}/new-subjects/{sid}/submit").json()["detail"]["code"] == "GUIDE_SUBJECT_TEXTS_MISSING"
    assert api.put(f"{BASE}/new-subjects/{sid}/texts", json={"steps": [{"label_vi": "a", "instruction_vi": "b"}]}).status_code == 422  # one text per step
    sid = _ready(api, "t1", scope="SCHOOL", topic_name="Côn trùng")
    assert api.post(f"{BASE}/new-subjects/{sid}/submit").json()["subject"]["status"] == "IN_REVIEW"
    assert api.put(f"{BASE}/new-subjects/{sid}", json={"name_vi": "x"}).status_code == 409  # locked while in review
    for who, queue_len in (("m1", 1), ("boss", 1), ("m3", 0), ("t2", None)):  # the school's manager and an admin; not another school's
        api.as_(who)
        if queue_len is None:
            assert api.get(f"{BASE}/new-subjects/review").status_code == 403
        else:
            assert len(api.get(f"{BASE}/new-subjects/review").json()["subjects"]) == queue_len
    api.as_("t1")
    assert api.post(f"{BASE}/new-subjects/{sid}/approve").status_code == 403  # an author is not a reviewer
    api.as_("m3")
    assert api.post(f"{BASE}/new-subjects/{sid}/approve").status_code == 404
    api.as_("m1")
    assert api.post(f"{BASE}/new-subjects/{sid}/reject", json={"reason": "Chưa rõ nét"}).json()["subject"]["review"]["reason"] == "Chưa rõ nét"
    api.as_("boss")
    assert "Côn trùng" not in [t["name_vi"] for t in api.get(f"{BASE}/topics").json()["topics"]]  # refused: no topic
    api.as_("t1")
    assert api.post(f"{BASE}/new-subjects/{sid}/submit").json()["subject"]["status"] == "IN_REVIEW"  # fixed and sent again
    api.as_("m1")
    done = api.post(f"{BASE}/new-subjects/{sid}/approve").json()["subject"]
    assert done["status"] == "APPROVED" and done["topic_id"].startswith("t_")
    api.as_("boss")
    assert "Côn trùng" in [t["name_vi"] for t in api.get(f"{BASE}/topics").json()["topics"]]  # approved: the topic exists
    api.as_("t2")  # the same school's teacher can use it, another school's cannot
    assert [x["subject_id"] for x in api.get(f"{BASE}/new-subjects").json()["subjects"]] == [sid]
    api.as_("t3")
    assert api.get(f"{BASE}/new-subjects").json()["subjects"] == []


def test_an_admins_own_new_subject_needs_another_admin_and_then_reaches_parents(api) -> None:
    pytest.importorskip("skimage")
    from sketch2life.infrastructure.svg import new_subject_guide as parents

    sid = _ready(api, "boss", name="Con rùa")
    api.as_("boss")
    api.post(f"{BASE}/new-subjects/{sid}/submit")
    assert api.post(f"{BASE}/new-subjects/{sid}/approve").json()["detail"]["code"] == "GUIDE_CUSTOM_SELF_APPROVAL"
    assert parents.find("Vẽ con rùa", None) is None  # not approved yet
    api.as_("boss2")
    assert api.post(f"{BASE}/new-subjects/{sid}/approve").json()["subject"]["status"] == "APPROVED"
    found = parents.find("Hôm nay vẽ gì", "con rùa")
    assert found and found["subject_id"] == sid
    guide = parents.build(found, topic="Hôm nay vẽ gì", intended_subject="con rùa")
    assert guide["contract"] == "SvgTopicStrokeGuideSourceDraftV1" and 4 <= guide["stage_count"] <= 8
    assert guide["guide"]["stages"][0]["instruction_vi"] == "Vẽ nét số 1." and guide["path_count"] == len(guide["document"]["paths"])
    assert parents.find("con mèo", None) is None  # another name does not match
    learning = guide["learning"]  # the teacher's words are read aloud by the voice
    assert learning["steps"][0]["voice"]["core"]["text"] == "Vẽ nét số 1." and len(learning["steps"]) == guide["stage_count"]
    ids = {c["clip_id"] for c in parents.clips(found)}
    assert learning["steps"][0]["voice"]["core"]["clip_id"] in ids and learning["overview"]["intro"]["clip_id"] in ids


def test_a_school_subject_does_not_reach_parents(api) -> None:
    pytest.importorskip("skimage")
    from sketch2life.infrastructure.svg import new_subject_guide as parents

    sid = _ready(api, "t1", name="Con ốc", scope="SCHOOL")
    api.as_("t1")
    api.post(f"{BASE}/new-subjects/{sid}/submit")
    api.as_("m1")
    assert api.post(f"{BASE}/new-subjects/{sid}/approve").status_code == 200
    assert parents.find("con ốc", None) is None


def _built_in_guide(api, who="t1", subject="cat"):
    gid = _make(api, who, subject, "Mèo của cô")
    api.as_(who)
    assert api.put(f"{BASE}/guides/{gid}", json={"document": DOC}).status_code == 200
    return gid


def test_a_guide_shared_with_parents_waits_for_another_admin_and_leaves_the_system_guide_alone(api) -> None:
    from sketch2life.infrastructure.svg import guide_customization_store as store
    from sketch2life.infrastructure.svg import guide_authoring as authoring

    gid = _built_in_guide(api)
    api.as_("t1")
    sent = api.put(f"{BASE}/guides/{gid}/visibility", json={"visibility": "PARENTS"})
    assert sent.status_code == 200, sent.text
    assert sent.json()["guide"]["status"] == "IN_REVIEW" and sent.json()["guide"]["for_parents"] is True
    assert authoring.parent_guides() == []  # not yet: nobody approved it
    api.as_("t1")
    assert api.put(f"{BASE}/guides/{gid}/visibility", json={"visibility": "PRIVATE"}).status_code == 409  # locked while in review
    api.as_("boss")
    before = store.load("cat", "published")
    assert api.post(f"{BASE}/guides/{gid}/approve").json()["guide"]["visibility"] == "PARENTS"
    assert store.load("cat", "published") == before  # the system guide of the subject is not replaced
    assert [g["guide_id"] for g in authoring.parent_guides()] == [gid]


def test_parents_list_and_open_what_was_shared_with_them(api) -> None:
    pytest.importorskip("skimage")
    from sketch2life.interfaces.http.routers import parent_guide_library as library

    gid = _built_in_guide(api)
    api.as_("t1")
    api.put(f"{BASE}/guides/{gid}/visibility", json={"visibility": "PARENTS"})
    sid = _ready(api, "boss", name="Con rùa")
    api.as_("boss")
    api.post(f"{BASE}/new-subjects/{sid}/submit")
    api.as_("boss2")
    api.post(f"{BASE}/new-subjects/{sid}/approve")
    api.post(f"{BASE}/guides/{gid}/approve")
    items = library._items()
    assert {(i["kind"], i["id"]) for i in items} == {("guide", gid), ("subject", sid)}
    opened = library.parent_library_item("subject", sid, None)
    assert opened["guide"]["title_vi"] == "Con rùa" and opened["learning"]["steps"]
    shared = library.parent_library_item("guide", gid, None)
    assert shared["contract"] == "SvgTopicStrokeGuideSourceDraftV1" and shared["learning"]["subject_id"] == "cat"
    with pytest.raises(Exception):
        library.parent_library_item("guide", "g_000000000000", None)
