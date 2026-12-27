"""A four-legged drawing through a whole story: it walks in, shows its legs, lies down, looks round
and wags, then goes home. Nothing of the place may show inside it, nothing of it may be cut off,
the parts the words name must be seen to move, and going home must leave the picture.
"""

from __future__ import annotations

import hashlib
import io
import math
from collections import deque
from functools import cache

import pytest
from PIL import Image, ImageDraw

from sketch2life.application.video_pipeline.ports import (
    ScenePrepJob,
    SceneRenderJob,
    VideoPipelineError,
)
from sketch2life.application.video_pipeline.video_plan import ScenePlan
from sketch2life.domain.layer_beats import scene_beats, scene_facts
from sketch2life.domain.layer_scene import Beat
from sketch2life.domain.layer_stage import departs, scene_words
from sketch2life.domain.video_direction import checked_direction
from sketch2life.infrastructure.story_video.layers.core.cutout import (
    ground_pockets,
    without_ground_pockets,
)
from sketch2life.infrastructure.story_video.layers.core.painted import PictureStudio, ScenePictures
from sketch2life.infrastructure.story_video.layers.scene.engine import (
    FPS,
    LayersScenePreparation,
    LayersSceneRenderer,
)
from sketch2life.infrastructure.story_video.layers.scene.gestures import (
    amount_at,
    gesture_spans,
    gestures_of,
    look_at,
)
from sketch2life.infrastructure.story_video.modal_part_reading import PartReading

pytestmark = pytest.mark.usefixtures("without_opening")

_SIZE = (640, 360)
# One flat colour, so any of it inside the animal is plain to see; light, so that the drawing
# gets no pale backing.
_PLACE = (170, 205, 255)
_PAPER, _LINE = (232, 232, 236), (20, 20, 20)
_BODY, _LEG, _TAIL, _HEAD = (232, 140, 40), (150, 60, 30), (60, 150, 60), (160, 70, 170)
_SCENE_FRAMES = 6 * FPS
_SAID = (700, 4300)
_NARRATIONS = (
    "Mèo Mướp bước vào khu vườn.",
    "Chú mèo có bốn cái chân.",
    "Mướp nằm xuống nghỉ ngơi trên cỏ.",
    "Mướp ngó quanh rồi ngoe nguẩy cái đuôi.",
    "Mướp tạm biệt khu vườn và đi về nhà.",
)

# body, head, tail (a polygon) and the legs' left edges, top, width and foot line on 600 x 450
_TALL = {
    "body": (190, 184, 462, 306), "head": (86, 92, 240, 274),
    "tail": ((440, 215), (478, 90), (522, 84), (500, 150), (470, 258)),
    "legs": (202, 255, 352, 405), "leg_top": 285, "leg_width": 44, "feet": 390,
}
_LONG = {
    "body": (150, 200, 500, 300), "head": (60, 130, 200, 270),
    "tail": ((480, 222), (560, 150), (590, 160), (575, 200), (500, 262)),
    "legs": (170, 225, 400, 448), "leg_top": 282, "leg_width": 34, "feet": 345,
}
_SHAPES = {"tall": _TALL, "long": _LONG}
# The least the end of the tail and the top of the head go from side to side, in body lengths.
_TAIL_SWEEP, _HEAD_SWEEP = 0.25, 0.03


def _drawing(shape: dict) -> Image.Image:
    paper = Image.new("RGB", (600, 450), _PAPER)
    draw = ImageDraw.Draw(paper)
    for left in shape["legs"]:
        draw.rectangle(
            (left, shape["leg_top"], left + shape["leg_width"], shape["feet"]),
            fill=_LEG, outline=_LINE, width=5,
        )
    draw.polygon(shape["tail"], fill=_TAIL, outline=_LINE, width=5)
    draw.ellipse(shape["body"], fill=_BODY, outline=_LINE, width=5)
    draw.ellipse(shape["head"], fill=_HEAD, outline=_LINE, width=5)
    return paper


