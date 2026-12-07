# Addendum: storing the story source (stage S5 of the script plan), 2026-12-03

Feature: FEAT-063. Status: **AWAITING_APPROVAL**. Base plan: `STORY_SCRIPT_THINKING_PLAN_20261203.md` (SHA-256 `2D97916E...0F02`), stage S5, held by the OD-5 condition of `OWNER_DECISIONS_SCRIPT_20261203.md`. Nothing here is implemented before a separate approval line in `approvals/TASK_APPROVAL.md`.

## What is stored

Two new keys inside the learning block of a story, which is part of `story.story_revisions.story_content` (JSONB). No new table and no new column, so no migration. It is still new persisted data and is treated as a schema change.

| Key | Type | Values |
|---|---|---|
| `script_source` | string | `MODEL`, `MIXED`, `TEMPLATE` |
| `scene_sources` | array of strings, one per scene of the story | each `MODEL` or `TEMPLATE`, in scene order |

The length of `scene_sources` equals the scene count of the story, which depends on the age band (`BANDS` in `domain/learning_script.py`): 5 scenes for 36-71 months, 6 for 72-107 and 7 for 108-120.

Consistency: `MODEL` means every entry is `MODEL`, `TEMPLATE` means every entry is `TEMPLATE`, `MIXED` means both occur; a length that differs from the number of learning scenes is invalid. No text, prompt, draft, reason or content hash is added. Both keys are optional as a pair: a story without them is valid and means "not recorded", never `MODEL`. They are deleted with the revision and the run.

## Order of validation and hashing

1. `check_learning_script` validates the pair against the learning scenes it has just accepted. An invalid pair is left out of the block it returns, with a log line that holds a code only. This happens before `complete_story_revision` is called, so before the G2 decision and receipt and before anything is stored.
2. The hashes do not cover the pair, valid or not, and stay that way:
   - the revision hash `story_sha256` is the digest of the normalized story draft, from which the learning block is removed first (`application/services/story_output.py`, `normalize_story_output`);
   - the G2 digest takes from the learning block only each scene's `key_term` and each fact's `text` (`application/services/story_output_receipts.py`, `displayed_fields`);
   - the story digests of the final-video manifest are built with the same `displayed_fields` (`application/services/video_manifest_builder.py`, `story_text_digest`).
3. The pair is metadata about the narration. It is never added to `displayed_fields`, to the draft that `story_sha256` covers, or to a manifest section.

## Changes

1. Update `artifacts/DATA_TABLE_REGISTER.md`, row `story.story_revisions`: the two keys, their type, values, optionality, meaning, and retention (deleted with the revision and the run).
2. Worker: write the pair into the learning block (`deployment/modal/srs_v23/language_audio_app.py`, `_learning_story_response` only; `story_writer/staging.py`).
3. Backend: accept and validate the pair (`domain/learning_script.py`, `infrastructure/ai/modal_function_client.py`). A pair that breaks the rules is dropped and logged by code; it never fails a story.
4. No client shows it. Every client response that carries the learning block or the story content is checked, and the two keys are removed from it.
5. `STAGING_NOT_USED` stays as it is.

The writer paths for 6 and 7 scenes were not traced for this addendum; the implementer cites where each writes the pair, or reports that it writes none. The producer of `MIXED` is stage S3. Until S3 exists the worker writes `MODEL` or `TEMPLATE` only.

## Acceptance

- Stored pairs obey the types, the length and the consistency rule, tested for all three age bands (5, 6 and 7 scenes); a test shows each broken form, including a wrong length in each band, is not stored and the story still succeeds.
- A new story whose pair is dropped has the same revision hash and G2 digest as the same story without the pair, keeps that hash when it is read and confirmed again, and passes G4.
- Old stories without the keys load, confirm, render and publish as before.
- The story hash and the final-video manifest digest of an existing story are unchanged.
- No teacher or parent response contains either key (tests on every route that returns story content).
- Deleting the run leaves no value behind.
- The register row describes both keys, including the length rule of the three bands.
- Writer and backend suites show no new failure.

## File allowlist

The files named in "Changes", the response mappers that item 4 finds (listed in the report before they are edited), and tests: `backend/tests/unit/test_learning_story_wiring.py`, `test_learning_script.py`, `test_video_publication_stored_story.py`, new tests for items 3 and 4, and the matching writer tests.

## Not in this addendum

Showing the source to anyone, statistics over it, backfill of old stories, logging model drafts.
