# FEAT-099 status

**State:** IN_PROGRESS (2026-11-28) on `feature/feat099-cpu-video-engine`. Rev 8 built and measured; Rev 9 built and
tested offline, waiting for the owner's view and for GPU batches (`plan/GPU_BATCH_REV9.md`). Nothing committed after
`f8eaaa89`.

| Step | State |
|---|---|
| S1 one drawing-guide level | done, tests pass; app not rebuilt |
| S2 interest filter | done, tests pass |
| S3 age rules for the story writer | done, offline tests only; worker not redeployed |
| S4 SRS amendment draft, licence check | drafted, not applied, not signed |
| S5 engine core | done |
| S6 templates and fallbacks | done; use, change and compare wait for approved pictures |
| T1 owner watches `evidence/engine/` | passed 2026-11-28 |
| S7 parts from boxes | done on synthetic drawings (`evidence/parts/`) |
| Rev 8 P0 scoring set, scorer, part reading, SAM 3 worker | done, offline tests with fake models |
| Rev 8 P2 mask cleaning and hidden-area fill | done on synthetic masks |
| Rev 8 P3 bending rig | done on synthetic masks (`evidence/bend/`) |
| Rev 8 P4 places with layers, contact shadow, background set tools | done; 14 painted drafts wait for the owner's yes |
| Rev 8 P5 engine in the backend, switch, scene pictures in the app | done, offline tests; **not run end to end**, app not tried on a device |
| P1 measuring batch | run (names on 117 drawings, box routes on 48): **no route meets all three bars**; painted four-legged animals move on none (`evidence/parts_bench/`) |
| Part reading with 0 to 1000 boxes | deployed to `dev`; 48 of 48 read, boxes sit on the parts |
| One complete video outside the app | made, 60 s, bee, draft background (`evidence/full_video/`); the owner has not judged it |
| G1 route choice | open |
| T1 for Rev 8 (painted drawings moving), T2 | not started |
| Rev 9 P1: numbers, ring, camera, scene length, Windows filter (F1 to F4, F6) | done, tests pass |
| Rev 9 P2: stage of each scene from the script; views, light, things, ways, fade; stills follow | done, offline; new bee video `evidence/full_video/rev9-bee.mp4` |
| Rev 9 P3: legs (F5) | built: dog and horse walk, three-legged rabbit hops, cat refused (`evidence/rev9_animals/`); **owner has not judged** |
| Rev 9 P4: picture library | job, review and use of painted things built; **nothing painted** (needs the owner's yes) |
| Rev 9 P5: the writer returns the stage | built with fake model answers; **not deployed** (needs the owner's yes) |
| Rev 9 checks T1 and T2 | T1 waits for the owner's view of the new video and clips; T2 follows P4 and P5 |
| Rev 10: direction, antennae told from legs and taught, side numbering | done, offline; video `evidence/full_video/rev10-bee.mp4`; **owner has not judged it**; workers not redeployed |
| S9 chips, leave-out topics, viewing settings, history, card content | not started |

**The app still makes videos with the video model** (`SKETCH2LIFE_STORY_VIDEO_ENGINE=ltx`, the default). `layers` can
be selected; until the route of G1 is set, its subjects move as a whole.

Before `layers` becomes the video path: the SRS amendment signed, G1, the owner's yes at T1, one video through the app
(T2).

Test results: `evidence/BUILD_TESTS.md`. Decisions: `DECISIONS.md`.
