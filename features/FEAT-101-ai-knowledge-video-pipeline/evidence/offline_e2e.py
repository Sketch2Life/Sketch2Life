"""FEAT-101: the whole pipeline once, on this computer, with stand-ins for every model.

    backend/.venv/Scripts/python.exe features/FEAT-101-ai-knowledge-video-pipeline/evidence/offline_e2e.py

Real code: knowledge lookup and its two checks, the learning request, the worker's director, review
and story parsing, the backend's story checks, the adult's view, the video source, planning, picture
painting gates, the layers renderer in six processes, narration checks, FFmpeg assembly, captions and
the technical check. Stand-ins: the encyclopedia page and the model answers (written here), pictures
drawn by code in place of FLUX, a tone in place of the voice, no part cutting. The video therefore
shows that the parts fit together; it says nothing about what the real models will write or paint.
The drawing is the FEAT-099 test painting of a bee, not a child's. ``ffprobe`` runs from the local
``sketch2life-video-worker`` image.
"""

from __future__ import annotations

import hashlib
import io
import json
import math
import struct
import subprocess
import sys
import time
import wave
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "backend" / "src"))
sys.path.insert(0, str(ROOT / "deployment" / "modal" / "srs_v23"))

import imageio_ffmpeg  # noqa: E402
import knowledge_build  # noqa: E402
import language_audio_app  # noqa: E402
import learning_story  # noqa: E402
import picture_check  # noqa: E402
import video_pictures  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402

from sketch2life.application.ports.parent_story_runs import (  # noqa: E402
    ParentStoryRevisionReservation,
)
from sketch2life.application.services import story_output  # noqa: E402
from sketch2life.application.services.open_knowledge import OpenKnowledgeService  # noqa: E402
from sketch2life.application.services.story_knowledge import StoryKnowledge  # noqa: E402
from sketch2life.application.video_pipeline.orchestrator import (  # noqa: E402
    VideoPipeline,
    prepare_ahead,
)
from sketch2life.application.video_pipeline.ports import VideoSource  # noqa: E402
from sketch2life.application.video_pipeline.story_timeline import has_banned_word  # noqa: E402
from sketch2life.application.video_pipeline.timeline_planner import PlannerSubject  # noqa: E402
from sketch2life.contracts.schemas.parent_story_runs import ParentStoryLearningV1  # noqa: E402
from sketch2life.domain.learning_script import learning_view  # noqa: E402
from sketch2life.domain.open_knowledge import SourcePage  # noqa: E402
from sketch2life.infrastructure.knowledge.checked_card_store import (  # noqa: E402
    SqlCheckedCardStore,
)
from sketch2life.infrastructure.knowledge.learning_request import (  # noqa: E402
    build_learning_request,
)
from sketch2life.infrastructure.knowledge.tables import METADATA, SCHEMA  # noqa: E402
from sketch2life.infrastructure.story_video.ffmpeg_assembler import (  # noqa: E402
    FfmpegAssembler,
)
from sketch2life.infrastructure.story_video.layers.art import paper_mask  # noqa: E402
from sketch2life.infrastructure.story_video.layers.backdrop import (  # noqa: E402
    drawn_backdrop,
    load_reviewed,
)
from sketch2life.infrastructure.story_video.layers.encoder import encode_mp4  # noqa: E402
from sketch2life.infrastructure.story_video.layers.engine import (  # noqa: E402
    PICTURES,
    LayersScenePreparation,
    LayersSceneRenderer,
)
from sketch2life.infrastructure.story_video.layers.painted import PictureStudio  # noqa: E402
from sketch2life.infrastructure.story_video.layers.things import thing_picture  # noqa: E402
from sketch2life.infrastructure.story_video.sql_source_reader import (  # noqa: E402
    SqlVideoSourceReader,
)
from sketch2life.infrastructure.story_video.technical_validator import (  # noqa: E402
    TechnicalVideoValidator,
)

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
FONT = "C:/Windows/Fonts/arialbd.ttf"
DRAWING = (
    ROOT / "features" / "FEAT-099-video-motion-and-guide-level" / "evidence" / "parts_bench"
    / "painted" / "bee.png"
)
OUT = HERE / "offline_e2e"
SUBJECT, AGE = "con ong", 60
PAGE = SourcePage(
    "Ong", "https://vi.wikipedia.org/wiki/Ong", "1",
    "Ong là một loài côn trùng biết bay. Ong có đôi cánh mỏng ở lưng. Ong có sáu cái chân nhỏ. "
    "Ong hút mật hoa để làm thức ăn. Ong giúp cây thụ phấn.",
)
# (kind, part, sentence, quote, key term)
SENTENCES = (
    ("WHAT_IT_IS", "", "Ong là một loài côn trùng.", "Ong là một loài côn trùng biết bay.",
     "côn trùng"),
    ("PART", "cánh", "Ong có đôi cánh mỏng.", "Ong có đôi cánh mỏng ở lưng.", "cánh"),
    ("PART", "chân", "Ong có sáu cái chân.", "Ong có sáu cái chân nhỏ.", "chân"),
    ("USE", "", "Ong hút mật hoa.", "Ong hút mật hoa để làm thức ăn.", "mật hoa"),
    ("USE", "", "Ong giúp cây thụ phấn.", "Ong giúp cây thụ phấn.", "thụ phấn"),
)
STORY_LINES = (
    "Bạn ong bay vào vườn.", "Bạn ong ghé bông hoa.", "Bạn ong bay qua bụi cây.",
    "Bạn ong đậu nhẹ trên hoa.", "Bạn ong vui trong nắng.", "Bạn ong bay về tổ.",
)
PLACES = ("garden", "meadow", "garden", "meadow", "garden", "meadow")


