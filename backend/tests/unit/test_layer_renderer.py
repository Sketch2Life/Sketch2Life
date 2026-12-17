"""FEAT-099 S5/S6: the layers engine draws a planned scene on the CPU and keeps its own gates."""

from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image, ImageChops, ImageDraw

from sketch2life.domain.drawn_text_check import ExpectedDrawnText
from sketch2life.domain.layer_scene import EFFECTS, MOTIONS, Event, LayerScene
from sketch2life.infrastructure.story_video.layers.core.art import cut_subject, paper_mask
from sketch2life.infrastructure.story_video.layers.core.encoder import encode_mp4
from sketch2life.infrastructure.story_video.layers.scene.renderer import LayerRenderer

PAPER = (247, 244, 236)
EARS = ((0.55, 0.0, 0.8, 0.25),)
LEGS = (
    (0.05, 0.65, 0.2, 1.0),
    (0.25, 0.65, 0.4, 1.0),
    (0.6, 0.65, 0.75, 1.0),
    (0.8, 0.65, 0.95, 1.0),
)


def _drawing() -> Image.Image:
    """A synthetic outline animal: a closed body, a head and four legs on paper."""

    picture = Image.new("RGB", (800, 600), PAPER)
    draw = ImageDraw.Draw(picture)
    draw.ellipse((200, 200, 540, 400), outline=(140, 80, 40), width=8, fill=None)
    draw.ellipse((480, 110, 620, 230), outline=(140, 80, 40), width=8, fill=(200, 150, 100))
    for x in (230, 300, 420, 490):
        draw.line([(x, 380), (x, 500)], fill=(140, 80, 40), width=12)
    return picture


def _art():
    drawing = _drawing()
    return cut_subject(drawing, paper_mask(drawing))


def _scene(*events: Event, duration: int = 3_000, **changes) -> LayerScene:
    return LayerScene(
        **{"duration_ms": duration, "motion": "rest", "effect": "none", "events": events, **changes}
    )


def _event(template: str, start: int = 0, end: int = 3_000, **values) -> Event:
    return Event(template, start, end, values.pop("label", "con hươu"), **values)


def _renderer(**changes) -> LayerRenderer:
    return LayerRenderer(_art(), **{"size": (640, 360), "fps": 12, **changes})


@pytest.mark.parametrize(("text", "spoken", "selected"), [
    ("váy", "Có váy.", None),
    ("sừng", "Có sừng.", None),
    ("vây ngực", "Có vây ngực.", None),
    ("chântrước", "Có chântrước.", None),
    ("chân ngắn", "Có chân ngắn.", "chân"),
])
def test_part_overlay_uses_the_selector_before_drawing(text, spoken, selected, monkeypatch) -> None:
    renderer = _renderer()
    renderer.text_scene = 1
    renderer.expected_drawn_text = ExpectedDrawnText(
        "", {1: [text]}, None, (), "", {"chân", "vây"}, {1: spoken},
    )
    original = ImageDraw.ImageDraw.text
    drawn = []

    def draw_text(draw, point, value, *args, **kwargs):
        drawn.append(value)
        return original(draw, point, value, *args, **kwargs)

    monkeypatch.setattr(ImageDraw.ImageDraw, "text", draw_text)
    next(renderer.frames(_scene(_event("part", label=text))))

    assert drawn == ([] if selected is None else [selected])
    assert [record.text for record in renderer.report.drawn_text] == drawn
    assert len(renderer.report.dropped_labels) == int(selected is None)
    if selected is not None:
        record, = renderer.report.drawn_text
        assert (record.kind, record.scene) == ("part", 1)
        assert (record.start_ms, record.end_ms) == (0, 1000 / 12)
        assert record.box[0] < record.box[2] and record.box[1] < record.box[3]


def test_the_paper_is_cut_away_and_closed_outlines_keep_their_inside() -> None:
    mask = paper_mask(_drawing())

    assert mask.getpixel((10, 10)) == 0
    assert mask.getpixel((370, 300)) == 255  # inside the body outline
    assert mask.getpixel((230, 450)) == 255  # a leg


