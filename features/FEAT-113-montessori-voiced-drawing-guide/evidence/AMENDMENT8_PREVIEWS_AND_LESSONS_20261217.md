# Amendment 8: two previews, lessons that say what things do (2026-12-17)

## UI
Preview panel has a switch "Pop-up bài học" / "Nét vẽ từng bước" (`GuideDrawPreview.tsx`). The drawing view shows the faded crayon cover, earlier
parts black, the current part red, step buttons and Phát. It uses the teacher's `drawing` layer while editing, the system strokes otherwise.
Checked in the browser (teacher account, dog guide): switch works, play stepped to step 3. Tests: 2 new (web total 34 pass), `tsc` clean.

## Lessons
`evidence/author_packs_polish.py` rewrites 40 steps: car 5, bicycle 6, boat 4, train 2, airplane 1, doctor 6, teacher 3, chef 3, police 1,
firefighter 2, cat 2, dog 2, chicken 2, elephant 1. Each now says what the part does (animals: move/eat/live; vehicles: what for and how it runs;
jobs: what the person does and how). Limits kept (backend pack tests pass, 103 guide tests pass). Voice clauses of those steps were rebuilt,
so their audio hash changed: **those 40 steps have no audio until re-rendered**. In the app a missing clip is silent (the tour runs on a timer).
The voice model (VieNeu) is no longer on this machine; a new download needs the owner's yes. Facts are author text, packs stay DRAFT.

## Videos
Commons search for doctor, teacher, stethoscope, classroom gave nothing usable (historical newsreels). A Vietnamese web search found no verified
kids' video either, so no link was invented. Three earlier-downloaded candidates were checked, trimmed to 8 s silent VP9 and added with licences:
elephant_feed (elephant thân), boat_row (thuyền thân), fish_aq (cá vây dưới). Rejected after looking: cat_sleep and chef_beans (English text
overlays), car_night, police_rome, dog_play (too dark or far), dog_run (far, watermark), bike_girl (tiny, far), cat_tail.
Doctor and teacher remain without clips; a teacher can paste a YouTube/Vimeo link in the step editor.