def _boxes(shape: dict) -> tuple[tuple[str, tuple[int, int, int, int]], ...]:
    xs, ys = [x for x, _ in shape["tail"]], [y for _, y in shape["tail"]]
    legs = tuple(
        ("leg", (left, shape["leg_top"], left + shape["leg_width"], shape["feet"]))
        for left in shape["legs"]
    )
    return (
        *legs, ("tail", (min(xs), min(ys), max(xs), max(ys))),
        ("head", shape["head"]), ("body", shape["body"]),
    )


class _HandReader:
    """The parts as marked on the drawing: no reading model is asked."""

    def __init__(self, shape: dict) -> None:
        self._shape = shape

    def read(self, crop_png: bytes) -> PartReading:
        def ink(image: Image.Image):
            return image.convert("L").point(lambda value: 255 if value < 225 else 0).getbbox()

        crop = Image.open(io.BytesIO(crop_png))
        whole, part = ink(_drawing(self._shape)), ink(crop)
        dx, dy = whole[0] - part[0], whole[1] - part[1]

        def share(value: float, moved: float, size: float) -> float:
            return min(max((value - moved) / size, 0.0), 1.0)

        return PartReading("legs", "left", tuple(
            (name, (share(a, dx, crop.width), share(b, dy, crop.height),
                    share(c, dx, crop.width), share(d, dy, crop.height)))
            for name, (a, b, c, d) in _boxes(self._shape)
        ))


class _NoCutter:
    """No cutting model answers: the legs and the tail are cut from the marked boxes."""

    def candidates(self, crop, boxes, window):
        raise VideoPipelineError("VIDEO_PARTS_CUT_FAILED")


class _FlatPlace(PictureStudio):
    def __init__(self) -> None:  # nothing is painted: no painter and no checker
        self._library = None

    def ahead(self, drawing_sha256, direction, light, subject=None):
        return None

    def scenes(self, jobs, subject=None):
        return [ScenePictures(Image.new("RGB", (1280, 720), _PLACE)) for _ in jobs]

    def drawn(self, jobs, subject=None):
        return self.scenes(jobs)


def _near(pixel: tuple[int, int, int], colour: tuple[int, int, int], within: int = 60) -> bool:
    return sum(abs(a - b) for a, b in zip(pixel, colour, strict=True)) < within


def _is_place(pixel: tuple[int, int, int]) -> bool:
    # The shadow under the feet is the place too, only darker.
    return pixel[2] > pixel[0] + 40 and pixel[2] > pixel[1] + 30


def _count(frame: Image.Image, colour: tuple[int, int, int]) -> int:
    return sum(1 for pixel in frame.getdata() if _near(pixel, colour))