def test_a_drawing_without_a_findable_subject_is_shown_as_a_whole_card() -> None:
    blank = Image.new("RGB", (400, 300), PAPER)

    art = cut_subject(blank, paper_mask(blank))

    assert art.whole_card and art.image.size == (400, 300)


def test_a_scene_has_one_frame_for_every_tick_and_is_the_same_every_time() -> None:
    scene = _scene(_event("name"), effect="sparkles", motion="float", reveal=True)

    first = [frame.tobytes() for frame in _renderer().frames(scene)]
    second = [frame.tobytes() for frame in _renderer().frames(scene)]

    assert len(first) == 36 and first == second


def test_the_subject_pixels_on_screen_are_the_drawing_pixels() -> None:
    renderer = _renderer()
    frames = list(renderer.frames(_scene(_event("name"), effect="rain")))
    layer, (x, y) = renderer.rest_layer()
    shown = frames[-1].crop((x, y, x + layer.width, y + layer.height))
    solid = layer.getchannel("A").point(lambda value: 255 if value == 255 else 0)

    difference = ImageChops.difference(shown, layer.convert("RGB"))

    assert Image.composite(difference, Image.new("RGB", layer.size), solid).getbbox() is None


@pytest.mark.parametrize("motion", MOTIONS)
@pytest.mark.parametrize("effect", ["none", "dust"])
def test_the_subject_never_leaves_the_frame(motion: str, effect: str) -> None:
    renderer = _renderer()

    list(renderer.frames(_scene(motion=motion, effect=effect, duration=6_000)))

    assert renderer.report.outside_frame == 0
    assert all(
        left >= 0 and top >= 0 and right <= 640 and bottom <= 360
        for left, top, right, bottom in renderer.report.subject_boxes
    )


@pytest.mark.parametrize("effect", EFFECTS)
def test_every_effect_renders(effect: str) -> None:
    assert len(list(_renderer().frames(_scene(effect=effect, duration=500)))) == 6


def test_a_movement_event_moves_the_drawing_and_a_fact_keeps_it_gently_bobbing() -> None:
    renderer = _renderer()
    scene = _scene(
        _event("part", 0, 3_000, label="tai", boxes=EARS),
        _event("move", 3_000, 6_000, label="chạy", motion="travel"),
        duration=6_000,
        motion="travel",
    )

    list(renderer.frames(scene))
    boxes = renderer.report.subject_boxes

    held = boxes[6:30]
    assert len(set(held)) > 1  # the intact drawing gently bobs during the fact
    assert max(box[0] for box in held) == min(box[0] for box in held)
    assert 0 < max(box[1] for box in held) - min(box[1] for box in held) <= 3
    assert len(set(boxes[42:66])) > 5  # moving while the voice says it runs


@pytest.mark.parametrize(
    "event",
    [
        _event("name"),
        _event("part", label="tai", boxes=EARS),
        _event("count", label="chân", boxes=LEGS, count=4),
        _event("move", label="bay", motion="float"),
        _event("use", label="con hươu"),
        _event("change", label="con hươu"),
        _event("compare", label="con hươu"),
    ],
    ids=lambda event: event.template,
)
def test_every_template_draws_and_no_label_covers_what_is_taught(event: Event) -> None:
    picture = Image.new("RGBA", (200, 200), (60, 160, 90, 255))
    renderer = _renderer(pictures={"use": picture, "change": picture, "compare": picture})
    plain = list(_renderer().frames(_scene()))

    shown = list(renderer.frames(_scene(event)))

    if event.template == "name":
        assert all(ImageChops.difference(a, b).getbbox() is None
                   for a, b in zip(shown, plain, strict=True))
        assert renderer.report.rings == renderer.report.labels == 0
    else:
        assert shown[-8].tobytes() != plain[-8].tobytes()
        assert renderer.report.labels > 0
    assert renderer.report.label_over_taught == 0


@pytest.mark.parametrize(
    "event",
    [
        _event("name"),
        _event("count", label="chân", boxes=LEGS, count=4),
        _event("move", label="bay", motion="float"),
        _event("use", label="con hươu"),
    ],
    ids=lambda event: event.template,
)
def test_a_label_stays_off_the_whole_drawing_when_there_is_room(event: Event) -> None:
    renderer = _renderer()

    list(renderer.frames(_scene(event)))

    assert renderer.report.label_over_subject == 0


