# FEAT-101, plan Rev 2: one AI pipeline from the drawing to the knowledge video, built for speed

- **Status:** approved to build on 2026-11-28 (`../approvals/TASK_APPROVAL.md`); built offline, see
  `../status/STATUS.md`. No deploy or GPU run is approved. It replaces Rev 1.
- **Request:** `../approvals/TASK_APPROVAL.md`. **Basis:** `../research/PIPELINE_RESEARCH.md`,
  `../research/SPEED_RESEARCH.md`.
- **Same video as before:** one MP4, 720p, 16:9, 30 to 90 s, Vietnamese voice and captions, from the child's drawing.
- **New in Rev 2:** the speed plan (section 7), earlier start of cutting and voice (section 2), phases (section 8).

## 1. Approaches

| | A. Director plan, painted and cut pictures, fixed renderer (**recommended**) | B. Video model draws the scenes (today's default) | C. Model writes animation code |
|---|---|---|---|
| Child's drawing | kept stroke for stroke | redrawn | depends on the code |
| Speed | seconds a scene on CPU | about 98 s a scene on GPU | unknown, with retries |
| Control | every choice is a checked field | little | free, hard to check, runs model code |

## 2. The pipeline

```
drawing + confirmed subject + topic + age
 1 Resolve      Qwen: what the subject is, and the names of its parts
                  -> cutting of the child's drawing starts
 2 Knowledge    Wikipedia pages -> Qwen sentences with quotes -> code checks -> second Qwen check
 3 Director     Qwen writes one VideoPlan (closed JSON)
 4 Review       separate Qwen request scores the plan; failed scenes are rewritten
                  -> voice and painting start
 5 Adult        reads script, facts with sources, review flags; approves
 6 Pictures     FLUX paints each background and prop; SAM cuts the props
 7 Picture gate Qwen looks at every picture and cut; repaint or recut
 8 Compose      CPU renderer moves the layers, scenes at the same time
 9 Final gate   technical check; Qwen looks at sampled frames as each scene finishes
10 Video
```

Code runs the order, validates every answer and counts retries. Models make the choices. A changed line or scene is
redone alone; unchanged voice and pictures are kept by a hash of their input.

## 3. What the AI decides, and what holds it

**VideoPlan** (one versioned contract, every later stage reads only it):

| Field per scene | Chosen by Qwen | Held by |
|---|---|---|
| facts told | ids | the schema lists only verified ids; code inserts their text word for word |
| story sentence | free text | word count by age, listed words, review of claims |
| background | English description, light, ground position | fixed frame words (crayon, empty middle, no people, text or animals) added by code |
| props | up to 3: name, description, size, place | schema; painted alone on white paper |
| parts to move | from the part names of stage 1 | code cleaning of the masks |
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
- For speed, the same AI steps may be run ahead for common subjects; the kept card passed the same checks.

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
shares the writer's blind spots; its hit rate is measured (section 9) before its flags are trusted.

## 6. Pictures (stages 6 and 7)

- **Background:** one per scene, reused when scenes share a place. **Props:** painted alone, cut by SAM (plain paper
  cut as fallback). **Child's drawing:** SAM 3 by the part names, SAM 2.1 from a box as fallback.
- **Depth:** SAM cuts named things out of the background into a nearer layer where the fill is clean; else it stays flat.
- **Picture gate:** closed questions (person or hand? letters? another one of the subject? middle free? shows what was
  asked? fit for a young child?) plus local measures. Two repaints, then a plain drawn background.
- **Cut gate:** part area and overlap rules, then Qwen on a sheet of the pieces. Refused parts stay still; the subject
  still moves as a whole.

## 7. Speed

Rule: a speed change is kept only when it is measured and the quality limits of section 9 still hold. No check is
removed to save time.

### 7.1 After "approve": the largest waits first

| # | Change | Today | Expected | Evidence | Needs |
|---|---|---|---|---|---|
| S1 | All voice clauses in one request | about 6 s a clause, 1.5 s of it work: about 90 to 126 s | about 30 s for 15 clauses | today measured; result estimate | deploy |
| S2 | Voice starts when the script is ready; only changed lines redone | the video waits for the voice | 0 s if the adult reads longer than the voice takes | estimate | |
| S3 | Painting during review (as Rev 1) | 12 pictures 73 s | 0 s when finished before approval | today measured | spends GPU on rejected scripts |
| S4 | Draw scenes in 6 warm processes | 39.1 s for six scenes | 12.4 s | **measured** | 6 free processors on the video worker |
| S5 | Bending cell 16 pixels instead of 8 | slowest scene 10.3 s | 6.5 s | **measured**, one drawing | compare legs and wheels |
| S6 | Encode each scene once; join without re-encoding when size, rate and length already match | about 5.3 s assembly | about 1.2 s | parts **measured** | |
| S7 | Encoder `veryfast`, CRF 19 | 0.47 s a scene, 1096 KB | 0.28 s, 839 KB | **measured**; similarity 0.995 to 0.984 | owner looks once |
| S8 | Render each scene as soon as its voice and pictures exist | all voice first | removes idle time when S2 does not cover it | estimate | |
| S9 | Prepare and check scenes at the same time | one after another | up to the slowest scene instead of the sum | estimate | |

If more is needed: rewrite the bending with NumPy (bending is about half of drawing time), or voice on the GPU in one
batch.

### 7.2 Before "approve": the script

| # | Change | Expected | Evidence | Needs |
|---|---|---|---|---|
| Q1 | Knowledge starts at subject choice, while the child draws | knowledge often ready at photo time | estimate | |
| Q2 | Kept cards for subjects already done, and made ahead for common ones | no lookup or checking calls | estimate | |
| Q3 | Pages fetched at the same time | one fetch time instead of the sum | estimate | |
| Q4 | Qwen takes several prompts in one call (pages, sentence checks, per-scene review), `max_num_seqs` 4 to 8 | shorter script and picture-gate time | not measured | **GPU** trial |
| Q5 | Short answers: ids and verbs only, code inserts fact text; rewrite only failed scenes | fewer tokens | estimate | |
| Q6 | Try 2 and 4 draft tokens instead of 3 | small | not measured | **GPU** trial |
| Q7 | Prefix caching | small here (short prompts) | known faults on hybrid models | last, with output comparison |

### 7.3 Painting and cutting

| # | Change | Evidence | Needs |
|---|---|---|---|
| F1 | FLUX.2 klein 4B (4 steps, Apache 2.0) against FLUX 3 klein (16 steps), same 20 requests | published figures only | **GPU** trial; owner picks |
| F2 | Several prompts in one painting batch | not measured | **GPU** trial |
| F3 | Paint 1024×576 and enlarge | not measured; picture check | **GPU** trial |
| F4 | FP8, then compiled blocks, only if F1 to F3 miss the target | published on other models; compiling may break snapshots | **GPU** trial |
| C1 | One image read, several part names; FP16 | published | |
| C2 | SAM 3 on the painting GPU (3.95 GB peak measured): one container fewer to start | memory fits on paper | check libraries and memory |

### 7.4 Cold starts

| # | Change | Evidence | Needs |
|---|---|---|---|
| K1 | Warm Qwen at topic choice, painting and voice at script request | warm-ups exist in part | |
| K2 | Memory snapshot: CPU form first for the voice and cutting workers; GPU form with vLLM sleep mode for Qwen | Modal states 3 to 10 times faster starts; GPU form is alpha | **GPU** trial; fallback is K1 |
| K3 | Longer idle time before shutdown during demo or class hours | costs credit while idle | owner decides |

### 7.5 Time targets (proposed; estimates until P6)

| Wait | Rev 1 | Rev 2 |
|---|---|---|
| Photo confirmed to script ready, warm | 90 s | 60 s; 30 s with a kept card |
| Script approved to video, warm, adult read at least 90 s | 180 s | **60 s** |
| Script approved to video, warm, approved at once | 180 s | 150 s |
| Script ready, cold | add 3 to 5 min | 90 s if the snapshot works; otherwise warm-up hides part of about 3 min |

GPU minutes per video are measured in P0 and P5 before any cost is stated.

## 8. Phases

| Phase | Content | Done when | Needs |
|---|---|---|---|
| **S** Speed without models | S1 code, S2, S4 to S9 on the FEAT-099 video path | offline tests; the bee video drawn and assembled under 20 s here; frame comparison on a legged and a wheeled drawing | deploy only to time S1 |
| P0a Quality trials | both painting models on 20 scene requests; SAM 3 on props; Director on 10 subjects; checkers with planted faults | report; owner picks the painting model | **GPU**, about 40 L40S minutes, cap 60 |
| P0b Speed trials | Q4, Q6, F2, F3, C2, K2 | a table of times with and without each; only wins kept | **GPU**, about 30 L40S minutes, cap 45 |
| P1 | Knowledge wired end to end, Q1 to Q3 | offline tests; every spoken fact has quote and link | Wikipedia contact; deploy |
| P2 | Director, VideoPlan, review loop, review screen, Q5 | 100 fake-model plans validate; planted claims are rewritten or flagged | deploy, app build |
| P3 | Painting, cutting, gates, retries, fallbacks | every failure path tested offline ends in a video | deploy |
| P4 | Renderer reads the plan: props, depth, moves | videos from 10 plans without a technical failure | |
| P5 | Painting and voice during review, parallel runs, kept results | section 7.5 measured | **GPU** |
| P6 | End to end in the app; measurement | section 9 | **GPU**; a person judges |

Order: S first (largest measured gain, no GPU), then P0a and P0b in one GPU sitting, then P1 to P6. P0 GPU figures are
estimates. Offline tests with fake models come first in every phase; GPU runs are batched and each is asked.

## 9. Acceptance

| Quality | Proposed limit |
|---|---|
| Wrong facts, judged by a person on 30 videos | at most 2 in 100 spoken |
| Planted false sentences caught by the review (50) | at least 40 |
| Shipped pictures with a person, letters, a second subject or anything unfit (150 pictures) | unfit 0; other faults at most 5 in 100 |
| Drawings with a part that moves (12 painted, 12 more) | at least 14 of 24 |
| Videos the owner accepts (10, rated for subject kept, picture matching words, movement, voice) | at least 8 |
| Waits | targets of section 7.5, median of 10 runs |
| 30 varied inputs, with one stage forced to fail in each | 30 videos |

`layers` becomes the app's video path only when P6 passes; until then the video model stays the default.

## 10. Risks

- A source or both Qwen passes can be wrong; the adult is the last check.
- Painted pictures may add things (seen once) or miss the crayon style on the new model.
- SAM 3 misses bodies and some painted drawings; those move less.
- Starting work during review spends GPU or CPU on scripts that are changed or rejected.
- Parallel drawing needs processors and memory on the video worker; the offline figures come from a 32-processor PC.
- Snapshots are partly alpha and may not restore this model; batching may lower single-request speed.
- One L40S for Qwen and one for pictures costs more than one when both are busy.

## 11. Governance

- ADR for the pipeline and VideoPlan; unsigned SRS draft extending FEAT-099's (composited video instead of a video
  model, outside lookup, AI-checked facts and pictures). The canonical SRS is not edited.
- FLUX 3 klein terms need the owner's revenue confirmation; FLUX.2 klein 4B would remove that. SAM 3 is gated under its
  own licence. The video screen says pictures and text were made with AI.
- Only the subject name leaves for lookups; no child data in kept results.

## 12. Effect on earlier work

- FEAT-100 R0, R1: kept. R2: finished in P1. R3: replaced by P1 and P2.
- FEAT-099: renderer, cutting, voice and assembly reused; phase S changes their speed. Its picture library and the
  unanswered GPU batches A and B are no longer needed.

## 13. Owner decisions (defaults apply on approval)

| # | Question | Default |
|---|---|---|
| 1 | Painting model | try both in P0a, then choose |
| 2 | Paint and voice while the adult reads the script? | yes |
| 3 | Keep AI-made cards and pictures for reuse? | yes, with the checks they passed |
| 4 | When every try fails | plain background, observation sentences |
| 5 | Wikipedia contact address | needed before the first real lookup |
| 6 | Faster encoder (S7), slightly lower similarity | yes, after one look |
| 7 | Keep containers idle longer in demo hours (K3) | no |

## 14. Not covered

Signing the SRS, real child data, paid services, commits, pushes, and any GPU run or deploy without its own yes.