def knowledge_model(system: str, prompt: str, schema: dict, _length: int) -> str:
    if "verdicts" in schema["properties"]:
        return json.dumps({"verdicts": [
            {"number": number, "verdict": "SUPPORTED"} for number in range(1, len(SENTENCES) + 1)
        ]})
    return json.dumps({"page_title": "Ong", "group_vi": "côn trùng", "facts": [
        {"band": "36-71", "kind": kind, "part": part, "text": text, "key_terms": [term],
         "quote": quote, "page_title": "Ong"}
        for kind, part, text, quote, term in SENTENCES
    ]}, ensure_ascii=False)


class Pages:
    def pages(self, query: str):
        return [PAGE]


class Reading:
    model = "stand-in@1"

    def extract(self, *, subject: str, wider: str | None, pages):
        return knowledge_build.read(
            {
                "schema_version": knowledge_build.INPUT_SCHEMA, "subject": subject,
                "wider": wider or "",
                "pages": [{"title": page.title, "text": page.text} for page in pages],
            },
            knowledge_model,
        )


def director_model(system: str, prompt: str, schema: dict, _length: int) -> str:
    if "reviews" in schema["properties"]:
        numbers = schema["properties"]["reviews"]["items"]["properties"]["scene"]["enum"]
        return json.dumps({"reviews": [
            {"scene": n, "new_claim": False, "age_unfit": False, "mismatch": n == 4,
             "unsafe": False}
            for n in numbers
        ]})
    scenes = {}
    for name, shape in schema["properties"]["scenes"]["properties"].items():
        number = int(name.split("_")[1])
        free = sum(key.startswith("story_") for key in shape["properties"])
        stage = {
            key: ([] if value.get("type") == "array" else value["enum"][0])
            for key, value in shape["properties"]["stage"]["properties"].items()
        }
        stage.update(place=PLACES[number - 1], view="wide" if number in (1, 6) else "medium",
                     move="enter" if number == 1 else "stay")
        scenes[name] = {
            "title": f"Cảnh ong {number}",
            **{f"story_{k}": STORY_LINES[(number - 1 + k - 1) % 6] for k in range(1, free + 1)},
            "key_term": "ong",
            "background_en": (
                "A sunny garden with round bushes." if PLACES[number - 1] == "garden"
                else "A wide green meadow under a blue sky."
            ),
            "props": [{"name_en": "red flower", "side": "right" if number % 2 else "left",
                       "size": "medium"}],
            "stage": stage,
        }
    answer = {"scenes": scenes}
    if "title" in schema["properties"]:
        answer["title"] = "Bạn ong trong vườn"
    return json.dumps(answer, ensure_ascii=False)