def test_the_camera_keeps_the_taught_part_above_the_captions() -> None:
    renderer = _renderer()

    list(renderer.frames(_scene(_event("part", label="chân", boxes=LEGS[:1]))))

    assert renderer.report.taught_under_captions == 0


def test_a_part_with_several_strokes_gets_one_ring() -> None:
    renderer = _renderer()

    list(renderer.frames(_scene(_event("part", label="chân", boxes=LEGS, end=1_500),
                                duration=1_500)))

    assert renderer.report.rings == renderer.report.frames


def test_a_taught_part_keeps_its_halo_ring_and_label(monkeypatch) -> None:
    event = _event("part", label="tai", boxes=EARS, end=1_500)
    scene = _scene(event, duration=1_500)
    renderer = _renderer()
    without_halo = _renderer()
    glow = without_halo._glow

    def transparent_glow(box):
        halo, pad = glow(box)
        return Image.new("RGBA", halo.size), pad

    monkeypatch.setattr(without_halo, "_glow", transparent_glow)
    shown = list(renderer.frames(scene))
    plain = list(without_halo.frames(scene))

    assert ImageChops.difference(shown[12], plain[12]).getbbox() is not None
    assert renderer.report.rings == renderer.report.frames
    assert renderer.report.labels == renderer.report.frames


def test_a_part_ring_goes_after_two_seconds() -> None:
    renderer = _renderer()
    event = _event("part", label="chân", boxes=LEGS, end=8_000)

    list(renderer.frames(_scene(event, duration=8_000)))

    assert 0 < renderer.report.rings <= 2 * 12 + 1


def test_a_picture_that_could_not_be_shown_draws_no_ring_around_the_whole_subject() -> None:
    renderer = _renderer()

    list(renderer.frames(_scene(_event("name", wanted="use"))))

    assert renderer.report.rings == 0 and renderer.report.labels == 0
    assert renderer.report.frames == 36 and renderer.report.outside_frame == 0


@pytest.mark.parametrize("box", [LEGS[0], LEGS[3], EARS[0]], ids=["left", "right", "top"])
def test_teaching_a_part_keeps_the_subject_at_its_original_scale(box) -> None:
    renderer = _renderer()

    list(renderer.frames(_scene(_event("part", label="chân", boxes=(box,)))))

    assert renderer.report.zoom == 1.0 and renderer.report.outside_frame == 0
    assert len({(right - left, bottom - top)
                for left, top, right, bottom in renderer.report.subject_boxes}) == 1


@pytest.mark.parametrize("boxes", [LEGS, EARS + ((0.2, 0.0, 0.4, 0.2),)], ids=["below", "above"])
def test_numbers_stand_in_one_row_outside_the_drawing(boxes) -> None:
    boxes = tuple(sorted(boxes))
    renderer = _renderer()

    list(renderer.frames(_scene(
        _event("count", label="chân", boxes=boxes, count=len(boxes), end=6_000), duration=6_000
    )))
    report = renderer.report
    places = [report.number_places[number] for number in range(1, len(boxes) + 1)]
    across = [x for x, _y in places]
    left, top, right, bottom = report.subject_boxes[-1]

    assert report.numbers_over_subject == 0 and len({y for _x, y in places}) == 1
    assert all(b - a >= 2 * report.number_radius for a, b in zip(across, across[1:], strict=False))
    assert all(y + report.number_radius <= top or y - report.number_radius >= bottom
               for _x, y in places)
    assert all(report.number_radius <= x <= 640 - report.number_radius for x, _y in places)
    assert all(y + report.number_radius <= 360 * 0.82 + 1 for _x, y in places)


def test_the_count_numbers_appear_one_after_another() -> None:
    renderer = _renderer()

    list(
        renderer.frames(
            _scene(_event("count", label="chân", boxes=LEGS, count=4, end=6_000), duration=6_000)
        )
    )

    assert renderer.report.numbers_shown == [1, 2, 3, 4]


