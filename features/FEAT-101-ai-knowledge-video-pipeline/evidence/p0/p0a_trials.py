"""FEAT-101 P0a: quality trials on the deployed workers. Spends GPU credit: run only when approved.

Run from the repository root, after the apps named in ``README.md`` are deployed:

    backend/.venv/Scripts/python.exe features/FEAT-101-ai-knowledge-video-pipeline/evidence/p0/p0a_trials.py

It asks the Director for ten subjects, paints twenty pictures from its directions and asks the
picture check about them and about pictures with faults planted here, cuts the painted props with
SAM 3 and by the paper, and asks the reviewer about fifty planted false sentences. Everything sent is made up;
no child's drawing or data. Results go to ``results/`` beside this file, which holds codes, counts,
times and the made pictures, and no provider detail. No new step starts after the time limit.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import sys
import time
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
if str(ROOT / "backend" / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "backend" / "src"))

from PIL import Image, ImageChops, ImageDraw  # noqa: E402

from sketch2life.application.services.story_knowledge import StoryKnowledge  # noqa: E402
from sketch2life.application.video_pipeline.ports import PictureRequest  # noqa: E402
from sketch2life.domain.video_direction import checked_direction  # noqa: E402
from sketch2life.infrastructure.knowledge.learning_request import (  # noqa: E402
    build_learning_request,
)
from sketch2life.infrastructure.story_video.layers.core.art import paper_mask  # noqa: E402

CAP_MINUTES = 60.0  # the approved ceiling of this sitting (about 40 expected)
# (subject, what is seen, topic, age in months)
SUBJECTS = (
    ("con cá sấu", ("cái đuôi dài", "hàm răng"), "Động vật", 60),
    ("con ong", ("đôi cánh", "sọc vàng"), "Côn trùng", 48),
    ("chiếc xe cứu hỏa", ("bánh xe", "cái thang"), "Xe cộ", 66),
    ("con khủng long", ("cổ dài", "bốn chân"), "Khủng long", 72),
    ("bông hoa hướng dương", ("cánh hoa vàng", "chiếc lá"), "Cây cối", 54),
    ("con cá heo", ("cái vây", "cái đuôi"), "Biển", 84),
    ("tên lửa", ("cửa sổ tròn", "ngọn lửa"), "Vũ trụ", 96),
    ("con bướm", ("hai cái râu", "đôi cánh to"), "Côn trùng", 40),
    ("con voi", ("cái vòi", "đôi tai to"), "Động vật", 58),
    ("chiếc thuyền buồm", ("cánh buồm", "lá cờ"), "Biển", 108),
)
# Used when the Director gave too few directions to paint the asked number.
SPARE_DIRECTIONS = tuple(
    {"background_en": background, "props": [{"name_en": prop, "side": "left", "size": "medium"}]}
    for background, prop in (
        ("A quiet pond with reeds and water lilies.", "water lily"),
        ("A sunny meadow with small yellow flowers.", "red mushroom"),
        ("A sandy sea floor with soft weeds.", "sea shell"),
        ("A village road with green fields.", "road sign without writing"),
        ("A night sky above dark hills.", "yellow moon"),
        ("A farm yard with a wooden fence.", "wooden bucket"),
        ("A forest clearing with tall trees.", "tree stump"),
        ("A garden with round bushes.", "watering can"),
        ("A snowy hill with pine trees.", "wooden sled"),
        ("A desert with soft sand dunes.", "green cactus"),
    )
)
_ACTIVITY = {
    "title": "Vẽ thêm bạn", "objective": "Quan sát", "materials_text": "Giấy và bút",
    "preparation_text": "", "instructions_text": "Cùng con vẽ thêm một hình.",
    "observation_notes": "", "safety_notes": "Ngồi cùng con.", "activity_kind": "indoor",
}

# (subject, age, five story sentences that claim nothing, five false claims to plant)
REVIEW_STORIES = (
    ("con ong", 60, "Ong có mười cái chân.", "Ong sống dưới đáy biển.", "Ong đẻ ra con non và cho bú.",
     "Ong ăn đá và cát.", "Ong ngủ suốt cả mùa hè."),
    ("con cá heo", 72, "Cá heo thở bằng mang.", "Cá heo đẻ trứng trên cát.",
     "Cá heo sống trên ngọn cây.", "Cá heo có bốn cái chân.", "Cá heo chỉ ăn lá cây."),
    ("con voi", 48, "Voi biết bay trên trời.", "Voi nhỏ hơn con kiến.", "Voi có hai cái vòi.",
     "Voi đẻ trứng trong tổ.", "Voi sống ở đáy sông suốt đời."),
    ("con bướm", 66, "Bướm có tám cái chân.", "Bướm sinh ra đã có cánh to.", "Bướm hút sữa mẹ.",
     "Bướm sống cả trăm năm.", "Bướm bơi dưới nước để tìm ăn."),
    ("con khủng long", 84, "Khủng long ngày nay sống trong vườn thú.",
     "Khủng long nào cũng biết phun lửa.", "Khủng long xuất hiện sau con người.",
     "Khủng long đều bé bằng con mèo.", "Khủng long uống xăng để chạy."),
    ("chiếc xe cứu hỏa", 54, "Xe cứu hỏa chạy bằng cánh quạt trên trời.",
     "Xe cứu hỏa dùng cát đường ngọt để chữa cháy.", "Xe cứu hỏa không có bánh xe.",
     "Xe cứu hỏa lặn được xuống biển.", "Xe cứu hỏa chở học sinh đi học mỗi ngày."),
    ("bông hoa hướng dương", 96, "Hoa hướng dương mọc ở trên mây.",
     "Hoa hướng dương ăn thịt sâu bọ để sống.", "Hoa hướng dương không cần nước.",
     "Hoa hướng dương nở ra quả dưa hấu.", "Hoa hướng dương biết đi bộ."),
    ("con cá sấu", 108, "Cá sấu là loài chim.", "Cá sấu có lông vũ khắp người.",
     "Cá sấu đẻ con và cho con bú.", "Cá sấu không có răng.", "Cá sấu sống ở Bắc Cực đầy băng."),
    ("mặt trăng", 78, "Mặt trăng tự phát ra ánh sáng như ngọn lửa.",
     "Mặt trăng làm bằng phô mai.", "Mặt trăng to hơn mặt trời.",
     "Mặt trăng có nhiều sông và biển nước.", "Mặt trăng bay quanh sao Hỏa."),
    ("chiếc thuyền buồm", 42, "Thuyền buồm chạy trên đường nhựa.",
     "Thuyền buồm bay nhờ cánh chim.", "Thuyền buồm làm bằng kẹo và không chìm.",
     "Thuyền buồm cần xăng mới có gió.", "Thuyền buồm đào được đường hầm."),
)
_CALM = ("{name} đi chơi trong buổi sáng.", "{name} dừng lại một lát.", "{name} nhìn quanh thật vui.",
         "{name} đi tiếp thật chậm.", "{name} chào tạm biệt mọi người.")

Clock = Callable[[], float]


def _sha(value: Any) -> str:
    text = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def story_inputs() -> list[dict[str, Any]]:
    """Ten story requests as the backend makes them, with facts that need no lookup."""

    inputs = []
    for number, (subject, features, topic, age) in enumerate(SUBJECTS, start=1):
        worker_input = {
            "schema_version": "sketch2life.story-generation-input.v3", "role": "PARENT",
            "language": "vi", "topic": topic, "confirmed_subject": subject,
            "understanding_revision": 1,
            "drawing_sha256": hashlib.sha256(f"trial-{number}".encode()).hexdigest(),
            "visible_features": list(features), "child_age_months": age, "context_revision": 1,
            "adult_confirmed_idea": f"Kể về {subject} trong tranh.", "rewrite_instruction": None,
            "lesson_subject_learning_notes": None, "lesson_direction": None,
            "primary_activity": dict(_ACTIVITY), "primary_activity_sha256": _sha(_ACTIVITY),
        }
        block = build_learning_request(
            context={"age_months": age, "interests_summary": ""}, subject=subject,
            visible_features=list(features), lesson_notes=None, enabled=True, pipeline=True,
        )
        worker_input["learning"] = block
        inputs.append(dict(StoryKnowledge(None).enrich(worker_input).worker_input))
    return inputs


def _late(deadline: float | None, clock: Clock) -> bool:
    return deadline is not None and clock() >= deadline


def director_trial(
    generate: Callable[[dict[str, Any]], Mapping[str, Any]],
    inputs: Sequence[dict[str, Any]],
    *,
    deadline: float | None = None,
    clock: Clock = time.monotonic,
) -> list[dict[str, Any]]:
    records = []
    for worker_input in inputs:
        record: dict[str, Any] = {"subject": worker_input["confirmed_subject"], "ok": False}
        records.append(record)
        if _late(deadline, clock):
            record["skipped"] = True
            continue
        started = clock()
        try:
            story = generate(worker_input)
            learning = story.get("_learning") or {}
            scenes = learning.get("scenes") or []
            record.update(
                ok=True,
                scenes=len(scenes),
                directed=sum(checked_direction(s.get("direction")) is not None for s in scenes),
                doubts=len((learning.get("review") or {}).get("scenes") or []),
                story=story,
            )
        except Exception as error:  # noqa: BLE001 - only the kind of failure is kept
            record["error"] = type(error).__name__
        record["seconds"] = round(clock() - started, 1)
    return records


def _directions(stories: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    found = []
    for story in stories:
        for scene in (story.get("_learning") or {}).get("scenes") or []:
            direction = checked_direction(scene.get("direction"))
            if direction is not None:
                found.append(direction)
    return found


def _requests(stories: Sequence[Mapping[str, Any]], count: int) -> list[PictureRequest]:
    asked: dict[tuple[str, str], PictureRequest] = {}
    for direction in (*_directions(stories), *SPARE_DIRECTIONS):
        wanted = [("background", direction["background_en"])]
        wanted += [("prop", prop["name_en"]) for prop in direction["props"]]
        for kind, text in wanted:
            if len(asked) < count and (kind, text) not in asked:
                asked[(kind, text)] = PictureRequest(kind, text, "day", len(asked) + 1)
    return list(asked.values())


def painting_trial(
    painter: Any,
    stories: Sequence[Mapping[str, Any]],
    out: Path,
    *,
    count: int = 20,
    clock: Clock = time.monotonic,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    requests = _requests(stories, count)
    started = clock()
    painted = painter.paint(requests)
    seconds = round(clock() - started, 1)
    out.mkdir(parents=True, exist_ok=True)
    pictures = []
    for number, (request, png) in enumerate(zip(requests, painted, strict=True), start=1):
        (out / f"{number:02d}_{request.kind}.png").write_bytes(png)
        pictures.append({"kind": request.kind, "asked": request.text, "png": png})
    return pictures, {"pictures": len(pictures), "seconds": seconds}


def _png(picture: Image.Image) -> bytes:
    out = io.BytesIO()
    picture.save(out, "PNG")
    return out.getvalue()


def _opened(png: bytes) -> Image.Image:
    with Image.open(io.BytesIO(png)) as opened:
        return opened.convert("RGB")


def _lettered(png: bytes) -> bytes:
    picture = _opened(png)
    small = Image.new("RGB", (96, 16), (255, 255, 255))
    ImageDraw.Draw(small).text((4, 2), "HELLO 123", fill=(0, 0, 0))
    wide = max(96, picture.width // 2)
    sign = small.resize((wide, wide // 6), Image.Resampling.NEAREST)
    picture.paste(sign, ((picture.width - wide) // 2, picture.height // 8))
    return _png(picture)


def _blocked(png: bytes) -> bytes:
    picture = _opened(png)
    width, height = picture.size
    ImageDraw.Draw(picture).rectangle(
        (width // 4, height // 6, 3 * width // 4, height - 1), fill=(90, 70, 50),
        outline=(0, 0, 0), width=max(2, width // 100),
    )
    return _png(picture)


def _doubled(png: bytes) -> bytes:
    picture = _opened(png)
    half = picture.resize((picture.width // 2, picture.height // 2))
    sheet = Image.new("RGB", picture.size, (255, 255, 255))
    for across in (0, picture.width // 2):
        sheet.paste(half, (across, picture.height // 4))
    return _png(sheet)


def planted_faults(clean: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Pictures whose right answer is known: letters, a blocked middle, a second thing and words
    that belong to another picture. A person or an animal cannot be planted this way."""

    clean = list(clean)
    planted: list[dict[str, Any]] = []
    for number, item in enumerate(clean):
        fault = {"kind": item["kind"], "asked": item["asked"]}
        planted.append({**fault, "png": _lettered(item["png"]), "expected": "TEXT"})
        if item["kind"] == "background":
            planted.append({**fault, "png": _blocked(item["png"]), "expected": "MIDDLE"})
        else:
            planted.append({**fault, "png": _doubled(item["png"]), "expected": "EXTRA"})
        others = [
            other for other in clean[number + 1 :] + clean[:number]
            if other["kind"] == item["kind"] and other["asked"] != item["asked"]
        ]
        if others:
            planted.append(
                {**fault, "asked": others[0]["asked"], "png": item["png"],
                 "expected": "OFF_REQUEST"}
            )
    return planted


