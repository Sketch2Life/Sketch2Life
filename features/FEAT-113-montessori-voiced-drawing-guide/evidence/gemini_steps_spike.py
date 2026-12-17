"""Spike: one picture in, 8-10 cumulative drawing-step pictures out, made by Gemini (FEAT-113, amendment 6).

Reads GEMINI_API_KEY from the environment or from the git-ignored .env of the repo (never printed, never written anywhere).
Usage:  python gemini_steps_spike.py <final_picture> <out_dir> [--steps 8] [--subject "cat"]
Writes  <out_dir>/plan.json and <out_dir>/step_01.png ... step_NN.png (the last one is the coloured picture).
Each step is made from the previous step picture, so lines stay where they are; a later script compares step N with step N-1
to colour the new lines red and to find the part to zoom to.
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import sys
import time
from pathlib import Path

import requests

HOST = "https://generativelanguage.googleapis.com/v1beta"
TEXT_MODEL = os.environ.get("GEMINI_TEXT_MODEL", "gemini-2.5-flash")
IMAGE_MODEL = os.environ.get("GEMINI_IMAGE_MODEL", "gemini-2.5-flash-image")


def _key() -> str:
    key = os.environ.get("GEMINI_API_KEY", "")
    if not key:
        env = Path(__file__).resolve().parents[3] / ".env"
        if env.is_file():
            for line in env.read_text(encoding="utf-8").splitlines():
                if line.startswith("GEMINI_API_KEY="):
                    key = line.split("=", 1)[1].strip().strip("\"'")
    if not key:
        sys.exit("GEMINI_API_KEY is not set (put it in the git-ignored .env, never in chat or in a tracked file)")
    return key


USAGE: dict[str, dict[str, int]] = {}


def _count(model: str, reply: dict) -> None:
    use = reply.get("usageMetadata", {})
    row = USAGE.setdefault(model, {"calls": 0, "prompt": 0, "output": 0, "images_out": 0})
    row["calls"] += 1
    row["prompt"] += int(use.get("promptTokenCount", 0))
    row["output"] += int(use.get("candidatesTokenCount", 0)) + int(use.get("thoughtsTokenCount", 0))
    for part in reply.get("candidates", [{}])[0].get("content", {}).get("parts", []):
        if part.get("inlineData") or part.get("inline_data"):
            row["images_out"] += 1


def _call(model: str, parts: list[dict], *, json_out: bool = False, image_out: bool = False) -> dict:
    body: dict = {"contents": [{"role": "user", "parts": parts}]}
    config: dict = {}
    if json_out:
        config["responseMimeType"] = "application/json"
    if image_out:
        config["responseModalities"] = ["IMAGE", "TEXT"]
    if config:
        body["generationConfig"] = config
    last = ""
    for attempt in range(3):
        reply = requests.post(f"{HOST}/models/{model}:generateContent", headers={"x-goog-api-key": _key(), "Content-Type": "application/json"}, json=body, timeout=180)
        if reply.status_code == 200:
            _count(model, reply.json())
            return reply.json()
        last = f"{reply.status_code} {reply.text[:300]}"
        time.sleep(3 * (attempt + 1))
    sys.exit(f"Gemini call failed: {last}")


def _inline(path: Path) -> dict:
    mime = "image/png" if path.suffix.lower() == ".png" else "image/jpeg"
    return {"inline_data": {"mime_type": mime, "data": base64.b64encode(path.read_bytes()).decode()}}


def plan(final: Path, subject: str, count: int) -> dict:
    prompt = (
        f"This picture shows a {subject or 'subject'} for a children's drawing lesson (ages 3 to 6). Plan exactly {count} drawing steps. "
        "Rules: 1) the first steps are big simple shapes (body, head); every step adds ONE clear part; small details (eyes, mouth, whiskers, "
        f"buttons) come later; step {count} is colouring the finished drawing. 2) Only plan parts that are clearly in the picture and that a "
        "small child can draw: do NOT plan fur stripes, spots, texture, shading, patterns, sparkles or background. 3) Think about overlaps: when a "
        "later part sits in front of an earlier line, say which old line must be erased in that step (for example the lower part of a head "
        "circle that is hidden by the body). Draw the head as a full circle first only if the body then hides its lower part, and erase it. "
        'Return JSON only: {"subject_en": str, "steps": [{"part_en": str, "part_vi": str, "instruction_vi": str, "add_en": str, "erase_en": str}]}. '
        "instruction_vi: Vietnamese, at most 12 words, starts with 'Vẽ' (or 'Tô màu' for the last step); if lines are erased add ', xóa nét thừa'. "
        "add_en: one precise English sentence: exactly which lines to add and where. erase_en: which existing lines to erase in this step, or an empty string."
    )
    reply = _call(TEXT_MODEL, [{"text": prompt}, _inline(final)], json_out=True)
    return json.loads(reply["candidates"][0]["content"]["parts"][0]["text"])


def _image_of(reply: dict) -> bytes:
    for part in reply.get("candidates", [{}])[0].get("content", {}).get("parts", []):
        data = part.get("inlineData") or part.get("inline_data")
        if data:
            return base64.b64decode(data["data"])
    raise RuntimeError("no image in the reply: " + json.dumps(reply)[:300])


def make_steps(final: Path, steps: list[dict], out: Path) -> None:
    previous: Path | None = None
    last = len(steps)
    for index, step in enumerate(steps, start=1):
        erase = step.get("erase_en", "").strip()
        erase_text = f" Also erase exactly these old lines (they are hidden behind the new part): {erase}" if erase else ""
        rules = (
            " Every line in the result must be either a line from image 1 or the new part; draw nothing else: no stripes, no fur, no spots, no "
            "shading, no decoration, no guide lines. Plain white background, black outline only, no colour, no text, no numbers."
        )
        if index == last:
            text = (
                "Image 1 is the line drawing so far, image 2 is the finished coloured reference. Colour image 1 with the same colours as image 2. "
                "Keep every line exactly where it is and add no new lines. Plain white background, no text, no numbers."
            )
            parts = [{"text": text}, _inline(previous), _inline(final)]
        elif previous is None:
            text = (
                f"Image 1 is a finished children's picture. Make step {index} of a how-to-draw lesson: draw ONLY this, as a simple thick black "
                f"marker outline, in the same position and size as in image 1: {step['add_en']}" + rules + " Square canvas."
            )
            parts = [{"text": text}, _inline(final)]
        else:
            text = (
                f"Image 1 is step {index - 1} of a how-to-draw lesson, image 2 is the finished picture for reference. Make step {index}: keep "
                "every existing line of image 1 exactly where it is, same size, same thickness, except the lines to erase below; add ONLY this, in "
                f"the same thick black marker outline and in the position it has in image 2: {step['add_en']}" + erase_text + rules + " Same canvas size."
            )
            parts = [{"text": text}, _inline(previous), _inline(final)]
        target = out / f"step_{index:02d}.png"
        target.write_bytes(_image_of(_call(IMAGE_MODEL, parts, image_out=True)))
        print("wrote", target.name, step.get("part_vi", ""))
        previous = target


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("final", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--steps", type=int, default=8)
    parser.add_argument("--subject", default="")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    document = plan(args.final, args.subject, args.steps)
    (args.out / "plan.json").write_text(json.dumps(document, ensure_ascii=False, indent=2), encoding="utf-8")
    make_steps(args.final, document["steps"], args.out)
    (args.out / "usage.json").write_text(json.dumps(USAGE, indent=2), encoding="utf-8")
    print("usage", json.dumps(USAGE))


if __name__ == "__main__":
    main()
