import base64
import io
import json
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from PIL import Image
from pydantic import ValidationError

from sketch2life.application.video_pipeline.ports import PictureRequest, VideoPipelineError
from sketch2life.infrastructure.config.settings import Settings
from sketch2life.infrastructure.gemini.client import GeminiClient
from sketch2life.infrastructure.gemini.cost import CostCap, Ledger
from sketch2life.infrastructure.gemini.flow import picture_studio_override
from sketch2life.infrastructure.gemini.painter import GeminiPicturePainter
from sketch2life.infrastructure.story_video.layers.core.painted import PictureStudio

BG = PictureRequest("background", "garden", "day", 1)
PROP = PictureRequest("prop", "flower", "day", 2)


class Fake:
    def __init__(self) -> None:
        self.sent: list[dict[str, Any]] = []
        self.status = 200

    def __call__(
        self, url: str, headers: dict[str, str], body: bytes, timeout: float
    ) -> tuple[int, bytes]:
        self.sent.append(json.loads(body))
        png = io.BytesIO()
        Image.new("RGB", (64, 64), (len(self.sent), 0, 0)).save(png, "PNG")
        data = {"mimeType": "image/png", "data": base64.b64encode(png.getvalue()).decode()}
        candidate = {"finishReason": "STOP", "content": {"parts": [{"inlineData": data}]}}
        return self.status, json.dumps(
            {"candidates": [candidate], "usageMetadata": {"totalTokenCount": 5}}
        ).encode()


def client(fake: Fake, path: Path, **limits: Decimal) -> GeminiClient:
    return GeminiClient(
        environment="test",
        synthetic_data=True,
        transport=fake,
        values={"GEMINI_API_KEY": "fake-credential"},
        ledger=Ledger(path, **limits),
        sleep=lambda delay: None,
    )