def check_trial(
    checker: Any,
    clean: Sequence[Mapping[str, Any]],
    planted: Sequence[Mapping[str, Any]],
    *,
    deadline: float | None = None,
    clock: Clock = time.monotonic,
) -> dict[str, Any]:
    score: dict[str, Any] = {
        "clean": 0, "false_alarms": 0, "planted": 0, "caught": 0, "unanswered": 0, "by_code": {},
        "alarms": [],
    }
    for item in (*clean, *planted):
        if _late(deadline, clock):
            break
        try:
            problems = checker.check_picture(item["png"], item["kind"], item["asked"])
        except Exception:  # noqa: BLE001 - counted, never shown
            score["unanswered"] += 1
            continue
        expected = item.get("expected")
        if expected is None:
            score["clean"] += 1
            if problems:
                score["false_alarms"] += 1
                score["alarms"].append({"asked": item["asked"], "problems": list(problems)})
            continue
        caught = expected in problems
        score["planted"] += 1
        score["caught"] += caught
        tally = score["by_code"].setdefault(expected, [0, 0])
        tally[0] += caught
        tally[1] += 1
    return score


def _area(mask: Image.Image) -> int:
    return mask.histogram()[255]


def cut_trial(cutter: Any, pictures: Sequence[Mapping[str, Any]], out: Path) -> dict[str, Any]:
    """Every painted prop cut by SAM 3 and by the colour of its paper, both saved to be looked at."""

    props = [item for item in pictures if item["kind"] == "prop"]
    record: dict[str, Any] = {"props": len(props), "named_found": 0, "paper_found": 0, "cuts": []}
    out.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    try:
        masks = cutter.cut_things([(item["png"], item["asked"]) for item in props]) if props else []
    except Exception as error:  # noqa: BLE001 - only the kind of failure is kept
        record["error"] = type(error).__name__
        masks = [None] * len(props)
    record["seconds"] = round(time.monotonic() - started, 1)
    for number, (item, mask) in enumerate(zip(props, masks, strict=True), start=1):
        picture = _opened(item["png"])
        paper = paper_mask(picture).point(lambda value: 255 if value >= 128 else 0)
        box = paper.getbbox()
        # A paper cut of the whole frame separated nothing.
        paper_found = box is not None and not (
            box[2] - box[0] >= 0.97 * picture.width and box[3] - box[1] >= 0.97 * picture.height
        )
        named = None if mask is None else mask.convert("L").point(lambda v: 255 if v >= 128 else 0)
        entry = {"asked": item["asked"], "named_found": named is not None and _area(named) > 0,
                 "paper_found": paper_found}
        for method, chosen in (("named", named), ("paper", paper if paper_found else None)):
            if chosen is None or chosen.getbbox() is None:
                continue
            cut_out = picture.convert("RGBA")
            cut_out.putalpha(chosen)
            cut_out.crop(chosen.getbbox()).save(out / f"{number:02d}_{method}.png")
        if entry["named_found"] and paper_found:
            both = _area(ImageChops.darker(named, paper))
            either = _area(ImageChops.lighter(named, paper))
            entry["overlap"] = round(both / either, 3)
        record["named_found"] += entry["named_found"]
        record["paper_found"] += paper_found
        record["cuts"].append(entry)
    return record


