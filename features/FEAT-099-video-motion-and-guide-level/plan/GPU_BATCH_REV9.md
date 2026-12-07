# FEAT-099: GPU batch for Rev 9, P4 and P5 (listed 2026-11-28, **not approved, nothing run**)

The Rev 9 approval does not spend GPU credit by itself. Each part below runs only after the owner's yes to it.
All inputs are synthetic: fixed words and one painted drawing. No child's drawing or data.

## A. Paint the additions to the picture library (P4)

| # | Step | Command | GPU | Cap |
|---|---|---|---|---|
| A1 | Deploy the image app | `modal deploy --env=dev deployment/modal/srs_v23/flux_image_app.py` | none | |
| A2 | Paint 22 pictures: forest, farm, pond (2 each) and 8 things on paper (2 each), one model load | `backgrounds.py paint-new` | L40S | job timeout 15 min |
| A3 | Review sheets | `backgrounds.py sheet` | none | |

Estimate from the plan, not measured: about 5 L40S minutes, cap 10.

Then the owner says yes or no to each picture, these 22 and the 14 drafts already waiting
(`../assets/generated/backgrounds/review_sheet.png`). Only approved ones are copied into the product
(`backgrounds.py approve <ids> --by owner`).

## B. The writer returns the stage (P5)

| # | Step | GPU | Cap |
|---|---|---|---|
| B1 | Deploy the reading and writing app: `modal deploy --env=dev deployment/modal/srs_v23/language_audio_app.py` | none | |
| B2 | One learning story from the real writer for the painted bee, checked by the backend rules | L40S | stop the worker after, when its logs show no other request |
| B3 | One video from that story with approved pictures (part reading, cut on L4, voice on CPU), assembled on this machine | L40S, L4 | |

Estimate from the plan, not measured: about 10 to 15 L40S minutes, cap 20, plus a few L4 minutes. The shared worker
stays warm 10 minutes after its last request and is billed for that unless stopped.

B1 puts this branch's code on the shared `dev` app, with the earlier FEAT-099 changes in it. It also carries Rev 10:
the reading is asked for antennae by name and told they are not legs. The cutting app needs its own deploy
(`modal deploy --env=dev deployment/modal/srs_v23/part_segment_app.py`) so that `sam3_text` asks for them too; until
then the engine's own rule renames them.

## What follows

**Check T2:** the owner watches the video of B3. The route of G1 (`chain` is built, not selected), the SRS amendment
and commits stay separate decisions.
