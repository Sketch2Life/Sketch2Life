# FEAT-101 research: an AI pipeline from the drawing to the knowledge video (2026-11-28)

Code and earlier evidence read in this checkout; web pages read through a search tool and a fetch helper, figures as
they reported them. Nothing was run on a GPU for this note.

## 1. What exists

| Stage | Today | State |
|---|---|---|
| Drawing analysis | Qwen3.8-27B-FP8 on the shared L40S (vLLM) | in the app |
| Subject reading, topic cards | FEAT-100 R0, R1 | code and tests; not deployed; app unchanged |
| Knowledge from a source | sentence rules, store, Wikipedia source (FEAT-100 R2) | paused: no worker, no wiring |
| Script | Qwen, closed JSON answer, one self-check that is skipped on the last try | in the app; false claims pass (`FEAT-100 leaks.py`) |
| Stage of a scene | writer may propose from 10 places, 8 things, 8 moves (FEAT-099 Rev 9) | not deployed |
| Background | **video-model path:** FLUX 3 klein plate per scene, checked by Qwen, one repaint. **Layers path:** drawn or person-approved library pictures | first is in the app |
| Cutting | video-model path: SAM 2.1 for the subject. Layers path: SAM 3 by name for parts | SAM 3 on `dev` |
| Movement | LTX video model (default) or the CPU `layers` engine | layers not run end to end |
| Voice, assembly | VieNeu narration on CPU, ffmpeg, captions, technical check | in use |

So the pieces mostly exist. They are not one pipeline: nothing decides all of a video in one place, the layers path
cannot paint what a script asks for, and the checks are partial.

## 2. Measured so far

| Measure | Value | From |
|---|---|---|
| Story with a cold Qwen | 227 to 454 s (load 192 s, writing 25 s) | FEAT-094 M5, M6 |
| Video-model path, 50 s video | 623 to 698 s (preparation 94 s, frame checks 67 s) | FEAT-094 M6 |
| Layers path, 60 s bee video | 159 s with cold cutting and voice; 3 to 10 s a scene on a PC; script by hand, background ready | FEAT-099 `evidence/full_video` |
| FLUX 3 klein | 12 pictures in 73 s of function time | FEAT-099 `evidence/parts_bench` |
| SAM 3 by name | peak 3.95 GB on L4; legs 91%, wheels 100%, wings 100%, body 44%; at best 6 of 12 painted drawings move a part (bar 7) | same |
| Vision check of scenes | answered "no problem" 10 of 10 while a local measure and a person saw faults | FEAT-094 M6 |
| Painted background fault | a large realistic hen behind the child's chick | FEAT-094 M6 |

Not measured: the whole new pipeline, SAM time per picture, any painting model other than FLUX 3 klein, the AI checks'
hit rate.

## 3. Painting model

| | FLUX 3 klein (in use) | FLUX.2 klein 4B |
|---|---|---|
| Steps (distilled) | 16 | 4 |
| Memory | 31 GB BF16, 26 GB FP8 (publisher, 1024x1024) | about 13 GB (publisher) |
| Speed | none published | "under a second" (publisher's words); others report about 1.2 s on an RTX 5090 |
| Licence | commercial output only under US$5M yearly revenue; content filtering or review required | Apache 2.0; publisher asks deployers to use its filters |
| Our crayon style | seen | **not tried** |

Sources: [FLUX 3 klein](https://huggingface.co/black-forest-labs/flux-3-image-klein),
[FLUX.2 klein 4B](https://huggingface.co/black-forest-labs/FLUX.2-klein-4B),
[a timing guide](https://docs.jarvislabs.ai/tutorials/running-flux2-klein) (search summary).

## 4. Forcing the shape of answers

vLLM offers JSON schema, choice, regex and grammar constraints
([documentation](https://docs.vllm.ai/en/latest/features/structured_outputs.html)); we already use the schema one. A
schema can force a fact to be chosen by id. It cannot make a sentence true, and number ranges were not held in our runs,
so code checks stay.

## 5. AI checking AI

- Judge models favour their own output and often miss correctness; giving them a reference helps
  ([self-bias and judge studies](https://arxiv.org/pdf/2411.15594), search summary).
- One false note from an "earlier check" flipped up to 40% of a judge's correct verdicts
  ([Grounded but Not Immune](https://arxiv.org/abs/2611.05662)). So a checker must see the sentence and the quote, not
  earlier verdicts or the writer's reasons.
- A picture can be checked by asking a vision model closed questions about it
  ([TIFA](https://arxiv.org/abs/2303.11897), [VQAScore](https://arxiv.org/abs/2404.01291)). These measure match with the
  request, not safety for children. Our own check missed faults, so its questions must be measured.

## 6. How others build videos with agents

Planner, writer and critic agents with checks, then a fixed compiler to video, is the common shape
([Code2Video](https://arxiv.org/html/2510.01174), [LASEV](https://arxiv.org/abs/2602.11790),
[DataReel](https://arxiv.org/pdf/2604.25220); abstracts and search summaries). They have models write animation code.
We keep a fixed renderer: running model-written code adds a security surface, and the child's own drawing has to stay
as drawn.