def _middle(frame: Image.Image, colour: tuple[int, int, int]) -> tuple[float, float] | None:
    width = frame.width
    found = [number for number, pixel in enumerate(frame.getdata()) if _near(pixel, colour)]
    if not found:
        return None
    return (sum(n % width for n in found) / len(found), sum(n // width for n in found) / len(found))


def _tip(frame: Image.Image, colour: tuple[int, int, int]) -> tuple[float, float] | None:
    """The middle of the highest tenth of a part: the end of a raised tail."""

    width = frame.width
    found = [number for number, pixel in enumerate(frame.getdata()) if _near(pixel, colour)]
    if not found:
        return None
    top = found[: max(1, len(found) // 10)]
    return (sum(n % width for n in top) / len(top), sum(n // width for n in top) / len(top))


def _blobs(marked: list[bool], width: int, *, open_edge: bool) -> int:
    """The largest joined patch of marked pixels; with ``open_edge`` the patches that reach the
    edge of the picture are left out, so only what is shut in on every side counts.
    """

    height = len(marked) // width
    seen = [False] * len(marked)
    largest = 0
    for first, wanted in enumerate(marked):
        if not wanted or seen[first]:
            continue
        seen[first] = True
        queue, size, edge = deque([first]), 0, False
        while queue:
            at = queue.popleft()
            size += 1
            x, y = at % width, at // width
            edge = edge or x in (0, width - 1) or y in (0, height - 1)
            for near in (at - 1 if x else -1, at + 1 if x < width - 1 else -1,
                         at - width if y else -1, at + width if y < height - 1 else -1):
                if near >= 0 and marked[near] and not seen[near]:
                    seen[near] = True
                    queue.append(near)
        if not (open_edge and edge):
            largest = max(largest, size)
    return largest


def _paper_patch(frame: Image.Image) -> int:
    """The largest patch of the drawing's paper still in the picture: a slit between two legs."""

    return _blobs([_near(pixel, _PAPER) for pixel in frame.getdata()], frame.width, open_edge=False)


def _shut_in(frame: Image.Image) -> int:
    """The largest patch of the place shut in on every side by the animal."""

    return _blobs([_is_place(pixel) for pixel in frame.getdata()], frame.width, open_edge=True)


def _aside(frame: Image.Image, colour: tuple[int, int, int]) -> float | None:
    """How far the end of a part is to the side of the body's middle, in body lengths: the same
    whatever the size the animal is shown at.
    """

    end, body = _tip(frame, colour), _middle(frame, _BODY)
    if end is None or body is None:
        return None
    return (end[0] - body[0]) / math.sqrt(_count(frame, _BODY))


@cache
def _story(name: str, hide_text: bool = True):
    """Every frame of the five scenes, by scene, and each scene's render report."""

    shape = _SHAPES[name]
    drawing = _drawing(shape)
    out = io.BytesIO()
    drawing.save(out, "PNG")
    direction = {"background_en": "A sunny garden with green grass.", "props": []}
    learning = {
        "scenes": [
            {"scene_index": index, "narration": said, "direction": direction}
            for index, said in enumerate(_NARRATIONS, start=1)
        ],
        "facts": [{"id": "f1", "kind": "PART", "part": "chân", "text": "Chú mèo có bốn cái chân.",
                   "key_terms": ["bốn cái chân"]}],
    }
    learning["scenes"][1]["fact_id"] = "f1"
    words = scene_words(learning)
    plans = [
        ScenePlan(index, str(index), (index - 1) * _SCENE_FRAMES, _SCENE_FRAMES, 0, index,
                  "", "", "", (), (), (), ())
        for index in range(1, len(_NARRATIONS) + 1)
    ]
    preparation = LayersScenePreparation(
        reader=_HandReader(shape), cutter=_NoCutter(), studio=_FlatPlace(), size=_SIZE,
    )
    prepared = preparation.prepare_many([
        ScenePrepJob(
            scene=plan, drawing_sha256=hashlib.sha256(out.getvalue()).hexdigest(),
            subject_labels={"main": "con mèo"}, subject_boxes={"main": (1, 1, 19, 19)},
            main_entity_id="main", drawing_png=out.getvalue(),
            direction=checked_direction(direction), light="day",
        )
        for plan in plans
    ])
    jobs = [
        SceneRenderJob(
            scene=plan, keyframe_png=item.keyframe_png, scene_count=len(plans),
            beats=scene_beats(
                [(said, *_SAID)], scene_facts(learning, plan.index), visible_parts=True,
            ),
            age_months=60, layers=item.layers, words=words,
        )
        for plan, item, said in zip(plans, prepared, _NARRATIONS, strict=True)
    ]
    renderer = LayersSceneRenderer()
    frames, reports = {}, {}
    for job in renderer._prepare_crossings(jobs):
        inner, made = renderer.frames_of(job, hide_text=hide_text)
        frames[job.scene.index] = [frame.convert("RGB") for frame in made]
        reports[job.scene.index] = inner.report
    return frames, reports


def _at(name: str, scene: int, seconds: float) -> Image.Image:
    return _story(name)[0][scene][round(seconds * FPS)]


_STILL = ((2, 3.0), (3, 3.5), (4, 2.6), (4, 3.4))  # standing, lying, looking round, wagging
_WALKING = ((1, 0.5), (3, 0.6), (5, 4.6))


@pytest.mark.parametrize("name", sorted(_SHAPES))
def test_no_paper_and_none_of_the_place_shows_inside_the_animal(name: str) -> None:
    frames, _ = _story(name)
    for scene, seconds in (*_STILL, *_WALKING):
        # A corner of an outline may keep a speck of paper; a slit between legs is far larger.
        assert _paper_patch(frames[scene][round(seconds * FPS)]) <= 40, (scene, seconds)
    for scene, seconds in _STILL:
        assert _shut_in(frames[scene][round(seconds * FPS)]) <= 12, (scene, seconds)


@pytest.mark.parametrize("name", sorted(_SHAPES))
def test_lying_down_folds_the_legs_and_cuts_nothing_off(name: str) -> None:
    standing, lying = _at(name, 2, 3.0), _at(name, 3, 3.5)
    # The legs are still there, folded under the body, and so is all the rest.
    assert _count(lying, _LEG) >= 0.7 * _count(standing, _LEG)
    for part in (_BODY, _HEAD, _TAIL):
        assert _count(lying, part) >= 0.9 * _count(standing, part)
    # It does not rise; on legs long enough to fold under it, it comes down.
    low, high = _middle(lying, _HEAD), _middle(standing, _HEAD)
    assert low is not None and high is not None and low[1] >= high[1] - 2
    if name == "tall":
        assert low[1] >= high[1] + 0.012 * _SIZE[1]


@pytest.mark.parametrize("name", sorted(_SHAPES))
def test_the_tail_and_the_head_move_when_the_words_say_so(name: str) -> None:
    frames, _ = _story(name)
    told = frames[4][round(1.9 * FPS):round(4.2 * FPS):2]
    quiet = frames[2][round(1.9 * FPS):round(4.2 * FPS):2]

    def sweep(shots: list[Image.Image], colour: tuple[int, int, int]) -> float:
        places = [_aside(shot, colour) for shot in shots]
        assert all(place is not None for place in places)
        return max(places) - min(places)

    assert sweep(told, _TAIL) >= _TAIL_SWEEP and sweep(told, _TAIL) >= 2 * sweep(quiet, _TAIL)
    assert sweep(told, _HEAD) >= _HEAD_SWEEP and sweep(told, _HEAD) >= 2 * sweep(quiet, _HEAD)


@pytest.mark.parametrize("name", sorted(_SHAPES))
def test_going_home_walks_off_and_ends_whole_in_the_picture(name: str) -> None:
    frames, _ = _story(name)
    # It walks in over the edge of the still picture at the cut: the scene's first frames may
    # hold no body yet, so it is measured from where it is first all there.
    last = frames[5][-1]
    first = next(
        frame for frame in frames[5]
        if _count(frame, _BODY) >= 0.9 * _count(last, _BODY)
    )
    # The story does not end on an empty picture: it stops by the side of it, head and all.
    for part in (_BODY, _HEAD, _LEG, _TAIL):
        assert _count(last, part) >= 0.9 * _count(first, part), part
    # It walked on its way to get there.
    start, end = _middle(first, _BODY), _middle(last, _BODY)
    assert start is not None and end is not None and end[0] < start[0] - 0.05 * _SIZE[0]


@pytest.mark.parametrize("name", sorted(_SHAPES))
def test_the_word_for_the_legs_stands_next_to_the_legs(name: str) -> None:
    _, reports = _story(name, hide_text=False)
    gap = reports[2].leg_word_gap
    # The tail reaches far beyond the legs; the word does not go out there with it.
    assert gap is not None and gap <= 0.03 * _SIZE[0]


def _cut_with_a_pocket() -> Image.Image:
    """A coloured animal as it comes out of the cut when two legs stand close: the paper between
    them, open at the soles, came along as if it were body. Its belly has a white patch closed in
    by a line, and one eye.
    """

    picture = Image.new("RGBA", (400, 300), (*_PAPER, 0))
    draw = ImageDraw.Draw(picture)
    draw.ellipse((40, 40, 360, 180), fill=(*_BODY, 255), outline=(*_LINE, 255), width=5)
    draw.rectangle((110, 150, 150, 280), fill=(*_LEG, 255), outline=(*_LINE, 255), width=5)
    draw.rectangle((180, 150, 220, 280), fill=(*_LEG, 255), outline=(*_LINE, 255), width=5)
    draw.rectangle((151, 178, 179, 280), fill=(*_PAPER, 255))  # the pocket, no line at the soles
    draw.ellipse((240, 80, 300, 130), fill=(*_PAPER, 255), outline=(*_LINE, 255), width=4)
    draw.ellipse((70, 80, 90, 100), fill=(*_PAPER, 255), outline=(*_LINE, 255), width=3)
    return picture


def test_paper_between_two_legs_that_is_open_to_the_ground_is_not_part_of_the_animal() -> None:
    cut = _cut_with_a_pocket()
    found = ground_pockets(cut, _PAPER).getbbox()
    assert found is not None and found[0] >= 148 and found[2] <= 182 and found[1] >= 170
    cleared = without_ground_pockets(cut, _PAPER).getchannel("A")
    assert cleared.getpixel((165, 240)) == 0 and cleared.getpixel((165, 200)) == 0
    # The legs beside it, the white belly patch and the eye are the child's and stay.
    for kept in ((130, 240), (200, 240), (270, 105), (80, 90), (200, 100)):
        assert cleared.getpixel(kept) == 255


def test_an_animal_without_such_a_pocket_is_left_as_it_is() -> None:
    cut = _cut_with_a_pocket()
    ImageDraw.Draw(cut).rectangle((151, 178, 179, 280), fill=(*_PAPER, 0))
    assert without_ground_pockets(cut, _PAPER) is cut


def test_one_clause_can_tell_a_look_and_then_a_wag() -> None:
    assert gestures_of("Mướp ngó quanh rồi ngoe nguẩy cái đuôi.") == ("look", "wag")
    assert gestures_of("Mướp nằm xuống nghỉ ngơi trên cỏ.") == ("lie",)
    assert gestures_of("Mướp bước vào khu vườn.") == ()
    spans = gesture_spans((Beat("Mướp ngó quanh rồi ngoe nguẩy cái đuôi.", 700, 4300),), 6000)
    assert [name for _, _, name in spans] == ["look", "wag"]
    (look_start, look_end, _), (wag_start, wag_end, _) = spans
    assert look_end <= wag_start and wag_end - wag_start >= 1200 and look_end - look_start >= 1200
    middle = (wag_start + wag_end) / 2
    assert amount_at(spans, middle, "wag") > 0.9 and amount_at(spans, middle, "look") < 0.1
    turned = [look_at(spans, ms) for ms in range(look_start, look_end, 40)]
    # The head goes to one side and then to the other, far enough to be seen.
    assert max(turned) >= 8 and min(turned) <= -8
    assert look_at(spans, look_start - 400) == 0
    assert look_at(spans, middle) == pytest.approx(0, abs=1)


@pytest.mark.parametrize(("said", "leaves"), [
    ("Mướp tạm biệt khu vườn và đi về nhà.", True),
    ("Bướm Phấp chào khu vườn rồi bay về.", True),
    ("Mướp đi về phía ngôi nhà.", False),
    ("Mướp nằm ngủ trong vườn.", False),
])
def test_saying_goodbye_and_going_home_is_a_departure(said: str, leaves: bool) -> None:
    assert departs(said) is leaves
