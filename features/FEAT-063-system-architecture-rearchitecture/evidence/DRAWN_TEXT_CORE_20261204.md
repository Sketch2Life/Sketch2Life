# DAY44-O3CORE drawn-text check evidence

Date recorded 2026-12-04, Asia/Saigon.

## Authorization

The owner's S1/S2 approval pins the plan to SHA-256
`766ACC9B37EAE6E424D6D77B5EBC147F316EDAAC7C528714853922519A1D0FBD`.
The local plan matched that hash. This job covers the standalone check, count-only logging,
and the source test in approval condition 2. Tests supply small synthetic allow lists.
[S1/S2 approval](../approvals/TASK_APPROVAL.md#code-check-of-drawn-text-steps-s1-and-s2-2026-12-04) · [Approved plan](../plan/DRAWN_TEXT_CODE_CHECK_PLAN_20261204.md)

## Behavior

- `check_drawn_text` consumes text records with a kind, scene index, time range in milliseconds,
  and box. It returns input indices for refused strings and dropped part or count labels. A
  `G4_DRAWN_TEXT_MISMATCH` result can have zero refused indices when the records or required
  captions are absent.
- The check joins caption cues in start-time order with one space and compares that string
  against independently supplied approved narration. Comparisons preserve case, whitespace,
  punctuation, and Unicode spelling. The existing hard rules run for each string and for
  the joined captions so that a phrase split across cues is covered.
- A safe part or count label outside the caller-supplied closed list is dropped. The public
  selector greedily tokenizes whole entries, preferring more words and then more characters;
  punctuation breaks multiword entries. Its longest candidate must be a supplied subject part,
  occur in that scene's part phrases, and occur in that scene's approved narration. It never
  falls back to a shorter candidate. Narration matching ignores case only. A listed recorded
  label that fails these checks refuses the video. A hard-rule violation refuses the video
  even if the label is outside the list. Names, move words, and the invitation must match
  the corresponding backend expectation. Missing or empty records refuse a composition
  reported to contain text.
- `log_dropped_label_count` emits one INFO message with the number of dropped records, including
  zero. The record carries the count without text, scene indices, time ranges, or boxes.
- The source guard scans Python under `backend/src` by AST and checks command and FFmpeg
  script files for filter syntax. It identifies text sinks independently of the Pillow
  receiver's name and identifies the FFmpeg filter families `drawtext`, `subtitles`, and `ass`.
  Its allow list covers eight existing occurrences across seven qualified functions, including
  the whiteboard pilot diagnostics. Extra occurrences in those functions also fail the test.
  It checks source syntax and supported wrapper patterns. Dynamic runtime dispatch and
  correspondence between recorded values and rendered pixels require separate verification.

## Verification

- Targeted pytest passed all 62 tests in 4.91 seconds. The real-source test scanned
  `backend/src`. Synthetic cases covered Pillow and bound-method wrappers, the three FFmpeg
  filter families, and the allow-list boundary.
- Ruff and mypy passed on the two touched Python files.

## Known limit

A homonym that is also a real subject part still counts as spoken, such as "mai" in
"ngày mai" for a turtle or "thân" in "bạn thân".

## Before enabling

1. Obtain owner approval of the closed wording. Run the CPU-only sweep of every approved
   template and approved fact form, report dropped labels, and submit any proposed whole
   phrase additions for the owner's approval.
2. Record the strings, kinds, scenes, time ranges, and boxes at renderer and assembler sinks.
   Resolve numeric badge expectations for `LayerRenderer._leg_badges` and
   `LayerRenderer._explain`. A `count` record in this core represents a textual part label.
3. Give the worker independent expected values and an independent indication that text was
   composed. Apply label drops before drawing, log the count, and enforce the refusal decision
   before publication. Add the `DRAWN_TEXT` manifest section, hash, and receipt as planned.

The S4 measurement and S3 text-free frame changes have separate approval gates.
