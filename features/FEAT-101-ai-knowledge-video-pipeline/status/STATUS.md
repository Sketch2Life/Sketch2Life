# FEAT-101 status

**State:** FIRST_WHOLE_VIDEO (2026-11-29). One video was built on the deployed workers, outside the app
(`../evidence/whole_video/RESULTS.md`): technical check passed, one scene unpainted, props cut by paper, no looked-up
knowledge, faults listed there. Faults 2, 3 and 5 to 8 were then fixed in the pipeline and checked offline
(`../evidence/FIXES_CHECK.md`). The writer and the cutter were then deployed and a second video made
(`../evidence/second_video/RESULTS.md`): one scene unpainted, no cut by SAM for want of a GPU, faults listed there.
Since then the painting worker cuts its own props and the separate cutter has a bounded wait
(`../plan/SAM_IN_PAINTER.md`), deployed to `dev` and measured (`../evidence/sam_in_painter/RESULTS.md`): the painter
cuts about 0.3 s a prop; cancelling a queued cut call does not reliably stop it; two of twelve props came out wrong.
Then the prompts and readers were fixed for stable output (`../plan/STABLE_OUTPUT.md`,
`../evidence/stable_output/RESULTS.md`): checked on stored answers only, not yet on the models. Committed and pushed in `c8e0a361` to `f6d967b0`.
The next fixes were planned in `../../FEAT-103-video-pipeline-quality/`; the owner dropped that plan on 2026-11-29.

| Step | State |
|---|---|
| Research and Plan Rev 2 | done; approved to build |
| Phase S speed without models | built (S8 not built), offline tests |
| P1 knowledge, P2 Director and review | built, offline tests with fake models |
| P3 painting, SAM 3 prop cutting, gates, P4 renderer | built, offline tests with fake painter, checker and cutter |
| P5 overlaps and warm-ups | built, offline tests; waits not measured |
| App review screen and AI notice | built, app tests and type check; not seen on a device |
| P0 GPU trials | run once, 55.4 of 60 L40S minutes (`../evidence/p0/P0A_RESULTS.md`); speed variants not built |
| Offline runs | 100 faulty scripts; 10 videos each with a forced failure (`../evidence/offline_10_videos/`) |
| Whole video on the deployed workers | built once, outside the app, 14.0 L40S minutes by the billing report |
| P6 end to end in the app and measurement | not started |

Test results and their limits: `../evidence/OFFLINE_BUILD.md`. Rulings: `BUILD_LEDGER.md`.

## To switch it on (after approval)

1. Done on `dev`: deploy of the three apps.
2. The owner picks the painting model; the faults of the second video are fixed.
3. Set `SKETCH2LIFE_STORY_PIPELINE=true`, `SKETCH2LIFE_STORY_VIDEO_ENGINE=layers`,
   `SKETCH2LIFE_STORY_VIDEO_ADAPTERS`, the part route, and `SKETCH2LIFE_KNOWLEDGE_CONTACT` for real lookups.
4. Rebuild the API and video worker services and the app.

## Waiting for the owner

- Yes or no for deploying the story writer and trying the new prompt on about 10 stories on the GPU.
- Yes or no for fixing the other faults of the second video.
- Whether real lookups may be tried.
- The painting model.
- The Wikipedia contact address.
- One look at the faster encoder setting (S7).
