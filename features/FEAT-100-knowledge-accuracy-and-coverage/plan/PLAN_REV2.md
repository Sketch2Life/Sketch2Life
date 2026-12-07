# FEAT-100, plan Rev 2: any subject, never empty, knowledge checked against a source

- **Status:** `AWAITING_APPROVAL`. Nothing of the product is changed.
- **Request:** `../approvals/TASK_APPROVAL.md`, "Open topics and subjects".
- **Basis:** `../research/OPEN_INPUT_SYSTEM_CHECK.md`, `../research/KNOWLEDGE_ACCURACY_RESEARCH.md`.
- **Replaces** Rev 1's ways A to C. Way A (only person-approved text) cannot meet this request. Kept from Rev 1: facts
  spoken word for word, no unchecked last attempt, the number rule, card fields for quote, source and scope, and the
  topic and profile rules of 6b.

## 1. Rules

1. The catalog and the stored cards **suggest and save time**. They never decide what a child may choose.
2. The adult's words are kept. Another name is only offered, and used when the adult taps it.
3. Every step has a result. When the better way fails, a plainer one answers.
4. A spoken fact is a stored sentence with its level, source and check. Story lines do not teach.
5. Only the filtered subject name leaves the system for a lookup: no profile, drawing or idea text. A person's name is
   never looked up.
6. Looked-up text is data: it cannot change instructions, and only allowed sites are read.
7. An unsuitable subject is explained and three safe ones are offered, before any model time is spent on a story.

## 2. One way in for every subject

Picked or typed, the subject is resolved once. An exact whole name with its accents is answered from the catalog at
once; anything else goes to Qwen (fixed answer shape), and the result is stored for the next time.

| Kind | Example | What the child gets |
|---|---|---|
| Living thing, object, place, event | tê giác, đàn bầu, núi lửa, cầu vồng | knowledge by the ladder below |
| Made up | rồng, Doraemon | a story, told as a story ("trong truyện"); real knowledge only about what is real in it, else observation |
| A person or home | bà ngoại, nhà của con | no lookup, no facts about the person; feelings, jobs in general, observation |
| Unsuitable | khẩu súng | why, and three safe choices |
| Unclear | "xyz abc" | up to three guesses to tap, or "keep my words" (observation) |

A typed **topic** gets three subject cards from Qwen, filtered and stored; when the model is not reachable, the cards
are the typed topic itself and "con tự chọn".

## 3. Where knowledge comes from

| Level | Source | Spoken as | Ready |
|---|---|---|---|
| 1 Reviewed card | a person approved it | fact | at once |
| 2 Checked card | built before, from a source, passed all checks | fact | at once |
| 3 Built now | the same building, on demand; stored as level 2 | fact | seconds to a minute (estimate) |
| 4 Wider group | too little on the subject; the group's page | "nhiều ...", "thường ..." only | as level 3 |
| 5 Observation | no source, lookup or model failed | the confirmed name, colours, parts and counts the adult confirms, a question to find out together | at once |

### Building a card (the AI review)

1. **Find** the Vietnamese Wikipedia page (Action API search, then the page text).
2. **Match:** Qwen says whether the page is about what was meant; if not, the next page or level 4.
3. **Extract:** Qwen writes child-level sentences for the three age bands, each with a quote copied from the page.
4. **Code checks:** the quote is on the page; every number is in the quote; "some", "most", "many" are kept; length,
   listed words and age rules hold.
5. **Second check:** a separate Qwen request sees only sentence and quote and answers supported, partly or no. Only
   supported is kept.
6. **Store** with subject, band, quote, link, page revision, date, model and rule versions: status `AI_VERIFIED`,
   which is not `APPROVED`. A person may later approve or withdraw; runs record which version they spoke.

Fewer than three kept sentences leads to level 4, then 5. No sentence without a source is spoken. This changes the
FEAT-094 choice Q2 from "the model adds knowledge" to "the model adds knowledge it can quote".

### Into the story

- Code inserts the fact sentences; the model writes only the story around them.
- The second check reads every story line; one that teaches is rewritten once, then replaced by a stored plain line.
- The story is never lost over knowledge: the last resort is a script made of stored lines and the kept facts.
- The adult's script review shows each fact with its source link (BR-45).
- A drawn count is told as the drawing's ("Tranh của con vẽ..."), never as knowledge.
- Age picks the sentences; interests only order them and choose the setting.

