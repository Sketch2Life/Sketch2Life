# FEAT-099 T1: previews from the `layers` engine (2026-11-27, CPU only)

Made by `../engine_demo.py`: twelve silent videos (`<subject>.mp4`, 960x540), `contact_sheet.png` (one moment of each
scene) and `report.json`.

| Check over all twelve | Result |
|---|---|
| Subject outside the frame | 0 frames |
| Label over the drawing, or over what is taught | 0 |
| Render time | about 4 to 8 s for 35 to 42 s of video |
| One 10 s scene at 1280x720, with moving parts, including the cutting | 3.3 to 6.1 s (limit in the plan: 18 s) |
| Fact scenes shown with their intended picture | 44 of 58 (76%; the plan asks at least 80%) |

The 14 fallbacks: 9 "use" and 1 "change" facts have no approved picture yet, 2 facts name a part the drawing does not
have (proboscis, steering wheel), and 2 counts do not match the drawn pieces (a side view shows two of four legs).

## What stands in for later work

- The drawings are generated from the app's drawing recipes, so **parts are located from the recipe**. Real drawings
  need a mask and a part finder or the adult's taps (S7); nothing here measures that.
- The facts are the knowledge cards, all still drafts; house and rocket use sentences about the drawing only.
- No voice: sentence times are estimated. Captions are drawn by the demo script.

## Not in the engine yet

- Since S7 (2026-11-28) these videos were rendered again with moving parts (`parts_move` in `report.json`): legs in
  five of the animals, tail and wings in two; the cat and the car stay whole. Legs walk only in a sentence about
  moving, and these fact sentences have two such moments. See `../parts/` for every drawing with parts.
- This demo still draws the plain background and places parts from boxes; the layered places and the bending rig of
  Rev 8 are shown in `../bend/` and are used by the engine in the backend.
- The reveal is a sweep, not stroke by stroke.
- The backend can select the engine (`SKETCH2LIFE_STORY_VIDEO_ENGINE=layers`); **by default the app still makes videos
  with the video model**, and no video has been made through the app with `layers`.
- Rendered again on 2026-11-28 after Rev 8: the report is the same apart from timings.
