# O3 dropped-label report, 2026-12-04

Feature: FEAT-063. Status: **for owner review before enabling O3 on dev.** Source: the CPU sweep of the O3 wiring job
(planning and selection only, synthetic timing and part readings, no drawing, no model call).

## Template sentences

530 template scenarios, 53 approved subject and call pairs, 11 sections: 45 labels drawn, **0 dropped**.

## Fact sentences accepted by the writer

10,059 accepted fact scenarios: 8,217 labels drawn, 3,467 dropped. Every dropped string:

| Dropped string | Count | Why it is omitted | Proposal |
|---|---:|---|---|
| màu | 1,325 | not a part word | keep omitted |
| màu đỏ | 520 | colour phrase, not a part | keep omitted |
| màu cam | 265 | colour phrase, not a part | keep omitted |
| màu hồng | 265 | colour phrase, not a part | keep omitted |
| màu nâu | 265 | colour phrase, not a part | keep omitted |
| màu xanh | 265 | colour phrase, not a part | keep omitted |
| đáng yêu | 265 | description, not a part | keep omitted |
| bánh | 265 | incomplete part word | draw only "bánh xe" when established and spoken |
| cánh | 32 | not established as a part of this subject | draw only when established and spoken |

An omitted label removes the pill text only; the narration and captions are unchanged. No caption or selected label
was refused by the check after selection.

## Re-run on the committed code, with coverage (2026-12-04, added on the owner's request)

The first sweep ran on the draft before the run-without-a-name fix. It was run again on the committed sources:
every drawn, dropped, shortened and refused count is identical per label.

Scope: 53 approved subject and call pairs. Template scenarios: 53 pairs x 5 scenes x 2 (parts seen or not) = 530.
Fact probes: 53 pairs x 5 scenes x 39 fact forms = 10,335.

| Section | Pairs | Template scenarios | Labels drawn | Dropped | Fact probes | Accepted by writer | Labels drawn | Dropped |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| walker4 | 32 | 320 | 32 | 0 | 6240 | 6070 | 5118 | 2102 |
| walker2 | 1 | 10 | 2 | 0 | 195 | 190 | 198 | 65 |
| flyer | 4 | 40 | 4 | 0 | 780 | 760 | 648 | 260 |
| swimmer | 3 | 30 | 0 | 0 | 585 | 570 | 372 | 195 |
| vehicle | 1 | 10 | 1 | 0 | 195 | 190 | 163 | 65 |
| static | 3 | 30 | 0 | 0 | 585 | 570 | 375 | 195 |
| air | 1 | 10 | 0 | 0 | 195 | 189 | 124 | 65 |
| rail | 1 | 10 | 1 | 0 | 195 | 190 | 163 | 65 |
| water | 2 | 20 | 0 | 0 | 390 | 380 | 248 | 130 |
| insect | 3 | 30 | 3 | 0 | 585 | 570 | 486 | 195 |
| crawler | 2 | 20 | 2 | 0 | 390 | 380 | 322 | 130 |
| **Total** | 53 | 530 | 45 | 0 | 10335 | 10059 | 8217 | 3467 |

The 39 fact forms:

- 32 observation forms: 16 features (bánh xe tròn, bụng tròn, chân ngắn, cánh rộng, lá xanh, mũi đen, mỏ vàng, tai cụp,
  tay nhỏ, vây dài, đuôi cong, màu cam, màu hồng, màu nâu, màu xanh, màu đỏ), each labelled once with its first word
  and once with the whole feature;
- 7 others: plain sentence without "có"; unrecognised lesson "có"; recognised lesson "có"; counted lesson part;
  recognised observation with a count; overlength unchanged; overlength with a visible substitute.

The writer refused 276 probes before any label (265 too long, 11 invalid script).

### Every drop, explained

| Dropped | Count | Which probes produce it |
|---|---:|---|
| màu | 1,325 | 5 colour features x 265: the probe takes the first word, which is not a part |
| màu đỏ | 520 | whole colour feature (265) and the unrecognised lesson form (265), less 10 refused by the writer |
| màu cam, màu hồng, màu nâu, màu xanh | 1,060 | whole colour feature, 265 each |
| đáng yêu | 265 | the plain sentence without "có": a description |
| bánh | 265 | the first word of "bánh xe tròn" |
| cánh | 32 | all in scene 5 of the 32 walker4 pairs: the template line speaks of a flower petal ("Cánh hoa rung nhẹ"), and the probe had given the animal a wing. Omitting the pill is correct |
| **Total** | **3,467** | no drop is unexplained |

Shortened (drawn, descriptor removed): 3,445, for example "bánh xe tròn" drawn as "bánh xe". Post-selection check
refusals: 0.

The limits are in "What the sweep cannot cover" below; in addition the probes use two fixed label boxes and one age.

## What the sweep cannot cover

- Free-form facts confirmed by an adult, live lesson revisions and facts written by a model: their number is not
  bounded by the template catalogue.
- Part readings of real drawings, character names, real timing and layout.
- Drawing itself: draw calls are exercised by the renderer and assembler unit tests, not by the sweep.

In operation the runtime counts omitted labels per composition and logs only the count; that counter watches the
uncovered cases. A disallowed label that nevertheless reaches a draw record refuses the composition.

## Overlay text source and the run without a typed name

The owner decided on 2026-12-04 that overlay text is the main subject label, with the expected value taken from
backend-held checked data, never from strings reported by the renderer or from a raw vision label.

A run where the adult confirmed the subject but typed no name was refused by the first draft: the labels drawn for the
`use`, `change` and `compare` pictures were recorded as `name` while no name was expected. The check was not relaxed:

- a new record kind `subject` is accepted only on an exact match with the run's confirmed `subject_label`;
- a different label, for example one coming from the vision result, is not drawn and is counted as dropped;
- the expected character name is always empty, because the pipeline holds no separately checked character name, and
  the renderer draws no name label.

What the story calls the character: the name the adult typed when there is one; otherwise, except for objects and
vehicles, a default from the closed list Mít, Bông, Cốm, Kem, Na, Mây, Bim, Su,
chosen from the drawing digest. Objects and vehicles are named by the subject or a pronoun; the whole
template fallback takes the first name of the list.

Tested at the level of the real expectation builder, renderer draw records and check, and of the video source reader.
**Not tested:** a full composition with real encoding for these events.

## Dropped subject labels

If the vision entity label differs from the confirmed subject in any character, including case, the subject label of
those pictures is omitted. The runtime counts it; how often this happens on real drawings is not known.