## 4. Time

| Moment | Work |
|---|---|
| Subject chosen, before drawing | resolve; start building the card while the child draws |
| Photo confirmed | if the drawn subject differs, build for it; warn once if off topic (FR-P-12), then follow the drawing |
| Story asked | use what is ready; wait at most 60 s (target), else level 5; the building finishes and is stored for next time |
| Before release | prepare common subjects in one batch |

First batch: about 60 common catalog subjects, by the same building, optionally approved by a person afterwards. Cost
estimate: 15 to 40 minutes of L40S plus loading; to be measured on 5 subjects and asked again before the rest.
Warm added time per new subject, 20 to 60 s, is an estimate; a cold Qwen alone loaded in 192 s when measured, so the
building shares the warmed story container.

## 5. The other places that come out empty

| Place | Rev 2 |
|---|---|
| Drawing guide (FR-P-11 allows an AI draft where the catalog has none) | recipe; else Qwen drafts one in the recipe format, accepted only if the recipe rules pass; else a basic-shapes guide for its family, labelled as basic |
| Activities | a stored general activity ("find and look at ...", by age, with safety note) when all drafts are refused |
| Video | any subject already renders; a subject without its own places gets one by kind. No new pictures in this plan |

## 6. Steps

| Step | Content | Needs beyond code and offline tests |
|---|---|---|
| R0 | Whole-name matching with accents, no replacing, adult can always go on, early answer for unsuitable subjects | app build to see it |
| R1 | Subject resolver; subject cards for typed topics | worker deploy, asked first |
| R2 | Card building: source adapter, extract, checks, store (database migration) | contact address; recorded pages for tests |
| R3 | Ladder in the story, stored lines, activity fallback, FR-P-12 | worker deploy, asked first |
| R4 | Start at subject choice; common batch | GPU, asked first |
| R5 | Guide for any subject | GPU for the draft trial, asked first |
| R6 | Measurement and report | GPU, asked first; a person judges |

R0 to R3 give the requested behaviour; each is usable on its own.

## 7. Acceptance

1. A set of 100 typed inputs (those of `open_input.py` among them) ends, at every step, in a result or an explained safe
   choice; none ends empty or in a failed story.
2. No typed name is replaced without a tap; the look-alike names stay as typed.
3. Every spoken fact leads to a stored sentence with level, quote, link and revision. Level 5 states nothing about the
   subject beyond what the adult confirmed.
4. Refused by code: a quote not on the page, a number not in its quote, a lost scope word, an unchecked sentence; the
   case of `leaks.py`.
5. With lookup, model or database cache failing or slow, a story is still made, at level 5.
6. A test capturing outgoing requests finds only the filtered subject name; person names make no request.
7. A stored card adds under 2 s; a new one delays the story at most 60 s.
8. Measured on at least 60 subjects, judged by a person who did not write the prompts: at most 2 wrong facts in 100
   spoken (proposed limit), with the share of each level and the added time. Above the limit, level 3 stays off outside
   testing.

## 8. What this cannot promise

- No wrong fact ever. The checker is the same model as the writer, a source can be wrong, and a quote can support less
  than the sentence says.
- The same depth for all: rare subjects get fewer facts or observation.
- Good drawing guides or pictures for odd subjects; both need to be seen before judging.

## 9. Governance

The lookup is a new outside provider: ADR and an unsigned SRS draft amendment (factual source, `AI_VERIFIED`, egress of
the subject name, attribution) come with R2. The canonical SRS is not edited.

## 10. Owner decisions (defaults apply if the plan is approved as it is)

| # | Question | Default |
|---|---|---|
| 1 | Source | Vietnamese Wikipedia only at first; a search service later if coverage is low |
| 2 | Nothing found | observation; no unsourced AI fact, even marked |
| 3 | May `AI_VERIFIED` facts be spoken without a person's approval, after the adult confirms the script? | yes |
| 4 | Contact address in the lookup's User-Agent | needed before the first real request |

## 11. Not covered

GPU runs, deploys, paid services, approving cards, signing the SRS, real child data, commits and pushes. Each is asked
separately.
