"""Synchronous generateContent transport. Never propagate provider bodies or headers."""

from __future__ import annotations

import base64
import http.client
import importlib.util
import json
import logging
import math
import os
import re
import sys
import time
from collections.abc import Callable, Mapping
from dataclasses import asdict
from pathlib import Path
from types import ModuleType
from typing import Any, Final
from urllib.parse import urlsplit

from sketch2life.application.video_pipeline.ports import PictureRequest, VideoPipelineError
from sketch2life.domain.story_video import approved_catalogue

from .cost import Ledger
from .guard import require_synthetic

Transport = Callable[[str, dict[str, str], bytes, float], tuple[int, bytes]]
_ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/models/{}:generateContent"
_LIMIT = 32 * 1024 * 1024

_LOG = logging.getLogger(__name__)


class GeminiError(RuntimeError):
    """Only fixed local diagnostics may leave this boundary."""


class RetryablePaintingError(GeminiError):
    """The studio may use its next repaint attempt."""


class InvalidPainting(RetryablePaintingError):
    """A response arrived but contained no usable painting."""


def _post(url: str, headers: dict[str, str], body: bytes, timeout: float) -> tuple[int, bytes]:
    target = urlsplit(url)
    connection = http.client.HTTPSConnection(target.netloc, timeout=timeout)
    connection.set_debuglevel(0)
    try:
        connection.request("POST", target.path, body, headers)
        response = connection.getresponse()
        return response.status, response.read(_LIMIT + 1)
    finally:
        connection.close()


def _unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise InvalidPainting("Duplicate JSON field")
    return result


def _model(values: Mapping[str, str], name: str, default: str) -> str:
    value = str(values.get(name) or os.getenv(name, default))
    if not re.fullmatch(r"gemini-[A-Za-z0-9._-]{1,100}", value):
        raise GeminiError("Invalid Gemini model")
    return value


def worker_module(name: str) -> ModuleType:
    source = Path(__file__).resolve().parents[5] / "deployment/modal/srs_v23"
    if str(source) not in sys.path:
        sys.path.append(str(source))
    spec = importlib.util.find_spec(name)
    if not spec or not spec.origin or not Path(spec.origin).resolve().is_relative_to(source):
        raise ImportError("Unexpected picture module origin")
    return importlib.import_module(name)


def picture_jobs() -> ModuleType:
    """The local pipeline's prompt builder, also usable in the numpy-free backend image.

    video_pictures imports sam3_things (numpy) only for the GPU cut, which this path never runs.
    """
    if importlib.util.find_spec("numpy") is None:
        sys.modules.setdefault("sam3_things", ModuleType("sam3_things"))
    return worker_module("video_pictures")


# What the video engine needs of a painted picture and the shared catalogue does not say: a thing
# is cut from its paper (an opening must stay paper), and a painted sun is lifted off and turned.
_FOR_PROP: Final = (
    " Wherever the thing has an opening (under a roof, between legs or rails), the plain white "
    "paper shows through and is left blank. No white paint anywhere else."
)
_FOR_BACKGROUND: Final = (
    " If a sun shows, it is one round sun with short straight rays, whole, in the upper third, "
    "away from every edge, cloud and tree."
)


def _job(request: PictureRequest) -> tuple[str, int, str]:
    if type(request) is not PictureRequest:
        raise VideoPipelineError("GEMINI_INVALID_SCENE")
    if sys.modules.setdefault("approved_catalogue", approved_catalogue) is not approved_catalogue:
        raise VideoPipelineError("GEMINI_CATALOGUE_CONFLICT")
    try:
        pictures = picture_jobs()
        (item,) = pictures.check_input({"pictures": [asdict(request)]})
        text, seed, width, height = pictures.job_of(item)
        if type(text) is not str or not text.strip() or type(seed) is not int:
            raise ValueError
        text += _FOR_PROP if request.kind == "prop" else _FOR_BACKGROUND
        return text, seed, "1:1" if width == height else "16:9"
    except Exception:
        raise VideoPipelineError("GEMINI_INVALID_SCENE") from None


