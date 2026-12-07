# Stable output: fix the prompts and the parsers (2026-11-29)

Fixes are made where the video is generated: what the models are asked, and how their answers are read. Taken from real
output: 12 stories (`../evidence/p0/results/p0a_report.json` and the two `story_raw.json`), 20 painted props and their
SAM 3 masks.

## Faults and causes

| # | Seen | Cause |
|---|---|---|
| 1 | 12 of 12 stories talk about the picture (24 story sentences in 65 scenes): rooms, picture frames, tables, "the butterfly flies to the picture" | code always adds the fact "X đang ở trong bức tranh."; the writer continues it; nothing forbids it |
| 2 | "bay về phía …" makes the subject go home or leave | the movement reader takes "bay về" for going home |
| 3 | Props that are scenery (water, sand, grass, sun, moon, window) pasted as paper pieces | the writer is not told what a prop is; nothing drops them |
| 4 | A second table beside the painted one | a thing the background shows is kept as a prop when the subject goes to it |
| 5 | A flower without its stem; white between fence rails | only one of two cuts is used: SAM's by name, or the paper's by colour |

## Changes

1. Facts without a card: the name and the parts. A sentence about the picture is added only to reach three, and "X đang
   ở trong bức tranh." comes last. The writer is told the story never speaks of the picture, its frame, paper or viewer;
   code drops such story sentences and asks for the scene again.
2. "về phía" and "về hướng" are not going home.
3. The writer is told a prop is a small separate thing; code drops props that are scenery or sky.
4. The writer is told to leave the thing the subject goes to out of the background and list it as a prop; code never
   paints a prop the background names.
5. One cut from both: everything SAM marks, plus what the paper cut holds that is not the colour of the paper.

## Accepted when

| # | Check |
|---|---|
| 1 | the 12 real stories read with the new rules keep no story sentence about the picture |
| 2 | the two real "bay về phía" sentences give no going home; "bay về tổ" still does |
| 3 | no scenery prop of the 12 stories survives; the named objects do |
| 4 | no prop repeats its background |
| 5 | on the real pictures the flower keeps its stem, the fence gap is clear, and no other cut loses more than a trace |
| 6 | the writer's prompt says rules 1, 3 and 4 |
| 7 | worker and backend tests show no new failure |
| 8 | **on the models** (needs approval, GPU): about 10 new stories with their pictures and cuts, counted for the faults above |

Checks 1 to 7 prove the readers on stored answers. Only check 8 shows what the writer does with the new prompt.

## Not in this change

No real knowledge in the video (needs a lookup approval), the label over a prop, still wings (the part route is off),
weak storytelling beyond fault 1, the painting model.
