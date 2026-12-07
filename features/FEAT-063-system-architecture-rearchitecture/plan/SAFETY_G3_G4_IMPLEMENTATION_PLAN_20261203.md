# Plan: G3 (backgrounds and props) and G4 (final-video gate) implementation, 2026-12-03

Date: 2026-12-03. Owner feature: **FEAT-063**. Basis (read, not changed): `artifacts/SAFETY_FILTER_PLAN_SIGNED_20261201.md` (signed text plus Addendum 2026-12-02), `tmp/day30/receipt-g4-design.md` (design, owner answers 2026-12-02/03), `tmp/day30/g3-recheck.md` (source map). This plan is the separate implementation plan the design asked for. It turns decisions the owner already gave into four code steps; it adds no new product rule.

## What is already built (committed locally, `5fb85005` and earlier)

- Receipt store (`story.safety_receipts`, migration `20261203_sr_0001`), port, SQL adapter, `purge_run` on cancel/delete.
- Receipts for G0 (admission inputs), G1 (drawing, including refusals), G2 (story, primary/repair/fallback) and the refused-drawing deletion queue (F8).
- G5: owner mark with fixed reason codes, authorization by current assignment.
- G4 first step: pure function `verify_video_manifest` (`application/services/video_manifest_verification.py`, `domain/video_manifest.py`) with fixed block codes. **Not yet called by anything.**

## What is not built (this plan)

| Step | Gap |
|---|---|
| S1 | G3 safe by design: prompts for backgrounds and props are still built from model-written text (`setting_en`, `action_en` in `learning_timeline.py:73-91`); no code catalogue of approved places and props; no mapping of unknown values to the nearest approved code. |
| S2 | G3 interim check has no per-asset receipts: `check_safety_assets` (`layers/engine.py:659`) sends grids but the backend keeps no receipt per asset hash, so G4 cannot verify G3. |
| S3 | G4: nothing builds the manifest, and `verify_video_manifest` is not called before READY. |
| S4 | G4 final checks: no frame sampling, no check of the caption and narration texts against the approved story text. |

Not in this plan (stay open, listed in Known gaps): speech-to-transcript verification of the real audio (needs an evaluated ASR service and Modal credit), template receipts (wait for the V3 template record), the "cô" gender source, the receipt backup period (owner decides later), an approved pre-rendered background bank (target of the signed plan, later).

## Trust boundary used by this plan (owner to confirm)

The video is assembled in the backend's own video worker (`infrastructure/story_video/video_worker.py`, backend code in the backend's container), not in the Modal story worker. Modal only returns model outputs (narration audio, pictures, safety verdicts). The plan treats the backend video worker as the backend side of the boundary: it computes every hash itself from the bytes it holds (artwork, each background and prop, narration text and audio, captions, final MP4). It never accepts a hash declared by Modal. If the owner wants the manifest built by a different process than the one that assembles the video, this plan does not meet that and the item goes back to the owner. This is an assumption, written down, not a decision.

## Steps

### S1. G3 safe by design: approved codes only

- New domain catalogue `domain/story_video/approved_catalogue.py` (or the existing place the layers engine reads places from): the 12 approved place codes and 13 approved prop codes of the Addendum (exact lists there), the never-prop classes, and `nearest_place(text)`/`nearest_prop(text)` that map any value to an approved code (deterministic; unknown goes to a fixed default per family, never to free text).
- Prompt builders for backgrounds and props take only codes. `learning_timeline.py` no longer passes model-written `setting_en`/`action_en` into any image prompt; where the writer still produces them they are mapped to codes first and the mapped code is used. No child image or drawing-derived text reaches a background or prop prompt: a test inspects the prompt arguments at every generation boundary the recheck lists (`layers/backdrop.py`, props generation, `learning_timeline.py`).
- Tests: every place and prop code builds a prompt without free text; unknown and hostile strings ("súng", "lửa", brand names, a person name) map to approved codes and never appear in a prompt; never-prop classes are unreachable; a prompt test fails if any argument other than a code and fixed wording is present.
- Does not change which assets are generated for the current families (the approved codes include every code the six families use today: puddle, fallen_leaves, dry_branch, seaweed, cloud, flower, raindrops, rainbow, perch_branch, white_pebble, market_stall); a coverage test proves that.

### S2. G3 interim check: per-asset receipts bound to bytes

