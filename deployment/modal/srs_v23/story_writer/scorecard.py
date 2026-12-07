"""Offline, conservative measurements for recorded five-scene stories.

Run: python -m story_writer.scorecard DIRECTORY [--name NAME] [--subject SUBJECT]
The lexical checks are partial and are not a substitute for human review.
"""
from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from itertools import combinations
from pathlib import Path
from statistics import median

from .kinds import ENGINE_VERBS
from .lexicon import COLOUR_NAMES, PROP_COLOURS, WORD_CODES

# The shared lexicon of the approved catalogue. Longest words win; the match stays partial.
OBJECTS = WORD_CODES
COLOR_WORDS = "|".join(map(re.escape, COLOUR_NAMES))
SENTENCE = re.compile(r"[^.!?…]+[.!?…]?")


def sentences(text: str) -> list[str]:
    return [s.strip() for s in SENTENCE.findall(text) if s.strip()]


def scene_texts(story: dict) -> list[str] | None:
    rows = story.get("narrations")
    if isinstance(rows, list) and len(rows) == 5 and all(isinstance(x, str) for x in rows):
        return rows
    scenes = story.get("learning", {}).get("scenes", [])
    if len(scenes) == 5 and all(isinstance(s.get("narration"), str) for s in scenes):
        return [s["narration"] for s in scenes]
    opening, middle, ending = (sentences(story.get(k, "")) for k in ("opening", "middle", "ending"))
    # The legacy format does not preserve middle-scene boundaries except for 3/3/3.
    if len(opening) == 3 and len(middle) == 9 and len(ending) == 3:
        return [" ".join(opening), *(" ".join(middle[i:i + 3]) for i in (0, 3, 6)), " ".join(ending)]
    return None


def score_story(story: dict, *, name: str = "", subject: str = "") -> dict:
    texts = scene_texts(story)
    scenes = story.get("learning", {}).get("scenes", [])
    result = {f"M{i}": {"status": "NOT MEASURED"} for i in range(1, 13)}
    if not texts:
        return result
    lines = [s for text in texts for s in sentences(text)]
    if name:
        openings = [bool(re.match(rf"^{re.escape(name)}\b", s, re.IGNORECASE)) for s in lines]
        words = [re.match(r"\w+", s.lower()).group() for s in lines]
        longest = run = 0
        previous = None
        for word in words:
            run = run + 1 if word == previous else 1
            longest = max(longest, run)
            previous = word
        app = sum(bool(re.search(rf"\b{re.escape(name)}\s*,\s*(?:chú|cô|bạn|bé|con)\s+[^,]+,", s, re.IGNORECASE)) for s in lines)
        parts = sum(bool(re.search(rf"^{re.escape(name)}\s+có\s+(?:đôi\s+)?(?:tai|mắt|đuôi|chân|cánh|mỏ|lá|bánh xe)\b", s, re.IGNORECASE)) for s in lines)
        result["M5"] = {"status": "MEASURED", "sentences": len(lines), "name_openings": sum(openings),
                        "longest_equal_opening_run": longest, "appositives": app, "name_has_part": parts}
    if subject:
        count = sum(bool(re.search(rf"(?<!\w){re.escape(subject)}(?!\w)", t, re.IGNORECASE)) for t in texts)
        result["subject_word"] = {"status": "MEASURED", "scenes": count, "at_least_two": count >= 2}
    else:
        result["subject_word"] = {"status": "NOT MEASURED"}
    if len(scenes) == 5:
        faults, colors = [], []
        for index, (text, scene) in enumerate(zip(texts, scenes), 1):
            props = scene.get("direction", {}).get("props")
            if not isinstance(props, list):
                continue
            listed = " ".join(str(p.get("name_en", "") if isinstance(p, dict) else p).lower().replace(" ", "_") for p in props)
            for sentence in sentences(text):
                masked = re.sub(rf"(?<!\w){re.escape(name)}(?!\w)", "", sentence, flags=re.IGNORECASE) if name else sentence
                for match in re.finditer(r"(?<!\w)(?:" + "|".join(map(re.escape, sorted(OBJECTS, key=len, reverse=True))) + r")(?!\w)", masked, re.IGNORECASE):
                    code = OBJECTS[match.group().lower()]
                    wish = index == 1 and bool(re.search(r"\b(?:muốn|tìm)\b", masked, re.IGNORECASE))
                    is_subject = bool(subject and re.search(
                        rf"(?<!\w){re.escape(match.group())}(?!\w)", subject, re.IGNORECASE
                    ))
                    stopped_rain = code == "raindrops" and bool(re.match(
                        r"\s+(?:đã\s+)?(?:tạnh|ngừng|dứt)\b", masked[match.end():], re.IGNORECASE
                    ))
                    if code not in listed and not wish and not is_subject and not stopped_rain:
                        faults.append({"scene": index, "object": code, "sentence": sentence})
                    color = re.match(rf"\s+({COLOR_WORDS})\b", masked[match.end():], re.IGNORECASE)
                    if color and color.group(1).lower() not in PROP_COLOURS[code]:
                        colors.append({"scene": index, "object": code, "color": color.group(1)})
        complete = all(isinstance(s.get("direction", {}).get("props"), list) for s in scenes)
        result["M1"] = {"status": "PARTIAL" if complete else "NOT MEASURED", "unlisted_mentions": faults}
        result["M2"] = {"status": "PARTIAL" if complete else "NOT MEASURED", "color_mismatches": colors}
        obstacle = story.get("obstacle")
        if obstacle is None:
            # Infer only an explicit obstacle and a single crossing of the same prop.
            candidates = []
            for word, code in OBJECTS.items():
                starts = [i for i, text in enumerate(texts) if re.search(
                    rf"(?<!\w)vướng\s+(?:một\s+)?{re.escape(word)}(?!\w)", text, re.IGNORECASE)]
                ends = [i for i, text in enumerate(texts) if re.search(
                    rf"(?<!\w)(?:đi|bước) qua\s+(?:một\s+)?{re.escape(word)}(?!\w)", text, re.IGNORECASE)]
                if len(starts) == len(ends) == 1 and starts[0] < ends[0]:
                    candidates.append((code, starts[0] + 1, ends[0] + 1))
            candidates = list(dict.fromkeys(candidates))  # two words of one thing
            if len(candidates) == 1:
                code, start, end = candidates[0]
                obstacle = {"prop": code, "start_scene": start, "resolve_scene": end}
        if isinstance(obstacle, dict):
            code, start, end = obstacle.get("prop"), obstacle.get("start_scene"), obstacle.get("resolve_scene")
            if (code in OBJECTS.values() and type(start) is int and type(end) is int
                    and 1 <= start <= end <= 5
                    and all(isinstance(s.get("direction", {}).get("props"), list) for s in scenes)):
                declared = all(code in {
                    str(p.get("name_en", "") if isinstance(p, dict) else p).lower().replace(" ", "_")
                    for p in scenes[i]["direction"]["props"]
                } for i in range(start - 1, end))
                aliases = [word for word, value in OBJECTS.items() if value == code]
                named = [line for line in sentences(texts[end - 1]) if any(
                    re.search(rf"(?<!\w){re.escape(word)}(?!\w)", line, re.IGNORECASE) for word in aliases)]
                # Surface matching cannot establish semantic agency or actual animation.
                drawn = any(re.search(rf"(?<!\w){re.escape(verb)}(?!\w)", line, re.IGNORECASE)
                            for line in named for verb in (*ENGINE_VERBS["travel"], *ENGINE_VERBS["in_place"]))
                result["M7"] = {"status": "PARTIAL", "declared_through_resolution": declared,
                                "resolving_sentence_names_prop": bool(named),
                                "resolving_sentence_has_engine_verb": drawn}
    timing = story.get("evaluation", {})
    if isinstance(timing, dict) and ("story_seconds" in timing or "model_calls" in timing):
        result["M10"] = {"status": "PARTIAL", "story_seconds": timing.get("story_seconds"), "model_calls": timing.get("model_calls")}
    return result


