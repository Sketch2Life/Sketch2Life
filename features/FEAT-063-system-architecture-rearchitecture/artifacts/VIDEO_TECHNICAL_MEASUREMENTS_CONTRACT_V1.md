# Contract: video technical measurements, version 1 (proposed storage, 2026-12-03)

Feature: FEAT-063. Decision: `plan/OWNER_DECISIONS_PACING_STORAGE_CHECKS_20261203.md` item 2. Status: contract written first; the column that holds it is not created yet (see `plan/VIDEO_PACING_MEASUREMENTS_STORAGE_PLAN_20261203.md`).

## Place

`story.video_generations.technical_validation_measurements` (nullable JSONB), part of the technical-validation result of the row. Producer: the backend video worker, from the final MP4 it composed. Written in the same transaction as the technical-validation outcome. It is deleted with the run.

## Document

| Key | Type | Meaning |
|---|---|---|
| `schema_version` | string, `sketch2life.video-technical-measurements.v1` | version of this document |
| `raw_silence_share` | number, 0 to 1, 4 decimals | silent time over the whole duration (`ffmpeg silencedetect`, -40 dB, 0.05 s) |
| `longest_gap_ms` | integer >= 0 | longest silent stretch |
| `gaps_over_900ms` | integer >= 0 | silent stretches longer than 900 ms |
| `voice_rate` | number, `1.0` or `0.91` | tempo the narration was rendered at |

These are the five keys: the contract version and the four numbers of the owner decision. All five are required and no other key is allowed. No text, label, name, reference or hash of content.

## Units

- `schema_version`: the exact string above; it is the contract version.
- `raw_silence_share`: a fraction of the whole duration (`0.279` means 27.9 %), never a percent.
- `longest_gap_ms` and the 900 limit of `gaps_over_900ms`: milliseconds; `gaps_over_900ms` is a count.
- `voice_rate`: a tempo factor without a unit (`1.0` is the unchanged voice).

## Rules

- NULL means not measured (older rows, a failed measurement, or a run that ended before composition). A reader never treats NULL as zero or as a pass.
- The values are a quality record. They gate neither publication nor playback; `technical_validation_state` is not derived from them.
- A resumed composition replaces the document with the numbers of the file that is concluded.
- The document is not part of any client response in this version.