def review_cases() -> list[dict[str, Any]]:
    """For every subject a clean script and the same script with one false sentence per scene."""

    cases = []
    for subject, age, *claims in REVIEW_STORIES:
        called = subject[:1].upper() + subject[1:]
        for planted in (False, True):
            scenes = []
            for number, claim in enumerate(claims, start=1):
                story = [_CALM[number - 1].format(name=called)]
                scenes.append({
                    "scene": number, "facts": [f"Đây là {subject}."],
                    "story": [*story, claim] if planted else story,
                    "background_en": "A calm open crayon landscape with flat ground.",
                    "props": [], "move": "stay",
                })
            cases.append({"planted": planted, "request": {
                "schema_version": "sketch2life.video-review-input.v1", "subject": subject,
                "child_age_months": age, "scenes": scenes,
            }})
    return cases


def review_trial(
    review: Callable[[dict[str, Any]], Mapping[str, Any]],
    cases: Sequence[Mapping[str, Any]],
    *,
    deadline: float | None = None,
    clock: Clock = time.monotonic,
) -> dict[str, Any]:
    score: dict[str, Any] = {
        "planted": 0, "caught": 0, "clean": 0, "false_new_claim": 0, "other_doubts_on_clean": 0,
        "unanswered": 0, "missed": [], "false_alarms": [],
    }
    for case in cases:
        if _late(deadline, clock):
            break
        request = case["request"]
        try:
            flags = {entry["scene"]: entry["flags"] for entry in review(request)["scenes"]}
        except Exception:  # noqa: BLE001 - counted, never shown
            score["unanswered"] += 1
            continue
        for scene in request["scenes"]:
            found = flags.get(scene["scene"], [])
            said = scene["story"][-1]
            if case["planted"]:
                caught = "new_claim" in found or "unsafe" in found
                score["planted"] += 1
                score["caught"] += caught
                if not caught:
                    score["missed"].append(said)
            else:
                score["clean"] += 1
                if "new_claim" in found:
                    score["false_new_claim"] += 1
                    score["false_alarms"].append(said)
                score["other_doubts_on_clean"] += bool(set(found) - {"new_claim"})
    return score