class Painter:
    """Draws by code what the worker would be asked to paint, from the worker's own job list."""

    def __init__(self) -> None:
        self.calls, self.painted = 0, 0

    def paint_ahead(self, requests) -> None:
        self.paint(requests)

    def paint(self, requests):
        asked = video_pictures.check_input({"pictures": [
            {"kind": r.kind, "text": r.text, "light": r.light, "seed": r.seed} for r in requests
        ]})
        self.calls += 1
        results = []
        for item in asked:
            self.painted += 1
            _prompt, seed, width, height = video_pictures.job_of(item)
            if item["kind"] == "background":
                place = "garden" if "garden" in item["text"] else "meadow"
                picture = drawn_backdrop(place, (width, height), seed % 1000).at(0.0)
            else:
                picture = Image.new("RGB", (width, height), (255, 255, 255))
                flower = thing_picture("flower", height * 2 // 3)
                picture.paste(flower, ((width - flower.width) // 2, height // 6), flower)
            out = io.BytesIO()
            picture.save(out, "PNG")
            results.append(out.getvalue())
        return results


class Looking:
    """Refuses the first background once, so that a repaint happens."""

    def __init__(self) -> None:
        self.seen = 0

    def check_picture(self, picture: bytes, kind: str, asked: str):
        import base64

        picture_check.read_request({
            "picture_png_b64": base64.b64encode(picture).decode(),
            "picture_sha256": hashlib.sha256(picture).hexdigest(), "kind": kind, "asked": asked,
        })
        self.seen += 1
        return ("OFF_REQUEST",) if self.seen == 1 else ()


class Tone:
    """A tone as long as speech, in place of the voice."""

    def __init__(self) -> None:
        self.clauses = 0

    def synthesize(self, spoken: str) -> bytes:
        self.clauses += 1
        rate = 24_000
        seconds = max(0.8, 0.065 * sum(ch.isalpha() for ch in spoken))
        samples = [
            int(5_000 * math.sin(2 * math.pi * 220 * n / rate)) for n in range(int(rate * seconds))
        ]
        out = io.BytesIO()
        with wave.open(out, "wb") as sound:
            sound.setnchannels(1)
            sound.setsampwidth(2)
            sound.setframerate(rate)
            sound.writeframes(struct.pack(f"<{len(samples)}h", *samples))
        return out.getvalue()


def encode(frames, *, size, fps) -> bytes:  # at module level so that render processes can load it
    return encode_mp4(frames, size=size, fps=fps, executable=FFMPEG, timeout=900)


def ffprobe_in_docker(path: Path) -> dict:
    done = subprocess.run(
        ["docker", "run", "--rm", "--network", "none", "-v", f"{path.parent}:/v:ro",
         "--entrypoint", "ffprobe", "sketch2life-video-worker:latest", "-v", "error",
         "-print_format", "json", "-show_format", "-show_streams", f"/v/{path.name}"],
        check=True, capture_output=True, timeout=120,
    )
    return json.loads(done.stdout)


def knowledge() -> StoryKnowledge:
    engine = create_engine("sqlite://").execution_options(schema_translate_map={SCHEMA: None})
    METADATA.create_all(engine)
    return StoryKnowledge(OpenKnowledgeService(
        source=Pages(), extractor=Reading(), store=SqlCheckedCardStore(sessionmaker(engine)),
        banned=has_banned_word,
    ))


def written_story() -> tuple[dict, dict, str]:
    """The story as stored and the learning block beside it, through worker and backend."""

    features = ["đôi cánh", "sọc vàng"]
    block = build_learning_request(
        context={"age_months": AGE, "interests_summary": ""}, subject=SUBJECT,
        visible_features=features, lesson_notes=None, enabled=True, pipeline=True,
    )
    worker_input = {
        "confirmed_subject": SUBJECT, "visible_features": features, "child_age_months": AGE,
        "topic": "Côn trùng", "adult_confirmed_idea": "Kể về bạn ong.",
        "rewrite_instruction": None, "learning": block,
    }
    enriched = knowledge().enrich(worker_input)
    data = dict(enriched.worker_input)
    assert learning_story.request_valid(data["learning"]), "the worker refuses the request"
    story, learning = learning_story.generate_learning_story(data, director_model)
    result = language_audio_app._parse_story_output(json.dumps(story, ensure_ascii=False), data)
    stored: dict = {}

    class Repository:
        def complete_story_revision(self, **arguments):
            stored.update(arguments)
            return object()

    reservation = ParentStoryRevisionReservation(
        run_id="e2e", story_revision_id="rev-1", revision_no=1, understanding_revision=1,
        context_revision=1, source_asset_sha256="a" * 64, worker_input=data,
        request_sha256="b" * 64, receipt_id=None,
    )
    story_output.complete_generated_story(
        Repository(), principal=object(), reservation=reservation,
        raw_story={**result, "_learning": learning}, provider_call_id="stand-in",
        model_id="stand-in", model_revision="1", fact_sources=enriched.sources,
    )
    return result, stored["learning"], data["learning"]["fact_source"]


def source_of(story: dict, learning: dict) -> VideoSource:
    class Session:
        def execute(self, _query):
            rows = [dict(scene) for scene in story["scenes"]]
            return SimpleNamespace(mappings=lambda: SimpleNamespace(all=lambda: rows))

    confirmed = SqlVideoSourceReader._learning(
        None, Session(), {"story_content": {"learning": learning}, "title": story["title"]},
        "rev-1",
    )
    drawing = DRAWING.read_bytes()
    with Image.open(io.BytesIO(drawing)) as opened:
        picture = opened.convert("RGB")
    left, top, right, bottom = paper_mask(picture).getbbox()
    box = (
        math.floor(20 * left / picture.width), math.floor(20 * top / picture.height),
        math.ceil(20 * right / picture.width), math.ceil(20 * bottom / picture.height),
    )
    text = json.dumps(confirmed, ensure_ascii=False, sort_keys=True)
    return VideoSource(
        run_id="feat101-e2e", story_sha256=hashlib.sha256(text.encode()).hexdigest(),
        story={"title": story["title"], **story["story"]}, topic="Côn trùng", age_months=AGE,
        subjects=(PlannerSubject("main", SUBJECT, "main"),),
        activity={"title": "Quan sát", "objective": "Quan sát con vật trong tranh"},
        drawing_png=drawing, drawing_sha256=hashlib.sha256(drawing).hexdigest(),
        subject_boxes={"main": box}, learning=confirmed,
    )


def contact_sheet(video: Path, seconds: float, out: Path, count: int = 6) -> None:
    frames = []
    for number in range(count):
        at = seconds * (number + 0.5) / count
        done = subprocess.run(
            [FFMPEG, "-v", "error", "-ss", f"{at:.2f}", "-i", str(video), "-frames:v", "1",
             "-f", "image2pipe", "-vcodec", "png", "-"],
            check=True, capture_output=True, timeout=60,
        )
        frames.append(Image.open(io.BytesIO(done.stdout)).convert("RGB").resize((640, 360)))
    sheet = Image.new("RGB", (1290, 360 * 3 + 20), (30, 30, 30))
    for number, frame in enumerate(frames):
        sheet.paste(frame, (650 * (number % 2), 370 * (number // 2)))
    ImageDraw.Draw(sheet)
    sheet.save(out)


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    report: dict = {}
    started = time.perf_counter()
    story, learning, source_kind = written_story()
    report["script_seconds"] = round(time.perf_counter() - started, 2)
    view = ParentStoryLearningV1.model_validate(learning_view(learning)).model_dump()
    report["adult_view"] = view
    report["fact_source"] = source_kind
    report["narration"] = [scene["narration"] for scene in story["scenes"]]
    source = source_of(story, learning)

    painter, voice = Painter(), Tone()
    preparation = LayersScenePreparation(
        pictures=load_reviewed(PICTURES), studio=PictureStudio(painter, Looking()),
    )
    renderer = LayersSceneRenderer(encode=encode, processes=6)
    pipeline = VideoPipeline(
        timeline_generator=None, preparation=preparation, renderer=renderer, narration=voice,
        assembler=FfmpegAssembler(executable=FFMPEG, label_font=FONT),
        validator=TechnicalVideoValidator(probe=ffprobe_in_docker),
    )
    report["scenes_asked_ahead"] = prepare_ahead(source, preparation, renderer, voice)
    stages: list = []
    started = time.perf_counter()
    try:
        result = pipeline.run(
            source, progress=lambda stage, scene, count: stages.append((stage, scene)),
        )
    finally:
        renderer.close()
    report["video_run_seconds"] = round(time.perf_counter() - started, 1)
    video = OUT / "bee.mp4"
    video.write_bytes(result.video)
    (OUT / "bee.vtt").write_text(result.captions_vtt, encoding="utf-8")
    report.update(
        video_seconds=round(result.plan.total_frames / 24, 2),
        technical_ok=result.report.technical_ok, findings=list(result.report.finding_codes),
        backgrounds={str(k): v for k, v in result.backgrounds.items()},
        paint_calls=painter.calls, pictures_painted=painter.painted, voice_clauses=voice.clauses,
        stages=sorted({stage for stage, _scene in stages}),
    )
    contact_sheet(video, report["video_seconds"], OUT / "frames.png")
    (OUT / "report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )
    print(json.dumps(report, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