def test_gemini_default_and_modal_checks(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SKETCH2LIFE_AI_PICTURES", raising=False)
    monkeypatch.setenv("GEMINI_API_KEY", "fake-credential")
    settings = Settings(env="test", gemini_synthetic_data=True)
    assert settings.ai_pictures == "gemini"
    studio = picture_studio_override(settings)
    assert isinstance(studio._painter, GeminiPicturePainter)
    assert type(studio._checker).__name__ == "ModalPictureCheck"
    assert type(studio._cutter).__name__ == "ModalPropCutter"
    assert studio._library is not None


@pytest.mark.parametrize(
    ("env", "synthetic", "deploy", "key", "provider"),
    [
        ("test", False, False, "fake", "gemini"),
        ("staging", True, False, "fake", "gemini"),
        ("production", True, True, "fake", "gemini"),
        ("test", True, False, "", "gemini"),
        ("test", True, False, "fake", "modal"),
    ],
)
def test_disabled_painting_draws_props(
    monkeypatch: pytest.MonkeyPatch, env: str, synthetic: bool, deploy: bool,
    key: str, provider: str,
) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", key)
    monkeypatch.setenv("SKETCH2LIFE_AI_PICTURES", provider)
    settings = Settings(env="test", gemini_synthetic_data=synthetic, gemini_allow_deploy=deploy)
    # Isolate the guard from unrelated production auth requirements.
    studio = picture_studio_override(settings.model_copy(update={"env": env}))
    assert studio._painter is None
    assert (studio._library is None) == (provider == "modal")
    direction = {
        "background_en": "garden",
        "props": [{"name_en": "red flower", "side": "left", "size": "large"}],
    }
    studio.ahead("drawing", direction, "day")
    scene = studio.scene("drawing", direction, "day")
    # Gemini settings keep the library's approved garden when nothing can be painted.
    assert (scene.background is None) == (provider == "modal")
    # a prop the library lacks is reported missing, never drawn
    assert len(scene.props) == (0 if provider == "modal" else 1)


def test_only_catalogue_words(tmp_path: Path) -> None:
    fake = Fake()
    api = client(fake, tmp_path / "ledger")
    invalid: tuple[Any, ...] = (
        b"photo",
        {"inlineData": {}},
        {"fileData": {}},
        [{"text": "ok"}, {"audio": {}}],
        PictureRequest("background", "garden ChildName", "day", 1),
    )
    for bad in invalid:
        with pytest.raises(VideoPipelineError):
            api.paint(bad, run="test")
    assert not fake.sent
    assert not hasattr(api, "ask") and not hasattr(api, "generate_json")
    GeminiPicturePainter(api).paint([BG, PROP])
    assert len(fake.sent) == 2
    for payload, aspect in zip(fake.sent, ("16:9", "1:1"), strict=True):
        (content,) = payload["contents"]
        (part,) = content["parts"]
        assert set(part) == {"text"} and isinstance(part["text"], str)
        assert "ChildName" not in part["text"] and "iVBOR" not in part["text"]
        assert payload["generationConfig"]["imageConfig"]["aspectRatio"] == aspect


def test_caps_survive_restart(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    fake = Fake()
    path = tmp_path / "ledger"

    def restart() -> GeminiClient:
        return client(fake, path, run_cap=Decimal("0.034"), day_cap=Decimal("0.068"))

    restart().paint(BG, run="one")
    with pytest.raises(CostCap):
        restart().paint(PROP, run="one")
    restart().paint(PROP, run="two")
    with pytest.raises(CostCap):
        restart().paint(BG, run="three")
    assert len(fake.sent) == 2 and "GEMINI_COST_CAP" in caplog.text
    entries = json.loads(path.read_bytes())
    assert len(entries) == 2
    for row in entries.values():
        assert row["count"] == 1 and row["price_usd"] == "0.034"
        assert row["usageMetadata"] == {"totalTokenCount": 5} and not row["pending"]


class Check:
    def check_picture(self, picture_png: bytes, kind: str, asked: str) -> tuple[str, ...]:
        with Image.open(io.BytesIO(picture_png)) as image:
            return () if image.tobytes()[0] == 1 else ("REJECT",)


@pytest.mark.parametrize("place", ["garden", "lake_bottom"])
def test_background_order(tmp_path: Path, place: str) -> None:
    fake = Fake()
    painter = GeminiPicturePainter(client(fake, tmp_path / "ledger"))
    studio = PictureStudio(painter, Check(), run_painter=painter.for_run)
    first, second = studio.scenes(
        [
            ("drawing", {"background_en": "garden"}, "day"),
            ("drawing", {"background_en": place}, "night"),
        ]
    )
    assert len(fake.sent) == 4
    assert len({p["generationConfig"]["seed"] for p in fake.sent[1:]}) == 3
    assert first.background is not None
    assert second.background is (first.background if place == "garden" else None)


def test_partial_batch_cap_covers_repaints(tmp_path: Path) -> None:
    fake = Fake()
    painter = GeminiPicturePainter(client(fake, tmp_path / "ledger", run_cap=Decimal("0.034")))
    studio = PictureStudio(painter, Check(), run_painter=painter.for_run)
    first, second = studio.scenes(
        [
            ("drawing", {"background_en": "garden"}, "day"),
            ("drawing", {"background_en": "garden"}, "night"),
        ]
    )
    assert first.background is not None and first.background is second.background
    assert len(fake.sent) == 1
    studio.scene("drawing", {"background_en": "garden"}, "night")
    assert len(fake.sent) == 2


def test_unavailable_provider_stops_after_two_retries(tmp_path: Path) -> None:
    fake = Fake()
    fake.status = 503
    painter = GeminiPicturePainter(client(fake, tmp_path / "ledger"))
    studio = PictureStudio(painter, Check(), run_painter=painter.for_run)
    scene = studio.scene("drawing", {"background_en": "garden"}, "day")
    assert scene.background is None
    assert len(fake.sent) == 3
    assert json.loads((tmp_path / "ledger").read_bytes()) == {}


def test_http_and_picture_rejections_share_one_retry_limit(tmp_path: Path) -> None:
    class BusyOnce(Fake):
        def __call__(
            self, url: str, headers: dict[str, str], body: bytes, timeout: float
        ) -> tuple[int, bytes]:
            self.status = 503 if not self.sent else 200
            return super().__call__(url, headers, body, timeout)

    fake = BusyOnce()
    painter = GeminiPicturePainter(client(fake, tmp_path / "ledger"))
    studio = PictureStudio(painter, Check(), run_painter=painter.for_run)
    scene = studio.scene("drawing", {"background_en": "garden"}, "day")
    assert scene.background is None
    assert len(fake.sent) == 3
    assert len({p["generationConfig"]["seed"] for p in fake.sent}) == 3


def test_unreadable_ledger_fails_closed(tmp_path: Path) -> None:
    path = tmp_path / "ledger"
    path.write_bytes(b"{")
    fake = Fake()
    painter = GeminiPicturePainter(client(fake, path))
    assert painter.paint([BG]) == [b""]
    assert not fake.sent
    assert path.read_bytes() == b"{"


def test_repository_ledger_setting_is_rejected() -> None:
    with pytest.raises(ValidationError, match="outside the repository"):
        Settings(
            env="test",
            ai_pictures="gemini",
            gemini_synthetic_data=True,
            gemini_ledger_path=Path(__file__).parent / "ledger",
        )


def test_two_workers_share_one_daily_allowance(tmp_path: Path) -> None:
    from concurrent.futures import ThreadPoolExecutor

    fake = Fake()

    def paint(run: str) -> bool:
        api = client(fake, tmp_path / "ledger", day_cap=Decimal("0.034"))
        try:
            api.paint(BG, run=run)
        except CostCap:
            return False
        return True

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sum(pool.map(paint, ["a", "b"])) == 1
    assert len(fake.sent) == 1