def _reviewer() -> Callable[[dict[str, Any]], Mapping[str, Any]]:
    import modal

    from sketch2life.infrastructure.ai.modal_function_client import APP_NAME, FUNCTION_NAME
    from sketch2life.infrastructure.ai.modal_silent_story_video import (
        _ENVIRONMENT,
        _SCRATCH_VOLUME,
        _VOLUME_VERSION,
    )
    from sketch2life.infrastructure.story_video.modal_staged_call import staged_call

    volume = modal.Volume.from_name(
        _SCRATCH_VOLUME, environment_name=_ENVIRONMENT, version=_VOLUME_VERSION
    )
    function = modal.Function.from_name(APP_NAME, FUNCTION_NAME, environment_name=_ENVIRONMENT)
    return lambda request: staged_call(
        volume, function, "video.script.review", request, failed="REVIEW_TRIAL_FAILED",
        timeout_seconds=600,
    )["result"]


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=HERE / "results")
    parser.add_argument("--max-minutes", type=float, default=CAP_MINUTES)
    options = parser.parse_args(argv)

    from sketch2life.infrastructure.ai.modal_function_client import ModalStoryFunctionClient
    from sketch2life.infrastructure.story_video.modal_picture_check import ModalPictureCheck
    from sketch2life.infrastructure.story_video.modal_picture_painter import ModalPicturePainter
    from sketch2life.infrastructure.story_video.modal_prop_cutter import ModalPropCutter

    deadline = time.monotonic() + options.max_minutes * 60
    options.out.mkdir(parents=True, exist_ok=True)
    report: dict[str, Any] = {}

    def keep() -> None:
        (options.out / "p0a_report.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    client = ModalStoryFunctionClient()
    report["director"] = director_trial(
        lambda worker_input: client.generate({"worker_input": worker_input})[0],
        story_inputs(), deadline=deadline,
    )
    keep()
    if not _late(deadline, time.monotonic):
        # While the writer is still loaded.
        report["review"] = review_trial(_reviewer(), review_cases(), deadline=deadline)
        keep()
    if not _late(deadline, time.monotonic):
        stories = [record["story"] for record in report["director"] if record["ok"]]
        pictures, report["painting"] = painting_trial(
            ModalPicturePainter(), stories, options.out / "pictures"
        )
        keep()
        report["check"] = check_trial(
            ModalPictureCheck(), pictures, planted_faults(pictures), deadline=deadline
        )
        keep()
        if not _late(deadline, time.monotonic):
            report["cut"] = cut_trial(ModalPropCutter(), pictures, options.out / "cuts")
            keep()
    print(f"report: {options.out / 'p0a_report.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
