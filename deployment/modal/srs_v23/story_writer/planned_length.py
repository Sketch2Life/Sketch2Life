"""Worker copy of the learning video fitted-length estimate."""

import heapq
import math
import re
import unicodedata
from collections.abc import Sequence

_SENTENCE = re.compile(r"(?<=[.!?\u2026])\s+")
_CLAUSE = re.compile(r"(?<=[,;:])\s+|(?<= [\u2014\u2013-])\s+")
ESTIMATE_MARGIN_SECONDS = 0.1
# Copy of the backend's rule: padding goes first after a scene that invites the child or counts.
INVITE_PAUSE_MS = 2500
COUNT_PAUSE_MS = 1000
_COUNTED = re.compile(r"\b(?:hai|ba|bốn|năm) (?:cái|chiếc|chân|cánh|tai|mắt|râu|bánh|toa)\b")
# The video band of five seven-second scenes (ages 36-71 months), whose length follows the voice.
BAND_TARGET_SECONDS = 35
# The synthetic voice that the owner's silence threshold is measured with: 340 letters and digits in
# 21.6 s, never under 0.6 s a clause, and the 50 ms of quiet the pipeline keeps at each end of a clause.
_VOICE_SECONDS_PER_LETTER = 21.6 / 340
_MIN_VOICED_SECONDS = 0.6
_WAV_RATE = 24_000
_KEPT_EDGE_FRAMES = 2_400
# Owner decision (not SRS): the silence between voice chunks is at most this share of the video.
MAX_SILENCE_SHARE = 0.35
# Owner decision 5 of 2026-12-03: until 2026-12-12 only these motion families are gated on it. The
# other families are measured and reported; the owner decides about them afterwards.
SILENCE_GATED_FAMILIES = frozenset({"walker4"})
# Owner decision of 2026-12-03: the video voice of these motion families is slowed to this tempo
# (the backend stretches the synthesized clauses). Every estimate of such a story uses the same
# tempo. The backend keeps the same allowed set (``sketch2life.domain.learning_script``).
VOICE_TEMPOS = (1.0, 0.91)
FAMILY_VOICE_TEMPO = {"walker4": 0.91}


def checked_tempo(tempo: float) -> float:
    if type(tempo) not in (int, float) or tempo not in VOICE_TEMPOS:
        raise ValueError("VOICE_TEMPO_INVALID")
    return float(tempo)


def story_voice_tempo(family: str, scene_count: int, nominal_seconds: int) -> float:
    """One story's tempo: its family's, only for the voice-fitted five scenes of seven seconds."""

    if scene_count != 5 or nominal_seconds != 7:
        return 1.0
    return FAMILY_VOICE_TEMPO.get(family, 1.0)


def _fits(text: str) -> bool:
    lines = []
    current = ""
    for word in text.split():
        candidate = f"{current} {word}".strip()
        if len(candidate) <= 32 or not current:
            current = candidate
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    return len(lines) <= 2 and all(len(line) <= 32 for line in lines)


def _clauses(text: str) -> list[str]:
    clauses = []
    for sentence in _SENTENCE.split(" ".join(text.split())):
        if _fits(sentence):
            clauses.append(sentence)
            continue
        parts, pending = [], ""
        for part in _CLAUSE.split(sentence):
            joined = f"{pending} {part}" if pending else part
            if len(part.split()) <= 3 and part.endswith((",", ";", ":")):
                pending = joined
                continue
            parts.append(joined)
            pending = ""
        if pending:
            parts.append(pending)
        if len(parts) > 1 and len(parts[-1].split()) < 2:
            parts[-2:] = [f"{parts[-2]} {parts[-1]}"]
        clauses.extend(parts)
    return clauses


def _reading(text: str) -> int:
    groups: list[list[str]] = [[]]
    for word in text.split():
        if groups[-1] and not _fits(" ".join([*groups[-1], word])):
            groups.append([word])
        else:
            groups[-1].append(word)
    return sum(max(1200, math.ceil(len(" ".join(group)) / 14 * 1000)) for group in groups) + 40


def _child_pause_ms(said: str) -> int:
    text = unicodedata.normalize("NFC", said).casefold()
    invited = INVITE_PAUSE_MS if "mình cùng" in text else 0
    return invited + (COUNT_PAUSE_MS if _COUNTED.search(text) else 0)


