# DAY44-RIG2 — Duck and chicken walk

## Current routing

The story writer recognizes **vịt** and **gà** as `bird`, whose motion family is `flyer`. That route offers flight, landing, and shared travel actions. The approved fallback looks up the subject separately. Its flyer list excludes both bare names, so an eligible Vietnamese label takes the static last-resort template. The other bird plot fallback uses flight staging. [Writer family](../../../deployment/modal/srs_v23/story_writer/kinds.py#L28) · [Approved subject lookup](../../../deployment/modal/srs_v23/story_writer/fallback.py#L194) · [Static fallback branch](../../../deployment/modal/srs_v23/story_writer/fallback.py#L362) · [Bird plot fallback](../../../deployment/modal/srs_v23/story_writer/fallback.py#L497)

For a recognized duck or chicken, renderer preparation forces `wings` over the reader's result and chooses `float`. It can flap a safely cut wing and tuck accepted leg masks in flight. An unsuccessful cut leaves the drawing whole. A generic travel action still fails to produce grounded, alternating steps because the selected family takes the flight pose path. The existing bending rig can already accept two or four legs in the generic `legs` family. Where candidate selection looks for a quadruped, it prefers four. [Backend selection](../../../backend/src/sketch2life/infrastructure/story_video/layers/engine.py#L510) · [Motion profile](../../../backend/src/sketch2life/infrastructure/story_video/layers/engine.py#L568) · [Four-leg candidate preference](../../../backend/src/sketch2life/infrastructure/story_video/layers/engine.py#L289)

## Renderer and replay

The local renderer accepts `family="bird_walk"` with a side-facing direction and two leg masks. It checks the actual silhouette below the body for two separately attached branches, uses the masks to identify them, and transfers the entire source footprint of each branch, including toes and antialiased edges. The fixed collars keep the legs attached. The wing, tail, and body share one layer. The foot and toe section moves as a unit, the two legs alternate stance and swing, and vertical extension compensates for the body bob. A connected bridge between the feet, an unidentifiable leg, incompatible foot heights, or an unsafe pose leaves the subject whole. Fixed entry and exit crossings also use whole-drawing travel if their clock would demand an unreadably quick step or too much reach. [Cut and pose checks](../../../backend/src/sketch2life/infrastructure/story_video/layers/bend.py#L837) · [Walk planning](../../../backend/src/sketch2life/infrastructure/story_video/layers/renderer.py#L878)

The [local comparison sheet](../../../tmp/day44/rig2/comparison.png) uses synthetic crayon drawings and real `LayerRenderer.frames` output. I opened and inspected it. It shows whole-drawing duck travel, the short-legged duck walk, thin and toed chicken legs, and the whole-drawing fallback with touching feet. In the accepted cuts, the wing and tail stay attached while the legs change pose. The duck's stance changes are smaller than the chickens' because of its shorter legs. Fixtures verify alternating lifts, both feet's stance positions, one connected silhouette, alpha coverage and original pixels in each cut, and whole-drawing fallback for touching legs and a missing mask.

On the 640 × 360 replay clock, the measured planted-foot drift was at most 2 px horizontally and 1 px vertically. Peak swing clearance was 3 px per duck foot and 8 px per chicken foot. The scene walk can cover a shorter distance when the requested way exceeds the legs' reach on that clock. Future ground staging with a required destination needs to fit the target distance and available time to the approved rig.

To regenerate the sheet from `backend/` using the local virtual environment, run

```powershell
.venv/Scripts/python.exe -B -c "import sys; from pathlib import Path; sys.path.insert(0, 'tests/unit'); from test_layer_two_legged_bird import write_comparison; write_comparison(Path('../tmp/day44/rig2/comparison.png'))"
```

## Wiring still needed for a story to ask for this walk

1. **Story writer.** Add a duck/chicken ground-walk choice gated by the rig check to `motion_family` and `_plot_direction`. Register its ground actions and renderer mapping in `FAMILY_ACTIONS` and `RENDERER_FAMILIES`. Connect that choice to the existing, conditionally approved walker sentences via the subject and template routing in `approved_subject`, `template_section`, and `approved_rows`. The plot path should also keep the grounded action through `_plot_directions`, whose bird-specific landing logic currently follows the subject kind. [Family and renderer mapping](../../../deployment/modal/srs_v23/story_writer/kinds.py#L78) · [Plot direction](../../../deployment/modal/srs_v23/story_writer/kinds.py#L139) · [Template selection](../../../deployment/modal/srs_v23/story_writer/fallback.py#L96) · [Subject matching](../../../deployment/modal/srs_v23/story_writer/fallback.py#L193) · [Fallback rows](../../../deployment/modal/srs_v23/story_writer/fallback.py#L362) · [Stage action handling](../../../deployment/modal/srs_v23/story_writer/staging.py#L233)
2. **Backend.** Carry the drawing-specific check result into story planning, and carry the selected ground-walk mode into video preparation. Today the video pipeline lays out an existing story before it prepares the drawing for rendering. The current stage action already carries a shared action such as `cross`, so that action alone cannot distinguish a walk from a flight. In `LayersScenePreparation._made`, choose `bird_walk` and grounded `travel` for that explicit mode, using the two leg masks and direction from the reader/cutter path. The reader already supports individual leg parts, so the internal rig name does not need to be a reader family. Include the family in `_TRAVELLERS` for timed narration and handle `go_to` in `setting_of` so its ground target survives when available. [Video layout and preparation](../../../backend/src/sketch2life/application/video_pipeline/orchestrator.py#L381) · [Stage action input](../../../backend/src/sketch2life/domain/layer_stage.py#L283) · [Family selection](../../../backend/src/sketch2life/infrastructure/story_video/layers/engine.py#L521) · [Motion selection](../../../backend/src/sketch2life/infrastructure/story_video/layers/engine.py#L568) · [Part masks](../../../backend/src/sketch2life/infrastructure/story_video/layers/engine.py#L611) · [Part request](../../../deployment/modal/srs_v23/part_request.py#L53) · [Travel and goal handling](../../../backend/src/sketch2life/infrastructure/story_video/layers/engine.py#L182)

## Checks

- The focused bird rig suite passed all 5 tests.
- The full layer and video pipeline unit run, including the LEGS4, flight, person, and vehicle regressions, passed **803 tests** in 400.51 s with 438 Pillow deprecation warnings. It used the backend virtual environment, `-B`, `-p no:cacheprovider`, and `--basetemp=../tmp/day44/rig2/pt`.
- Ruff `--no-cache` passed on `bend.py` and the new test. It reported eight `E501` violations in `renderer.py`, all reproduced on HEAD. `git diff --check` passed.

## DAY44-DUCK: short-leg bob, 2026-12-04

The short-legged rig now uses a step-timed vertical bob of up to 3 px at 640 x 360,
limited to 14% of the walking leg length. It adds no body rotation (0 degrees) and
does not change stride planning. The test duck's body top moves 3 px in the sampled
walk, compared with 1 px before. Both chicken fixtures retain their first 30 rendered
frames byte-for-byte, pinned by hashes recorded before this change.

The [comparison](../../../tmp/day44/duck/comparison.png) and
[animation](../../../tmp/day44/duck/duck.gif) show the actual renderer output. I
opened the sheet: the duck's vertical motion is subtle, and its short feet remain
hard to read; the chicken's alternating steps are more obvious. The dark chicken
leg at 1.00 s has a zigzag from the existing knee-leading deformation applied to
the already slanted leg and its flat toe section. It is unchanged; altering it would
change the approved chicken frames.

This remains incomplete against the planted-foot requirement for the mirrored duck.
Over 89 sampled poses, the foot-colour bounding-box measurement gave maximum horizontal
drift of 2.5 px both before and after this change, versus 1.5 px before and 2 px after
for the right-facing duck. Vertical drift was 0 px in these samples. The existing
2 px horizontal limit therefore fails for the left-facing fixture even on the original
code. Right-facing samples retain a single connected silhouette and stay inside the
5% safe area. Visual approval is still required before wiring.

The focused suite passed 7 tests. The full layer and video pipeline run passed
805 tests with Pillow deprecation warnings. Ruff passed on the test file and
reported the same eight previously documented E501 findings in `renderer.py`.

## DAY44-DUCK2: visible waddle, 2026-12-04

The duck rocks about a low pivot between the two leg collars as each foot lifts.
The head, wing, and tail turn with the torso. The upper legs follow the turn at
the collars, and the soles translate to their scheduled positions. The staged
path reserves 21 px of extra horizontal room for the tilted fixture. Compared
with HEAD `a8da74d5`, the walk still covers 105.253 px with a longest step of
13.854 px.

| Facing | Peak tilt from rest | Vertical bob | Maximum planted-foot drift (x, y) |
| --- | --- | --- | --- |
| Right | -6.05 to +5.89 degrees | 6 px | 0 px, 0 px |
| Left | -5.89 to +6.05 degrees | 6 px | 0 px, 0 px |

Tilt comes from the rendered beak and tail centroids. Bob is measured after
accounting for this rotation. Drift is the range of the foot-colour bounding-box
positions within each stance across all 144 frames per direction at 640 x 360.
Every sampled pose kept one connected silhouette, clear padding around all its
edges, and the 5% stage margin. The opaque collar samples stayed covered through
both tilt peaks. All 576 rendered chicken frames match HEAD byte-for-byte, across
the thin and toed fixtures in both directions.

The [side-by-side GIF](../../../tmp/day44/duck2/duck.gif) compares three seconds
of the right-facing walk at 640 x 360 per panel. The [contact sheet](../../../tmp/day44/duck2/sheet.png)
shows both directions over one stride, with gaps of at most 0.125 s between
samples and a width of 1590 px. I inspected the sheet and a GIF frame at peak
tilt. The body tips in alternating directions while both collars stay joined and
the planted sole holds its position. The frames await owner visual approval
before any story wiring.

The focused bird suite passed 12 tests. The requested layer and video pipeline
run passed 810 tests in 452.55 s with 438 Pillow deprecation warnings. Ruff passed
on `bend.py` and the bird test file. The eight `E501` findings in `renderer.py`
also occur on HEAD. `git diff --check` passed.

An extra scale check found zero stance drift in the sampled 320 x 180 and
1280 x 720 walks. At 320 x 180, the 128-alpha mask separates one beak-edge pixel
in one right-facing sample. The antialiased pixels remain connected in the
rendered image.

## Owner review and production-size check, 2026-12-04

The owner approved the duck waddle. Checked by the coordinator at the same 128-alpha mask, 144 frames per direction:
no separate silhouette piece at 1280 x 720 or 640 x 360 in either direction; at 320 x 180, two right-facing frames
show one separate beak-edge pixel. Nothing was changed.
