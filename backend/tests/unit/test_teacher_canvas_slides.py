"""FEAT-120: the CANVAS block and the FREE layout."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from sketch2life.contracts.schemas.lesson_presentations import (
    CanvasBlockV1,
    SetSlideContentOperationV1,
)
from sketch2life.domain.lesson_occurrences.presentation import (
    BLOCK_TYPES,
    SLIDE_LAYOUTS,
    PresentationRuleError,
    apply_operations,
    content_hash,
    make_slide,
)

BOX = {"x": 10, "y": 20, "w": 100, "h": 50, "rotation": 0}


def text_el(i: int = 0) -> dict:
    return {"type": "TEXT", "id": f"t{i}", "text": "Xin chào", **BOX}


def canvas(*elements: dict) -> dict:
    return {"type": "CANVAS", "background": "#FFFFFF", "elements": list(elements)}


def op(layout: str, blocks: list, slide_id: str = "s1") -> dict:
    return {"op": "SET_SLIDE_CONTENT", "slide_id": slide_id, "layout": layout, "blocks": blocks, "notes": ""}


def schema(blocks: list, layout: str = "FREE") -> SetSlideContentOperationV1:
    return SetSlideContentOperationV1.model_validate(
        {"op": "SET_SLIDE_CONTENT", "slide_id": "s1", "layout": layout, "blocks": blocks}
    )


def base() -> list:
    return [make_slide("A", "t", 1, slide_id="s1")]


def test_free_slide_with_one_canvas_is_accepted() -> None:
    assert "FREE" in SLIDE_LAYOUTS and "CANVAS" in BLOCK_TYPES
    operation = schema([canvas(text_el())])
    assert isinstance(operation.blocks[0], CanvasBlockV1)
    result = apply_operations(base(), [op("FREE", [canvas(text_el())])])
    assert result[0]["layout"] == "FREE" and len(result[0]["blocks"][0]["elements"]) == 1


# Captured from presentation.py at base commit fac2782e, before the CANVAS change.
PLAIN_SLIDE_HASH = "6115a12351a68d534e97ed28e6d96b7263bc42fcadf554f89b7d9fd9c57f3a20"


def test_old_slide_hash_is_unchanged() -> None:
    plain = make_slide("A", "text", 1, slide_id="s1")
    assert set(plain) == {"slide_id", "position", "title", "body_text", "media"}
    assert content_hash([plain]) == PLAIN_SLIDE_HASH
    explicit = make_slide("A", "text", 1, slide_id="s1", layout="TEXT", blocks=[], notes="")
    assert content_hash([explicit]) == PLAIN_SLIDE_HASH
    saved = apply_operations([plain], [op("TEXT", [], "s1")])
    assert content_hash(saved) == PLAIN_SLIDE_HASH


def test_canvas_needs_free_layout() -> None:
    with pytest.raises(PresentationRuleError) as raised:
        apply_operations(base(), [op("TEXT", [canvas()])])
    assert raised.value.field == "operations[0].blocks[0].type"


@pytest.mark.parametrize("blocks", [[], [canvas(), canvas()], [{"type": "TEXT", "text": "x"}]])
def test_free_layout_needs_exactly_one_canvas(blocks: list) -> None:
    with pytest.raises(PresentationRuleError) as raised:
        apply_operations(base(), [op("FREE", blocks)])
    assert raised.value.field == "operations[0].blocks"


def test_sixty_first_element_is_refused() -> None:
    sixty = [text_el(i) for i in range(60)]
    schema([canvas(*sixty)])
    with pytest.raises(ValidationError):
        schema([canvas(*sixty, text_el(60))])
    with pytest.raises(PresentationRuleError) as raised:
        apply_operations(base(), [op("FREE", [canvas(*sixty, text_el(60))])])
    assert raised.value.field == "operations[0].blocks[0].elements"


def test_image_needs_exactly_one_source() -> None:
    image = {"type": "IMAGE", "id": "i1", **BOX}
    schema([canvas({**image, "asset_ref": "upl_abc"})])
    schema([canvas({**image, "photo_id": "photo-1"})])
    for bad in ({}, {"asset_ref": "upl_abc", "photo_id": "photo-1"}, {"asset_ref": "abc"}):
        with pytest.raises(ValidationError):
            schema([canvas({**image, **bad})])


@pytest.mark.parametrize(
    "change",
    [
        {"color": "red"},
        {"color": "#12345"},
        {"x": 2561},
        {"y": -1281},
        {"w": 0},
        {"h": 2561},
        {"rotation": 361},
        {"font_size": 7},
        {"font": "COMIC"},
        {"text": "x" * 601},
    ],
)
def test_bad_colour_and_out_of_range_box_are_refused(change: dict) -> None:
    with pytest.raises(ValidationError):
        schema([canvas({**text_el(), **change})])
    with pytest.raises(ValidationError):
        schema([{**canvas(), "background": "white"}])


def test_shape_fill_and_stroke_may_be_none() -> None:
    shape = {"type": "SHAPE", "id": "s", "shape": "STAR", "fill": "none", "stroke": "#112233", "stroke_width": 24, **BOX}
    schema([canvas(shape)])
    with pytest.raises(ValidationError):
        schema([canvas({**shape, "stroke_width": 25})])
    with pytest.raises(ValidationError):
        schema([canvas({**shape, "shape": "HEART"})])


def test_widget_wraps_only_the_five_block_types() -> None:
    def widget(block: dict) -> dict:
        return {"type": "WIDGET", "id": "w1", "block": block, **BOX}

    for block in (
        {"type": "VOCAB", "items": []},
        {"type": "QUESTIONS", "items": []},
        {"type": "DRAW_STEPS", "steps": [{"text": "a", "strokes": []}]},
        {"type": "CLIP", "video_id": "v1"},
        {"type": "PHOTO", "photo_id": "p1"},
    ):
        schema([canvas(widget(block))])
    for block in ({"type": "TEXT", "text": "x"}, {"type": "SAFETY", "items": []}, {"type": "CANVAS"}):
        with pytest.raises(ValidationError):
            schema([canvas(widget(block))])


def test_video_must_be_youtube_or_vimeo() -> None:
    video = {"type": "VIDEO", "id": "v1", **BOX}
    result = apply_operations(
        base(),
        [op("FREE", [canvas({**video, "url": "https://youtu.be/dQw4w9WgXcQ"})])],
    )
    assert result[0]["blocks"][0]["elements"][0]["url"] == "https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ"
    with pytest.raises(PresentationRuleError) as raised:
        apply_operations(base(), [op("FREE", [canvas({**video, "url": "https://example.com/x"})])])
    assert raised.value.field == "operations[0].blocks[0].elements[0].url"


def test_uploaded_video_keeps_occurrence_asset_reference() -> None:
    video = {"type": "VIDEO", "id": "v1", **BOX, "asset_ref": "upl_video"}
    operation = schema([canvas(video)]).model_dump(mode="json")
    saved = apply_operations(base(), [operation])[0]["blocks"][0]["elements"][0]
    assert saved["asset_ref"] == "upl_video" and "url" not in saved
    with pytest.raises(ValidationError):
        schema([canvas({**video, "url": "https://youtu.be/dQw4w9WgXcQ"})])


# --- canvas pictures: upload resolution and serving (Task 2) -------------------------------
from types import SimpleNamespace  # noqa: E402

from sqlalchemy.dialects import postgresql  # noqa: E402

from sketch2life.infrastructure.lesson_occurrences import presentations as pres  # noqa: E402
from sketch2life.infrastructure.lesson_occurrences.scope import LessonOccurrenceError  # noqa: E402
from sketch2life.infrastructure.uploads.service import CompletedUpload  # noqa: E402

OCC = {"organization_ref": "org-1", "occurrence_id": "occ-1"}


def _upload(upload_id: str = "u1", media_type: str = "image/png", size: int = 1000):
    return CompletedUpload(
        upload_id=upload_id, purpose="PRESENTATION_IMAGE", target_ref="occ-1",
        asset_key=f"k/{upload_id}", media_type=media_type, size_bytes=size,
        sha256="a" * 64, scanner_name="s", scanner_version="1",
    )


def _service(monkeypatch: pytest.MonkeyPatch, uploads: dict, calls: list | None = None):
    """A service whose upload lookup is a dict: asset_ref -> CompletedUpload or None."""

    def fake_resolve(_db, asset_ref, **kwargs):
        if calls is not None:
            calls.append((asset_ref, kwargs))
        return uploads.get(asset_ref)

    monkeypatch.setattr(pres, "resolve_completed_upload", fake_resolve)
    return pres.LessonPresentationService(None, storage=None, svg_drafter=None)  # type: ignore[arg-type]


def image_el(**source) -> dict:
    return {"type": "IMAGE", "id": "i1", "alt_text": "", **BOX, **source}


def canvas_ops(*elements: dict, op_name: str = "SET_SLIDE_CONTENT") -> list:
    block = canvas(*elements)
    if op_name == "ADD_SLIDE":
        return [{"op": "ADD_SLIDE", "after_slide_id": None, "layout": "FREE", "blocks": [block]}]
    return [op("FREE", [block])]


@pytest.mark.parametrize("op_name", ["SET_SLIDE_CONTENT", "ADD_SLIDE"])
def test_canvas_image_with_completed_upload_is_saved_and_served(monkeypatch, op_name) -> None:
    calls: list = []
    service = _service(monkeypatch, {"upl_u1": _upload("u1")}, calls)
    ops = canvas_ops(
        text_el(), image_el(asset_ref="upl_u1"), image_el(photo_id="photo-1"), op_name=op_name
    )
    found = service._collect_image_uploads(occurrence=OCC, operations=ops)
    assert list(found) == ["u1"]  # guide photo_id is not an upload
    assert [c[0] for c in calls] == ["upl_u1"]
    assert calls[0][1]["target_ref"] == "occ-1"
    assert ops[0] == canvas_ops(
        text_el(), image_el(asset_ref="upl_u1"), image_el(photo_id="photo-1"), op_name=op_name
    )[0]  # the asset_ref is left exactly as sent


def test_canvas_image_of_another_occurrence_is_refused(monkeypatch) -> None:
    service = _service(monkeypatch, {})  # lookup is scoped to this occurrence: nothing found
    with pytest.raises(LessonOccurrenceError) as exc:
        service._collect_image_uploads(
            occurrence=OCC, operations=canvas_ops(image_el(asset_ref="upl_other"))
        )
    assert (exc.value.status_code, exc.value.code) == (404, "RESOURCE_NOT_FOUND")


def test_canvas_image_unfinished_upload_is_refused(monkeypatch) -> None:
    # an unfinished / unscanned upload resolves to None, exactly like media
    service = _service(monkeypatch, {"upl_u1": None})
    with pytest.raises(LessonOccurrenceError) as exc:
        service._collect_image_uploads(
            occurrence=OCC, operations=canvas_ops(image_el(asset_ref="upl_u1"))
        )
    assert (exc.value.status_code, exc.value.code) == (404, "RESOURCE_NOT_FOUND")


def test_canvas_image_not_an_image_is_refused(monkeypatch) -> None:
    uploads = {
        "upl_pdf": _upload("pdf", media_type="application/pdf"),
        "upl_big": _upload("big", size=pres.MAX_IMAGE_BYTES + 1),
    }
    service = _service(monkeypatch, uploads)
    with pytest.raises(LessonOccurrenceError) as exc:
        service._collect_image_uploads(
            occurrence=OCC, operations=canvas_ops(image_el(asset_ref="upl_pdf"))
        )
    assert (exc.value.status_code, exc.value.code) == (415, "UNSUPPORTED_MEDIA_TYPE")
    with pytest.raises(LessonOccurrenceError) as exc:
        service._collect_image_uploads(
            occurrence=OCC, operations=canvas_ops(image_el(asset_ref="upl_big"))
        )
    assert (exc.value.status_code, exc.value.code) == (413, "MEDIA_TOO_LARGE")


def test_other_operations_and_widgets_are_not_resolved(monkeypatch) -> None:
    calls: list = []
    service = _service(monkeypatch, {}, calls)
    widget = {"type": "WIDGET", "id": "w1", **BOX, "block": {"type": "PHOTO", "photo_id": "p1"}}
    ops = canvas_ops(widget, text_el()) + [{"op": "UPDATE_SLIDE", "slide_id": "s1", "title": "x"}]
    assert service._collect_image_uploads(occurrence=OCC, operations=ops) == {}
    assert calls == []


class _FakeDb:
    def __init__(self, hit: bool) -> None:
        self.hit = hit
        self.statements: list = []

    def execute(self, stmt):
        self.statements.append(stmt)
        return SimpleNamespace(first=lambda: ("rev-1",) if self.hit else None)

    def rollback(self) -> None:
        pass


def _image_service(monkeypatch, hit: bool, upload=None):
    service = _service(monkeypatch, {"upl_u1": upload})
    service.db = _FakeDb(hit)  # type: ignore[assignment]
    service.storage = object()  # type: ignore[assignment]
    service._access = lambda *a, **k: SimpleNamespace(occurrence=OCC)  # type: ignore[method-assign]
    service._presentation = lambda *a, **k: {"presentation_id": "p1"}  # type: ignore[method-assign]
    monkeypatch.setattr(pres, "read_verified_original", lambda *a, **k: b"png-bytes")
    return service


def test_unreferenced_upload_is_still_404(monkeypatch) -> None:
    service = _image_service(monkeypatch, hit=False, upload=_upload())
    with pytest.raises(LessonOccurrenceError) as exc:
        service.get_image(principal=None, occurrence_id="occ-1", asset_ref="upl_u1")  # type: ignore[arg-type]
    assert (exc.value.status_code, exc.value.code) == (404, "RESOURCE_NOT_FOUND")


def test_get_image_serves_a_referenced_upload_and_matches_both_shapes(monkeypatch) -> None:
    service = _image_service(monkeypatch, hit=True, upload=_upload())
    result = service.get_image(principal=None, occurrence_id="occ-1", asset_ref="upl_u1")  # type: ignore[arg-type]
    assert result.body == b"png-bytes"
    compiled = service.db.statements[0].compile(dialect=postgresql.dialect())
    assert " OR " in str(compiled)
    values = list(compiled.params.values())
    assert [{"media": {"kind": "IMAGE", "upload_id": "u1"}}] in values
    assert [{"blocks": [{"elements": [{"asset_ref": "upl_u1"}]}]}] in values


# ------------------------------------------------------------------ FEAT-121: optional styling

IMAGE_EL = {"type": "IMAGE", "id": "i1", "asset_ref": "upl_abc", **BOX}
SHAPE_EL = {"type": "SHAPE", "id": "s1", "shape": "RECT", **BOX}
FULL_TEXT = {
    "opacity": 0.5, "font_family": "PLAYFAIR_DISPLAY", "underline": True, "strike": True,
    "uppercase": True, "letter_spacing": -5, "line_height": 3, "effect": "HIGHLIGHT",
    "effect_color": "#FEF08A",
}
FULL_IMAGE = {
    "opacity": 0, "crop": {"x": 0.7, "y": 0, "w": 0.3, "h": 0.05}, "flip_x": True,
    "flip_y": False, "radius": 200, "stroke": "#FF0000", "stroke_width": 24,
}


def stored(element: dict) -> dict:
    """The element as the router hands it to the domain, after the domain rules."""
    operation = schema([canvas(element)]).model_dump(mode="json")
    return apply_operations(base(), [operation])[0]["blocks"][0]["elements"][0]


def test_optional_styling_is_accepted_and_stored() -> None:
    assert FULL_TEXT.items() <= stored({**text_el(), **FULL_TEXT}).items()
    assert FULL_IMAGE.items() <= stored({**IMAGE_EL, **FULL_IMAGE}).items()
    assert stored({**SHAPE_EL, "opacity": 1})["opacity"] == 1


def test_unused_options_are_not_stored_so_old_content_is_unchanged() -> None:
    for element in (text_el(), IMAGE_EL, SHAPE_EL):
        saved = stored(element)
        assert not {*FULL_TEXT, *FULL_IMAGE, "crop"} & {
            key for key, value in saved.items() if value is None
        }
    assert "font_family" not in stored(text_el())
    assert "stroke" not in stored(IMAGE_EL)
    assert stored(SHAPE_EL)["stroke"] == "none" and stored(SHAPE_EL)["radius"] == 0
    assert stored({**text_el(), "underline": None, "opacity": None}) == stored(text_el())


@pytest.mark.parametrize(
    ("element", "patch"),
    [
        (text_el(), {"font": "LORA"}),
        (text_el(), {"font_family": "COMIC_SANS"}),
        (text_el(), {"letter_spacing": -5.1}),
        (text_el(), {"letter_spacing": 50.1}),
        (text_el(), {"line_height": 0.7}),
        (text_el(), {"line_height": 3.1}),
        (text_el(), {"effect": "GLOW"}),
        (text_el(), {"effect_color": "none"}),
        (text_el(), {"opacity": -0.1}),
        (text_el(), {"opacity": 1.1}),
        (text_el(), {"flip_x": True}),
        (SHAPE_EL, {"underline": True}),
        (IMAGE_EL, {"crop": {"x": 0.5, "y": 0, "w": 0.6, "h": 1}}),
        (IMAGE_EL, {"crop": {"x": 0, "y": 0.5, "w": 1, "h": 0.6}}),
        (IMAGE_EL, {"crop": {"x": 0, "y": 0, "w": 0.04, "h": 1}}),
        (IMAGE_EL, {"crop": {"x": -0.1, "y": 0, "w": 1, "h": 1}}),
        (IMAGE_EL, {"crop": {"x": 0, "y": 0, "w": 1}}),
        (IMAGE_EL, {"radius": 201}),
        (IMAGE_EL, {"stroke": "blue"}),
        (IMAGE_EL, {"stroke_width": 25}),
    ],
)
def test_optional_styling_outside_its_limits_is_refused(element: dict, patch: dict) -> None:
    with pytest.raises(ValidationError):
        schema([canvas({**element, **patch})])
