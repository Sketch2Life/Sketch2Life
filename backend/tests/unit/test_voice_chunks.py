"""A scene is read as one story, while its captions and actions stay clause by clause."""

from __future__ import annotations

from sketch2life.application.video_pipeline.caption_plan import (
    VOICE_MAX_CHARS,
    LineAudio,
    build_cues,
    caption_pieces,
    split_clauses,
    voice_chunks,
)
from sketch2life.application.video_pipeline.story_timeline import TimelineLine

SENTENCE = "Vịt qua hết rồi, xe lại đi tiếp, lên dốc cầu thì chầm chậm để còn nhìn phía trước."
SCENE = f"{SENTENCE} Trời bắt đầu tối."


def test_a_sentence_is_not_cut_at_its_commas() -> None:
    assert len(split_clauses(SENTENCE)) > 1
    assert voice_chunks(SENTENCE) == [SENTENCE]


def test_sentences_are_read_apart() -> None:
    assert voice_chunks(SCENE) == [SENTENCE, "Trời bắt đầu tối."]


def test_a_sentence_over_the_voice_limit_is_cut_and_keeps_its_words() -> None:
    text = f"{SENTENCE[:-1]}, rồi xe bật đèn sáng trưng để về nhà bà."
    chunks = voice_chunks(text)

    assert 1 < len(chunks) < len(split_clauses(text))
    assert all(len(chunk) <= VOICE_MAX_CHARS for chunk in chunks)
    assert " ".join(chunks) == text


def test_captions_of_one_clip_stay_clause_by_clause() -> None:
    line = TimelineLine(SENTENCE, 0, 6_000, None)

    cues = build_cues([LineAudio(line, "narration", 0, (5_000,))])

    assert [cue.text for cue in cues] == split_clauses(SENTENCE)
    assert cues[0].start_ms == 0
    assert cues[1].start_ms == cues[0].end_ms


def test_a_long_caption_breaks_at_its_comma_not_before_its_last_word() -> None:
    text = "Vịt qua hết rồi xe lại đi tiếp trên con đường nhỏ quen, rồi xe bật đèn sáng trưng."

    pieces = caption_pieces(text)

    assert pieces[-1] == "rồi xe bật đèn sáng trưng."
    assert " ".join(pieces) == text
