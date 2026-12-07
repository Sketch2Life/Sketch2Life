# FEAT-099 P1: measuring batch on the `dev` Modal apps (2026-11-28)

Run under the owner's approval "Duyệt chạy GPU" of `../../plan/GPU_BATCH_P1.md`. All inputs are synthetic: 105 recipe
drawings made by code and 12 pictures painted from fixed words. No child's drawing.

## What ran

| Step | Result |
|---|---|
| 1 deploy `part_segment_app.py` | done |
| 2 download `facebook/sam3` at `3c879f39826c281e95690f02c7821c4de09afae7` | done, 9 files; the token has access |
| 3 deploy `language_audio_app.py`, `flux_image_app.py` | done (the flux app had not been deployed before) |
| 4 paint 12 test drawings (`painted/`) | done; FLUX klein `09561231f44e41381c461caf53d5452005a60ac9`, words in `deployment/modal/srs_v23/part_benchmark_prompts.py`, 73 s of function time |
| 5 read parts | **stopped after 15 drawings** (dog in 3 recipe styles and the 12 painted): the boxes were unusable |
| 6 cut | SAM 3 **by name only**, all 117 drawings, 3 calls, 0 errors, peak 3.95 GB on L4 |
| 7 score (`REPORT.md`, `report.json`, `painted_sheet.png`, `recipe_sheet.png`) | done, on this machine, 19 minutes |
| 8 paint the background set and make its sheet | done: 14 drafts in `../../assets/generated/backgrounds/`; **none approved** |

Not measured: SAM 3 by box, SAM 2.1 by box, the vision model's boxes alone and the agreeing pair. They need part
boxes, and there are none yet.

## Time and cost

Modal billing for 2026-11-28, read at 11:07 (local), for the three apps:

| GPU | Minutes | What |
|---|---|---|
| L40S, reading app | 16.0 | cold start about 3.5 min, 15 reads in about 2 min, then the shared worker stayed warm for its 600 s window |
| L40S, painting app | 4.1 | the 12 drawings and the backgrounds, two starts |
| L4, cutting app | 4.8 | |

Total with CPU, memory and network: **0.92 USD**. Steps 4 to 6 took about 18 L40S minutes (cap 20; the painting app's
minutes are split between steps 4 and 8 by their function times, so this is approximate); step 8 about 2 (cap 15).

A note written during the run put the L40S use at about 6.6 minutes. That counted the calls only and was wrong: the
600 s warm window is billed. Reading the other drawings would have passed the cap.

## Part reading: broken, changed offline, not deployed

The boxes had wrong upright edges on the pilot (`readings_grid40_pilot.json`). Family and facing looked right on all
12 painted drawings (by eye). Likely cause, **not confirmed**: the model writes box numbers on its own 0 to 1000
scale and the closed 0 to 40 grid cut them short. `part_request.py` now asks `bbox_2d: [x1, y1, x2, y2]` on 0 to
1000 (tests first; 24 pass). The enforcer does not hold integer ranges, so a number above 1000 fails the whole
answer. The deployed `dev` app still has the old form.

## SAM 3 by name against the bar

Bar (plan Rev 8): mean overlap at least 0.60, every needed part on at least 70% of the recipe drawings, at least 7 of
12 painted drawings moving a part. **Not met** at any threshold: overlap yes (0.80 at 0.1), all parts no (58% at best),
painted no (6 of 12 at best).

Found at threshold 0.1, by concept, over the recipe drawings:

| leg | wheel | wing | fin | tail | head | body |
|---|---|---|---|---|---|---|
| 126/138 (91%) | 60/60 | 45/45 | 18/18 | 10/12 | 42/48 (88%) | 34/78 (44%) |

93 of 105 drawings (89%) have every needed part other than the body; the body is the only thing missed on 32. The bar
counts the body and stays as written. Taking the body as "the subject without its parts" is an idea, not built or
measured.

By style, all parts: filled 66%, outline 57%, wobbly 51%. By family: wheels 100%, wings 61%, legs 46%, swim 8%.

The engine accepted 42 of 105 recipe drawings at 0.2 (true masks: 78; boxes: 66, `../bend/`, `../parts/`).

Painted drawings at 0.2 and 0.3: car, bus, bicycle, dolphin, bee and dragonfly move. Dog, cat, horse and rabbit are
refused for the number of legs; fish and butterfly because a part would be cut through. The tinted masks look close
to the drawn parts on all 12 (by eye).

### A hypothesis checked, not adopted

SAM 3 returns repeated or merged leg masks (dog 6, cat 5, horse 5 raw), and nothing removes them before cleaning. A
throwaway script dropped a mask lying 80% inside, or holding, a better scored one (and, in a second setting, small
slivers). The leg-count refusals of dog, cat and horse went, but those three were then refused for other reasons;
**the total stayed 6 of 12** at 0.2 and 0.3. No product code was changed.

## Backgrounds

14 drafts, two per place, in `../../assets/generated/backgrounds/` (`review_sheet.png`, `manifest.json` with words,
model, seed and hash). By eye: no people, animals or writing; every picture keeps an uneven paper-coloured edge; the
ground line of `room-2` sits at the foot of the wall (0.88 would stand the subject on the floor). A picture enters the
product only after the owner's yes to that picture.

## Second batch: the new box question and the box routes (2026-11-28)

Under the owner's "1. ok, ..." (`../../approvals/TASK_APPROVAL.md`): the reading app was deployed with the 0 to 1000
question, 48 drawings (12 subjects in three recipe styles, and the 12 painted) and the video's drawing were read, the
worker was stopped right after, then SAM 3 and SAM 2.1 cut by box. The 105-drawing report of the first batch is kept as
`*_text_105.*`; `REPORT.md` and `report.json` now hold the **48 drawings**.

- Reading: 48 of 48 answered, family right 48/48, facing right on the 12 where it could be checked. Boxes sit on the
  parts (by eye on five drawings). So the 0 to 40 grid was the cause of the broken boxes.
- First call after the deploy about 205 s, then about 9 to 11 s each.
- Billing for the batch and the video: 12.3 L40S minutes, 2.9 L4 minutes, **0.59 USD** (day total 1.51 USD).

| Route (best row) | Overlap | All parts (36) | Engine ok (36) | Painted moving (12) |
|---|---|---|---|---|
| SAM 3 by name (0.2; all parts and overlap from 0.1) | 0.81 | 64% | 18 | **6** |
| SAM 3 by box | 0.85 | 69% | **25** | 3 |
| SAM 2.1 by box | **0.86** | 69% | 22 | 4 |
| Vision model's boxes alone | 0.80 | **83%** | 24 | 4 |
| Agreement of name and box | 0.50 | 22% | 9 | 3 |

**No route meets all three bars.** The boxes alone pass the two recipe bars and not the painted one. SAM 3 does not
beat SAM 2.1 by box on these drawings. Agreement is worse than either alone.

Checked afterwards on the painted drawings (throwaway script, same data): if the engine took whichever of name, two box
cuts or plain boxes its own checks accept, **7 of 12** would move (the bar's number). "Accepts" is the engine's check,
not a person's judgement of the motion, and the choice was made after seeing the results. Dog, cat, horse and rabbit
are refused by **every** route: painted four-legged animals do not walk yet.

## Open

- G1 (route choice): the owner's. Nothing is set; the part route stays `off`.
- Legs on painted animals.
- T1: one painted drawing (bee) has been made into a video (`../full_video/`); the others have not.
