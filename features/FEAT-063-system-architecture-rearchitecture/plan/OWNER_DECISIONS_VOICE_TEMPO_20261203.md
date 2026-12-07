# Owner decision: voice tempo 0.91 (2026-12-03)

Relayed from the owner's chat by the coordinator session, after the first real render. This note records a decision;
it is not a task approval entry.

## Decision

1. Implement `VOICE_RATE_CONTROL_PLAN_20261203.md` now.
2. Option A: the backend stretches each clause with `ffmpeg atempo` before planning.
3. Allowed tempo values: 1.0 and 0.91. Any other value is refused.
4. Tempo 0.91 applies to walker4 only.
5. The 30 to 38 s limits, the silence and gap gate behaviour and the templates do not change.

## Implemented (not committed by the story writer session; no deploy, no Modal call)

- The story writer sets `voice_tempo` in the learning block: 0.91 for a walker4 subject in the voice-fitted video
  (five scenes of seven seconds), otherwise the field is absent, which means 1.0.
- The backend stores it, reads it in every planned-length estimate and in the scene durations, stretches each clause
  before the audio is analysed, and fails the run if the stretch is unavailable or fails. It never renders at 1.0
  instead.
- The video run configuration hash includes the tempo when it is not 1.0. The Modal narration cache keeps the raw
  clips and is unchanged.

## Writer family and renderer family

The writer chooses the tempo from the subject's motion family (walker4: walker, crawler and the other four-legged
kinds). The renderer reads its own family from the drawing; `legs` is its walker4. The backend does not recompute the
writer's family. When the two disagree:

| Writer | Renderer reads | Tempo used | Silence gate (log only) |
|---|---|---|---|
| walker4 | `legs` | 0.91 | evaluated |
| walker4 | another family | 0.91 (stored value, so the audio matches the accepted estimate) | `NOT_GATED` |
| not walker4 | `legs` | 1.0 | evaluated, on audio at 1.0 |
| not walker4 | another family | 1.0 | `NOT_GATED` |

The video worker logs `video_voice_tempo` with the tempo and the renderer family for each run. Whether the renderer
family should overrule the writer is not decided.

## Offline measurement on real voice clips (no Modal call)

| Clips | Tempo | Raw silence | Longest gap | Gaps over 900 ms | Walker4 gate | Video length |
|---|---|---|---|---|---|---|
| Cat story, kept clips | 1.0 | 40.1 % | 1576 ms | 7 | FAIL | 32.21 s |
| Cat story, kept clips | 0.91 | 34.4 % | 1376 ms | 4 | FAIL | 32.21 s |
| Run dfad1023 (dog), as rendered | 1.0 | 37.1 % | 1106 ms | 6 | FAIL | 30.58 s |
| Run dfad1023, rebuilt from cut clips | 1.0 | 36.7 to 36.9 % | 1094 to 1101 ms | 5 to 6 | FAIL | 30.58 s |
| Run dfad1023, rebuilt from cut clips | 0.91 | 30.6 to 30.7 % | 954 to 955 ms | 2 to 3 | PASS | 30.58 s |

The dog clips were cut at their silences out of the final MP4 (14 clauses, texts read from the burned captions), at
three detection thresholds; the AAC audio was therefore decoded once more, and the rebuild at 1.0 shows the error of
the method. The cat story still fails the gate at 0.91: it was written before the longer walker4 sentences.

Planned length hardly changes with the tempo, because the caption reading rate (14 characters per second) bounds most
caption slots. The tempo mainly turns silence into speech.

## Deploy order

Update the backend and the video worker before, or together with, the story writer worker. An older backend drops
`voice_tempo` and checks the scene durations at 1.0.

## Open

- A listening check of 0.91 on a real render with the new code.
- The other five families stay at 1.0.