def compare_stories(stories: list[dict]) -> dict:
    pairs = []
    for left, right in combinations(stories, 2):
        if not all(isinstance(row.get(key), str) and row[key].strip()
                   for row in (left, right) for key in ("subject", "idea")):
            continue
        if left["subject"].casefold().strip() != right["subject"].casefold().strip():
            continue
        if left["idea"].casefold().strip() == right["idea"].casefold().strip():
            continue
        texts = [scene_texts(row["story"]) for row in (left, right)]
        if not all(texts):
            continue
        counts = [Counter(" ".join(s.casefold().split()).strip(".!?… ")
                          for text in rows for s in sentences(text)) for rows in texts]
        shared = sum((counts[0] & counts[1]).values())
        totals = [sum(c.values()) for c in counts]
        pairs.append({"files": [left["file"], right["file"]], "shared_sentences": shared,
                      "sentence_counts": totals, "over_half": shared * 2 > max(totals)})
    return {"status": "MEASURED" if pairs else "NOT MEASURED", "pairs": pairs,
            "flagged_pairs": sum(p["over_half"] for p in pairs)}


def replay(directory: Path, name: str = "", subject: str = "") -> dict:
    stories, skipped, comparison = [], [], []
    cases_path = Path(__file__).resolve().parents[1] / "tests/fixtures/script_eval/cases.json"
    cases = {c["id"]: c for c in json.loads(cases_path.read_text(encoding="utf-8"))} if cases_path.exists() else {}
    for path in sorted(directory.glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(data, dict) or not all(k in data for k in ("opening", "middle", "ending", "learning")):
                skipped.append(path.name)
                continue
            case = cases.get(data.get("case_id"), {})
            actual_subject = data.get("subject") or case.get("subject", "") or subject
            idea = data.get("idea") or case.get("idea", "")
            comparison.append({"file": path.name, "story": data, "subject": actual_subject, "idea": idea})
            stories.append({"file": path.name, "score": score_story(data, name=name or case.get("name", ""), subject=actual_subject)})
        except (OSError, ValueError, TypeError, AttributeError) as exc:
            skipped.append(f"{path.name}: {exc}")
    seconds = [x["score"]["M10"].get("story_seconds") for x in stories]
    seconds = [x for x in seconds if isinstance(x, (int, float))]
    return {"stories": stories, "skipped": skipped, "story_count": len(stories),
            "median_story_seconds": median(seconds) if seconds else None, "M12": compare_stories(comparison)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--name", default="")
    parser.add_argument("--subject", default="")
    args = parser.parse_args()
    print(json.dumps(replay(args.directory, args.name, args.subject), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