- `check_safety_assets` returns, for each distinct asset, its SHA-256 (of the bytes as generated, before thumbnailing) and the verdict of the grid that contained it. One grid per check as decided; split into two grids only above 9 tiles or below about 384 px per tile (Addendum), replacing today's 16-tile grids.
- The backend video worker writes one G3 receipt per asset hash (subject kind `ASSET_BYTES`) through the existing `SafetyReceiptRepository`: PASS for every asset of a PASS grid; for an UNSAFE or UNKNOWN grid every asset of that grid gets that verdict (a grid verdict cannot name one tile, so the strictest applies to all). UNKNOWN is retried once as the signed Outcomes rule says, then blocked. A refusal still writes its receipts before the generation is marked `SAFETY_BLOCKED`.
- A prop or background swapped after its check has a different hash and finds no PASS receipt (tested).
- Tests: per-asset receipts for PASS, UNSAFE, UNKNOWN-then-PASS, UNKNOWN-twice; missing checker blocks; swapped asset blocks at verification; receipts contain hashes and codes only.

### S3. G4: backend builds the manifest and the publication fence

- A backend builder creates the `VideoManifest` from the bytes the video worker holds: artwork hash, the G0 inputs, the story text bundle, every background and prop actually used (explicit empty lists), complete narration text, each narration audio hash, captions, and the MP4 hash computed by the backend on the assembled file. Ordinals are stable and deterministic.
- `ExpectedInputs` are read from the backend's own rows (the run's artwork, the approved story revision, the run's G0 receipts), never from the worker.
- Before READY (in `FixtureVideoRunner._conclude` and the Teacher path that reaches the same completion boundary; confirm both during the step), call `verify_video_manifest`. A block never stores a playable candidate, never issues playback, never claims a Teacher sample slot; it marks the generation `SAFETY_BLOCKED` with a bounded reason code and returns the run to script review (existing lifecycle). A blocked replacement never restores a hidden video. Accepted requests keep their quota unit.
- Revoked checker versions come from a configuration list (empty by default); the strictest decision wins (already in `verify_video_manifest`).
- Tests: a complete manifest publishes; every block code of `verify_video_manifest` is reachable through the runner and blocks READY; receipt-write failure blocks; concurrent publish does not double-claim a Teacher slot; at-cap and quota behaviour unchanged; both Parent and Teacher paths covered.

### S4. G4 final checks: frame sampling and text consistency

- Frame sampling policy (this is the policy the Addendum says is required): one frame from the middle of each scene plus the first and last frame of the video, at most 9 tiles in one grid (7 for the 5-scene band), at least 384 px per tile, sent through the existing picture-safety check (`video_assets_safety_v1`). The policy version is a constant recorded in the receipt. PASS gives a G4 receipt bound to the MP4 hash; UNKNOWN is retried once then blocks; UNSAFE blocks. The model's real detection quality is not measured by this plan; an image test set is required before real users (Known gap stays open, now with the exact policy named).
- Text consistency (no ASR): the captions and the narration text in the manifest must equal the text the G2 receipt covers, by hash of the same canonical form; any difference blocks. The real audio is not transcribed by this plan.
- Tests: frame selection is deterministic and covers every scene; a PASS, an UNSAFE and a repeated UNKNOWN frame grid; a caption text that differs from the approved story text blocks; the receipt is bound to the MP4 hash and a different MP4 finds no receipt.

## Acceptance

- All new behaviour covered by tests named after behaviour; backend focused gate and Modal suite stay within `tmp/day30/backend-r4.lst` and `tmp/day30/modal-final2.txt`; contract tests for any touched route; PostgreSQL integration tests for the publication fence (throwaway server, as in the G5 tests); ruff, mypy on touched files, `git diff --check`, `python tools/validate_repository_security.py`, `python tools/validate_architecture.py`.
- No Modal call, no real model call and no child media in any test or log. Real model evaluation of G3 and G4 (an image set) is a later step needing the owner's credit report and go.
- A short evidence note per step under `tmp/` (report), and `features/.../evidence/` entry at the end.

## Boundaries

- Implementation by Codex terra (default ladder); one commit per finished step by explicit paths, only when the owner asks. No push.
- Open choices for the owner (do not block code): the trust-boundary assumption above; the frame count and tile size of S4; the grid size rule (9 tiles, 384 px) is the owner's 2026-12-02 decision and is used as is.
