"""FEAT-120 HTTP contract: canvas slides pass the revision route; canvas picture refusals keep
the media error envelope."""

from __future__ import annotations

from typing import Any

import pytest

from tests.contract.test_lesson_presentation_routes import BASE_URL, _client, _send

BOX = {"x": 10, "y": 20, "w": 100, "h": 50, "rotation": 0}


def _canvas_revision(*elements: dict[str, Any]) -> dict[str, Any]:
    return {
        "json": {
            "operations": [
                {
                    "op": "SET_SLIDE_CONTENT",
                    "slide_id": "slide-1",
                    "layout": "FREE",
                    "blocks": [
                        {"type": "CANVAS", "background": "#FFFFFF", "elements": list(elements)}
                    ],
                    "notes": "",
                }
            ]
        },
        "headers": {"Idempotency-Key": "canvas-1", "If-Match": '"1"'},
    }


def test_canvas_slide_with_upload_and_guide_pictures_reaches_the_service() -> None:
    client, service = _client()
    kwargs = _canvas_revision(
        {"type": "IMAGE", "id": "a", "asset_ref": "upl_upload-1", "alt_text": "", **BOX},
        {"type": "IMAGE", "id": "b", "photo_id": "photo-1", "alt_text": "", **BOX},
    )
    with client:
        response = _send(client, "POST", f"{BASE_URL}/revisions", kwargs)
    assert response.status_code == 201
    assert service.calls == ["create_revision"]


def test_image_with_both_sources_is_a_400_before_the_service() -> None:
    client, service = _client()
    kwargs = _canvas_revision(
        {"type": "IMAGE", "id": "a", "asset_ref": "upl_u", "photo_id": "p", "alt_text": "", **BOX}
    )
    with client:
        response = _send(client, "POST", f"{BASE_URL}/revisions", kwargs)
    assert response.status_code == 400
    assert service.calls == []


@pytest.mark.parametrize(
    "error",
    [(404, "RESOURCE_NOT_FOUND"), (413, "MEDIA_TOO_LARGE"), (415, "UNSUPPORTED_MEDIA_TYPE")],
)
def test_refused_canvas_picture_uses_the_media_error_codes(error: tuple[int, str]) -> None:
    client, service = _client()
    service.failure = error
    kwargs = _canvas_revision(
        {"type": "IMAGE", "id": "a", "asset_ref": "upl_upload-1", "alt_text": "", **BOX}
    )
    with client:
        response = _send(client, "POST", f"{BASE_URL}/revisions", kwargs)
    assert response.status_code == error[0]
    assert response.json()["code"] == error[1]


def test_canvas_picture_is_served_by_the_image_route() -> None:
    client, _service = _client()
    with client:
        response = client.get(f"{BASE_URL}/images/upl_upload-1")
    assert response.status_code == 200
    assert response.headers["cache-control"] == "private, no-store"


@pytest.mark.parametrize(
    ("styling", "status"),
    [
        ({"font_family": "LORA", "underline": True, "opacity": 0.5, "line_height": 2}, 201),
        ({"opacity": None, "font_family": None, "effect": None}, 201),
        ({"line_height": 9}, 400),
        ({"font": "LORA"}, 400),
    ],
)
def test_optional_text_styling_at_the_route(styling: dict[str, Any], status: int) -> None:
    client, service = _client()
    text = {"type": "TEXT", "id": "t", "text": "a", **BOX, **styling}
    with client:
        response = _send(client, "POST", f"{BASE_URL}/revisions", _canvas_revision(text))
    assert response.status_code == status
    assert service.calls == (["create_revision"] if status == 201 else [])
