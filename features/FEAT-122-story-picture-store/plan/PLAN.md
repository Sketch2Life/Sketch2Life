# Plan

## Storage layout (private object storage, no new table, no migration)

| Prefix | Content | Removed |
|---|---|---|
| `parent/<run_id>/pictures/<version>/` | redraws, character sheets, companions | run cancel/delete (existing prefix sweep); run closed (new cleanup) |
| `library/pictures/<version>/` | painted places and props | never by the app |

`<version>` (`PICTURE_VERSION`) is raised by hand when the picture prompts change.

## Changes

1. `infrastructure/story_video/picture_store.py`: copy the two prefixes to local folders before a
   render, upload new files after it; delete the run pictures of closed runs.
2. `SavedDrawingDesigner` accepts a folder that is chosen per render.
3. `PipelineVideoRenderer` runs the pipeline inside the store's per-run block.
4. `video_worker`: wire the store behind `SKETCH2LIFE_STORY_VIDEO_PICTURE_STORE` (default false);
   clean closed runs once an hour (runs finished in the last 14 days).
5. Unit tests with the in-memory storage.

A storage failure never fails a video; it only means a picture is painted again. A cancelled run
uploads nothing.

## Not included

- A "redraw the pictures" action (new API, UI, quota rules). Until then a redo keeps the pictures.
- A worker killed in the middle of a render loses that render's pictures.

## Open before real child data (ADR-0020)

Consent and retention rules for derived pictures are not decided. This plan only narrows retention.
