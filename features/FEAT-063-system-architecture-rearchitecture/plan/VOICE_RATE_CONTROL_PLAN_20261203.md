# Plan: voice rate control for the learning video (2026-12-03)

Status: **option A implemented 2026-12-03 for walker4** (not committed by the story writer session; no deploy, no Modal
call). Decision, differences from this proposal and offline measurements: `OWNER_DECISIONS_VOICE_TEMPO_20261203.md`.
The text below is the proposal as written before implementation. This note is not a task approval entry.

Basis: `OWNER_DECISIONS_PACING_RAW_20261203.md`, the measurement section of `WALKER4_WISH_VARIANT_PROPOSAL_20261203.md`
and `FAMILY_TEMPLATE_LENGTH_PROPOSAL_20261203.md`.

## Goal

Speak the narration at a tempo of 0.91 where the owner allows it, and make every planned-length estimate use the same
tempo, so that what is accepted at review is what gets rendered.

Tempo alone does not solve the five short families: with their current templates raw silence at 0.91 is still
37-59 %. It is useful together with the longer sentences (approved and applied; synthetic voice, 0.91: at most 34.4 %
raw; calibrated gap predictor: longest 990 ms, no case with more than three gaps over 900 ms; with +208 ms per gap 18
to 40 cases per family have more than three). Those figures are without the rate control, which does not exist yet:
at rate 1.0 raw silence of these families is 33.7-40.3 %.

## Choice: where the tempo is applied

| | A. Backend tempo step (`ffmpeg atempo`) | B. Voice engine speed setting |
|---|---|---|
| Availability | `atempo` is a standard ffmpeg filter; the video worker already runs ffmpeg | **Not confirmed**: `vieneu==3.8.3` is not installed locally and no code passes a speed value |
| Worker input | Unchanged (`text`/`texts`, `voice`) | New `tempo` field in both narration functions and their input checks |
| Worker clause cache | Unchanged: it keeps the raw voice | Key must include the tempo |
| Effect | Exact and repeatable on the same clip; pitch kept; pauses inside a clause stretch too | Depends on the engine; may change prosody or be ignored |
| Comparison cost | One synthesis gives both 1.0 and 0.91 | Two syntheses, which may differ for other reasons |
| Deploy | Backend / video worker only | Modal redeploy |
| Risk | Slight time-stretch artefacts: needs listening | Unknown until the engine is inspected |

**Recommendation: A.** B is worth a look only if A sounds wrong.

## Design (option A)

1. **One allowed set**: tempo is `1.0` or `0.91`. Any other value is refused.
2. **One source per story**: the story writer worker takes the tempo from a table by motion family (in
   `story_writer/planned_length.py`), uses it for its own pacing, and returns it with the script. The backend accepts
   it, stores it in the learning block as `voice_tempo`, and reads it from there everywhere. A missing value means
   `1.0`, so stored stories behave as today. The backend does not work out the motion family a second time.
3. **Apply before measuring**: stretch each clause WAV right after synthesis and before `analyse_wav`, so quality
   checks, edge trimming, scene fitting, captions and the assembled track all see the same audio. Output stays 16-bit
   PCM at the input sample rate. At tempo 1.0 the bytes pass through untouched.
4. **Fail closed**: if the tempo step fails, the video run fails with a stable code. It must not fall back to 1.0,
   because the accepted plan assumed 0.91.
5. **Same rate in both estimates**:
   - Worker: `15.74 * tempo` letters per second and `21.6 / 340 / tempo` seconds per letter.
   - Backend: `15.74 * tempo` in `application/video_pipeline/planned_length.py` and in `scene_seconds_for`
     (`SPEECH_LETTERS_PER_SECOND * tempo`).
   - The caption reading rate (14 characters per second) does not change.
   - `check_planned_length` at story output and after an adult edit receives the story's tempo.

## Cache keys

- Worker narration cache (`narration_set.py`): unchanged under A. It holds the unstretched clip, keyed by model
  revision, voice and text, and the request sent during review stays valid.
- Any backend copy of **stretched** audio, now or later, must be keyed by the raw clip's SHA-256, the tempo and the
  stretch filter version. At tempo 1.0 no new key is needed.
- Anything that identifies a video run's inputs must include `voice_tempo`, so that a video made at one tempo is never
  reused for the other. Before implementation, confirm which run and manifest digests are built from the stored
  learning block; the composed-bytes hash of the video manifest already changes with the audio.
