"""Voices of the drawing guides: the render queue, the choice of voice, the routes (FEAT-113, amendment 9)."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

pytest.importorskip("sqlalchemy")
pytest.importorskip("httpx")

from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from sketch2life.application.ports.identity import VerifiedPrincipal  # noqa: E402
from sketch2life.infrastructure.svg import guide_customization_store as store  # noqa: E402
from sketch2life.infrastructure.svg import guide_pack_library as library  # noqa: E402
from sketch2life.infrastructure.tts import guide_clip_queue as queue  # noqa: E402
from sketch2life.interfaces.http.be1_runtime import get_db, get_verified_adult  # noqa: E402
from sketch2life.interfaces.http.routers import guide_custom  # noqa: E402

TWO = ({"voice_id": "vieneu-v3-turbo/hai-dang", "label_vi": "Hải Đăng"}, {"voice_id": "vieneu-v3-turbo/mai-anh", "label_vi": "Mai Anh"})
BASE = "/api/guide-custom/v1"
ROLES = {"t1": "teacher", "boss": "platform_admin"}


class _Db:
    def get(self, _model, subject):
        return SimpleNamespace(account_role=ROLES[subject], state="active", issuer="test") if subject in ROLES else None


@pytest.fixture()
def env(tmp_path, monkeypatch):
    audio = tmp_path / "audio"
    monkeypatch.setenv(store.CUSTOM_DIRECTORY_ENV, str(tmp_path / "custom"))
    monkeypatch.setenv(queue.AUDIO_DIRECTORY_ENV, str(audio))
    monkeypatch.setattr(library, "voices", lambda: TWO)
    monkeypatch.setattr(guide_custom, "voices", lambda: TWO)
    app = FastAPI()
    app.include_router(guide_custom.router)
    holder = {"who": "t1"}
    app.dependency_overrides[get_verified_adult] = lambda: VerifiedPrincipal(subject=holder["who"], issuer="test", roles=frozenset(), email_verified=True)
    app.dependency_overrides[get_db] = lambda: _Db()
    client = TestClient(app)
    client.as_ = lambda who: holder.update(who=who)  # type: ignore[attr-defined]
    return client, audio


def test_a_clip_is_asked_for_once_and_known_when_its_wav_exists(tmp_path) -> None:
    clip = {"clip_id": "a" * 64, "clauses": ["Đây là tai.", "Tai nghe rất giỏi."]}
    assert queue.enqueue(clip, "v/x", tmp_path) == "queued"
    assert queue.enqueue(clip, "v/x", tmp_path) == "queued"
    assert len(list((tmp_path / "_queue").glob("*.json"))) == 1
    assert queue.status([clip["clip_id"]], tmp_path) == {"total": 1, "ready": 0, "failed": 0, "pending": 1}
    assert queue.next_job(tmp_path)["clauses"] == clip["clauses"]
    (tmp_path / f"{'a' * 64}.wav").write_bytes(b"RIFF")
    assert queue.enqueue(clip, "v/x", tmp_path) == "ready"
    assert queue.next_job(tmp_path) is None  # a clip that exists is dropped from the queue
    assert queue.status([clip["clip_id"]], tmp_path)["ready"] == 1


def test_a_failed_clip_is_reported_not_retried_forever(tmp_path) -> None:
    clip = {"clip_id": "b" * 64, "clauses": ["Xin chào."]}
    queue.enqueue(clip, "v/x", tmp_path)
    queue.finish_job(tmp_path, clip["clip_id"], failed="engine down")
    assert queue.next_job(tmp_path) is None
    assert queue.status([clip["clip_id"]], tmp_path)["failed"] == 1


def test_another_voice_is_another_clip_and_an_unknown_voice_falls_back(env) -> None:
    base = library.build_learning("cat")
    other = library.build_learning("cat", {"steps": [], "voice_id": TWO[1]["voice_id"]})
    junk = library.build_learning("cat", {"steps": [], "voice_id": "nobody/none"})
    assert other["voice_id"] == TWO[1]["voice_id"]
    assert other["steps"][0]["voice"]["core"]["clip_id"] != base["steps"][0]["voice"]["core"]["clip_id"]
    assert junk["steps"][0]["voice"]["core"]["clip_id"] == base["steps"][0]["voice"]["core"]["clip_id"]


def test_the_admin_sets_the_system_voice_and_only_the_admin(env) -> None:
    api, audio = env
    api.as_("t1")
    assert api.put(f"{BASE}/voices/default", json={"voice_id": TWO[1]["voice_id"]}).status_code == 403
    api.as_("boss")
    assert api.put(f"{BASE}/voices/default", json={"voice_id": "nobody/none"}).status_code == 422
    assert api.put(f"{BASE}/voices/default", json={"voice_id": TWO[1]["voice_id"]}).json() == {"default": TWO[1]["voice_id"]}
    assert library.voice_of(None) == TWO[1]["voice_id"]
    assert len(list((audio / "_queue").glob("*.json"))) > 50  # every system clip is asked for in the new voice


def test_saving_a_guide_asks_for_the_voice_of_new_sentences_and_listening_works(env) -> None:
    api, audio = env
    api.as_("t1")
    guide = api.post(f"{BASE}/guides", json={"subject_id": "cat", "name": "Mèo"}).json()["guide"]
    document = {"schema_version": "sketch2life.guide-customization.v1", "uploads": {}, "voice_id": TWO[1]["voice_id"],
                "steps": [{"step_index": 2, "texts": {"core_vi": "Đầu mèo tròn. Mèo có hai mắt sáng."}}]}
    saved = api.put(f"{BASE}/guides/{guide['guide_id']}", json={"document": document}).json()
    assert saved["voice"]["voice_id"] == TWO[1]["voice_id"]
    assert saved["voice"]["audio"]["pending"] > 0
    jobs = [__import__("json").loads(p.read_text(encoding="utf-8")) for p in (audio / "_queue").glob("*.json")]
    assert {"Đầu mèo tròn.", "Mèo có hai mắt sáng."} in [set(job["clauses"]) for job in jobs]
    assert all(job["voice_id"] == TWO[1]["voice_id"] for job in jobs)

    preview = api.post(f"{BASE}/voices/preview", json={"text": "Xin chào các bạn nhỏ.", "voice_id": TWO[0]["voice_id"]}).json()
    assert preview["state"] == "queued"
    (audio / f"{preview['clip_id']}.wav").write_bytes(b"RIFFxxxxWAVE")
    assert api.post(f"{BASE}/voices/preview", json={"text": "Xin chào các bạn nhỏ.", "voice_id": TWO[0]["voice_id"]}).json()["state"] == "ready"
    assert api.post(f"{BASE}/voices/preview", json={"text": "x" * 301}).status_code == 422
    assert api.post(f"{BASE}/voices/preview", json={"text": "Chào", "voice_id": "nobody/none"}).status_code == 422


def test_a_teacher_listens_now_through_the_cloud_voice_and_nothing_is_saved(env, monkeypatch) -> None:
    api, audio = env
    from sketch2life.infrastructure.tts import vieneu_cloud as cloud

    monkeypatch.delenv("VIENEU_API_KEY", raising=False)
    assert api.get(f"{BASE}/voices").json()["preview_voices"] == []
    assert api.post(f"{BASE}/voices/speak", json={"text": "Chào bé.", "voice_id": "vieneu-cloud/duyen-ha-my"}).status_code == 503

    monkeypatch.setenv("VIENEU_API_KEY", "vn_sk_secret")
    seen = {}
    monkeypatch.setattr(cloud, "synthesize", lambda text, slug, **_: seen.update(text=text, slug=slug) or b"RIFFxxxxWAVE")
    assert {item["voice_id"] for item in api.get(f"{BASE}/voices").json()["preview_voices"]} == {"vieneu-cloud/hai-dang", "vieneu-cloud/duyen-ha-my"}
    reply = api.post(f"{BASE}/voices/speak", json={"text": "Chào bé.", "voice_id": "vieneu-cloud/duyen-ha-my"})
    assert reply.status_code == 200 and reply.content == b"RIFFxxxxWAVE" and seen == {"text": "Chào bé.", "slug": "duyen-ha-my"}
    assert not (audio / "_queue").exists() or not list((audio / "_queue").glob("*.json"))  # nothing was queued or stored
    assert api.post(f"{BASE}/voices/speak", json={"text": "Chào", "voice_id": TWO[0]["voice_id"]}).status_code == 422  # a local voice is not for this route
    assert api.post(f"{BASE}/voices/speak", json={"text": "x" * 301, "voice_id": "vieneu-cloud/hai-dang"}).status_code == 422


def test_a_refused_key_is_reported_without_the_key(monkeypatch) -> None:
    import io
    import urllib.error

    from sketch2life.infrastructure.tts import vieneu_cloud as cloud

    monkeypatch.setenv("VIENEU_API_KEY", "vn_sk_secret")

    def refuse(request, timeout):
        raise urllib.error.HTTPError(request.full_url, 401, "no", {}, io.BytesIO(b"vn_sk_secret"))

    monkeypatch.setattr("urllib.request.urlopen", refuse)
    with pytest.raises(cloud.CloudVoiceError) as error:
        cloud.synthesize("a", "hai-dang")
    assert error.value.code == "GUIDE_VOICE_CLOUD_REFUSED" and "vn_sk_secret" not in str(error.value)


def test_the_worker_picks_the_cloud_engine_only_when_asked_and_never_swaps_a_voice(monkeypatch, tmp_path) -> None:
    from sketch2life.infrastructure.tts import vieneu_cloud as cloud
    from sketch2life.workers import guide_tts_worker as worker

    seen = {}

    def fake(text, slug, **_):
        seen["slug"] = slug
        import io, wave
        buffer = io.BytesIO()
        with wave.open(buffer, "wb") as handle:
            handle.setnchannels(1); handle.setsampwidth(2); handle.setframerate(24000); handle.writeframes(b"\x00\x01" * 2400)
        return buffer.getvalue()

    monkeypatch.setattr(cloud, "synthesize", fake)
    samples, rate = worker.CloudEngine().take("Chào bé.", "vieneu-v3-turbo/hai-dang", tmp_path / "s.wav")
    assert seen["slug"] == "hai-dang" and rate == 24000 and len(samples) == 2400
    with pytest.raises(RuntimeError, match="no cloud counterpart"):
        worker.CloudEngine().take("Chào", "vieneu-v3-turbo/ngoc-huyen", tmp_path / "s.wav")
