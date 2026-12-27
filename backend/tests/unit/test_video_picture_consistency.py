import io
import json
import math
import struct
import sys
import wave
from pathlib import Path

from PIL import Image

from sketch2life.application.video_pipeline.narration_qc import analyse_wav
from sketch2life.domain.layer_scene import Event, LayerScene
from sketch2life.infrastructure.story_video.layers.core.art import SubjectArt
from sketch2life.infrastructure.story_video.layers.scene.renderer import LayerRenderer

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "deployment" / "modal" / "srs_v23"))
import video_director as director  # noqa: E402


def test_review_checks_visible_entities_and_rejects_incomplete_answers():
    prompts = []
    def generate(_system, prompt, _schema, _length):
        prompts.append(prompt)
        return json.dumps({"reviews": [{"scene": 1, "new_claim": False}]})
    scene = {"scene": 1, "facts": [], "story": ["A little fish swims by."],
             "background_en": "A garden.", "props": [], "move": "stay"}
    result = director.review_scenes("dog", 48, [scene], generate)
    assert result[1] == ["unreviewed", "mismatch"]
    assert "unpictured fish" in prompts[0]


def test_name_pill_is_absent_and_rest_moves_intact_drawing():
    art = SubjectArt(Image.new("RGBA", (100, 100), (160, 50, 10, 255)))
    renderer = LayerRenderer(art, size=(1280, 720))
    event = Event("name", 0, 3000, "dog")
    scene = LayerScene(3000, "rest", "none", (event,))
    frames = list(renderer.frames(scene))
    assert renderer.report.labels == 0
    assert renderer.report.subject_boxes[0] != renderer.report.subject_boxes[36]
    assert frames[0].tobytes() != frames[36].tobytes()


def test_edge_clicks_do_not_prevent_trimming_but_speech_has_margin():
    rate = 8000
    samples = [0] * (rate * 2)
    samples[50] = 1000
    samples[-50] = -1000
    for i in range(rate // 2, rate * 3 // 2):
        samples[i] = round(8000 * math.sin(2 * math.pi * 220 * i / rate))
    output = io.BytesIO()
    with wave.open(output, "wb") as writer:
        writer.setnchannels(1)
        writer.setsampwidth(2)
        writer.setframerate(rate)
        writer.writeframes(struct.pack("<%dh" % len(samples), *samples))
    report = analyse_wav(output.getvalue())
    assert 430 <= report.leading_silence_ms <= 460
    assert 430 <= report.trailing_silence_ms <= 460


def test_invented_fish_is_detected_without_reviewer():
    plan = director._Plan({"confirmed_subject": "con ch\u00f3", "visible_features": [],
                           "learning": {"scene_count": 1, "max_words": 25,
                                        "fact_source": "OBSERVATION"}}, [{"text": "It is a dog.", "key_terms": []}])
    scene = {"story_1": "M\u1ed9t con c\u00e1 nh\u1ecf b\u01a1i qua.",
             "background_en": "A calm pond with green grass."}
    assert "PICTURE_ENTITY" in director._code_problems(plan, 1, scene)