def planned_scene_seconds(narrations: Sequence[str], tempo: float = 1.0) -> list[float]:
    letters_per_second = 15.74 * checked_tempo(tempo)
    frames: dict[int, int] = {}
    padding: dict[tuple[int, str, int], int] = {}
    boundaries: list[tuple[int, int, str, int]] = []

    def add_frame(gaps: list[tuple[int, int, str, int]]) -> None:
        gap, index, line, clause = heapq.heappop(gaps)
        frames[index] += 1
        key = index, line, clause
        added = padding.get(key, 0)
        padding[key] = added + 1
        frame_ms = round((added + 1) * 1000 / 24) - round(added * 1000 / 24)
        if frames[index] < 473:
            heapq.heappush(gaps, (gap + frame_ms, index, line, clause))

    for index, text in enumerate(narrations, 1):
        clauses = _clauses(text)
        durations = [
            round(sum(ch.isalnum() for ch in clause) * 1000 / letters_per_second)
            for clause in clauses
        ]
        slots = []
        for position, (clause, duration) in enumerate(zip(clauses, durations, strict=True)):
            slot = max(duration + 40, _reading(clause))
            if position < len(clauses) - 1 and clause.endswith((".", "!", "\u2026")):
                slot = max(slot, duration + 100)
            slots.append(slot)
        needed = 100 + sum(slots) + 80
        frames[index] = min(math.ceil(needed * 24 / 1000), 473)
        if frames[index] == 473:
            continue
        gaps = []
        for position, (clause, slot, duration) in enumerate(zip(clauses, slots, durations, strict=True)):
            gap = slot - duration
            if position == len(slots) - 1:
                gap += 80 + round(frames[index] * 1000 / 24) - needed
                if index != len(narrations):
                    gap += 100
                gaps.append((gap, index, "", -1))
            elif clause.endswith((".", "!", "\u2026")):
                gaps.append((gap, index, text, position))
        heapq.heapify(gaps)
        while frames[index] < 72:
            add_frame(gaps)
        boundaries.extend(gaps)
    budget = max(0, 720 - sum(frames.values()))
    wanted = {index: _child_pause_ms(text) * 24 // 1000 for index, text in enumerate(narrations, 1)}
    share = min(1.0, budget / sum(wanted.values())) if any(wanted.values()) else 0.0
    for index, count in wanted.items():
        frames[index] += min(int(count * share), 473 - frames[index])

    heapq.heapify(boundaries)
    for _ in range(720 - sum(frames.values())):
        while boundaries and frames[boundaries[0][1]] == 473:
            heapq.heappop(boundaries)
        if not boundaries:
            break
        add_frame(boundaries)
    return [frames[index] / 24 for index in frames]


def planned_total_seconds(narrations: Sequence[str], tempo: float = 1.0) -> float:
    return sum(planned_scene_seconds(narrations, tempo))


def _chunk_ms(clause: str, tempo: float = 1.0) -> int:
    """How long one synthesized clause lasts in the assembled voice track."""

    voiced = max(_MIN_VOICED_SECONDS, sum(ch.isalnum() for ch in clause) * _VOICE_SECONDS_PER_LETTER)
    voiced /= checked_tempo(tempo)
    return round((_KEPT_EDGE_FRAMES + int(_WAV_RATE * voiced)) * 1000 / _WAV_RATE)


def planned_silence_share(narrations: Sequence[str], tempo: float = 1.0) -> float:
    """The gaps between the voice chunks (and at both ends) over the planned total."""

    total_ms = round(planned_total_seconds(narrations, tempo) * 1000)
    speech_ms = sum(_chunk_ms(clause, tempo) for text in narrations for clause in _clauses(text))
    return (total_ms - speech_ms) / total_ms


def silence_report(family: str, narrations: Sequence[str], tempo: float = 1.0) -> dict[str, object]:
    """The planned silence share of a story and the gate verdict: ``PASS`` or ``FAIL`` for a gated
    family, ``NOT_GATED`` for every other one.
    """

    share = planned_silence_share(narrations, tempo)
    gate = "NOT_GATED"
    if family in SILENCE_GATED_FAMILIES:
        gate = "PASS" if share <= MAX_SILENCE_SHARE else "FAIL"
    return {"family": family, "silence_share": round(share, 4), "gate": gate}


def over_band_scenes(
    narrations: Sequence[str], nominal_seconds: int, tempo: float = 1.0
) -> list[int]:
    """The scene numbers to shorten when a voice-fitted video plans past the band target.

    Empty when the request is not five scenes of seven seconds, or when the total fits.
    """

    if len(narrations) != 5 or nominal_seconds != 7:
        return []
    limit = BAND_TARGET_SECONDS - ESTIMATE_MARGIN_SECONDS
    scenes = planned_scene_seconds(narrations, tempo)
    if sum(scenes) <= limit:
        return []
    return [number for number, seconds in enumerate(scenes, 1) if seconds > limit / len(scenes)]
