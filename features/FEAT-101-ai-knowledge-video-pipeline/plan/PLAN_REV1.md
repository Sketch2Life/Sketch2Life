# FEAT-101, plan Rev 1: one AI pipeline from the drawing to the knowledge video

- **Status:** replaced by `PLAN_REV2.md` (2026-11-28) before any approval. Nothing of this plan is built.
- **Request:** `../approvals/TASK_APPROVAL.md`. **Basis:** `../research/PIPELINE_RESEARCH.md`.
- **Same video as before:** one MP4, 720p, 16:9, 30 to 90 s, Vietnamese voice and captions, from the child's drawing.

## 1. Approaches

| | A. Director plan, painted and cut pictures, fixed renderer (**recommended**) | B. Video model draws the scenes (today's default) | C. Model writes animation code |
|---|---|---|---|
| Child's drawing | kept stroke for stroke | redrawn | depends on the code |
| Speed | seconds a scene on CPU | about 98 s a scene on GPU | unknown, with retries |
| Control | every choice is a checked field | little | free, hard to check, runs model code |

## 2. The pipeline

```
drawing + confirmed subject + topic + age
 1 Resolve      Qwen: what the subject is
 2 Knowledge    Wikipedia pages -> Qwen sentences with quotes -> code checks -> second Qwen check
 3 Director     Qwen writes one VideoPlan (closed JSON)
 4 Review       separate Qwen request scores the plan; failed scenes are rewritten
 5 Adult        reads script, facts with sources, review flags; approves      (painting starts here already)
 6 Pictures     FLUX paints each background and prop  |  SAM cuts the child's parts and the props
 7 Picture gate Qwen looks at every picture and cut; repaint or recut
 8 Compose      CPU renderer moves the layers  |  CPU voice speaks
 9 Final gate   technical check, then Qwen looks at sampled frames against the captions
10 Video
```

Code runs the order, validates every answer and counts retries. Models make the choices. Stages 6 and 8 run scenes in
parallel.

## 3. What the AI decides, and what holds it

**VideoPlan** (one versioned contract, every later stage reads only it):

| Field per scene | Chosen by Qwen | Held by |
|---|---|---|
| facts told | ids | the schema lists only verified ids; code inserts their text word for word |
| story sentence | free text | word count by age, listed words, review of claims |
| background | English description, light, ground position | fixed frame words (crayon, empty middle, no people, text or animals) added by code |
| props | up to 3: name, description, size, place | schema; painted alone on white paper |
| parts to cut | short English names for SAM | code cleaning of the masks |
| movement, camera, effect, what is pointed at | from the renderer's verbs | schema |

"AI decides everything" means every choice above. The verbs the renderer can perform are a fixed set; widening it is
renderer work, added when videos show what is missing. The 10 places, 8 things, picture library and hand-written
knowledge cards are no longer used.

## 4. Knowledge

- As FEAT-100 Rev 2: page, quote per sentence, code checks, second check; levels subject, wider group, observation.
- Reused: the rules, store and source already built. To build: worker workload, backend adapter, settings.
- A story sentence that teaches something not in the facts is rewritten; after two tries the scene keeps only the fact.
- No source found: the video teaches from the drawing (name, colours, parts, counts the adult confirmed). These
  sentences are made by code from confirmed data, not written in advance.

## 5. AI review before approval (stage 4)

A request that did not write the plan, given only the plan and the quotes, answers per scene:

| Question | On failure |
|---|---|
| Does each fact sentence say no more than its quote? | drop the fact, replan the scene |
| Does the story sentence claim anything new? | rewrite |
| Right words and length for the age? | rewrite |
| Do background, props and movement show what is said? | replan the scene |
| Anything unsafe, frightening or private? | rewrite; stop if it remains |

Two rewrites at most. The adult sees "đạt" or the remaining flags beside each scene and decides (BR-45). The checker
shares the writer's blind spots; its hit rate is measured (section 8) before its flags are trusted.

## 6. Pictures (stages 6 and 7)

- **Background:** one per scene, reused when scenes share a place. **Props:** painted alone, cut by SAM (plain paper
  cut as fallback). **Child's drawing:** SAM 3 by the names in the plan, SAM 2.1 from a box as fallback.
- **Depth:** SAM cuts named things out of the background into a nearer layer where the fill is clean; else it stays flat.
- **Picture gate:** closed questions (person or hand? letters? another one of the subject? middle free? shows what was
  asked? fit for a young child?) plus local measures. Two repaints, then a plain drawn background.
- **Cut gate:** part area and overlap rules, then Qwen on a sheet of the pieces. Refused parts stay still; the subject
  still moves as a whole.

## 7. Speed

| Step | Way to save time |
|---|---|
| Model start | warm Qwen when the topic is chosen, pictures when the script is requested |
| Knowledge | starts at subject choice, while the child draws; AI-made cards are kept and reused |
| Pictures | painted while the adult reads; repainted only for scenes the adult changes |
| Scenes | painting, cutting, voice and rendering in parallel |
| Painting model | 4-step model if its pictures pass (P0) |

| Wait | Proposed target | Estimate today, not measured |
|---|---|---|
| Photo confirmed to script ready, warm | 90 s | 60 to 150 s |
| Script approved to video, warm | 180 s | 90 to 240 s |
| The same, cold | 360 s | add 3 to 5 minutes |

Painting during review spends GPU on scripts that may be rejected; the owner can switch it off. One L40S holds Qwen,
another painting and SAM 2.1, SAM 3 stays on L4. P0 measures GPU minutes per video before any cost is promised.

## 8. Phases and acceptance

| Phase | Content | Done when | Needs |
|---|---|---|---|
| P0 | Trials: both painting models on 20 scene requests; SAM 3 on props; Director on 10 subjects; checkers on pictures and sentences with planted faults | a report with times, memory, GPU minutes, hit rates; the owner picks the painting model | **GPU** (about 40 L40S minutes, estimate, cap 60) |
| P1 | Knowledge wired end to end | offline tests; every spoken fact has quote and link | Wikipedia contact; deploy |
| P2 | Director, VideoPlan, review loop, review screen | 100 fake-model plans validate; planted claims are rewritten or flagged | deploy, app build |
| P3 | Painting, cutting, gates, retries, fallbacks | every failure path tested offline ends in a video | deploy |
| P4 | Renderer reads the plan: props, depth, moves | videos from 10 plans without a technical failure | |
| P5 | Painting during review, parallel runs, kept results | times measured | **GPU** |
| P6 | End to end in the app; measurement | the table below | **GPU**; a person judges |

Offline tests with fake models come first in every phase; GPU runs are batched and each is asked.

| Quality | Proposed limit |
|---|---|
| Wrong facts, judged by a person on 30 videos | at most 2 in 100 spoken |
| Planted false sentences caught by the review (50) | at least 40 |
| Shipped pictures with a person, letters, a second subject or anything unfit (150 pictures) | unfit 0; other faults at most 5 in 100 |
| Drawings with a part that moves (12 painted, 12 more) | at least 14 of 24 |
| Videos the owner accepts (10, rated for subject kept, picture matching words, movement, voice) | at least 8 |
| Waits | targets of section 7, median of 10 runs |
| 30 varied inputs, with one stage forced to fail in each | 30 videos |

`layers` becomes the app's video path only when P6 passes; until then the video model stays the default.

## 9. Risks

- A source or both Qwen passes can be wrong; the adult is the last check.
- Painted pictures may add things (seen once) or miss the crayon style on the new model.
- SAM 3 misses bodies and some painted drawings; those move less.
- The targets rest on estimates; two busy L40S cost more than one.

## 10. Governance

- ADR for the pipeline and VideoPlan; unsigned SRS draft extending FEAT-099's (composited video instead of a video
  model, outside lookup, AI-checked facts and pictures). The canonical SRS is not edited.
- FLUX 3 klein terms need the owner's revenue confirmation; FLUX.2 klein 4B would remove that. SAM 3 is gated under its
  own licence. The video screen says pictures and text were made with AI.
- Only the subject name leaves for lookups; no child data in kept results.

## 11. Effect on earlier work

- FEAT-100 R0, R1: kept. R2: finished in P1. R3: replaced by P1 and P2.
- FEAT-099: renderer, cutting, voice and assembly reused. Its picture library and the unanswered GPU batches A and B
  are no longer needed.

## 12. Owner decisions (defaults apply on approval)

| # | Question | Default |
|---|---|---|
| 1 | Painting model | try both in P0, then choose |
| 2 | Paint while the adult reads the script? | yes |
| 3 | Keep AI-made cards and pictures for reuse? | yes, with the checks they passed |
| 4 | When every try fails | plain background, observation sentences |
| 5 | Wikipedia contact address | needed before the first real lookup |

## 13. Not covered

Signing the SRS, real child data, paid services, commits, pushes, and any GPU run or deploy without its own yes.