def test_the_invitation_is_written_on_screen_during_its_window() -> None:
    scene = _scene(
        _event("count", 2_000, label="chân", boxes=LEGS, count=4), invitation=(500, 2_000)
    )
    renderer = _renderer()

    list(renderer.frames(scene))

    assert "Mình cùng đếm nhé" in renderer.report.texts


def test_frames_become_an_mp4_of_the_scene_length(tmp_path: Path) -> None:
    imageio_ffmpeg = pytest.importorskip("imageio_ffmpeg")
    renderer = _renderer()

    video = encode_mp4(
        renderer.frames(_scene(_event("name"), duration=2_000)),
        size=(640, 360),
        fps=12,
        executable=imageio_ffmpeg.get_ffmpeg_exe(),
    )
    target = tmp_path / "scene.mp4"
    target.write_bytes(video)
    frames, seconds = imageio_ffmpeg.count_frames_and_secs(str(target))

    assert frames == 24 and seconds == pytest.approx(2.0, abs=0.1)


def test_unmasked_dog_ear_and_nose_labels_track_the_head_above_subtitles(monkeypatch):
    from sketch2life.domain.layer_stage import Stage
    from sketch2life.infrastructure.story_video.layers.core.setting import setting_for

    pointers, pills = [], []
    draw_line = ImageDraw.ImageDraw.line
    draw_pill = ImageDraw.ImageDraw.rounded_rectangle

    def record_pointer(draw, xy, *args, **kwargs):
        if kwargs.get("fill") == (214, 100, 0) and len(xy) == 2:
            pointers.append(xy)
        return draw_line(draw, xy, *args, **kwargs)

    def record_pill(draw, xy, *args, **kwargs):
        if kwargs.get("outline") == (255, 188, 0):
            pills.append(xy)
        return draw_pill(draw, xy, *args, **kwargs)

    monkeypatch.setattr(ImageDraw.ImageDraw, "line", record_pointer)
    monkeypatch.setattr(ImageDraw.ImageDraw, "rounded_rectangle", record_pill)

    for facing in ("left", "right"):
        for part, action, count in (("tai", "cross", 2), ("mũi", "bob", 0)):
            pointers.clear()
            pills.clear()
            renderer = _renderer(facing=facing, masks=(), family="legs")
            setting = setting_for(Stage("garden", action=action), 1, renderer.size,
                                  key="dog", facing=facing)
            event = _event("count" if count else "part", label=part, count=count)
            for _ in renderer.frames(_scene(event), setting):
                pass

            boxes = renderer.report.subject_boxes
            assert len(set(boxes)) > 1
            assert len(pointers) == len(pills) == len(boxes)
            for (left, top, right, bottom), (start, end), (x0, y0, x1, y1) in zip(
                boxes, pointers, pills, strict=True
            ):
                wide, tall = right - left, bottom - top
                from_front = (end[0] - left if facing == "left" else right - end[0]) / wide
                if part == "tai":
                    assert 0.08 < from_front < 0.30
                    assert top <= end[1] <= top + 0.15 * tall
                    assert y1 <= top + 1
                else:
                    assert 0.0 <= from_front <= 0.5
                    assert top <= end[1] <= top + 0.65 * tall
                assert 0 <= x0 < x1 <= renderer.size[0]
                assert 0 <= y0 < y1 <= renderer.size[1] * 0.78
                assert abs(start[0] - end[0]) + abs(start[1] - end[1]) < 0.45 * tall

            full_width = pills[-1][2] - pills[-1][0]
            picture = renderer._subject
            renderer._subject = picture.resize((picture.width // 2, picture.height // 2))
            renderer.last_frame(_scene(event), setting)
            assert pills[-1][2] - pills[-1][0] == pytest.approx(full_width)


def test_stored_dog_labels_and_counts_hold_and_unlocated_ears_point_to_the_drawing(monkeypatch):
    from sketch2life.domain.layer_beats import scene_beats
    from sketch2life.domain.layer_scene import Subject, plan_scene

    # Reuse the spoken facts from story-check-8 with a short ear clause and no ear masks.
    legs = "Chó có bốn chân đứng thẳng."
    ears = "Chó có hai tai cụp."
    nose = "Chó có mũi đen."
    facts = [
        {"kind": "PART", "part": part, "text": text, "key_terms": [part]}
        for part, text in (("chân", legs), ("tai", ears), ("mũi", nose))
    ]
    subject = Subject("chó", parts={"chân": LEGS}, countable=frozenset({"chân"}))
    scene = plan_scene(
        beats=scene_beats(
            [(legs, 300, 1500), (ears, 1750, 3100), (nose, 4080, 5650)],
            facts, visible_parts=True,
        ),
        subject=subject, duration_ms=6400, age_months=60, is_first=False, is_last=False,
    )

    pointers = []
    draw_line = ImageDraw.ImageDraw.line

    def record_pointer(draw, xy, *args, **kwargs):
        if kwargs.get("fill") == (214, 100, 0) and len(xy) == 2:
            pointers.append(xy)
        return draw_line(draw, xy, *args, **kwargs)

    monkeypatch.setattr(ImageDraw.ImageDraw, "line", record_pointer)
    ear_event = scene.events[1]
    renderer = _renderer()
    renderer.last_frame(_scene(ear_event, duration=ear_event.end_ms))

    assert ear_event.count == 2 and not ear_event.boxes
    assert renderer.report.numbers_shown == [1, 2]
    assert pointers
    ((start_x, start_y), (end_x, end_y)), = pointers
    left, top, right, bottom = renderer.report.subject_boxes[-1]
    assert left <= start_x <= right
    assert start_y < top
    assert top <= end_y <= top + 0.15 * (bottom - top)
    assert max(start_y, end_y) < 360 * 0.78
    for event, sentence_end in zip(scene.events, (1500, 3100, 5650), strict=True):
        assert event.end_ms - event.start_ms >= 2000
        assert event.end_ms >= sentence_end
    assert all(a.end_ms <= b.start_ms for a, b in zip(scene.events, scene.events[1:], strict=False))


def test_first_entrance_fades_the_entire_drawing_at_once() -> None:
    from dataclasses import replace

    renderer = _renderer()
    scene = _scene(reveal=True)
    layer, (x, y) = renderer.rest_layer()
    solid = layer.getchannel("A").point(lambda value: 255 if value == 255 else 0)
    assert solid.getbbox()
    background = renderer.still(scene, 0)
    halfway = renderer.still(scene, 325)
    visible = renderer.still(replace(scene, reveal=False), 325)
    expected = Image.blend(background, visible, 0.5)
    box = (x, y, x + layer.width, y + layer.height)
    difference = ImageChops.difference(halfway.crop(box), expected.crop(box)).convert("L")
    assert difference.getextrema()[1] <= 1
    assert ImageChops.difference(background, visible).getbbox() is not None


def test_part_label_keeps_its_side_as_a_highlight_ring_extends_above_the_subject() -> None:
    renderer = _renderer()
    draw = ImageDraw.Draw(Image.new("RGB", renderer.size))
    shown = (52, 80, 360, 250)
    for top in (62, 56):
        tail = (268, top, 345, 162)
        ring = (250, top - 20, 364, 184)
        renderer._label(draw, "đuôi", tail, shown, spot=0, reserve=ring)

    assert renderer.report.label_spots == [0, 0]
    assert renderer.report.label_over_taught == 0


def test_part_label_size_is_independent_of_subject_scale_and_above_captions(monkeypatch):
    drawn = []
    def capture(self, draw, text, shown_text, free, font, box, pad):
        drawn.append((font, box, free))
    monkeypatch.setattr(LayerRenderer, "_draw_pill", capture)
    for scale in (0.58, 0.68, 1.0):
        renderer = LayerRenderer(_art(), size=(1280, 720), subject_scale=scale)
        renderer._part_pill(ImageDraw.Draw(Image.new("RGB", (1280, 720))), "body",
                            (500, 300, 700, 550), (500, 300), 0, 0)
    assert len({font.size for font, _, _ in drawn}) == 1
    assert drawn[0][1][3] - drawn[0][1][1] >= 28
    for _, _, (left, top, right, bottom) in drawn:
        assert 0 <= left < right <= 1280 and 0 <= top < bottom <= 720 * 0.78
