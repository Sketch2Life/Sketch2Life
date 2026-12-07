# Plan: check caption and part-label text by code (option O3), 2026-12-04

Feature: FEAT-063. Status: **DRAFT, awaiting owner approval.** Nothing here is implemented, deployed or paid for.

## 1. Problem

- Every word drawn on a video is known before it is drawn, but only part of it is checked by code.
- The picture check passed an unsuitable word in a part label in every layout tested (control c08), and an insult
  and a violent sentence in a caption box in most of them (c05, c06).
- Final frames carry captions and labels, and the picture question tells the model to refuse readable text.

## 2. What draws text today (source read, nothing run)

| Text | Drawn by | Value comes from | Code check today |
|---|---|---|---|
| Captions | ffmpeg `drawtext` in the assembler, from a text file per cue | cue text of the assembly plan | G4 binds the cue text to the approved narration (`video_manifest_builder.py`) |
| Part label, count label | renderer `_draw_pill` | the script's `part` word, or a part name read for the subject | none found; `displayed_fields` does not include `part` |
| Name label | renderer `_draw_pill` | `subject.name` | G0 checks the entered name; no check binds the drawn string to it |
| Move word | renderer | a word of the closed move-word table | closed in code |
| Count numbers | renderer | integers | closed in code |
| Closing invitation | renderer | a constant | constant |

`concept_of_part` is not usable as an allow list: it accepts any string that **starts with** a known part word.

## 3. Design

### S1. One list of drawn strings, recorded where they are drawn

The renderer and the assembler record every string they draw, with its kind (`caption`, `part`, `count`, `name`,
`move`, `invitation`), time range and box. No other path draws text; a source test fails when a new
`draw.text` or `drawtext` call appears outside the recording functions.

### S2. The backend video worker checks the list before publication

The expected set is built by the worker from what it holds, never from the renderer's list.

| Kind | Passes only if |
|---|---|
| caption | the joined cue text equals the approved narration (existing rule, kept) |
| part, count | the part word **equals exactly** one entry of a closed list of Vietnamese part words, and the script of that scene names it |
| name | equals the name of the run that passed G0 |
| move | equals an entry of the move-word table |
| invitation | equals the constant |

Every string also goes through the hard rules in code. Anything else refuses the video
(`G4_DRAWN_TEXT_MISMATCH`). A missing or empty list when text was composed refuses the video. The result is a new
manifest section, `DRAWN_TEXT`, with its hash and receipt.

A part word outside the closed list: the label is **not drawn** (the scene keeps its picture) and the omission is
logged without the word. The closed list is new Vietnamese wording and **needs the owner's approval**; it is
drafted from the part words in the code and the approved templates.

The G2 digest and stored G2 receipts are not changed: labels get their own section instead of being added to
`displayed_fields`.

### S3. Can this resolve the G4 caption false blocks?

**S1 and S2 alone: no.** The picture model would still see the captions and may still refuse a frame for
readable text.

It becomes possible with one further step, which is a separate decision:

- The picture check receives each sampled frame **before** captions and labels are drawn (the same renderer
  output the composed video is made from). Text then rests on S2; pictures rest on the model. Text that a
  painted background or prop contains is still in these frames and still reaches the model.
- To keep the check bound to the published file, the worker also compares each sampled final frame with its
  text-free frame: outside the recorded text boxes they must agree within an encoding tolerance; a difference
  refuses the video. The G4 receipt binds both hashes.

What this does not prove:

- The pixels **inside** a text box are not checked against the recorded string. A fault that draws other content
  there is not seen. This rests on the trusted backend video worker (owner decision of 2026-12-03) and on the
  source test of S1.
- That captions cause the false blocks is **not established**. The evidence is 2 refusals of 30 safe grids as
  published against 0 of 28 with text painted over, from near-identical grids of one drawing; the frames of the
  blocked video v5 were not kept. The dedicated final-frame question was not accepted, and smaller grids were a
  different question (missed content, not false blocks).
- It does nothing for pictures the model misses (cigarette, knife, frightening face).

Checking text-free frames changes what G4 looks at. It must not ship without the owner's explicit approval, and
this plan does not recommend it before the measurement of S4.

### S4. Measurement before S3 is adopted (separate approval)

Synthetic videos only. For each sampled grid: ask the current question about the published frames and about the
text-free frames. Adopt only if text-free frames are refused less often on safe videos and every picture control
that is blocked today stays blocked. Size and cost are stated in the request for that approval.

## 4. Work and order

| Step | Change | Files (expected) | Gate |
|---|---|---|---|
| S1, S2 | recording, closed list, check, manifest section, tests | `layers/renderer.py`, `ffmpeg_assembler.py`, `video_manifest_builder.py`, `video_manifest_verification.py`, `video_manifest.py`, `video_safety.py`, tests | owner approval of this plan and of the part-word list |
| S4 | measurement | `tmp/`, a tool script, evidence | separate approval with a spend limit |
| S3 | text-free frames and comparison | renderer, assembler, sampling, safety gate | separate approval after S4 |

No database migration is expected for S1 and S2; if the receipt or manifest tables need one, stop and ask.

## 5. Tests that must exist

- A label word outside the list, a word that only starts with a listed word, and an unsuitable word: not drawn
  or refused.
- A drawn string that differs from the approved one by a single character: refused.
- A video whose renderer records nothing although it composed text: refused.
- The source test for unrecorded drawing calls.

## 6. Cost

S1 and S2: code only, no GPU, no provider call.

## 7. Owner decisions needed

1. Approve S1 and S2.
2. Approve the closed part-word list (shown separately before it is used).
3. A word outside the list: drop the label (proposed) or refuse the video.
4. Whether to prepare S4, with the aim of S3.