- Under B instead: the worker key becomes revision, voice, tempo, text (tempo omitted at 1.0 to keep today's entries).

## Which families

| Family | First setting | Moves to 0.91 when |
|---|---|---|
| walker4 | 1.0 | After a real-voice listening check at 0.91 is accepted by the owner |
| walker2, flyer, swimmer, vehicle, static | 1.0 | A real-voice listening check of that family is accepted (the longer sentences were approved 2026-12-03) |

The table applies to model-written and fallback stories of a family alike.

walker2, flyer, swimmer, vehicle and static have **no silence or gap gate** until rate 0.91 exists in code and one
real-voice render per family has been measured (owner review of the template proposal, 2026-12-03). The credit
estimate for those renders is in `FAMILY_TEMPLATE_LENGTH_PROPOSAL_20261203.md` (suggested ceiling USD 0.50, price
rates not checked); the spend is not approved yet.

Gap gate (decided, `OWNER_DECISIONS_PACING_RAW_20261203.md`): measured on the raw real assembled audio of each run;
synthetic tests use the calibrated predictor (mean offset -5 ms) as a regression check. With it walker4 at 1.0 fails
in 74 of 84 fact cases and 8 of 8 owner cases, and passes all of them at 0.95, 0.91 and 0.88. What a failing run does
is not decided: until then the verdict is recorded and logged only. The tempo change does not alter this.

## Files that would be touched

| File | Change |
|---|---|
| `deployment/modal/srs_v23/story_writer/planned_length.py` | Allowed tempo set, family table, tempo argument in all estimates |
| `story_writer/fallback.py`, `story_writer/pipeline.py` | Pass the family tempo to pacing, band checks and the run report; return `voice_tempo` |
| `deployment/modal/srs_v23/learning_story.py` | Carry `voice_tempo` in the learning block |
| `backend/src/sketch2life/domain/learning_script.py` | Accept and keep `voice_tempo`; tempo in `scene_seconds_for` |
| `backend/src/sketch2life/application/video_pipeline/planned_length.py` | Tempo argument |
| `application/services/story_output.py`, `application/services/story_run_lite.py` | Pass the stored tempo to `check_planned_length` |
| `application/video_pipeline/learning_timeline.py`, `orchestrator.py`, `ports.py` | Read the tempo; apply a tempo port before `analyse_wav` |
| New adapter in `infrastructure/story_video/` | `ffmpeg atempo` runner, no shell; owned by the video session |
| `infrastructure/story_video/video_worker.py` | Wire the adapter |
| Modal response acceptance (`infrastructure/ai/modal_function_client.py`) | Only if the response is checked field by field; confirm first |

`interfaces/http/app.py` (prepare-ahead) needs no change under A. Several of these files have uncommitted work from
other sessions; the change should start after that work is settled.

## Tests

- Parity: worker and backend give the same planned scene lengths at 1.0 and at 0.91 for the same narrations.
- A stored learning block without `voice_tempo` plans and renders exactly as today; a value outside the set is refused.
- Edit after review: the planned-length check uses the stored tempo.
- Orchestrator: the tempo step runs once per clause before analysis; at 1.0 it is not called; its failure fails the run
  and never renders at 1.0.
- Adapter: command shape with a fake runner; with ffmpeg, a generated tone comes out longer by 1/0.91 within a small
  tolerance and in the same format.
- Pacing: walker4 and the five families, all fact forms and both names, at both tempos: total within 30-34.9 s; raw
  silence reported; gaps checked with the calibrated predictor as a regression check, blocking nothing.
- Model-written stories at 0.91: count how many more are refused with `LEARNING_PLAN_OVER_BAND_LIMIT` on the stored
  test drafts. **Not measured yet**; a slower voice leaves room for about 9 % less text near the band limit, and the
  38 s hard limit must still hold.

## Real-voice check before enabling

1. Owner approves the Modal spend; the credit estimate is given first (see the template proposal; not approved yet).
2. For one story per family, synthesize the clauses once (narration only).
3. Compose locally at 1.0 and 0.91, and report planned and real total, raw silence and raw gaps for both.
4. Attach both audio files. The owner listens and accepts or rejects 0.91 per family.

The synthetic figures carry a real-voice offset: on five earlier renders, real raw silence minus the
definition-matched synthetic value was between -2.2 and +2.7 points. Time stretching has not been measured on a real
clip at all.

## Order of work

1. Owner decisions: option A, the family table, the longer sentences.
2. Estimates and stored field with parity tests (everything still at 1.0).
3. Tempo adapter and orchestrator step.
4. Real-voice check; then flip families one at a time in the table.
