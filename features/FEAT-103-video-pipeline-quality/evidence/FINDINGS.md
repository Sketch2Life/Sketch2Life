# Findings behind FEAT-103 (2026-11-29)

Source: the two videos of FEAT-101 (`evidence/whole_video/`, `evidence/second_video/`; the video files are kept on
this computer only) and the code at commit `f6d967b0`. Read only: nothing was changed, no GPU.

## Stillness, measured on the second video

`stillness.py`: 5 frames a second, grey, 320 x 180, the caption band left out. A step is "still" when under 0.2 % of
pixels change by more than 25 of 255. Run from the second video's folder.

| Scene | Seconds | Still | Mean pixels changed |
|---|---|---|---|
| 1 | 0.0 to 9.6 | 60 % | 1.90 % |
| 2 | 9.6 to 19.4 | **93 %** | 0.82 % |
| 3 | 19.4 to 29.3 | **98 %** | 0.35 % |
| 4 | 29.3 to 39.6 | 28 % | 5.06 % |
| 5 | 39.6 to 48.8 | 2 % (drawn set with moving effects) | 3.85 % |

## Causes read in the code

| # | Cause | Where |
|---|---|---|
| A | idle motion is `1 - held`, and any event but a move holds; an event ends where the next starts, so a scene's only label holds to the end | `renderer._pose`, `layer_scene._timed` |
| B | `plan_scene` skips a beat with no fact; story sentences are such beats | `domain/layer_scene.py`, `domain/layer_beats.py` |
| C | `goal` is the first prop right, middle, left; with no prop `go_to` becomes `cross`, `land_on` becomes `enter`. In the second video scene 1 says it lands on a flower that is only painted in the background; its stage move is `enter`, with no prop | `layers/setting.py`, `story_raw.json` |
| D | facts without a card are "Tranh của con có …" and "… đang ở trong bức tranh."; the director's rule against picture talk reads only the writer's sentences. The first is in the current code and its tests | `application/services/story_knowledge.py` |
| E | label places are scored against the subject and the taught box only | `renderer._places`, `renderer._label` |
| F | `layers_picture_unchecked` gives the picture up at once; decoration effects are left out only on a painted scene | `layers/painted.py`, `renderer.py` |
| G | the painter's fixed words | `deployment/modal/srs_v23/video_pictures.py` |

Causes C and D were partly changed after the second video (`../../FEAT-101-ai-knowledge-video-pipeline/plan/STABLE_OUTPUT.md`);
those changes have not met the models.

## Not checked

- A, B and C are read from code and one video; no test reproduces them yet (the plan writes them first).
- How the writer behaves with new rules, and how new painter words change the backgrounds: GPU only.