class GeminiClient:
    def __init__(
        self,
        *,
        environment: str,
        synthetic_data: bool,
        transport: Transport | None = None,
        timeout: float = 90,
        sleep: Callable[[float], None] = time.sleep,
        allow_deploy: bool = False,
        values: Mapping[str, str] | None = None,
        ledger: Ledger | None = None,
    ) -> None:
        require_synthetic(environment, synthetic_data, allow_deploy)
        if not math.isfinite(timeout) or timeout <= 0:
            raise ValueError("Invalid timeout")
        self._values = dict(values or {})
        self.image_model = _model(self._values, "GEMINI_IMAGE_MODEL", "gemini-nano-banana-3")
        self.text_model = _model(self._values, "GEMINI_TEXT_MODEL", "gemini-4-flash")
        self._transport = _post if transport is None else transport
        self._timeout, self._sleep = timeout, sleep
        self.ledger = ledger or Ledger()

    def paint(
        self, request: PictureRequest, *, run: str, attempt: int = 0
    ) -> tuple[str, bytes, object]:
        text, seed, aspect = _job(request)
        return self._generate([{"text": text}], seed, aspect, run=run, attempt=attempt)

    def redraw(
        self, drawing_png: bytes, instruction: str, *, run: str, attempt: int = 0,
        aspect: str = "4:3",
    ) -> tuple[str, bytes, object]:
        """A new picture made from a drawing and a fixed local instruction."""

        parts: list[dict[str, Any]] = [
            {"inlineData": {"mimeType": "image/png",
                            "data": base64.b64encode(drawing_png).decode("ascii")}},
            {"text": instruction},
        ]
        return self._generate(parts, 0, aspect, run=run, attempt=attempt)

    def compose(
        self, instruction: str, *, aspect: str, run: str, attempt: int = 0
    ) -> tuple[str, bytes, object]:
        """A picture from a fixed local instruction alone: nothing of the child is sent."""

        return self._generate([{"text": instruction}], 0, aspect, run=run, attempt=attempt)

    def read(
        self, picture_png: bytes, instruction: str, *, run: str, attempt: int = 0
    ) -> dict[str, Any]:
        """A JSON object said about a picture, for a fixed local instruction."""

        body = json.dumps({
            "contents": [{"role": "user", "parts": [
                {"inlineData": {"mimeType": "image/png",
                                "data": base64.b64encode(picture_png).decode("ascii")}},
                {"text": instruction},
            ]}],
            "generationConfig": {"responseModalities": ["TEXT"],
                                 "responseMimeType": "application/json", "temperature": 0},
        }).encode()
        key = (self._values.get("GEMINI_API_KEY") or os.getenv("GEMINI_API_KEY") or "").strip()
        if not key:
            raise GeminiError("Missing Gemini credential")
        headers = {"Content-Type": "application/json", "x-goog-api-key": key}
        ticket = self.ledger.reserve(run)
        try:
            status, raw = self._transport(
                _ENDPOINT.format(self.text_model), headers, body, self._timeout
            )
        except Exception:
            raise GeminiError("Gemini transport failed") from None
        answer: dict[str, Any] = {}
        try:
            if status != 200 or len(raw) > _LIMIT or key.encode() in raw:
                raise ValueError
            answer = json.loads(raw, object_pairs_hook=_unique)
            (candidate,) = answer["candidates"]
            if candidate["finishReason"] != "STOP":
                raise ValueError
            said = json.loads("".join(
                part.get("text", "") for part in candidate["content"]["parts"]
                if not part.get("thought")
            ))
            if not isinstance(said, dict):
                raise ValueError
            return said
        except (AttributeError, KeyError, TypeError, ValueError):
            raise InvalidPainting("Blocked or invalid Gemini response") from None
        finally:
            self.ledger.finish(ticket, status == 200, answer.get("usageMetadata"))

    def _generate(
        self, parts: list[dict[str, Any]], seed: int, aspect: str, *, run: str, attempt: int
    ) -> tuple[str, bytes, object]:
        body = json.dumps(
            {
                "contents": [{"role": "user", "parts": parts}],
                "generationConfig": {
                    "responseModalities": ["IMAGE"],
                    "seed": seed,
                    "imageConfig": {"aspectRatio": aspect},
                },
            }
        ).encode()
        key = (self._values.get("GEMINI_API_KEY") or os.getenv("GEMINI_API_KEY") or "").strip()
        if not key:
            raise GeminiError("Missing Gemini credential")
        headers = {"Content-Type": "application/json", "x-goog-api-key": key}
        ticket = self.ledger.reserve(run)
        try:
            status, raw = self._transport(
                _ENDPOINT.format(self.image_model), headers, body, self._timeout
            )
        except Exception:
            # An ambiguous timeout may have been charged. Keep its reservation.
            raise GeminiError("Gemini transport failed") from None
        if status == 200:
            answer: dict[str, Any] = {}
            try:
                if len(raw) > _LIMIT or key.encode() in raw:
                    raise ValueError
                answer = json.loads(raw, object_pairs_hook=_unique)
                return _image(answer)
            except (AttributeError, KeyError, TypeError, ValueError):
                raise InvalidPainting("Blocked or invalid Gemini response") from None
            finally:
                usage = answer.get("usageMetadata") if isinstance(answer, dict) else None
                self.ledger.finish(ticket, True, usage)
        self.ledger.finish(ticket, False)
        # The status alone: the provider's answer is never logged.
        _LOG.warning("gemini_http_refused status=%d", status)
        if (
            status not in (429, 500, 503)
            or attempt == 2
            or len(raw) > _LIMIT
            or re.search(rb"daily|monthly|spending\s+cap|per[ _/-]*day|/day|requests?\s+a\s+day|\brpd\b", raw, re.I)
        ):
            raise GeminiError("Gemini HTTP failure")
        self._sleep(2**attempt)
        raise RetryablePaintingError("Temporary Gemini HTTP failure")


def _image(answer: dict[str, Any]) -> tuple[str, bytes, object]:
    (candidate,) = answer["candidates"]
    if (
        candidate["finishReason"] != "STOP"
        or answer.get("promptFeedback", {}).get("blockReason")
        or any(rating.get("blocked") for rating in candidate.get("safetyRatings", []))
    ):
        raise ValueError
    (item,) = [
        p["inlineData"]
        for p in candidate["content"]["parts"]
        if "inlineData" in p and not p.get("thought")
    ]
    mime = item["mimeType"]
    data = base64.b64decode(item["data"], validate=True)
    if not data or mime not in ("image/png", "image/jpeg"):
        raise ValueError
    return mime, data, item.get("sha256")
