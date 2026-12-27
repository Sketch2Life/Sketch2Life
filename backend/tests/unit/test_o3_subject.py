from types import SimpleNamespace

import pytest
from PIL import Image

from sketch2life.application.video_pipeline.drawn_text import expected_drawn_text
from sketch2life.domain.drawn_part_words import PART_WORDS
from sketch2life.domain.drawn_text_check import DrawnText, check_drawn_text
from sketch2life.domain.layer_scene import Event, LayerScene
from sketch2life.infrastructure.story_video.layers.core.art import cut_subject, paper_mask
from sketch2life.infrastructure.story_video.layers.scene.renderer import LayerRenderer


@pytest.mark.parametrize("template", ["name", "use", "change", "compare"])
@pytest.mark.parametrize("subject", ["cat", "ball", "car"])
@pytest.mark.parametrize("context", [(), ("Mia",)])
def test_confirmed_subject_without_name(template, subject, context):
    source = SimpleNamespace(learning=None,
                             subjects=(SimpleNamespace(role="main", label=subject),),
                             main_subject_parts=(), context_texts=context,
                             confirmed_subject=subject)
    expected = expected_drawn_text(source, (), {})
    image = Image.new("RGB", (100, 100), "white")
    renderer = LayerRenderer(cut_subject(image, paper_mask(image)), size=(640, 360), fps=1)
    renderer.expected_drawn_text = expected
    renderer.text_scene = 1
    scene = LayerScene(duration_ms=1000, motion="rest", effect="none",
                       events=(Event(template, 0, 1000, subject),))
    list(renderer.frames(scene))
    assert expected.name is None
    result = check_drawn_text(renderer.report.drawn_text, expected, closed_part_words=PART_WORDS,
                              text_composed=False)
    assert result.refusal_code is None
    assert all(record.kind != "name" for record in renderer.report.drawn_text)
    assert expected.subject == subject
    assert [record.kind for record in renderer.report.drawn_text] == (
        [] if template == "name" else ["subject"]
    )


@pytest.mark.parametrize("kind,text", [("subject", "cats"), ("name", "Mia"),
                                      ("subject", "0912345678")])
def test_unexpected_or_unsafe_label_is_refused(kind, text):
    source = SimpleNamespace(learning=None, subjects=(SimpleNamespace(role="main", label="cat"),),
                             main_subject_parts=(), context_texts=("Mia",),
                             confirmed_subject="0912345678" if text.isdigit() else "cat")
    expected = expected_drawn_text(source, (), {})
    record = DrawnText(kind, text, 1, 0, 1000, (0, 0, 10, 10))
    assert expected.name is None
    assert check_drawn_text([record], expected, closed_part_words=PART_WORDS,
                            text_composed=True).refusal_code


def test_unconfirmed_vision_label_is_omitted():
    source = SimpleNamespace(learning=None, subjects=(SimpleNamespace(role="main", label="dog"),),
                             main_subject_parts=(), context_texts=(), confirmed_subject="cat")
    expected = expected_drawn_text(source, (), {})
    image = Image.new("RGB", (100, 100), "white")
    renderer = LayerRenderer(cut_subject(image, paper_mask(image)), size=(640, 360), fps=1)
    renderer.expected_drawn_text = expected
    event = Event("use", 0, 1000, "dog")
    scene = LayerScene(duration_ms=1000, motion="rest", effect="none", events=(event,))
    list(renderer.frames(scene))
    assert not renderer.report.drawn_text
    assert renderer.report.dropped_labels == {event}


def test_source_reader_keeps_confirmed_subject_separate_from_vision_label():
    from test_sql_video_source_reader import _read, _rows

    rows = _rows()
    rows[1]["subject_label"] = "cat"
    source = _read(rows)
    assert source.confirmed_subject == "cat"
    assert source.subjects[0].label != source.confirmed_subject
